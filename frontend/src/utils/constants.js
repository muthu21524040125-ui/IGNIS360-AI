export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
export const API_TIMEOUT_MS = 10000

export const API_ENDPOINTS = Object.freeze({
  HEALTH: '/api/health',
})

export const WEBSOCKET_BASE_URL =
  import.meta.env.VITE_WEBSOCKET_BASE_URL || 'ws://localhost:8000'
export const WEBSOCKET_ENDPOINTS = Object.freeze({
  TELEMETRY: '/ws',
})

export const AUTH_TOKEN_STORAGE_KEY = 'ignis360-auth-token'
export const USER_PREFERENCES_STORAGE_KEY = 'ignis360-user-preferences'

export const COLORS = Object.freeze({
  background: '#020617',
  panel: '#0b1220',
  border: '#1e293b',
  text: '#e2e8f0',
  muted: '#94a3b8',
  emerald: '#10b981',
  amber: '#f59e0b',
  blue: '#3b82f6',
  error: '#f87171',
})

export const ANIMATION_DURATIONS_MS = Object.freeze({
  fast: 150,
  standard: 300,
  slow: 500,
})

export const FEATURE_FLAGS = Object.freeze({
  authentication: false,
  backendHealthChecks: true,
  realtimeTelemetry: false,
})
