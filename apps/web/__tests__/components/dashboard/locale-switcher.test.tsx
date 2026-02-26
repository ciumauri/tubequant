import React from 'react'
import { render, screen, fireEvent } from '@testing-library/react'
import '@testing-library/jest-dom'
import { LocaleSwitcher } from '@/components/dashboard/locale-switcher'
import { useLocale } from '@/lib/contexts/locale-context'

const mockSetLocale = jest.fn()

jest.mock('@/lib/contexts/locale-context', () => ({
  useLocale: jest.fn(() => ({
    locale: 'pt-BR',
    setLocale: mockSetLocale,
  })),
}))

jest.mock('next/image', () => ({
  __esModule: true,
  default: (props: { src: string; alt: string }) => (
    <img src={props.src} alt={props.alt} data-testid="locale-flag" />
  ),
}))

describe('LocaleSwitcher', () => {
  beforeEach(() => {
    jest.clearAllMocks()
  })

  it('renders the trigger button with label', () => {
    render(<LocaleSwitcher />)
    const group = screen.getByRole('group', { name: /Idioma/i })
    expect(group).toBeInTheDocument()
    expect(screen.getByRole('button', { expanded: false })).toBeInTheDocument()
  })

  it('opens dropdown when trigger is clicked', () => {
    render(<LocaleSwitcher />)
    const trigger = screen.getByRole('button', { expanded: false })
    fireEvent.click(trigger)

    expect(screen.getByRole('button', { expanded: true })).toBeInTheDocument()
    expect(screen.getByRole('listbox')).toBeInTheDocument()
    expect(screen.getByRole('option', { selected: true })).toHaveTextContent(/Português/i)
  })

  it('displays all locale options when open', () => {
    render(<LocaleSwitcher />)
    fireEvent.click(screen.getByRole('button', { expanded: false }))

    expect(screen.getByRole('option', { name: /English/i })).toBeInTheDocument()
    expect(screen.getByRole('option', { name: /Español/i })).toBeInTheDocument()
    expect(screen.getByRole('option', { name: /Português/i })).toBeInTheDocument()
  })

  it('calls setLocale and closes dropdown when option is selected', () => {
    render(<LocaleSwitcher />)
    fireEvent.click(screen.getByRole('button', { expanded: false }))

    const englishOption = screen.getByRole('option', { name: /English/i })
    fireEvent.click(englishOption)

    expect(mockSetLocale).toHaveBeenCalledWith('en')
    expect(screen.queryByRole('listbox')).not.toBeInTheDocument()
  })

  it('closes dropdown when clicking outside', () => {
    render(
      <div>
        <LocaleSwitcher />
        <div data-testid="outside">Outside</div>
      </div>
    )

    fireEvent.click(screen.getByRole('button', { expanded: false }))
    expect(screen.getByRole('listbox')).toBeInTheDocument()

    fireEvent.click(screen.getByTestId('outside'))

    expect(screen.queryByRole('listbox')).not.toBeInTheDocument()
  })

  it('closes dropdown when selecting Spanish', () => {
    render(<LocaleSwitcher />)
    fireEvent.click(screen.getByRole('button', { expanded: false }))

    fireEvent.click(screen.getByRole('option', { name: /Español/i }))

    expect(mockSetLocale).toHaveBeenCalledWith('es')
    expect(screen.queryByRole('listbox')).not.toBeInTheDocument()
  })

  it('toggles dropdown closed when trigger is clicked again', () => {
    render(<LocaleSwitcher />)
    const trigger = screen.getByRole('button', { expanded: false })
    fireEvent.click(trigger)
    expect(screen.getByRole('listbox')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { expanded: true }))
    expect(screen.queryByRole('listbox')).not.toBeInTheDocument()
  })

  it('selects pt-BR when clicking Portuguese option', () => {
    render(<LocaleSwitcher />)
    fireEvent.click(screen.getByRole('button', { expanded: false }))

    fireEvent.click(screen.getByRole('option', { name: /Português/i }))

    expect(mockSetLocale).toHaveBeenCalledWith('pt-BR')
  })

  it('uses first option as fallback when locale is unknown', () => {
    ;(useLocale as jest.Mock).mockReturnValueOnce({ locale: 'xx', setLocale: mockSetLocale })
    render(<LocaleSwitcher />)
    fireEvent.click(screen.getByRole('button', { expanded: false }))
    expect(screen.getByRole('listbox')).toBeInTheDocument()
  })
})
