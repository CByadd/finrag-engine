import { useState, useRef, useEffect } from 'react'
import {
  Upload,
  FileArchive,
  CheckCircle2,
  AlertCircle,
  Terminal,
  ArrowRight,
  Database,
  Cpu,
  Layers,
  Check,
  X,
  Loader2,
  Copy,
  Trash2,
  Building2
} from 'lucide-react'

const UPLOAD_URL = 'http://localhost:8000/upload'
const STATUS_URL = 'http://localhost:8000/status'
const CLEAR_URL = 'http://localhost:8000/clear'

async function extractErrorMessage(res) {
  try {
    const body = await res.json()
    if (body && body.detail) return body.detail
  } catch {}
  return `Server responded with status ${res.status}`
}

const PIPELINE_STEPS = [
  { id: 'verify', label: 'Verify', icon: FileArchive },
  { id: 'ingest', label: 'Ingest', icon: Layers },
  { id: 'embed', label: 'Embed', icon: Cpu },
  { id: 'extract', label: 'Financials', icon: Database },
]

export default function UploadPage({ onGoToChat }) {
  const [file, setFile] = useState(null)
  const [isDragging, setIsDragging] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [logs, setLogs] = useState([])
  const [currentStepIndex, setCurrentStepIndex] = useState(-1)
  const [isDone, setIsDone] = useState(false)
  const [errorMsg, setErrorMsg] = useState(null)
  const [stats, setStats] = useState(null)
  const [copied, setCopied] = useState(false)
  const [status, setStatus] = useState(null)
  const [statusLoading, setStatusLoading] = useState(true)
  const [clearing, setClearing] = useState(false)

  const fileInputRef = useRef(null)
  const logTerminalRef = useRef(null)

  useEffect(() => {
    if (logTerminalRef.current) {
      logTerminalRef.current.scrollTo({
        top: logTerminalRef.current.scrollHeight,
        behavior: 'smooth',
      })
    }
  }, [logs])

  async function fetchStatus() {
    setStatusLoading(true)
    try {
      const res = await fetch(STATUS_URL)
      setStatus(res.ok ? await res.json() : null)
    } catch {
      setStatus(null)
    } finally {
      setStatusLoading(false)
    }
  }

  useEffect(() => {
    fetchStatus()
  }, [])

  function handleDragOver(e) {
    e.preventDefault()
    e.stopPropagation()
    setIsDragging(true)
  }

  function handleDragLeave(e) {
    e.preventDefault()
    e.stopPropagation()
    setIsDragging(false)
  }

  function handleDrop(e) {
    e.preventDefault()
    e.stopPropagation()
    setIsDragging(false)
    const droppedFiles = e.dataTransfer.files
    if (droppedFiles && droppedFiles.length > 0) {
      validateAndSetFile(droppedFiles[0])
    }
  }

  function handleFileSelect(e) {
    const selected = e.target.files?.[0]
    if (selected) {
      validateAndSetFile(selected)
    }
    e.target.value = ''
  }

  function validateAndSetFile(f) {
    if (!f.name.toLowerCase().endsWith('.zip')) {
      setErrorMsg('Please select a valid .zip archive')
      return
    }
    setErrorMsg(null)
    setFile(f)
    setIsDone(false)
    setStats(null)
    setLogs([])
    setCurrentStepIndex(-1)
  }

  function removeFile() {
    if (uploading) return
    setFile(null)
    setErrorMsg(null)
    setLogs([])
    setCurrentStepIndex(-1)
    setIsDone(false)
    setStats(null)
  }

  function formatBytes(bytes) {
    if (!bytes) return '0 B'
    const k = 1024
    const sizes = ['B', 'KB', 'MB', 'GB']
    const i = Math.floor(Math.log(bytes) / Math.log(k))
    return `${(bytes / Math.pow(k, i)).toFixed(1)} ${sizes[i]}`
  }

  async function handleStartIngestion() {
    if (!file || uploading) return

    setUploading(true)
    setErrorMsg(null)
    setIsDone(false)
    setStats(null)
    setLogs([`Starting ingestion for ${file.name}...`])
    setCurrentStepIndex(0)

    const formData = new FormData()
    formData.append('file', file)

    try {
      const res = await fetch(UPLOAD_URL, {
        method: 'POST',
        body: formData,
      })

      if (!res.ok) {
        throw new Error(await extractErrorMessage(res))
      }

      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { value, done } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop()

        for (const line of lines) {
          if (!line.trim()) continue
          setLogs((prev) => [...prev, line])

          if (line.includes('Saved')) {
            setCurrentStepIndex(0)
          } else if (line.includes('Ingesting documents')) {
            setCurrentStepIndex(1)
          } else if (line.includes('Embedding new chunks')) {
            setCurrentStepIndex(2)
          } else if (line.includes('Extracting structured financials')) {
            setCurrentStepIndex(3)
          } else if (line.includes('Done:')) {
            setCurrentStepIndex(4)
            setIsDone(true)
            fetchStatus()

            const match = line.match(
              /Done:\s*(\d+)\s*new document\(s\),\s*(\d+)\s*new chunk\(s\)\s*embedded,\s*(\d+)\s*MSME\(s\)/i
            )
            if (match) {
              setStats({ docs: match[1], chunks: match[2], msmes: match[3] })
            }
          }
        }
      }

      if (buffer.trim()) {
        setLogs((prev) => [...prev, buffer.trim()])
        if (buffer.includes('Done:')) {
          setCurrentStepIndex(4)
          setIsDone(true)
          fetchStatus()
        }
      }
    } catch (err) {
      setErrorMsg(err.message || 'Ingestion failed')
      setLogs((prev) => [...prev, `[Error] ${err.message}`])
    } finally {
      setUploading(false)
    }
  }

  function copyLog() {
    if (!logs.length) return
    navigator.clipboard.writeText(logs.join('\n'))
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  async function handleClear() {
    if (clearing) return
    const ok = window.confirm(
      'This permanently deletes every ingested document, embedding, and structured financial record. This cannot be undone. Continue?'
    )
    if (!ok) return

    setClearing(true)
    setErrorMsg(null)
    try {
      const res = await fetch(CLEAR_URL, { method: 'POST' })
      if (!res.ok) throw new Error(await extractErrorMessage(res))
      await fetchStatus()
      setFile(null)
      setLogs([])
      setCurrentStepIndex(-1)
      setIsDone(false)
      setStats(null)
    } catch (err) {
      setErrorMsg(err.message || 'Failed to clear data')
    } finally {
      setClearing(false)
    }
  }

  return (
    <div className="upload-page">
      <div className="upload-header">
        <h1>Data Ingestion</h1>
        <p>Upload MSME documents (.zip) to extract financials and build search embeddings.</p>
      </div>

      <div className="dataset-panel">
        <div className="dataset-panel-header">
          <span className="dataset-panel-title">Ingested Dataset</span>
          <button
            className="clear-btn"
            onClick={handleClear}
            disabled={clearing || statusLoading || !status || status.msme_count === 0}
          >
            {clearing ? <Loader2 size={13} className="spinner" /> : <Trash2 size={13} />}
            <span>{clearing ? 'Clearing...' : 'Clear All Data'}</span>
          </button>
        </div>

        {statusLoading ? (
          <div className="dataset-panel-empty">Loading dataset status...</div>
        ) : !status || status.msme_count === 0 ? (
          <div className="dataset-panel-empty">No data ingested yet. Upload a .zip below to get started.</div>
        ) : (
          <>
            <div className="dataset-stats-row">
              <div className="dataset-stat">
                <span className="dataset-stat-value">{status.msme_count}</span>
                <span className="dataset-stat-label">MSMEs</span>
              </div>
              <div className="dataset-stat">
                <span className="dataset-stat-value">{status.document_count}</span>
                <span className="dataset-stat-label">Documents</span>
              </div>
              <div className="dataset-stat">
                <span className="dataset-stat-value">{status.chunk_count}</span>
                <span className="dataset-stat-label">Chunks</span>
              </div>
              <div className="dataset-stat">
                <span className="dataset-stat-value">{status.companies_with_financials}</span>
                <span className="dataset-stat-label">With financials</span>
              </div>
            </div>
            <div className="company-list">
              {status.companies.map((c) => (
                <div key={c.msme_id} className="company-chip">
                  <Building2 size={12} className="company-chip-icon" />
                  <span className="company-chip-name">{c.company_name || c.msme_id}</span>
                  {c.industry && <span className="company-chip-industry">{c.industry}</span>}
                </div>
              ))}
            </div>
          </>
        )}
      </div>

      <div className="minimal-stepper">
        {PIPELINE_STEPS.map((step, idx) => {
          const StepIcon = step.icon
          const isCompleted = currentStepIndex > idx
          const isActive = currentStepIndex === idx
          return (
            <div
              key={step.id}
              className={`minimal-step ${isCompleted ? 'completed' : ''} ${
                isActive ? 'active' : ''
              }`}
            >
              <div className="step-badge">
                {isCompleted ? (
                  <Check size={14} className="step-check" />
                ) : isActive ? (
                  <Loader2 size={14} className="step-spinner" />
                ) : (
                  <StepIcon size={14} />
                )}
              </div>
              <span className="step-title">{step.label}</span>
              {idx < PIPELINE_STEPS.length - 1 && <div className="step-line" />}
            </div>
          )
        })}
      </div>

      <div className="upload-grid">
        <div className="upload-card">
          {!file ? (
            <div
              className={`dropzone ${isDragging ? 'drag-over' : ''}`}
              onDragOver={handleDragOver}
              onDragLeave={handleDragLeave}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
            >
              <div className="dropzone-icon">
                <Upload size={24} />
              </div>
              <div className="dropzone-text">
                <p className="dropzone-title">Drop your .zip file here</p>
                <p className="dropzone-sub">or click to browse from device</p>
              </div>
            </div>
          ) : (
            <div className="file-box">
              <div className="file-info-row">
                <div className="file-icon-box">
                  <FileArchive size={20} />
                </div>
                <div className="file-details">
                  <div className="file-name" title={file.name}>
                    {file.name}
                  </div>
                  <div className="file-size">{formatBytes(file.size)}</div>
                </div>
                {!uploading && (
                  <button className="file-close-btn" onClick={removeFile} title="Remove file">
                    <X size={16} />
                  </button>
                )}
              </div>

              {errorMsg && (
                <div className="status-banner error">
                  <AlertCircle size={16} />
                  <span>{errorMsg}</span>
                </div>
              )}

              {isDone && (
                <div className="status-banner success">
                  <CheckCircle2 size={16} />
                  <div className="status-content">
                    <span className="status-title">Ingestion complete</span>
                    {stats && (
                      <span className="status-sub">
                        {stats.docs} docs &bull; {stats.chunks} chunks &bull; {stats.msmes} MSMEs
                      </span>
                    )}
                  </div>
                </div>
              )}

              <div className="action-buttons">
                <button
                  className="primary-btn"
                  onClick={handleStartIngestion}
                  disabled={uploading || isDone}
                >
                  {uploading ? (
                    <>
                      <Loader2 size={15} className="spinner" />
                      <span>Ingesting...</span>
                    </>
                  ) : isDone ? (
                    <>
                      <Check size={15} />
                      <span>Done</span>
                    </>
                  ) : (
                    <span>Start Ingestion</span>
                  )}
                </button>

                {isDone && (
                  <button className="secondary-btn" onClick={onGoToChat}>
                    <span>Open Chat</span>
                    <ArrowRight size={15} />
                  </button>
                )}
              </div>
            </div>
          )}

          <input
            ref={fileInputRef}
            type="file"
            accept=".zip"
            onChange={handleFileSelect}
            style={{ display: 'none' }}
          />
        </div>

        <div className="terminal-card">
          <div className="terminal-top">
            <div className="terminal-label">
              <Terminal size={14} />
              <span>Logs</span>
            </div>
            {logs.length > 0 && (
              <button className="terminal-action" onClick={copyLog} title="Copy logs">
                {copied ? <Check size={13} /> : <Copy size={13} />}
                <span>{copied ? 'Copied' : 'Copy'}</span>
              </button>
            )}
          </div>

          <div className="terminal-content" ref={logTerminalRef}>
            {logs.length === 0 ? (
              <div className="terminal-placeholder">Logs will appear here during ingestion.</div>
            ) : (
              logs.map((line, idx) => (
                <div key={idx} className="terminal-row">
                  <span className="line-text">{line}</span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
