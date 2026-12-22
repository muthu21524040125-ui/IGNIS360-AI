import { useCallback, useEffect, useRef, useState } from 'react'
import { WEBSOCKET_BASE_URL, WEBSOCKET_ENDPOINTS } from '../utils/constants'

/**
 * Maintains a WebSocket connection and retries closed connections with backoff.
 *
 * @param {{
 *   url?: string,
 *   enabled?: boolean,
 *   protocols?: string | string[],
 *   reconnectIntervalMs?: number,
 *   maxReconnectDelayMs?: number,
 *   maxReconnectAttempts?: number,
 *   onMessage?: (message: unknown, event: MessageEvent) => void,
 *   onOpen?: (event: Event) => void,
 *   onClose?: (event: CloseEvent) => void,
 *   onError?: (event: Event) => void
 * }} [options]
 */
export function useWebSocket(options = {}) {
  const {
    url = WEBSOCKET_ENDPOINTS.TELEMETRY,
    enabled = false,
    protocols,
    reconnectIntervalMs = 1000,
    maxReconnectDelayMs = 30000,
    maxReconnectAttempts = Infinity,
    onMessage,
    onOpen,
    onClose,
    onError,
  } = options
  const [status, setStatus] = useState(enabled ? 'connecting' : 'idle')
  const [lastMessage, setLastMessage] = useState(null)
  const [error, setError] = useState(null)
  const [connectionVersion, setConnectionVersion] = useState(0)
  const socketRef = useRef(null)
  const retryTimerRef = useRef(null)
  const retryCountRef = useRef(0)
  const callbacksRef = useRef({})

  callbacksRef.current = { onMessage, onOpen, onClose, onError }

  useEffect(() => {
    if (!enabled) {
      setStatus('idle')
      return undefined
    }

    let active = true
    let socket

    const connect = () => {
      if (!active) return
      setStatus(retryCountRef.current === 0 ? 'connecting' : 'reconnecting')
      setError(null)

      const socketUrl = new URL(url, WEBSOCKET_BASE_URL).toString()
      socket = protocols ? new WebSocket(socketUrl, protocols) : new WebSocket(socketUrl)
      socketRef.current = socket

      socket.addEventListener('open', (event) => {
        if (!active) return
        retryCountRef.current = 0
        setStatus('connected')
        setError(null)
        callbacksRef.current.onOpen?.(event)
      })

      socket.addEventListener('message', (event) => {
        if (!active) return
        let message = event.data
        if (typeof message === 'string') {
          try {
            message = JSON.parse(message)
          } catch {
            message = event.data
          }
        }
        setLastMessage(message)
        callbacksRef.current.onMessage?.(message, event)
      })

      socket.addEventListener('error', (event) => {
        if (!active) return
        setError('The live connection encountered an error.')
        callbacksRef.current.onError?.(event)
      })

      socket.addEventListener('close', (event) => {
        if (!active) return
        callbacksRef.current.onClose?.(event)

        if (retryCountRef.current >= maxReconnectAttempts) {
          setStatus('disconnected')
          return
        }

        const delay = Math.min(
          reconnectIntervalMs * 2 ** retryCountRef.current,
          maxReconnectDelayMs,
        )
        retryCountRef.current += 1
        setStatus('reconnecting')
        retryTimerRef.current = setTimeout(connect, delay)
      })
    }

    connect()

    return () => {
      active = false
      clearTimeout(retryTimerRef.current)
      socketRef.current = null
      if (socket && socket.readyState < WebSocket.CLOSING) {
        socket.close()
      }
    }
  }, [
    connectionVersion,
    enabled,
    maxReconnectAttempts,
    maxReconnectDelayMs,
    protocols,
    reconnectIntervalMs,
    url,
  ])

  const send = useCallback((payload) => {
    if (!socketRef.current || socketRef.current.readyState !== WebSocket.OPEN) {
      return false
    }

    socketRef.current.send(
      typeof payload === 'string' ? payload : JSON.stringify(payload),
    )
    return true
  }, [])

  const reconnect = useCallback(() => {
    retryCountRef.current = 0
    setConnectionVersion((version) => version + 1)
  }, [])

  return { status, lastMessage, error, send, reconnect }
}

export default useWebSocket
