'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Alert, AlertDescription } from '@/components/ui/alert';
import {
  Play,
  FileText,
  Loader2,
  CheckCircle,
  XCircle,
  Clock,
  Copy,
  TrendingUp,
} from 'lucide-react';
import { cn } from '@/lib/utils';
import { t } from '@/lib/i18n/translate';
import {
  generateVideoScript,
  getNiches,
  getSubnichesByNicheId,
  createKitDraft,
  type ScriptGenerationRequest,
  type ScriptGenerationResponse,
  type NicheWithScore,
  type SubnicheWithScore,
} from '@/lib/api/starter';
import { HOOK_LABELS, type HookStyle } from '@/lib/hook-templates';
import { useScriptLocaleOptions } from '@/lib/hooks/use-script-locale-options';
import { SeoExtractor } from './seo-extractor';

const SCRIPT_STORAGE_KEY = 'tubequant_gerador_script_state';

interface LLMConfig {
  id: string;
  provider: string;
  display_name: string;
  model: string;
  available_models: string[];
}

interface ScriptGeneratorProps {
  configs: LLMConfig[];
  niche?: string;
  subniche?: string;
  /** Título/tópico do vídeo (ex.: vindo do "Gerar Roteiro" do Modelar Canal). Pré-preenche o campo e envia na geração. */
  initialTopic?: string;
  /** Nome do canal de referência (contexto opcional). */
  initialChannel?: string;
  /** Estilo de gancho (vindo da URL ou do Meu Lançamento). */
  initialHookStyle?: HookStyle;
  /** Resultado da última geração (persistido ao trocar de aba). */
  initialResult?: ScriptGenerationResponse | null;
  onScriptGenerated?: (script: ScriptGenerationResponse) => void;
}

