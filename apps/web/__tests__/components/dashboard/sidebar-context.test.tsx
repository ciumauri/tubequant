import React from 'react'
import { render, screen, fireEvent } from '@testing-library/react'
import '@testing-library/jest-dom'
import { SidebarProvider, useSidebar } from '@/components/dashboard/sidebar-context'

describe('SidebarContext', () => {
  it('provides sidebar context to children', () => {
    function TestComponent() {
      const { collapsed, mobileOpen, mounted } = useSidebar()
      return (
        <div>
          <span data-testid="sidebar-state">{collapsed ? 'collapsed' : 'expanded'}</span>
          <span data-testid="mobile-state">{mobileOpen ? 'mobile-open' : 'mobile-closed'}</span>
          <span data-testid="mounted-state">{mounted ? 'mounted' : 'not-mounted'}</span>
        </div>
      )
    }

    render(
      <SidebarProvider>
        <TestComponent />
      </SidebarProvider>
    )

    expect(screen.getByTestId('sidebar-state')).toHaveTextContent('expanded')
    expect(screen.getByTestId('mobile-state')).toHaveTextContent('mobile-closed')
  })

  it('toggles sidebar state', () => {
    function TestComponent() {
      const { collapsed, toggle } = useSidebar()
      return (
        <div>
          <span data-testid="sidebar-state">{collapsed ? 'collapsed' : 'expanded'}</span>
          <button onClick={toggle} data-testid="toggle-button">Toggle</button>
        </div>
      )
    }

    render(
      <SidebarProvider>
        <TestComponent />
      </SidebarProvider>
    )

    expect(screen.getByTestId('sidebar-state')).toHaveTextContent('expanded')
    
    fireEvent.click(screen.getByTestId('toggle-button'))
    
    expect(screen.getByTestId('sidebar-state')).toHaveTextContent('collapsed')
  })

  it('throws error when useSidebar is used outside provider', () => {
    function TestComponent() {
      const { collapsed } = useSidebar()
      return <span>{collapsed ? 'collapsed' : 'expanded'}</span>
    }

    expect(() => render(<TestComponent />)).toThrow('useSidebar must be used within SidebarProvider')
  })
})
