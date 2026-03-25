/**
 * Cliente da API SEO Extractor Plus
 * Extrai elementos SEO virais de conteúdo de vídeo (roteiros ou transcrições)
 */

import { getApiBaseUrl } from './config';
import { getStoredToken } from './auth';
import { ApiAuthError } from './dashboard';

export interface SeoExtractionRequest {
  video_text: string;
}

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

export interface SeoHealthResponse {
  status: string;
  service: string;
  version: string;
  description: string;
}

/**
 * Extrai elementos SEO virais do conteúdo do vídeo
 */
export async function extractSeoElements(
  request: SeoExtractionRequest
): Promise<SeoExtractionResponse> {
  const token = getStoredToken();
  const baseUrl = getApiBaseUrl();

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
  return rawText
    .replace(/\s+/g, ' ') // Remove espaços extras
    .replace(/\[MUSIC\]/gi, '') // Remove tags de música
    .replace(/\[APPLAUSE\]/gi, '') // Remove tags de aplausos
    .replace(/\[LAUGHTER\]/gi, '') // Remove tags de risada
    .replace(/\(inaudible\)/gi, '') // Remove partes inaudíveis
    .replace(/\(unclear\)/gi, '') // Remove partes incertas
    .trim();
}
