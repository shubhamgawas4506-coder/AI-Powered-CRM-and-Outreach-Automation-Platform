/* @vitest-environment jsdom */

import React from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'

import ScraperLogsDrawer from './ScraperLogsDrawer'
import Sources from './Sources'
import { resetMockAdminSettings } from '../../api/adminSettings'
import { listSourceRuns } from '../../api/scraperLogs'

const SOURCE = { key: 'internshala', name: 'Internshala' }

const RUNS = [
  {
    id: 'r3',
    status: 'completed',
    started_at: '2026-12-29T10:00:00Z',
    finished_at: '2026-12-29T10:02:14Z',
    records_ingested: 1420,
    correlation_id: 'corr_3',
    error_snapshot: null,
  },
  {
    id: 'r2',
    status: 'failed',
    started_at: '2026-12-29T04:00:00Z',
    finished_at: '2026-12-29T04:00:45Z',
    records_ingested: 3,
    correlation_id: 'corr_2',
    error_snapshot: {
      category: 'rate_limit',
      failed_step: 'fetch_listings',
      message: 'HTTP 429 Too Many Requests on page 4',
    },
  },
  {
    id: 'r1',
    status: 'completed',
    started_at: '2026-12-28T22:00:00Z',
    finished_at: '2026-12-28T23:05:00Z',
    records_ingested: null,
    correlation_id: 'corr_1',
    error_snapshot: null,
  },
]

function stubRuns(items = RUNS) {
  const spy = vi.fn(async () => ({ ok: true, status: 200, json: async () => ({ items }) }))
  vi.stubGlobal('fetch', spy)
  return spy
}

function stubStatus(status, body = {}) {
  const spy = vi.fn(async () => ({ ok: false, status, statusText: 'Error', json: async () => body }))
  vi.stubGlobal('fetch', spy)
  return spy
}

const requests = () => fetch.mock.calls.map(([url]) => new URL(String(url)))

async function openDrawer(props = {}) {
  const view = render(<ScraperLogsDrawer source={SOURCE} onClose={() => {}} {...props} />)
  await screen.findByRole('dialog')
  await screen.findByRole('list', { name: 'Run history' })
  return view
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
})

