'use client'

import { useEffect, useRef, useState } from 'react'
import { ChevronDown, Rocket } from 'lucide-react'
import { listLaunches, setActiveLaunch, LaunchListItem } from '@/lib/api/starter'
import { translateNicheName } from '@/lib/i18n/translate'
import { cn } from '@/lib/utils'

interface LaunchSelectorProps {
  /** launch_id atualmente em uso pela ferramenta */
  currentLaunchId: string | null
  /** Chamado quando o usuário escolhe outro lançamento */
  onSelect: (launch: LaunchListItem) => void
  /** Opcional: sobrescreve nome e mercado exibidos do lançamento atual (ex.: após editar) para evitar refresh */
  currentLaunchDisplay?: { name: string; target_market: string } | null
  className?: string
}

export function LaunchSelector({ currentLaunchId, onSelect, currentLaunchDisplay, className }: LaunchSelectorProps) {
  const [launches, setLaunches] = useState<LaunchListItem[]>([])
  const [open, setOpen] = useState(false)
  const [loading, setLoading] = useState(false)
  const ref = useRef<HTMLDivElement>(null)

  const current = launches.find((l) => l.id === currentLaunchId)
  const displayName = currentLaunchDisplay?.name ?? current?.name ?? ''
  const displayMarket = (currentLaunchDisplay?.target_market || current?.target_market || 'BR').toUpperCase()

  useEffect(() => {
    listLaunches()
      .then((res) => setLaunches(res.launches.filter((l) => !l.is_archived)))
      .catch(() => {})
  }, [])

  // Fecha ao clicar fora
  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', handler)
    return () => document.removeEventListener('mousedown', handler)
  }, [])

  const handleSelect = async (launch: LaunchListItem) => {
    if (launch.id === currentLaunchId) { setOpen(false); return }
    setLoading(true)
    try {
      await setActiveLaunch(launch.id)
      onSelect(launch)
    } catch {
      // silencioso
    } finally {
      setLoading(false)
      setOpen(false)
    }
  }

  const marketLabel = displayMarket === 'GLOBAL' ? 'Global' : 'BR'
  const marketBadge = (
    <span className={cn(
      'shrink-0 rounded px-1.5 py-0.5 text-[10px] font-medium',
      displayMarket === 'GLOBAL'
        ? 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-200'
        : 'bg-muted text-muted-foreground'
    )}>
      {marketLabel}
    </span>
  )

  if (launches.length <= 1 && (current || displayName)) {
    // Apenas um lançamento — exibe como badge simples, sem dropdown
    return (
      <div className={cn('flex items-center gap-1.5 rounded-lg border border-border/60 bg-muted/40 px-3 py-1.5', className)}>
        <Rocket className="size-3.5 shrink-0 text-primary" />
        <span className="max-w-[200px] truncate text-xs font-medium text-foreground">
          {displayName}
        </span>
        {marketBadge}
        {current?.niche_name && (
          <span className="hidden text-xs text-muted-foreground sm:inline">· {translateNicheName(current.niche_name)}</span>
        )}
      </div>
    )
  }

  return (
    <div ref={ref} className={cn('relative', className)}>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        disabled={loading}
        className={cn(
          'flex items-center gap-1.5 rounded-lg border border-border/60 bg-muted/40 px-3 py-1.5 text-xs font-medium transition-colors hover:bg-muted',
          open && 'bg-muted',
          loading && 'opacity-60',
        )}
      >
        <Rocket className="size-3.5 shrink-0 text-primary" />
        {(current || displayName) ? (
          <>
            <span className="max-w-[180px] truncate text-foreground">{displayName}</span>
            {marketBadge}
            {current?.niche_name && (
              <span className="hidden text-muted-foreground sm:inline">· {translateNicheName(current.niche_name)}</span>
            )}
          </>
        ) : (
          <span className="text-muted-foreground">Selecionar lançamento</span>
        )}
        <ChevronDown className={cn('size-3.5 text-muted-foreground transition-transform', open && 'rotate-180')} />
      </button>

      {open && (
        <div className="absolute left-0 top-full z-50 mt-1 w-64 overflow-hidden rounded-xl border border-border bg-popover shadow-lg">
          <p className="border-b border-border px-3 py-2 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
            Seus lançamentos
          </p>
          <ul className="max-h-56 overflow-y-auto py-1">
            {launches.map((l) => (
              <li key={l.id}>
                <button
                  type="button"
                  onClick={() => handleSelect(l)}
                  className={cn(
                    'flex w-full items-center gap-2 px-3 py-2.5 text-left text-sm transition-colors hover:bg-muted',
                    l.id === currentLaunchId && 'bg-primary/10 font-semibold text-primary',
                  )}
                >
                  <Rocket className={cn('size-3.5 shrink-0', l.id === currentLaunchId ? 'text-primary' : 'text-muted-foreground')} />
                  <div className="min-w-0">
                    <p className="truncate leading-tight">{l.name}</p>
                    <p className="flex items-center gap-1.5 truncate text-xs text-muted-foreground">
                      <span className={cn(
                        'rounded px-1 py-0.5 text-[10px] font-medium',
                        (l.target_market || 'BR') === 'GLOBAL' ? 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-200' : 'bg-muted'
                      )}>
                        {(l.target_market || 'BR') === 'GLOBAL' ? 'Global' : 'BR'}
                      </span>
                      {l.niche_name && <>{translateNicheName(l.niche_name)}</>}
                    </p>
                  </div>
                  {l.id === currentLaunchId && (
                    <span className="ml-auto shrink-0 rounded-full bg-primary/20 px-1.5 py-0.5 text-[10px] font-semibold text-primary">
                      ativo
                    </span>
                  )}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
