import api from './api'

const BASE = '/api/discovery'

function dataOf(response) {
  return response.data
}

export async function getUnknownSpecies({ signal } = {}) {
  return dataOf(await api.get(`${BASE}/unknown-species`, { signal }))
}

export async function getAnomalies({ signal } = {}) {
  return dataOf(await api.get(`${BASE}/anomalies`, { signal }))
}

export async function getNovelCalls({ signal } = {}) {
  return dataOf(await api.get(`${BASE}/novel-calls`, { signal }))
}

export async function getEcosystemStatus({ signal } = {}) {
  return dataOf(await api.get(`${BASE}/ecosystem-status`, { signal }))
}

export async function classifyUnknown(payload, { signal } = {}) {
  return dataOf(await api.post(`${BASE}/classify-unknown`, payload, { signal }))
}

export async function submitHumanLabel(id, payload, { signal } = {}) {
  return dataOf(await api.post(`${BASE}/unknown-species/${id}/label`, payload, { signal }))
}

export async function analyzeBehavior(payload = {}, { signal } = {}) {
  return dataOf(await api.post(`${BASE}/analyze-behavior`, payload, { signal }))
}

export async function analyzeNovelAcoustics({ signal } = {}) {
  return dataOf(await api.post(`${BASE}/analyze-acoustics`, {}, { signal }))
}

export async function analyzeEcosystem(payload, { signal } = {}) {
  return dataOf(await api.post(`${BASE}/analyze-ecosystem`, payload, { signal }))
}

export async function getResearchSummary({ signal } = {}) {
  return dataOf(await api.get(`${BASE}/research-summary`, { signal }))
}

const discoveryService = {
  getUnknownSpecies,
  getAnomalies,
  getNovelCalls,
  getEcosystemStatus,
  classifyUnknown,
  submitHumanLabel,
  analyzeBehavior,
  analyzeNovelAcoustics,
  analyzeEcosystem,
  getResearchSummary,
}

export default discoveryService
