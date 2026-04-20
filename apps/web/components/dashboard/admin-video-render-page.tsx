'use client';

import { useState, useEffect, useCallback } from 'react';
import { Film, Loader2, CheckCircle, Server, Clapperboard, Eye, EyeOff } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { Input } from '@/components/ui/input';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { toast } from '@/lib/utils/toast';
import {
  getVideoRenderSettings,
  updateVideoRenderSettings,
  type VideoRenderStrategy,
  type VideoRenderSettings,
} from '@/lib/api/admin-video-render';
import {
  getVideoRunpodIntegration,
  updateVideoRunpodIntegration,
  type VideoRunpodIntegration,
  type VideoRunpodIntegrationPatch,
} from '@/lib/api/admin-video-runpod';
import { Switch } from '@/components/ui/switch';
import {
  getStockVideoPipelineInfo,
  updateStockVideoPipelineSettings,
  type StockVideoPipelineSettings,
} from '@/lib/api/admin-stock-video-pipeline';
import { useLocale } from '@/lib/contexts/locale-context';
import { t } from '@/lib/i18n/translate';

const STRATEGY_OPTIONS: { value: VideoRenderStrategy; labelKey: string; fallback: string }[] = [
  {
    value: 'local',
    labelKey: 'adminVideoRender.strategyLocal',
    fallback: 'Local (Celery / CPU)',
  },
  {
    value: 'local_stock',
    labelKey: 'adminVideoRender.strategyLocalStock',
    fallback: 'Local (Celery) + clipes stock (Pexels/Pixabay)',
  },
  {
    value: 'runpod_serverless',
    labelKey: 'adminVideoRender.strategyServerless',
    fallback: 'RunPod Serverless (GPU)',
  },
  {
    value: 'runpod_pod',
    labelKey: 'adminVideoRender.strategyPod',
    fallback: 'RunPod Pod sob demanda',
  },
];

type RpForm = {
  api_public_base_url: string;
  runpod_serverless_endpoint_id: string;
  runpod_pod_template_id: string;
  runpod_rest_base_url: string;
  runpod_serverless_api_base_url: string;
  runpod_pod_render_path: string;
  runpod_pod_http_port: string;
  runpod_pod_poll_interval_seconds: string;
  runpod_pod_startup_timeout_seconds: string;
};

function integrationToForm(i: VideoRunpodIntegration): RpForm {
  return {
    api_public_base_url: i.api_public_base_url,
    runpod_serverless_endpoint_id: i.runpod_serverless_endpoint_id,
    runpod_pod_template_id: i.runpod_pod_template_id,
    runpod_rest_base_url: i.runpod_rest_base_url,
    runpod_serverless_api_base_url: i.runpod_serverless_api_base_url,
    runpod_pod_render_path: i.runpod_pod_render_path,
    runpod_pod_http_port: i.runpod_pod_http_port != null ? String(i.runpod_pod_http_port) : '',
    runpod_pod_poll_interval_seconds:
      i.runpod_pod_poll_interval_seconds != null ? String(i.runpod_pod_poll_interval_seconds) : '',
    runpod_pod_startup_timeout_seconds:
      i.runpod_pod_startup_timeout_seconds != null ? String(i.runpod_pod_startup_timeout_seconds) : '',
  };
}

function formToPatch(f: RpForm): VideoRunpodIntegrationPatch {
  const patch: VideoRunpodIntegrationPatch = {
    api_public_base_url: f.api_public_base_url,
    runpod_serverless_endpoint_id: f.runpod_serverless_endpoint_id,
    runpod_pod_template_id: f.runpod_pod_template_id,
    runpod_rest_base_url: f.runpod_rest_base_url,
    runpod_serverless_api_base_url: f.runpod_serverless_api_base_url,
    runpod_pod_render_path: f.runpod_pod_render_path,
  };
  const pInt = (s: string): number | null => {
    const x = s.trim();
    if (x === '') return null;
    const n = parseInt(x, 10);
    return Number.isFinite(n) ? n : null;
  };
  const pFloat = (s: string): number | null => {
    const x = s.trim();
    if (x === '') return null;
    const n = parseFloat(x);
    return Number.isFinite(n) ? n : null;
  };
  patch.runpod_pod_http_port = pInt(f.runpod_pod_http_port);
  patch.runpod_pod_poll_interval_seconds = pFloat(f.runpod_pod_poll_interval_seconds);
  patch.runpod_pod_startup_timeout_seconds = pInt(f.runpod_pod_startup_timeout_seconds);
  return patch;
}

const emptyRpForm: RpForm = {
  api_public_base_url: '',
  runpod_serverless_endpoint_id: '',
  runpod_pod_template_id: '',
  runpod_rest_base_url: '',
  runpod_serverless_api_base_url: '',
  runpod_pod_render_path: '',
  runpod_pod_http_port: '',
  runpod_pod_poll_interval_seconds: '',
  runpod_pod_startup_timeout_seconds: '',
};

function defaultAiOnlyStockSources(): ('pixabay' | 'vecteezy')[] {
  return ['pixabay', 'vecteezy'];
}

function normalizeAiOnlyStockSources(
  src: ('pixabay' | 'vecteezy')[] | undefined
): ('pixabay' | 'vecteezy')[] {
  const allow = new Set(src ?? []);
  const out = (['pixabay', 'vecteezy'] as const).filter((k) => allow.has(k));
  return out.length ? [...out].sort() : defaultAiOnlyStockSources();
}

