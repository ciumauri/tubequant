import {
  extractSeoElements,
  checkSeoExtractorHealth,
  getSeoResults,
  formatTags,
  formatChapters,
  validateSeoContent,
  prepareSeoContent,
  getSeoSourceBadgeVariant,
  type SeoExtractionRequest,
  type SeoExtractionResponse,
} from '@/lib/api/seo-extractor';
import { getApiBaseUrl } from '@/lib/api/config';
import { getStoredToken } from '@/lib/api/auth';

// Mock dependencies
jest.mock('@/lib/api/config');
jest.mock('@/lib/api/auth');

const mockGetApiBaseUrl = getApiBaseUrl as jest.MockedFunction<typeof getApiBaseUrl>;
const mockGetStoredToken = getStoredToken as jest.MockedFunction<typeof getStoredToken>;

// Mock fetch
global.fetch = jest.fn() as jest.MockedFunction<typeof fetch>;

describe('getSeoSourceBadgeVariant', () => {
  it('maps script_fallback and client fallbacks', () => {
    expect(getSeoSourceBadgeVariant({ generation_method: 'script_fallback' } as any)).toBe(
      'script_fallback'
    );
    expect(getSeoSourceBadgeVariant({ generation_method: 'ai' } as any)).toBe('ai');
    expect(getSeoSourceBadgeVariant({ generation_method: 'fallback' } as any)).toBe('fallback');
    expect(getSeoSourceBadgeVariant({ generation_method: 'error' } as any)).toBe('error');
    expect(getSeoSourceBadgeVariant(null)).toBe('ai');
    expect(getSeoSourceBadgeVariant({ generation_method: 'outlier_expert_system' } as any)).toBe(
      'ai'
    );
  });
});

