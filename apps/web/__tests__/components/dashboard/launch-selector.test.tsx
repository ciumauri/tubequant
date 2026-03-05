import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { LaunchSelector } from '@/components/dashboard/launch-selector'
import * as starterApi from '@/lib/api/starter'

jest.mock('@/lib/api/starter')
jest.mock('@/lib/i18n/translate', () => ({
  translateNicheName: (name: string) => name,
}))

const mockListLaunches = starterApi.listLaunches as jest.MockedFunction<typeof starterApi.listLaunches>
const mockSetActiveLaunch = starterApi.setActiveLaunch as jest.MockedFunction<typeof starterApi.setActiveLaunch>

const mockLaunches = [
  { id: 'l1', name: 'Lançamento A', target_market: 'BR', niche_name: 'Tech', is_archived: false },
  { id: 'l2', name: 'Lançamento B', target_market: 'GLOBAL', niche_name: 'Gaming', is_archived: false },
]

describe('LaunchSelector', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockListLaunches.mockResolvedValue({ launches: mockLaunches, active_launch_id: 'l1' })
    mockSetActiveLaunch.mockResolvedValue(undefined)
  })

  it('renders single launch as badge when only one launch', async () => {
    mockListLaunches.mockResolvedValueOnce({
      launches: [mockLaunches[0]],
      active_launch_id: 'l1',
    })
    const onSelect = jest.fn()
    render(<LaunchSelector currentLaunchId="l1" onSelect={onSelect} />)
    await waitFor(() => {
      expect(screen.getByText('Lançamento A')).toBeInTheDocument()
    })
    expect(screen.getByText('BR')).toBeInTheDocument()
    expect(screen.queryByText('Seus lançamentos')).not.toBeInTheDocument()
  })

  it('renders dropdown when multiple launches', async () => {
    const onSelect = jest.fn()
    render(<LaunchSelector currentLaunchId="l1" onSelect={onSelect} />)
    await waitFor(() => {
      expect(screen.getByText('Lançamento A')).toBeInTheDocument()
    })
    const trigger = screen.getByRole('button', { name: /Lançamento A/i })
    expect(trigger).toBeInTheDocument()
    fireEvent.click(trigger)
    await waitFor(() => {
      expect(screen.getByText('Seus lançamentos')).toBeInTheDocument()
    })
    expect(screen.getByText('Lançamento B')).toBeInTheDocument()
    expect(screen.getByText('Global')).toBeInTheDocument()
  })

  it('calls onSelect and setActiveLaunch when selecting another launch', async () => {
    const onSelect = jest.fn()
    render(<LaunchSelector currentLaunchId="l1" onSelect={onSelect} />)
    await waitFor(() => {
      expect(screen.getByText('Lançamento A')).toBeInTheDocument()
    })
    fireEvent.click(screen.getByRole('button', { name: /Lançamento A/i }))
    await waitFor(() => {
      expect(screen.getByText('Lançamento B')).toBeInTheDocument()
    })
    fireEvent.click(screen.getByText('Lançamento B'))
    await waitFor(() => {
      expect(mockSetActiveLaunch).toHaveBeenCalledWith('l2')
      expect(onSelect).toHaveBeenCalledWith(mockLaunches[1])
    })
  })

  it('closes dropdown when clicking outside', async () => {
    const onSelect = jest.fn()
    render(
      <div>
        <LaunchSelector currentLaunchId="l1" onSelect={onSelect} />
        <div data-testid="outside">Outside</div>
      </div>
    )
    await waitFor(() => {
      expect(screen.getByText('Lançamento A')).toBeInTheDocument()
    })
    fireEvent.click(screen.getByRole('button', { name: /Lançamento A/i }))
    await waitFor(() => {
      expect(screen.getByText('Seus lançamentos')).toBeInTheDocument()
    })
    fireEvent.mouseDown(screen.getByTestId('outside'))
    await waitFor(() => {
      expect(screen.queryByText('Seus lançamentos')).not.toBeInTheDocument()
    })
    expect(mockSetActiveLaunch).not.toHaveBeenCalled()
  })

  it('shows currentLaunchDisplay when provided', async () => {
    mockListLaunches.mockResolvedValueOnce({
      launches: [mockLaunches[0]],
      active_launch_id: 'l1',
    })
    const onSelect = jest.fn()
    render(
      <LaunchSelector
        currentLaunchId="l1"
        onSelect={onSelect}
        currentLaunchDisplay={{ name: 'Nome Editado', target_market: 'GLOBAL' }}
      />
    )
    await waitFor(() => {
      expect(mockListLaunches).toHaveBeenCalled()
    })
    expect(screen.getByText('Nome Editado')).toBeInTheDocument()
    expect(screen.getByText('Global')).toBeInTheDocument()
  })

  it('shows Selecionar lançamento when no current and no display', async () => {
    mockListLaunches.mockResolvedValueOnce({
      launches: mockLaunches,
      active_launch_id: null,
    })
    const onSelect = jest.fn()
    render(<LaunchSelector currentLaunchId={null} onSelect={onSelect} />)
    await waitFor(() => {
      expect(screen.getByText('Selecionar lançamento')).toBeInTheDocument()
    })
  })

  it('filters out archived launches', async () => {
    const withArchived = [
      ...mockLaunches,
      { id: 'l3', name: 'Arquivado', target_market: 'BR', niche_name: null, is_archived: true },
    ]
    mockListLaunches.mockResolvedValueOnce({
      launches: withArchived,
      active_launch_id: 'l1',
    })
    const onSelect = jest.fn()
    render(<LaunchSelector currentLaunchId="l1" onSelect={onSelect} />)
    await waitFor(() => {
      expect(screen.getByText('Lançamento A')).toBeInTheDocument()
    })
    fireEvent.click(screen.getByRole('button', { name: /Lançamento A/i }))
    await waitFor(() => {
      expect(screen.getByText('Lançamento B')).toBeInTheDocument()
    })
    expect(screen.queryByText('Arquivado')).not.toBeInTheDocument()
  })
})
