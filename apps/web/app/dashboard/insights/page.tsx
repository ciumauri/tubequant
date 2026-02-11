'use client'

import { DashboardShell } from '@/components/dashboard/dashboard-shell'
import { InsightsDashboard } from '@/components/dashboard/insights-dashboard'

export default function InsightsPage() {
  return (
    <DashboardShell>
      <InsightsDashboard />
    </DashboardShell>
  )
}
