import React, { useEffect, useRef, useState } from 'react'
import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { Spinner, EmptyState, ErrorBanner } from '../../components/feedback/Spinner'
import { listSourceRuns } from '../../api/scraperLogs'

const DEFAULT_POLL_MS = 30000

const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'

const STATUS_BADGES = {
  completed: { label: 'Completed', variant: 'success' },
  failed: { label: 'Failed', variant: 'danger' },
  running: { label: 'Running', variant: 'info' },
  retrying: { label: 'Retrying', variant: 'warning' },
}

const DRAWER_CSS = `
.sl-run { list-style: none; padding: 14px; border: 1px solid var(--color-border); border-radius: var(--radius-md); background: var(--color-bg-surface); }
.sl-meta { display: flex; gap: 24px; flex-wrap: wrap; margin: 10px 0 0; }
.sl-meta dt { font-size: 12px; color: var(--color-text-muted); }
.sl-meta dd { margin: 2px 0 0; font-size: 14px; font-weight: 600; }
.sl-error { margin-top: 12px; padding: 10px 12px; border-radius: var(--radius-md); background: var(--color-score-low-bg); }
.sl-error-title { font-size: 13px; font-weight: 600; color: var(--color-score-low); margin: 0 0 6px; }
.sl-pre {
  margin: 0; white-space: pre-wrap; word-break: break-word;
  font-family: var(--font-mono); font-size: 12px; line-height: 1.5; color: var(--color-text-main);
}
`

function display(value) {
  return value !== null && value !== undefined && value !== '' ? String(value) : '—'
}

