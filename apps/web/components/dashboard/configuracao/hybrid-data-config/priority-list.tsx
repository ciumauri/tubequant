'use client'

import { useState } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { GripVertical, Database, Globe, Play } from 'lucide-react'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'
import { type DataSourceConfig, type DataSourceKey } from './types'

interface PriorityItem {
  key: DataSourceKey
  labelKey: string
  subtitleKey: string
  icon: React.ComponentType<{ className?: string }>
  badgeClass: string
}

const SOURCE_INFO: Record<DataSourceKey, PriorityItem> = {
  youtube_api: {
    key: 'youtube_api',
    labelKey: 'hybridData.sourceYouTubeApi',
    subtitleKey: 'hybridData.primarySource',
    icon: Globe,
    badgeClass: 'bg-brand text-white'
  },
  ytdlp: {
    key: 'ytdlp',
    labelKey: 'hybridData.sourceYtdlp',
    subtitleKey: 'hybridData.metadataScraping',
    icon: Database,
    badgeClass: 'bg-secondary text-white'
  },
  playwright: {
    key: 'playwright',
    labelKey: 'hybridData.sourcePlaywright',
    subtitleKey: 'hybridData.browserAutomation',
    icon: Play,
    badgeClass: 'bg-accent text-white'
  }
}

interface PriorityListProps {
  config: DataSourceConfig
  onConfigChange: (config: DataSourceConfig) => void
}

export function PriorityList({ config, onConfigChange }: PriorityListProps) {
  useLocale()
  // Ordenar fontes por prioridade
  const sortedSources = Object.entries(config)
    .filter(([key]) => key in SOURCE_INFO)
    .sort(([, a], [, b]) => a.priority - b.priority)
    .map(([key]) => SOURCE_INFO[key as DataSourceKey])

  const [draggedItem, setDraggedItem] = useState<DataSourceKey | null>(null)
  const [dragOverItem, setDragOverItem] = useState<DataSourceKey | null>(null)

  const handleDragStart = (e: React.DragEvent, sourceKey: DataSourceKey) => {
    setDraggedItem(sourceKey)
    e.dataTransfer.effectAllowed = 'move'
    e.dataTransfer.setData('text/plain', sourceKey)
  }

  const handleDragOver = (e: React.DragEvent, sourceKey: DataSourceKey) => {
    e.preventDefault()
    e.dataTransfer.dropEffect = 'move'
    setDragOverItem(sourceKey)
  }

  const handleDragLeave = () => {
    setDragOverItem(null)
  }

  const handleDrop = (e: React.DragEvent, targetKey: DataSourceKey) => {
    e.preventDefault()
    setDragOverItem(null)
    
    if (!draggedItem || draggedItem === targetKey) return

    const draggedIndex = sortedSources.findIndex(s => s.key === draggedItem)
    const targetIndex = sortedSources.findIndex(s => s.key === targetKey)
    
    moveItem(draggedIndex, targetIndex)
    setDraggedItem(null)
  }

  const handleDragEnd = () => {
    setDraggedItem(null)
    setDragOverItem(null)
  }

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
        <CardTitle className="text-sm font-medium text-foreground">
          {t('hybridData.priorityTitle', 'Ordem de Prioridade das Fontes')}
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="space-y-2">
          {sortedSources.map((source, index) => {
            const Icon = source.icon
            const isDragging = draggedItem === source.key
            const isDragOver = dragOverItem === source.key
            
            return (
              <div
                key={source.key}
                draggable
                onDragStart={(e) => handleDragStart(e, source.key)}
                onDragOver={(e) => handleDragOver(e, source.key)}
                onDragLeave={handleDragLeave}
                onDrop={(e) => handleDrop(e, source.key)}
                onDragEnd={handleDragEnd}
                className={`
                  flex items-center justify-between rounded-lg border border-border bg-surface p-3 
                  transition-all duration-200 cursor-move
                  ${isDragging ? 'opacity-50 scale-95' : ''}
                  ${isDragOver ? 'border-primary bg-surface-raised scale-102' : ''}
                  ${!isDragging && !isDragOver ? 'hover:bg-surface-raised' : ''}
                `}
                data-priority-item={source.key}
                data-priority-index={index}
              >
                <div className="flex items-center gap-3">
                  <div className="cursor-grab active:cursor-grabbing text-muted-foreground hover:text-foreground transition-colors">
                    <GripVertical className="h-4 w-4" />
                  </div>
                  
                  <span
                    className={`rounded-full border px-2 py-1 text-xs font-medium ${source.badgeClass}`}
                  >
                    {config[source.key].priority}º
                  </span>
                  
                  <Icon className="h-4 w-4 text-muted-foreground" />
                  <span className="font-medium">{t(source.labelKey, source.key === 'youtube_api' ? 'YouTube Data API' : source.key === 'ytdlp' ? 'yt-dlp' : 'Playwright')}</span>
                </div>
                
                <span className="text-sm text-muted-foreground">
                  {t(source.subtitleKey, '')}
                </span>
              </div>
            )
          })}
        </div>
        <p className="mt-4 text-sm text-muted-foreground">
          {t('hybridData.priorityHint', 'O sistema tentará as fontes em ordem de prioridade. Se uma fonte falhar, automaticamente tentará a próxima. Arraste para reordenar.')}
        </p>
      </CardContent>
    </Card>
  )
}
