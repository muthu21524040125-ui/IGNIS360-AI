/**
 * Shared navigation contract for the IGNIS 360 AI dashboard.
 * Keep route paths here so Sidebar and App stay in sync.
 */
import {
  AudioLines,
  BarChart3,
  Compass,
  Database,
  FileText,
  Flame,
  Leaf,
  Radio,
  ScanLine,
  Shield,
  SlidersHorizontal,
  Sparkles,
  Trees,
  Waves,
} from 'lucide-react'

/** @typedef {{ path: string, label: string, icon: import('lucide-react').LucideIcon }} NavItem */
/** @typedef {{ label: string, items: NavItem[] }} NavGroup */

/** @type {NavGroup[]} */
export const navigation = [
  {
    label: 'Overview',
    items: [{ path: '/', label: 'Command Centre', icon: Compass }],
  },
  {
    label: 'Intelligence',
    items: [
      { path: '/forest', label: 'Forest Digital Twin', icon: Trees },
      { path: '/simulation', label: 'Wildfire Simulation', icon: Flame },
      { path: '/thermal', label: 'Thermal Intelligence', icon: ScanLine },
      { path: '/rgb', label: 'RGB Camera Intelligence', icon: Radio },
      { path: '/wildlife', label: 'Wildlife Recognition', icon: Leaf },
      { path: '/acoustic', label: 'Acoustic Intelligence', icon: AudioLines },
      { path: '/discovery', label: 'Unknown Species Discovery', icon: Sparkles },
      { path: '/ecosystem', label: 'Ecosystem Intelligence', icon: Waves },
    ],
  },
  {
    label: 'Operations',
    items: [
      { path: '/drone', label: 'Drone Command', icon: Compass },
      { path: '/rescue', label: 'Rescue Operations', icon: Shield },
    ],
  },
  {
    label: 'Workspace',
    items: [
      { path: '/datasets', label: 'Dataset Centre', icon: Database },
      { path: '/studio', label: 'AI Model Studio', icon: SlidersHorizontal },
      { path: '/analytics', label: 'Performance Analytics', icon: BarChart3 },
      { path: '/reports', label: 'Reports', icon: FileText },
    ],
  },
]

/**
 * Flattened lookup of every registered workspace route.
 * @returns {NavItem[]}
 */
export function allNavItems() {
  return navigation.flatMap((group) => group.items)
}