function formatDateTime(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function formatCount(value) {
  return value === null || value === undefined ? '—' : Number(value).toLocaleString('en-IN')
}

function durationSeconds(run) {
  if (run.duration_seconds !== null) return run.duration_seconds
  if (!run.started_at || !run.finished_at) return null
  const diff = (new Date(run.finished_at) - new Date(run.started_at)) / 1000
  return Number.isFinite(diff) && diff >= 0 ? Math.round(diff) : null
}

function formatDuration(run) {
  const seconds = durationSeconds(run)
  if (seconds === null) return run.status === 'running' || run.status === 'retrying' ? 'In progress' : '—'
  const hours = Math.floor(seconds / 3600)
  const minutes = Math.floor((seconds % 3600) / 60)
  const rest = seconds % 60
  if (hours > 0) return `${hours}h ${String(minutes).padStart(2, '0')}m`
  if (minutes > 0) return `${minutes}m ${String(rest).padStart(2, '0')}s`
  return `${rest}s`
}

function categoryLabel(category) {
  if (!category) return 'Error'
  const text = String(category).replace(/_/g, ' ')
  return text.charAt(0).toUpperCase() + text.slice(1)
}

function RunBadge({ status }) {
  const config = STATUS_BADGES[status] || { label: display(status), variant: 'neutral' }
  return <Badge variant={config.variant}>{config.label}</Badge>
}

function ErrorSnapshot({ run }) {
  const snapshot = run.error_snapshot
  if (!snapshot) {
    if (run.status !== 'failed') return null
    return (
      <p style={{ marginTop: '12px', fontSize: '13px', color: 'var(--color-text-muted)' }}>
        No error details were recorded for this run.
      </p>
    )
  }
  return (
    <div className="sl-error" role="group" aria-label="Error snapshot">
      <p className="sl-error-title">
        {categoryLabel(snapshot.category)}
        {snapshot.failed_step ? ` at ${snapshot.failed_step}` : ''}
      </p>
      <pre className="sl-pre">{display(snapshot.message)}</pre>
    </div>
  )
}

function RunCard({ run }) {
  return (
    <li className="sl-run">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px' }}>
        <RunBadge status={run.status} />
        <span style={{ fontSize: '13px', color: 'var(--color-text-muted)' }}>{formatDateTime(run.started_at)}</span>
      </div>
      <dl className="sl-meta">
        <div>
          <dt>Duration</dt>
          <dd>{formatDuration(run)}</dd>
        </div>
        <div>
          <dt>Records ingested</dt>
          <dd>{formatCount(run.records_ingested)}</dd>
        </div>
      </dl>
      <ErrorSnapshot run={run} />
    </li>
  )
}

function LastRunSummary({ runs }) {
  const last = runs[0]
  const completed = runs.filter((run) => run.status === 'completed').length
  const failed = runs.filter((run) => run.status === 'failed').length
  return (
    <section aria-label="Last run" style={{ padding: '14px', borderRadius: 'var(--radius-md)', backgroundColor: 'var(--color-bg-subtle)' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px' }}>
        <h3 style={{ fontSize: '14px', fontWeight: 600 }}>Last run</h3>
        <RunBadge status={last.status} />
      </div>
      <dl className="sl-meta">
        <div>
          <dt>Duration</dt>
          <dd>{formatDuration(last)}</dd>
        </div>
        <div>
          <dt>Records ingested</dt>
          <dd>{formatCount(last.records_ingested)}</dd>
        </div>
        <div>
          <dt>Started</dt>
          <dd>{formatDateTime(last.started_at)}</dd>
        </div>
      </dl>
      <p style={{ marginTop: '10px', fontSize: '12px', color: 'var(--color-text-muted)' }}>
        Last {runs.length} runs: {completed} completed, {failed} failed
      </p>
    </section>
  )
}

function DrawerBody({ source, onClose, pollIntervalMs }) {
  const panelRef = useRef(null)
  const [runs, setRuns] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [usingMock, setUsingMock] = useState(false)
  const [reloadKey, setReloadKey] = useState(0)
  const [autoRefresh, setAutoRefresh] = useState(false)
  const [updatedAt, setUpdatedAt] = useState(null)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)
    listSourceRuns(source.key)
      .then((result) => {
        if (cancelled) return
        setRuns(result.items)
        setUsingMock(result.usedMock)
        setUpdatedAt(new Date())
      })
      .catch((err) => {
        if (!cancelled) setError(err?.message || 'Could not load the run history.')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [source.key, reloadKey])

  useEffect(() => {
    if (!autoRefresh) return undefined
    const timer = setInterval(() => setReloadKey((key) => key + 1), pollIntervalMs)
    return () => clearInterval(timer)
  }, [autoRefresh, pollIntervalMs])

  // Focus moves into the drawer, stays there while it is open, and goes back to
  // the "View Logs" button on close.
  useEffect(() => {
    const opener = document.activeElement
    const panel = panelRef.current
    panel.focus()
    const keepInside = (event) => {
      if (!panel.contains(event.target)) panel.focus()
    }
    document.addEventListener('focusin', keepInside)
    return () => {
      // Stop trapping before handing focus back to the opener.
      document.removeEventListener('focusin', keepInside)
      if (opener && typeof opener.focus === 'function') opener.focus()
    }
  }, [])

  useEffect(() => {
    const handleKeyDown = (event) => {
      if (event.key === 'Escape') onClose()
      if (event.key !== 'Tab') return
      const items = Array.from(panelRef.current.querySelectorAll(FOCUSABLE))
      if (items.length === 0) return
      const first = items[0]
      const last = items[items.length - 1]
      // index is -1 on the panel itself, or when the focused control was
      // disabled or removed (Refresh while loading, Retry after a click).
      const index = items.indexOf(document.activeElement)
      if (event.shiftKey && index <= 0) {
        event.preventDefault()
        last.focus()
      } else if (!event.shiftKey && (index === -1 || index === items.length - 1)) {
        event.preventDefault()
        first.focus()
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [onClose])

  const refresh = () => setReloadKey((key) => key + 1)

  return (
    <>
      <style>{DRAWER_CSS}</style>
      <div
        aria-hidden="true"
        onClick={onClose}
        style={{ position: 'fixed', inset: 0, backgroundColor: 'rgba(15, 23, 42, 0.4)', zIndex: 999 }}
      />
      <aside
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="sl-title"
        tabIndex={-1}
        style={{
          position: 'fixed',
          top: 0,
          right: 0,
          width: '520px',
          maxWidth: '100%',
          height: '100vh',
          overflowY: 'auto',
          backgroundColor: 'var(--color-bg-surface)',
          boxShadow: 'var(--shadow-lg)',
          padding: '24px',
          zIndex: 1000,
          outline: 'none',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '12px' }}>
          <div>
            <h2 id="sl-title" style={{ fontSize: '18px', fontWeight: 600 }}>
              {source.name || source.key}
            </h2>
            <p style={{ fontSize: '13px', color: 'var(--color-text-muted)', marginTop: '4px' }}>Scraper run logs</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close scraper logs"
            style={{ border: 'none', background: 'none', cursor: 'pointer', fontSize: '22px', color: 'var(--color-text-muted)' }}
          >
            ✕
          </button>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', flexWrap: 'wrap', margin: '16px 0' }}>
          <Button variant="secondary" disabled={loading} onClick={refresh}>
            Refresh
          </Button>
          <label style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', fontSize: '13px' }}>
            <input
              type="checkbox"
              checked={autoRefresh}
              onChange={(event) => setAutoRefresh(event.target.checked)}
            />
            Auto-refresh
          </label>
          {updatedAt && !usingMock && (
            <span style={{ fontSize: '12px', color: 'var(--color-text-muted)' }}>
              Updated {updatedAt.toLocaleTimeString('en-IN')}
            </span>
          )}
        </div>

        {usingMock && (
          <div
            role="status"
            style={{
              marginBottom: '16px',
              padding: '10px 14px',
              borderRadius: 'var(--radius-md)',
              fontSize: '13px',
              backgroundColor: 'var(--color-primary-light)',
              color: 'var(--color-primary)',
            }}
          >
            <strong>Showing sample data, not real scraper history.</strong> Mock mode is on or the backend could
            not be reached.
          </div>
        )}

        {error && <ErrorBanner message={error} onRetry={refresh} />}

        {!runs && loading && (
          <div style={{ display: 'flex', justifyContent: 'center', padding: '40px' }}>
            <Spinner size={28} />
          </div>
        )}

        {runs && runs.length === 0 && (
          <EmptyState title="No runs recorded yet" message="Runs appear here after the scraper has run." />
        )}

        {runs && runs.length > 0 && (
          <div aria-busy={loading} style={{ opacity: loading ? 0.6 : 1, transition: 'opacity 0.15s ease' }}>
            <LastRunSummary runs={runs} />
            <h3 style={{ fontSize: '14px', fontWeight: 600, margin: '20px 0 10px' }}>Run history</h3>
            <ol aria-label="Run history" style={{ display: 'flex', flexDirection: 'column', gap: '10px', margin: 0, padding: 0 }}>
              {runs.map((run) => (
                <RunCard key={run.id} run={run} />
              ))}
            </ol>
          </div>
        )}
      </aside>
    </>
  )
}

export default function ScraperLogsDrawer({ source = null, onClose = () => {}, pollIntervalMs = DEFAULT_POLL_MS }) {
  if (!source) return null
  return <DrawerBody key={source.key} source={source} onClose={onClose} pollIntervalMs={pollIntervalMs} />
}