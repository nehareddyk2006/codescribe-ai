
async function handleResponse(response) {
  if (!response.ok) {
    let message = 'Something went wrong'

    try {
      const data = await response.json()
      message = data.detail || message
    } catch {
      // Keep fallback message.
    }

    throw new Error(message)
  }

  return response
}

function saveBlob(blob, filename) {
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')

  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()

  window.URL.revokeObjectURL(url)
}

export async function analyzeRepository(repoUrl) {
  const response = await fetch('/api/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ repo_url: repoUrl }),
  })

  await handleResponse(response)
  return response.json()
}

export async function askRepository(analysisId, question) {
  const response = await fetch('/api/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      analysis_id: analysisId,
      question,
    }),
  })

  await handleResponse(response)
  return response.json()
}

export async function acceptDocumentationUpdate(repository) {
  const response = await fetch('/api/accept-update', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ repository }),
  })

  await handleResponse(response)
  return response.json()
}

export async function rejectDocumentationUpdate(repository) {
  const response = await fetch('/api/reject-update', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ repository }),
  })

  await handleResponse(response)
  return response.json()
}

export async function downloadReadme(analysis) {
  const readme = analysis?.documentation

  if (!readme || typeof readme !== 'string') {
    throw new Error('README documentation is not available.')
  }

  const blob = new Blob([readme], {
    type: 'text/markdown;charset=utf-8',
  })

  saveBlob(blob, 'README.md')
}

export async function downloadReport(analysis) {
  const response = await fetch('/api/generate-report', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(analysis),
  })

  await handleResponse(response)

  const blob = await response.blob()
  saveBlob(blob, 'README.pdf')
}
