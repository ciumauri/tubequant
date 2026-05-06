'use client';

import { useState, useEffect, useCallback, useMemo, useRef, type ChangeEvent } from 'react';
import {
  Film,
  Loader2,
  CheckCircle,
  Server,
  Clapperboard,
  Eye,
  EyeOff,
  Sparkles,
  Upload,
  ExternalLink,
  Copy,
  Images,
  Plug,
} from 'lucide-react';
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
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
  type StockClipAspect,
} from '@/lib/api/admin-stock-video-pipeline';
import {
  getMetaAiPlaywrightSettings,
  updateMetaAiPlaywrightSettings,
  uploadMetaAiPlaywrightStorageState,
  type MetaAiPlaywrightSettings,
} from '@/lib/api/admin-meta-ai';
import {
  getAdminImageProvidersSettings,
  updateAdminImageProvidersSettings,
  type AdminImageProvidersSettings,
} from '@/lib/api/admin-image-providers';
import {
  getProviderCatalog,
  updateProviderCatalog,
  type ProviderCatalogResponse,
} from '@/lib/api/admin-provider-catalog';
import {
  getAdminScriptLocales,
  updateAdminScriptLocales,
  type ScriptLocalesAdminResponse,
} from '@/lib/api/script-locales';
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
    value: 'local_stock_hybrid',
    labelKey: 'adminVideoRender.strategyLocalStockHybrid',
    fallback: 'Local + stock e imagens (cenas ímpares/pares)',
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

type ScraperSourceCatalogEntry = {
  id: string;
  label: string;
  label_pt?: string;
  description_pt?: string;
};

const DEFAULT_SCRAPER_CATALOG: ScraperSourceCatalogEntry[] = [
  { id: 'mixkit', label: 'Mixkit', label_pt: 'Mixkit' },
];

function orderScraperIdsByCatalog(
  catalog: ScraperSourceCatalogEntry[],
  selected: string[]
): string[] {
  const set = new Set(selected);
  return catalog.map((c) => c.id).filter((id) => set.has(id));
}

function scraperSourcesFromSettings(s: StockVideoPipelineSettings): string[] {
  if (s.scraper_enabled_sources?.length) {
    return [...s.scraper_enabled_sources];
  }
  return s.mixkit_enabled ? ['mixkit'] : [];
}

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
      i.runpod_pod_startup_timeout_seconds != null
        ? String(i.runpod_pod_startup_timeout_seconds)
        : '',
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

type BrollMode = 'api' | 'scraper' | 'both';

function brollModeFromSwitches(useApi: boolean, useScraper: boolean): BrollMode {
  if (useApi && useScraper) return 'both';
  if (useApi) return 'api';
  if (useScraper) return 'scraper';
  return 'api';
}

function switchesFromBrollMode(mode: BrollMode | undefined) {
  const m = (mode || 'api') as BrollMode;
  return {
    useApi: m === 'api' || m === 'both',
    useScraper: m === 'scraper' || m === 'both',
  };
}

