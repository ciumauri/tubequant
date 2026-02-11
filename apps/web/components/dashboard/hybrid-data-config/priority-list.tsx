'use client'

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

const PRIORITY_ITEMS = [
  { order: 1, label: 'YouTube Data API', subtitle: 'Fonte primária', badgeClass: 'bg-brand text-white' },
  { order: 2, label: 'yt-dlp', subtitle: 'Scraping de metadados', badgeClass: 'bg-secondary text-white' },
  { order: 3, label: 'Playwright', subtitle: 'Browser automation', badgeClass: 'bg-accent text-white' },
] as const

export function PriorityList() {
  return (
    <Card className="border-border" data-slot="hybrid-data-priority-list">
      <CardHeader>
        <CardTitle className="text-foreground">
          Ordem de Prioridade das Fontes
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="space-y-3">
          {PRIORITY_ITEMS.map((item) => (
            <div
              key={item.order}
              className="flex items-center justify-between rounded-lg border border-border bg-surface p-3"
            >
              <div className="flex items-center gap-2">
                <span
                  className={`rounded-full border px-2 py-1 text-xs ${item.badgeClass}`}
                >
                  {item.order}º
                </span>
                <span>{item.label}</span>
              </div>
              <span className="text-sm text-muted-foreground">
                {item.subtitle}
              </span>
            </div>
          ))}
        </div>
        <p className="mt-4 text-sm text-muted-foreground">
          O sistema tentará as fontes em ordem de prioridade. Se uma fonte
          falhar, automaticamente tentará a próxima.
        </p>
      </CardContent>
    </Card>
  )
}
