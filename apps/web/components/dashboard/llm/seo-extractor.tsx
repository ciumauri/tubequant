'use client';

import { useState, useEffect } from 'react';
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
  getSeoResults,
  getSeoSourceBadgeVariant,
  type SeoExtractionResponse,
  type SeoHealthResponse,
} from '@/lib/api/seo-extractor';
import { SeoSourceBadge } from '@/components/seo/seo-source-badge';

function formatTagsLocal(tags: string): string[] {
  return (tags ?? '')
    .split(',')
    .map((tag) => tag.trim())
    .filter((tag) => tag.length > 0);
}

/** Converte "\\n" literal (string vinda do JSON/LLM) em quebras reais. */
function normalizeChaptersRaw(chapters: string): string {
  if (!chapters) return '';
  return chapters
    .replace(/\r\n/g, '\n')
    .replace(/\\r\\n/g, '\n')
    .replace(/\\n/g, '\n')
    .replace(/\\r/g, '\n');
}

function formatChaptersLocal(chapters: string): Array<{ time: string; title: string }> {
  const lines = normalizeChaptersRaw(chapters ?? '').split('\n');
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
  /**
   * Quando true (ex.: Kit Viral com plano), não busca histórico global em `/seo/results`
   * e usa `persistedSeo` vindo do vídeo do plano.
   */
  kitBound?: boolean;
  /** SEO já salvo no vídeo do plano; ignorado se `kitBound` for false. */
  persistedSeo?: SeoExtractionResponse | null;
  /** Duração estimada em segundos (ex.: fim do último trecho do guia viral). */
  videoDurationSeconds?: number;
  /** Notifica o pai quando a extração SEO está em curso (ex.: bloquear outros separadores no Kit). */
  onExtractingChange?: (extracting: boolean) => void;
}

