import React, { ReactElement } from 'react'
import { render, RenderOptions } from '@testing-library/react'
import { NotificationProvider } from '@/components/dashboard/notification-context'

/** Wrapper com NotificationProvider para testes de componentes que usam useNotifications */
function AllTheProviders({ children }: { children: React.ReactNode }) {
  return <NotificationProvider>{children}</NotificationProvider>
}

function customRender(ui: ReactElement, options?: Omit<RenderOptions, 'wrapper'>) {
  return render(ui, {
    wrapper: AllTheProviders,
    ...options,
  })
}

export * from '@testing-library/react'
export { customRender as render, AllTheProviders }

// Evita que Jest reclame "must contain at least one test" ao importar este módulo
describe('test-utils', () => {
  it('exports render and AllTheProviders', () => {
    expect(typeof customRender).toBe('function')
    expect(AllTheProviders).toBeDefined()
  })
})
