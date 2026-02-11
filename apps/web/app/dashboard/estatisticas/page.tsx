'use client'

import { DashboardShell } from '@/components/dashboard/dashboard-shell'
import { ChannelStatsPage } from '@/components/dashboard/channel-stats-page'

export default function EstatisticasPage() {
  return (
    <DashboardShell>
      <ChannelStatsPage />
    </DashboardShell>
  )
}
