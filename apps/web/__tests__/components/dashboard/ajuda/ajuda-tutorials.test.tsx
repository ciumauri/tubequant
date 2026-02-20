import React from 'react'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import { AjudaTutorials } from '@/components/dashboard/ajuda'

describe('AjudaTutorials', () => {
  it('renders tutorials section correctly', () => {
    render(<AjudaTutorials />)

    expect(screen.getByText('Tutoriais Guiados')).toBeInTheDocument()
  })

  it('displays all tutorial cards', () => {
    render(<AjudaTutorials />)

    expect(screen.getByText('Primeiros Passos')).toBeInTheDocument()
    expect(screen.getByText('Encontrando Outliers')).toBeInTheDocument()
    expect(screen.getByText('Calculando Ganhos')).toBeInTheDocument()
    expect(screen.getByText('Análise Comparativa')).toBeInTheDocument()
  })

  it('displays tutorial descriptions', () => {
    render(<AjudaTutorials />)

    expect(screen.getByText('Aprenda a configurar sua conta e começar a monitorar canais')).toBeInTheDocument()
    expect(screen.getByText('Descubra como identificar e analisar vídeos que estão viralizando')).toBeInTheDocument()
    expect(screen.getByText('Use o Earnings Estimator para projetar receitas de canais')).toBeInTheDocument()
    expect(screen.getByText('Compare canais e descubra quem está crescendo mais rápido')).toBeInTheDocument()
  })

  it('displays tutorial steps', () => {
    render(<AjudaTutorials />)

    expect(screen.getByText('Faça login')).toBeInTheDocument()
    expect(screen.getByText('Adicione canais')).toBeInTheDocument()
    expect(screen.getByText('Aguarde dados')).toBeInTheDocument()
    expect(screen.getByText('Explore o dashboard')).toBeInTheDocument()
  })

  it('has start tutorial buttons', () => {
    render(<AjudaTutorials />)

    const buttons = screen.getAllByRole('button', { name: 'Começar Tutorial' })
    expect(buttons.length).toBe(4)
  })
})
