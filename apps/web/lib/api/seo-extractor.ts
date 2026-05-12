/**
 * Cliente da API SEO Extractor Plus
 * Extrai elementos SEO virais de conteúdo de vídeo (roteiros ou transcrições)
 */

import { getApiBaseUrl, getAuthHeaders } from './config';
import { getStoredToken } from './auth';
import { ApiAuthError } from './dashboard';

export interface SeoExtractionRequest {
  video_text: string;
  /** Duração aproximada (s); alinha capítulos ao fim real do vídeo (ex.: guia de produção). */
  video_duration_seconds?: number;
}

/** Origem da extração (eco típico de `metadata.generation_method` na API). */
export type SeoExtractionSource = 'ai' | 'script_fallback';

/** Respostas sintetizadas no cliente quando o fetch falha (não vêm da API de extração). */
export type SeoClientFallbackSource = 'error' | 'fallback';

export type SeoSourceBadgeVariant = SeoExtractionSource | SeoClientFallbackSource;

export interface SeoExtractionResponse {
  success: boolean;
  topic: string;
  primary_keyword: string;
  viral_titles: string[];
  youtube_description: string;
  tags: string;
  chapters: string;
  hashtags: string[];
  metadata: {
    word_count: number;
    target_words: number;
    generation_method: string;
    validation: {
      word_count_ok: boolean;
      outlier_position_ok: boolean;
      overall_valid: boolean;
    };
  };
  error?: string;
}

/**
 * Deriva o chip de origem a partir de `metadata.generation_method`.
 * Valores antigos ou desconhecidos tratam-se como IA.
 */
export function getSeoSourceBadgeVariant(
  metadata?: SeoExtractionResponse['metadata'] | null
): SeoSourceBadgeVariant {
  const raw = (metadata?.generation_method ?? '').toString().trim().toLowerCase();
  if (raw === 'script_fallback') return 'script_fallback';
  if (raw === 'error') return 'error';
  if (raw === 'fallback') return 'fallback';
  return 'ai';
}

export interface SeoHealthResponse {
  status: string;
  service: string;
  version: string;
  description: string;
}

export interface SeoResultResponse {
  id: string;
  primary_keyword: string;
  viral_titles: string[];
  youtube_description: string;
  tags: string;
  chapters: string;
  hashtags: string[];
  success: boolean;
  error_message?: string;
  created_at: string;
}

export interface SeoResultsListResponse {
  results: SeoResultResponse[];
  total: number;
}

/**
 * Extrai elementos SEO virais do conteúdo do vídeo
 */
export async function extractSeoElements(
  request: SeoExtractionRequest
): Promise<SeoExtractionResponse> {
  const token = getStoredToken();
  const baseUrl = getApiBaseUrl();

  try {
    const response = await fetch(`${baseUrl}/api/v1/seo/extract`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(request),
    });

    if (!response.ok) {
      if (response.status === 401) {
        throw new ApiAuthError('Unauthorized');
      }

      // Para erros de servidor, retorna um objeto de erro em vez de lançar exceção
      if (response.status >= 500) {
        try {
          const errorData = await response.json();
          const errorMessage = errorData.detail || 'Serviço de SEO temporariamente indisponível.';

          // Retorna um objeto de resposta simulado com mensagem de erro
          return {
            success: false,
            topic: 'Erro de Serviço',
            primary_keyword: 'Erro',
            viral_titles: ['Serviço Indisponível', 'Tente Novamente', 'Mais Tarde'],
            youtube_description:
              'Serviço de SEO temporariamente indisponível. Tente novamente em alguns minutos.',
            tags: 'erro,indisponível,temporário',
            chapters: '0:00 Serviço Indisponível\n1:00 Tente Novamente',
            hashtags: ['#erro', '#indisponível'],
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
            error: 'Serviço de SEO temporariamente indisponível',
          };
        } catch (parseError) {
          // Se não conseguir parse do erro, retorna resposta padrão
          return {
            success: false,
            topic: 'Erro de Serviço',
            primary_keyword: 'Erro',
            viral_titles: ['Serviço Indisponível', 'Tente Novamente', 'Mais Tarde'],
            youtube_description:
              'Serviço de SEO temporariamente indisponível. Tente novamente em alguns minutos.',
            tags: 'erro,indisponível,temporário',
            chapters: '0:00 Serviço Indisponível\n1:00 Tente Novamente',
            hashtags: ['#erro', '#indisponível'],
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
            error: 'Serviço de SEO temporariamente indisponível',
          };
        }
      }

      // Para erros de configuração (4xx), também retorna fallback
      if (response.status === 412 || response.status === 429 || response.status === 503) {
        try {
          const errorData = await response.json();
          const errorMessage = errorData.detail || 'Erro de configuração do serviço.';

          return {
            success: false,
            topic: 'Erro de Configuração',
            primary_keyword: 'configurar',
            viral_titles: ['Configure LLM', 'Verifique Configurações', 'Tente Novamente'],
            youtube_description: errorMessage,
            tags: 'configuração,llm,erro',
            chapters: '0:00 Erro\n0:30 Solução',
            hashtags: ['#configuração', '#llm'],
            metadata: {
              word_count: 0,
              target_words: 1000,
              generation_method: 'error',
              validation: {
                word_count_ok: false,
                outlier_position_ok: false,
                overall_valid: false,
              },
            },
            error: errorMessage,
          };
        } catch (parseError) {
          return {
            success: false,
            topic: 'Erro de Configuração',
            primary_keyword: 'configurar',
            viral_titles: ['Configure LLM', 'Verifique Configurações', 'Tente Novamente'],
            youtube_description: 'Verifique as configurações do LLM e tente novamente.',
            tags: 'configuração,llm,erro',
            chapters: '0:00 Erro\n0:30 Solução',
            hashtags: ['#configuração', '#llm'],
            metadata: {
              word_count: 0,
              target_words: 1000,
              generation_method: 'error',
              validation: {
                word_count_ok: false,
                outlier_position_ok: false,
                overall_valid: false,
              },
            },
            error: 'Erro de configuração do serviço.',
          };
        }
      }

      // Para outros erros (4xx), lança exceção normalmente
      try {
        const errorData = await response.json();
        throw new Error(errorData.detail || `HTTP ${response.status}: ${response.statusText}`);
      } catch (parseError) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }
    }

    const data = await response.json();

    // Validação básica da resposta
    if (!data || typeof data !== 'object' || !('primary_keyword' in data)) {
      throw new Error('Resposta inválida do servidor SEO');
    }

    return data;
  } catch (error) {
    // Se for ApiAuthError ou outros erros que devem ser lançados, propaga
    if (error instanceof ApiAuthError) {
      throw error;
    }

    // Para erros de rede ou outros, retorna resposta de erro padrão
    return {
      success: false,
      topic: 'Erro de Conexão',
      primary_keyword: 'Erro',
      viral_titles: ['Serviço Indisponível', 'Tente Novamente', 'Mais Tarde'],
      youtube_description:
        'Erro de conexão com o serviço de SEO. Verifique sua conexão e tente novamente.',
      tags: 'erro,conexão,indisponível',
      chapters: '0:00 Erro de Conexão\n1:00 Verifique Internet',
      hashtags: ['#erro', '#conexão'],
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
      error: 'Erro de conexão com o serviço de SEO',
    };
  }
}

