'use client'

import { AnalyticsScript } from '@/components/landing/analytics-script'
import { ThemeProvider } from '@/components/theme-provider'

export default function LandingLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <ThemeProvider
      attribute="class"
      defaultTheme="light"
      enableSystem
      disableTransitionOnChange
    >
      <div className="min-h-screen">
        <AnalyticsScript />
        {children}
      </div>
    </ThemeProvider>
  )
}