describe('FE-44 ScraperLogsDrawer with the backend', () => {
  beforeEach(() => {
    vi.stubEnv('VITE_USE_MOCKS', 'false')
  })

  it('renders nothing while no source is selected', () => {
    const { container } = render(<ScraperLogsDrawer source={null} />)
    expect(container.innerHTML).toBe('')
  })

  it('loads the run history of the source from GET /admin/sources/{key}/runs', async () => {
    stubRuns()
    await openDrawer()
    expect(screen.getByRole('heading', { name: 'Internshala' })).toBeTruthy()
    expect(requests()[0].pathname).toMatch(/\/admin\/sources\/internshala\/runs$/)
    expect(requests()[0].searchParams.get('limit')).toBe('20')
    const items = within(screen.getByRole('list', { name: 'Run history' })).getAllByRole('listitem')
    expect(items).toHaveLength(3)
    expect(screen.queryByText(/Showing sample data/)).toBeNull()
  })

  it('shows the last run duration and records ingested', async () => {
    stubRuns()
    await openDrawer()
    const summary = screen.getByRole('region', { name: 'Last run' })
    expect(within(summary).getByText('2m 14s')).toBeTruthy()
    expect(within(summary).getByText('1,420')).toBeTruthy()
    expect(within(summary).getByText('Completed')).toBeTruthy()
    expect(within(summary).getByText(/Last 3 runs: 2 completed, 1 failed/)).toBeTruthy()
  })

  it('formats every run in the history', async () => {
    stubRuns()
    await openDrawer()
    const list = screen.getByRole('list', { name: 'Run history' })
    expect(within(list).getByText('45s')).toBeTruthy()
    expect(within(list).getByText('1h 05m')).toBeTruthy()
    expect(within(list).getByText('Failed')).toBeTruthy()
    expect(within(list).getAllByText('—').length).toBeGreaterThanOrEqual(1)
  })

  it.each([
    ['missing', undefined],
    ['null', null],
    ['an empty string', ''],
  ])('derives the duration from the timestamps when duration_seconds is %s', async (_, value) => {
    stubRuns([{ ...RUNS[0], duration_seconds: value }])
    await openDrawer()
    const summary = screen.getByRole('region', { name: 'Last run' })
    expect(within(summary).getByText('2m 14s')).toBeTruthy()
    expect(within(summary).queryByText('0s')).toBeNull()
  })

  it('keeps a duration_seconds of 0 sent by the backend', async () => {
    stubRuns([{ ...RUNS[0], duration_seconds: 0 }])
    const { items } = await listSourceRuns(SOURCE.key)
    expect(items[0].duration_seconds).toBe(0)
  })

  it('wraps Tab and Shift+Tab inside the drawer', async () => {
    stubRuns()
    await openDrawer()
    const dialog = screen.getByRole('dialog')
    const first = screen.getByRole('button', { name: 'Close scraper logs' })
    const last = screen.getByRole('checkbox', { name: 'Auto-refresh' })
    await waitFor(() => expect(screen.getByRole('button', { name: 'Refresh' }).disabled).toBe(false))

    // Shift+Tab from the panel itself, where focus starts, goes to the last control.
    expect(document.activeElement).toBe(dialog)
    fireEvent.keyDown(document.activeElement, { key: 'Tab', shiftKey: true })
    expect(document.activeElement).toBe(last)

    fireEvent.keyDown(last, { key: 'Tab' })
    expect(document.activeElement).toBe(first)

    fireEvent.keyDown(first, { key: 'Tab', shiftKey: true })
    expect(document.activeElement).toBe(last)
  })

  it('brings focus back if it lands outside the open drawer', async () => {
    stubRuns()
    const outside = document.createElement('button')
    document.body.appendChild(outside)
    await openDrawer()
    outside.focus()
    expect(screen.getByRole('dialog').contains(document.activeElement)).toBe(true)
    outside.remove()
  })

  it('shows the error snapshot of a failed run', async () => {
    stubRuns()
    await openDrawer()
    const snapshot = screen.getByRole('group', { name: 'Error snapshot' })
    expect(within(snapshot).getByText('Rate limit at fetch_listings')).toBeTruthy()
    expect(within(snapshot).getByText('HTTP 429 Too Many Requests on page 4')).toBeTruthy()
  })

  it('says so when a failed run has no error details', async () => {
    stubRuns([{ id: 'x', status: 'failed', started_at: '2026-12-29T10:00:00Z', finished_at: '2026-12-29T10:01:00Z' }])
    await openDrawer()
    expect(screen.getByText('No error details were recorded for this run.')).toBeTruthy()
    expect(screen.queryByRole('group', { name: 'Error snapshot' })).toBeNull()
  })

  it('shows a run that is still going as in progress', async () => {
    stubRuns([{ id: 'x', status: 'running', started_at: '2026-12-29T10:00:00Z', finished_at: null, records_ingested: null }])
    await openDrawer()
    expect(screen.getAllByText('In progress').length).toBeGreaterThanOrEqual(1)
    expect(screen.getAllByText('Running').length).toBeGreaterThanOrEqual(1)
  })

  it('shows an empty message when the source has no runs', async () => {
    stubRuns([])
    render(<ScraperLogsDrawer source={SOURCE} onClose={() => {}} />)
    await screen.findByText('No runs recorded yet')
    expect(screen.queryByRole('list', { name: 'Run history' })).toBeNull()
  })

  it('shows the server error without sample data on HTTP 403, and can retry', async () => {
    const spy = stubStatus(403, { message: 'Forbidden' })
    render(<ScraperLogsDrawer source={SOURCE} onClose={() => {}} />)
    await screen.findByText(/Forbidden/)
    expect(screen.queryByText(/Showing sample data/)).toBeNull()
    expect(screen.queryByRole('list', { name: 'Run history' })).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }))
    await waitFor(() => expect(spy).toHaveBeenCalledTimes(2))
  })

  it('reloads when Refresh is clicked', async () => {
    const spy = stubRuns()
    await openDrawer()
    const refresh = screen.getByRole('button', { name: 'Refresh' })
    await waitFor(() => expect(refresh.disabled).toBe(false))
    fireEvent.click(refresh)
    await waitFor(() => expect(spy).toHaveBeenCalledTimes(2))
  })

  it('polls while Auto-refresh is ticked and stops when the drawer closes', async () => {
    const spy = stubRuns()
    const view = await openDrawer({ pollIntervalMs: 40 })
    fireEvent.click(screen.getByRole('checkbox', { name: 'Auto-refresh' }))
    await waitFor(() => expect(spy.mock.calls.length).toBeGreaterThanOrEqual(3))

    view.rerender(<ScraperLogsDrawer source={null} onClose={() => {}} pollIntervalMs={40} />)
    const callsAtClose = spy.mock.calls.length
    await new Promise((resolve) => setTimeout(resolve, 200))
    expect(spy.mock.calls.length).toBe(callsAtClose)
  })

  it('closes with Escape and with the close button', async () => {
    stubRuns()
    const onClose = vi.fn()
    await openDrawer({ onClose })
    fireEvent.keyDown(window, { key: 'Escape' })
    expect(onClose).toHaveBeenCalledTimes(1)
    fireEvent.click(screen.getByRole('button', { name: 'Close scraper logs' }))
    expect(onClose).toHaveBeenCalledTimes(2)
  })

  it('moves focus into the drawer and back to the opener when it closes', async () => {
    stubRuns()
    const opener = document.createElement('button')
    document.body.appendChild(opener)
    opener.focus()
    const view = await openDrawer()
    expect(document.activeElement).toBe(screen.getByRole('dialog'))
    view.rerender(<ScraperLogsDrawer source={null} onClose={() => {}} />)
    expect(document.activeElement).toBe(opener)
    opener.remove()
  })

  it('shows the runs of the newly selected source and not the previous one', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url) => {
        const items = String(url).includes('/gov-portal/')
          ? [{ id: 'g1', status: 'failed', started_at: '2026-12-29T10:00:00Z', finished_at: '2026-12-29T10:01:00Z',
               error_snapshot: { category: 'temporary_network', failed_step: 'fetch', message: 'Gov portal blocked' } }]
          : RUNS
        return { ok: true, status: 200, json: async () => ({ items }) }
      })
    )
    const view = await openDrawer()
    view.rerender(
      <ScraperLogsDrawer source={{ key: 'gov-portal', name: 'Government Job Portal' }} onClose={() => {}} />
    )
    await screen.findByText('Gov portal blocked')
    expect(screen.queryByText(/HTTP 429/)).toBeNull()
    expect(screen.getByRole('heading', { name: 'Government Job Portal' })).toBeTruthy()
  })
})

