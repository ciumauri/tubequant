import React from 'react'
import { render, screen, fireEvent } from '@testing-library/react'
import '@testing-library/jest-dom'
import { PriorityList } from '@/components/dashboard/configuracao/hybrid-data-config/priority-list'
import type { DataSourceConfig } from '@/components/dashboard/configuracao/hybrid-data-config/types'

const defaultConfig: DataSourceConfig = {
  youtube_api: { enabled: true, quota_limit: 10000, priority: 1 },
  ytdlp: { enabled: true, use_proxy: false, priority: 2 },
  playwright: { enabled: true, use_proxy: false, priority: 3 },
}

describe('PriorityList', () => {
  it('renders title and source labels', () => {
    const onConfigChange = jest.fn()
    render(<PriorityList config={defaultConfig} onConfigChange={onConfigChange} />)
    expect(screen.getByText('Ordem de Prioridade das Fontes')).toBeInTheDocument()
    expect(screen.getByText('YouTube Data API')).toBeInTheDocument()
    expect(screen.getByText('yt-dlp')).toBeInTheDocument()
    expect(screen.getByText('Playwright')).toBeInTheDocument()
  })

  it('renders priority badges in order', () => {
    const onConfigChange = jest.fn()
    render(<PriorityList config={defaultConfig} onConfigChange={onConfigChange} />)
    expect(screen.getByText('1º')).toBeInTheDocument()
    expect(screen.getByText('2º')).toBeInTheDocument()
    expect(screen.getByText('3º')).toBeInTheDocument()
  })

  it('renders helper text', () => {
    const onConfigChange = jest.fn()
    render(<PriorityList config={defaultConfig} onConfigChange={onConfigChange} />)
    expect(screen.getByText(/O sistema tentará as fontes em ordem de prioridade/)).toBeInTheDocument()
    expect(screen.getByText(/Arraste para reordenar/)).toBeInTheDocument()
  })

  it('calls onConfigChange when reordering via drag and drop', () => {
    const onConfigChange = jest.fn()
    render(<PriorityList config={defaultConfig} onConfigChange={onConfigChange} />)
    const items = document.querySelectorAll('[data-priority-item]')
    expect(items.length).toBe(3)
    const first = items[0]
    const third = items[2]
    const dataTransfer = { effectAllowed: 'move', setData: jest.fn(), getData: () => '' }
    fireEvent.dragStart(first, { dataTransfer: dataTransfer as any })
    fireEvent.dragOver(third, { dataTransfer: dataTransfer as any, preventDefault: () => {} })
    fireEvent.drop(third, { dataTransfer: dataTransfer as any, preventDefault: () => {} })
    expect(onConfigChange).toHaveBeenCalledTimes(1)
    const newConfig = onConfigChange.mock.calls[0][0] as DataSourceConfig
    expect(newConfig.youtube_api.priority).toBe(3)
    expect(newConfig.ytdlp.priority).toBe(1)
    expect(newConfig.playwright.priority).toBe(2)
  })

  it('handles dragLeave and dragEnd without throwing', () => {
    const onConfigChange = jest.fn()
    render(<PriorityList config={defaultConfig} onConfigChange={onConfigChange} />)
    const items = document.querySelectorAll('[data-priority-item]')
    const first = items[0]
    const dataTransfer = { effectAllowed: 'move', setData: jest.fn(), getData: () => '' }
    fireEvent.dragStart(first, { dataTransfer: dataTransfer as any })
    fireEvent.dragLeave(first)
    fireEvent.dragEnd(first)
    expect(screen.getByText('YouTube Data API')).toBeInTheDocument()
  })

  it('renders with custom priority order', () => {
    const config: DataSourceConfig = {
      youtube_api: { enabled: true, quota_limit: 5000, priority: 3 },
      ytdlp: { enabled: true, use_proxy: false, priority: 1 },
      playwright: { enabled: true, use_proxy: false, priority: 2 },
    }
    const onConfigChange = jest.fn()
    render(<PriorityList config={config} onConfigChange={onConfigChange} />)
    expect(screen.getByText('yt-dlp')).toBeInTheDocument()
    const badges = screen.getAllByText(/\dº/)
    expect(badges.length).toBe(3)
  })
})
