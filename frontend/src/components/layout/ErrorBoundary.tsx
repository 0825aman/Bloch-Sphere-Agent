/**
 * React ErrorBoundary — prevents isolated canvas/3D/panel exceptions from
 * taking down the entire QubitLab workspace.
 */

import { Component, type ErrorInfo, type ReactNode } from 'react'

interface Props {
  children: ReactNode
  fallbackTitle?: string
}

interface State {
  hasError: boolean
  message: string
}

export default class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false, message: '' }

  static getDerivedStateFromError(error: Error): State {
    return {
      hasError: true,
      message: error.message || 'An unexpected rendering error occurred.',
    }
  }

  componentDidCatch(_error: Error, _info: ErrorInfo): void {
    // Keep console surface minimal; structured logs belong on backend
  }

  private handleReset = () => {
    this.setState({ hasError: false, message: '' })
  }

  render() {
    if (this.state.hasError) {
      return (
        <div
          role="alert"
          className="flex flex-col items-center justify-center p-4 text-center border border-ql-red/40 bg-ql-red/10 rounded text-xs space-y-2 m-2"
        >
          <div className="font-semibold text-ql-red">
            {this.props.fallbackTitle ?? 'Panel Encountered an Error'}
          </div>
          <div className="text-ql-text-muted max-w-md">{this.state.message}</div>
          <button
            type="button"
            onClick={this.handleReset}
            className="nav-btn text-[11px] py-1 px-3"
          >
            Recover View
          </button>
        </div>
      )
    }
    return this.props.children
  }
}
