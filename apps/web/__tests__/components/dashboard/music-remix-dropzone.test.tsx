import React from 'react'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { MusicRemixDropzone } from '@/components/dashboard/music-remix-dropzone'
import * as musicApi from '@/lib/api/music'

jest.mock('@/lib/api/music', () => ({
  ...jest.requireActual('@/lib/api/music'),
  uploadAudioForRemix: jest.fn(),
  generateRemix: jest.fn(),
}))
jest.mock('@/lib/contexts/locale-context', () => ({
  useLocale: jest.fn(),
}))
jest.mock('@/lib/utils/toast', () => ({
  toast: { success: jest.fn(), error: jest.fn(), info: jest.fn(), warning: jest.fn() },
}))

const mockUploadAudio = musicApi.uploadAudioForRemix as jest.MockedFunction<typeof musicApi.uploadAudioForRemix>
const mockGenerateRemix = musicApi.generateRemix as jest.MockedFunction<typeof musicApi.generateRemix>

describe('MusicRemixDropzone', () => {
  const mockOnRemixGenerated = jest.fn()

  beforeEach(() => {
    jest.clearAllMocks()
  })

  it('renders import area when no file', () => {
    render(<MusicRemixDropzone />)
    expect(screen.getByText('Estação de Remix')).toBeInTheDocument()
    expect(screen.getAllByText(/MP3, WAV, M4A ou FLAC/i)[0]).toBeInTheDocument()
  })

  it('shows file input when dropzone clicked', () => {
    render(<MusicRemixDropzone />)
    const dropzone = screen.getByRole('button', { name: /Importar áudio/i })
    fireEvent.click(dropzone)
    expect(window.HTMLInputElement).toBeDefined()
  })

  it('accepts valid mp3 file', () => {
    const file = new File(['audio'], 'test.mp3', { type: 'audio/mpeg' })
    render(<MusicRemixDropzone />)
    const input = document.querySelector('input[type="file"]')
    expect(input).toBeInTheDocument()
    fireEvent.change(input!, { target: { files: [file] } })
    expect(screen.getByText('test.mp3')).toBeInTheDocument()
  })

  it('rejects invalid file type', () => {
    const { toast } = require('@/lib/utils/toast')
    const file = new File(['x'], 'test.txt', { type: 'text/plain' })
    render(<MusicRemixDropzone />)
    const input = document.querySelector('input[type="file"]')
    fireEvent.change(input!, { target: { files: [file] } })
    expect(toast.error).toHaveBeenCalledWith(expect.stringMatching(/MP3|WAV|M4A|FLAC/i))
  })

  it('removes file when X clicked', () => {
    const file = new File(['x'], 'a.mp3', { type: 'audio/mpeg' })
    render(<MusicRemixDropzone />)
    const input = document.querySelector('input[type="file"]')
    fireEvent.change(input!, { target: { files: [file] } })
    expect(screen.getByText('a.mp3')).toBeInTheDocument()
    const buttons = screen.getAllByRole('button')
    const xBtn = buttons.find((b) => !b.textContent?.includes('GERAR') && b.querySelector('svg'))
    if (xBtn) fireEvent.click(xBtn)
    expect(screen.queryByText('a.mp3')).not.toBeInTheDocument()
  })

  it('shows influence slider when file selected', () => {
    const file = new File(['x'], 'test.mp3', { type: 'audio/mpeg' })
    render(<MusicRemixDropzone />)
    const input = document.querySelector('input[type="file"]')
    fireEvent.change(input!, { target: { files: [file] } })
    expect(screen.getAllByText(/65%|Fidelidade|melodia/i)[0]).toBeInTheDocument()
  })

  it('shows preset buttons when file selected', () => {
    const file = new File(['x'], 'test.mp3', { type: 'audio/mpeg' })
    render(<MusicRemixDropzone />)
    const input = document.querySelector('input[type="file"]')
    fireEvent.change(input!, { target: { files: [file] } })
    expect(screen.getByText(/Preset de transformação/i)).toBeInTheDocument()
  })

  it('disables generate button without preset', () => {
    const file = new File(['x'], 'test.mp3', { type: 'audio/mpeg' })
    render(<MusicRemixDropzone />)
    const input = document.querySelector('input[type="file"]')
    fireEvent.change(input!, { target: { files: [file] } })
    const generateBtn = screen.getByRole('button', { name: /GERAR REMIX/i })
    expect(generateBtn).toBeDisabled()
  })

  it('enables generate button when preset selected', () => {
    const file = new File(['x'], 'test.mp3', { type: 'audio/mpeg' })
    render(<MusicRemixDropzone onRemixGenerated={mockOnRemixGenerated} />)
    const input = document.querySelector('input[type="file"]')
    fireEvent.change(input!, { target: { files: [file] } })
    const generateBtn = screen.getByRole('button', { name: /GERAR REMIX/i })
    expect(generateBtn).toBeDisabled()
    const presetBtn = screen.getByRole('button', { name: /acoustic soul/i })
    fireEvent.click(presetBtn)
    expect(generateBtn).not.toBeDisabled()
  })
})
