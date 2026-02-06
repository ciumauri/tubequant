"use client"

import React from "react"

import { ExternalLink, Eye, Bookmark } from "lucide-react"
import { cn } from "@/lib/utils"
import { Sparkline } from "./sparkline"

interface OutlierVideo {
  id: string
  thumbnail: string
  title: string
  channel: string
  vph: number
  vphLevel: "high" | "very-high" | "extreme"
  trend: number[]
  publishedAgo: string
}

const mockOutliers: OutlierVideo[] = [
  {
    id: "1",
    thumbnail: "",
    title: "Como a IA Está Mudando o Mercado de Trabalho em 2026",
    channel: "Tech Insider BR",
    vph: 14200,
    vphLevel: "extreme",
    trend: [200, 800, 2100, 5600, 8400, 11200, 13800, 14200],
    publishedAgo: "3h",
  },
  {
    id: "2",
    thumbnail: "",
    title: "Investimentos Seguros Para Iniciantes - Guia Completo",
    channel: "Finanças Pro",
    vph: 8750,
    vphLevel: "very-high",
    trend: [150, 400, 1200, 3400, 5600, 7200, 8100, 8750],
    publishedAgo: "5h",
  },
  {
    id: "3",
    thumbnail: "",
    title: "Treino HIIT de 15 Minutos Que Realmente Funciona",
    channel: "Corpo em Forma",
    vph: 6320,
    vphLevel: "very-high",
    trend: [100, 350, 900, 2100, 3800, 4900, 5700, 6320],
    publishedAgo: "4h",
  },
  {
    id: "4",
    thumbnail: "",
    title: "React 19 - As 10 Novidades Que Você Precisa Conhecer",
    channel: "Dev Samurai",
    vph: 5180,
    vphLevel: "high",
    trend: [80, 200, 600, 1500, 2800, 3900, 4600, 5180],
    publishedAgo: "6h",
  },
  {
    id: "5",
    thumbnail: "",
    title: "O Segredo dos YouTubers com Milhões de Views",
    channel: "Grow Tube",
    vph: 4890,
    vphLevel: "high",
    trend: [120, 280, 750, 1800, 2900, 3700, 4400, 4890],
    publishedAgo: "7h",
  },
  {
    id: "6",
    thumbnail: "",
    title: "Minecraft Hardcore - Dia 1000 Sobrevivendo",
    channel: "GameZone BR",
    vph: 4210,
    vphLevel: "high",
    trend: [90, 250, 680, 1400, 2300, 3100, 3700, 4210],
    publishedAgo: "8h",
  },
]

const vphBadgeVariants = {
  extreme: "bg-[hsl(160_84%_52%/0.15)] text-success ring-1 ring-inset ring-[hsl(160_84%_52%/0.3)]",
  "very-high": "bg-[hsl(200_70%_50%/0.15)] text-info ring-1 ring-inset ring-[hsl(200_70%_50%/0.3)]",
  high: "bg-[hsl(38_92%_50%/0.15)] text-warning ring-1 ring-inset ring-[hsl(38_92%_50%/0.3)]",
}

const sparklineColors = {
  extreme: "hsl(160 84% 52%)",
  "very-high": "hsl(200 70% 50%)",
  high: "hsl(38 92% 50%)",
}

function ThumbnailPlaceholder({ title }: { title: string }) {
  const initials = title
    .split(" ")
    .slice(0, 2)
    .map((w) => w[0])
    .join("")
    .toUpperCase()

  return (
    <div
      data-slot="thumbnail"
      className="flex h-10 w-16 shrink-0 items-center justify-center rounded-md bg-surface-overlay text-[10px] font-bold text-foreground-subtle"
    >
      {initials}
    </div>
  )
}

function OutlierTableRoot({ children }: { children: React.ReactNode }) {
  return (
    <div
      data-slot="outlier-table"
      className="overflow-hidden rounded-xl border border-border bg-surface-raised"
    >
      {children}
    </div>
  )
}

function OutlierTableHeader({ children }: { children: React.ReactNode }) {
  return (
    <div
      data-slot="outlier-table-header"
      className="flex items-center justify-between border-b border-border px-5 py-4"
    >
      {children}
    </div>
  )
}

function OutlierTableContent({ children }: { children: React.ReactNode }) {
  return (
    <div data-slot="outlier-table-content" className="overflow-x-auto">
      <table className="w-full min-w-[700px]">
        {children}
      </table>
    </div>
  )
}

export function OutlierTable() {
  return (
    <OutlierTableRoot>
      <OutlierTableHeader>
        <div>
          <h2 className="text-base font-semibold text-foreground">
            Outliers Detectados
          </h2>
          <p className="mt-0.5 text-xs text-foreground-subtle">
            Vídeos com performance acima do esperado nas últimas 24h
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full bg-primary-glow px-3 py-1 text-xs font-semibold text-success">
          <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-primary" />
          Ao vivo
        </span>
      </OutlierTableHeader>

      <OutlierTableContent>
        <thead>
          <tr className="border-b border-border">
            <th className="px-5 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">
              Vídeo
            </th>
            <th className="px-5 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">
              Canal
            </th>
            <th className="px-5 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">
              VPH
            </th>
            <th className="px-5 py-3 text-center text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">
              Tendência
            </th>
            <th className="px-5 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">
              Ações
            </th>
          </tr>
        </thead>
        <tbody>
          {mockOutliers.map((video, idx) => (
            <tr
              key={video.id}
              data-slot="outlier-row"
              className={cn(
                "group transition-colors hover:bg-accent/50",
                idx !== mockOutliers.length - 1 && "border-b border-border"
              )}
            >
              <td className="px-5 py-3.5">
                <div className="flex items-center gap-3">
                  <ThumbnailPlaceholder title={video.title} />
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-foreground max-w-[280px]">
                      {video.title}
                    </p>
                    <p className="mt-0.5 text-[11px] text-foreground-subtle">
                      {video.publishedAgo} atrás
                    </p>
                  </div>
                </div>
              </td>
              <td className="px-5 py-3.5">
                <span className="text-sm text-foreground-subtle">
                  {video.channel}
                </span>
              </td>
              <td className="px-5 py-3.5 text-right">
                <span
                  data-slot="vph-badge"
                  className={cn(
                    "inline-flex items-center rounded-full px-2.5 py-1 text-xs font-bold tabular-nums",
                    vphBadgeVariants[video.vphLevel]
                  )}
                >
                  {video.vph.toLocaleString("pt-BR")}
                </span>
              </td>
              <td className="px-5 py-3.5">
                <div className="flex justify-center">
                  <Sparkline
                    data={video.trend}
                    width={80}
                    height={28}
                    color={sparklineColors[video.vphLevel]}
                  />
                </div>
              </td>
              <td className="px-5 py-3.5">
                <div className="flex items-center justify-end gap-1">
                  <button
                    type="button"
                    aria-label={`Ver detalhes de "${video.title}"`}
                    className="rounded-lg p-2 text-foreground-subtle transition-colors hover:bg-surface-overlay hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    <Eye className="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    aria-label={`Salvar "${video.title}"`}
                    className="rounded-lg p-2 text-foreground-subtle transition-colors hover:bg-surface-overlay hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    <Bookmark className="h-4 w-4" />
                  </button>
                  <a
                    href="#"
                    aria-label={`Abrir "${video.title}" no YouTube`}
                    className="rounded-lg p-2 text-foreground-subtle transition-colors hover:bg-surface-overlay hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    <ExternalLink className="h-4 w-4" />
                  </a>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </OutlierTableContent>
    </OutlierTableRoot>
  )
}
