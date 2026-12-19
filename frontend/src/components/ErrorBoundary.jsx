import { Component } from 'react'

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { error: null }
  }

  static getDerivedStateFromError(error) {
    return { error }
  }

  componentDidCatch(error, errorInfo) {
    console.error('FIRELINE view error:', error, errorInfo)
  }

  handleRecover = () => {
    this.setState({ error: null })
    if (typeof this.props.onReset === 'function') {
      this.props.onReset()
    }
  }

  render() {
    if (this.state.error) {
      return (
        <section className="error-fallback" role="alert">
          <div className="error-fallback-inner">
            <h2>View failed to render</h2>
            <p className="error-fallback-msg">
              {this.state.error?.message || 'An unexpected rendering error occurred.'}
            </p>
            <div className="error-fallback-actions">
              <button className="fl-btn primary" onClick={this.handleRecover}>
                Retry view
              </button>
              <button className="fl-btn" onClick={() => window.location.reload()}>
                Reload application
              </button>
            </div>
          </div>
        </section>
      )
    }

    return this.props.children
  }
}
