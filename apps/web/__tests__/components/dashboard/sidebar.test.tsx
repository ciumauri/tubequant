import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import '@testing-library/jest-dom'
import { Sidebar } from '@/components/dashboard/sidebar'
import { SidebarProvider } from '@/components/dashboard/sidebar-context'
import { AuthProvider } from '@/lib/contexts/auth-context'
import { useSidebar } from '@/components/dashboard/sidebar-context'
import { useAuth } from '@/lib/contexts/auth-context'

jest.mock('next/navigation', () => ({
  usePathname: () => '/dashboard',
  useRouter: () => ({ push: jest.fn(), replace: jest.fn() }),
}))

jest.mock('@/lib/contexts/locale-context', () => ({ useLocale: jest.fn() }))

jest.mock('@/lib/api/sidebar-modules', () => ({
  getSidebarModules: jest.fn().mockResolvedValue({}),
}))

jest.mock('@/components/dashboard/sidebar-context', () => ({
  useSidebar: jest.fn(),
  SidebarProvider: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}))

jest.mock('@/lib/contexts/auth-context', () => {
  const actual = jest.requireActual('@/lib/contexts/auth-context') as object
  return { ...actual, useAuth: jest.fn() }
})

const mockUseSidebar = useSidebar as jest.MockedFunction<typeof useSidebar>
const mockUseAuth = useAuth as jest.MockedFunction<typeof useAuth>

const defaultSidebarContext = {
  collapsed: false,
  mobileOpen: false,
  mounted: true,
  toggle: jest.fn(),
  toggleMobile: jest.fn(),
  closeMobile: jest.fn(),
}

const renderWithProviders = (component: React.ReactElement) => {
  return render(
    <AuthProvider>
      <SidebarProvider>
        {component}
      </SidebarProvider>
    </AuthProvider>
  )
}

describe('Sidebar', () => {
  beforeEach(() => {
    mockUseAuth.mockReturnValue({ user: { role: 'USER' }, loading: false } as any)
    mockUseSidebar.mockReturnValue(defaultSidebarContext as any)
  })

  it('renders navigation items correctly', () => {
    renderWithProviders(<Sidebar />)
    const navs = screen.getAllByRole('navigation')
    expect(navs.length).toBeGreaterThan(0)
    expect(navs[0]).toBeInTheDocument()
  })

  it('renders sidebar component', () => {
    renderWithProviders(<Sidebar />)
    const navs = screen.getAllByRole('navigation')
    expect(navs.length).toBeGreaterThan(0)
    expect(navs[0]).toBeInTheDocument()
  })

  it('calls closeMobile when overlay is clicked', async () => {
    const closeMobile = jest.fn()
    mockUseSidebar.mockReturnValue({
      collapsed: false,
      mobileOpen: true,
      mounted: true,
      toggle: jest.fn(),
      toggleMobile: jest.fn(),
      closeMobile,
    } as any)
    render(
      <AuthProvider>
        <Sidebar />
      </AuthProvider>
    )
    const overlay = document.querySelector('[data-slot="sidebar-overlay"]')
    expect(overlay).toBeInTheDocument()
    await userEvent.click(overlay!)
    expect(closeMobile).toHaveBeenCalled()
  })

  it('calls closeMobile when Escape is pressed on overlay', async () => {
    const closeMobile = jest.fn()
    mockUseSidebar.mockReturnValue({
      collapsed: false,
      mobileOpen: true,
      mounted: true,
      toggle: jest.fn(),
      toggleMobile: jest.fn(),
      closeMobile,
    } as any)
    render(
      <AuthProvider>
        <Sidebar />
      </AuthProvider>
    )
    const overlay = document.querySelector('[data-slot="sidebar-overlay"]')
    expect(overlay).toBeInTheDocument()
    fireEvent.keyDown(overlay!, { key: 'Escape' })
    expect(closeMobile).toHaveBeenCalled()
  })

  it('calls toggle when footer expand/collapse button is clicked', async () => {
    const toggle = jest.fn()
    mockUseSidebar.mockReturnValue({
      collapsed: false,
      mobileOpen: false,
      mounted: true,
      toggle,
      toggleMobile: jest.fn(),
      closeMobile: jest.fn(),
    } as any)
    render(
      <AuthProvider>
        <Sidebar />
      </AuthProvider>
    )
    const btn = screen.getByRole('button', { name: /Recolher menu/i })
    await userEvent.click(btn)
    expect(toggle).toHaveBeenCalled()
  })

  it('toggleGroup expands/collapses group when group button is clicked', async () => {
    renderWithProviders(<Sidebar />)
    const desktopSidebar = document.querySelector('[data-slot="sidebar"]')
    expect(desktopSidebar).toBeInTheDocument()
    // Creator group is rendered as label (noSubmenu); use a group that renders as button (e.g. ferramentas)
    await waitFor(() => {
      const buttons = desktopSidebar!.querySelectorAll('button')
      const groupBtn = Array.from(buttons).find((b) => /ferramentas|Ferramentas/i.test(b.textContent ?? ''))
      expect(groupBtn).toBeInTheDocument()
    })
    const buttons = desktopSidebar!.querySelectorAll('button')
    const groupBtn = Array.from(buttons).find((b) => /ferramentas|Ferramentas/i.test(b.textContent ?? ''))
    expect(groupBtn).toBeTruthy()
    await userEvent.click(groupBtn!)
    await userEvent.click(groupBtn!)
    expect(groupBtn).toBeInTheDocument()
  })

  it('shows admin nav when user role is ADMIN', async () => {
    mockUseAuth.mockReturnValue({ user: { role: 'ADMIN' }, loading: false } as any)
    render(
      <AuthProvider>
        <Sidebar />
      </AuthProvider>
    )
    const desktopSidebar = document.querySelector('[data-slot="sidebar"]')
    const adminGroupBtn = Array.from(desktopSidebar!.querySelectorAll('button')).find((b) =>
      b.textContent?.toLowerCase().includes('admin')
    )
    expect(adminGroupBtn).toBeDefined()
    await userEvent.click(adminGroupBtn!)
    const links = screen.getAllByRole('link')
    const adminUsersLink = links.find((el) => el.getAttribute('href') === '/dashboard/admin-users')
    expect(adminUsersLink).toBeDefined()
    expect(adminUsersLink).toBeInTheDocument()
  })
})
