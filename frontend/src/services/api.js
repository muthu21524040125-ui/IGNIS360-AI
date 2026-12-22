import axios from 'axios'
import {
  API_BASE_URL,
  API_TIMEOUT_MS,
  AUTH_TOKEN_STORAGE_KEY,
} from '../utils/constants'

export class ApiError extends Error {
  constructor(message, { status = null, code = null } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

export function getAuthToken() {
  if (typeof window === 'undefined') return null
  return window.localStorage.getItem(AUTH_TOKEN_STORAGE_KEY)
}

export function setAuthToken(token) {
  if (typeof window === 'undefined') return

  if (token) {
    window.localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, token)
  } else {
    clearAuthToken()
  }
}

export function clearAuthToken() {
  if (typeof window === 'undefined') return
  window.localStorage.removeItem(AUTH_TOKEN_STORAGE_KEY)
}

export function getUserFriendlyError(error) {
  if (axios.isCancel(error) || error?.name === 'AbortError') {
    return 'This request was canceled.'
  }

  if (error instanceof ApiError) return error.message

  const status = error?.response?.status
  const responseMessage =
    error?.response?.data?.detail || error?.response?.data?.message

  if (typeof responseMessage === 'string' && responseMessage.trim()) {
    return responseMessage
  }

  if (error?.code === 'ECONNABORTED' || error?.code === 'ETIMEDOUT') {
    return 'The request took too long. Please try again.'
  }

  if (status === 401) return 'Your session has expired. Please sign in again.'
  if (status === 403) return 'You do not have permission to do that.'
  if (status === 404) return 'The requested information could not be found.'
  if (status === 429) return 'Too many requests. Please wait a moment and try again.'
  if (status >= 500) return 'The service is temporarily unavailable. Please try again.'
  if (status) return 'The request could not be completed. Please try again.'

  return 'Unable to connect to the service. Check your connection and try again.'
}

function normalizeApiError(error) {
  if (axios.isCancel(error)) return error

  return new ApiError(getUserFriendlyError(error), {
    status: error?.response?.status ?? null,
    code: error?.code ?? null,
  })
}

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: API_TIMEOUT_MS,
  headers: {
    Accept: 'application/json',
    'Content-Type': 'application/json',
  },
})

api.interceptors.request.use(
  (config) => {
    const token = getAuthToken()
    if (token) config.headers.Authorization = `Bearer ${token}`
    return config
  },
  (error) => Promise.reject(normalizeApiError(error)),
)

api.interceptors.response.use(
  (response) => response,
  (error) => Promise.reject(normalizeApiError(error)),
)

export { api }
export default api
