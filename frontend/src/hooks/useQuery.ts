import { useState, useEffect, useRef } from 'react'

interface QueryResult {
  answer: string
  sources: any[]
  error?: string
}

interface UseQueryReturn {
  submitQuery: (query: string) => Promise<void>
  result: QueryResult | null
  phase: 1 | 2 | 3 | 4 | null
  elapsed: number
  loading: boolean
  error: string | null
}

const QUERY_TIMEOUT = 45000 // 45 seconds

export default function useQuery(): UseQueryReturn {
  const [loading, setLoading] = useState(false)
  const [phase, setPhase] = useState<1 | 2 | 3 | 4 | null>(null)
  const [elapsed, setElapsed] = useState(0)
  const [result, setResult] = useState<QueryResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const startTimeRef = useRef<number>(0)
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null)

  // Update elapsed time and phase
  useEffect(() => {
    if (!loading) return

    intervalRef.current = setInterval(() => {
      const now = Date.now()
      const elapsedSeconds = (now - startTimeRef.current) / 1000

      setElapsed(elapsedSeconds)

      // Update phase based on elapsed time
      if (elapsedSeconds < 3) setPhase(1)
      else if (elapsedSeconds < 10) setPhase(2)
      else if (elapsedSeconds < 20) setPhase(3)
      else setPhase(4)
    }, 100)

    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current)
      }
    }
  }, [loading])

  const submitQuery = async (query: string) => {
    setLoading(true)
    setPhase(1)
    setError(null)
    setResult(null)
    startTimeRef.current = Date.now()

    try {
      const controller = new AbortController()
      const timeoutId = setTimeout(() => controller.abort(), QUERY_TIMEOUT)

      const response = await fetch('/api/query', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query, model_id: 'bge-large' }),
        signal: controller.signal
      })

      clearTimeout(timeoutId)

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`)
      }

      const data = await response.json()
      setResult(data)
    } catch (err: any) {
      const errorMessage = err.name === 'AbortError'
        ? 'Query timed out after 45 seconds. Try again?'
        : err.message

      setError(errorMessage)

      // Store failed query for retry
      localStorage.setItem('lastFailedQuery', query)
    } finally {
      setLoading(false)
      setPhase(null)

      if (intervalRef.current) {
        clearInterval(intervalRef.current)
      }
    }
  }

  return {
    submitQuery,
    result,
    phase,
    elapsed,
    loading,
    error
  }
}
