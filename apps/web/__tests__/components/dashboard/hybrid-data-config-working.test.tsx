import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { HybridDataConfigPage } from '@/components/dashboard/configuracao/hybrid-data-config-page'
import { toast } from '@/lib/utils/toast'

// Mock do toast
jest.mock('@/lib/utils/toast', () => ({
  toast: {
    success: jest.fn(),
    error: jest.fn(),
  },
}))

describe('HybridDataConfigPage', () => {
  beforeEach(() => {
    jest.clearAllMocks()
  })

  it('renders the hybrid data config page', async () => {
    render(<HybridDataConfigPage />)

    await waitFor(() => {
      expect(screen.getByText('Configuração de Dados Híbridos')).toBeInTheDocument()
    })
  })

  it('allows editing API key', async () => {
    render(<HybridDataConfigPage />)

    await waitFor(() => {
      const apiKeyInput = screen.getByPlaceholderText('AIza...')
      expect(apiKeyInput).toBeInTheDocument()
    })

    const apiKeyInput = screen.getByPlaceholderText('AIza...')
    fireEvent.change(apiKeyInput, { target: { value: 'AIzaSyTest123' } })

    await waitFor(() => {
      expect(apiKeyInput).toHaveValue('AIzaSyTest123')
    })
  })

  it('saves configuration successfully', async () => {
    render(<HybridDataConfigPage />)

    await waitFor(() => {
      const saveButton = screen.getByRole('button', { name: 'Salvar Configuração' })
      expect(saveButton).toBeInTheDocument()
    })

    const saveButton = screen.getByRole('button', { name: 'Salvar Configuração' })
    fireEvent.click(saveButton)

    await waitFor(() => {
      expect(toast.success).toHaveBeenCalledWith('Configuração salva com sucesso!')
    })
  })
})