export function AdminVideoRenderPage() {
  const { locale } = useLocale();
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
  const [savingCatalog, setSavingCatalog] = useState(false);
  const [savingRp, setSavingRp] = useState(false);
  const [stockInfo, setStockInfo] = useState<StockVideoPipelineSettings | null>(null);
  const [stockDraft, setStockDraft] = useState({
    pexels_enabled: true,
    pixabay_enabled: true,
    vecteezy_enabled: true,
    stock_broll_ai_only: true,
    ai_only_stock_sources: defaultAiOnlyStockSources(),
    vecteezy_account_id: '',
    broll_use_api: true,
    broll_use_scraper: false,
    scraper_enabled_sources: [] as string[],
    stock_clip_aspect: 'match_output' as StockClipAspect,
  });
  const [stockPexelsKey, setStockPexelsKey] = useState('');
  const [stockPixabayKey, setStockPixabayKey] = useState('');
  const [stockVecteezyKey, setStockVecteezyKey] = useState('');
  const [showStockPexelsKey, setShowStockPexelsKey] = useState(false);
  const [showStockPixabayKey, setShowStockPixabayKey] = useState(false);
  const [showStockVecteezyKey, setShowStockVecteezyKey] = useState(false);
  const [savingStock, setSavingStock] = useState(false);
  const [imageProviders, setImageProviders] = useState<AdminImageProvidersSettings | null>(null);
  const [imageProvidersDraft, setImageProvidersDraft] = useState<{
    cloudflare_enabled: boolean;
    gemini_enabled: boolean;
  }>({ cloudflare_enabled: true, gemini_enabled: true });
  const [savingImageProviders, setSavingImageProviders] = useState(false);
  const [metaAi, setMetaAi] = useState<MetaAiPlaywrightSettings | null>(null);
  const [metaEnabledDraft, setMetaEnabledDraft] = useState(false);
  const [metaPathDraft, setMetaPathDraft] = useState('');
  const [savingMeta, setSavingMeta] = useState(false);
  const [uploadingMetaStorage, setUploadingMetaStorage] = useState(false);
  const metaStorageInputRef = useRef<HTMLInputElement>(null);
  const [catalogDraft, setCatalogDraft] = useState<ProviderCatalogResponse | null>(null);
  const [scriptLocalesDraft, setScriptLocalesDraft] = useState<ScriptLocalesAdminResponse | null>(
    null
  );
  const [savingScriptLocales, setSavingScriptLocales] = useState(false);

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
          const { useApi, useScraper } = switchesFromBrollMode(s.broll_mode);
          setStockDraft({
            pexels_enabled: s.pexels_enabled,
            pixabay_enabled: s.pixabay_enabled,
            vecteezy_enabled: s.vecteezy_enabled,
            stock_broll_ai_only: s.stock_broll_ai_only,
            ai_only_stock_sources: normalizeAiOnlyStockSources(s.ai_only_stock_sources),
            vecteezy_account_id: s.vecteezy_account_id ?? '',
            broll_use_api: useApi,
            broll_use_scraper: useScraper,
            scraper_enabled_sources: scraperSourcesFromSettings(s),
            stock_clip_aspect: s.stock_clip_aspect ?? 'match_output',
          });
          setStockPexelsKey(s.pexels_api_key ?? '');
          setStockPixabayKey(s.pixabay_api_key ?? '');
          setStockVecteezyKey(s.vecteezy_api_key ?? '');
        })
        .catch(() => {
          toast.error(
            t('adminStockPipeline.loadError', 'Erro ao carregar status do pipeline stock')
          );
          setStockInfo(null);
        }),
      getMetaAiPlaywrightSettings()
        .then((m) => {
          setMetaAi(m);
          setMetaEnabledDraft(m.meta_ai_playwright_enabled);
          setMetaPathDraft(m.meta_ai_storage_state_path ?? '');
        })
        .catch(() => {
          toast.error(t('adminMetaAi.loadError', 'Erro ao carregar Meta AI'));
          setMetaAi(null);
        }),
      getAdminImageProvidersSettings()
        .then((p) => {
          setImageProviders(p);
          setImageProvidersDraft({
            cloudflare_enabled: p.cloudflare_enabled,
            gemini_enabled: p.gemini_enabled,
          });
        })
        .catch(() => {
          toast.error(t('adminImageProviders.loadError', ''));
          setImageProviders(null);
        }),
      getProviderCatalog()
        .then((c) => setCatalogDraft(c))
        .catch(() => {
          toast.error(
            t(
              'adminProviderCatalog.loadError',
              'Erro ao carregar catálogo LLM/TTS'
            )
          );
          setCatalogDraft(null);
        }),
      getAdminScriptLocales()
        .then((s) => setScriptLocalesDraft(s))
        .catch(() => {
          toast.error(t('adminScriptLocales.loadError', 'Erro ao carregar idiomas de roteiro'));
          setScriptLocalesDraft(null);
        }),
    ]);
  }, []);

  const reloadStockPipeline = useCallback(() => {
    getStockVideoPipelineInfo()
      .then((s) => {
        setStockInfo(s);
        const { useApi, useScraper } = switchesFromBrollMode(s.broll_mode);
        setStockDraft({
          pexels_enabled: s.pexels_enabled,
          pixabay_enabled: s.pixabay_enabled,
          vecteezy_enabled: s.vecteezy_enabled,
          stock_broll_ai_only: s.stock_broll_ai_only,
          ai_only_stock_sources: normalizeAiOnlyStockSources(s.ai_only_stock_sources),
          vecteezy_account_id: s.vecteezy_account_id ?? '',
          broll_use_api: useApi,
          broll_use_scraper: useScraper,
          scraper_enabled_sources: scraperSourcesFromSettings(s),
          stock_clip_aspect: s.stock_clip_aspect ?? 'match_output',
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
    if (!stockDraft.broll_use_api && !stockDraft.broll_use_scraper) {
      toast.error(
        t(
          'adminStockPipeline.brollNeedOneSource',
          'Active «Usar API» e/ou «Usar Scraper» para o B-roll de stock.'
        )
      );
      return;
    }
    const brollModePreview = brollModeFromSwitches(
      stockDraft.broll_use_api,
      stockDraft.broll_use_scraper
    );
    if (brollModePreview === 'scraper' && stockDraft.scraper_enabled_sources.length === 0) {
      toast.error(
        t(
          'adminStockPipeline.brollScraperNeedFont',
          'Com só Scraper activo, marque pelo menos uma fonte (ex.: Mixkit) abaixo.'
        )
      );
      return;
    }
    setSavingStock(true);
    try {
      const brollMode = brollModePreview;
      const useSc = stockDraft.broll_use_scraper;
      const catalog: ScraperSourceCatalogEntry[] =
        (stockInfo.scraper_source_catalog?.length ?? 0) > 0
          ? (stockInfo.scraper_source_catalog as ScraperSourceCatalogEntry[])
          : DEFAULT_SCRAPER_CATALOG;
      const orderedScraper = orderScraperIdsByCatalog(catalog, stockDraft.scraper_enabled_sources);
      const patch: Parameters<typeof updateStockVideoPipelineSettings>[0] = {
        pexels_enabled: stockDraft.pexels_enabled,
        pixabay_enabled: stockDraft.pixabay_enabled,
        vecteezy_enabled: stockDraft.vecteezy_enabled,
        stock_broll_ai_only: stockDraft.stock_broll_ai_only,
        broll_mode: brollMode,
        scraper_enabled_sources: useSc ? orderedScraper : [],
        mixkit_enabled: useSc && orderedScraper.includes('mixkit'),
        scraper_broll_enabled: useSc,
        ai_only_stock_sources: [...stockDraft.ai_only_stock_sources].sort(),
        vecteezy_account_id: stockDraft.vecteezy_account_id.trim(),
        stock_clip_aspect: stockDraft.stock_clip_aspect,
        pexels_api_key: stockPexelsKey.trim(),
        pixabay_api_key: stockPixabayKey.trim(),
        vecteezy_api_key: stockVecteezyKey.trim(),
      };
      const next = await updateStockVideoPipelineSettings(patch);
      setStockInfo(next);
      const sw = switchesFromBrollMode(next.broll_mode);
      setStockDraft({
        pexels_enabled: next.pexels_enabled,
        pixabay_enabled: next.pixabay_enabled,
        vecteezy_enabled: next.vecteezy_enabled,
        stock_broll_ai_only: next.stock_broll_ai_only,
        ai_only_stock_sources: normalizeAiOnlyStockSources(next.ai_only_stock_sources),
        vecteezy_account_id: next.vecteezy_account_id ?? '',
        broll_use_api: sw.useApi,
        broll_use_scraper: sw.useScraper,
        scraper_enabled_sources: scraperSourcesFromSettings(next),
        stock_clip_aspect: next.stock_clip_aspect ?? 'match_output',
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

  const handleSaveMeta = async () => {
    setSavingMeta(true);
    try {
      const next = await updateMetaAiPlaywrightSettings({
        meta_ai_playwright_enabled: metaEnabledDraft,
        meta_ai_storage_state_path: metaPathDraft.trim(),
      });
      setMetaAi(next);
      setMetaEnabledDraft(next.meta_ai_playwright_enabled);
      setMetaPathDraft(next.meta_ai_storage_state_path ?? '');
      toast.success(t('adminMetaAi.saveSuccess', 'Configuração Meta AI guardada.'));
    } catch (err) {
      toast.error(t('adminMetaAi.saveError', 'Erro ao guardar Meta AI'), {
        description: err instanceof Error ? err.message : undefined,
      });
    } finally {
      setSavingMeta(false);
    }
  };

  const handleSaveImageProviders = async () => {
    if (!imageProviders) return;
    setSavingImageProviders(true);
    try {
      const next = await updateAdminImageProvidersSettings({
        cloudflare_enabled: !!imageProvidersDraft.cloudflare_enabled,
        gemini_enabled: !!imageProvidersDraft.gemini_enabled,
      });
      setImageProviders(next);
      setImageProvidersDraft({
        cloudflare_enabled: next.cloudflare_enabled,
        gemini_enabled: next.gemini_enabled,
      });
      toast.success(t('adminImageProviders.saveSuccess', ''));
    } catch (e) {
      toast.error(t('adminImageProviders.saveError', ''), {
        description: e instanceof Error ? e.message : undefined,
      });
    } finally {
      setSavingImageProviders(false);
    }
  };

  const handleSaveImagesTab = async () => {
    const canSaveProviders = !!imageProviders && !savingImageProviders;
    const canSaveMeta = !!metaAi && !savingMeta;
    if (!canSaveProviders && !canSaveMeta) return;

    setSavingImageProviders(canSaveProviders);
    setSavingMeta(canSaveMeta);
    try {
      let providersOk = true;
      let metaOk = true;

      if (canSaveProviders) {
        try {
          const nextProviders = await updateAdminImageProvidersSettings({
            cloudflare_enabled: !!imageProvidersDraft.cloudflare_enabled,
            gemini_enabled: !!imageProvidersDraft.gemini_enabled,
          });
          setImageProviders(nextProviders);
          setImageProvidersDraft({
            cloudflare_enabled: nextProviders.cloudflare_enabled,
            gemini_enabled: nextProviders.gemini_enabled,
          });
        } catch (err) {
          providersOk = false;
          toast.error(t('adminImageProviders.saveError', 'Erro ao guardar provedores de imagem'), {
            description: err instanceof Error ? err.message : undefined,
          });
        }
      }

      if (canSaveMeta) {
        try {
          const nextMeta = await updateMetaAiPlaywrightSettings({
            meta_ai_playwright_enabled: metaEnabledDraft,
            meta_ai_storage_state_path: metaPathDraft.trim(),
          });
          setMetaAi(nextMeta);
          setMetaEnabledDraft(nextMeta.meta_ai_playwright_enabled);
          setMetaPathDraft(nextMeta.meta_ai_storage_state_path ?? '');
        } catch (err) {
          metaOk = false;
          toast.error(t('adminMetaAi.saveError', 'Erro ao guardar Meta AI'), {
            description: err instanceof Error ? err.message : undefined,
          });
        }
      }

      if ((canSaveProviders && providersOk) || (canSaveMeta && metaOk)) {
        toast.success(t('adminImagesTab.saveSuccess', ''));
      }
    } finally {
      if (canSaveProviders) setSavingImageProviders(false);
      if (canSaveMeta) setSavingMeta(false);
    }
  };

  const handleMetaStorageFileChange = async (e: ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    e.target.value = '';
    if (!f) return;
    setUploadingMetaStorage(true);
    try {
      const next = await uploadMetaAiPlaywrightStorageState(f);
      setMetaAi(next);
      setMetaPathDraft(next.meta_ai_storage_state_path ?? '');
      toast.success(
        t(
          'adminMetaAi.uploadStorageSuccess',
          'Sessão Meta gravada no servidor. O worker passa a usar este ficheiro.'
        )
      );
    } catch (err) {
      toast.error(t('adminMetaAi.uploadStorageError', 'Erro ao enviar storage_state'), {
        description: err instanceof Error ? err.message : undefined,
      });
    } finally {
      setUploadingMetaStorage(false);
    }
  };

  /** Comando para colar na raiz do clone (abre Chromium via Playwright neste terminal). */
  const metaAiExportCommand = useMemo(() => {
    if (!metaAi) return '';
    const raw = (metaAi.meta_ai_base_url || '').trim() || 'https://www.meta.ai/create';
    let safeUrl = raw;
    try {
      const u = new URL(raw);
      if (u.protocol !== 'http:' && u.protocol !== 'https:') {
        safeUrl = 'https://www.meta.ai/create';
      } else {
        safeUrl = u.toString();
      }
    } catch {
      safeUrl = 'https://www.meta.ai/create';
    }
    return `make meta-ai-login META_AI_EXPORT_URL=${JSON.stringify(safeUrl)} META_AI_EXPORT_FILE=meta_ai/meta_ai_session.json`;
  }, [metaAi]);

  const handleOpenMetaCreate = useCallback(() => {
    if (!metaAi) return;
    const raw = (metaAi.meta_ai_base_url || '').trim() || 'https://www.meta.ai/create';
    try {
      const u = new URL(raw);
      if (u.protocol !== 'http:' && u.protocol !== 'https:') throw new Error('bad protocol');
      window.open(u.toString(), '_blank', 'noopener,noreferrer');
    } catch {
      window.open('https://www.meta.ai/create', '_blank', 'noopener,noreferrer');
    }
  }, [metaAi]);

  const handleCopyMetaExportCommand = useCallback(async () => {
    if (!metaAiExportCommand) return;
    try {
      await navigator.clipboard.writeText(metaAiExportCommand);
      toast.success(
        t(
          'adminMetaAi.copyExportSuccess',
          'Comando copiado. Na raiz do repositório (bash), cole e Enter — abre o Chromium ligado a esse terminal.'
        )
      );
    } catch {
      toast.error(
        t(
          'adminMetaAi.copyExportFail',
          'Não foi possível copiar (permissões do browser ou página sem HTTPS). Copie o comando manualmente.'
        )
      );
    }
  }, [metaAiExportCommand, t]);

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

  const handleSaveVideoRender = async () => {
    setSaving(true);
    try {
      const next = await updateVideoRenderSettings(draft, embedSubtitlesDraft);
      setData(next);
      setDraft(next.video_render_strategy);
      setEmbedSubtitlesDraft(next.embed_subtitles);
      toast.success(
        t(
          'adminVideoPage.saveVideoTabSuccess',
          'Estratégia de renderização e legendas guardadas.',
        ),
      );
    } catch (err) {
      toast.error(t('adminVideoPage.saveVideoTabError', 'Erro ao guardar automação de vídeo'), {
        description: err instanceof Error ? err.message : undefined,
      });
    } finally {
      setSaving(false);
    }
  };

  const handleSaveProviderCatalog = async () => {
    if (!catalogDraft) return;
    setSavingCatalog(true);
    try {
      const hiddenLlm = catalogDraft.llm_providers.filter((p) => !p.visible).map((p) => p.id);
      const hiddenTts = catalogDraft.tts_providers.filter((p) => !p.visible).map((p) => p.id);
      const nextCatalog = await updateProviderCatalog({
        hidden_llm_provider_ids: hiddenLlm,
        hidden_audio_provider_ids: hiddenTts,
      });
      setCatalogDraft(nextCatalog);
      toast.success(
        t('adminVideoPage.saveCatalogSuccess', 'Catálogo LLM e TTS guardado.'),
      );
    } catch (err) {
      toast.error(t('adminVideoPage.saveCatalogError', 'Erro ao guardar catálogo LLM/TTS'), {
        description: err instanceof Error ? err.message : undefined,
      });
    } finally {
      setSavingCatalog(false);
    }
  };

  const handleSaveScriptLocales = async () => {
    if (!scriptLocalesDraft?.enabled_values?.length) {
      toast.error(
        t('adminScriptLocales.minOne', 'Ative pelo menos um idioma antes de guardar.')
      );
      return;
    }
    setSavingScriptLocales(true);
    try {
      const next = await updateAdminScriptLocales(scriptLocalesDraft.enabled_values);
      setScriptLocalesDraft(next);
      toast.success(
        t('adminScriptLocales.saveSuccess', 'Idiomas de roteiro guardados.'),
      );
    } catch (err) {
      toast.error(t('adminScriptLocales.saveError', 'Erro ao guardar idiomas'), {
        description: err instanceof Error ? err.message : undefined,
      });
    } finally {
      setSavingScriptLocales(false);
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
    <div data-slot="admin-video-render-page" className="flex min-w-0 flex-col gap-4">
      <div className="min-w-0">
        <h1 className="text-lg font-semibold tracking-tight text-foreground">
          {t('adminVideoPage.pageTitle', '')}
        </h1>
        <p className="mt-1 text-xs text-foreground-subtle max-w-2xl">
          {t('adminVideoPage.pageIntro', '')}
        </p>
      </div>

      <Tabs defaultValue="render" className="w-full min-w-0">
        <TabsList
          className="grid h-auto w-full min-h-11 flex-none grid-cols-2 gap-1.5 p-1.5 sm:grid-cols-3 lg:grid-cols-5"
          aria-label={t('adminVideoPage.tabsGroupLabel', '')}
        >
          <TabsTrigger
            value="render"
            className="shrink-0 justify-center gap-2 text-xs sm:text-sm data-[state=active]:text-foreground"
          >
            <Film className="size-3.5 opacity-80" aria-hidden />
            {t('adminVideoPage.tabRender', '')}
          </TabsTrigger>
          <TabsTrigger
            value="providers"
            className="shrink-0 justify-center gap-2 text-xs sm:text-sm data-[state=active]:text-foreground"
          >
            <Plug className="size-3.5 opacity-80" aria-hidden />
            {t('adminVideoPage.tabProviders', 'LLM e TTS')}
          </TabsTrigger>
          <TabsTrigger
            value="stock"
            className="shrink-0 justify-center gap-2 text-xs sm:text-sm data-[state=active]:text-foreground"
          >
            <Clapperboard className="size-3.5 opacity-80" aria-hidden />
            {t('adminVideoPage.tabStock', '')}
          </TabsTrigger>
          <TabsTrigger
            value="meta"
            className="shrink-0 justify-center gap-2 text-xs sm:text-sm data-[state=active]:text-foreground"
          >
            <Sparkles className="size-3.5 opacity-80" aria-hidden />
            {t('adminVideoPage.tabMeta', '')}
          </TabsTrigger>
          <TabsTrigger
            value="runpod"
            className="shrink-0 justify-center gap-2 text-xs sm:text-sm data-[state=active]:text-foreground"
          >
            <Server className="size-3.5 opacity-80" aria-hidden />
            {t('adminVideoPage.tabRunpod', '')}
          </TabsTrigger>
        </TabsList>

        <TabsContent value="render" className="mt-4 min-w-0">
          <div className="mb-4 flex flex-wrap items-center justify-end gap-2">
            <Button
              type="button"
              size="sm"
              className="shrink-0 gap-2"
              onClick={handleSaveVideoRender}
              disabled={saving}
            >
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
          <div className="card-neon rounded-xl border bg-surface-raised p-6">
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
                      ? t(
                          'adminVideoRender.sourceDatabase',
                          'Origem: banco de dados (override ativo).'
                        )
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
                  'Para RunPod, abra o separador «RunPod» e configure URL pública, chaves e endpoints.'
                )}
              </p>
            </div>
          </div>
        </TabsContent>

        <TabsContent value="providers" className="mt-4 min-w-0">
          <div className="mb-4 flex flex-wrap items-center justify-end gap-2">
            <Button
              type="button"
              size="sm"
              className="shrink-0 gap-2"
              onClick={handleSaveProviderCatalog}
              disabled={savingCatalog || !catalogDraft}
            >
              {savingCatalog ? (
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
          {catalogDraft ? (
            <div className="card-neon rounded-xl border bg-surface-raised p-6">
              <div>
                <h3 className="text-sm font-semibold text-foreground flex items-center gap-2">
                  <Plug className="size-4" />
                  {t('adminProviderCatalog.title', 'Catálogo LLM e TTS (visibilidade)')}
                </h3>
                <p className="mt-0.5 text-xs text-foreground-subtle max-w-2xl">
                  {t(
                    'adminProviderCatalog.description',
                    'Desligue um provedor para o ocultar nas configurações de utilizador (BYOK / narração). Útil se deixar de funcionar ou deixar de ser gratuito.',
                  )}
                </p>
              </div>
              <div className="mt-4 grid grid-cols-1 gap-6 lg:grid-cols-2">
                <div className="space-y-3 rounded-lg border border-border bg-muted/15 p-4">
                  <p className="text-xs font-medium text-foreground">
                    {t('adminProviderCatalog.llmSection', 'LLM (BYOK)')}
                  </p>
                  <div className="flex flex-col gap-3">
                    {catalogDraft.llm_providers.map((p) => (
                      <div
                        key={p.id}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border/60 bg-surface px-3 py-2"
                      >
                        <span className="text-sm text-foreground">{p.display_name}</span>
                        <div className="flex items-center gap-2">
                          <span className="text-xs text-muted-foreground">
                            {p.visible
                              ? t('adminProviderCatalog.visible', 'Visível')
                              : t('adminProviderCatalog.hidden', 'Oculto')}
                          </span>
                          <Switch
                            checked={p.visible}
                            onCheckedChange={(checked) =>
                              setCatalogDraft((prev) =>
                                prev
                                  ? {
                                      ...prev,
                                      llm_providers: prev.llm_providers.map((x) =>
                                        x.id === p.id ? { ...x, visible: checked } : x,
                                      ),
                                    }
                                  : prev,
                              )
                            }
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="space-y-3 rounded-lg border border-border bg-muted/15 p-4">
                  <p className="text-xs font-medium text-foreground">
                    {t('adminProviderCatalog.ttsSection', 'TTS (narração)')}
                  </p>
                  <div className="flex flex-col gap-3">
                    {catalogDraft.tts_providers.map((p) => (
                      <div
                        key={p.id}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border/60 bg-surface px-3 py-2"
                      >
                        <span className="text-sm text-foreground">{p.name}</span>
                        <div className="flex items-center gap-2">
                          <span className="text-xs text-muted-foreground">
                            {p.visible
                              ? t('adminProviderCatalog.visible', 'Visível')
                              : t('adminProviderCatalog.hidden', 'Oculto')}
                          </span>
                          <Switch
                            checked={p.visible}
                            onCheckedChange={(checked) =>
                              setCatalogDraft((prev) =>
                                prev
                                  ? {
                                      ...prev,
                                      tts_providers: prev.tts_providers.map((x) =>
                                        x.id === p.id ? { ...x, visible: checked } : x,
                                      ),
                                    }
                                  : prev,
                              )
                            }
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          ) : (
            <div className="card-neon rounded-xl border bg-surface-raised p-6 text-sm text-muted-foreground">
              {t('adminProviderCatalog.loadError', 'Erro ao carregar catálogo LLM/TTS')}
            </div>
          )}
          {scriptLocalesDraft ? (
            <div className="card-neon rounded-xl border bg-surface-raised p-6 mt-6">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-sm font-semibold text-foreground flex items-center gap-2">
                    <Plug className="size-4" />
                    {t('adminScriptLocales.title', 'Idiomas de roteiro e canal')}
                  </h3>
                  <p className="mt-0.5 text-xs text-foreground-subtle max-w-2xl">
                    {t(
                      'adminScriptLocales.description',
                      'Controla quais tags BCP-47 aparecem no Meu Lançamento e no Gerador de Conteúdo. Utilizadores só podem gerar e gravar lançamentos nos idiomas marcados.'
                    )}
                  </p>
                </div>
                <Button
                  type="button"
                  size="sm"
                  className="shrink-0 gap-2"
                  onClick={handleSaveScriptLocales}
                  disabled={savingScriptLocales || !scriptLocalesDraft.enabled_values?.length}
                >
                  {savingScriptLocales ? (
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
              {!scriptLocalesDraft.restriction_active ? (
                <p className="text-xs text-muted-foreground mb-3">
                  {t(
                    'adminScriptLocales.noRestrictionHint',
                    'Sem restrição na base de dados: todos os idiomas do catálogo estão visíveis. Altere os interruptores e guarde para criar uma whitelist.'
                  )}
                </p>
              ) : null}
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
                {scriptLocalesDraft.catalog.map((o) => (
                  <div
                    key={o.value}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border/60 bg-surface px-3 py-2"
                  >
                    <span className="text-sm text-foreground">
                      {o.label}{' '}
                      <span className="text-xs text-muted-foreground font-mono">({o.value})</span>
                    </span>
                    <Switch
                      checked={scriptLocalesDraft.enabled_values.includes(o.value)}
                      onCheckedChange={(checked) => {
                        setScriptLocalesDraft((prev) => {
                          if (!prev) return prev;
                          const next = new Set(prev.enabled_values);
                          if (checked) {
                            next.add(o.value);
                          } else {
                            if (next.size <= 1) {
                              toast.error(
                                t(
                                  'adminScriptLocales.minOne',
                                  'Ative pelo menos um idioma antes de guardar.'
                                )
                              );
                              return prev;
                            }
                            next.delete(o.value);
                          }
                          return { ...prev, enabled_values: [...next] };
                        });
                      }}
                    />
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="card-neon rounded-xl border bg-surface-raised p-6 mt-6 text-sm text-muted-foreground">
              {t('adminScriptLocales.loadError', 'Erro ao carregar idiomas de roteiro')}
            </div>
          )}
        </TabsContent>

        <TabsContent value="meta" className="mt-4 min-w-0">
          <div className="space-y-4">
            <div className="card-neon rounded-xl border bg-surface-raised p-6">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <h3 className="text-sm font-semibold text-foreground flex items-center gap-2">
                    <Images className="size-4" />
                    {t('adminImageProviders.title', '')}
                  </h3>
                  <p className="mt-0.5 text-xs text-foreground-subtle max-w-2xl">
                    {t('adminImageProviders.description', '')}
                  </p>
                  {imageProviders ? (
                    <div className="mt-2 space-y-1 text-xs text-muted-foreground">
                      <p>
                        {t('adminImageProviders.cloudflareSource', '')}
                        <span className="font-medium text-foreground">
                          {imageProviders.cloudflare_enabled_source === 'database'
                            ? t('adminImageProviders.sourceDb', '')
                            : t('adminImageProviders.sourceEnv', '')}
                        </span>
                      </p>
                      <p>
                        {t('adminImageProviders.geminiSource', '')}
                        <span className="font-medium text-foreground">
                          {imageProviders.gemini_enabled_source === 'database'
                            ? t('adminImageProviders.sourceDb', '')
                            : t('adminImageProviders.sourceEnv', '')}
                        </span>
                      </p>
                    </div>
                  ) : null}
                </div>
                <Button
                  onClick={handleSaveImagesTab}
                  disabled={
                    (savingImageProviders && savingMeta) ||
                    (!imageProviders && !metaAi) ||
                    savingImageProviders ||
                    savingMeta
                  }
                  size="sm"
                  className="shrink-0 gap-2"
                >
                  {savingImageProviders || savingMeta ? (
                    <>
                      <Loader2 className="size-4 animate-spin" />
                      {t('adminImagesTab.saving', '')}
                    </>
                  ) : (
                    <>
                      <CheckCircle className="size-4" />
                      {t('adminImagesTab.saveButton', '')}
                    </>
                  )}
                </Button>
              </div>

              {imageProviders ? (
                <div className="mt-6 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-muted/20 px-4 py-3">
                    <div className="space-y-0.5">
                      <Label className="text-sm font-medium text-foreground">
                        {t('adminImageProviders.cloudflareLabel', '')}
                      </Label>
                      <p className="text-xs text-foreground-subtle">
                        {t('adminImageProviders.cloudflareHint', '')}
                      </p>
                    </div>
                    <Switch
                      checked={!!imageProvidersDraft.cloudflare_enabled}
                      onCheckedChange={(v) =>
                        setImageProvidersDraft((p) => ({ ...p, cloudflare_enabled: !!v }))
                      }
                    />
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-muted/20 px-4 py-3">
                    <div className="space-y-0.5">
                      <Label className="text-sm font-medium text-foreground">
                        {t('adminImageProviders.geminiLabel', '')}
                      </Label>
                      <p className="text-xs text-foreground-subtle">
                        {t('adminImageProviders.geminiHint', '')}
                      </p>
                    </div>
                    <Switch
                      checked={!!imageProvidersDraft.gemini_enabled}
                      onCheckedChange={(v) =>
                        setImageProvidersDraft((p) => ({ ...p, gemini_enabled: !!v }))
                      }
                    />
                  </div>
                </div>
              ) : null}
            </div>

            <div className="card-neon rounded-xl border bg-surface-raised p-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <h3 className="text-sm font-semibold text-foreground flex items-center gap-2">
                  <Sparkles className="size-4" />
                  {t('adminMetaAi.title', 'Meta AI (Playwright)')}
                </h3>
                <p className="mt-0.5 text-xs text-foreground-subtle max-w-2xl">
                  {t(
                    'adminMetaAi.description',
                    'Activa geração via meta.ai no servidor e o caminho do ficheiro storage_state (sessão Playwright). O worker Celery meta_ai_worker usa os mesmos valores (merge com .env). Caminho vazio ao guardar remove o override no banco.'
                  )}
                </p>
                {metaAi ? (
                  <div className="mt-2 space-y-1 text-xs text-muted-foreground">
                    <p>
                      {metaAi.meta_ai_playwright_enabled_source === 'database'
                        ? t(
                            'adminMetaAi.sourceEnabledDb',
                            'Ligado/desligado: valor no banco de dados.'
                          )
                        : t('adminMetaAi.sourceEnabledEnv', 'Ligado/desligado: .env / ambiente.')}
                    </p>
                    <p>
                      {metaAi.meta_ai_storage_state_path_source === 'database'
                        ? t('adminMetaAi.sourcePathDb', 'Caminho storage_state: banco de dados.')
                        : t('adminMetaAi.sourcePathEnv', 'Caminho storage_state: .env.')}
                    </p>
                    <p className="font-mono text-[10px] break-all text-foreground-subtle">
                      {t(
                        'adminMetaAi.effectivePathLabel',
                        'Caminho efectivo (predefinição automática se vazio):'
                      )}{' '}
                      <span className="text-foreground">
                        {metaAi.meta_ai_storage_state_resolved_path}
                      </span>
                    </p>
                    <p>
                      {metaAi.storage_state_file_exists
                        ? t('adminMetaAi.fileOk', 'Ficheiro existe no servidor (caminho efectivo).')
                        : t(
                            'adminMetaAi.fileMissing',
                            'Ficheiro ainda não existe — será criado automaticamente (sessão vazia) na primeira chamada ao Kit ou ao worker. Para usar Meta.ai autenticado, substitua por um storage_state exportado após login.'
                          )}
                    </p>
                    <p className="text-foreground-subtle">
                      {t(
                        'adminMetaAi.queueHint',
                        'Fila Celery: {queue} (serviço meta_ai_worker no compose; incluído em make dev).'
                      ).replace('{queue}', metaAi.meta_ai_celery_queue)}
                    </p>
                  </div>
                ) : null}
              </div>
              {/* Salvar fica no botão único do topo (Provedores). */}
            </div>
            {metaAi ? (
              <div className="mt-6 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-muted/20 px-4 py-3">
                  <Label className="text-sm font-medium text-foreground">
                    {t('adminMetaAi.enableLabel', 'Activar Meta AI (Playwright)')}
                  </Label>
                  <Switch checked={metaEnabledDraft} onCheckedChange={setMetaEnabledDraft} />
                </div>
                <div className="space-y-1.5">
                  <Label className="text-xs">
                    {t('adminMetaAi.pathLabel', 'Caminho storage_state (JSON Playwright)')}
                  </Label>
                  <Input
                    type="text"
                    autoComplete="off"
                    placeholder={t(
                      'adminMetaAi.pathPlaceholder',
                      '/caminho/no/servidor/meta_storage.json'
                    )}
                    value={metaPathDraft}
                    onChange={(e) => setMetaPathDraft(e.target.value)}
                    className="font-mono text-xs"
                  />
                  <p className="text-xs text-foreground-subtle">
                    {t(
                      'adminMetaAi.pathHint',
                      'Monte o ficheiro no container (Docker) ou use path absoluto no host. HEADLESS e BASE_URL vêm do .env (só leitura abaixo).'
                    )}
                  </p>
                </div>
                <div className="rounded-lg border border-border bg-muted/10 p-4 space-y-3">
                  <p className="text-sm font-medium text-foreground">
                    {t('adminMetaAi.loginFlowTitle', 'Onde fazer login na Meta')}
                  </p>
                  <p className="text-xs text-foreground-subtle">
                    {t(
                      'adminMetaAi.loginFlowIntro',
                      'O TubeQuant não abre a Meta dentro desta página (o browser do servidor é invisível). O login tem de ser feito numa janela real; depois envia o JSON da sessão aqui.'
                    )}
                  </p>
                  <ol className="list-decimal space-y-2 pl-4 text-xs text-foreground-subtle">
                    <li>
                      {t(
                        'adminMetaAi.loginStepScript',
                        'Na raiz do repo: make meta-ai-login (grava em apps/api/meta_ai/meta_ai_session.json). Ou: python scripts/export_meta_ai_playwright_session.py com cwd em apps/api ou caminho relativo meta_ai/... (sempre relativos a apps/api).'
                      )}
                    </li>
                    <li>
                      {t(
                        'adminMetaAi.loginStepUpload',
                        'Use o botão abaixo para enviar o ficheiro JSON. Ele é gravado no caminho efectivo mostrado acima (API e meta_ai_worker).'
                      )}
                    </li>
                  </ol>
                  <div className="flex flex-wrap gap-2">
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      className="gap-2"
                      disabled={!metaAi || !metaAiExportCommand}
                      onClick={handleCopyMetaExportCommand}
                    >
                      <Copy className="size-4" aria-hidden />
                      {t('adminMetaAi.copyExportCommandButton', 'Copiar make meta-ai-login')}
                    </Button>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      className="gap-2"
                      disabled={!metaAi}
                      onClick={handleOpenMetaCreate}
                    >
                      <ExternalLink className="size-4" aria-hidden />
                      {t('adminMetaAi.openMetaButton', 'Só abrir meta.ai no browser')}
                    </Button>
                  </div>
                  <p className="text-xs text-foreground-subtle">
                    {t(
                      'adminMetaAi.openMetaDisclaimer',
                      'O fluxo certo é no terminal na raiz do repo: make meta-ai-login (ou pnpm meta-ai:login). Primeira vez: make meta-ai-playwright-install. O browser normal não grava a sessão do worker.'
                    )}
                  </p>
                  <input
                    ref={metaStorageInputRef}
                    type="file"
                    accept="application/json,.json"
                    className="sr-only"
                    aria-hidden
                    onChange={handleMetaStorageFileChange}
                  />
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    className="gap-2"
                    disabled={uploadingMetaStorage || !metaAi}
                    onClick={() => metaStorageInputRef.current?.click()}
                  >
                    {uploadingMetaStorage ? (
                      <Loader2 className="size-4 animate-spin" aria-hidden />
                    ) : (
                      <Upload className="size-4" aria-hidden />
                    )}
                    {t('adminMetaAi.uploadStorageButton', 'Enviar storage_state.json')}
                  </Button>
                </div>
                <div className="rounded-md border border-border/60 bg-muted/5 px-3 py-2 text-xs text-foreground-subtle space-y-2">
                  <p>
                    <span className="text-foreground font-medium">meta_ai_headless</span>:{' '}
                    {metaAi.meta_ai_headless ? 'true' : 'false'}
                  </p>
                  <p className="break-all">
                    <span className="text-foreground font-medium">meta_ai_base_url</span>:{' '}
                    {metaAi.meta_ai_base_url}
                  </p>
                  <dl className="grid gap-2 sm:grid-cols-2">
                    <div className="sm:col-span-2">
                      <dt className="text-foreground-subtle">
                        {t('adminMetaAi.docPath', 'Documentação (repositório)')}
                      </dt>
                      <dd>
                        <code className="mt-0.5 block break-all rounded bg-muted/40 px-2 py-1 font-mono text-[11px] text-foreground">
                          {metaAi.documentation_repo_path}
                        </code>
                      </dd>
                    </div>
                  </dl>
                  <p>
                    {t(
                      'adminMetaAi.docHint',
                      'Rotação de sessão e condições de uso: siga as secções desse ficheiro no repositório.'
                    )}
                  </p>
                </div>
              </div>
            ) : null}
          </div>
          </div>
        </TabsContent>

        <TabsContent value="stock" className="mt-4 min-w-0 space-y-3">
          {stockInfo ? (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-muted/20 px-4 py-3">
              <p className="min-w-0 max-w-xl text-xs text-foreground-subtle">
                {t(
                  'adminStockPipeline.saveBarHint',
                  'Guarde as alterações aqui; fica disponível mesmo com «Usar API» desligado (ex.: só Scraper).'
                )}
              </p>
              <Button
                type="button"
                size="sm"
                className="shrink-0 gap-2"
                disabled={savingStock}
                onClick={() => void handleSaveStock()}
              >
                {savingStock ? (
                  <>
                    <Loader2 className="size-4 animate-spin" />
                    {t('adminStockPipeline.saving', 'A guardar…')}
                  </>
                ) : (
                  <>
                    <CheckCircle className="size-4" />
                    {t('adminStockPipeline.save', 'Guardar configuração')}
                  </>
                )}
              </Button>
            </div>
          ) : null}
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
                      {t(
                        'adminStockPipeline.brollGlobalTitle',
                        'B-roll de stock: API e/ou Scraper'
                      )}
                    </p>
                    <p className="mt-1 text-xs text-foreground-subtle max-w-2xl">
                      {t(
                        'adminStockPipeline.brollGlobalHint',
                        'A API reúne Pexels, Pixabay e Vecteezy (chaves abaixo). O Scraper cobre sítios sem API (várias fontes, por checkbox). Com API e Scraper activos, a API é sempre tentada primeiro; o Scraper só se não houver clipe nas APIs activas.'
                      )}
                    </p>
                    {stockInfo.broll_priority_note ? (
                      <p className="mt-2 text-xs text-foreground-subtle/90">
                        {stockInfo.broll_priority_note}
                      </p>
                    ) : null}
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <Label className="text-xs text-foreground max-w-md">
                      {t(
                        'adminStockPipeline.brollUseApi',
                        'Usar API (Pexels, Pixabay, Vecteezy — vê as fontes e chaves na secção seguinte)'
                      )}
                    </Label>
                    <Switch
                      checked={stockDraft.broll_use_api}
                      onCheckedChange={(v) => setStockDraft((d) => ({ ...d, broll_use_api: v }))}
                    />
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="min-w-0 max-w-md pr-2">
                      <Label className="text-xs text-foreground">
                        {t('adminStockPipeline.brollUseScraper', 'Usar Scraper (sítios sem API)')}
                      </Label>
                      <p className="mt-0.5 text-[11px] text-foreground-subtle">
                        {stockInfo.scraper_broll_source === 'database'
                          ? t(
                              'adminStockPipeline.scraperSourceDb',
                              'Ligado/desligado a nível de plataforma: valor no banco.'
                            )
                          : t(
                              'adminStockPipeline.scraperSourceEnv',
                              'Sem override no banco: usa-se FEATURE_SCRAPER_BROLL do .env até guardar aqui.'
                            )}{' '}
                        · {t('adminStockPipeline.scraperEffective', 'Efectivo no worker')}:{' '}
                        {stockInfo.scraper_broll_enabled_effective ? 'on' : 'off'}
                      </p>
                    </div>
                    <Switch
                      checked={stockDraft.broll_use_scraper}
                      onCheckedChange={(v) =>
                        setStockDraft((d) => ({
                          ...d,
                          broll_use_scraper: v,
                          ...(v ? {} : { scraper_enabled_sources: [] }),
                        }))
                      }
                    />
                  </div>
                  <div className="flex flex-col gap-1.5 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
                    <div className="min-w-0 max-w-xl">
                      <Label className="text-xs text-foreground">
                        {t(
                          'adminStockPipeline.stockClipAspect',
                          'Orientação dos clipes de stock (APIs + Scraper)'
                        )}
                      </Label>
                      {stockInfo.stock_clip_aspect_note ? (
                        <p className="mt-0.5 text-[11px] text-foreground-subtle">
                          {stockInfo.stock_clip_aspect_note}
                        </p>
                      ) : null}
                    </div>
                    <Select
                      value={stockDraft.stock_clip_aspect}
                      onValueChange={(v) =>
                        setStockDraft((d) => ({
                          ...d,
                          stock_clip_aspect: v as StockClipAspect,
                        }))
                      }
                    >
                      <SelectTrigger className="h-8 w-full min-w-[200px] sm:w-[240px] text-xs">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="match_output">
                          {t(
                            'adminStockPipeline.stockClipAspectMatch',
                            'Seguir o canvas do vídeo (recomendado)'
                          )}
                        </SelectItem>
                        <SelectItem value="landscape">
                          {t('adminStockPipeline.stockClipAspect16x9', 'Sempre 16:9 (horizontal)')}
                        </SelectItem>
                        <SelectItem value="portrait">
                          {t(
                            'adminStockPipeline.stockClipAspect9x16',
                            'Sempre 9:16 (vertical / Shorts)'
                          )}
                        </SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  {stockDraft.broll_use_scraper ? (
                    <div className="rounded-md border border-dashed border-border/80 bg-muted/5 p-3 space-y-2">
                      <p className="text-xs font-medium text-foreground">
                        {t('adminStockPipeline.scraperFontesTitle', 'Fontes do Scraper (sem API)')}
                      </p>
                      <p className="text-[11px] text-foreground-subtle">
                        {t(
                          'adminStockPipeline.scraperFontesHint',
                          'Escolha quais sítios o pipeline pode usar. Serão adicionados mais; a ordem segue a lista abaixo.'
                        )}
                      </p>
                      {(stockInfo.scraper_source_catalog?.length
                        ? (stockInfo.scraper_source_catalog as ScraperSourceCatalogEntry[])
                        : DEFAULT_SCRAPER_CATALOG
                      ).map((entry) => {
                        const label =
                          locale === 'pt-BR' ? entry.label_pt || entry.label : entry.label;
                        return (
                          <label
                            key={entry.id}
                            className="flex cursor-pointer items-center gap-2.5 text-xs text-foreground"
                          >
                            <input
                              type="checkbox"
                              className="h-3.5 w-3.5 rounded border border-border bg-background text-primary focus:ring-1 focus:ring-ring"
                              checked={stockDraft.scraper_enabled_sources.includes(entry.id)}
                              onChange={(e) => {
                                const on = e.target.checked;
                                setStockDraft((d) => {
                                  const next = new Set(d.scraper_enabled_sources);
                                  if (on) {
                                    next.add(entry.id);
                                  } else {
                                    next.delete(entry.id);
                                  }
                                  return {
                                    ...d,
                                    scraper_enabled_sources: Array.from(next),
                                  };
                                });
                              }}
                            />
                            <span>
                              {label}
                              {entry.description_pt ? (
                                <span className="ml-1 text-[10px] text-foreground-subtle/90">
                                  {entry.description_pt}
                                </span>
                              ) : null}
                            </span>
                          </label>
                        );
                      })}
                    </div>
                  ) : null}
                </div>
                <div
                  className={
                    'rounded-lg border border-border bg-muted/10 p-4 space-y-4' +
                    (!stockDraft.broll_use_api ? ' opacity-60' : '')
                  }
                >
                  <div>
                    <p className="text-xs font-medium text-foreground">
                      {t('adminStockPipeline.apiSectionTitle', 'API — fontes, chaves e opções')}
                    </p>
                    <p className="mt-1 text-xs text-foreground-subtle">
                      {t(
                        'adminStockPipeline.apiSectionHint',
                        'Só entram no render de stock quando «Usar API» está ligado. Desligar uma fonte evita o uso desse sítio mesmo com chave no servidor.'
                      )}
                    </p>
                    {!stockDraft.broll_use_api ? (
                      <p className="mt-1 text-[11px] text-amber-500/90">
                        {t(
                          'adminStockPipeline.apiSectionDisabled',
                          'Ligue «Usar API» acima para o worker usar Pexels/Pixabay/Vecteezy; pode ainda preencher chaves para testes futuros.'
                        )}
                      </p>
                    ) : null}
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <Label className="text-xs text-foreground">
                      {t('adminStockPipeline.enablePexels', 'Usar Pexels')}
                    </Label>
                    <Switch
                      disabled={!stockDraft.broll_use_api}
                      checked={stockDraft.pexels_enabled}
                      onCheckedChange={(v) => setStockDraft((d) => ({ ...d, pexels_enabled: v }))}
                    />
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <Label className="text-xs text-foreground">
                      {t('adminStockPipeline.enablePixabay', 'Usar Pixabay')}
                    </Label>
                    <Switch
                      disabled={!stockDraft.broll_use_api}
                      checked={stockDraft.pixabay_enabled}
                      onCheckedChange={(v) => setStockDraft((d) => ({ ...d, pixabay_enabled: v }))}
                    />
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <Label className="text-xs text-foreground">
                      {t('adminStockPipeline.enableVecteezy', 'Usar Vecteezy')}
                    </Label>
                    <Switch
                      disabled={!stockDraft.broll_use_api}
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
                      disabled={!stockDraft.broll_use_api}
                      checked={stockDraft.stock_broll_ai_only}
                      onCheckedChange={(v) =>
                        setStockDraft((d) => ({ ...d, stock_broll_ai_only: v }))
                      }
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
                            !stockDraft.broll_use_api ||
                            (stockDraft.ai_only_stock_sources.length === 1 &&
                              stockDraft.ai_only_stock_sources.includes('pixabay'))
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
                            !stockDraft.broll_use_api ||
                            (stockDraft.ai_only_stock_sources.length === 1 &&
                              stockDraft.ai_only_stock_sources.includes('vecteezy'))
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
                    <Label className="text-xs">
                      {t('adminStockPipeline.pexelsKey', 'Chave Pexels')}
                    </Label>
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
                        {showStockPexelsKey ? (
                          <EyeOff className="size-4" />
                        ) : (
                          <Eye className="size-4" />
                        )}
                      </Button>
                    </div>
                  </div>

                  <div className="space-y-1.5">
                    <Label className="text-xs">
                      {t('adminStockPipeline.pixabayKey', 'Chave Pixabay')}
                    </Label>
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
                        {showStockPixabayKey ? (
                          <EyeOff className="size-4" />
                        ) : (
                          <Eye className="size-4" />
                        )}
                      </Button>
                    </div>
                  </div>

                  <div className="space-y-1.5">
                    <Label className="text-xs">
                      {t('adminStockPipeline.vecteezyAccountId', 'ID da conta Vecteezy')}
                    </Label>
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
                    <Label className="text-xs">
                      {t('adminStockPipeline.vecteezyKey', 'Chave API Vecteezy (Bearer)')}
                    </Label>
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
                        {showStockVecteezyKey ? (
                          <EyeOff className="size-4" />
                        ) : (
                          <Eye className="size-4" />
                        )}
                      </Button>
                    </div>
                  </div>
                </div>
                <div className="flex flex-wrap gap-3 text-xs">
                  <span className="rounded-md border border-border bg-muted/20 px-3 py-1.5">
                    <span className="text-foreground-subtle">
                      {t('adminStockPipeline.pexels', 'Pexels API')}:{' '}
                    </span>
                    <span
                      className={
                        stockInfo.pexels_configured
                          ? 'text-emerald-600 dark:text-emerald-400'
                          : 'text-amber-600 dark:text-amber-400'
                      }
                    >
                      {stockInfo.pexels_configured
                        ? t('adminStockPipeline.configured', 'configurada')
                        : t('adminStockPipeline.notConfigured', 'não configurada')}
                    </span>
                  </span>
                  <span className="rounded-md border border-border bg-muted/20 px-3 py-1.5">
                    <span className="text-foreground-subtle">
                      {t('adminStockPipeline.pixabay', 'Pixabay API')}:{' '}
                    </span>
                    <span
                      className={
                        stockInfo.pixabay_configured
                          ? 'text-emerald-600 dark:text-emerald-400'
                          : 'text-amber-600 dark:text-amber-400'
                      }
                    >
                      {stockInfo.pixabay_configured
                        ? t('adminStockPipeline.configured', 'configurada')
                        : t('adminStockPipeline.notConfigured', 'não configurada')}
                    </span>
                  </span>
                  <span className="rounded-md border border-border bg-muted/20 px-3 py-1.5">
                    <span className="text-foreground-subtle">
                      {t('adminStockPipeline.vecteezy', 'Vecteezy API')}:{' '}
                    </span>
                    <span
                      className={
                        stockInfo.vecteezy_configured
                          ? 'text-emerald-600 dark:text-emerald-400'
                          : 'text-amber-600 dark:text-amber-400'
                      }
                    >
                      {stockInfo.vecteezy_configured
                        ? t('adminStockPipeline.configured', 'configurada')
                        : t('adminStockPipeline.notConfigured', 'não configurada')}
                    </span>
                  </span>
                </div>
              </div>
            ) : (
              <p className="mt-4 text-xs text-muted-foreground">
                {t('adminStockPipeline.loadError', 'Erro ao carregar status do pipeline stock')}
              </p>
            )}
          </div>
        </TabsContent>

        <TabsContent value="runpod" className="mt-4 min-w-0">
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
                <Button
                  type="button"
                  size="sm"
                  className="gap-2"
                  onClick={handleSaveRunpod}
                  disabled={savingRp}
                >
                  {savingRp ? (
                    <Loader2 className="size-4 animate-spin" />
                  ) : (
                    <CheckCircle className="size-4" />
                  )}
                  {t('adminVideoRunpod.saveButton', 'Salvar integração')}
                </Button>
              </div>
            </div>

            <div className="mt-6 grid gap-4 sm:grid-cols-2">
              <div className="space-y-2 sm:col-span-2">
                <Label htmlFor="api_public_base_url">
                  {t('adminVideoRunpod.apiPublicUrl', 'URL pública da API (webhook)')}
                </Label>
                <Input
                  id="api_public_base_url"
                  placeholder="https://api.seudominio.com"
                  value={rpForm.api_public_base_url}
                  onChange={(e) =>
                    setRpForm((f) => ({ ...f, api_public_base_url: e.target.value }))
                  }
                  autoComplete="off"
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="runpod_ep">
                  {t('adminVideoRunpod.serverlessEndpoint', 'Endpoint Serverless (ID)')}
                </Label>
                <Input
                  id="runpod_ep"
                  value={rpForm.runpod_serverless_endpoint_id}
                  onChange={(e) =>
                    setRpForm((f) => ({ ...f, runpod_serverless_endpoint_id: e.target.value }))
                  }
                  autoComplete="off"
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="runpod_tpl">
                  {t('adminVideoRunpod.podTemplate', 'Template ID (Pod)')}
                </Label>
                <Input
                  id="runpod_tpl"
                  value={rpForm.runpod_pod_template_id}
                  onChange={(e) =>
                    setRpForm((f) => ({ ...f, runpod_pod_template_id: e.target.value }))
                  }
                  autoComplete="off"
                />
              </div>
              <div className="space-y-2 sm:col-span-2">
                <Label htmlFor="runpod_rest">
                  {t('adminVideoRunpod.restBase', 'REST RunPod (opcional)')}
                </Label>
                <Input
                  id="runpod_rest"
                  placeholder="https://rest.runpod.io/v1"
                  value={rpForm.runpod_rest_base_url}
                  onChange={(e) =>
                    setRpForm((f) => ({ ...f, runpod_rest_base_url: e.target.value }))
                  }
                  autoComplete="off"
                />
              </div>
              <div className="space-y-2 sm:col-span-2">
                <Label htmlFor="runpod_sv">
                  {t('adminVideoRunpod.serverlessBase', 'Base Serverless API (opcional)')}
                </Label>
                <Input
                  id="runpod_sv"
                  placeholder="https://api.runpod.ai/v2"
                  value={rpForm.runpod_serverless_api_base_url}
                  onChange={(e) =>
                    setRpForm((f) => ({ ...f, runpod_serverless_api_base_url: e.target.value }))
                  }
                  autoComplete="off"
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="runpod_path">
                  {t('adminVideoRunpod.renderPath', 'Caminho HTTP no Pod')}
                </Label>
                <Input
                  id="runpod_path"
                  placeholder="/render"
                  value={rpForm.runpod_pod_render_path}
                  onChange={(e) =>
                    setRpForm((f) => ({ ...f, runpod_pod_render_path: e.target.value }))
                  }
                  autoComplete="off"
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="runpod_port">
                  {t('adminVideoRunpod.httpPort', 'Porta HTTP no Pod')}
                </Label>
                <Input
                  id="runpod_port"
                  placeholder="8000"
                  value={rpForm.runpod_pod_http_port}
                  onChange={(e) =>
                    setRpForm((f) => ({ ...f, runpod_pod_http_port: e.target.value }))
                  }
                  inputMode="numeric"
                  autoComplete="off"
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="runpod_poll">
                  {t('adminVideoRunpod.pollSec', 'Intervalo poll (s)')}
                </Label>
                <Input
                  id="runpod_poll"
                  placeholder="3"
                  value={rpForm.runpod_pod_poll_interval_seconds}
                  onChange={(e) =>
                    setRpForm((f) => ({ ...f, runpod_pod_poll_interval_seconds: e.target.value }))
                  }
                  inputMode="decimal"
                  autoComplete="off"
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="runpod_boot">
                  {t('adminVideoRunpod.bootTimeout', 'Timeout subida Pod (s)')}
                </Label>
                <Input
                  id="runpod_boot"
                  placeholder="600"
                  value={rpForm.runpod_pod_startup_timeout_seconds}
                  onChange={(e) =>
                    setRpForm((f) => ({ ...f, runpod_pod_startup_timeout_seconds: e.target.value }))
                  }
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
                      placeholder={t(
                        'adminVideoRunpod.scriptApiKeyPlaceholder',
                        'Deixe vazio para reutilizar RUNPOD_API_KEY'
                      )}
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
                      {showRpScriptApiKey ? (
                        <EyeOff className="size-4" />
                      ) : (
                        <Eye className="size-4" />
                      )}
                    </Button>
                  </div>
                </div>
                <div className="space-y-2">
                  <Label htmlFor="script_qwen">
                    {t('adminVideoRunpod.scriptQwenEndpoint', 'Endpoint ID Qwen')}
                  </Label>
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
              <p className="text-xs font-medium text-foreground">
                {t('adminVideoRunpod.secretsTitle', 'Segredos')}
              </p>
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
                <Label htmlFor="wh_sec">
                  {t('adminVideoRunpod.webhookSecret', 'Segredo do webhook')}
                </Label>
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
                    {showRpWebhookSecret ? (
                      <EyeOff className="size-4" />
                    ) : (
                      <Eye className="size-4" />
                    )}
                  </Button>
                </div>
              </div>
            </div>
          </div>
        </TabsContent>
      </Tabs>
    </div>
  );
}
