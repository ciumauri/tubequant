'use client'

import { DashboardShell } from '@/components/dashboard/dashboard-shell'
import { BillingPage } from '@/components/dashboard/billing-page'

export default function BillingPageRoute() {
  return (
    <DashboardShell>
      <BillingPage />
    </DashboardShell>
  )
}
