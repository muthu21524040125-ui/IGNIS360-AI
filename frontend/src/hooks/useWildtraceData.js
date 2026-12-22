import { useCallback, useEffect, useState } from 'react'
import { getUserFriendlyError } from '../services/api'
import wildtraceService from '../services/wildtraceService'
import { useWebSocket } from './useWebSocket'

/**
 * Loads persisted WILDTRACE records and merges live observation events.
 */
export function useWildtraceData() {
  const [observations, setObservations] = useState([])
  const [tracks, setTracks] = useState([])
  const [acousticEvents, setAcousticEvents] = useState([])
  const [corridors, setCorridors] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const refresh = useCallback(async (signal) => {
    setLoading(true)
    setError(null)
    try {
      const [observationResult, trackResult, acousticResult, corridorResult] = await Promise.all([
        wildtraceService.getObservations({ limit: 500 }, { signal }),
        wildtraceService.getTracks({ limit: 500 }, { signal }),
        wildtraceService.getAcousticEvents({ limit: 500 }, { signal }),
        wildtraceService.getEvacuationCorridors({ signal }),
      ])
      setObservations(observationResult.observations || [])
      setTracks(trackResult.tracks || [])
      setAcousticEvents(acousticResult.events || [])
      setCorridors(corridorResult.corridors || [])
      return true
    } catch (requestError) {
      if (!signal?.aborted) setError(getUserFriendlyError(requestError))
      return false
    } finally {
      if (!signal?.aborted) setLoading(false)
    }
  }, [])

  const handleStreamMessage = useCallback((message) => {
    if (message?.type === 'observations' && Array.isArray(message.observations)) {
      setObservations((current) => {
        const byId = new Map(current.map((item) => [item.id, item]))
        for (const observation of message.observations) byId.set(observation.id, observation)
        return [...byId.values()].sort(
          (first, second) => new Date(second.timestamp) - new Date(first.timestamp),
        )
      })
    }
    if (message?.type === 'acoustic_event' && message.event) {
      setAcousticEvents((current) => [message.event, ...current.filter((item) => item.id !== message.event.id)])
    }
  }, [])

  const socket = useWebSocket({
    url: wildtraceService.getObservationWebSocketUrl(),
    enabled: true,
    onMessage: handleStreamMessage,
  })

  useEffect(() => {
    const controller = new AbortController()
    void refresh(controller.signal)
    return () => controller.abort()
  }, [refresh])

  return {
    observations,
    tracks,
    acousticEvents,
    corridors,
    loading,
    error,
    refresh,
    socketStatus: socket.status,
  }
}
