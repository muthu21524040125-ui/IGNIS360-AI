import { useEffect, useRef, useState } from 'react'

/**
 * Placeholder hook for future WebSocket telemetry.
 * Does not open a socket in Phase 01. Callers can read `status`
 * and later subscribe once the backend channel is ready.
 *
 * @param {{ channel?: string, enabled?: boolean }} [options]
 * @returns {{
 *   status: 'idle' | 'connecting' | 'live' | 'offline',
 *   lastMessage: unknown,
 *   send: (payload: unknown) => void
 * }}
 */
export function useRealtime(options = {}) {
  const { channel = 'command', enabled = false } = options
  const [status] = useState(enabled ? 'connecting' : 'idle')
  const [lastMessage] = useState(null)
  const socketRef = useRef(/** @type {WebSocket | null} */ (null))

  useEffect(() => {
    if (!enabled) return undefined
    // Future: socketRef.current = new WebSocket(`${protocol}//${host}/ws/${channel}`)
    return () => {
      socketRef.current?.close()
      socketRef.current = null
    }
  }, [channel, enabled])

  /**
   * Queue a message when the live channel exists.
   * @param {unknown} _payload
   */
  function send(_payload) {
    if (!socketRef.current || socketRef.current.readyState !== WebSocket.OPEN) {
      return
    }
  }

  return { status, lastMessage, send }
}
