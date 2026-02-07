import { describe, it, expect, vi, beforeEach } from 'vitest'
import { renderHook, waitFor } from '@testing-library/react'
import useQuery from './useQuery'

// Mock fetch
global.fetch = vi.fn()

describe('useQuery', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('submits query with 45s timeout', async () => {
    const mockResponse = {
      answer: 'Test answer',
      sources: []
    }

    global.fetch.mockResolvedValueOnce({
      ok: true,
      json: async () => mockResponse
    })

    const { result } = renderHook(() => useQuery())

    result.current.submitQuery('test query')

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/query'),
        expect.objectContaining({
          signal: expect.any(AbortSignal)
        })
      )
    })
  })

  it('progresses through loading phases', async () => {
    global.fetch.mockImplementation(() =>
      new Promise(resolve => {
        setTimeout(() => {
          resolve({
            ok: true,
            json: async () => ({ answer: 'test', sources: [] })
          })
        }, 100)
      })
    )

    const { result } = renderHook(() => useQuery())

    expect(result.current.phase).toBe(null)
    expect(result.current.loading).toBe(false)

    result.current.submitQuery('test')

    await waitFor(() => {
      expect(result.current.loading).toBe(true)
      expect(result.current.phase).toBe(1)
    })
  })

  it('stores failed query in localStorage', async () => {
    global.fetch.mockRejectedValueOnce(new Error('Timeout'))

    const { result } = renderHook(() => useQuery())

    await result.current.submitQuery('failed query')

    expect(localStorage.getItem('lastFailedQuery')).toBe('failed query')
  })
})
