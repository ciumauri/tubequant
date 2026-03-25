'use client';

import { useState } from 'react';
import {
  TrendingUp,
  Search,
  Copy,
  CheckCircle,
  XCircle,
  Loader2,
  FileText,
  Hash,
  Clock,
  Tag,
  Type,
} from 'lucide-react';
import { cn } from '@/lib/utils';
import { t } from '@/lib/i18n/translate';
import {
  extractSeoElements,
  checkSeoExtractorHealth,
  formatTags,
  formatChapters,
  validateSeoContent,
  prepareSeoContent,
  type SeoExtractionResponse,
  type SeoHealthResponse,
} from '@/lib/api/seo-extractor';

// Error Boundary para capturar qualquer erro inesperado
class SEOExtractorError extends Error {
  constructor(
    message: string,
    public readonly isRecoverable: boolean = true
  ) {
    super(message);
  }
}

interface SeoExtractorProps {
  /** Conteúdo inicial (roteiro ou transcrição) */
  initialContent?: string;
  /** Callback quando SEO é extraído com sucesso */
  onSeoExtracted?: (seoData: SeoExtractionResponse) => void;
  /** Modo compacto para embed em outros componentes */
  compact?: boolean;
  /** Novo parâmetro adicionado */
  novoParametro?: string;
}

