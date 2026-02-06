'use client'

import type { ComponentProps } from 'react'
import { twMerge } from 'tailwind-merge'

export interface SparklineProps {
  data: number[]
  width?: number
  height?: number
  color?: string
  className?: string
}

export function Sparkline({
  data,
  width = 80,
  height = 28,
  color = 'var(--success)',
  className,
}: SparklineProps) {
  if (!data.length) return null

  const min = Math.min(...data)
  const max = Math.max(...data)
  const range = max - min || 1
  const padding = 2
  const innerW = width - padding * 2
  const innerH = height - padding * 2

  const points = data.map((value, i) => {
    const x = padding + (i / (data.length - 1)) * innerW
    const y = padding + innerH - ((value - min) / range) * innerH
    return `${x},${y}`
  })

  const pathD = `M ${points.join(' L ')}`
  const gradientId = `spark-${data.join('-').slice(0, 20)}`
  const areaPoints = [
    `${padding},${height - padding}`,
    ...points,
    `${width - padding},${height - padding}`,
  ]
  const areaD = `M ${areaPoints.join(' L ')} Z`

  return (
    <svg
      data-slot="sparkline"
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      className={twMerge(className)}
      aria-hidden
    >
      <defs>
        <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity={0.25} />
          <stop offset="100%" stopColor={color} stopOpacity={0} />
        </linearGradient>
      </defs>
      <path d={areaD} fill={`url(#${gradientId})`} />
      <path
        d={pathD}
        fill="none"
        stroke={color}
        strokeWidth={1.5}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  )
}