function loadSavedScriptState(): {
  scriptRequest: Partial<ScriptGenerationRequest>;
  scriptResult: ScriptGenerationResponse | null;
} | null {
  if (typeof window === 'undefined') return null;
  try {
    const raw = sessionStorage.getItem(SCRIPT_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as {
      scriptRequest?: Record<string, unknown>;
      scriptResult?: { script?: string; metadata?: Record<string, unknown> } | null;
    };
    if (!parsed?.scriptRequest) return null;
    return {
      scriptRequest: parsed.scriptRequest as Partial<ScriptGenerationRequest>,
      scriptResult:
        parsed.scriptResult && typeof parsed.scriptResult.script === 'string'
          ? (parsed.scriptResult as ScriptGenerationResponse)
          : null,
    };
  } catch {
    return null;
  }
}

function saveScriptState(
  scriptRequest: Partial<ScriptGenerationRequest>,
  scriptResult: ScriptGenerationResponse | null
) {
  if (typeof window === 'undefined') return;
  try {
    sessionStorage.setItem(SCRIPT_STORAGE_KEY, JSON.stringify({ scriptRequest, scriptResult }));
  } catch {
    // ignore
  }
}

export function ScriptGenerator({
  configs,
  niche,
  subniche,
  initialTopic,
  initialChannel,
  initialHookStyle,
  initialResult,
  onScriptGenerated,
}: ScriptGeneratorProps) {
  const scriptLocaleOptions = useScriptLocaleOptions();
  const router = useRouter();
  const [selectedConfig, setSelectedConfig] = useState<string>('');
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);
  const [scriptRequest, setScriptRequest] = useState<Partial<ScriptGenerationRequest>>({
    niche: niche || '',
    subniche: subniche || '',
    topic: initialTopic || '',
    reference_video_title: initialTopic || undefined,
    hook_style: initialHookStyle,
    retention_level: 'default',
    duration_minutes: 10,
    style: 'educational',
    language: 'pt-BR',
  });
  const [scriptResult, setScriptResult] = useState<ScriptGenerationResponse | null>(null);
  const [hydrationFromStorage, setHydrationFromStorage] = useState(false);

  const [nichesList, setNichesList] = useState<NicheWithScore[]>([]);
  const [subnichesList, setSubnichesList] = useState<SubnicheWithScore[]>([]);
  const [selectedNicheId, setSelectedNicheId] = useState<string>('');
  const [selectedSubnicheId, setSelectedSubnicheId] = useState<string>('');
  const [loadingNiches, setLoadingNiches] = useState(true);

  const displayResult = scriptResult ?? initialResult ?? null;

  useEffect(() => {
    if (configs.length > 0) {
      setSelectedConfig(configs[0].id);
    }
  }, [configs]);

  useEffect(() => {
    if (initialTopic) {
      setScriptRequest((prev) => ({
        ...prev,
        topic: initialTopic,
        reference_video_title: initialTopic,
      }));
    }
  }, [initialTopic]);

  useEffect(() => {
    if (initialHookStyle) {
      setScriptRequest((prev) => ({ ...prev, hook_style: initialHookStyle }));
    }
  }, [initialHookStyle]);

  useEffect(() => {
    if (hydrationFromStorage || !configs.length) return;
    const saved = loadSavedScriptState();
    if (!saved) {
      setHydrationFromStorage(true);
      return;
    }
    setScriptRequest((prev) => {
      const merged = { ...saved.scriptRequest };
      if (initialTopic) {
        merged.topic = initialTopic;
        merged.reference_video_title = initialTopic;
      }
      if (initialHookStyle) merged.hook_style = initialHookStyle;
      return { ...prev, ...merged };
    });
    if (saved.scriptResult && !initialResult) setScriptResult(saved.scriptResult);
    setHydrationFromStorage(true);
  }, [configs.length, hydrationFromStorage, initialTopic, initialHookStyle, initialResult]);

  useEffect(() => {
    getNiches({ limit: 100 })
      .then((res) => {
        setNichesList(res.niches);
        if (res.niches.length > 0 && !selectedNicheId && (niche || scriptRequest.niche)) {
          const nameToMatch = scriptRequest.niche || niche;
          const match = res.niches.find((n) => n.name === nameToMatch);
          if (match) setSelectedNicheId(String(match.id));
          else {
            setSelectedNicheId(String(res.niches[0].id));
            setScriptRequest((prev) => ({ ...prev, niche: prev.niche || res.niches[0].name }));
          }
        } else if (res.niches.length > 0 && !selectedNicheId) {
          setSelectedNicheId(String(res.niches[0].id));
          setScriptRequest((prev) => ({ ...prev, niche: prev.niche || res.niches[0].name }));
        }
      })
      .catch(() => setNichesList([]))
      .finally(() => setLoadingNiches(false));
  }, []);

  useEffect(() => {
    if (nichesList.length === 0 || selectedNicheId) return;
    const nameToMatch = scriptRequest.niche;
    if (!nameToMatch) return;
    const match = nichesList.find((n) => n.name === nameToMatch);
    if (match) setSelectedNicheId(String(match.id));
  }, [nichesList, scriptRequest.niche, selectedNicheId]);

  useEffect(() => {
    if (!selectedNicheId) {
      setSubnichesList([]);
      setSelectedSubnicheId('');
      setScriptRequest((prev) => ({ ...prev, subniche: '' }));
      return;
    }
    getSubnichesByNicheId(Number(selectedNicheId), { limit: 100 })
      .then((res) => {
        setSubnichesList(res.subniches);
        const subnicheToMatch = scriptRequest.subniche || subniche;
        if (res.subniches.length > 0 && subnicheToMatch) {
          const match = res.subniches.find((s) => s.name === subnicheToMatch);
          if (match) {
            setSelectedSubnicheId(String(match.id));
            setScriptRequest((prev) => ({ ...prev, subniche: match.name }));
          } else {
            setSelectedSubnicheId(String(res.subniches[0].id));
            setScriptRequest((prev) => ({ ...prev, subniche: res.subniches[0].name }));
          }
        } else if (res.subniches.length > 0) {
          setSelectedSubnicheId(String(res.subniches[0].id));
          setScriptRequest((prev) => ({ ...prev, subniche: res.subniches[0].name }));
        } else {
          setSelectedSubnicheId('');
          setScriptRequest((prev) => ({ ...prev, subniche: '' }));
        }
      })
      .catch(() => {
        setSubnichesList([]);
        setSelectedSubnicheId('');
        setScriptRequest((prev) => ({ ...prev, subniche: '' }));
      });
  }, [selectedNicheId]);

  const getSelectedConfig = () => configs.find((c) => c.id === selectedConfig);

  const handleGenerateScript = async () => {
    if (!scriptRequest.niche || !scriptRequest.subniche) {
      setMessage({ type: 'error', text: 'Preencha niche e subniche' });
      return;
    }

    setLoading(true);
    setMessage(null);

    try {
      const config = getSelectedConfig();
      const request: ScriptGenerationRequest = {
        niche: scriptRequest.niche!,
        subniche: scriptRequest.subniche!,
        duration_minutes: scriptRequest.duration_minutes || 10,
        style: scriptRequest.style || 'educational',
        language: scriptRequest.language,
        provider: config?.provider,
        model: config?.model,
        max_words: scriptRequest.max_words,
      };
      if (scriptRequest.topic) {
        request.topic = scriptRequest.topic;
        request.reference_video_title = scriptRequest.topic;
      }
      if (scriptRequest.hook_style) request.hook_style = scriptRequest.hook_style;
      if (scriptRequest.retention_level) request.retention_level = scriptRequest.retention_level;

      const result = await generateVideoScript(request);
      setScriptResult(result);
      saveScriptState(scriptRequest, result);
      setMessage({
        type: 'success',
        text: t('llmGen.scriptGeneratedSuccess', 'Script gerado com sucesso!'),
      });
      onScriptGenerated?.(result);
    } catch (error: any) {
      setMessage({ type: 'error', text: error.message });
    } finally {
      setLoading(false);
    }
  };

  if (configs.length === 0) {
    return (
      <Card>
        <CardContent className="flex flex-col items-center justify-center py-8">
          <FileText className="h-8 w-8 text-muted-foreground mb-3" />
          <h3 className="text-sm font-medium mb-2">
            {t('pages.llm.noConfigTitle', 'Nenhuma configuração LLM')}
          </h3>
          <p className="text-xs text-muted-foreground text-center">
            Configure um provedor LLM para gerar scripts
          </p>
        </CardContent>
      </Card>
    );
  }

  return (
    <>
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <FileText className="h-4 w-4" />
            Gerar Script de Vídeo
          </CardTitle>
          <CardDescription className="text-xs">
            Crie um script detalhado para seu vídeo
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div>
            <Label htmlFor="script-topic" className="text-xs font-medium">
              {t('llmGen.scriptTopicLabel', 'Título / Tópico do vídeo')}
            </Label>
            <Input
              id="script-topic"
              value={scriptRequest.topic ?? ''}
              onChange={(e) =>
                setScriptRequest((prev) => ({
                  ...prev,
                  topic: e.target.value,
                  reference_video_title: e.target.value || undefined,
                }))
              }
              placeholder={t(
                'llmGen.scriptTopicPlaceholder',
                'Ex: Como usar Opentelemetry na prática'
              )}
              className="mt-1 h-9 text-xs"
            />
            {initialChannel && (
              <p className="mt-1 text-xs text-muted-foreground">
                {t('llmGen.scriptTopicChannelHint', 'Contexto: canal')} {initialChannel}
              </p>
            )}
          </div>

          <div>
            <Label className="text-xs font-medium">
              {t('llmGen.hookStyleLabel', 'Estilo de Gancho')}
            </Label>
            <div className="mt-2 flex flex-wrap gap-2">
              {(Object.entries(HOOK_LABELS) as [HookStyle, (typeof HOOK_LABELS)[HookStyle]][]).map(
                ([key, val]) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => setScriptRequest((prev) => ({ ...prev, hook_style: key }))}
                    className={cn(
                      'inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-medium transition-colors',
                      scriptRequest.hook_style === key
                        ? 'border-brand bg-brand/15 text-foreground'
                        : 'border-border bg-surface hover:border-brand/50 hover:bg-muted/50 text-foreground-subtle'
                    )}
                  >
                    <span aria-hidden>{val.emoji}</span>
                    {val.label}
                  </button>
                )
              )}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label htmlFor="script-niche" className="text-xs font-medium">
                Niche
              </Label>
              <Select
                value={selectedNicheId}
                onValueChange={(id) => {
                  setSelectedNicheId(id);
                  const n = nichesList.find((x) => String(x.id) === id);
                  setScriptRequest((prev) => ({ ...prev, niche: n?.name ?? '' }));
                }}
                disabled={loadingNiches}
              >
                <SelectTrigger id="script-niche" className="h-8 text-xs">
                  <SelectValue
                    placeholder={
                      loadingNiches
                        ? t('common.loading', 'Carregando...')
                        : t('llmGen.selectNiche', 'Selecione o nicho')
                    }
                  />
                </SelectTrigger>
                <SelectContent>
                  {nichesList.map((n) => (
                    <SelectItem key={n.id} value={String(n.id)} className="text-xs">
                      {n.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div>
              <Label htmlFor="script-subniche" className="text-xs font-medium">
                Subniche
              </Label>
              <Select
                value={selectedSubnicheId}
                onValueChange={(id) => {
                  setSelectedSubnicheId(id);
                  const s = subnichesList.find((x) => String(x.id) === id);
                  setScriptRequest((prev) => ({ ...prev, subniche: s?.name ?? '' }));
                }}
                disabled={!selectedNicheId || subnichesList.length === 0}
              >
                <SelectTrigger id="script-subniche" className="h-8 text-xs">
                  <SelectValue
                    placeholder={
                      !selectedNicheId
                        ? t('llmGen.selectNicheFirst', 'Selecione o nicho antes')
                        : t('llmGen.selectSubniche', 'Selecione o subnicho')
                    }
                  />
                </SelectTrigger>
                <SelectContent>
                  {subnichesList.map((s) => (
                    <SelectItem key={s.id} value={String(s.id)} className="text-xs">
                      {s.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div>
              <Label htmlFor="script-duration" className="text-xs font-medium">
                {t('llmGen.durationMin', 'Duração (min)')}
              </Label>
              <Input
                id="script-duration"
                type="number"
                value={scriptRequest.duration_minutes || ''}
                onChange={(e) =>
                  setScriptRequest((prev) => ({
                    ...prev,
                    duration_minutes: parseInt(e.target.value),
                  }))
                }
                placeholder="10"
                className="h-8 text-xs"
              />
            </div>
            <div>
              <Label htmlFor="script-language" className="text-xs font-medium">
                Idioma
              </Label>
              <Select
                value={scriptRequest.language || 'pt-BR'}
                onValueChange={(value) =>
                  setScriptRequest((prev) => ({ ...prev, language: value }))
                }
              >
                <SelectTrigger className="h-8 text-xs">
                  <SelectValue placeholder={t('llmGen.language', 'Idioma')} />
                </SelectTrigger>
                <SelectContent>
                  {scriptLocaleOptions.map((o) => (
                    <SelectItem key={o.value} value={o.value} className="text-xs">
                      {o.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div>
              <Label htmlFor="script-max-words" className="text-xs font-medium">
                Limite de Palavras
              </Label>
              <Input
                id="script-max-words"
                type="number"
                value={scriptRequest.max_words || ''}
                onChange={(e) =>
                  setScriptRequest((prev) => ({
                    ...prev,
                    max_words: e.target.value ? parseInt(e.target.value) : undefined,
                  }))
                }
                placeholder="Opcional"
                className="h-8 text-xs"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label htmlFor="script-style" className="text-xs font-medium">
                Estilo
              </Label>
              <Select
                value={scriptRequest.style}
                onValueChange={(value) => setScriptRequest((prev) => ({ ...prev, style: value }))}
              >
                <SelectTrigger className="h-8 text-xs">
                  <SelectValue placeholder={t('llmGen.style', 'Estilo')} />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="educational">
                    {t('llmGen.styleEducational', 'Educacional')}
                  </SelectItem>
                  <SelectItem value="entertainment">
                    {t('llmGen.styleEntertainment', 'Entretenimento')}
                  </SelectItem>
                  <SelectItem value="tutorial">{t('llmGen.styleTutorial', 'Tutorial')}</SelectItem>
                  <SelectItem value="review">{t('llmGen.styleReview', 'Review')}</SelectItem>
                  <SelectItem value="vlog">{t('llmGen.styleVlog', 'Vlog')}</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div>
              <Label htmlFor="llm-config" className="text-xs font-medium">
                {t('llmGen.llmProviderLabel', 'Provedor LLM')}
              </Label>
              <Select value={selectedConfig} onValueChange={setSelectedConfig}>
                <SelectTrigger className="h-8 text-xs">
                  <SelectValue placeholder={t('llmGen.select', 'Selecione')} />
                </SelectTrigger>
                <SelectContent>
                  {configs.map((config) => (
                    <SelectItem key={config.id} value={config.id} className="text-xs">
                      {config.display_name} - {config.model}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="col-span-2">
              <Label htmlFor="retention-level" className="text-xs font-medium">
                {t('llmGen.retentionLevel', 'Nível de retenção')}
              </Label>
              <Select
                value={scriptRequest.retention_level || 'default'}
                onValueChange={(v: 'default' | 'hardcore') =>
                  setScriptRequest((prev) => ({ ...prev, retention_level: v }))
                }
              >
                <SelectTrigger id="retention-level" className="h-8 text-xs">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="default" className="text-xs">
                    {t('llmGen.retentionDefault', 'Padrão (Copywriter de Retenção)')}
                  </SelectItem>
                  <SelectItem value="hardcore" className="text-xs">
                    {t('llmGen.retentionHardcore', 'Hardcore (gancho ultra-curto, zero enrolação)')}
                  </SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>

          <Button onClick={handleGenerateScript} disabled={loading} className="w-full h-8 text-xs">
            {loading ? (
              <>
                <Loader2 className="mr-1 h-3 w-3 animate-spin" />
                Gerando...
              </>
            ) : (
              <>
                <Play className="mr-1 h-3 w-3" />
                Gerar Script
              </>
            )}
          </Button>

          {message && (
            <Alert
              variant={message.type === 'success' ? 'default' : 'destructive'}
              className="py-2"
            >
              <div className="flex items-center gap-2">
                {message.type === 'success' ? (
                  <CheckCircle className="h-3 w-3 text-green-600" />
                ) : (
                  <XCircle className="h-3 w-3" />
                )}
                <AlertDescription className="text-xs">{message.text}</AlertDescription>
              </div>
            </Alert>
          )}

          {displayResult && (
            <div className="space-y-3 border-t border-border pt-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs text-muted-foreground">
                  {t(
                    'llmGen.resultKeptHint',
                    'Resultado mantido ao trocar de aba — gere novamente só se quiser refazer.'
                  )}
                </span>
                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    type="button"
                    variant="default"
                    size="sm"
                    className="h-7 text-xs gap-1"
                    onClick={async () => {
                      const { draft_id } = await createKitDraft({
                        script: displayResult.script,
                        formatted_script:
                          (displayResult as { formatted_script?: string }).formatted_script ??
                          displayResult.script,
                        narration_ready_text:
                          (displayResult as { narration_ready_text?: string })
                            .narration_ready_text ?? displayResult.script,
                        niche: scriptRequest.niche ?? displayResult.metadata?.niche,
                        subniche: scriptRequest.subniche ?? displayResult.metadata?.subniche,
                        language:
                          scriptRequest.language ?? displayResult.metadata?.language ?? 'pt-BR',
                        topic: scriptRequest.topic ?? undefined,
                      });
                      router.push(`/dashboard/kit-viral?draft_id=${draft_id}`);
                    }}
                  >
                    {t('kitViral.openKit', 'Abrir Central do Kit')}
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    className="h-7 text-xs gap-1"
                    onClick={async () => {
                      const text =
                        (displayResult as { narration_ready_text?: string })
                          ?.narration_ready_text || displayResult.script;
                      await navigator.clipboard.writeText(text);
                      setMessage({
                        type: 'success',
                        text: t(
                          'llmGen.copiedNarration',
                          'Texto para narração copiado! Cole no ElevenLabs ou Play.ht.'
                        ),
                      });
                      setTimeout(() => setMessage(null), 2500);
                    }}
                  >
                    <Copy className="h-3 w-3" />
                    {t('llmGen.copyForNarration', 'Copiar para ElevenLabs')}
                  </Button>
                  {displayResult.metadata?.tokens_used != null && (
                    <span className="flex items-center gap-1 text-xs text-muted-foreground">
                      <Clock className="h-3 w-3" />
                      {Number(displayResult.metadata.tokens_used).toLocaleString()} tokens
                    </span>
                  )}
                  {displayResult.metadata?.word_count != null && (
                    <span
                      className={`flex items-center gap-1 text-xs ${
                        displayResult.metadata.exceeded_limit
                          ? 'text-red-500'
                          : 'text-muted-foreground'
                      }`}
                    >
                      <FileText className="h-3 w-3" />
                      {displayResult.metadata.word_count} palavras
                      {displayResult.metadata.word_limit &&
                        ` / ${displayResult.metadata.word_limit}`}
                      {displayResult.metadata.exceeded_limit && ' ⚠️'}
                    </span>
                  )}
                </div>
              </div>
              <div className="bg-muted p-3 rounded-lg max-h-60 overflow-y-auto">
                <pre className="whitespace-pre-wrap text-xs">{displayResult.script}</pre>
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* SEO Extractor Integration - Appears after script generation */}
      {displayResult?.script && (
        <Card className="w-full">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <TrendingUp className="h-5 w-5" />
              SEO Extractor Plus
            </CardTitle>
            <CardDescription>Extraia elementos SEO virais do roteiro gerado</CardDescription>
          </CardHeader>
          <CardContent>
            <SeoExtractor
              compact={true}
              initialContent={displayResult?.script || ''}
              onSeoExtracted={(seoData) => {
                console.log('SEO extracted:', seoData);
              }}
            />
          </CardContent>
        </Card>
      )}
    </>
  );
}
