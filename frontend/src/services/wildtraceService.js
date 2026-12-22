import api from './api'
import { WEBSOCKET_BASE_URL } from '../utils/constants'

const BASE = '/api/wildtrace'

function dataOf(response) {
  return response.data
}

export async function getObservations(params = {}, { signal } = {}) {
  return dataOf(await api.get(`${BASE}/observations`, { params, signal }))
}

export async function detectSpecies(file, location = {}, { signal } = {}) {
  const form = new FormData()
  form.append('file', file)
  if (Number.isFinite(location.x)) form.append('x', String(location.x))
  if (Number.isFinite(location.y)) form.append('y', String(location.y))
  return dataOf(await api.post(`${BASE}/detect`, form, {
    signal,
    headers: { 'Content-Type': 'multipart/form-data' },
  }))
}

export async function getTracks(params = {}, { signal } = {}) {
  return dataOf(await api.get(`${BASE}/tracks`, { params, signal }))
}

export async function getAcousticEvents(params = {}, { signal } = {}) {
  return dataOf(await api.get(`${BASE}/acoustic`, { params, signal }))
}

export async function analyzeAcoustic(file, location = {}, { signal } = {}) {
  const form = new FormData()
  form.append('file', file)
  if (Number.isFinite(location.x)) form.append('x', String(location.x))
  if (Number.isFinite(location.y)) form.append('y', String(location.y))
  return dataOf(await api.post(`${BASE}/acoustic/analyze`, form, {
    signal,
    headers: { 'Content-Type': 'multipart/form-data' },
  }))
}

export async function getEvacuationCorridors({ signal } = {}) {
  return dataOf(await api.get(`${BASE}/evacuation-corridors`, { signal }))
}

export async function predictEvacuationCorridors(parameters, { signal } = {}) {
  return dataOf(await api.post(`${BASE}/evacuation-corridors/predict`, parameters, { signal }))
}

export async function getSpeciesAtRisk(parameters, { signal } = {}) {
  return dataOf(await api.post(`${BASE}/species-at-risk`, parameters, { signal }))
}

export async function createSyntheticDemo(parameters = {}, { signal } = {}) {
  return dataOf(await api.post(`${BASE}/synthetic-data`, parameters, { signal }))
}

export function getObservationWebSocketUrl() {
  return new URL('/ws/wildtrace/observations', WEBSOCKET_BASE_URL).toString()
}

const wildtraceService = {
  getObservations,
  detectSpecies,
  getTracks,
  getAcousticEvents,
  analyzeAcoustic,
  getEvacuationCorridors,
  predictEvacuationCorridors,
  getSpeciesAtRisk,
  createSyntheticDemo,
  getObservationWebSocketUrl,
}

export default wildtraceService
