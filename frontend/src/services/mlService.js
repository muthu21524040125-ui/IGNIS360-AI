import api from './api'

const BASE = '/api/ml'

export async function uploadDataset(file, dataType = 'tabular', { signal } = {}) {
  const form = new FormData()
  form.append('file', file)
  return (await api.post(`${BASE}/datasets/upload`, form, {
    params: { data_type: dataType },
    signal,
    headers: { 'Content-Type': 'multipart/form-data' },
  })).data
}

export async function getDatasets({ signal } = {}) {
  return (await api.get(`${BASE}/datasets`, { signal })).data
}

export async function getDataset(id, { signal } = {}) {
  return (await api.get(`${BASE}/datasets/${id}`, { signal })).data
}

export async function splitDataset(id, payload = {}, { signal } = {}) {
  return (await api.post(`${BASE}/datasets/${id}/split`, payload, { signal })).data
}

export async function getModels({ signal } = {}) {
  return (await api.get(`${BASE}/models`, { signal })).data
}

export async function trainModel(payload, { signal } = {}) {
  return (await api.post(`${BASE}/models/train`, payload, { signal })).data
}

export async function getTrainingStatus(id, { signal } = {}) {
  return (await api.get(`${BASE}/training/${id}`, { signal })).data
}

export async function compareModels({ signal } = {}) {
  return (await api.get(`${BASE}/models/compare`, { signal })).data
}

export async function evaluateModel(modelId, datasetId, { signal } = {}) {
  return (await api.post(`${BASE}/models/${modelId}/evaluate`, null, {
    params: { dataset_id: datasetId },
    signal,
  })).data
}

export async function getEvaluations({ signal } = {}) {
  return (await api.get(`${BASE}/evaluations`, { signal })).data
}

export async function planResources(payload, { signal } = {}) {
  return (await api.post(`${BASE}/resources/plan`, payload, { signal })).data
}

export async function trainQPolicy(payload, { signal } = {}) {
  return (await api.post(`${BASE}/resources/train-q-policy`, payload, { signal })).data
}

export async function getResourcePolicies({ signal } = {}) {
  return (await api.get(`${BASE}/resources/policies`, { signal })).data
}

export async function getSystemReadiness({ signal } = {}) {
  return (await api.get(`${BASE}/system/readiness`, { signal })).data
}

export async function createDatabaseBackup({ signal } = {}) {
  return (await api.post(`${BASE}/system/backup`, {}, { signal })).data
}

export async function getDatabaseBackups({ signal } = {}) {
  return (await api.get(`${BASE}/system/backups`, { signal })).data
}

export async function downloadDatabaseBackup(backupId, { signal } = {}) {
  return (await api.get(`${BASE}/system/backups/${backupId}/download`, {
    responseType: 'blob',
    signal,
  })).data
}

const mlService = {
  uploadDataset,
  getDatasets,
  getDataset,
  splitDataset,
  getModels,
  trainModel,
  getTrainingStatus,
  compareModels,
  evaluateModel,
  getEvaluations,
  planResources,
  trainQPolicy,
  getResourcePolicies,
  getSystemReadiness,
  createDatabaseBackup,
  getDatabaseBackups,
  downloadDatabaseBackup,
}

export default mlService
