import { useEffect, useState } from 'react'

interface Settled<T> {
  key: string
  data?: T
  error?: unknown
}

/**
 * Load data and expose its loading, error and retry states.
 * Pass a plain call such as `() => load(value!)`: React Compiler evaluates property reads of a closure during render.
 * The request runs again when `key` changes; a response of a previous key is ignored. A null key does nothing.
 */
export const useRequest = <T>(key: string | null, request: () => Promise<T>) => {
  const [attempt, setAttempt] = useState(0)
  const [settled, setSettled] = useState<Settled<T> | null>(null)
  const currentKey = key === null ? null : `${key}#${attempt}`

  useEffect(() => {
    if (currentKey === null) {
      return undefined
    }

    let active = true
    request().then(
      (data) => {
        if (active) {
          setSettled({ key: currentKey, data })
        }
      },
      (error: unknown) => {
        if (active) {
          setSettled({ key: currentKey, error: error ?? new Error('Request failed') })
        }
      },
    )
    return () => {
      active = false
    }
  }, [currentKey]) // eslint-disable-line react-hooks/exhaustive-deps

  const current = settled !== null && settled.key === currentKey ? settled : null

  return {
    data: current?.data,
    error: current?.error,
    loading: currentKey !== null && !current,
    retry: () => setAttempt((value) => value + 1),
  }
}
