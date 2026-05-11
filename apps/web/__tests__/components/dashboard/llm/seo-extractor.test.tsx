import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import { SeoExtractor } from '@/components/dashboard/llm/seo-extractor';
import {
  extractSeoElements,
  checkSeoExtractorHealth,
  getSeoResults,
} from '@/lib/api/seo-extractor';

// Mock da API
jest.mock('@/lib/api/seo-extractor');
const mockExtractSeoElements = extractSeoElements as jest.MockedFunction<typeof extractSeoElements>;
const mockCheckSeoExtractorHealth = checkSeoExtractorHealth as jest.MockedFunction<typeof checkSeoExtractorHealth>;
const mockGetSeoResults = getSeoResults as jest.MockedFunction<typeof getSeoResults>;

let clipboardWriteTextMock: jest.Mock;
function mockNavigatorClipboardWriteText() {
  clipboardWriteTextMock = jest.fn().mockResolvedValue(undefined);
  Object.defineProperty(navigator, 'clipboard', {
    configurable: true,
    writable: true,
    value: {
      writeText: clipboardWriteTextMock,
    },
  });
}

describe('SeoExtractor', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockNavigatorClipboardWriteText();

    // Mock default health check
    mockCheckSeoExtractorHealth.mockResolvedValue({
      status: 'healthy',
      service: 'seo-extractor-plus',
      version: '1.0.0',
      description: 'Viral SEO extraction module for YouTube content'
    });
    mockGetSeoResults.mockResolvedValue({ results: [], total: 0 });
  });

  it('renders SEO extractor component', () => {
    render(<SeoExtractor />);
    
    expect(screen.getByText('SEO Extractor Plus')).toBeInTheDocument();
    expect(screen.getByText('Extraia elementos SEO virais de roteiros e transcrições')).toBeInTheDocument();
    expect(screen.getByPlaceholderText('Cole aqui o roteiro completo ou transcrição do vídeo...')).toBeInTheDocument();
  });

  it('renders compact version', () => {
    render(<SeoExtractor compact />);
    
    expect(screen.getByText('SEO Extractor')).toBeInTheDocument();
    expect(screen.queryByText('Extraia elementos SEO virais de roteiros e transcrições')).not.toBeInTheDocument();
  });

  it('validates content length', async () => {
    render(<SeoExtractor />);
    
    const textarea = screen.getByPlaceholderText('Cole aqui o roteiro completo ou transcrição do vídeo...');
    const extractButton = screen.getByText('Extrair SEO Viral');
    
    // Content too short
    fireEvent.change(textarea, { target: { value: 'Short content' } });
    fireEvent.click(extractButton);
    
    await waitFor(() => {
      expect(screen.getByText(/O conteúdo deve ter pelo menos 100 caracteres/)).toBeInTheDocument();
    });
  });

  it('successfully extracts SEO elements', async () => {
    const mockSeoResponse = {
      success: true,
      topic: 'digital marketing',
      primary_keyword: 'digital marketing',
      viral_titles: [
        'The SHOCKING Truth About Digital Marketing',
        '5 Digital Marketing Secrets',
        'How to Master Digital Marketing'
      ],
      youtube_description: 'In this video, you\'ll learn:\n• Digital marketing fundamentals\n• Key strategies\n• Advanced techniques',
      tags: 'digital marketing, social media, content marketing',
      chapters: '0:00 Introduction\n1:00 Main Content\n5:00 Conclusion',
      hashtags: ['#digitalmarketing', '#marketing', '#content'],
      metadata: {
        word_count: 1500,
        target_words: 2000,
        generation_method: 'outlier_expert_system',
        validation: {
          word_count_ok: true,
          outlier_position_ok: true,
          overall_valid: true
        }
      }
    };

    mockExtractSeoElements.mockResolvedValue(mockSeoResponse);

    render(<SeoExtractor />);
    
    const textarea = screen.getByPlaceholderText('Cole aqui o roteiro completo ou transcrição do vídeo...');
    const extractButton = screen.getByText('Extrair SEO Viral');
    
    // Fill with valid content
    fireEvent.change(textarea, { 
      target: { value: 'This is a valid video content about digital marketing strategies and techniques that can help businesses grow their online presence effectively through various channels and methods including social media marketing content creation and SEO optimization.' }
    });
    
    fireEvent.click(extractButton);
    
    // Loading state
    expect(screen.getByText('Extraindo elementos SEO...')).toBeInTheDocument();
    
    // Success state (valor da descrição fica no textarea — usar getByDisplayValue)
    await waitFor(() => {
      expect(screen.getByText('SEO Extraído com Sucesso')).toBeInTheDocument();
      expect(screen.getByText('digital marketing')).toBeInTheDocument();
      expect(screen.getByText('The SHOCKING Truth About Digital Marketing')).toBeInTheDocument();
      expect(
        screen.getByDisplayValue(/In this video, you'll learn:/)
      ).toBeInTheDocument();
    });
  });

  it('handles API errors gracefully', async () => {
    mockExtractSeoElements.mockRejectedValue(new Error('API Error'));

    render(<SeoExtractor />);
    
    const textarea = screen.getByPlaceholderText('Cole aqui o roteiro completo ou transcrição do vídeo...');
    const extractButton = screen.getByText('Extrair SEO Viral');
    
    fireEvent.change(textarea, { 
      target: { value: 'This is a valid video content about digital marketing strategies and techniques that can help businesses grow their online presence effectively through various channels and methods.' }
    });
    
    fireEvent.click(extractButton);
    
    await waitFor(() => {
      expect(screen.getByText('API Error')).toBeInTheDocument();
    });
  });

  it('copies content to clipboard', async () => {
    const mockSeoResponse = {
      success: true,
      topic: 'digital marketing',
      primary_keyword: 'digital marketing',
      viral_titles: ['Test Title'],
      youtube_description: 'Test description',
      tags: 'test, tags',
      chapters: '0:00 Test',
      hashtags: ['#test'],
      metadata: {
        word_count: 100,
        target_words: 2000,
        generation_method: 'outlier_expert_system',
        validation: {
          word_count_ok: false,
          outlier_position_ok: true,
          overall_valid: false
        }
      }
    };

    mockExtractSeoElements.mockResolvedValue(mockSeoResponse);

    render(<SeoExtractor />);
    
    const textarea = screen.getByPlaceholderText('Cole aqui o roteiro completo ou transcrição do vídeo...');
    const extractButton = screen.getByText('Extrair SEO Viral');
    
    fireEvent.change(textarea, { 
      target: { value: 'This is a valid video content about digital marketing strategies and techniques that can help businesses grow their online presence effectively through various channels and methods.' }
    });
    
    fireEvent.click(extractButton);
    
    await waitFor(() => {
      expect(screen.getByText('SEO Extraído com Sucesso')).toBeInTheDocument();
    });

    // Test copy functionality: copiar o primeiro título explicitamente
    fireEvent.click(screen.getByLabelText('Copiar título 1'));

    await waitFor(() => {
      expect(clipboardWriteTextMock).toHaveBeenCalledWith('Test Title');
    });
  });

  it('displays character count', () => {
    render(<SeoExtractor />);
    
    const textarea = screen.getByPlaceholderText('Cole aqui o roteiro completo ou transcrição do vídeo...');
    
    fireEvent.change(textarea, { target: { value: 'Test content' } });
    
    expect(screen.getByText('12 / 50.000 caracteres')).toBeInTheDocument();
  });

  it('calls onSeoExtracted callback', async () => {
    const mockOnSeoExtracted = jest.fn();
    const mockSeoResponse = {
      success: true,
      topic: 'digital marketing',
      primary_keyword: 'digital marketing',
      viral_titles: ['Test Title'],
      youtube_description: 'Test description',
      tags: 'test, tags',
      chapters: '0:00 Test',
      hashtags: ['#test'],
      metadata: {
        word_count: 100,
        target_words: 2000,
        generation_method: 'outlier_expert_system',
        validation: {
          word_count_ok: false,
          outlier_position_ok: true,
          overall_valid: false
        }
      }
    };

    mockExtractSeoElements.mockResolvedValue(mockSeoResponse);

    render(<SeoExtractor onSeoExtracted={mockOnSeoExtracted} />);
    
    const textarea = screen.getByPlaceholderText('Cole aqui o roteiro completo ou transcrição do vídeo...');
    const extractButton = screen.getByText('Extrair SEO Viral');
    
    fireEvent.change(textarea, { 
      target: { value: 'This is a valid video content about digital marketing strategies and techniques that can help businesses grow their online presence effectively through various channels and methods.' }
    });
    
    fireEvent.click(extractButton);
    
    await waitFor(() => {
      expect(mockOnSeoExtracted).toHaveBeenCalledWith(mockSeoResponse);
    });
  });

  it('handles initial content prop', () => {
    const initialContent = 'Initial content for SEO extraction';
    render(<SeoExtractor initialContent={initialContent} />);
    
    const textarea = screen.getByPlaceholderText('Cole aqui o roteiro completo ou transcrição do vídeo...');
    expect(textarea).toHaveValue(initialContent);
  });

  it('modo compact: extrai e mostra sucesso', async () => {
    const mockSeoResponse = {
      success: true,
      topic: 't',
      primary_keyword: 'kw',
      viral_titles: ['T1'],
      youtube_description: 'Desc',
      tags: 'a,b',
      chapters: '0:00 A',
      hashtags: ['#a'],
      metadata: {
        word_count: 10,
        target_words: 100,
        generation_method: 'outlier_expert_system',
        validation: {
          word_count_ok: true,
          outlier_position_ok: true,
          overall_valid: true,
        },
      },
    };
    mockExtractSeoElements.mockResolvedValue(mockSeoResponse);
    render(<SeoExtractor compact />);
    const ta = screen.getByPlaceholderText(/Cole aqui o roteiro/i);
    fireEvent.change(ta, {
      target: {
        value:
          'This is a valid video content about digital marketing strategies and techniques that can help businesses grow their online presence effectively through various channels and methods.',
      },
    });
    fireEvent.click(screen.getByRole('button', { name: /Extrair SEO/i }));
    await waitFor(() => {
      expect(screen.getByText(/SEO extraído com sucesso/i)).toBeInTheDocument();
      expect(screen.getByText('kw')).toBeInTheDocument();
    });
  });

  it('mostra título de erro quando success false na resposta', async () => {
    mockExtractSeoElements.mockResolvedValue({
      success: false,
      topic: 'e',
      primary_keyword: 'e',
      viral_titles: [],
      youtube_description: '',
      tags: '',
      chapters: '',
      hashtags: [],
      metadata: {
        word_count: 0,
        target_words: 1000,
        generation_method: 'fallback',
        validation: {
          word_count_ok: false,
          outlier_position_ok: false,
          overall_valid: false,
        },
      },
      error: 'Falhou',
    });
    render(<SeoExtractor />);
    const ta = screen.getByPlaceholderText(/Cole aqui o roteiro/i);
    fireEvent.change(ta, {
      target: {
        value:
          'This is a valid video content about digital marketing strategies and techniques that can help businesses grow their online presence effectively through various channels and methods.',
      },
    });
    fireEvent.click(screen.getByText('Extrair SEO Viral'));
    await waitFor(() => {
      expect(screen.getByText(/SEO Extraído com Erro/i)).toBeInTheDocument();
      expect(screen.getByText('Falhou')).toBeInTheDocument();
    });
  });
});
