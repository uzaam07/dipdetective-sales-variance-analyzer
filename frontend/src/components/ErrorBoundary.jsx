import { Component } from 'react'

// If a screen crashes, show a calm message instead of a blank page.
export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { failed: false }
  }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    if (!this.state.failed) return this.props.children
    return (
      <main className="page narrow" id="main">
        <h1 className="page-title">Something went wrong</h1>
        <p className="lead">Your saved analyses are safe. Reload the page to carry on.</p>
        <button type="button" className="button" onClick={() => window.location.reload()}>
          Reload the page
        </button>
      </main>
    )
  }
}