export function SeoExtractor({
  initialContent = '',
  onSeoExtracted,
  compact = false,
  kitBound = false,
  persistedSeo = null,
  videoDurationSeconds,
  onExtractingChange,
}: SeoExtractorProps) {
  const [videoText, setVideoText] = useState(initialContent);
  const [seoData, setSeoData] = useState<SeoExtractionResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copiedField, setCopiedField] = useState<string | null>(null);
  const [healthStatus, setHealthStatus] = useState<SeoHealthResponse | null>(null);

  const handleExtractSeo = async () => {
    if (!videoText.trim()) {
      setError(t('pages.seoExtractor.errorEmpty', 'Por favor, insira o conteúdo do vídeo para extração SEO.'));
      return;
    }

    // Validação de UX no front (evita chamada desnecessária ao backend).
    // Mantém as mesmas mensagens que o validador do backend/SDK.
    const trimmedLen = videoText.trim().length;
    if (trimmedLen < 100) {
      setError(
        t(
          'pages.seoExtractor.errorMinLength',
          'O conteúdo deve ter pelo menos 100 caracteres para extração SEO eficaz'
        )
      );
      return;
    }
    if (videoText.length > 50000) {
      setError(
        t('pages.seoExtractor.errorMaxLength', 'O conteúdo é muito longo. Máximo 50.000 caracteres')
      );
      return;
    }

    setIsLoading(true);
    setError(null);
    setSeoData(null);

    try {
      console.log('=== Enviando requisição SEO ===');
      const payload: Parameters<typeof extractSeoElements>[0] = { video_text: videoText };
      if (
        videoDurationSeconds != null &&
        Number.isFinite(videoDurationSeconds) &&
        videoDurationSeconds >= 5
      ) {
        payload.video_duration_seconds = videoDurationSeconds;
      }
      const result = await extractSeoElements(payload);
      console.log('=== Resposta SEO recebida ===', result);
      if (!result) {
        throw new Error(t('pages.seoExtractor.errorInvalidResponse', 'Resposta inválida do servidor SEO'));
      }

      setSeoData(result);
      if (result.success) onSeoExtracted?.(result);
    } catch (err) {
      console.error('SEO extraction error:', err);
      // Tratamento robusto de erros para nunca quebrar o frontend
      const errorMessage =
        err instanceof Error ? err.message : t('pages.seoExtractor.errorUnknown', 'Erro desconhecido');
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

  useEffect(() => {
    onExtractingChange?.(isLoading);
  }, [isLoading, onExtractingChange]);

  useEffect(() => {
    setVideoText(initialContent);
  }, [initialContent]);

  /** Sincroniza SEO vindo do plano após load async — não zera quando null (evita apagar resultado antes do setKit do pai). */
  useEffect(() => {
    if (!kitBound) return;
    if (persistedSeo?.success) {
      setSeoData(persistedSeo);
    }
  }, [kitBound, persistedSeo]);

  // Health check e histórico global (página standalone / gerador sem vínculo ao plano)
  useEffect(() => {
    checkHealth();
  }, []);

  useEffect(() => {
    if (kitBound) return;
    loadPreviousResults();
  }, [kitBound]);

  const loadPreviousResults = async () => {
    try {
      console.log('=== Carregando resultados anteriores ===');
      const results = await getSeoResults(5);
      console.log('Resultados encontrados:', results);

      if (results.results.length > 0) {
        console.log('Carregando último resultado...');
        const lastResult = results.results[0];
        console.log('Último resultado:', lastResult);

        if (lastResult.success) {
          console.log('Convertendo resultado para exibição...');
          const seoDataToLoad = {
            success: true,
            topic: lastResult.primary_keyword,
            primary_keyword: lastResult.primary_keyword,
            viral_titles: lastResult.viral_titles,
            youtube_description: lastResult.youtube_description,
            tags: lastResult.tags,
            chapters: lastResult.chapters,
            hashtags: lastResult.hashtags,
            metadata: {
              word_count: lastResult.youtube_description.split(' ').length,
              target_words: 1000,
              generation_method: 'ai',
              validation: {
                word_count_ok: true,
                outlier_position_ok: true,
                overall_valid: true,
              },
            },
          };
          console.log('Dados que serão carregados:', seoDataToLoad);
          setSeoData(seoDataToLoad);
        }
      } else {
        console.log('Nenhum resultado encontrado');
      }
    } catch (err) {
      console.error('Failed to load previous results:', err);
      // Não quebra o frontend se não conseguir carregar resultados anteriores
    }
  };

  if (compact) {
    const chaptersNormalized = normalizeChaptersRaw(seoData?.chapters ?? '');
    const chapterRows = seoData?.success ? formatChaptersLocal(seoData.chapters ?? '') : [];

    return (
      <div className="rounded-xl border border-border bg-card p-4 shadow-sm">
        <div className="mb-3 flex items-center gap-2 border-b border-border pb-3">
          <TrendingUp className="size-4 text-muted-foreground" />
          <h3 className="text-sm font-semibold text-foreground">
            {t('pages.seoExtractor.compactTitle', 'SEO Extractor')}
          </h3>
        </div>

        <div className="space-y-4">
          <div>
            <label className="mb-1.5 block text-xs font-medium text-muted-foreground">
              {t('pages.seoExtractor.contentLabel', 'Conteúdo do Vídeo')}
            </label>
            <textarea
              placeholder={t(
                'pages.seoExtractor.contentPlaceholder',
                'Cole aqui o roteiro completo ou transcrição do vídeo...'
              )}
              value={videoText}
              onChange={(e) => setVideoText(e.target.value)}
              rows={4}
              className="w-full rounded-lg border border-border bg-muted/30 px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-0 resize-none"
            />
          </div>

          <button
            onClick={handleExtractSeo}
            disabled={isLoading || !videoText.trim()}
            className={cn(
              'inline-flex items-center gap-2 rounded-lg border border-border bg-secondary px-4 py-2 text-sm font-medium text-secondary-foreground transition-colors hover:bg-secondary/80 disabled:opacity-50 disabled:cursor-not-allowed',
              isLoading && 'opacity-50 cursor-not-allowed'
            )}
          >
            {isLoading ? (
              <>
                <Loader2 className="size-4 animate-spin" />
                {t('pages.seoExtractor.compactExtracting', 'Extraindo SEO...')}
              </>
            ) : (
              <>
                <Search className="size-4" />
                {t('pages.seoExtractor.compactExtractButton', 'Extrair SEO')}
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
            <div className="space-y-4 rounded-lg border border-border bg-muted/20 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-foreground">
                <div className="flex min-w-0 items-center gap-2">
                  <CheckCircle className="size-4 shrink-0 text-muted-foreground" />
                  <span>{t('pages.seoExtractor.compactSuccess', 'SEO extraído com sucesso.')}</span>
                </div>
                <SeoSourceBadge variant={getSeoSourceBadgeVariant(seoData.metadata)} className="shrink-0" />
              </div>

              <div className="space-y-3 text-sm">
                <p className="text-foreground">
                  <span className="text-muted-foreground">
                    {t('pages.seoExtractor.primaryKeywordLabel', 'Palavra-chave')}
                  </span>{' '}
                  <span className="font-medium">{seoData.primary_keyword}</span>
                </p>

                <div>
                  <p className="mb-1.5 text-xs font-medium uppercase tracking-wide text-muted-foreground">
                    {t('pages.seoExtractor.viralTitles', 'Títulos Virais')}
                  </p>
                  <ol className="list-decimal space-y-1.5 pl-4 text-sm text-foreground marker:text-muted-foreground">
                    {(seoData.viral_titles ?? []).map((title, index) => (
                      <li key={index} className="pl-1 leading-snug">
                        {title}
                      </li>
                    ))}
                  </ol>
                </div>

                <div>
                  <p className="mb-1.5 text-xs font-medium uppercase tracking-wide text-muted-foreground">
                    {t('pages.seoExtractor.sectionDescriptionYoutube', 'Descrição (YouTube)')}
                  </p>
                  <textarea
                    value={seoData.youtube_description ?? ''}
                    readOnly
                    rows={5}
                    className="w-full rounded-md border border-border bg-background/50 px-3 py-2 text-xs leading-relaxed text-foreground"
                  />
                </div>

                <div>
                  <div className="mb-1 flex items-center justify-between gap-2">
                    <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                      {t('pages.seoExtractor.sectionTags', 'Tags')}
                    </p>
                    {(seoData.tags ?? '').trim() ? (
                      <button
                        type="button"
                        onClick={() => copyToClipboard(seoData.tags ?? '', 'tags')}
                        className="inline-flex shrink-0 items-center gap-1 rounded-md border border-border bg-muted/30 px-2 py-1 text-[11px] font-medium text-muted-foreground transition-colors hover:bg-brand/10 hover:border-brand/40 hover:text-brand"
                      >
                        {copiedField === 'tags' ? (
                          <>
                            <CheckCircle className="size-3.5 text-brand" />
                            {t('pages.seoExtractor.copiedShort', 'Copiado')}
                          </>
                        ) : (
                          <>
                            <Copy className="size-3.5" />
                            {t('pages.seoExtractor.copyTags', 'Copiar tags')}
                          </>
                        )}
                      </button>
                    ) : null}
                  </div>
                  <p className="rounded-md border border-border bg-background/50 px-3 py-2 text-xs leading-relaxed text-foreground">
                    {seoData.tags?.trim() || '—'}
                  </p>
                </div>

                <div>
                  <p className="mb-1.5 text-xs font-medium uppercase tracking-wide text-muted-foreground">
                    {t('pages.seoExtractor.sectionChapters', 'Capítulos')}
                  </p>
                  {chapterRows.length > 0 ? (
                    <ul className="space-y-1.5 text-xs text-foreground">
                      {chapterRows.map((chapter, index) => (
                        <li
                          key={index}
                          className="flex gap-2 rounded-md border border-border/60 bg-background/40 px-2 py-1.5"
                        >
                          <span className="shrink-0 font-mono text-muted-foreground">{chapter.time}</span>
                          <span className="leading-snug">{chapter.title}</span>
                        </li>
                      ))}
                    </ul>
                  ) : chaptersNormalized.trim() ? (
                    <pre className="max-h-40 overflow-auto whitespace-pre-wrap rounded-md border border-border bg-background/50 p-3 font-mono text-[11px] leading-relaxed text-foreground">
                      {chaptersNormalized.trim()}
                    </pre>
                  ) : (
                    <p className="text-xs text-muted-foreground">—</p>
                  )}
                </div>

                <div>
                  <p className="mb-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">
                    {t('pages.seoExtractor.sectionHashtags', 'Hashtags')}
                  </p>
                  <p className="rounded-md border border-border bg-background/50 px-3 py-2 text-xs leading-relaxed text-muted-foreground">
                    {(Array.isArray(seoData.hashtags) ? seoData.hashtags : []).join(' ') || '—'}
                  </p>
                </div>

                <button
                  onClick={() => {
                    const chaptersBlock = chaptersNormalized.trim();
                    const hashtagsBlock = (Array.isArray(seoData.hashtags) ? seoData.hashtags : []).join(' ');
                    const fullDescription =
                      `${seoData.youtube_description ?? ''}\n\n${chaptersBlock}\n\n${hashtagsBlock}`.trim();
                    copyToClipboard(fullDescription, 'youtube-package');
                  }}
                  className="inline-flex w-full items-center justify-center gap-2 rounded-lg border border-border bg-primary px-4 py-2.5 text-sm font-medium text-primary-foreground shadow-sm transition-colors hover:bg-primary/90"
                  type="button"
                >
                  {copiedField === 'youtube-package' ? (
                    <>
                      <CheckCircle className="size-4" />
                      {t('pages.seoExtractor.copiedShort', 'Copiado')}
                    </>
                  ) : (
                    <>
                      <Copy className="size-4" />
                      {t('pages.seoExtractor.copyFullDescription', 'Copiar descrição completa')}
                    </>
                  )}
                </button>

                <div className="border-t border-border pt-3 text-[11px] text-muted-foreground">
                  <span className="text-foreground/80">{seoData.metadata?.word_count ?? 0}</span>{' '}
                  {t('pages.seoExtractor.wordsLabel', 'palavras')}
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
            <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
              <div className="min-w-0">
                <h3 className="mb-2 flex items-center gap-2 text-lg font-semibold text-green-600 dark:text-green-400">
                  <CheckCircle className="size-5 shrink-0" />
                  {t('pages.seoExtractor.successTitle', 'SEO Extraído com Sucesso')}
                </h3>
                <p className="text-sm text-foreground-subtle">
                  {t('pages.seoExtractor.successSubtitle', 'Elementos SEO virais gerados para:')}{' '}
                  {seoData.primary_keyword}
                </p>
              </div>
              <SeoSourceBadge variant={getSeoSourceBadgeVariant(seoData.metadata)} className="shrink-0 self-start sm:self-center" />
            </div>
          ) : (
            <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
              <div className="min-w-0">
                <h3 className="mb-2 flex items-center gap-2 text-lg font-semibold text-orange-600 dark:text-orange-400">
                  <XCircle className="size-5 shrink-0" />
                  {t('pages.seoExtractor.errorTitle', 'SEO Extraído com Erro')}
                </h3>
                <p className="text-sm text-foreground-subtle">
                  {seoData.error ||
                    t('pages.seoExtractor.errorGeneric', 'Ocorreu um erro durante a extração SEO')}
                </p>
              </div>
              <SeoSourceBadge variant={getSeoSourceBadgeVariant(seoData.metadata)} className="shrink-0 self-start sm:self-center" />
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
                {(seoData.viral_titles ?? []).map((title, index) => (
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
                      aria-label={`${t('pages.seoExtractor.copyTitleAria', 'Copiar título')} ${index + 1}`}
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
                  value={seoData.youtube_description ?? ''}
                  readOnly
                  rows={8}
                  className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-brand focus:border-transparent resize-none pr-12"
                />
                <button
                  onClick={() => copyToClipboard(seoData.youtube_description ?? '', 'description')}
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
                  {formatTagsLocal(seoData.tags ?? '').map((tag, index) => (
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
                    onClick={() => copyToClipboard(seoData.tags ?? '', 'tags')}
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
                {formatChaptersLocal(seoData.chapters ?? '').map((chapter, index) => (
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
                  onClick={() => copyToClipboard(seoData.chapters ?? '', 'chapters')}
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
                  {(Array.isArray(seoData.hashtags) ? seoData.hashtags : []).map((hashtag, index) => (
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
                    onClick={() =>
                      copyToClipboard(
                        (Array.isArray(seoData.hashtags) ? seoData.hashtags : []).join(' '),
                        'hashtags'
                      )
                    }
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
                <div className="text-foreground-subtle">{seoData.metadata?.word_count ?? 0}</div>
              </div>
              <div>
                <span className="font-medium text-foreground">Alvo:</span>
                <div className="text-foreground-subtle">{seoData.metadata?.target_words ?? 0}</div>
              </div>
              <div>
                <span className="font-medium text-foreground">Método:</span>
                <div className="text-foreground-subtle">{seoData.metadata?.generation_method ?? '-'}</div>
              </div>
              <div>
                <span className="font-medium text-foreground">Validação:</span>
                <div
                  className={cn(
                    'font-medium',
                    seoData.metadata?.validation?.overall_valid
                      ? 'text-green-500'
                      : 'text-destructive'
                  )}
                >
                  {seoData.metadata?.validation?.overall_valid ? '✓ Válido' : '✗ Inválido'}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
