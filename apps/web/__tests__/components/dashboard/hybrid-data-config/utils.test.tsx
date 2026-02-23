import React from 'react'
import { render } from '@testing-library/react'
import '@testing-library/jest-dom'
import { getStatusIcon, getStatusColor } from '@/components/dashboard/configuracao/hybrid-data-config/utils'

describe('Hybrid Data Config Utils', () => {
  describe('getStatusIcon', () => {
    it('returns CheckCircle icon for success status', () => {
      const icon = getStatusIcon('success')
      expect(icon.props.className).toContain('text-green-600')
    })

    it('returns XCircle icon for error status', () => {
      const icon = getStatusIcon('error')
      expect(icon.props.className).toContain('text-red-600')
    })

    it('returns AlertTriangle icon for warning status', () => {
      const icon = getStatusIcon('warning')
      expect(icon.props.className).toContain('text-yellow-600')
    })

    it('returns Loader2 icon for unknown status', () => {
      const icon = getStatusIcon('unknown')
      expect(icon.props.className).toContain('animate-spin')
      expect(icon.props.className).toContain('text-gray-400')
    })
  })

  describe('getStatusColor', () => {
    it('returns green colors for success status', () => {
      const color = getStatusColor('success')
      expect(color).toBe('bg-green-100 text-green-800 border-green-200')
    })

    it('returns red colors for error status', () => {
      const color = getStatusColor('error')
      expect(color).toBe('bg-red-100 text-red-800 border-red-200')
    })

    it('returns yellow colors for warning status', () => {
      const color = getStatusColor('warning')
      expect(color).toBe('bg-yellow-100 text-yellow-800 border-yellow-200')
    })

    it('returns default colors for unknown status', () => {
      const color = getStatusColor('unknown')
      expect(color).toBe('bg-surface text-muted-foreground border-border')
    })
  })
})
