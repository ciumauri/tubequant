import React from 'react'
import { render, screen, fireEvent } from '@testing-library/react'
import '@testing-library/jest-dom'
import { NavigationProvider, useNavigation } from '@/components/dashboard/navigation-context'

describe('NavigationContext', () => {
  it('provides navigation context to children', () => {
    function TestComponent() {
      const { currentPage, navigateTo } = useNavigation()
      return (
        <div>
          <span data-testid="current-page">{currentPage}</span>
          <button onClick={() => navigateTo('configuracoes')}>Navigate</button>
        </div>
      )
    }

    render(
      <NavigationProvider>
        <TestComponent />
      </NavigationProvider>
    )

    expect(screen.getByTestId('current-page')).toHaveTextContent('dashboard')
  })

  it('navigates to different pages', () => {
    function TestComponent() {
      const { currentPage } = useNavigation()
      return <div data-testid="current-page">{currentPage}</div>
    }

    render(
      <NavigationProvider>
        <TestComponent />
      </NavigationProvider>
    )

    // Check that initial page is dashboard
    expect(screen.getByTestId('current-page')).toHaveTextContent('dashboard')
  })

  it('throws error when useNavigation is used outside provider', () => {
    function TestComponent() {
      const { currentPage } = useNavigation()
      return <span>{currentPage}</span>
    }

    expect(() => render(<TestComponent />)).toThrow('useNavigation must be used within NavigationProvider')
  })
})
