'use client';

import { useState, useEffect, useCallback } from 'react';
import { Film, Loader2, CheckCircle, RotateCcw, Server, Clapperboard } from 'lucide-react';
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
  clearVideoRenderSettingsOverride,
  type VideoRenderStrategy,
  type VideoRenderSettings,
} from '@/lib/api/admin-video-render';
import {
  getVideoRunpodIntegration,
  updateVideoRunpodIntegration,
  clearVideoRunpodIntegration,
  type VideoRunpodIntegration,
  type VideoRunpodIntegrationPatch,
} from '@/lib/api/admin-video-runpod';
import {
  getStockVideoPipelineInfo,
  type StockVideoPipelineInfo,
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
    fallback: 'Local (Celery) + clipes stock (Pexels/Pixabay/Freepik)',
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

export function AdminVideoRenderPage() {
  useLocale();
  const [data, setData] = useState<VideoRenderSettings | null>(null);
  const [draft, setDraft] = useState<VideoRenderStrategy>('local');
  const [rpMeta, setRpMeta] = useState<VideoRunpodIntegration | null>(null);
  const [rpForm, setRpForm] = useState<RpForm>(emptyRpForm);
  const [newApiKey, setNewApiKey] = useState('');
  const [newWebhookSecret, setNewWebhookSecret] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [clearing, setClearing] = useState(false);
  const [savingRp, setSavingRp] = useState(false);
  const [clearingRp, setClearingRp] = useState(false);
  const [stockInfo, setStockInfo] = useState<StockVideoPipelineInfo | null>(null);

  const loadAll = useCallback(() => {
    return Promise.all([
      getVideoRenderSettings()
        .then((d) => {
          setData(d);
          setDraft(d.video_render_strategy);
        })
        .catch(() => {
          toast.error(t('adminVideoRender.loadError', 'Erro ao carregar configuração'));
          setData(null);
        }),
      getVideoRunpodIntegration()
        .then((r) => {
          setRpMeta(r);
          setRpForm(integrationToForm(r));
        })
        .catch(() => {
          toast.error(t('adminVideoRunpod.loadError', 'Erro ao carregar integração RunPod'));
          setRpMeta(null);
        }),
      getStockVideoPipelineInfo()
        .then((s) => setStockInfo(s))
        .catch(() => {
          toast.error(t('adminStockPipeline.loadError', 'Erro ao carregar status do pipeline stock'));
          setStockInfo(null);
        }),
    ]);
  }, []);

  const reloadStockPipeline = useCallback(() => {
    getStockVideoPipelineInfo()
      .then((s) => setStockInfo(s))
      .catch(() => {
        toast.error(t('adminStockPipeline.loadError', 'Erro ao carregar status do pipeline stock'));
        setStockInfo(null);
      });
  }, []);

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
      const next = await updateVideoRenderSettings(draft);
      setData(next);
      setDraft(next.video_render_strategy);
      toast.success(t('adminVideoRender.saveSuccess', 'Estratégia salva no banco de dados.'));
    } catch (err) {
      toast.error(t('adminVideoRender.saveError', 'Erro ao salvar'), {
        description: err instanceof Error ? err.message : undefined,
      });
    } finally {
      setSaving(false);
    }
  };

  const handleClearOverride = async () => {
    setClearing(true);
    try {
      const next = await clearVideoRenderSettingsOverride();
      setData(next);
      setDraft(next.video_render_strategy);
      toast.success(
        t(
          'adminVideoRender.clearSuccess',
          'Override removido. Passa a valer apenas VIDEO_RENDER_STRATEGY do servidor.'
        )
      );
    } catch (err) {
      toast.error(t('adminVideoRender.clearError', 'Erro ao remover override'), {
        description: err instanceof Error ? err.message : undefined,
      });
    } finally {
      setClearing(false);
    }
  };

  const handleSaveRunpod = async () => {
    setSavingRp(true);
    try {
      const patch = formToPatch(rpForm);
      if (newApiKey.trim()) patch.runpod_api_key = newApiKey.trim();
      if (newWebhookSecret.trim()) patch.video_runpod_webhook_secret = newWebhookSecret.trim();
      const next = await updateVideoRunpodIntegration(patch);
      setRpMeta(next);
      setRpForm(integrationToForm(next));
      setNewApiKey('');
      setNewWebhookSecret('');
      toast.success(t('adminVideoRunpod.saveSuccess', 'Integração RunPod salva.'));
    } catch (err) {
      toast.error(t('adminVideoRunpod.saveError', 'Erro ao salvar integração'), {
        description: err instanceof Error ? err.message : undefined,
      });
    } finally {
      setSavingRp(false);
    }
  };

  const handleClearRunpodKey = async (field: 'runpod_api_key' | 'video_runpod_webhook_secret') => {
    setSavingRp(true);
    try {
      const next = await updateVideoRunpodIntegration({ [field]: '' });
      setRpMeta(next);
      setRpForm(integrationToForm(next));
      toast.success(t('adminVideoRunpod.secretCleared', 'Segredo removido do banco (volta ao .env).'));
    } catch (err) {
      toast.error(t('adminVideoRunpod.saveError', 'Erro ao salvar integração'), {
        description: err instanceof Error ? err.message : undefined,
      });
    } finally {
      setSavingRp(false);
    }
  };

  const handleClearAllRunpod = async () => {
    setClearingRp(true);
    try {
      const next = await clearVideoRunpodIntegration();
      setRpMeta(next);
      setRpForm(emptyRpForm);
      setNewApiKey('');
      setNewWebhookSecret('');
      toast.success(t('adminVideoRunpod.clearAllSuccess', 'Integração RunPod apagada do banco.'));
    } catch (err) {
      toast.error(t('adminVideoRunpod.clearAllError', 'Erro ao limpar integração'), {
        description: err instanceof Error ? err.message : undefined,
      });
    } finally {
      setClearingRp(false);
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
                'Define onde o pipeline roda: servidor local (MoviePy), RunPod Serverless ou Pod criado por template. O valor salvo aqui sobrescreve VIDEO_RENDER_STRATEGY do .env até você remover o override.'
              )}
            </p>
            {data && (
              <p className="mt-2 text-xs text-muted-foreground">
                {data.source === 'database'
                  ? t('adminVideoRender.sourceDatabase', 'Origem: banco de dados (override ativo).')
                  : t(
                      'adminVideoRender.sourceEnvironment',
                      'Origem: variável de ambiente (sem registro no banco).'
                    )}
              </p>
            )}
          </div>
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={handleClearOverride}
              disabled={clearing || saving || data?.source !== 'database'}
              className="gap-2"
            >
              {clearing ? (
                <Loader2 className="size-4 animate-spin" />
              ) : (
                <RotateCcw className="size-4" />
              )}
              {t('adminVideoRender.clearButton', 'Usar só .env')}
            </Button>
            <Button onClick={handleSave} disabled={saving || clearing} size="sm" className="shrink-0 gap-2">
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
          <p className="text-xs text-foreground-subtle px-1">
            {t(
              'adminVideoRender.hintRunpod',
              'Para RunPod, configure URL pública, chaves e endpoints no bloco abaixo ou no .env da API.'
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
                <span className="text-foreground-subtle">{t('adminStockPipeline.freepik', 'Freepik API')}: </span>
                <span className={stockInfo.freepik_configured ? 'text-emerald-600 dark:text-emerald-400' : 'text-amber-600 dark:text-amber-400'}>
                  {stockInfo.freepik_configured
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
                'Valores preenchidos aqui são gravados no banco e sobrescrevem o .env. Deixe vazio para herdar variáveis de ambiente. A URL pública é a base que o RunPod usa para chamar /api/webhooks/runpod-video (sem barra final).'
              )}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={handleClearAllRunpod}
              disabled={clearingRp || savingRp}
            >
              {clearingRp ? <Loader2 className="size-4 animate-spin" /> : null}
              {t('adminVideoRunpod.clearAll', 'Apagar tudo do banco')}
            </Button>
            <Button type="button" size="sm" className="gap-2" onClick={handleSaveRunpod} disabled={savingRp || clearingRp}>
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

        <div className="mt-6 space-y-4 rounded-lg border border-border bg-muted/15 p-4">
          <p className="text-xs font-medium text-foreground">{t('adminVideoRunpod.secretsTitle', 'Segredos')}</p>
          <div className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <Label htmlFor="runpod_key">{t('adminVideoRunpod.apiKey', 'RUNPOD_API_KEY')}</Label>
              {rpMeta?.runpod_api_key_configured ? (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  className="h-8 text-xs"
                  onClick={() => handleClearRunpodKey('runpod_api_key')}
                  disabled={savingRp}
                >
                  {t('adminVideoRunpod.removeStored', 'Remover do banco')}
                </Button>
              ) : null}
            </div>
            <Input
              id="runpod_key"
              type="password"
              placeholder={
                rpMeta?.runpod_api_key_configured
                  ? t('adminVideoRunpod.apiKeyPlaceholder', 'Nova chave (opcional)')
                  : t('adminVideoRunpod.apiKeyPlaceholderNew', 'Cole a API key')
              }
              value={newApiKey}
              onChange={(e) => setNewApiKey(e.target.value)}
              autoComplete="new-password"
            />
          </div>
          <div className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <Label htmlFor="wh_sec">{t('adminVideoRunpod.webhookSecret', 'Segredo do webhook')}</Label>
              {rpMeta?.video_runpod_webhook_secret_configured ? (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  className="h-8 text-xs"
                  onClick={() => handleClearRunpodKey('video_runpod_webhook_secret')}
                  disabled={savingRp}
                >
                  {t('adminVideoRunpod.removeStored', 'Remover do banco')}
                </Button>
              ) : null}
            </div>
            <Input
              id="wh_sec"
              type="password"
              placeholder={
                rpMeta?.video_runpod_webhook_secret_configured
                  ? t('adminVideoRunpod.secretPlaceholder', 'Novo segredo (opcional)')
                  : t('adminVideoRunpod.secretPlaceholderNew', 'Defina um token para validar o webhook')
              }
              value={newWebhookSecret}
              onChange={(e) => setNewWebhookSecret(e.target.value)}
              autoComplete="new-password"
            />
          </div>
        </div>
      </div>
    </div>
  );
}
