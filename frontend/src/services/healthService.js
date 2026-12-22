import axios from 'axios'
import api from './api'
import { API_ENDPOINTS, API_TIMEOUT_MS } from '../utils/constants'

const MAX_ATTEMPTS = 3
const RETRY_DELAY_MS = 500

function createAbortError() {
  return new DOMException('The operation was aborted.', 'AbortError')
}

function waitForRetry(delayMs, signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(signal.reason || createAbortError())
      return
    }

    const timeoutId = setTimeout(() => {
      signal?.removeEventListener('abort', handleAbort)
      resolve()
    }, delayMs)

    function handleAbort() {
      clearTimeout(timeoutId)
      signal.removeEventListener('abort', handleAbort)
      reject(signal.reason || createAbortError())
    }

    signal?.addEventListener('abort', handleAbort, { once: true })
  })
}

function shouldRetry(error) {
  if (axios.isCancel(error) || error?.name === 'AbortError') return false

  const status = error?.status ?? error?.response?.status
  return !status || status >= 500 || status === 408 || status === 429
}

export async function getHealth({ signal, timeout = API_TIMEOUT_MS } = {}) {
  let lastError

  for (let attempt = 1; attempt <= MAX_ATTEMPTS; attempt += 1) {
    try {
      const response = await api.get(API_ENDPOINTS.HEALTH, { signal, timeout })
      return response.data
    } catch (error) {
      lastError = error
      if (attempt === MAX_ATTEMPTS || !shouldRetry(error)) throw error
      await waitForRetry(RETRY_DELAY_MS * attempt, signal)
    }
  }

  throw lastError
}

export const checkHealth = getHealth

const healthService = { getHealth, checkHealth }
export default healthService
