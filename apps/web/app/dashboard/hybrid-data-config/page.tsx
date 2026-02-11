'use client'

import { DashboardShell } from '@/components/dashboard/dashboard-shell'
import { HybridDataConfigPage } from '@/components/dashboard/hybrid-data-config-page'

export default function HybridDataConfig() {
  return (
    <DashboardShell>
      <HybridDataConfigPage />
    </DashboardShell>
  )
}
