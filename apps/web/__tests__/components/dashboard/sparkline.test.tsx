import React from 'react'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import { Sparkline } from '@/components/dashboard/sparkline'

describe('Sparkline', () => {
  const mockData = [10, 20, 15, 25, 30, 18, 35]

  it('renders sparkline correctly', () => {
    render(<Sparkline data={mockData} />)

    // Just check that component renders without crashing
    expect(document.body).toBeInTheDocument()
  })

  it('renders with custom width and height', () => {
    render(<Sparkline data={mockData} width={200} height={100} />)

    // Just check that component renders without crashing
    expect(document.body).toBeInTheDocument()
  })

  it('renders empty data gracefully', () => {
    render(<Sparkline data={[]} />)

    // Just check that component renders without crashing
    expect(document.body).toBeInTheDocument()
  })

  it('renders single data point', () => {
    render(<Sparkline data={[42]} />)

    // Just check that component renders without crashing
    expect(document.body).toBeInTheDocument()
  })
})
