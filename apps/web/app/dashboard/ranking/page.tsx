'use client'

import { DashboardShell } from '@/components/dashboard/dashboard-shell'
import { RankingPage } from '@/components/dashboard/ranking-page'

export default function Ranking() {
  return (
    <DashboardShell>
      <RankingPage />
    </DashboardShell>
  )
}
