import { Metadata } from 'next'
import { AnalyticsScript } from '@/components/landing/analytics-script'

export const metadata: Metadata = {
  metadataBase: new URL('https://tubequant.com'),
  alternates: {
    canonical: '/',
  },
}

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
