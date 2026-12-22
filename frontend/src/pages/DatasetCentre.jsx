import ModelWorkspace from './ModelWorkspace'
import FirelineDatasetWorkspace from '../components/FirelineDatasetWorkspace'

export default function DatasetCentre() {
  return (
    <div className="mx-auto max-w-[1500px] space-y-5 pb-10">
      <FirelineDatasetWorkspace />
      <ModelWorkspace title="Local Dataset & Model Workspace" mode="datasets" />
    </div>
  )
}
