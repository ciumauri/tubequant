import { toast } from '@/lib/utils/toast'

// Mock sonner to avoid actual toasts during tests
jest.mock('sonner', () => ({
  toast: {
    success: jest.fn(),
    error: jest.fn(),
    info: jest.fn(),
    warning: jest.fn(),
  },
}))

describe('toast', () => {
  beforeEach(() => {
    jest.clearAllMocks()
  })

  describe('success', () => {
    it('calls sonner success with message and default duration', () => {
      const { toast: sonnerToast } = require('sonner')
      
      toast.success('Test success message')
      
      expect(sonnerToast.success).toHaveBeenCalledWith('Test success message', {
        duration: 1000,
      })
    })

    it('calls sonner success with message and description as string', () => {
      const { toast: sonnerToast } = require('sonner')
      
      toast.success('Test success message', 'Test description')
      
      expect(sonnerToast.success).toHaveBeenCalledWith('Test success message', {
        duration: 1000,
        description: 'Test description',
      })
    })

    it('calls sonner success with message and description as object', () => {
      const { toast: sonnerToast } = require('sonner')
      
      toast.success('Test success message', { description: 'Test description', duration: 5000 })
      
      expect(sonnerToast.success).toHaveBeenCalledWith('Test success message', {
        duration: 5000,
        description: 'Test description',
      })
    })
  })

  describe('error', () => {
    it('calls sonner error with message and default duration', () => {
      const { toast: sonnerToast } = require('sonner')
      
      toast.error('Test error message')
      
      expect(sonnerToast.error).toHaveBeenCalledWith('Test error message', {
        duration: 2000,
      })
    })

    it('calls sonner error with message and description as string', () => {
      const { toast: sonnerToast } = require('sonner')
      
      toast.error('Test error message', 'Test description')
      
      expect(sonnerToast.error).toHaveBeenCalledWith('Test error message', {
        duration: 2000,
        description: 'Test description',
      })
    })

    it('calls sonner error with message and description as object', () => {
      const { toast: sonnerToast } = require('sonner')
      
      toast.error('Test error message', { description: 'Test description', duration: 3000 })
      
      expect(sonnerToast.error).toHaveBeenCalledWith('Test error message', {
        duration: 3000,
        description: 'Test description',
      })
    })
  })

  describe('info', () => {
    it('calls sonner info with message and default duration', () => {
      const { toast: sonnerToast } = require('sonner')
      
      toast.info('Test info message')
      
      expect(sonnerToast.info).toHaveBeenCalledWith('Test info message', {
        duration: 1000,
      })
    })

    it('calls sonner info with message and description as string', () => {
      const { toast: sonnerToast } = require('sonner')
      
      toast.info('Test info message', 'Test description')
      
      expect(sonnerToast.info).toHaveBeenCalledWith('Test info message', {
        duration: 1000,
        description: 'Test description',
      })
    })

    it('calls sonner info with message and description as object', () => {
      const { toast: sonnerToast } = require('sonner')
      
      toast.info('Test info message', { description: 'Test description', duration: 4000 })
      
      expect(sonnerToast.info).toHaveBeenCalledWith('Test info message', {
        duration: 4000,
        description: 'Test description',
      })
    })
  })

  describe('warning', () => {
    it('calls sonner warning with message and default duration', () => {
      const { toast: sonnerToast } = require('sonner')
      
      toast.warning('Test warning message')
      
      expect(sonnerToast.warning).toHaveBeenCalledWith('Test warning message', {
        duration: 1500,
      })
    })

    it('calls sonner warning with message and description as string', () => {
      const { toast: sonnerToast } = require('sonner')
      
      toast.warning('Test warning message', 'Test description')
      
      expect(sonnerToast.warning).toHaveBeenCalledWith('Test warning message', {
        duration: 1500,
        description: 'Test description',
      })
    })

    it('calls sonner warning with message and description as object', () => {
      const { toast: sonnerToast } = require('sonner')
      
      toast.warning('Test warning message', { description: 'Test description', duration: 6000 })
      
      expect(sonnerToast.warning).toHaveBeenCalledWith('Test warning message', {
        duration: 6000,
        description: 'Test description',
      })
    })
  })
})
