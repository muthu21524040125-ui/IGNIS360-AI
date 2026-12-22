import api from './api'
import { WEBSOCKET_BASE_URL } from '../utils/constants'

const SIMULATION_ENDPOINT = '/api/ignis/simulation'

function unwrap(response) {
  return response.data
}

export function normalizeSimulationUpdate(payload) {
  return {
    ...payload,
    simulationId: payload.simulation_id,
    fireStateGrid: payload.fire_state_grid || [],
    fireIntensityGrid: payload.fire_intensity_grid || [],
    metrics: payload.metrics || {},
  }
}

export async function createSimulation(config, { signal } = {}) {
  const response = await api.post(`${SIMULATION_ENDPOINT}/create`, config, { signal })
  return normalizeSimulationUpdate(unwrap(response))
}

export async function startSimulation(simulationId, speedMultiplier = 1, { signal } = {}) {
  const response = await api.post(
    `${SIMULATION_ENDPOINT}/start`,
    { simulation_id: simulationId, speed_multiplier: speedMultiplier },
    { signal },
  )
  return normalizeSimulationUpdate(unwrap(response))
}

export async function pauseSimulation(simulationId, { signal } = {}) {
  const response = await api.post(
    `${SIMULATION_ENDPOINT}/pause`,
    { simulation_id: simulationId },
    { signal },
  )
  return normalizeSimulationUpdate(unwrap(response))
}

export async function resumeSimulation(simulationId, speedMultiplier = 1, { signal } = {}) {
  const response = await api.post(
    `${SIMULATION_ENDPOINT}/resume`,
    { simulation_id: simulationId, speed_multiplier: speedMultiplier },
    { signal },
  )
  return normalizeSimulationUpdate(unwrap(response))
}

export async function resetSimulation(simulationId, { signal } = {}) {
  const response = await api.post(
    `${SIMULATION_ENDPOINT}/reset`,
    { simulation_id: simulationId },
    { signal },
  )
  return normalizeSimulationUpdate(unwrap(response))
}

export async function getSimulationStatus(simulationId, { signal } = {}) {
  const response = await api.get(`${SIMULATION_ENDPOINT}/status`, {
    params: { simulation_id: simulationId },
    signal,
  })
  return normalizeSimulationUpdate(unwrap(response))
}

export async function getSimulationMetrics(simulationId, { signal } = {}) {
  const response = await api.get(`${SIMULATION_ENDPOINT}/metrics`, {
    params: { simulation_id: simulationId },
    signal,
  })
  return unwrap(response)
}

export async function setSimulationSpeed(simulationId, speedMultiplier, { signal } = {}) {
  const response = await api.post(
    `${SIMULATION_ENDPOINT}/speed`,
    { simulation_id: simulationId, speed_multiplier: speedMultiplier },
    { signal },
  )
  return normalizeSimulationUpdate(unwrap(response))
}

export async function deploySuppression(
  simulationId,
  cells,
  effectiveness,
  { signal } = {},
) {
  const response = await api.post(
    `${SIMULATION_ENDPOINT}/suppress`,
    {
      simulation_id: simulationId,
      cells: cells.map(({ row, col }) => ({ row, col })),
      effectiveness,
    },
    { signal },
  )
  return normalizeSimulationUpdate(unwrap(response))
}

export async function getScenarios(simulationId, { signal } = {}) {
  const response = await api.get(`${SIMULATION_ENDPOINT}/scenarios`, {
    params: { simulation_id: simulationId },
    signal,
  })
  return normalizeScenarios(unwrap(response).scenarios)
}

export async function runScenarios(simulationId, maxSteps = 300, { signal } = {}) {
  const response = await api.post(
    `${SIMULATION_ENDPOINT}/scenarios/run`,
    { simulation_id: simulationId, max_steps: maxSteps },
    { signal },
  )
  return normalizeScenarios(unwrap(response).scenarios)
}

export function normalizeScenarios(scenarios = []) {
  return scenarios.map((scenario) => ({
    ...scenario,
    results: scenario.results || {},
    burnedAreaPercent: scenario.results?.burned_area_percent ?? 0,
    containmentSteps: scenario.results?.time_to_containment_steps ?? null,
    resourceEfficiency:
      scenario.results?.resource_consumption > 0
        ? scenario.results.protected_area_percent /
          scenario.results.resource_consumption
        : null,
  }))
}

export function getSimulationWebSocketUrl(simulationId) {
  const url = new URL(
    `/ws/ignis/simulation/${encodeURIComponent(simulationId)}`,
    WEBSOCKET_BASE_URL,
  )
  return url.toString()
}

const ignisService = {
  createSimulation,
  startSimulation,
  pauseSimulation,
  resumeSimulation,
  resetSimulation,
  getSimulationStatus,
  getSimulationMetrics,
  setSimulationSpeed,
  deploySuppression,
  getScenarios,
  runScenarios,
  getSimulationWebSocketUrl,
  normalizeSimulationUpdate,
  normalizeScenarios,
}

export default ignisService
