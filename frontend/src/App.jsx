import { Navigate, Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { ErrorBoundary } from './components/ErrorBoundary'
import CommandCentre from './pages/CommandCentre'
import ForestDigitalTwin from './pages/ForestDigitalTwin'
import WildFireSimulation from './pages/WildFireSimulation'
import NotFound from './pages/NotFound'
import SensorWorkspace from './pages/SensorWorkspace'
import UnknownSpeciesDiscovery from './pages/UnknownSpeciesDiscovery'
import EcosystemIntelligence from './pages/EcosystemIntelligence'
import WildlifeRecognition from './pages/WildlifeRecognition'
import AcousticIntelligence from './pages/AcousticIntelligence'
import DroneCommand from './pages/DroneCommand'
import RescueOperations from './pages/RescueOperations'
import DatasetCentre from './pages/DatasetCentre'
import ModelStudio from './pages/ModelStudio'
import PerformanceAnalytics from './pages/PerformanceAnalytics'

/**
 * Route table for the IGNIS 360 AI dashboard.
 */
export default function App() {
  return (
    <ErrorBoundary>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<CommandCentre />} />
          <Route path="forest" element={<ForestDigitalTwin />} />
          <Route path="simulation" element={<WildFireSimulation />} />
          <Route path="thermal" element={<SensorWorkspace mode="thermal" />} />
          <Route path="rgb" element={<SensorWorkspace mode="rgb" />} />
          <Route path="wildlife" element={<WildlifeRecognition />} />
          <Route path="acoustic" element={<AcousticIntelligence />} />
          <Route path="discovery" element={<UnknownSpeciesDiscovery />} />
          <Route path="ecosystem" element={<EcosystemIntelligence />} />
          <Route path="drone" element={<DroneCommand />} />
          <Route path="rescue" element={<RescueOperations />} />
          <Route path="datasets" element={<DatasetCentre />} />
          <Route path="studio" element={<ModelStudio />} />
          <Route path="analytics" element={<PerformanceAnalytics />} />
          <Route path="reports" element={<PerformanceAnalytics />} />
          <Route path="home" element={<Navigate to="/" replace />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </ErrorBoundary>
  )
}
