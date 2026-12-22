import { Component } from 'react'
import { TriangleAlert } from 'lucide-react'

/**
 * Catches render errors so a single workspace failure cannot blank the shell.
 */
export class ErrorBoundary extends Component {
  /** @param {{ children: import('react').ReactNode, fallbackTitle?: string }} props */
  constructor(props) {
    super(props)
    this.state = { hasError: false, message: '' }
  }

  /** @param {Error} error */
  static getDerivedStateFromError(error) {
    return { hasError: true, message: error.message || 'Unexpected interface error' }
  }

  /**
   * @param {Error} error
   * @param {import('react').ErrorInfo} info
   */
  componentDidCatch(error, info) {
    console.error('IGNIS 360 UI error', error, info)
  }

  render() {
    if (this.state.hasError) {
      return (
        <div
          role="alert"
          className="m-6 rounded-2xl border border-rose-500/30 bg-rose-500/10 p-8 text-slate-100"
        >
          <TriangleAlert className="mb-3 h-6 w-6 text-rose-400" aria-hidden="true" />
          <h2 className="text-lg font-semibold">{this.props.fallbackTitle || 'This workspace failed to load'}</h2>
          <p className="mt-2 text-sm text-slate-300">{this.state.message}</p>
          <button
            type="button"
            className="mt-5 rounded-lg bg-slate-100 px-4 py-2 text-sm font-medium text-slate-950 transition hover:bg-white"
            onClick={() => this.setState({ hasError: false, message: '' })}
          >
            Try again
          </button>
        </div>
      )
    }

    return this.props.children
  }
}
