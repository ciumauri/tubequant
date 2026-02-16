'use client'

import { useState } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { GripVertical, Database, Globe, Play } from 'lucide-react'
import { type DataSourceConfig, type DataSourceKey } from './types'

interface PriorityItem {
  key: DataSourceKey
  label: string
  subtitle: string
  icon: React.ComponentType<{ className?: string }>
  badgeClass: string
}

const SOURCE_INFO: Record<DataSourceKey, PriorityItem> = {
  youtube_api: {
    key: 'youtube_api',
    label: 'YouTube Data API',
    subtitle: 'Fonte primária',
    icon: Globe,
    badgeClass: 'bg-brand text-white'
  },
  ytdlp: {
    key: 'ytdlp',
    label: 'yt-dlp',
    subtitle: 'Scraping de metadados',
    icon: Database,
    badgeClass: 'bg-secondary text-white'
  },
  playwright: {
    key: 'playwright',
    label: 'Playwright',
    subtitle: 'Browser automation',
    icon: Play,
    badgeClass: 'bg-accent text-white'
  }
}

interface PriorityListProps {
  config: DataSourceConfig
  onConfigChange: (config: DataSourceConfig) => void
}

export function PriorityList({ config, onConfigChange }: PriorityListProps) {
  // Ordenar fontes por prioridade
  const sortedSources = Object.entries(config)
    .filter(([key]) => key in SOURCE_INFO)
    .sort(([, a], [, b]) => a.priority - b.priority)
    .map(([key]) => SOURCE_INFO[key as DataSourceKey])

  const moveItem = (fromIndex: number, toIndex: number) => {
    const newSources = [...sortedSources]
    const [movedItem] = newSources.splice(fromIndex, 1)
    newSources.splice(toIndex, 0, movedItem)

    // Atualizar prioridades no config
    const newConfig = { ...config }
    newSources.forEach((source, index) => {
      if (source.key === 'youtube_api') {
        newConfig.youtube_api = {
          ...newConfig.youtube_api,
          priority: index + 1
        }
      } else if (source.key === 'ytdlp') {
        newConfig.ytdlp = {
          ...newConfig.ytdlp,
          priority: index + 1
        }
      } else if (source.key === 'playwright') {
        newConfig.playwright = {
          ...newConfig.playwright,
          priority: index + 1
        }
      }
    })

    onConfigChange(newConfig)
  }

  return (
    <Card className="border-border" data-slot="hybrid-data-priority-list">
      <CardHeader>
        <CardTitle className="text-foreground">
          Ordem de Prioridade das Fontes
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="space-y-2">
          {sortedSources.map((source, index) => {
            const Icon = source.icon
            return (
              <div
                key={source.key}
                className="flex items-center justify-between rounded-lg border border-border bg-surface p-3 group hover:bg-surface-raised transition-colors"
              >
                <div className="flex items-center gap-3">
                  <button
                    type="button"
                    className="cursor-grab active:cursor-grabbing text-muted-foreground hover:text-foreground transition-colors"
                    onMouseDown={() => {
                      // Implementar drag & drop simples
                      const handleMouseMove = (e: MouseEvent) => {
                        const element = document.elementFromPoint(e.clientX, e.clientY)
                        const targetElement = element?.closest('[data-priority-item]')
                        
                        if (targetElement) {
                          const targetIndex = parseInt(targetElement.getAttribute('data-priority-index') || '0')
                          if (targetIndex !== index) {
                            moveItem(index, targetIndex)
                            document.removeEventListener('mousemove', handleMouseMove)
                            document.removeEventListener('mouseup', handleMouseUp)
                          }
                        }
                      }
                      
                      const handleMouseUp = () => {
                        document.removeEventListener('mousemove', handleMouseMove)
                        document.removeEventListener('mouseup', handleMouseUp)
                      }
                      
                      document.addEventListener('mousemove', handleMouseMove)
                      document.addEventListener('mouseup', handleMouseUp)
                    }}
                  >
                    <GripVertical className="h-4 w-4" />
                  </button>
                  
                  <span
                    className={`rounded-full border px-2 py-1 text-xs ${source.badgeClass}`}
                  >
                    {config[source.key].priority}º
                  </span>
                  
                  <Icon className="h-4 w-4 text-muted-foreground" />
                  <span>{source.label}</span>
                </div>
                
                <span className="text-sm text-muted-foreground">
                  {source.subtitle}
                </span>
              </div>
            )
          })}
        </div>
        <p className="mt-4 text-sm text-muted-foreground">
          O sistema tentará as fontes em ordem de prioridade. Se uma fonte
          falhar, automaticamente tentará a próxima. Arraste para reordenar.
        </p>
      </CardContent>
    </Card>
  )
}