describe('SEO Extractor API', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    
    mockGetApiBaseUrl.mockReturnValue('https://api.tubequant.gameprophet');
    mockGetStoredToken.mockReturnValue('test-token');
  });

  describe('extractSeoElements', () => {
    it('successfully extracts SEO elements', async () => {
      const mockResponse: SeoExtractionResponse = {
        success: true,
        topic: 'digital marketing',
        primary_keyword: 'digital marketing',
        viral_titles: [
          'The SHOCKING Truth About Digital Marketing',
          '5 Digital Marketing Secrets',
          'How to Master Digital Marketing'
        ],
        youtube_description: 'In this video, you\'ll learn:\n• Digital marketing fundamentals\n• Key strategies',
        tags: 'digital marketing, social media, content marketing',
        chapters: '0:00 Introduction\n1:00 Main Content',
        hashtags: ['#digitalmarketing', '#marketing'],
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

      (global.fetch as jest.MockedFunction<typeof fetch>).mockResolvedValue({
        ok: true,
        json: async () => mockResponse,
      } as Response);

      const request: SeoExtractionRequest = {
        video_text: 'Test video content about digital marketing...'
      };

      const result = await extractSeoElements(request);

      expect(global.fetch).toHaveBeenCalledWith(
        'https://api.tubequant.gameprophet/api/v1/seo/extract',
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer test-token',
          },
          body: JSON.stringify(request),
        }
      );

      expect(result).toEqual(mockResponse);
    });

    it('handles API errors', async () => {
      (global.fetch as jest.MockedFunction<typeof fetch>).mockResolvedValue({
        ok: false,
        status: 500,
        statusText: 'Internal Server Error',
        json: async () => ({ detail: 'Server error' }),
      } as Response);

      const request: SeoExtractionRequest = {
        video_text: 'Test video content...'
      };

      const result = await extractSeoElements(request);
      expect(result.success).toBe(false);
      expect(result.error).toMatch(/temporariamente indisponível/i);
    });

    it('handles authentication errors', async () => {
      (global.fetch as jest.MockedFunction<typeof fetch>).mockResolvedValue({
        ok: false,
        status: 401,
      } as Response);

      const request: SeoExtractionRequest = {
        video_text: 'Test video content...'
      };

      await expect(extractSeoElements(request)).rejects.toThrow('Unauthorized');
    });

    it('handles network errors', async () => {
      (global.fetch as jest.MockedFunction<typeof fetch>).mockRejectedValue(
        new Error('Network error')
      );

      const request: SeoExtractionRequest = {
        video_text: 'Test video content...'
      };

      const result = await extractSeoElements(request);
      expect(result.success).toBe(false);
      expect(result.error).toMatch(/conexão com o serviço de SEO/i);
    });

    it('412 retorna payload de fallback de configuração', async () => {
      (global.fetch as jest.MockedFunction<typeof fetch>).mockResolvedValue({
        ok: false,
        status: 412,
        statusText: 'Precondition Failed',
        json: async () => ({ detail: 'Configure o LLM' }),
      } as Response)
      const r = await extractSeoElements({ video_text: 'x'.repeat(120) })
      expect(r.success).toBe(false)
      expect(r.error).toMatch(/Configure o LLM|configuração/i)
    })

    it('trata resposta ok inválida como fallback de conexão (catch externo)', async () => {
      (global.fetch as jest.MockedFunction<typeof fetch>).mockResolvedValue({
        ok: true,
        json: async () => ({ foo: 1 }),
      } as Response);
      const result = await extractSeoElements({ video_text: 'x'.repeat(120) });
      expect(result.success).toBe(false);
      expect(result.error).toMatch(/conexão com o serviço de SEO/i);
    });
  });

  describe('getSeoResults', () => {
    it('retorna lista quando ok', async () => {
      const payload = { results: [], total: 0 };
      (global.fetch as jest.Mock).mockResolvedValue({
        ok: true,
        json: async () => payload,
        text: async () => '',
      });
      await expect(getSeoResults(5)).resolves.toEqual(payload);
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/v1/seo/results?limit=5'),
        expect.any(Object)
      );
    });

    it('lança quando resposta não ok', async () => {
      (global.fetch as jest.Mock).mockResolvedValue({
        ok: false,
        statusText: 'Bad',
        text: async () => 'err body',
      });
      await expect(getSeoResults()).rejects.toThrow(/Failed to fetch SEO results/i);
    });
  });

  describe('checkSeoExtractorHealth', () => {
    it('successfully checks health', async () => {
      const mockHealthResponse = {
        status: 'healthy',
        service: 'seo-extractor-plus',
        version: '1.0.0',
        description: 'Viral SEO extraction module for YouTube content'
      };

      (global.fetch as jest.MockedFunction<typeof fetch>).mockResolvedValue({
        ok: true,
        json: async () => mockHealthResponse,
      } as Response);

      const result = await checkSeoExtractorHealth();

      expect(global.fetch).toHaveBeenCalledWith(
        'https://api.tubequant.gameprophet/api/v1/seo/health',
        {
          method: 'GET',
          headers: {
            'Content-Type': 'application/json',
          },
        }
      );

      expect(result).toEqual(mockHealthResponse);
    });

    it('handles health check errors', async () => {
      (global.fetch as jest.MockedFunction<typeof fetch>).mockResolvedValue({
        ok: false,
        status: 503,
        statusText: 'Service Unavailable',
      } as Response);

      await expect(checkSeoExtractorHealth()).rejects.toThrow('HTTP 503: Service Unavailable');
    });

    it('usa statusText quando JSON de erro falha', async () => {
      (global.fetch as jest.MockedFunction<typeof fetch>).mockResolvedValue({
        ok: false,
        status: 418,
        statusText: "I'm a teapot",
        json: () => Promise.reject(new Error('bad json')),
      } as Response);
      await expect(checkSeoExtractorHealth()).rejects.toThrow('HTTP 418: I\'m a teapot');
    });
  });

  describe('formatTags', () => {
    it('formats tags string into array', () => {
      const tags = 'digital marketing, social media, content marketing, SEO';
      const result = formatTags(tags);

      expect(result).toEqual([
        'digital marketing',
        'social media',
        'content marketing',
        'SEO'
      ]);
    });

    it('handles empty tags', () => {
      const tags = '';
      const result = formatTags(tags);

      expect(result).toEqual([]);
    });

    it('handles extra spaces', () => {
      const tags = '  digital marketing  ,   social media , content marketing  ';
      const result = formatTags(tags);

      expect(result).toEqual([
        'digital marketing',
        'social media',
        'content marketing'
      ]);
    });

    it('filters empty tags', () => {
      const tags = 'digital marketing, , social media, , content marketing';
      const result = formatTags(tags);

      expect(result).toEqual([
        'digital marketing',
        'social media',
        'content marketing'
      ]);
    });
  });

  describe('formatChapters', () => {
    it('formats chapters string into structured array', () => {
      const chapters = `0:00 Introduction
1:30 Main Content
3:00 Conclusion
5:00 Outro`;

      const result = formatChapters(chapters);

      expect(result).toEqual([
        { time: '0:00', title: 'Introduction' },
        { time: '1:30', title: 'Main Content' },
        { time: '3:00', title: 'Conclusion' },
        { time: '5:00', title: 'Outro' }
      ]);
    });

    it('handles chapters with seconds', () => {
      const chapters = `0:00:00 Introduction
0:01:30 Main Content
0:03:00 Conclusion`;

      const result = formatChapters(chapters);

      expect(result).toEqual([
        { time: '0:00:00', title: 'Introduction' },
        { time: '0:01:30', title: 'Main Content' },
        { time: '0:03:00', title: 'Conclusion' }
      ]);
    });

    it('handles invalid chapter lines', () => {
      const chapters = `0:00 Introduction
Invalid line without timestamp
1:30 Main Content
Another invalid line`;

      const result = formatChapters(chapters);

      expect(result).toEqual([
        { time: '0:00', title: 'Introduction' },
        { time: '1:30', title: 'Main Content' }
      ]);
    });

    it('handles empty chapters', () => {
      const chapters = '';
      const result = formatChapters(chapters);

      expect(result).toEqual([]);
    });
  });

  describe('validateSeoContent', () => {
    it('validates correct content', () => {
      const content = 'This is a valid video content with more than 100 characters. It has enough length to be processed by the SEO extraction system and should pass all validation checks.';
      
      const result = validateSeoContent(content);

      expect(result.valid).toBe(true);
      expect(result.error).toBeUndefined();
    });

    it('rejects empty content', () => {
      const content = '';
      
      const result = validateSeoContent(content);

      expect(result.valid).toBe(false);
      expect(result.error).toBe('O conteúdo do vídeo não pode estar vazio');
    });

    it('rejects whitespace-only content', () => {
      const content = '   \n\t   \n\t   ';
      
      const result = validateSeoContent(content);

      expect(result.valid).toBe(false);
      expect(result.error).toBe('O conteúdo do vídeo não pode estar vazio');
    });

    it('rejects short content', () => {
      const content = 'Short content';
      
      const result = validateSeoContent(content);

      expect(result.valid).toBe(false);
      expect(result.error).toBe('O conteúdo deve ter pelo menos 100 caracteres para extração SEO eficaz');
    });

    it('rejects too long content', () => {
      const content = 'a'.repeat(50001);
      
      const result = validateSeoContent(content);

      expect(result.valid).toBe(false);
      expect(result.error).toBe('O conteúdo é muito longo. Máximo 50.000 caracteres');
    });
  });

  describe('prepareSeoContent', () => {
    it('cleans content properly', () => {
      const rawContent = `This is a video content [MUSIC] with some [APPLAUSE] noise [LAUGHTER] and (inaudible) parts (unclear).    
      
      It has    extra   spaces   that should be normalized.`;

      const result = prepareSeoContent(rawContent);

      expect(result).toBe(
        'This is a video content with some noise and parts. It has extra spaces that should be normalized.'
      );
    });

    it('handles empty content', () => {
      const rawContent = '';
      const result = prepareSeoContent(rawContent);

      expect(result).toBe('');
    });

    it('removes various artifacts', () => {
      const rawContent = 'Content [MUSIC] with [APPLAUSE] multiple [LAUGHTER] artifacts (inaudible) and (unclear) parts.';
      
      const result = prepareSeoContent(rawContent);

      expect(result).toBe('Content with multiple artifacts and parts.');
    });

    it('handles case insensitive removal', () => {
      const rawContent = 'Content [music] with [APPLAUSE] and [laughter] artifacts.';
      
      const result = prepareSeoContent(rawContent);

      expect(result).toBe('Content with and artifacts.');
    });
  });
});
