import React, { useState } from 'react';
import useQuery from '../hooks/useQuery';
import LoadingPhase from './LoadingPhase';

export default function QueryInput() {
  const [queryText, setQueryText] = useState('');
  const { submitQuery, result, phase, elapsed, loading, error } = useQuery();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!queryText.trim()) return;

    await submitQuery(queryText);
  };

  const handleRetry = () => {
    const lastQuery = localStorage.getItem('lastFailedQuery');
    if (lastQuery) {
      setQueryText(lastQuery);
      submitQuery(lastQuery);
    }
  };

  return (
    <div className="space-y-6">
      <form onSubmit={handleSubmit}>
        <input
          type="text"
          value={queryText}
          onChange={(e) => setQueryText(e.target.value)}
          placeholder="Ask about Nobel Literature laureates..."
          disabled={loading}
          className="w-full py-3 px-4 border border-gray-300 rounded-lg shadow-sm focus:outline-none focus:ring-2 focus:ring-amber-500 focus:border-transparent transition-all hover:border-gray-400"
        />
        <button
          type="submit"
          disabled={loading}
          className="mt-4 w-full py-3 px-6 bg-amber-600 hover:bg-amber-700 text-white font-medium rounded-lg transition-all disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {loading ? 'Searching...' : 'Search'}
        </button>
      </form>

      {loading && phase && (
        <LoadingPhase phase={phase} elapsed={elapsed} />
      )}

      {error && (
        <div className="bg-red-50 border border-red-200 rounded p-4">
          <p className="text-red-800">{error}</p>
          <button
            onClick={handleRetry}
            className="mt-2 px-4 py-2 bg-red-600 text-white rounded hover:bg-red-700 transition-all"
          >
            Try Again
          </button>
        </div>
      )}

      {result && (
        <div className="bg-white border rounded p-4">
          <p>{result.answer}</p>
        </div>
      )}
    </div>
  );
}
