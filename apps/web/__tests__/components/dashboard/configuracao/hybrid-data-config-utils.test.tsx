import React from 'react'
import { render } from '@testing-library/react'
import '@testing-library/jest-dom'
import { getStatusIcon, getStatusColor } from '@/components/dashboard/configuracao/hybrid-data-config/utils'

describe('hybrid-data-config utils', () => {
  describe('getStatusIcon', () => {
    it('returns element for success', () => {
      const { container } = render(<>{getStatusIcon('success')}</>)
      expect(container.firstChild).toBeInTheDocument()
    })

    it('returns element for error', () => {
      const { container } = render(<>{getStatusIcon('error')}</>)
      expect(container.firstChild).toBeInTheDocument()
    })

    it('returns element for warning', () => {
      const { container } = render(<>{getStatusIcon('warning')}</>)
      expect(container.firstChild).toBeInTheDocument()
    })

    it('returns element for default', () => {
      const { container } = render(<>{getStatusIcon('unknown')}</>)
      expect(container.firstChild).toBeInTheDocument()
    })
  })

  describe('getStatusColor', () => {
    it('returns success classes for success', () => {
      expect(getStatusColor('success')).toContain('green')
    })

    it('returns error classes for error', () => {
      expect(getStatusColor('error')).toContain('red')
    })

    it('returns warning classes for warning', () => {
      expect(getStatusColor('warning')).toContain('yellow')
    })

    it('returns default for other', () => {
      expect(getStatusColor('pending')).toContain('surface')
    })
  })
})
