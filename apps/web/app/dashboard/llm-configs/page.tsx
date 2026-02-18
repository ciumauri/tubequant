'use client'

import { DashboardShell } from '@/components/dashboard/dashboard-shell'
import { LLMConfigs } from '@/components/dashboard/llm-configs'

export default function LLMConfigsPage() {
  return (
    <DashboardShell>
      <LLMConfigs />
    </DashboardShell>
  )
}
