'use client'

import { DashboardShell } from '@/components/dashboard/dashboard-shell'
import { EarningsEstimatorPage } from '@/components/dashboard/earnings-estimator-page'

export default function EarningsEstimator() {
  return (
    <DashboardShell>
      <EarningsEstimatorPage />
    </DashboardShell>
  )
}
