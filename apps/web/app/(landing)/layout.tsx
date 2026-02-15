'use client'

import { AnalyticsScript } from '@/components/landing/analytics-script'

export default function LandingLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <div className="min-h-screen">
      <AnalyticsScript />
      {children}
    </div>
  )
}
