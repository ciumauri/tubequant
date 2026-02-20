import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import { Sidebar } from '@/components/dashboard/sidebar'
import { SidebarProvider } from '@/components/dashboard/sidebar-context'
import { AuthProvider } from '@/lib/contexts/auth-context'

// Mock do next/navigation
jest.mock('next/navigation', () => ({
  usePathname: () => '/dashboard',
  useRouter: () => ({
    push: jest.fn(),
    replace: jest.fn(),
  }),
}))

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
})
