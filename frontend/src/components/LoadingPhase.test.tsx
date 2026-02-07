import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import LoadingPhase from './LoadingPhase'

describe('LoadingPhase', () => {
  it('renders phase 1 warming message', () => {
    render(<LoadingPhase phase={1} elapsed={2} />)
    expect(screen.getByText(/warming up/i)).toBeInTheDocument()
  })

  it('renders phase 2 searching message', () => {
    render(<LoadingPhase phase={2} elapsed={5} />)
    expect(screen.getByText(/searching.*120 years/i)).toBeInTheDocument()
  })

  it('renders phase 3 reading message', () => {
    render(<LoadingPhase phase={3} elapsed={15} />)
    expect(screen.getByText(/reading between/i)).toBeInTheDocument()
  })

  it('renders phase 4 synthesizing message', () => {
    render(<LoadingPhase phase={4} elapsed={25} />)
    expect(screen.getByText(/synthesizing/i)).toBeInTheDocument()
  })

  it('shows elapsed time', () => {
    render(<LoadingPhase phase={2} elapsed={7.5} />)
    expect(screen.getByText(/7\.5s/)).toBeInTheDocument()
  })
})
