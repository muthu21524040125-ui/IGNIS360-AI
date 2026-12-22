import api from './api'

const BASE = '/api/datasets'

export async function listFirelineDatasets({ signal } = {}) {
  return (await api.get(BASE, { signal })).data
}

export async function getFirelineMetadata(datasetId, { signal } = {}) {
  return (await api.get(`${BASE}/${encodeURIComponent(datasetId)}/metadata`, { signal })).data
}

export async function getDataQuality(datasetId, checkpointNum, { signal } = {}) {
  return (await api.get(`${BASE}/${encodeURIComponent(datasetId)}/quality`, {
    params: checkpointNum == null ? undefined : { checkpoint_num: checkpointNum },
    signal,
  })).data
}

export async function getDataCoverage(datasetId, sensorType, checkpointNum, { signal } = {}) {
  return (await api.get(`${BASE}/${encodeURIComponent(datasetId)}/coverage`, {
    params: {
      ...(sensorType ? { sensor_type: sensorType } : {}),
      ...(checkpointNum == null ? {} : { checkpoint_num: checkpointNum }),
    },
    signal,
  })).data
}

export async function getDataConflicts(datasetId, checkpointNum, { signal } = {}) {
  return (await api.get(`${BASE}/${encodeURIComponent(datasetId)}/conflicts`, {
    params: {
      limit: 100,
      ...(checkpointNum == null ? {} : { checkpoint_num: checkpointNum }),
    },
    signal,
  })).data
}

export async function getDatasetCheckpoints(datasetId, { signal } = {}) {
  return (await api.get(`${BASE}/${encodeURIComponent(datasetId)}/checkpoints`, { signal })).data
}

export async function getCheckpointObservations(datasetId, checkpoint, { signal } = {}) {
  return (await api.get(
    `${BASE}/${encodeURIComponent(datasetId)}/checkpoint/${checkpoint}/observations`,
    { params: { limit: 100 }, signal },
  )).data
}

export async function loadBlindCheckpoint(datasetId, checkpoint, { signal } = {}) {
  return (await api.post(
    `${BASE}/${encodeURIComponent(datasetId)}/checkpoint/${checkpoint}/load`,
    {},
    { signal },
  )).data
}

export async function validateFirelineDataset(datasetId, { signal } = {}) {
  return (await api.post(`${BASE}/${encodeURIComponent(datasetId)}/validate`, {}, { signal })).data
}

export async function preprocessFirelineDataset(datasetId, { signal } = {}) {
  return (await api.post(`${BASE}/${encodeURIComponent(datasetId)}/preprocess`, {}, { signal })).data
}

export async function uploadFirelineFiles(datasetId, resource, files, { signal } = {}) {
  const form = new FormData()
  form.append('dataset_id', datasetId)
  form.append('resource', resource)
  Array.from(files).forEach((file) => form.append('files', file))
  return (await api.post(`${BASE}/upload`, form, {
    signal,
    headers: { 'Content-Type': 'multipart/form-data' },
  })).data
}

export async function exportFirelineDataset(
  datasetId,
  resource,
  format = 'csv',
  checkpointNum,
  { signal } = {},
) {
  return (await api.post(
    `${BASE}/${encodeURIComponent(datasetId)}/export`,
    null,
    {
      params: {
        resource,
        format,
        ...(checkpointNum == null ? {} : { checkpoint_num: checkpointNum }),
      },
      responseType: 'blob',
      signal,
    },
  )).data
}

const datasetService = {
  listFirelineDatasets,
  getFirelineMetadata,
  getDataQuality,
  getDataCoverage,
  getDataConflicts,
  getDatasetCheckpoints,
  getCheckpointObservations,
  loadBlindCheckpoint,
  validateFirelineDataset,
  preprocessFirelineDataset,
  uploadFirelineFiles,
  exportFirelineDataset,
}

export default datasetService
