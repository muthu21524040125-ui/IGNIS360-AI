import { useCallback, useEffect, useRef, useState } from 'react'
import { getUserFriendlyError } from '../services/api'

/**
 * Runs an API function on demand and exposes request state.
 * The API function receives an AbortSignal in a trailing options object.
 *
 * @param {(...args: any[]) => Promise<any>} apiFunction
 * @param {{ immediate?: boolean, initialArgs?: any[], initialData?: any }} [options]
 */
export function useAPI(apiFunction, options = {}) {
  const {
    immediate = false,
    initialArgs = [],
    initialData = null,
  } = options
  const initialArgsRef = useRef(initialArgs)
  const [data, setData] = useState(initialData)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(false)
  const apiFunctionRef = useRef(apiFunction)
  const mountedRef = useRef(false)
  const controllerRef = useRef(null)
  const requestIdRef = useRef(0)

  apiFunctionRef.current = apiFunction

  useEffect(() => {
    mountedRef.current = true
    return () => {
      mountedRef.current = false
      controllerRef.current?.abort()
    }
  }, [])

  const execute = useCallback(async (...args) => {
    controllerRef.current?.abort()
    const controller = new AbortController()
    controllerRef.current = controller
    const requestId = requestIdRef.current + 1
    requestIdRef.current = requestId

    setLoading(true)
    setError(null)

    try {
      const result = await apiFunctionRef.current(...args, {
        signal: controller.signal,
      })

      if (mountedRef.current && !controller.signal.aborted && requestIdRef.current === requestId) {
        setData(result)
      }

      return result
    } catch (requestError) {
      if (mountedRef.current && !controller.signal.aborted && requestIdRef.current === requestId) {
        setError(getUserFriendlyError(requestError))
      }
      return undefined
    } finally {
      if (mountedRef.current && requestIdRef.current === requestId) {
        controllerRef.current = null
        setLoading(false)
      }
    }
  }, [])

  const reset = useCallback(() => {
    controllerRef.current?.abort()
    controllerRef.current = null
    requestIdRef.current += 1
    setData(initialData)
    setError(null)
    setLoading(false)
  }, [initialData])

  useEffect(() => {
    if (immediate) void execute(...initialArgsRef.current)
  }, [execute, immediate])

  return { data, error, loading, execute, reset }
}

export default useAPI
