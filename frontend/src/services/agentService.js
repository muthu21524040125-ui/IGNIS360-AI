import api from './api'

const BASE = '/api/agents'

export async function getAgentStatus({ signal } = {}) {
  return (await api.get(`${BASE}/status`, { signal })).data
}

export async function dispatchAgentTask(payload, { signal } = {}) {
  return (await api.post(`${BASE}/dispatch`, payload, { signal })).data
}

export async function advanceAgents({ signal } = {}) {
  return (await api.post(`${BASE}/advance`, {}, { signal })).data
}

export async function updateAgentHazards(blocked_cells, simulation_id, { signal } = {}) {
  return (await api.post(`${BASE}/hazards`, { blocked_cells, simulation_id }, { signal })).data
}

export async function suppressFromAgentTask(task_id, effectiveness = 0.8, { signal } = {}) {
  return (await api.post(`${BASE}/suppress`, { task_id, effectiveness }, { signal })).data
}

export async function completeAgentTask(taskId, { signal } = {}) {
  return (await api.post(`${BASE}/tasks/${taskId}/complete`, {}, { signal })).data
}

export async function getAgentStrategies({ signal } = {}) {
  return (await api.get(`${BASE}/strategies`, { signal })).data
}

const agentService = {
  getAgentStatus,
  dispatchAgentTask,
  advanceAgents,
  updateAgentHazards,
  suppressFromAgentTask,
  completeAgentTask,
  getAgentStrategies,
}

export default agentService