export function AdminVideoRenderPage() {
  useLocale();
  const [data, setData] = useState<VideoRenderSettings | null>(null);
  const [draft, setDraft] = useState<VideoRenderStrategy>('local');
  const [embedSubtitlesDraft, setEmbedSubtitlesDraft] = useState(true);
  const [rpForm, setRpForm] = useState<RpForm>(emptyRpForm);
  const [rpRunpodApiKey, setRpRunpodApiKey] = useState('');
  const [rpWebhookSecret, setRpWebhookSecret] = useState('');
  const [rpScriptRunpodApiKey, setRpScriptRunpodApiKey] = useState('');
  const [rpScriptQwenEndpoint, setRpScriptQwenEndpoint] = useState('');
  const [rpScriptGraniteEndpoint, setRpScriptGraniteEndpoint] = useState('');
  const [rpScriptServerlessBase, setRpScriptServerlessBase] = useState('');
  const [showRpApiKey, setShowRpApiKey] = useState(false);
  const [showRpWebhookSecret, setShowRpWebhookSecret] = useState(false);
  const [showRpScriptApiKey, setShowRpScriptApiKey] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [savingRp, setSavingRp] = useState(false);
  const [stockInfo, setStockInfo] = useState<StockVideoPipelineSettings | null>(null);
  const [stockDraft, setStockDraft] = useState({
    pexels_enabled: true,
    pixabay_enabled: true,
    vecteezy_enabled: true,
    stock_broll_ai_only: true,
    ai_only_stock_sources: defaultAiOnlyStockSources(),
    vecteezy_account_id: '',
  });
  const [stockPexelsKey, setStockPexelsKey] = useState('');
  const [stockPixabayKey, setStockPixabayKey] = useState('');
  const [stockVecteezyKey, setStockVecteezyKey] = useState('');
  const [showStockPexelsKey, setShowStockPexelsKey] = useState(false);
  const [showStockPixabayKey, setShowStockPixabayKey] = useState(false);
  const [showStockVecteezyKey, setShowStockVecteezyKey] = useState(false);
  const [savingStock, setSavingStock] = useState(false);

  const loadAll = useCallback(() => {
    return Promise.all([
      getVideoRenderSettings()
        .then((d) => {
          setData(d);
          setDraft(d.video_render_strategy);
          setEmbedSubtitlesDraft(d.embed_subtitles);
        })
        .catch(() => {
          toast.error(t('adminVideoRender.loadError', 'Erro ao carregar configuração'));
          setData(null);
        }),
      getVideoRunpodIntegration()
        .then((r) => {
          setRpForm(integrationToForm(r));
          setRpRunpodApiKey(r.runpod_api_key ?? '');
          setRpWebhookSecret(r.video_runpod_webhook_secret ?? '');
          setRpScriptRunpodApiKey(r.script_runpod_api_key ?? '');
          setRpScriptQwenEndpoint(r.script_qwen_endpoint_id ?? '');
          setRpScriptGraniteEndpoint(r.script_granite_endpoint_id ?? '');
          setRpScriptServerlessBase(r.script_runpod_serverless_api_base_url ?? '');
        })
        .catch(() => {
          toast.error(t('adminVideoRunpod.loadError', 'Erro ao carregar integração RunPod'));
        }),
      getStockVideoPipelineInfo()
        .then((s) => {
          setStockInfo(s);
          setStockDraft({
            pexels_enabled: s.pexels_enabled,
            pixabay_enabled: s.pixabay_enabled,
            vecteezy_enabled: s.vecteezy_enabled,
            stock_broll_ai_only: s.stock_broll_ai_only,
            ai_only_stock_sources: normalizeAiOnlyStockSources(s.ai_only_stock_sources),
            vecteezy_account_id: s.vecteezy_account_id ?? '',
          });
          setStockPexelsKey(s.pexels_api_key ?? '');
          setStockPixabayKey(s.pixabay_api_key ?? '');
          setStockVecteezyKey(s.vecteezy_api_key ?? '');
        })
        .catch(() => {
          toast.error(t('adminStockPipeline.loadError', 'Erro ao carregar status do pipeline stock'));
          setStockInfo(null);
        }),
    ]);
  }, []);

  const reloadStockPipeline = useCallback(() => {
    getStockVideoPipelineInfo()
      .then((s) => {
        setStockInfo(s);
        setStockDraft({
          pexels_enabled: s.pexels_enabled,
          pixabay_enabled: s.pixabay_enabled,
          vecteezy_enabled: s.vecteezy_enabled,
          stock_broll_ai_only: s.stock_broll_ai_only,
          ai_only_stock_sources: normalizeAiOnlyStockSources(s.ai_only_stock_sources),
          vecteezy_account_id: s.vecteezy_account_id ?? '',
        });
        setStockPexelsKey(s.pexels_api_key ?? '');
        setStockPixabayKey(s.pixabay_api_key ?? '');
        setStockVecteezyKey(s.vecteezy_api_key ?? '');
      })
      .catch(() => {
        toast.error(t('adminStockPipeline.loadError', 'Erro ao carregar status do pipeline stock'));
        setStockInfo(null);
      });
  }, []);

  const handleSaveStock = async () => {
    if (!stockInfo) return;
    setSavingStock(true);
    try {
      const patch: Parameters<typeof updateStockVideoPipelineSettings>[0] = {
        pexels_enabled: stockDraft.pexels_enabled,
        pixabay_enabled: stockDraft.pixabay_enabled,
        vecteezy_enabled: stockDraft.vecteezy_enabled,
        stock_broll_ai_only: stockDraft.stock_broll_ai_only,
        ai_only_stock_sources: [...stockDraft.ai_only_stock_sources].sort(),
        vecteezy_account_id: stockDraft.vecteezy_account_id.trim(),
        pexels_api_key: stockPexelsKey.trim(),
        pixabay_api_key: stockPixabayKey.trim(),
        vecteezy_api_key: stockVecteezyKey.trim(),
      };
      const next = await updateStockVideoPipelineSettings(patch);
      setStockInfo(next);
      setStockDraft({
        pexels_enabled: next.pexels_enabled,
        pixabay_enabled: next.pixabay_enabled,
        vecteezy_enabled: next.vecteezy_enabled,
        stock_broll_ai_only: next.stock_broll_ai_only,
        ai_only_stock_sources: normalizeAiOnlyStockSources(next.ai_only_stock_sources),
        vecteezy_account_id: next.vecteezy_account_id ?? '',
      });
      setStockPexelsKey(next.pexels_api_key ?? '');
      setStockPixabayKey(next.pixabay_api_key ?? '');
      setStockVecteezyKey(next.vecteezy_api_key ?? '');
      toast.success(t('adminStockPipeline.saveSuccess', 'Configuração de stock guardada.'));
    } catch (err) {
      toast.error(t('adminStockPipeline.saveError', 'Erro ao guardar'), {
        description: err instanceof Error ? err.message : undefined,
      });
    } finally {
      setSavingStock(false);
    }
  };

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    loadAll().finally(() => {
      if (!cancelled) setLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, [loadAll]);

  const handleSave = async () => {
    setSaving(true);
    try {
      const next = await updateVideoRenderSettings(draft, embedSubtitlesDraft);
      setData(next);
      setDraft(next.video_render_strategy);
      setEmbedSubtitlesDraft(next.embed_subtitles);
      toast.success(t('adminVideoRender.saveSuccess', 'Estratégia salva no banco de dados.'));
    } catch (err) {
      toast.error(t('adminVideoRender.saveError', 'Erro ao salvar'), {
        description: err instanceof Error ? err.message : undefined,
      });
    } finally {
      setSaving(false);
    }
  };

  const handleSaveRunpod = async () => {
    setSavingRp(true);
    try {
      const patch = formToPatch(rpForm);
      patch.runpod_api_key = rpRunpodApiKey.trim();
      patch.video_runpod_webhook_secret = rpWebhookSecret.trim();
      patch.script_runpod_api_key = rpScriptRunpodApiKey.trim();
      patch.script_qwen_endpoint_id = rpScriptQwenEndpoint.trim();
      patch.script_granite_endpoint_id = rpScriptGraniteEndpoint.trim();
      patch.script_runpod_serverless_api_base_url = rpScriptServerlessBase.trim();
      const next = await updateVideoRunpodIntegration(patch);
      setRpForm(integrationToForm(next));
      setRpRunpodApiKey(next.runpod_api_key ?? '');
      setRpWebhookSecret(next.video_runpod_webhook_secret ?? '');
      setRpScriptRunpodApiKey(next.script_runpod_api_key ?? '');
      setRpScriptQwenEndpoint(next.script_qwen_endpoint_id ?? '');
      setRpScriptGraniteEndpoint(next.script_granite_endpoint_id ?? '');
      setRpScriptServerlessBase(next.script_runpod_serverless_api_base_url ?? '');
      toast.success(t('adminVideoRunpod.saveSuccess', 'Integração RunPod salva.'));
    } catch (err) {
      toast.error(t('adminVideoRunpod.saveError', 'Erro ao salvar integração'), {
        description: err instanceof Error ? err.message : undefined,
      });
    } finally {
      setSavingRp(false);
    }
  };

  if (loading) {
    return (
      <div data-slot="admin-video-render-page" className="flex flex-col gap-6">
        <div className="card-neon flex flex-col items-center justify-center rounded-xl border bg-surface-raised py-16">
          <Loader2 className="size-8 animate-spin text-muted-foreground" />
          <p className="mt-3 text-sm text-foreground-subtle">
            {t('adminVideoRender.loading', 'Carregando…')}
          </p>
        </div>
      </div>
    );
  }

  return (
    <div data-slot="admin-video-render-page" className="flex flex-col gap-6">
      <div className="card-neon rounded-xl border bg-surface-raised p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h3 className="text-sm font-semibold text-foreground flex items-center gap-2">
              <Film className="size-4" />
              {t('adminVideoRender.title', 'Renderização de vídeo (JSON → MP4)')}
            </h3>
            <p className="mt-0.5 text-xs text-foreground-subtle max-w-xl">
              {t(
                'adminVideoRender.description',
                'Define onde o pipeline roda: servidor local (MoviePy), RunPod Serverless ou Pod criado por template. O valor é guardado no banco de dados.'
              )}
            </p>
            {data && (
              <div className="mt-2 space-y-1 text-xs text-muted-foreground">
                <p>
                  {data.source === 'database'
                    ? t('adminVideoRender.sourceDatabase', 'Origem: banco de dados (override ativo).')
                    : t(
                        'adminVideoRender.sourceEnvironment',
                        'Origem: variável de ambiente (sem registro no banco).'
                      )}
                </p>
                <p>
                  {data.embed_subtitles_source === 'database'
                    ? t(
                        'adminVideoRender.embedSubtitlesSourceDatabase',
                        'Legendas: valor guardado no banco de dados.'
                      )
                    : t(
                        'adminVideoRender.embedSubtitlesSourceEnvironment',
                        'Legendas: variável de ambiente VIDEO_EMBED_SUBTITLES (sem registro no banco).'
                      )}
                </p>
              </div>
            )}
          </div>
          <div className="flex flex-wrap gap-2">
            <Button onClick={handleSave} disabled={saving} size="sm" className="shrink-0 gap-2">
              {saving ? (
                <>
                  <Loader2 className="size-4 animate-spin" />
                  {t('adminVideoRender.saving', 'Salvando…')}
                </>
              ) : (
                <>
                  <CheckCircle className="size-4" />
                  {t('adminVideoRender.saveButton', 'Salvar no banco')}
                </>
              )}
            </Button>
          </div>
        </div>

        <div className="mt-6 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-muted/20 px-4 py-3">
            <Label className="text-sm font-medium text-foreground min-w-0">
              {t('adminVideoRender.strategyLabel', 'Estratégia')}
            </Label>
            <Select value={draft} onValueChange={(v) => setDraft(v as VideoRenderStrategy)}>
              <SelectTrigger className="w-[280px] max-w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {STRATEGY_OPTIONS.map((opt) => (
                  <SelectItem key={opt.value} value={opt.value}>
                    {t(opt.labelKey, opt.fallback)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-muted/20 px-4 py-3">
            <div className="min-w-0 pr-2">
              <Label className="text-sm font-medium text-foreground">
                {t('adminVideoRender.embedSubtitlesLabel', 'Incluir legendas no vídeo final')}
              </Label>
              <p className="mt-1 text-xs text-foreground-subtle max-w-xl">
                {t(
                  'adminVideoRender.embedSubtitlesHint',
                  'Desligar evita Whisper e heurística de roteiro: MP4 sem legendas queimadas e geração mais rápida. O áudio da narração mantém-se.'
                )}
              </p>
            </div>
            <Switch checked={embedSubtitlesDraft} onCheckedChange={setEmbedSubtitlesDraft} />
          </div>
          <p className="text-xs text-foreground-subtle px-1">
            {t(
              'adminVideoRender.hintRunpod',
              'Para RunPod, configure URL pública, chaves e endpoints no bloco abaixo.'
            )}
          </p>
        </div>
      </div>

      <div className="card-neon rounded-xl border bg-surface-raised p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h3 className="text-sm font-semibold text-foreground flex items-center gap-2">
              <Clapperboard className="size-4" />
              {t('adminStockPipeline.title', 'Pipeline de stock (clipes de vídeo + narração)')}
            </h3>
            <p className="mt-0.5 text-xs text-foreground-subtle max-w-2xl">
              {t(
                'adminStockPipeline.description',
                'Módulo em services/stock_video: baixa B-roll (Pexels/Pixabay), monta MP4 com FFmpeg e áudio. Execução hoje é por CLI/worker no servidor, não pelo botão do Kit Viral.'
              )}
            </p>
          </div>
          {stockInfo ? null : (
            <Button type="button" variant="outline" size="sm" onClick={reloadStockPipeline}>
              {t('adminStockPipeline.retry', 'Tentar de novo')}
            </Button>
          )}
        </div>
        {stockInfo ? (
          <div className="mt-6 space-y-4">
            <div className="rounded-lg border border-border bg-muted/10 p-4 space-y-4">
              <div>
                <p className="text-xs font-medium text-foreground">
                  {t('adminStockPipeline.formTitle', 'Fontes e chaves (gravadas no servidor)')}
                </p>
                <p className="mt-1 text-xs text-foreground-subtle">
                  {t(
                    'adminStockPipeline.formHint',
                    'Edite e guarde as chaves e opções abaixo. Desligue uma fonte para não a usar. Campo de chave vazio ao guardar remove a chave do banco para essa fonte.'
                  )}
                </p>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2">
                <Label className="text-xs text-foreground">{t('adminStockPipeline.enablePexels', 'Usar Pexels')}</Label>
                <Switch
                  checked={stockDraft.pexels_enabled}
                  onCheckedChange={(v) => setStockDraft((d) => ({ ...d, pexels_enabled: v }))}
                />
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <Label className="text-xs text-foreground">{t('adminStockPipeline.enablePixabay', 'Usar Pixabay')}</Label>
                <Switch
                  checked={stockDraft.pixabay_enabled}
                  onCheckedChange={(v) => setStockDraft((d) => ({ ...d, pixabay_enabled: v }))}
                />
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <Label className="text-xs text-foreground">{t('adminStockPipeline.enableVecteezy', 'Usar Vecteezy')}</Label>
                <Switch
                  checked={stockDraft.vecteezy_enabled}
                  onCheckedChange={(v) => setStockDraft((d) => ({ ...d, vecteezy_enabled: v }))}
                />
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <Label className="text-xs text-foreground">
                  {t(
                    'adminStockPipeline.aiOnlyLabel',
                    'Só vídeo gerado por IA (filtro IA em Pixabay / Vecteezy; Pexels sem filtro de IA)'
                  )}
                </Label>
                <Switch
                  checked={stockDraft.stock_broll_ai_only}
                  onCheckedChange={(v) => setStockDraft((d) => ({ ...d, stock_broll_ai_only: v }))}
                />
              </div>

              {stockDraft.stock_broll_ai_only ? (
                <div className="space-y-2 rounded-md border border-border/60 bg-muted/5 p-3">
                  <p className="text-xs text-foreground-subtle">
                    {t(
                      'adminStockPipeline.aiOnlySourcesHint',
                      'Com esta opção ligada, escolha quais destas fontes entram na pesquisa com filtro de vídeo IA:'
                    )}
                  </p>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <Label className="text-xs text-foreground">
                      {t('adminStockPipeline.aiOnlyPixabay', 'Pixabay (content_type=ai)')}
                    </Label>
                    <Switch
                      checked={stockDraft.ai_only_stock_sources.includes('pixabay')}
                      disabled={
                        stockDraft.ai_only_stock_sources.length === 1 &&
                        stockDraft.ai_only_stock_sources.includes('pixabay')
                      }
                      onCheckedChange={(on) =>
                        setStockDraft((d) => {
                          const set = new Set(d.ai_only_stock_sources);
                          if (on) set.add('pixabay');
                          else set.delete('pixabay');
                          let next = [...set].sort() as ('pixabay' | 'vecteezy')[];
                          if (next.length === 0) next = defaultAiOnlyStockSources();
                          return { ...d, ai_only_stock_sources: next };
                        })
                      }
                    />
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <Label className="text-xs text-foreground">
                      {t('adminStockPipeline.aiOnlyVecteezy', 'Vecteezy (ai_generated)')}
                    </Label>
                    <Switch
                      checked={stockDraft.ai_only_stock_sources.includes('vecteezy')}
                      disabled={
                        stockDraft.ai_only_stock_sources.length === 1 &&
                        stockDraft.ai_only_stock_sources.includes('vecteezy')
                      }
                      onCheckedChange={(on) =>
                        setStockDraft((d) => {
                          const set = new Set(d.ai_only_stock_sources);
                          if (on) set.add('vecteezy');
                          else set.delete('vecteezy');
                          let next = [...set].sort() as ('pixabay' | 'vecteezy')[];
                          if (next.length === 0) next = defaultAiOnlyStockSources();
                          return { ...d, ai_only_stock_sources: next };
                        })
                      }
                    />
                  </div>
                </div>
              ) : null}

              <div className="space-y-1.5">
                <Label className="text-xs">{t('adminStockPipeline.pexelsKey', 'Chave Pexels')}</Label>
                <div className="relative">
                  <Input
                    type={showStockPexelsKey ? 'text' : 'password'}
                    autoComplete="off"
                    placeholder={t('adminStockPipeline.keyPlaceholder', 'Chave da API')}
                    value={stockPexelsKey}
                    onChange={(e) => setStockPexelsKey(e.target.value)}
                    className="font-mono text-xs pr-10"
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="absolute right-0.5 top-1/2 h-8 w-8 -translate-y-1/2 text-foreground-subtle hover:text-foreground"
                    onClick={() => setShowStockPexelsKey((v) => !v)}
                    aria-pressed={showStockPexelsKey}
                    aria-label={
                      showStockPexelsKey
                        ? t('adminStockPipeline.hideKey', 'Ocultar chave')
                        : t('adminStockPipeline.showKey', 'Mostrar chave')
                    }
                  >
                    {showStockPexelsKey ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                  </Button>
                </div>
              </div>

              <div className="space-y-1.5">
                <Label className="text-xs">{t('adminStockPipeline.pixabayKey', 'Chave Pixabay')}</Label>
                <div className="relative">
                  <Input
                    type={showStockPixabayKey ? 'text' : 'password'}
                    autoComplete="off"
                    placeholder={t('adminStockPipeline.keyPlaceholder', 'Chave da API')}
                    value={stockPixabayKey}
                    onChange={(e) => setStockPixabayKey(e.target.value)}
                    className="font-mono text-xs pr-10"
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="absolute right-0.5 top-1/2 h-8 w-8 -translate-y-1/2 text-foreground-subtle hover:text-foreground"
                    onClick={() => setShowStockPixabayKey((v) => !v)}
                    aria-pressed={showStockPixabayKey}
                    aria-label={
                      showStockPixabayKey
                        ? t('adminStockPipeline.hideKey', 'Ocultar chave')
                        : t('adminStockPipeline.showKey', 'Mostrar chave')
                    }
                  >
                    {showStockPixabayKey ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                  </Button>
                </div>
              </div>

              <div className="space-y-1.5">
                <Label className="text-xs">{t('adminStockPipeline.vecteezyAccountId', 'ID da conta Vecteezy')}</Label>
                <Input
                  type="text"
                  inputMode="numeric"
                  placeholder="12345"
                  value={stockDraft.vecteezy_account_id}
                  onChange={(e) =>
                    setStockDraft((d) => ({ ...d, vecteezy_account_id: e.target.value }))
                  }
                  className="font-mono text-xs"
                />
              </div>

              <div className="space-y-1.5">
                <Label className="text-xs">{t('adminStockPipeline.vecteezyKey', 'Chave API Vecteezy (Bearer)')}</Label>
                <div className="relative">
                  <Input
                    type={showStockVecteezyKey ? 'text' : 'password'}
                    autoComplete="off"
                    placeholder={t('adminStockPipeline.keyPlaceholder', 'Chave da API')}
                    value={stockVecteezyKey}
                    onChange={(e) => setStockVecteezyKey(e.target.value)}
                    className="font-mono text-xs pr-10"
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="absolute right-0.5 top-1/2 h-8 w-8 -translate-y-1/2 text-foreground-subtle hover:text-foreground"
                    onClick={() => setShowStockVecteezyKey((v) => !v)}
                    aria-pressed={showStockVecteezyKey}
                    aria-label={
                      showStockVecteezyKey
                        ? t('adminStockPipeline.hideKey', 'Ocultar chave')
                        : t('adminStockPipeline.showKey', 'Mostrar chave')
                    }
                  >
                    {showStockVecteezyKey ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                  </Button>
                </div>
              </div>

              <div className="flex flex-wrap gap-2 pt-2">
                <Button type="button" size="sm" disabled={savingStock} onClick={() => void handleSaveStock()}>
                  {savingStock ? (
                    <>
                      <Loader2 className="mr-2 size-4 animate-spin" />
                      {t('adminStockPipeline.saving', 'A guardar…')}
                    </>
                  ) : (
                    t('adminStockPipeline.save', 'Guardar configuração')
                  )}
                </Button>
              </div>
            </div>

            <div className="flex flex-wrap gap-3 text-xs">
              <span className="rounded-md border border-border bg-muted/20 px-3 py-1.5">
                <span className="text-foreground-subtle">{t('adminStockPipeline.pexels', 'Pexels API')}: </span>
                <span className={stockInfo.pexels_configured ? 'text-emerald-600 dark:text-emerald-400' : 'text-amber-600 dark:text-amber-400'}>
                  {stockInfo.pexels_configured
                    ? t('adminStockPipeline.configured', 'configurada')
                    : t('adminStockPipeline.notConfigured', 'não configurada')}
                </span>
              </span>
              <span className="rounded-md border border-border bg-muted/20 px-3 py-1.5">
                <span className="text-foreground-subtle">{t('adminStockPipeline.pixabay', 'Pixabay API')}: </span>
                <span className={stockInfo.pixabay_configured ? 'text-emerald-600 dark:text-emerald-400' : 'text-amber-600 dark:text-amber-400'}>
                  {stockInfo.pixabay_configured
                    ? t('adminStockPipeline.configured', 'configurada')
                    : t('adminStockPipeline.notConfigured', 'não configurada')}
                </span>
              </span>
              <span className="rounded-md border border-border bg-muted/20 px-3 py-1.5">
                <span className="text-foreground-subtle">{t('adminStockPipeline.vecteezy', 'Vecteezy API')}: </span>
                <span className={stockInfo.vecteezy_configured ? 'text-emerald-600 dark:text-emerald-400' : 'text-amber-600 dark:text-amber-400'}>
                  {stockInfo.vecteezy_configured
                    ? t('adminStockPipeline.configured', 'configurada')
                    : t('adminStockPipeline.notConfigured', 'não configurada')}
                </span>
              </span>
            </div>
            <dl className="grid gap-2 text-xs sm:grid-cols-2">
              <div>
                <dt className="text-foreground-subtle">{t('adminStockPipeline.docPath', 'Documentação (repositório)')}</dt>
                <dd>
                  <code className="mt-0.5 block rounded bg-muted/40 px-2 py-1 font-mono text-[11px]">
                    {stockInfo.documentation_repo_path}
                  </code>
                </dd>
              </div>
              <div>
                <dt className="text-foreground-subtle">{t('adminStockPipeline.worker', 'Worker')}</dt>
                <dd>
                  <code className="mt-0.5 block rounded bg-muted/40 px-2 py-1 font-mono text-[11px]">
                    {stockInfo.worker_script}
                  </code>
                </dd>
              </div>
              <div className="sm:col-span-2">
                <dt className="text-foreground-subtle">{t('adminStockPipeline.compose', 'Serviço Docker Compose')}</dt>
                <dd>
                  <code className="mt-0.5 block rounded bg-muted/40 px-2 py-1 font-mono text-[11px]">
                    {stockInfo.docker_compose_service}
                  </code>
                </dd>
              </div>
            </dl>
            <div className="rounded-lg border border-border bg-muted/15 p-3">
              <p className="text-xs font-medium text-foreground">{t('adminStockPipeline.kitNoteLabel', 'Kit Viral')}</p>
              <p className="mt-1 text-xs text-foreground-subtle">{stockInfo.kit_viral_note}</p>
            </div>
            <div>
              <p className="text-xs font-medium text-foreground">{t('adminStockPipeline.commandsTitle', 'Comandos (no servidor)')}</p>
              <pre className="mt-2 overflow-x-auto rounded-md border border-border bg-muted/30 p-3 font-mono text-[11px] leading-relaxed text-foreground">
                {`python ${stockInfo.worker_script} test-apis\npython ${stockInfo.worker_script} process <task.json>`}
              </pre>
              <p className="mt-2 text-xs text-foreground-subtle">
                {t(
                  'adminStockPipeline.scriptHint',
                  'Roteiro: JSON com segments[].text e duration; ver docs/STOCK_VIDEO_PIPELINE.md.'
                )}
              </p>
            </div>
          </div>
        ) : (
          <p className="mt-4 text-xs text-muted-foreground">
            {t('adminStockPipeline.loadError', 'Erro ao carregar status do pipeline stock')}
          </p>
        )}
      </div>

      <div className="card-neon rounded-xl border bg-surface-raised p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h3 className="text-sm font-semibold text-foreground flex items-center gap-2">
              <Server className="size-4" />
              {t('adminVideoRunpod.title', 'Integração RunPod e webhook')}
            </h3>
            <p className="mt-0.5 text-xs text-foreground-subtle max-w-2xl">
              {t(
                'adminVideoRunpod.description',
                'Valores gravados no banco; campo vazio ao guardar remove esse valor do banco. A URL pública é a base que o RunPod usa para chamar /api/webhooks/runpod-video (sem barra final).'
              )}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button type="button" size="sm" className="gap-2" onClick={handleSaveRunpod} disabled={savingRp}>
              {savingRp ? <Loader2 className="size-4 animate-spin" /> : <CheckCircle className="size-4" />}
              {t('adminVideoRunpod.saveButton', 'Salvar integração')}
            </Button>
          </div>
        </div>

        <div className="mt-6 grid gap-4 sm:grid-cols-2">
          <div className="space-y-2 sm:col-span-2">
            <Label htmlFor="api_public_base_url">{t('adminVideoRunpod.apiPublicUrl', 'URL pública da API (webhook)')}</Label>
            <Input
              id="api_public_base_url"
              placeholder="https://api.seudominio.com"
              value={rpForm.api_public_base_url}
              onChange={(e) => setRpForm((f) => ({ ...f, api_public_base_url: e.target.value }))}
              autoComplete="off"
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="runpod_ep">{t('adminVideoRunpod.serverlessEndpoint', 'Endpoint Serverless (ID)')}</Label>
            <Input
              id="runpod_ep"
              value={rpForm.runpod_serverless_endpoint_id}
              onChange={(e) => setRpForm((f) => ({ ...f, runpod_serverless_endpoint_id: e.target.value }))}
              autoComplete="off"
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="runpod_tpl">{t('adminVideoRunpod.podTemplate', 'Template ID (Pod)')}</Label>
            <Input
              id="runpod_tpl"
              value={rpForm.runpod_pod_template_id}
              onChange={(e) => setRpForm((f) => ({ ...f, runpod_pod_template_id: e.target.value }))}
              autoComplete="off"
            />
          </div>
          <div className="space-y-2 sm:col-span-2">
            <Label htmlFor="runpod_rest">{t('adminVideoRunpod.restBase', 'REST RunPod (opcional)')}</Label>
            <Input
              id="runpod_rest"
              placeholder="https://rest.runpod.io/v1"
              value={rpForm.runpod_rest_base_url}
              onChange={(e) => setRpForm((f) => ({ ...f, runpod_rest_base_url: e.target.value }))}
              autoComplete="off"
            />
          </div>
          <div className="space-y-2 sm:col-span-2">
            <Label htmlFor="runpod_sv">{t('adminVideoRunpod.serverlessBase', 'Base Serverless API (opcional)')}</Label>
            <Input
              id="runpod_sv"
              placeholder="https://api.runpod.ai/v2"
              value={rpForm.runpod_serverless_api_base_url}
              onChange={(e) => setRpForm((f) => ({ ...f, runpod_serverless_api_base_url: e.target.value }))}
              autoComplete="off"
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="runpod_path">{t('adminVideoRunpod.renderPath', 'Caminho HTTP no Pod')}</Label>
            <Input
              id="runpod_path"
              placeholder="/render"
              value={rpForm.runpod_pod_render_path}
              onChange={(e) => setRpForm((f) => ({ ...f, runpod_pod_render_path: e.target.value }))}
              autoComplete="off"
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="runpod_port">{t('adminVideoRunpod.httpPort', 'Porta HTTP no Pod')}</Label>
            <Input
              id="runpod_port"
              placeholder="8000"
              value={rpForm.runpod_pod_http_port}
              onChange={(e) => setRpForm((f) => ({ ...f, runpod_pod_http_port: e.target.value }))}
              inputMode="numeric"
              autoComplete="off"
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="runpod_poll">{t('adminVideoRunpod.pollSec', 'Intervalo poll (s)')}</Label>
            <Input
              id="runpod_poll"
              placeholder="3"
              value={rpForm.runpod_pod_poll_interval_seconds}
              onChange={(e) => setRpForm((f) => ({ ...f, runpod_pod_poll_interval_seconds: e.target.value }))}
              inputMode="decimal"
              autoComplete="off"
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="runpod_boot">{t('adminVideoRunpod.bootTimeout', 'Timeout subida Pod (s)')}</Label>
            <Input
              id="runpod_boot"
              placeholder="600"
              value={rpForm.runpod_pod_startup_timeout_seconds}
              onChange={(e) => setRpForm((f) => ({ ...f, runpod_pod_startup_timeout_seconds: e.target.value }))}
              inputMode="numeric"
              autoComplete="off"
            />
          </div>
        </div>

        <div className="mt-6 space-y-3 rounded-lg border border-border bg-muted/10 p-4">
          <p className="text-xs font-medium text-foreground">
            {t('adminVideoRunpod.scriptLlmTitle', 'Refinaria de roteiro (LLM Qwen + Granite)')}
          </p>
          <p className="text-[11px] text-foreground-subtle max-w-3xl">
            {t(
              'adminVideoRunpod.scriptLlmDescription',
              'Chaves e endpoints usados na geração de roteiros (RunPod da plataforma). Pro e Enterprise podem escolher esta opção no Meu Lançamento. Se a chave dedicada estiver vazia, usa a RUNPOD_API_KEY do bloco de vídeo acima.'
            )}
          </p>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-2 sm:col-span-2">
              <Label htmlFor="script_runpod_key">
                {t('adminVideoRunpod.scriptApiKey', 'Chave RunPod (só roteiro, opcional)')}
              </Label>
              <div className="relative">
                <Input
                  id="script_runpod_key"
                  type={showRpScriptApiKey ? 'text' : 'password'}
                  placeholder={t('adminVideoRunpod.scriptApiKeyPlaceholder', 'Deixe vazio para reutilizar RUNPOD_API_KEY')}
                  value={rpScriptRunpodApiKey}
                  onChange={(e) => setRpScriptRunpodApiKey(e.target.value)}
                  autoComplete="new-password"
                  className="pr-10 font-mono text-xs"
                />
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  className="absolute right-0.5 top-1/2 h-8 w-8 -translate-y-1/2 text-foreground-subtle hover:text-foreground"
                  onClick={() => setShowRpScriptApiKey((v) => !v)}
                  aria-pressed={showRpScriptApiKey}
                  aria-label={
                    showRpScriptApiKey
                      ? t('adminStockPipeline.hideKey', 'Ocultar chave')
                      : t('adminStockPipeline.showKey', 'Mostrar chave')
                  }
                >
                  {showRpScriptApiKey ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                </Button>
              </div>
            </div>
            <div className="space-y-2">
              <Label htmlFor="script_qwen">{t('adminVideoRunpod.scriptQwenEndpoint', 'Endpoint ID Qwen')}</Label>
              <Input
                id="script_qwen"
                placeholder="qwen3-32b-awq"
                value={rpScriptQwenEndpoint}
                onChange={(e) => setRpScriptQwenEndpoint(e.target.value)}
                autoComplete="off"
                className="font-mono text-xs"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="script_granite">
                {t('adminVideoRunpod.scriptGraniteEndpoint', 'Endpoint ID Granite')}
              </Label>
              <Input
                id="script_granite"
                placeholder="granite-4-0-h-small"
                value={rpScriptGraniteEndpoint}
                onChange={(e) => setRpScriptGraniteEndpoint(e.target.value)}
                autoComplete="off"
                className="font-mono text-xs"
              />
            </div>
            <div className="space-y-2 sm:col-span-2">
              <Label htmlFor="script_sv_base">
                {t('adminVideoRunpod.scriptServerlessBase', 'Base Serverless API (opcional)')}
              </Label>
              <Input
                id="script_sv_base"
                placeholder="https://api.runpod.ai/v2"
                value={rpScriptServerlessBase}
                onChange={(e) => setRpScriptServerlessBase(e.target.value)}
                autoComplete="off"
                className="font-mono text-xs"
              />
            </div>
          </div>
        </div>

        <div className="mt-6 space-y-4 rounded-lg border border-border bg-muted/15 p-4">
          <p className="text-xs font-medium text-foreground">{t('adminVideoRunpod.secretsTitle', 'Segredos')}</p>
          <div className="space-y-2">
            <Label htmlFor="runpod_key">{t('adminVideoRunpod.apiKey', 'RUNPOD_API_KEY')}</Label>
            <div className="relative">
              <Input
                id="runpod_key"
                type={showRpApiKey ? 'text' : 'password'}
                placeholder={t('adminVideoRunpod.apiKeyPlaceholder', 'Chave da API')}
                value={rpRunpodApiKey}
                onChange={(e) => setRpRunpodApiKey(e.target.value)}
                autoComplete="new-password"
                className="pr-10 font-mono text-xs"
              />
              <Button
                type="button"
                variant="ghost"
                size="icon"
                className="absolute right-0.5 top-1/2 h-8 w-8 -translate-y-1/2 text-foreground-subtle hover:text-foreground"
                onClick={() => setShowRpApiKey((v) => !v)}
                aria-pressed={showRpApiKey}
                aria-label={
                  showRpApiKey
                    ? t('adminStockPipeline.hideKey', 'Ocultar chave')
                    : t('adminStockPipeline.showKey', 'Mostrar chave')
                }
              >
                {showRpApiKey ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
              </Button>
            </div>
          </div>
          <div className="space-y-2">
            <Label htmlFor="wh_sec">{t('adminVideoRunpod.webhookSecret', 'Segredo do webhook')}</Label>
            <div className="relative">
              <Input
                id="wh_sec"
                type={showRpWebhookSecret ? 'text' : 'password'}
                placeholder={t('adminVideoRunpod.secretPlaceholder', 'Token do webhook')}
                value={rpWebhookSecret}
                onChange={(e) => setRpWebhookSecret(e.target.value)}
                autoComplete="new-password"
                className="pr-10 font-mono text-xs"
              />
              <Button
                type="button"
                variant="ghost"
                size="icon"
                className="absolute right-0.5 top-1/2 h-8 w-8 -translate-y-1/2 text-foreground-subtle hover:text-foreground"
                onClick={() => setShowRpWebhookSecret((v) => !v)}
                aria-pressed={showRpWebhookSecret}
                aria-label={
                  showRpWebhookSecret
                    ? t('adminStockPipeline.hideKey', 'Ocultar chave')
                    : t('adminStockPipeline.showKey', 'Mostrar chave')
                }
              >
                {showRpWebhookSecret ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
              </Button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
