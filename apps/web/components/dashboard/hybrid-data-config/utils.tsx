'use client'

import { CheckCircle, XCircle, AlertTriangle, Loader2 } from 'lucide-react'

export function getStatusIcon(status: string) {
  switch (status) {
    case 'success':
      return <CheckCircle className="size-4 text-green-600" />
    case 'error':
      return <XCircle className="size-4 text-red-600" />
    case 'warning':
      return <AlertTriangle className="size-4 text-yellow-600" />
    default:
      return <Loader2 className="size-4 animate-spin text-gray-400" />
  }
}

export function getStatusColor(status: string): string {
  switch (status) {
    case 'success':
      return 'bg-green-100 text-green-800 border-green-200'
    case 'error':
      return 'bg-red-100 text-red-800 border-red-200'
    case 'warning':
      return 'bg-yellow-100 text-yellow-800 border-yellow-200'
    default:
      return 'bg-surface text-muted-foreground border-border'
  }
}
