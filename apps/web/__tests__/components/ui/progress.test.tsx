import React from 'react'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import { Progress } from '@/components/ui/progress'

describe('Progress', () => {
  it('renders with default value 0', () => {
    const { container } = render(<Progress />)
    const bar = container.querySelector('[class*="bg-primary"]')
    expect(bar).toBeInTheDocument()
    expect(bar).toHaveStyle({ width: '0%' })
  })

  it('renders with value and max', () => {
    const { container } = render(<Progress value={50} max={100} />)
    const bar = container.querySelector('[class*="bg-primary"]')
    expect(bar).toHaveStyle({ width: '50%' })
  })

  it('clamps value to 0-100%', () => {
    const { container } = render(<Progress value={150} max={100} />)
    const bar = container.querySelector('[class*="bg-primary"]')
    expect(bar).toHaveStyle({ width: '100%' })
  })

  it('handles custom max', () => {
    const { container } = render(<Progress value={25} max={50} />)
    const bar = container.querySelector('[class*="bg-primary"]')
    expect(bar).toHaveStyle({ width: '50%' })
  })

  it('applies custom className', () => {
    const { container } = render(<Progress className="custom-progress" />)
    const wrapper = container.firstChild
    expect(wrapper).toHaveClass('custom-progress')
  })
})
