import { useEffect, useState } from 'react'
import { postJson } from '../lib/api'

interface RequestState<T> {
  data: T | null
  error: string | null
  loading: boolean
  retry: () => void
}

export function useDebouncedRequest<T>(
  path: string,
  payload: object,
  delayMs = 220,
): RequestState<T> {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [retryCount, setRetryCount] = useState(0)
  const payloadKey = JSON.stringify(payload)

  useEffect(() => {
    const controller = new AbortController()
    const timer = window.setTimeout(() => {
      setLoading(true)
      setError(null)
      setData(null)
      void postJson<T>(path, JSON.parse(payloadKey) as object, controller.signal)
        .then(setData)
        .catch((cause: unknown) => {
          if (!controller.signal.aborted) {
            setError(cause instanceof Error ? cause.message : 'Unexpected API error')
          }
        })
        .finally(() => {
          if (!controller.signal.aborted) setLoading(false)
        })
    }, delayMs)

    return () => {
      window.clearTimeout(timer)
      controller.abort()
    }
  }, [delayMs, path, payloadKey, retryCount])

  return { data, error, loading, retry: () => setRetryCount((count) => count + 1) }
}
