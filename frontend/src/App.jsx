import { useState } from 'react'
import './App.css'
import { analyzeRepository } from './services/api'
function App() {
  const [repoUrl, setRepoUrl] = useState('')
  const [analysis, setAnalysis] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function handleAnalyze() {
    if (!repoUrl.trim()) {
      setError('Please enter a GitHub repository URL')
      return
    }

    try {
      setLoading(true)
      setError('')
      setAnalysis(null)

      const result = await analyzeRepository(repoUrl)

      setAnalysis(result)

      console.log('Analysis result:', result)
    } catch (err) {
      setError(err.message)
      console.error('Analysis failed:', err)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="app-layout">

      {/* Sidebar */}
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">C</div>
          <span>codescribe<span className="brand-ai">.ai</span></span>
        </div>

        <div className="sidebar-section">
          <p className="sidebar-label">WORKSPACE</p>

          <a className="nav-item active" href="#">
            <span>⌂</span>
            Overview
          </a>

          <a className="nav-item" href="#">
            <span>⌘</span>
            Analyze repository
          </a>

          <a className="nav-item" href="#">
            <span>◷</span>
            Recent analyses
          </a>
        </div>

        <div className="sidebar-bottom">
          <div className="user-avatar">CS</div>
          <div>
            <p className="user-name">Developer</p>
            <p className="user-plan">Personal workspace</p>
          </div>
        </div>
      </aside>

      {/* Main content */}
      <main className="main-content">
        <header className="topbar">
          <span>Workspace / Overview</span>
          <span className="system-status">
            <span className="status-dot"></span>
            Analysis engine ready
          </span>
        </header>

        <section className="welcome-section">
          <p className="eyebrow">CODE INTELLIGENCE PLATFORM</p>

          <h1>
            Understand any codebase.
            <br />
            <span>Without reading every line.</span>
          </h1>

          <p className="welcome-description">
            Connect a GitHub repository and uncover its architecture,
            technologies, dependencies and code structure.
          </p>

          {/* Repository input - API integration comes next */}
          <div className="repository-box">
            <div className="input-icon">⌘</div>

            <input
  id="repoUrl"
  name="repoUrl"
  type="url"
  placeholder="Paste a GitHub repository URL..."
  aria-label="GitHub repository URL"
  value={repoUrl}
  onChange={(event) => setRepoUrl(event.target.value)}
/>

            <button
  type="button"
  onClick={handleAnalyze}
  disabled={loading}
>
  {loading ? 'Analyzing...' : 'Analyze repository'}
  {!loading && <span> →</span>}
</button>
          </div>

          {error && <p className="error-message">{error}</p>}

          <p className="input-hint">
            Public GitHub repositories · No installation required
          </p>
        </section>

        <section className="empty-state">
          <div className="empty-icon">⌘</div>
          <h2>Your next codebase, decoded.</h2>
          <p>
            Repository insights will appear here once you run your
            first analysis.
          </p>
        </section>

        <footer className="footer">
          <span>CodeScribe AI</span>
          <span>Evidence-based code intelligence</span>
        </footer>
      </main>
    </div>
  )
}

export default App