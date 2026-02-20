import React from 'react'

interface LoadingPhaseProps {
  phase: 1 | 2 | 3 | 4
  elapsed: number
}

const PHASE_MESSAGES = {
  1: "Warming up the Nobel archives...",
  2: "Searching 120 years of speeches...",
  3: "Reading between the lines...",
  4: "Almost there! Synthesizing insights..."
}

const LoadingPhase: React.FC<LoadingPhaseProps> = ({ phase, elapsed }) => {
  return (
    <div className="flex flex-col items-center space-y-4 py-8">
      <div className="text-lg font-medium text-gray-700">
        {PHASE_MESSAGES[phase]}
      </div>
      <div className="text-sm text-gray-500">
        {elapsed.toFixed(1)}s
      </div>
      <div className="w-64 h-2 bg-gray-200 rounded-full overflow-hidden">
        <div
          className="h-full bg-blue-500 transition-all duration-300"
          style={{ width: `${Math.min(phase * 25, 100)}%` }}
        />
      </div>
    </div>
  )
}

export default LoadingPhase
