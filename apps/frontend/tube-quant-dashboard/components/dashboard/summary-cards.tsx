"use client"

import React from "react"

import { Video, TrendingUp, Flame, ArrowUpRight, ArrowDownRight } from "lucide-react"
import { cn } from "@/lib/utils"

interface SummaryCardProps {
  title: string
  value: string
  change: number
  icon: React.ElementType
  accentColor: string
  accentBg: string
}

function SummaryCard({ title, value, change, icon: Icon, accentColor, accentBg }: SummaryCardProps) {
  const isPositive = change >= 0
  return (
    <div
      data-slot="summary-card"
      className="group relative overflow-hidden rounded-xl border border-border bg-surface-raised p-5 transition-colors hover:border-primary/20"
    >
      <div className="flex items-start justify-between">
        <div data-slot="summary-card-content" className="flex flex-col gap-1">
          <span className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">
            {title}
          </span>
          <span className="text-3xl font-bold tracking-tight text-foreground">
            {value}
          </span>
        </div>
        <div
          data-slot="summary-card-icon"
          className={cn("flex h-10 w-10 items-center justify-center rounded-lg", accentBg)}
        >
          <Icon className={cn("h-5 w-5", accentColor)} />
        </div>
      </div>
      <div data-slot="summary-card-change" className="mt-3 flex items-center gap-1.5">
        {isPositive ? (
          <ArrowUpRight className="h-3.5 w-3.5 text-success" />
        ) : (
          <ArrowDownRight className="h-3.5 w-3.5 text-destructive" />
        )}
        <span className={cn("text-xs font-semibold", isPositive ? "text-success" : "text-destructive")}>
          {isPositive ? "+" : ""}{change}%
        </span>
        <span className="text-xs text-foreground-subtle">vs. ontem</span>
      </div>
    </div>
  )
}

export function SummaryCards() {
  const cards: SummaryCardProps[] = [
    {
      title: "Vídeos Monitorados",
      value: "12.847",
      change: 4.3,
      icon: Video,
      accentColor: "text-info",
      accentBg: "bg-[hsl(200_70%_50%/0.12)]",
    },
    {
      title: "Média VPH da Rede",
      value: "3.241",
      change: 12.7,
      icon: TrendingUp,
      accentColor: "text-success",
      accentBg: "bg-primary-glow",
    },
    {
      title: "Outliers Detectados Hoje",
      value: "38",
      change: -2.1,
      icon: Flame,
      accentColor: "text-warning",
      accentBg: "bg-[hsl(38_92%_50%/0.12)]",
    },
  ]

  return (
    <div data-slot="summary-cards" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {cards.map((card) => (
        <SummaryCard key={card.title} {...card} />
      ))}
    </div>
  )
}