describe('FE-44 mock and fallback behaviour', () => {
  let errorSpy
  let warnSpy

  beforeEach(() => {
    errorSpy = vi.spyOn(console, 'error').mockImplementation(() => {})
    warnSpy = vi.spyOn(console, 'warn').mockImplementation(() => {})
  })

  afterEach(() => {
    errorSpy.mockRestore()
    warnSpy.mockRestore()
  })

  function expectQuietConsole() {
    expect(errorSpy).not.toHaveBeenCalled()
    expect(warnSpy).not.toHaveBeenCalled()
  }

  it('uses sample runs without any request when mock mode is on', async () => {
    vi.stubEnv('VITE_USE_MOCKS', 'true')
    const spy = vi.fn()
    vi.stubGlobal('fetch', spy)
    await openDrawer()
    expect(screen.getByText(/Showing sample data, not real scraper history/)).toBeTruthy()
    expect(screen.queryByText(/^Updated /)).toBeNull()
    expect(within(screen.getByRole('list', { name: 'Run history' })).getAllByRole('listitem')).toHaveLength(8)
    expect(screen.getAllByRole('group', { name: 'Error snapshot' }).length).toBeGreaterThanOrEqual(1)
    expect(spy).not.toHaveBeenCalled()
    expectQuietConsole()
  })

  it('falls back to sample runs with a single request when the backend is unreachable', async () => {
    vi.stubEnv('VITE_USE_MOCKS', 'false')
    const spy = vi.fn(async () => {
      throw new TypeError('Failed to fetch')
    })
    vi.stubGlobal('fetch', spy)
    render(
      <React.StrictMode>
        <ScraperLogsDrawer source={SOURCE} onClose={() => {}} />
      </React.StrictMode>
    )
    await screen.findByRole('list', { name: 'Run history' })
    expect(screen.getByText(/Showing sample data/)).toBeTruthy()
    expect(spy).toHaveBeenCalledTimes(1)
    expectQuietConsole()
  })

  it.each([404, 501, 502, 503, 504])('falls back to sample runs on HTTP %i', async (status) => {
    vi.stubEnv('VITE_USE_MOCKS', 'false')
    stubStatus(status)
    await openDrawer()
    expect(screen.getByText(/Showing sample data/)).toBeTruthy()
    expectQuietConsole()
  })
})

describe('FE-44 View Logs on the scraper sources list', () => {
  beforeEach(() => {
    vi.stubEnv('VITE_USE_MOCKS', 'true')
    resetMockAdminSettings()
  })

  it('has a View Logs button for every source', async () => {
    render(<Sources />)
    await screen.findByText('Internshala')
    expect(screen.getAllByRole('button', { name: /View Logs for/ })).toHaveLength(4)
  })

  it('opens the drawer with run history and error details, and closes it again', async () => {
    render(<Sources />)
    await screen.findByText('Internshala')
    const button = screen.getByRole('button', { name: 'View Logs for Internshala' })
    button.focus()
    fireEvent.click(button)

    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByRole('heading', { name: 'Internshala' })).toBeTruthy()
    const history = await within(dialog).findByRole('list', { name: 'Run history' })
    expect(within(history).getAllByRole('listitem').length).toBeGreaterThan(0)
    expect(within(dialog).getAllByRole('group', { name: 'Error snapshot' }).length).toBeGreaterThanOrEqual(1)

    fireEvent.click(within(dialog).getByRole('button', { name: 'Close scraper logs' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(document.activeElement).toBe(button)
  })
})