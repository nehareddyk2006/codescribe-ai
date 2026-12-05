import { useState } from 'react'
import './App.css'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import {
  analyzeRepository,
  askRepository,
  downloadReport,
  downloadReadme,
} from './services/api'
function MarkdownContent({ children }) {
  return (
    <div className="markdown-content">
      <ReactMarkdown remarkPlugins={[remarkGfm]}>
        {children || ''}
      </ReactMarkdown>
    </div>
  )
}
function DataPanel({ title, data }) {
  return (
    <section className="data-panel">
      <h3>{title}</h3>
      <pre>
        {typeof data === 'string'
          ? data
          : JSON.stringify(data ?? {}, null, 2)}
      </pre>
    </section>
  )
}

function App() {
  const [repoUrl, setRepoUrl] = useState('')
  const [analysis, setAnalysis] = useState(null)

  const [activeTab, setActiveTab] = useState('overview')

  const [loading, setLoading] = useState(false)
  const [asking, setAsking] = useState(false)
  const [downloading, setDownloading] = useState(false)

  const [question, setQuestion] = useState('')
  const [messages, setMessages] = useState([])

  const [error, setError] = useState('')
  async function handleDownloadReadme() {
    if (!analysis) return

    try {
      setError('')
      await downloadReadme(analysis)
    } catch (err) {
      setError(err.message || 'README download failed.')
    }
  }

  async function handleAnalyze(event) {
    event.preventDefault()

    if (!repoUrl.trim()) {
      setError('Please enter a GitHub repository URL.')
      return
    }

    try {
      setLoading(true)
      setError('')
      setAnalysis(null)
      setMessages([])
      setActiveTab('overview')

      const result = await analyzeRepository(repoUrl.trim())

      setAnalysis(result)
    } catch (err) {
      setError(err.message || 'Repository analysis failed.')
    } finally {
      setLoading(false)
    }
  }

  async function handleAsk(event) {
    event.preventDefault()

    if (!question.trim() || !analysis?.analysis_id) return

    const submittedQuestion = question.trim()

    try {
      setAsking(true)
      setError('')
      setQuestion('')

      setMessages((previous) => [
        ...previous,
        { role: 'user', content: submittedQuestion },
      ])

      const result = await askRepository(
        analysis.analysis_id,
        submittedQuestion
      )

      setMessages((previous) => [
        ...previous,
        {
          role: 'assistant',
          content: result.answer,
          sources: result.sources || [],
        },
      ])
    } catch (err) {
      setError(err.message || 'Unable to answer your question.')
    } finally {
      setAsking(false)
    }
  }

  async function handleDownload() {
    if (!analysis) return

    try {
      setDownloading(true)
      setError('')
      await downloadReport(analysis)
    } catch (err) {
      setError(err.message || 'PDF generation failed.')
    } finally {
      setDownloading(false)
    }
  }

  const repository = analysis?.repository || {}

  return (
    <div className="app-layout">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">C</div>
          <span>
            codescribe<span className="brand-ai">.ai</span>
          </span>
        </div>

        <div className="sidebar-section">
          <p className="sidebar-label">WORKSPACE</p>

          <button
            className={`nav-item ${activeTab === 'overview' ? 'active' : ''}`}
            onClick={() => setActiveTab('overview')}
          >
            <span>⌂</span> Overview
          </button>

          <button
            className={`nav-item ${activeTab === 'documentation' ? 'active' : ''}`}
            onClick={() => setActiveTab('documentation')}
            disabled={!analysis}
          >
            <span>▤</span> Documentation
          </button>

          <button
            className={`nav-item ${activeTab === 'ask' ? 'active' : ''}`}
            onClick={() => setActiveTab('ask')}
            disabled={!analysis}
          >
            <span>✳</span> Ask AI
          </button>
        </div>

        <div className="sidebar-bottom">
          <div className="user-avatar">CS</div>
          <div>
            <p className="user-name">Developer</p>
            <p className="user-plan">Personal workspace</p>
          </div>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <span>Workspace / {activeTab}</span>

          <span className="system-status">
            <span className="status-dot" />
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

          <form className="repository-box" onSubmit={handleAnalyze}>
            <div className="input-icon">⌘</div>

            <input
              type="url"
              placeholder="Paste a GitHub repository URL..."
              aria-label="GitHub repository URL"
              value={repoUrl}
              onChange={(event) => setRepoUrl(event.target.value)}
              required
            />

            <button type="submit" disabled={loading}>
              {loading ? 'Analyzing...' : 'Analyze repository'}
              {!loading && <span> →</span>}
            </button>
          </form>

          <p className="input-hint">
            Public GitHub repositories · No installation required
          </p>

          {loading && (
            <div className="loading-panel">
              <div className="loader" />
              <div>
                <strong>Understanding your repository...</strong>
                <p>
                  Extracting files, analyzing architecture and generating
                  documentation. This may take a little while.
                </p>
              </div>
            </div>
          )}

          {error && <p className="error-message">{error}</p>}
        </section>

        {!analysis && !loading && (
          <section className="empty-state">
            <div className="empty-icon">⌘</div>
            <h2>Your next codebase, decoded.</h2>
            <p>
              Repository insights, technical documentation and AI-powered
              answers will appear here after your first analysis.
            </p>
          </section>
        )}

        {analysis && (
          <section className="results-section">
            <div className="repository-heading">
              <div>
                <p className="eyebrow">ANALYSIS COMPLETE</p>
                <h2>{repository.full_name || 'Repository'}</h2>
                <p className="repository-description">
                  {repository.description || 'No repository description available.'}
                </p>
              </div>

              <div className="export-actions">
                <button
                  className="export-button"
                  onClick={handleDownloadReadme}
                >
                  ↓ README.md
                </button>

                <button
                  className="export-button primary"
                  onClick={handleDownload}
                  disabled={downloading}
                >
                  {downloading ? 'Generating PDF...' : '↓ README.pdf'}
                </button>
              </div>
            </div>

            <div className="tab-bar">
              <button
                className={activeTab === 'overview' ? 'selected' : ''}
                onClick={() => setActiveTab('overview')}
              >
                Overview
              </button>

              <button
                className={activeTab === 'documentation' ? 'selected' : ''}
                onClick={() => setActiveTab('documentation')}
              >
                Documentation
              </button>

              <button
                className={activeTab === 'ask' ? 'selected' : ''}
                onClick={() => setActiveTab('ask')}
              >
                Ask AI
              </button>
            </div>

            {activeTab === 'overview' && (
              <div className="overview-view">
                <div className="overview-intro">
                  <div>
                    <p className="eyebrow">PROJECT OVERVIEW</p>
                    <h2>Inside this codebase</h2>
                    <p>
                      A readable summary of the repository, its technologies
                      and the structure identified during analysis.
                    </p>
                  </div>
                </div>

                <div className="overview-metrics">
                  <div className="overview-card">
                    <span>Files retrieved</span>
                    <strong>{analysis.file_analysis?.retrieved_files ?? '—'}</strong>
                  </div>

                  <div className="overview-card">
                    <span>Files analyzed</span>
                    <strong>{analysis.code_structure?.total_files_analyzed ?? '—'}</strong>
                  </div>

                  <div className="overview-card">
                    <span>Functions identified</span>
                    <strong>{analysis.code_structure?.total_functions ?? '—'}</strong>
                  </div>

                  <div className="overview-card">
                    <span>Classes identified</span>
                    <strong>{analysis.code_structure?.total_classes ?? '—'}</strong>
                  </div>
                </div>

                <div className="overview-card overview-wide">
                  <p className="eyebrow">TECHNOLOGY STACK</p>
                  <h3>Languages detected</h3>

                  <div className="stack-list">
                    {Object.entries(analysis.file_analysis?.languages || {}).map(
                      ([language, count]) => (
                        <span className="stack-pill" key={language}>
                          {language}
                          <small>{count} files</small>
                        </span>
                      )
                    )}

                    {!Object.keys(analysis.file_analysis?.languages || {}).length && (
                      <p>No language breakdown was returned.</p>
                    )}
                  </div>
                </div>

                <div className="overview-grid">
                  <div className="overview-card">
                    <p className="eyebrow">ARCHITECTURE</p>
                    <h3>Project type</h3>
                    <p className="overview-value">
                      {analysis.architecture?.project_type || 'Not identified'}
                    </p>

                    <h3 className="subsection-title">Frameworks</h3>
                    <div className="stack-list">
                      {(analysis.architecture?.frameworks || []).length > 0
                        ? analysis.architecture.frameworks.map((framework, index) => (
                            <span className="stack-pill" key={index}>
                              {typeof framework === 'string'
                                ? framework
                                : framework.name || JSON.stringify(framework)}
                            </span>
                          ))
                        : <span className="muted-text">No frameworks identified</span>}
                    </div>
                  </div>

                  <div className="overview-card">
                    <p className="eyebrow">REPOSITORY</p>
                    <h3>Repository details</h3>

                    <div className="detail-row">
                      <span>Primary language</span>
                      <strong>{repository.language || 'Not identified'}</strong>
                    </div>

                    <div className="detail-row">
                      <span>Default branch</span>
                      <strong>{repository.default_branch || '—'}</strong>
                    </div>

                    <div className="detail-row">
                      <span>Stars</span>
                      <strong>{repository.stars ?? '—'}</strong>
                    </div>

                    {repository.url && (
                      <a
                        className="repository-link"
                        href={repository.url}
                        target="_blank"
                        rel="noreferrer"
                      >
                        View on GitHub ↗
                      </a>
                    )}
                  </div>
                </div>

                <details className="analysis-details">
                  <summary>View technical analysis details</summary>
                  <div className="analysis-detail-content">
                    <DataPanel
                      title="Dependency analysis"
                      data={analysis.file_analysis?.dependencies || []}
                    />
                    <DataPanel
                      title="Code structure"
                      data={analysis.code_structure || {}}
                    />
                  </div>
                </details>
              </div>
            )}

            {activeTab === 'documentation' && (
              <div className="documentation-view">
                <div className="section-heading">
                  <div>
                    <p className="eyebrow">GENERATED README</p>
                    <h2>Project documentation</h2>
                    <p>
                      A developer-friendly guide generated from the repository's
                      available source files.
                    </p>
                  </div>

                  <div className="export-actions">
                    <button
                      className="export-button"
                      onClick={handleDownloadReadme}
                    >
                      ↓ Download Markdown
                    </button>

                    <button
                      className="export-button primary"
                      onClick={handleDownload}
                      disabled={downloading}
                    >
                      {downloading ? 'Generating...' : '↓ Download PDF'}
                    </button>
                  </div>
                </div>

                <article className="readme-document">
                  <MarkdownContent>
                    {analysis.documentation}
                  </MarkdownContent>
                </article>
              </div>
            )}

            {activeTab === 'ask' && (
              <div className="chat-view">
                <div className="chat-heading">
                  <p className="eyebrow">REPOSITORY-AWARE ASSISTANT</p>
                  <h2>Ask your codebase anything.</h2>
                  <p>
                    Answers are generated using the analyzed repository
                    context and retrieved source-code sections.
                  </p>
                </div>

                <div className="chat-messages">
                  {messages.length === 0 && (
                    <div className="chat-empty">
                      <span>✳</span>
                      <h3>Start exploring your codebase.</h3>
                      <p>
                        Ask about functions, classes, architecture or
                        execution flows.
                      </p>
                    </div>
                  )}

                  {messages.map((message, index) => (
                    <div
                      className={`chat-message ${message.role}`}
                      key={index}
                    >
                      <div className="message-label">
                        {message.role === 'user' ? 'YOU' : 'CODESCRIBE AI'}
                      </div>

                      <div className="message-content">
                        {message.role === 'assistant'
                          ? <MarkdownContent>{message.content}</MarkdownContent>
                          : message.content}
                      </div>

                      {message.sources?.length > 0 && (
                        <div className="source-list">
                          <strong>Retrieved source sections</strong>

                          {message.sources.map((source, sourceIndex) => (
                            <div key={sourceIndex} className="source-item">
                              <span>{source.path}</span>
                              <span>
                                Lines {source.start_line}–{source.end_line}
                              </span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  ))}

                  {asking && (
                    <div className="thinking-message">
                      CodeScribe is examining the repository...
                    </div>
                  )}
                </div>

                <form className="chat-input" onSubmit={handleAsk}>
                  <input
                    type="text"
                    placeholder="Ask a question about this repository..."
                    value={question}
                    onChange={(event) => setQuestion(event.target.value)}
                    disabled={asking}
                    minLength={3}
                  />

                  <button
                    type="submit"
                    disabled={asking || question.trim().length < 3}
                  >
                    {asking ? 'Thinking...' : 'Ask →'}
                  </button>
                </form>
              </div>
            )}
          </section>
        )}

        <footer className="footer">
          <span>CodeScribe AI</span>
          <span>Evidence-based code intelligence</span>
        </footer>
      </main>
    </div>
  )
}

export default App