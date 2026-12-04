"""
contextual_enrichment.py

One-time script: enriches every chunk in the corpus with a Claude Haiku-generated
context prefix, then writes the result to data/chunks_enriched.jsonl.

What it does
------------
For each raw chunk, Claude Haiku writes a 50-100 token context sentence like:
    [This passage is from Pablo Neruda's 1971 Nobel lecture. Neruda reflects on
     the political and existential dimensions of poetry, the role of the poet
     in society, and the journey toward "the splendid city."]

The original chunk text is preserved unchanged. The enriched text stored in the
output file is: <context_prefix>\n\n<original_text>

Output
------
  data/chunks_enriched.jsonl  — same fields as source + "enriched_text" field

Resume safety
-------------
If the output file already exists, already-processed chunk IDs are skipped.
Run the script again after any interruption and it picks up where it left off.

Usage
-----
    export ANTHROPIC_API_KEY=sk-ant-...
    python scripts/contextual_enrichment.py

    # Dry run (no API calls, prints first 3 enriched chunks)
    python scripts/contextual_enrichment.py --dry-run
"""

import argparse
import json
import logging
import os
import sys
import time
from pathlib import Path

import anthropic
from tqdm import tqdm

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).parent.parent
SOURCE_PATH = PROJECT_ROOT / "data" / "chunks_literature_labeled_bge-large.jsonl"
OUTPUT_PATH = PROJECT_ROOT / "data" / "chunks_enriched.jsonl"

MODEL = "claude-haiku-4-5-20251001"

# Source type labels for the prompt
SOURCE_TYPE_LABELS = {
    "lecture": "Nobel lecture",
    "ceremony_speech": "Nobel ceremony speech",
    "prize_motivation": "prize motivation statement",
    "life_blurb": "biographical note",
    "acceptance_speech": "Nobel acceptance speech",
    "other": "Nobel Prize document",
}

SYSTEM_PROMPT = """\
You are a literary archivist helping build a semantic search index over 120+ years \
of Nobel Prize in Literature speeches and lectures. Your job is to write a single \
concise context sentence (50-100 tokens) that will be prepended to a text chunk before \
it is embedded. The sentence should make the chunk self-contained when retrieved later.

Format your response as a single sentence starting with: \
"[This passage is from ..."

Include: author name, year, document type, and 1-2 specific thematic details drawn \
from the text itself (not generic).

Do not use quotation marks within the brackets. Do not add any explanation or \
additional sentences. Output only the bracketed context sentence.\
"""

# Retry config
MAX_RETRIES = 4
RETRY_BASE_DELAY = 2.0  # seconds, doubles each retry

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def build_user_message(chunk: dict) -> str:
    author = chunk.get("laureate", "Unknown")
    year = chunk.get("year_awarded", "Unknown")
    source_type = chunk.get("source_type", "other")
    label = SOURCE_TYPE_LABELS.get(source_type, SOURCE_TYPE_LABELS["other"])
    text = chunk.get("text", "")

    return (
        f"Author: {author}\n"
        f"Year: {year}\n"
        f"Document type: {label}\n\n"
        f"Chunk text:\n{text}"
    )


def call_haiku(client: anthropic.Anthropic, chunk: dict) -> str:
    """
    Call Claude Haiku to generate a context prefix for the chunk.
    Returns the raw context string (the bracketed sentence).
    """
    for attempt in range(MAX_RETRIES):
        try:
            message = client.messages.create(
                model=MODEL,
                max_tokens=150,
                system=SYSTEM_PROMPT,
                messages=[
                    {"role": "user", "content": build_user_message(chunk)},
                ],
            )
            return message.content[0].text.strip()
        except anthropic.RateLimitError:
            delay = RETRY_BASE_DELAY * (2 ** attempt)
            logger.warning("Rate limit hit, retrying in %.1fs (attempt %d/%d)", delay, attempt + 1, MAX_RETRIES)
            time.sleep(delay)
        except anthropic.APIError as e:
            if attempt < MAX_RETRIES - 1:
                delay = RETRY_BASE_DELAY * (2 ** attempt)
                logger.warning("API error: %s — retrying in %.1fs", e, delay)
                time.sleep(delay)
            else:
                raise

    raise RuntimeError(f"Failed after {MAX_RETRIES} retries for chunk {chunk.get('chunk_id')}")


def load_done_ids(output_path: Path) -> set[str]:
    """Return set of chunk_ids already written to the output file."""
    done: set[str] = set()
    if output_path.exists():
        with open(output_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        obj = json.loads(line)
                        chunk_id = obj.get("chunk_id")
                        if chunk_id:
                            done.add(chunk_id)
                    except json.JSONDecodeError:
                        pass
    return done


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(dry_run: bool = False) -> None:
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key and not dry_run:
        logger.error("ANTHROPIC_API_KEY is not set. Export it and re-run.")
        sys.exit(1)

    # Load source chunks
    chunks: list[dict] = []
    with open(SOURCE_PATH, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                chunks.append(json.loads(line))
    logger.info("Loaded %d chunks from %s", len(chunks), SOURCE_PATH)

    # Resume: find already-processed IDs
    done_ids = load_done_ids(OUTPUT_PATH)
    if done_ids:
        logger.info("Resuming — %d chunks already done, skipping them", len(done_ids))

    remaining = [c for c in chunks if c.get("chunk_id") not in done_ids]
    logger.info("%d chunks to enrich", len(remaining))

    if dry_run:
        logger.info("Dry run — showing first 3 prompts, no API calls made")
        for chunk in remaining[:3]:
            print("\n" + "=" * 60)
            print(f"chunk_id: {chunk.get('chunk_id')}")
            print("USER MESSAGE:")
            print(build_user_message(chunk))
        return

    client = anthropic.Anthropic(api_key=api_key)

    with open(OUTPUT_PATH, "a", encoding="utf-8") as out_f:
        for chunk in tqdm(remaining, desc="Enriching chunks", unit="chunk"):
            chunk_id = chunk.get("chunk_id", "unknown")
            try:
                context_prefix = call_haiku(client, chunk)
                enriched_text = f"{context_prefix}\n\n{chunk['text']}"

                out_record = {**chunk, "enriched_text": enriched_text, "context_prefix": context_prefix}
                out_f.write(json.dumps(out_record, ensure_ascii=False) + "\n")
                out_f.flush()  # ensure resume works on interruption
            except Exception as e:
                logger.error("Failed chunk %s: %s — skipping", chunk_id, e)
                # Write original text with a fallback prefix so the chunk isn't lost
                fallback_prefix = (
                    f"[This passage is from {chunk.get('laureate', 'an unknown author')}'s "
                    f"{chunk.get('year_awarded', '')} Nobel Prize document.]"
                )
                enriched_text = f"{fallback_prefix}\n\n{chunk['text']}"
                out_record = {
                    **chunk,
                    "enriched_text": enriched_text,
                    "context_prefix": fallback_prefix,
                    "enrichment_fallback": True,
                }
                out_f.write(json.dumps(out_record, ensure_ascii=False) + "\n")
                out_f.flush()

    total_written = len(done_ids) + len(remaining)
    logger.info("Done. Total enriched chunks in %s: %d", OUTPUT_PATH, total_written)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Enrich Nobel corpus chunks with Claude Haiku context prefixes")
    parser.add_argument("--dry-run", action="store_true", help="Print prompts for first 3 chunks, make no API calls")
    args = parser.parse_args()
    main(dry_run=args.dry_run)