export function SeoExtractor({
  initialContent = '',
  onSeoExtracted,
  compact = false,
  novoParametro,
}: SeoExtractorProps) {
  const [videoText, setVideoText] = useState(initialContent);
  const [seoData, setSeoData] = useState<SeoExtractionResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copiedField, setCopiedField] = useState<string | null>(null);
  const [healthStatus, setHealthStatus] = useState<SeoHealthResponse | null>(null);

  const handleExtractSeo = async () => {
    const validation = validateSeoContent(videoText);
    if (!validation.valid) {
      setError(validation.error || 'Contenido inválido');
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      const preparedContent = prepareSeoContent(videoText);
      const response = await extractSeoElements({ video_text: preparedContent });

      // Verifica se a resposta foi bem-sucedida
      if (response.success) {
        setSeoData(response);
        onSeoExtracted?.(response);
      } else {
        // Mostra a mensagem de erro da resposta
        setError(response.error || 'Falha na extração SEO');
        // Mesmo com erro, seta os dados para o usuário ver o que foi retornado
        setSeoData(response);
      }
    } catch (err) {
      console.error('SEO extraction error:', err);
      // Tratamento robusto de erros para nunca quebrar o frontend
      const errorMessage = err instanceof Error ? err.message : 'Erro desconhecido';
      setError(errorMessage);

      // Se for erro de auth, limpa dados do usuário
      if (errorMessage.includes('Unauthorized') || errorMessage.includes('401')) {
        // Poderia redirecionar para login ou limpar token
        console.warn('Authentication error detected');
      }
    } finally {
      setIsLoading(false);
    }
  };

  const copyToClipboard = async (content: string, fieldName: string) => {
    try {
      await navigator.clipboard.writeText(content);
      setCopiedField(fieldName);
      setTimeout(() => setCopiedField(null), 2000);
    } catch (err) {
      console.error('Failed to copy:', err);
      // Não quebra o frontend se clipboard falhar
      setCopiedField(null);
    }
  };

  const checkHealth = async () => {
    try {
      const health = await checkSeoExtractorHealth();
      setHealthStatus(health);
    } catch (err) {
      console.error('Health check failed:', err);
      // Não quebra o frontend se health check falhar
      setHealthStatus(null);
    }
  };

  // Health check on mount
  useState(() => {
    checkHealth();
  });

  if (compact) {
    return (
      <div className="card-neon rounded-xl border bg-surface-raised p-4">
        <div className="mb-4 flex items-center gap-2">
          <TrendingUp className="size-5 text-brand" />
          <h3 className="text-lg font-semibold text-foreground">SEO Extractor</h3>
        </div>

        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-foreground mb-2">
              Conteúdo do Vídeo
            </label>
            <textarea
              placeholder="Cole seu roteiro ou transcrição aqui..."
              value={videoText}
              onChange={(e) => setVideoText(e.target.value)}
              rows={4}
              className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-brand focus:border-transparent resize-none"
            />
          </div>

          <button
            onClick={handleExtractSeo}
            disabled={isLoading || !videoText.trim()}
            className={cn(
              'inline-flex items-center gap-2 rounded-lg border border-brand/40 bg-brand/15 px-4 py-2 text-sm font-medium text-brand transition-colors hover:bg-brand/25 hover:border-brand/60 disabled:opacity-50 disabled:cursor-not-allowed',
              isLoading && 'opacity-50 cursor-not-allowed'
            )}
          >
            {isLoading ? (
              <>
                <Loader2 className="size-4 animate-spin" />
                Extraindo SEO...
              </>
            ) : (
              <>
                <Search className="size-4" />
                Extrair SEO
              </>
            )}
          </button>

          {error && (
            <div className="rounded-lg border border-destructive/40 bg-destructive/15 p-3">
              <div className="flex items-center gap-2 text-sm text-destructive">
                <XCircle className="size-4" />
                {error}
              </div>
            </div>
          )}

          {seoData?.success && (
            <div className="rounded-lg border border-green-500/40 bg-green-500/15 p-3">
              <div className="flex items-center gap-2 text-sm text-green-700 dark:text-green-400">
                <CheckCircle className="size-4" />
                SEO extraído com sucesso!
              </div>
              <div className="mt-2 text-sm text-foreground">
                <div>
                  <strong>Palavra-chave:</strong> {seoData.primary_keyword}
                </div>
                <div>
                  <strong>Tags:</strong> {seoData.tags}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="min-w-0 space-y-6">
      <div className="card-neon rounded-xl border bg-surface-raised p-4 sm:p-6">
        <div className="mb-4">
          <h2 className="mb-1 text-xl font-semibold text-foreground">
            {t('pages.seoExtractor.title', 'SEO Extractor Plus')}
          </h2>
          <p className="text-sm text-foreground-subtle">
            {t(
              'pages.seoExtractor.subtitle',
              'Extraia elementos SEO virais de roteiros e transcrições'
            )}
          </p>
        </div>

        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-foreground mb-2">
              {t('pages.seoExtractor.contentLabel', 'Conteúdo do Vídeo')}
            </label>
            <textarea
              placeholder={t(
                'pages.seoExtractor.contentPlaceholder',
                'Cole aqui o roteiro completo ou transcrição do vídeo...'
              )}
              value={videoText}
              onChange={(e) => setVideoText(e.target.value)}
              rows={8}
              className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-brand focus:border-transparent resize-none"
            />
            <div className="mt-1 text-right text-xs text-muted-foreground">
              {videoText.length} / 50.000 {t('pages.seoExtractor.characters', 'caracteres')}
            </div>
          </div>

          <button
            onClick={handleExtractSeo}
            disabled={isLoading || !videoText.trim()}
            className={cn(
              'inline-flex items-center gap-2 rounded-lg border border-brand/40 bg-brand/15 px-6 py-3 text-sm font-medium text-brand transition-colors hover:bg-brand/25 hover:border-brand/60 disabled:opacity-50 disabled:cursor-not-allowed',
              isLoading && 'opacity-50 cursor-not-allowed'
            )}
          >
            {isLoading ? (
              <>
                <Loader2 className="size-4 animate-spin" />
                {t('pages.seoExtractor.extracting', 'Extraindo elementos SEO...')}
              </>
            ) : (
              <>
                <Search className="size-4" />
                {t('pages.seoExtractor.extractButton', 'Extrair SEO Viral')}
              </>
            )}
          </button>

          {error && (
            <div className="rounded-lg border border-destructive/40 bg-destructive/15 p-3">
              <div className="flex items-center gap-2 text-sm text-destructive">
                <XCircle className="size-4" />
                {error}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Results */}
      {seoData && (
        <div className="card-neon rounded-xl border bg-surface-raised p-4 sm:p-6">
          {seoData.success ? (
            <div className="mb-6">
              <h3 className="mb-2 text-lg font-semibold flex items-center gap-2 text-green-600 dark:text-green-400">
                <CheckCircle className="size-5" />
                {t('pages.seoExtractor.successTitle', 'SEO Extraído com Sucesso')}
              </h3>
              <p className="text-sm text-foreground-subtle">
                {t('pages.seoExtractor.successSubtitle', 'Elementos SEO virais gerados para:')}{' '}
                {seoData.primary_keyword}
              </p>
            </div>
          ) : (
            <div className="mb-6">
              <h3 className="mb-2 text-lg font-semibold flex items-center gap-2 text-orange-600 dark:text-orange-400">
                <XCircle className="size-5" />
                {t('pages.seoExtractor.errorTitle', 'SEO Extraído com Erro')}
              </h3>
              <p className="text-sm text-foreground-subtle">
                {seoData.error || 'Ocorreu um erro durante a extração SEO'}
              </p>
            </div>
          )}

          {/* Always show all data if available */}
          <div className="space-y-6">
            {/* Viral Titles */}
            <div>
              <h4 className="mb-3 text-base font-medium text-foreground flex items-center gap-2">
                <Type className="size-4" />
                {t('pages.seoExtractor.viralTitles', 'Títulos Virais')}
              </h4>
              <div className="space-y-2">
                {seoData.viral_titles.map((title, index) => (
                  <div
                    key={index}
                    className="flex items-center gap-3 rounded-lg border border-border bg-muted/30 p-3"
                  >
                    <div className="inline-flex items-center justify-center rounded-md border border-border bg-background px-2 py-1 text-xs font-medium">
                      {index + 1}
                    </div>
                    <span className="flex-1 text-sm text-foreground">{title}</span>
                    <button
                      onClick={() => copyToClipboard(title, `title-${index}`)}
                      className="inline-flex size-8 items-center justify-center rounded-lg border border-border bg-muted/30 text-muted-foreground transition-colors hover:bg-brand/10 hover:border-brand/40 hover:text-brand"
                    >
                      {copiedField === `title-${index}` ? (
                        <CheckCircle className="size-3.5 text-brand" />
                      ) : (
                        <Copy className="size-3.5" />
                      )}
                    </button>
                  </div>
                ))}
              </div>
            </div>

            {/* YouTube Description */}
            <div>
              <h4 className="mb-3 text-base font-medium text-foreground flex items-center gap-2">
                <FileText className="size-4" />
                {t('pages.seoExtractor.youtubeDescription', 'Descrição YouTube (Wealth-Building)')}
              </h4>
              <div className="relative">
                <textarea
                  value={seoData.youtube_description}
                  readOnly
                  rows={8}
                  className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-brand focus:border-transparent resize-none pr-12"
                />
                <button
                  onClick={() => copyToClipboard(seoData.youtube_description, 'description')}
                  className="absolute top-2 right-2 inline-flex size-8 items-center justify-center rounded-lg border border-border bg-muted/30 text-muted-foreground transition-colors hover:bg-brand/10 hover:border-brand/40 hover:text-brand"
                >
                  {copiedField === 'description' ? (
                    <CheckCircle className="size-3.5 text-brand" />
                  ) : (
                    <Copy className="size-3.5" />
                  )}
                </button>
              </div>
            </div>

            {/* Tags */}
            <div>
              <h4 className="mb-3 text-base font-medium text-foreground flex items-center gap-2">
                <Tag className="size-4" />
                {t('pages.seoExtractor.tags', 'Tags (15 termos)')}
              </h4>
              <div className="space-y-3">
                <div className="flex flex-wrap gap-2">
                  {formatTags(seoData.tags).map((tag, index) => (
                    <div
                      key={index}
                      className="inline-flex items-center rounded-md border border-border bg-background px-2.5 py-1 text-xs font-medium"
                    >
                      {tag}
                    </div>
                  ))}
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-sm text-foreground-subtle">
                    {t('pages.seoExtractor.youtubeFormat', 'Formato para YouTube')}:
                  </span>
                  <button
                    onClick={() => copyToClipboard(seoData.tags, 'tags')}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-brand/40 bg-brand/15 px-2.5 py-1.5 text-xs font-medium text-brand transition-colors hover:bg-brand/25 hover:border-brand/60"
                  >
                    {copiedField === 'tags' ? (
                      <>
                        <CheckCircle className="size-3.5" />
                        {t('pages.seoExtractor.copied', 'Copiado!')}
                      </>
                    ) : (
                      <>
                        <Copy className="size-3.5" />
                        {t('pages.seoExtractor.copyTags', 'Copiar tags')}
                      </>
                    )}
                  </button>
                </div>
              </div>
            </div>

            {/* Chapters */}
            <div>
              <h4 className="mb-3 text-base font-medium text-foreground flex items-center gap-2">
                <Clock className="size-4" />
                {t('pages.seoExtractor.chapters', 'Capítulos com Timestamp')}
              </h4>
              <div className="space-y-2">
                {formatChapters(seoData.chapters).map((chapter, index) => (
                  <div
                    key={index}
                    className="flex items-center gap-3 rounded-lg border border-border bg-muted/30 p-2"
                  >
                    <div className="inline-flex items-center justify-center rounded-md border border-border bg-background px-2 py-1 text-xs font-mono">
                      {chapter.time}
                    </div>
                    <span className="flex-1 text-sm text-foreground">{chapter.title}</span>
                  </div>
                ))}
              </div>
              <div className="mt-3">
                <button
                  onClick={() => copyToClipboard(seoData.chapters, 'chapters')}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-brand/40 bg-brand/15 px-2.5 py-1.5 text-xs font-medium text-brand transition-colors hover:bg-brand/25 hover:border-brand/60"
                >
                  {copiedField === 'chapters' ? (
                    <>
                      <CheckCircle className="size-3.5" />
                      {t('pages.seoExtractor.copied', 'Copiado!')}
                    </>
                  ) : (
                    <>
                      <Copy className="size-3.5" />
                      {t('pages.seoExtractor.copyChapters', 'Copiar capítulos')}
                    </>
                  )}
                </button>
              </div>
            </div>

            {/* Hashtags */}
            <div>
              <h4 className="mb-3 text-base font-medium text-foreground flex items-center gap-2">
                <Hash className="size-4" />
                {t('pages.seoExtractor.hashtags', 'Hashtags')}
              </h4>
              <div className="space-y-3">
                <div className="flex flex-wrap gap-2">
                  {seoData.hashtags.map((hashtag, index) => (
                    <div
                      key={index}
                      className="inline-flex items-center rounded-md border border-border bg-background px-2.5 py-1 text-xs font-medium"
                    >
                      {hashtag}
                    </div>
                  ))}
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-sm text-foreground-subtle">
                    {t('pages.seoExtractor.socialFormat', 'Formato para redes sociais')}:
                  </span>
                  <button
                    onClick={() => copyToClipboard(seoData.hashtags.join(' '), 'hashtags')}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-brand/40 bg-brand/15 px-2.5 py-1.5 text-xs font-medium text-brand transition-colors hover:bg-brand/25 hover:border-brand/60"
                  >
                    {copiedField === 'hashtags' ? (
                      <>
                        <CheckCircle className="size-3.5" />
                        {t('pages.seoExtractor.copied', 'Copiado!')}
                      </>
                    ) : (
                      <>
                        <Copy className="size-3.5" />
                        {t('pages.seoExtractor.copyHashtags', 'Copiar hashtags')}
                      </>
                    )}
                  </button>
                </div>
              </div>
            </div>
          </div>

          {/* Metadata */}
          <div className="mt-6 pt-6 border-t border-border">
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
              <div>
                <span className="font-medium text-foreground">Palavras:</span>
                <div className="text-foreground-subtle">{seoData.metadata.word_count}</div>
              </div>
              <div>
                <span className="font-medium text-foreground">Alvo:</span>
                <div className="text-foreground-subtle">{seoData.metadata.target_words}</div>
              </div>
              <div>
                <span className="font-medium text-foreground">Método:</span>
                <div className="text-foreground-subtle">{seoData.metadata.generation_method}</div>
              </div>
              <div>
                <span className="font-medium text-foreground">Validação:</span>
                <div
                  className={cn(
                    'font-medium',
                    seoData.metadata.validation.overall_valid
                      ? 'text-green-500'
                      : 'text-destructive'
                  )}
                >
                  {seoData.metadata.validation.overall_valid ? '✓ Válido' : '✗ Inválido'}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