/**
 * Busca resultados anteriores de SEO do usuário
 */
export async function getSeoResults(limit: number = 10): Promise<SeoResultsListResponse> {
  const baseUrl = getApiBaseUrl();
  const token = getStoredToken();
  console.log('=== Token para SEO Results ===', token ? 'Presente' : 'Ausente');

  const response = await fetch(`${baseUrl}/api/v1/seo/results?limit=${limit}`, {
    method: 'GET',
    headers: {
      'Content-Type': 'application/json',
      ...(token && { Authorization: `Bearer ${token}` }),
    },
  });

  if (!response.ok) {
    const errorText = await response.text();
    console.error('=== Erro na resposta SEO Results ===', errorText);
    throw new Error(`Failed to fetch SEO results: ${response.statusText} - ${errorText}`);
  }

  const data = await response.json();
  console.log('=== Dados recebidos SEO Results ===', data);
  return data;
}

/**
 * Verifica saúde do serviço SEO Extractor
 */
export async function checkSeoExtractorHealth(): Promise<SeoHealthResponse> {
  const baseUrl = getApiBaseUrl();

  const response = await fetch(`${baseUrl}/api/v1/seo/health`, {
    method: 'GET',
    headers: {
      'Content-Type': 'application/json',
    },
  });

  if (!response.ok) {
    try {
      const errorData = await response.json();
      throw new Error(errorData.detail || `HTTP ${response.status}: ${response.statusText}`);
    } catch (parseError) {
      // Se falhar o parse do JSON, usa status text genérico
      throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    }
  }

  return response.json();
}

/**
 * Formata tags para exibição
 */
export function formatTags(tags: string): string[] {
  return tags
    .split(',')
    .map((tag) => tag.trim())
    .filter((tag) => tag.length > 0);
}

/**
 * Formata capítulos para exibição
 */
export function formatChapters(chapters: string): Array<{ time: string; title: string }> {
  const lines = chapters.split('\n');
  return lines
    .map((line) => {
      const match = line.match(/^(\d{1,2}:\d{2}(?::\d{2})?)\s+(.+)$/);
      if (match) {
        return {
          time: match[1],
          title: match[2].trim(),
        };
      }
      return null;
    })
    .filter(Boolean) as Array<{ time: string; title: string }>;
}

/**
 * Valida se o conteúdo é suficiente para extração SEO
 */
export function validateSeoContent(videoText: string): { valid: boolean; error?: string } {
  if (!videoText || videoText.trim().length === 0) {
    return { valid: false, error: 'O conteúdo do vídeo não pode estar vazio' };
  }

  if (videoText.trim().length < 100) {
    return {
      valid: false,
      error: 'O conteúdo deve ter pelo menos 100 caracteres para extração SEO eficaz',
    };
  }

  if (videoText.length > 50000) {
    return { valid: false, error: 'O conteúdo é muito longo. Máximo 50.000 caracteres' };
  }

  return { valid: true };
}

/**
 * Prepara conteúdo para extração (limpeza básica)
 */
export function prepareSeoContent(rawText: string): string {
  let s = rawText
    .replace(/\[MUSIC\]/gi, ' ')
    .replace(/\[APPLAUSE\]/gi, ' ')
    .replace(/\[LAUGHTER\]/gi, ' ')
    .replace(/\(inaudible\)/gi, ' ')
    .replace(/\(unclear\)/gi, ' ');
  s = s.replace(/\s+/g, ' ').trim();
  s = s.replace(/\s+([.,!?;:])/g, '$1').trim();
  return s;
}
