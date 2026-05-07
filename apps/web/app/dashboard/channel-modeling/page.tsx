'use client'

import { DashboardShell } from '@/components/dashboard/dashboard-shell'
import { ChannelModeling } from '@/components/dashboard/channel-modeling'

export default function ChannelModelingPage() {
  return (
    <DashboardShell>
      <ChannelModeling />
    </DashboardShell>
  )
}
