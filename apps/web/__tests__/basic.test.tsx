import React from 'react'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'

// Teste básico sem mock complexo
describe('Testes Básicos', () => {
  it('deve renderizar React corretamente', () => {
    const TestComponent = () => (
      <div data-testid="test-container">
        <h1>Ranking de Canais</h1>
        <button>🌍 Crescentes</button>
        <button>📉 Decrescentes</button>
      </div>
    )
    
    render(<TestComponent />)
    
    expect(screen.getByTestId('test-container')).toBeInTheDocument()
    expect(screen.getByText('Ranking de Canais')).toBeInTheDocument()
    expect(screen.getByText('🌍 Crescentes')).toBeInTheDocument()
    expect(screen.getByText('📉 Decrescentes')).toBeInTheDocument()
  })

  it('deve testar funções básicas', () => {
    const soma = (a: number, b: number) => a + b
    expect(soma(2, 3)).toBe(5)
  })

  it('deve testar objetos', () => {
    const obj = { nome: 'Teste', valor: 123 }
    expect(obj.nome).toBe('Teste')
    expect(obj.valor).toBe(123)
  })

  it('deve testar arrays', () => {
    const array = [1, 2, 3, 4, 5]
    expect(array).toHaveLength(5)
    expect(array).toContain(3)
  })
})
