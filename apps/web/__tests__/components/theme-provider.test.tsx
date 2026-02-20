import React from 'react'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import { ThemeProvider } from '@/components/theme-provider'

jest.mock('next-themes', () => ({
  ThemeProvider: ({ children }: { children: React.ReactNode }) => <div data-testid="next-themes-provider">{children}</div>,
}))

describe('ThemeProvider', () => {
  it('renders children', () => {
    render(
      <ThemeProvider attribute="class" defaultTheme="system">
        <span>Child content</span>
      </ThemeProvider>
    )
    expect(screen.getByText('Child content')).toBeInTheDocument()
  })

  it('wraps children in next-themes provider', () => {
    const { container } = render(
      <ThemeProvider attribute="class">
        <span>Inside</span>
      </ThemeProvider>
    )
    expect(container.querySelector('[data-testid="next-themes-provider"]')).toBeInTheDocument()
    expect(screen.getByText('Inside')).toBeInTheDocument()
  })
})
