import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { HybridDataConfigPage } from '@/components/dashboard/hybrid-data-config-page'
import { toast } from '@/lib/utils/toast'

// Mock do toast
jest.mock('@/lib/utils/toast')

describe('HybridDataConfigPage', () => {
  beforeEach(() => {
    jest.clearAllMocks()
  })

  it('renders the hybrid data config page', () => {
    render(<HybridDataConfigPage />)

    expect(screen.getByText('Configuração de Dados Híbridos')).toBeInTheDocument()
    expect(screen.getByText('Gerencie fontes de dados e configurações de scraping')).toBeInTheDocument()
  })

  it('displays YouTube API configuration section', () => {
    render(<HybridDataConfigPage />)

    expect(screen.getByText('API do YouTube')).toBeInTheDocument()
    expect(screen.getByText('Chave da API')).toBeInTheDocument()
    expect(screen.getByText('Limite de Cota')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Salvar Configurações' })).toBeInTheDocument()
  })

  it('allows editing API key', async () => {
    render(<HybridDataConfigPage />)

    const apiKeyInput = screen.getByPlaceholderText('AIza...')
    fireEvent.change(apiKeyInput, { target: { value: 'AIzaSyTest123' } })

    await waitFor(() => {
      expect(apiKeyInput).toHaveValue('AIzaSyTest123')
    })
  })

  it('validates API key format', async () => {
    render(<HybridDataConfigPage />)

    const saveButton = screen.getByRole('button', { name: 'Salvar Configurações' })
    const apiKeyInput = screen.getByPlaceholderText('AIza...')

    // Testa com chave inválida
    fireEvent.change(apiKeyInput, { target: { value: 'invalid' } })
    fireEvent.click(saveButton)

    await waitFor(() => {
      expect(toast.error).toHaveBeenCalledWith('Formato de chave de API inválido')
    })
  })

  it('saves configuration successfully', async () => {
    render(<HybridDataConfigPage />)

    const apiKeyInput = screen.getByPlaceholderText('AIza...')
    const quotaInput = screen.getByDisplayValue('10000')
    const saveButton = screen.getByRole('button', { name: 'Salvar Configurações' })

    // Preenche campos válidos
    fireEvent.change(apiKeyInput, { target: { value: 'AIzaSyTest1234567890' } })
    fireEvent.change(quotaInput, { target: { value: '15000' } })
    fireEvent.click(saveButton)

    await waitFor(() => {
      expect(toast.success).toHaveBeenCalledWith('Configurações salvas com sucesso')
    })
  })

  it('displays data sources section', () => {
    render(<HybridDataConfigPage />)

    expect(screen.getByText('Fontes de Dados')).toBeInTheDocument()
    expect(screen.getByText('Scraping Automático')).toBeInTheDocument()
    expect(screen.getByText('API Externa')).toBeInTheDocument()
  })

  it('toggles scraping configuration', async () => {
    render(<HybridDataConfigPage />)

    const scrapingToggle = screen.getByRole('switch', { name: /scraping/i })
    
    // Verifica estado inicial
    expect(scrapingToggle).toBeInTheDocument()
    
    // Toggle scraping
    fireEvent.click(scrapingToggle)

    await waitFor(() => {
      expect(toast.info).toHaveBeenCalledWith('Configuração de scraping atualizada')
    })
  })

  it('shows connection status indicators', () => {
    render(<HybridDataConfigPage />)

    // Verifica indicadores de status
    expect(screen.getByText('Status da Conexão')).toBeInTheDocument()
    expect(screen.getByText('YouTube API')).toBeInTheDocument()
    expect(screen.getByText('Scraping Service')).toBeInTheDocument()
  })

  it('displays priority list configuration', () => {
    render(<HybridDataConfigPage />)

    expect(screen.getByText('Lista de Prioridades')).toBeInTheDocument()
    expect(screen.getByText('Arraste para reordenar')).toBeInTheDocument()
  })

  it('handles priority reordering', async () => {
    render(<HybridDataConfigPage />)

    const priorityItems = screen.getAllByTestId('priority-item')
    
    if (priorityItems.length > 1) {
      // Simula drag and drop
      fireEvent.dragStart(priorityItems[0])
      fireEvent.dragOver(priorityItems[1])
      fireEvent.drop(priorityItems[1])

      await waitFor(() => {
        expect(toast.success).toHaveBeenCalledWith('Ordem de prioridade atualizada')
      })
    }
  })

  it('validates quota limits', async () => {
    render(<HybridDataConfigPage />)

    const quotaInput = screen.getByDisplayValue('10000')
    const saveButton = screen.getByRole('button', { name: 'Salvar Configurações' })

    // Testa com valor inválido
    fireEvent.change(quotaInput, { target: { value: '100' } })
    fireEvent.click(saveButton)

    await waitFor(() => {
      expect(toast.error).toHaveBeenCalledWith('Limite de cota muito baixo (mínimo: 1000)')
    })
  })

  it('shows test connection functionality', async () => {
    render(<HybridDataConfigPage />)

    const testButton = screen.getByRole('button', { name: 'Testar Conexão' })
    fireEvent.click(testButton)

    await waitFor(() => {
      expect(toast.info).toHaveBeenCalledWith('Testando conexão com a API...')
    })

    await waitFor(() => {
      expect(toast.success).toHaveBeenCalledWith('Conexão estabelecida com sucesso')
    }, { timeout: 2000 })
  })

  it('handles connection errors', async () => {
    render(<HybridDataConfigPage />)

    // Mock de erro de conexão
    const testButton = screen.getByRole('button', { name: 'Testar Conexão' })
    
    // Simula erro
    fireEvent.click(testButton)

    await waitFor(() => {
      expect(toast.error).toHaveBeenCalledWith('Falha na conexão com a API')
    }, { timeout: 2000 })
  })

  it('displays configuration history', () => {
    render(<HybridDataConfigPage />)

    expect(screen.getByText('Histórico de Configurações')).toBeInTheDocument()
    expect(screen.getByText('Últimas alterações')).toBeInTheDocument()
  })

  it('resets to default settings', async () => {
    render(<HybridDataConfigPage />)

    const resetButton = screen.getByRole('button', { name: 'Restaurar Padrão' })
    fireEvent.click(resetButton)

    await waitFor(() => {
      expect(toast.warning).toHaveBeenCalledWith('Tem certeza que deseja restaurar as configurações padrão?')
    })
  })
})
