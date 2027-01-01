/* @vitest-environment jsdom */

import React from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react'

import { LeadTable } from './LeadTable'
import { listLeads, claimLead } from '../../api/leads'
import { listUsers } from '../../api/users'

vi.mock('../../api/leads', () => ({
  listLeads: vi.fn(),
  claimLead: vi.fn(),
  DEFAULT_PAGE_SIZE: 25,
  DEFAULT_SORT_BY: 'discovered_at',
  DEFAULT_SORT_ORDER: 'desc',
  MAX_PAGE_SIZE: 100,
}))

vi.mock('../../api/users', () => ({
  listUsers: vi.fn(),
}))

vi.mock('../../components/ui/Badge', () => ({
  Badge: ({ children }) => <span>{children}</span>,
}))

vi.mock('../../components/score/ScoreBadge', () => ({
  ScoreBadge: ({ score }) => <span>{score}</span>,
}))

vi.mock('../../components/feedback/Spinner', () => ({
  Spinner: () => <div>Loading...</div>,
  EmptyState: ({ title }) => <div>{title}</div>,
  ErrorBanner: ({ message }) => <div role="alert">{message}</div>,
}))

const leads = [
  {
    id: 'lead-1',
    organization_name: 'Google',
    title: 'Frontend Developer',
    source_name: 'LinkedIn',
    experience_min: 0,
    experience_max: 2,
    score: 85,
    score_band: 'high',
    status: 'new',
    assigned_to: null,
    discovered_at: '2026-12-20T10:00:00Z',
    source_url: 'https://example.com/apply',
  },
]

const teamMembers = [
  {
    id: 'user-2',
    name: 'Riya Researcher',
    role: 'researcher',
    is_active: true,
  },
]

function setup(role = 'researcher', leadItems = leads) {
  listLeads.mockResolvedValue({
    items: leadItems.map((lead) => ({ ...lead })),
    total: leadItems.length,
    page: 1,
    page_size: 25,
    total_pages: 1,
  })

  listUsers.mockResolvedValue({
    items: teamMembers,
    usedMock: false,
  })

  claimLead.mockResolvedValue({ success: true })

  return render(
    <LeadTable filters={{}} currentUserId="user-1" currentUserRole={role} />
  )
}

beforeEach(() => {
  vi.clearAllMocks()
})

afterEach(() => {
  cleanup()
})

describe('FE-14 Lead assignment controls', () => {
  it('allows a researcher to claim an unassigned lead', async () => {
    setup()

    const claimButton = await screen.findByRole('button', { name: 'Claim' })

    fireEvent.click(claimButton)

    expect(claimLead).toHaveBeenCalledWith('lead-1')

    await waitFor(() => {
      expect(screen.getByText('Claimed by you')).toBeTruthy()
    })
  })

  it('allows an admin to assign a lead to a teammate', async () => {
    setup('admin')

    const dropdown = await screen.findByRole('combobox', {
      name: 'Assign Google to a teammate',
    })

    fireEvent.change(dropdown, { target: { value: 'user-2' } })

    expect(claimLead).toHaveBeenCalledWith('lead-1', 'user-2')

    await waitFor(() => {
      expect(screen.getByText('Claimed')).toBeTruthy()
    })
  })

  it('allows a campaign manager to assign a lead to a teammate', async () => {
    setup('campaign_manager')

    const dropdown = await screen.findByRole('combobox', {
      name: 'Assign Google to a teammate',
    })

    fireEvent.change(dropdown, { target: { value: 'user-2' } })

    expect(claimLead).toHaveBeenCalledWith('lead-1', 'user-2')

    await waitFor(() => {
      expect(screen.getByText('Claimed')).toBeTruthy()
    })
  })

  it('does not claim an already assigned lead', async () => {
    setup('researcher', [{ ...leads[0], assigned_to: 'user-2' }])

    expect(await screen.findByText('Claimed')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Claim' })).toBeNull()
    expect(claimLead).not.toHaveBeenCalled()
  })

  it('rolls back the optimistic claim when the API fails', async () => {
    setup()
    claimLead.mockRejectedValueOnce(new Error('Server error'))

    fireEvent.click(await screen.findByRole('button', { name: 'Claim' }))

    expect(await screen.findByRole('alert')).toBeTruthy()

    await waitFor(() => {
      expect(screen.getByText('Unassigned')).toBeTruthy()
    })
  })
})
