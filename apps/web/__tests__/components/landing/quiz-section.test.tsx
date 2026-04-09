import React from 'react'
import { render, screen, fireEvent } from '@testing-library/react'
import '@testing-library/jest-dom'
import { QuizSection } from '@/components/landing/quiz-section'

jest.mock('@/lib/contexts/locale-context', () => ({
  useLocale: () => ({ locale: 'pt-BR' }),
}))

describe('QuizSection', () => {
  beforeEach(() => {
    window.alert = jest.fn()
  })

  it('renderiza título e primeira pergunta', () => {
    render(<QuizSection />)
    expect(screen.getByText(/Seja dono do seu/i)).toBeInTheDocument()
    expect(screen.getByText(/Qual é o seu rumo/i)).toBeInTheDocument()
    expect(screen.getByText(/Pergunta 1 de 4/i)).toBeInTheDocument()
  })

  it('avança ao escolher opção e mostra Voltar a partir da segunda', () => {
    render(<QuizSection />)
    fireEvent.click(screen.getByText(/Rumo definido: Monetização/i))
    expect(screen.getByText(/nível como criador/i)).toBeInTheDocument()
    expect(screen.getByText(/← Voltar/i)).toBeInTheDocument()
  })

  it('Volta para pergunta anterior', () => {
    render(<QuizSection />)
    fireEvent.click(screen.getByText(/Rumo definido: Crescimento/i))
    fireEvent.click(screen.getByText(/← Voltar/i))
    expect(screen.getByText(/Qual é o seu rumo/i)).toBeInTheDocument()
  })

  it('após última resposta mostra agradecimento e envia formulário', () => {
    render(<QuizSection />)
    fireEvent.click(screen.getByText(/Rumo definido: Monetização/i))
    fireEvent.click(screen.getByText(/Iniciante:/i))
    fireEvent.click(screen.getByText(/Apenas YouTube Studio/i))
    fireEvent.click(screen.getByText(/Crescimento lento/i))
    expect(screen.getByText(/Obrigado de verdade/i)).toBeInTheDocument()
    const input = screen.getByPlaceholderText(/seu@email\.com/i)
    fireEvent.change(input, { target: { value: 'a@b.co' } })
    fireEvent.click(screen.getByRole('button', { name: /Enviar/i }))
    expect(window.alert).toHaveBeenCalled()
  })
})
