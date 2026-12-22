import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react'
import healthService from '../services/healthService'
import { getUserFriendlyError } from '../services/api'
import { USER_PREFERENCES_STORAGE_KEY } from '../utils/constants'

const BACKEND_HEALTH_CHECK_INTERVAL_MS = 30000
const DEFAULT_USER_PREFERENCES = Object.freeze({
  theme: 'dark',
  notificationsEnabled: true,
})

const AppContext = createContext(null)

function readUserPreferences() {
  if (typeof window === 'undefined') return { ...DEFAULT_USER_PREFERENCES }

  try {
    const storedPreferences = window.localStorage.getItem(USER_PREFERENCES_STORAGE_KEY)
    if (!storedPreferences) return { ...DEFAULT_USER_PREFERENCES }

    const parsedPreferences = JSON.parse(storedPreferences)
    if (!parsedPreferences || typeof parsedPreferences !== 'object' || Array.isArray(parsedPreferences)) {
      throw new TypeError('Saved user preferences must be an object.')
    }

    return { ...DEFAULT_USER_PREFERENCES, ...parsedPreferences }
  } catch (error) {
    console.warn('Unable to load saved user preferences; using defaults.', error)
    return { ...DEFAULT_USER_PREFERENCES }
  }
}

export function AppProvider({ children }) {
  const [backendStatus, setBackendStatus] = useState('checking')
  const [backendError, setBackendError] = useState(null)
  const [backendCheckedAt, setBackendCheckedAt] = useState(null)
  const [userPreferences, setUserPreferences] = useState(readUserPreferences)
  const [healthCheckVersion, setHealthCheckVersion] = useState(0)

  const refreshBackendStatus = useCallback(() => {
    setBackendStatus('checking')
    setHealthCheckVersion((version) => version + 1)
  }, [])

  const updateUserPreferences = useCallback((updates) => {
    setUserPreferences((currentPreferences) => {
      const nextPreferences = { ...currentPreferences, ...updates }

      if (typeof window !== 'undefined') {
        try {
          window.localStorage.setItem(
            USER_PREFERENCES_STORAGE_KEY,
            JSON.stringify(nextPreferences),
          )
        } catch (error) {
          console.error('Unable to save user preferences.', error)
        }
      }

      return nextPreferences
    })
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    let active = true
    let refreshTimer

    const checkBackend = async () => {
      try {
        await healthService.getHealth({ signal: controller.signal })
        if (active) {
          setBackendStatus('online')
          setBackendError(null)
          setBackendCheckedAt(new Date())
        }
      } catch (error) {
        if (!active || controller.signal.aborted) return
        setBackendStatus('offline')
        setBackendError(getUserFriendlyError(error))
        setBackendCheckedAt(new Date())
      } finally {
        if (active) {
          refreshTimer = setTimeout(
            refreshBackendStatus,
            BACKEND_HEALTH_CHECK_INTERVAL_MS,
          )
        }
      }
    }

    void checkBackend()

    return () => {
      active = false
      clearTimeout(refreshTimer)
      controller.abort()
    }
  }, [healthCheckVersion, refreshBackendStatus])

  const value = useMemo(
    () => ({
      backendStatus,
      backendError,
      backendCheckedAt,
      refreshBackendStatus,
      userPreferences,
      setUserPreferences: updateUserPreferences,
    }),
    [
      backendStatus,
      backendError,
      backendCheckedAt,
      refreshBackendStatus,
      userPreferences,
      updateUserPreferences,
    ],
  )

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>
}

export function useAppContext() {
  const context = useContext(AppContext)
  if (!context) {
    throw new Error('useAppContext must be used within an AppProvider.')
  }
  return context
}
