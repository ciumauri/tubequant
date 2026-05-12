'use client';

import { useState, useEffect, useRef, useMemo, useCallback } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import {
  Copy,
  Download,
  Lightbulb,
  Mic,
  Image as ImageIcon,
  Images,
  FileText,
  CheckCircle2,
  Square,
  Loader2,
  Film,
  Gauge,
  AlertTriangle,
  RefreshCw,
  Trash2,
  X,
  Sparkles,
  Settings,
  Play,
  Pause,
  Clock,
  Minus,
  Plus,
} from 'lucide-react';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Progress } from '@/components/ui/progress';
import { ThumbnailCard } from '@/components/dashboard/thumbnail-card';
import { ImageSkeleton } from '@/components/dashboard/skeletons';
import { Dialog } from '@/components/ui/dialog';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { VisualScriptGenerationStatus } from './visual-script-generation-status';
import { SeoExtractor } from './llm/seo-extractor';
import { Link } from '@/components/link';
import { useSearchParams } from 'next/navigation';
import { useLocale } from '@/lib/contexts/locale-context';
import { t } from '@/lib/i18n/translate';
import {
  generateVisualScript,
  generateThumbnail,
  generateThumbnailAsync,
  getImageTaskStatus,
  getThumbnailVariations,
  generateImage,
  getThumbnailQuota,
  getImageProvidersAvailability,
  getThumbnailHistory,
  deleteThumbnailFromHistory,
  exportProductionGuide,
  getContentPlanById,
  updatePlanDay,
  getLaunchRoadmap,
  listLaunches,
  thumbnailPivotAsync,
  generateFinalVideoFromJson,
  enqueueRenderStitch,
  getEffectiveVideoRenderStrategy,
  getVideoTaskStatus,
  downloadGeneratedVideo,
  getMetaAiKitAvailability,
  deleteKitViralSceneAssets,
  startMetaAiKitImage,
  waitImageTaskUntilTerminal,
  type MetaAiKitAvailability,
  type ImageProvidersAvailability,
  type VisualSceneItem,
  type ThumbnailQuotaResponse,
  type ThumbnailHistoryItem,
  type ThumbnailVariationItem,
  type ThumbnailAudit,
  type VideoTaskStatusResponse,
  type StitchSubtitleStyle,
} from '@/lib/api/starter';
import { rescaleVisualSceneTimestamps } from '@/lib/utils/rescale-visual-scene-timestamps';
import {
  generateNarrationAsync,
  getNarrationStatus,
  fetchAudioAsBlobUrl,
  listAudioConfigs,
  listAudioProviders,
  listNoizVoices,
  listPollyVoices,
  normalizeNoizLang,
  type AudioConfig,
  type AudioProvider,
  type AudioProviderVoice,
} from '@/lib/api/audio';
import { getApiBaseUrl } from '@/lib/api/config';
import { guideRowsToKitStitchBeats, type GuideRowForStitch } from '@/lib/api/mappers';
import { useRenderStitchTaskPolling } from '@/lib/hooks/use-render-stitch-status';
import type { StitchBgmChoice } from '@/lib/api/constants';
import { parseTimeLabelToStartEndSeconds } from '@/lib/stitch-time-label';
import { getStoredToken } from '@/lib/api/auth';
import type { SeoExtractionResponse } from '@/lib/api/seo-extractor';
import { getOrFetchImageBlobUrl, invalidateImageCache } from '@/lib/image-cache';
import { toast } from '@/lib/utils/toast';

/** Rótulo de idioma para o filtro Noiz.ai (Kit Viral). */
/** Rótulo do filtro de idioma AWS Polly (LanguageName + código). */
function pollyLanguageOptionLabel(code: string, voices: AudioProviderVoice[]): string {
  const v = voices.find((x) => x.language_code === code);
  const nm = v?.language_name?.trim();
  return nm ? `${nm} (${code})` : code;
}

function noizLangMenuLabel(code: string, tr: (key: string, fallback: string) => string): string {
  const c = normalizeNoizLang(code);
  const map: Record<string, [string, string]> = {
    'pt-br': ['kitViral.noizLangPtBr', 'Português (BR)'],
    pt: ['kitViral.noizLangPt', 'Português'],
    en: ['kitViral.noizLangEn', 'English'],
    es: ['kitViral.noizLangEs', 'Español'],
    fr: ['kitViral.noizLangFr', 'Français'],
    de: ['kitViral.noizLangDe', 'Deutsch'],
    it: ['kitViral.noizLangIt', 'Italiano'],
    ja: ['kitViral.noizLangJa', '日本語'],
    zh: ['kitViral.noizLangZh', '中文'],
    ko: ['kitViral.noizLangKo', '한국어'],
    hi: ['kitViral.noizLangHi', 'हिन्दी'],
    ru: ['kitViral.noizLangRu', 'Русский'],
    nl: ['kitViral.noizLangNl', 'Nederlands'],
    pl: ['kitViral.noizLangPl', 'Polski'],
    tr: ['kitViral.noizLangTr', 'Türkçe'],
    ar: ['kitViral.noizLangAr', 'العربية'],
  };
  const row = map[c];
  if (row) return tr(row[0], row[1]);
  return c.length <= 12 ? c.toUpperCase() : c;
}

/** ID no storage (R2/fs) a partir da URL de preview da cena — usado para animar imagem no Meta. */
function metaAiSourceImageIdFromPreviewUrl(
  downloadUrl: string | null | undefined
): string | undefined {
  const dl = downloadUrl?.trim();
  if (!dl?.startsWith('/api/llm/generated-image/')) return undefined;
  const id = dl.replace('/api/llm/generated-image/', '').split('?')[0]?.trim();
  return id || undefined;
}

function storageVideoIdFromPreviewUrl(videoUrl: string | null | undefined): string | undefined {
  const v = videoUrl?.trim();
  if (!v?.startsWith('/api/video/generated-video/')) return undefined;
  const id = v.replace('/api/video/generated-video/', '').split('?')[0]?.trim();
  return id || undefined;
}

/** Preenche índices sem asset com o vizinho mais próximo (evita cena vazia no JSON). */
function alignScenePreviewUrls(urls: string[]): string[] {
  const fill = [...urls];
  let last = '';
  for (let i = 0; i < fill.length; i++) {
    if (fill[i]) last = fill[i];
    else fill[i] = last;
  }
  last = '';
  for (let i = fill.length - 1; i >= 0; i--) {
    if (fill[i]) last = fill[i];
    else fill[i] = last;
  }
  return fill;
}

export interface KitViralPayload {
  script?: string;
  formatted_script?: string;
  narration_ready_text?: string;
  niche?: string;
  subniche?: string;
  language?: string;
  topic?: string;
  thumbnail_concept?: string;
  thumbnail_text?: string;
  /** Opções de overlay (legado; preferir overlay vindo das ideias de thumb). */
  short_thumb_options?: string[];
  /** Índice da opção escolhida (0, 1, 2). */
  selected_thumb_option_index?: number;
  thumbnail_colors?: string;
  audio_url?: string;
  /** Path da API para download (ex.: /api/audio/download/narration_xxx.mp3). */
  audio_download_url?: string;
  /** Narração por config de áudio (config_id -> download_url + fingerprint do roteiro na geração). */
  narration_by_config?: Record<string, { download_url: string; script_fingerprint?: string }>;
  updated_at?: string;
  /** Motor F: guia de cenas (timestamp, áudio, prompt visual). */
  visual_scenes?: VisualSceneItem[];
  /** Script usado na última geração do guia visual (para não regerar ao reabrir o mesmo kit). */
  visual_scenes_from_script_id?: string;
  /** Falha na geração do guia para este script; não ficar em loading. */
  visual_scenes_failed_for_script_id?: string;
  /** Thumbnail gerada pela IA (Nano Banana). */
  generated_image_url?: string;
  /** URL de download (path) quando a imagem foi salva no storage. */
  generated_image_download_url?: string;
  generated_thumbnail_text?: string;
  /** Prompt em inglês usado na geração (para copiar). */
  generated_prompt_used?: string;
  /** @deprecated legado */
  extracted_thumb_overlay_text?: string;
  /** @deprecated legado */
  extracted_thumb_why?: string;
  /** @deprecated use short_thumb_options */
  extracted_thumb_options?: string[];
  /** Fingerprint do roteiro usado na última extração de overlay (legado). */
  extracted_from_script_id?: string;
  /** Quando a extração falha para este script, não ficar em loading eternamente. */
  extraction_failed_for_script_id?: string;
  /** Motor G: nota 0-100 do Simulador de CTR. */
  ctr_score?: number;
  /** flop_risk | potencial | viral_ready */
  ctr_status_key?: string;
  ctr_strengths?: string[];
  ctr_suggestion?: string;
  ctr_tips?: string[];
  /** Motor E: tier e modelo usados na última geração (standard = Imagen 4, pro = Nano Banana 2). */
  thumbnail_tier_at_generation?: 'pro' | 'cloudflare' | 'meta_ai';
  thumbnail_model_used?: string;
  /** Thumbnail Auto-Score (Groq Vision): auditoria pós-geração quando o usuário tem Groq BYOK. */
  thumbnail_audit?: ThumbnailAudit | null;
  /** Ideias de thumbnail geradas (Visual, Overlay, Type, Emotion, CTR). Persiste no plano junto com o vídeo. */
  thumbnail_ideas?: ThumbnailVariationItem[] | null;
  /** Previews das cenas (índice = linha do Guia de Produção). Persiste com o kit. image_url opcional quando só download_url está no storage. */
  scene_previews?: Array<{
    image_url?: string;
    download_url?: string | null;
    /** Clip gerado no Meta.ai (GET com auth). */
    video_download_url?: string | null;
  } | null>;
  /** Vídeo final renderizado (URLs de download). */
  final_video_urls?: string[] | null;
  /** B-roll do render final: imagens das cenas (Ken Burns) ou clipes Meta já gerados. */
  final_broll_source?: 'scene_images' | 'meta_scene_videos';
  /** Resultado do SEO Extractor Plus, persistido no vídeo do plano (por launch/day/video ou draft). */
  seo_extraction?: SeoExtractionResponse;
}

/** Resolve content_plan_id do launch (roadmap ou listLaunches). */
async function resolveContentPlanId(launchId: string): Promise<string | null> {
  try {
    const roadmap = await getLaunchRoadmap();
    if (roadmap.launch_id === launchId && roadmap.content_plan_id) return roadmap.content_plan_id;
  } catch {
    // ignore
  }
  try {
    const { launches } = await listLaunches();
    const launch = launches.find((l) => l.id === launchId);
    return launch?.content_plan_id ?? null;
  } catch {
    return null;
  }
}

type KitPlanContext =
  | { type: 'launch'; launchId: string; dayNumber: number; videoIndex: number }
  | { type: 'draft'; draftId: string };

/** URL estável no storage (GET com auth) — nunca `data:`. */
function isPersistedGeneratedImagePath(u: string | undefined | null): u is string {
  return typeof u === 'string' && u.startsWith('/api/llm/generated-image/');
}

/**
 * Garante que `generated_image_download_url` e `generated_image_url` fiquem alinhados
 * com o path da API (qualquer um dos dois basta; após refresh o ThumbnailCard precisa do path).
 */
function normalizeKitThumbnailUrls(kit: KitViralPayload): KitViralPayload {
  const u = kit.generated_image_url;
  const d = kit.generated_image_download_url;
  const path = [d, u].find((x) => isPersistedGeneratedImagePath(x));
  if (!path) return kit;
  const uIsData = typeof u === 'string' && u.startsWith('data:');
  return {
    ...kit,
    generated_image_download_url: d && !String(d).startsWith('data:') ? d : path,
    generated_image_url: uIsData ? u : u || path,
  };
}

const KIT_THUMB_SESSION_PREFIX = 'tubequant:kitViralPreviewThumb:';
/** Duplicado em localStorage para sobreviver a refresh / nova aba (sessionStorage por aba). */
const KIT_THUMB_LOCAL_PREFIX = 'tubequant:kitViralPreviewThumbLocal:';

function kitViralThumbSessionKey(context: KitPlanContext | null): string | null {
  if (!context) return null;
  if (context.type === 'launch') {
    return `lv:${context.launchId}:d${context.dayNumber}:v${context.videoIndex}`;
  }
  return `df:${context.draftId}`;
}

/** Há path estável de thumb (GET /api/llm/generated-image/...) no kit. */
function kitHasPersistedThumbPath(kit: KitViralPayload | null | undefined): boolean {
  if (!kit) return false;
  return (
    isPersistedGeneratedImagePath(kit.generated_image_download_url) ||
    isPersistedGeneratedImagePath(kit.generated_image_url)
  );
}

function readSessionPreviewThumb(key: string | null): { path: string } | null {
  if (!key || typeof window === 'undefined') return null;
  const parse = (raw: string | null): { path: string } | null => {
    if (!raw) return null;
    try {
      const j = JSON.parse(raw) as { path?: string };
      return isPersistedGeneratedImagePath(j.path) ? { path: j.path } : null;
    } catch {
      return null;
    }
  };
  const fromSess = parse(
    (() => {
      try {
        return sessionStorage.getItem(KIT_THUMB_SESSION_PREFIX + key);
      } catch {
        return null;
      }
    })()
  );
  if (fromSess) return fromSess;
  try {
    return parse(localStorage.getItem(KIT_THUMB_LOCAL_PREFIX + key));
  } catch {
    return null;
  }
}

function writeSessionPreviewThumb(key: string | null, path: string | undefined): void {
  if (!key || typeof window === 'undefined' || !isPersistedGeneratedImagePath(path)) return;
  const payload = JSON.stringify({ path });
  try {
    sessionStorage.setItem(KIT_THUMB_SESSION_PREFIX + key, payload);
  } catch {
    // quota / private mode
  }
  try {
    localStorage.setItem(KIT_THUMB_LOCAL_PREFIX + key, payload);
  } catch {
    // quota / private mode
  }
}

/** Merge de URLs da thumb: nunca persiste `data:` no plan_json; replica path estável. */
function mergeKitThumbnailForPlan(
  kit: KitViralPayload,
  existing: Record<string, unknown>
): {
  generated_image_url: string | undefined;
  generated_image_download_url: string | undefined;
  stablePath: string | undefined;
} {
  const eUrl = existing.generated_image_url;
  const eDl = existing.generated_image_download_url;
  const fromKitU =
    kit.generated_image_url === undefined
      ? typeof eUrl === 'string'
        ? eUrl
        : undefined
      : typeof kit.generated_image_url === 'string' && kit.generated_image_url.startsWith('data:')
        ? typeof eUrl === 'string'
          ? eUrl
          : undefined
        : (kit.generated_image_url as string | undefined);
  const fromKitD =
    kit.generated_image_download_url === undefined
      ? typeof eDl === 'string'
        ? eDl
        : undefined
      : typeof kit.generated_image_download_url === 'string' &&
          kit.generated_image_download_url.startsWith('data:')
        ? typeof eDl === 'string'
          ? eDl
          : undefined
        : (kit.generated_image_download_url as string | undefined);
  const stablePath = [fromKitD, fromKitU, eDl, eUrl]
    .filter((x): x is string => typeof x === 'string')
    .find((x) => isPersistedGeneratedImagePath(x));
  if (stablePath) {
    return {
      generated_image_url: stablePath,
      generated_image_download_url: stablePath,
      stablePath,
    };
  }
  return {
    generated_image_url: fromKitU,
    generated_image_download_url: fromKitD,
    stablePath: undefined,
  };
}

/** Persiste campos do kit no plano (backend). Usado para Meu Lançamento e drafts do Gerador. */
async function persistKitToPlan(
  kit: KitViralPayload,
  planContext: KitPlanContext | null,
  contentPlanIdRef?: { current: string | null }
): Promise<void> {
  if (!planContext) return;
  try {
    let planId: string | null;
    let dayNumber: number;
    let videoIndex: number;
    if (planContext.type === 'launch') {
      if (planContext.dayNumber < 9 || planContext.dayNumber > 18) return;
      planId = contentPlanIdRef?.current ?? null;
      if (!planId) {
        planId = await resolveContentPlanId(planContext.launchId);
        if (planId && contentPlanIdRef) contentPlanIdRef.current = planId;
      }
      dayNumber = planContext.dayNumber;
      videoIndex = planContext.videoIndex;
    } else {
      planId = planContext.draftId;
      dayNumber = 9;
      videoIndex = 1;
    }
    if (!planId) return;
    const res = await getContentPlanById(planId);
    const planObj =
      (res as { plan?: { plan_json?: string } }).plan ?? (res as { plan_json?: string });
    const planData = JSON.parse(planObj?.plan_json || '{}') as {
      days?: Array<{ day?: number; videos?: Record<string, unknown>[] }>;
    };
    const days = planData.days ?? [];
    const dayIndex = dayNumber - 9;
    const videoIdx = videoIndex - 1;
    const dayEntry = days[dayIndex];
    const videos = [...(dayEntry?.videos ?? [])];
    const existing = (videos[videoIdx] ?? {}) as Record<string, unknown>;
    const scenePreviews =
      kit.scene_previews?.map((p) => {
        if (!p) return null;
        const out: { download_url?: string; video_download_url?: string } = {};
        if (p.download_url?.startsWith('/')) out.download_url = p.download_url;
        if (p.video_download_url?.startsWith('/')) out.video_download_url = p.video_download_url;
        return Object.keys(out).length ? out : null;
      }) ?? existing.scene_previews;
    const scriptToStore = kit.script ?? kit.formatted_script ?? existing.script;
    const titleToStore = kit.topic ?? existing.title;
    const existingNarration =
      existing.narration_by_config &&
      typeof existing.narration_by_config === 'object' &&
      !Array.isArray(existing.narration_by_config)
        ? (existing.narration_by_config as Record<
            string,
            { download_url: string; script_fingerprint?: string }
          >)
        : {};
    const kitNarration =
      kit.narration_by_config &&
      typeof kit.narration_by_config === 'object' &&
      !Array.isArray(kit.narration_by_config)
        ? kit.narration_by_config
        : {};
    const mergedNarration = { ...existingNarration, ...kitNarration };
    const thumbForPlan = mergeKitThumbnailForPlan(kit, existing);
    videos[videoIdx] = {
      ...existing,
      script: scriptToStore ?? existing.script,
      formatted_script:
        kit.formatted_script ?? kit.script ?? existing.formatted_script ?? existing.script,
      narration_ready_text:
        kit.narration_ready_text ?? kit.script ?? existing.narration_ready_text ?? existing.script,
      title: titleToStore ?? existing.title,
      // Sempre gravar quando o kit traz o campo (ex.: vídeo final recém-renderizado); [] limpa links antigos.
      final_video_urls:
        kit.final_video_urls !== undefined && kit.final_video_urls !== null
          ? kit.final_video_urls
          : (existing.final_video_urls as string[] | undefined),
      generated_image_url: thumbForPlan.generated_image_url,
      generated_image_download_url: thumbForPlan.generated_image_download_url,
      audio_url: kit.audio_url ?? existing.audio_url,
      audio_download_url: kit.audio_download_url ?? existing.audio_download_url,
      narration_by_config:
        Object.keys(mergedNarration).length > 0 ? mergedNarration : existing.narration_by_config,
      generated_thumbnail_text: kit.generated_thumbnail_text ?? existing.generated_thumbnail_text,
      generated_prompt_used: kit.generated_prompt_used ?? existing.generated_prompt_used,
      thumbnail_tier_at_generation:
        kit.thumbnail_tier_at_generation ?? existing.thumbnail_tier_at_generation,
      thumbnail_model_used: kit.thumbnail_model_used ?? existing.thumbnail_model_used,
      thumbnail_audit: kit.thumbnail_audit ?? existing.thumbnail_audit,
      thumbnail_ideas: kit.thumbnail_ideas ?? existing.thumbnail_ideas,
      visual_scenes: kit.visual_scenes ?? existing.visual_scenes,
      visual_scenes_from_script_id:
        kit.visual_scenes_from_script_id ?? existing.visual_scenes_from_script_id,
      ...(typeof kit.visual_scenes_failed_for_script_id === 'string'
        ? { visual_scenes_failed_for_script_id: kit.visual_scenes_failed_for_script_id }
        : {}),
      short_thumb_options: kit.short_thumb_options ?? existing.short_thumb_options,
      selected_thumb_option_index:
        kit.selected_thumb_option_index ?? existing.selected_thumb_option_index,
      extracted_from_script_id: kit.extracted_from_script_id ?? existing.extracted_from_script_id,
      scene_previews: scenePreviews,
      final_broll_source: kit.final_broll_source ?? existing.final_broll_source,
      seo_extraction: kit.seo_extraction ?? existing.seo_extraction,
    };
    await updatePlanDay(planId, dayNumber, { videos });
    writeSessionPreviewThumb(kitViralThumbSessionKey(planContext), thumbForPlan.stablePath);
  } catch (e) {
    if (typeof console !== 'undefined' && console.warn) {
      console.warn('[Kit Viral] Falha ao persistir no plano:', e);
    }
    toast.warning(
      t(
        'kitViral.persistError',
        'Não foi possível salvar no servidor. Seus dados estão em memória.'
      )
    );
  }
}

/** Constrói KitViralPayload a partir do vídeo do plano (plan_json.days). */
function kitFromPlanVideo(
  v: Record<string, unknown>,
  planData: { niche?: string; subniche?: string },
  language: string
): KitViralPayload {
  const scriptText = Array.isArray(v.script)
    ? (v.script as string[]).join('\n')
    : String(v.script ?? '');
  const plain: KitViralPayload = {
    script: scriptText,
    formatted_script: scriptText,
    narration_ready_text: scriptText,
    topic: ((v.title as string) ?? '').trim(),
    niche: planData.niche ?? '',
    subniche: planData.subniche ?? planData.niche ?? '',
    language,
    thumbnail_concept: v.thumbnail_concept as string | undefined,
    thumbnail_text: v.thumbnail_text as string | undefined,
    visual_scenes: normalizeVisualScenesFromApi(
      (v.visual_scenes as unknown[] | null | undefined) ?? undefined
    ),
    visual_scenes_from_script_id: v.visual_scenes_from_script_id as string | undefined,
    visual_scenes_failed_for_script_id: v.visual_scenes_failed_for_script_id as string | undefined,
    short_thumb_options: v.short_thumb_options as string[] | undefined,
    selected_thumb_option_index: (v.selected_thumb_option_index as number) ?? 0,
    extracted_from_script_id: v.extracted_from_script_id as string | undefined,
    generated_image_url: v.generated_image_url as string | undefined,
    generated_image_download_url: v.generated_image_download_url as string | undefined,
    audio_url: v.audio_url as string | undefined,
    audio_download_url: v.audio_download_url as string | undefined,
    narration_by_config: v.narration_by_config as
      | Record<string, { download_url: string; script_fingerprint?: string }>
      | undefined,
    generated_thumbnail_text: v.generated_thumbnail_text as string | undefined,
    generated_prompt_used: v.generated_prompt_used as string | undefined,
    scene_previews: v.scene_previews as
      | Array<{
          image_url?: string;
          download_url?: string | null;
          video_download_url?: string | null;
        } | null>
      | undefined,
    final_video_urls: v.final_video_urls as string[] | undefined,
    final_broll_source: v.final_broll_source as 'scene_images' | 'meta_scene_videos' | undefined,
    thumbnail_tier_at_generation: v.thumbnail_tier_at_generation as
      | 'pro'
      | 'cloudflare'
      | 'meta_ai'
      | undefined,
    thumbnail_model_used: v.thumbnail_model_used as string | undefined,
    thumbnail_audit: v.thumbnail_audit as ThumbnailAudit | undefined,
    thumbnail_ideas: (v.thumbnail_ideas as ThumbnailVariationItem[] | undefined) ?? undefined,
    seo_extraction: v.seo_extraction as SeoExtractionResponse | undefined,
  };
  return normalizeKitThumbnailUrls(plain);
}

function getCountryBadge(language?: string): string {
  if (!language) return 'BR';
  const map: Record<string, string> = {
    'pt-br': '🇧🇷 BR',
    'pt-pt': '🇵🇹 PT',
    en: '🇺🇸 Global',
    es: '🇪🇸 ES',
  };
  return map[language] ?? language.toUpperCase();
}

/** Siglas conhecidas que forçamos soletradas (CGI -> C-G-I). Lista extensível. */
const SIGLAS_PARA_SOLETRAR = [
  'CGI',
  'NASA',
  'NATO',
  'FBI',
  'CIA',
  'CDC',
  'FDA',
  'HIV',
  'DNA',
  'RNA',
  'USA',
  'UK',
  'EU',
  'UN',
  'VR',
  'AR',
  'AI',
  'CEO',
  'API',
  'URL',
  'PDF',
  'HTML',
  'GPS',
  'USB',
  'HD',
  '4K',
  'UHD',
  'RPM',
  'MPH',
  'KPH',
  'AM',
  'PM',
  'AD',
  'BC',
  'IQ',
  'EQ',
  'VIP',
  'FAQ',
  'DIY',
  'MVP',
  'IPO',
];
/** Palavras comuns que NUNCA devem ser soletradas (EN, PT, ES, FR, IT). Só casamos [A-Z] ASCII, então ESTÁ/SÃO não entram. */
const STOPLIST_SOLETRAR = new Set([
  'I',
  'A',
  'O',
  'E',
  'U',
  'THE',
  'AND',
  'OR',
  'SO',
  'TO',
  'IN',
  'ON',
  'AT',
  'BY',
  'OF',
  'AS',
  'IS',
  'IT',
  'BE',
  'WE',
  'HE',
  'ME',
  'MY',
  'NO',
  'GO',
  'DO',
  'UP',
  'US',
  'AN',
  'IF',
  'OH',
  'ALL',
  'FOR',
  'NOT',
  'BUT',
  'HAD',
  'HAS',
  'HER',
  'HIM',
  'HIS',
  'OUR',
  'OUT',
  'SAY',
  'SHE',
  'WHO',
  'HOW',
  'NOW',
  'NEW',
  'OLD',
  'SEE',
  'WAY',
  'DAY',
  'MAY',
  'GET',
  'GOT',
  'LET',
  'PUT',
  'RUN',
  'SET',
  'SIT',
  'TRY',
  'USE',
  'VIA',
  'JOB',
  'TOP',
  'BIG',
  'END',
  'FIM',
  'COM',
  'SEM',
  'POR',
  'QUE',
  'NAO',
  'MAIS',
  'MUITO',
  'ESSE',
  'ESSA',
  'OS',
  'AS',
  'UM',
  'UMA',
  'UMS',
  'UMAS',
  'DEL',
  'DOS',
  'DAS',
  'PELO',
  'PELA',
  'NOS',
  'NAS',
  'ESTE',
  'ESTA',
  'ISTO',
  'AQUELE',
  'AQUELA',
  'CADA',
  'OUTRO',
  'MESMO',
  'MESMA',
  'ENTRE',
  'SOBRE',
  'DEPOIS',
  'ANTES',
  'QUANDO',
  'ONDE',
  'COMO',
  'ENTAO',
  'ASSIM',
  'APENAS',
  'AINDA',
  'SEMPRE',
  'NUNCA',
  'POUCO',
  'TUDO',
  'NADA',
  'ALGO',
  'ALGUEM',
  'AQUI',
  'ALI',
  'LA',
  'EU',
  'SE',
  'EM',
  'JA',
  'MAS',
  'SIM',
  'TE',
  'LE',
  'OU',
  'VO',
  'SU',
  'EL',
  'LA',
  'LOS',
  'LAS',
  'UN',
  'UNA',
  'ES',
  'EN',
  'SI',
  'YA',
  'AL',
  'SON',
  'SUS',
  'LES',
  'ESO',
  'ESA',
  'ESE',
  'LES',
  'UNE',
  'DES',
  'EST',
  'OUI',
  'NON',
  'AUX',
  'DANS',
  'SES',
  'CES',
  'IL',
  'LO',
  'GLI',
  'CHE',
  'SONO',
  'PER',
  'CON',
  'MA',
  'SU',
]);

/**
 * Limpa o roteiro para narração (ElevenLabs/Play.ht): remove [TEXTO], direções de cena,
 * notas entre parênteses, markdown; ajusta siglas (lista + genérico) e pontuação.
 */
function getCleanNarrationText(script: string): string {
  if (!script || typeof script !== 'string') return '';
  let text = script.trim();
  // 1. Remove qualquer texto entre colchetes
  text = text.replace(/\[.*?\]/g, '');
  // 2. Remove direções de cena
  const scenePatterns =
    /^\s*(Cena\s*\d*\s*:|Visual\s*:|Corte\s+para\s*:|Imagem\s+de\s*:|HOOK\s*:|ROTEIRO\s*:).*$/gim;
  text = text.replace(scenePatterns, '');
  // 3. Remove instruções entre parênteses
  text = text.replace(/\(.*?\)/g, '');
  // 4. Remove markdown
  text = text.replace(/\*\*/g, '').replace(/__/g, '');
  text = text.replace(/^#+\s*/gm, '');
  // 5. Junta linhas e normaliza espaços
  let clean = text
    .split(/\n/)
    .map((l) => l.trim())
    .filter(Boolean)
    .join(' ')
    .replace(/\s+/g, ' ');
  // 6. Siglas conhecidas: soletrar (CGI -> C-G-I)
  for (const sigla of SIGLAS_PARA_SOLETRAR) {
    const re = new RegExp('\\b' + sigla.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '\\b', 'gi');
    clean = clean.replace(re, sigla.split('').join('-'));
  }
  // 6b. Genérico: qualquer palavra só em MAIÚSCULAS (2–6 letras) que não seja palavra comum
  clean = clean.replace(/\b([A-Z]{2,6})\b/g, (word) =>
    STOPLIST_SOLETRAR.has(word.toUpperCase()) ? word : word.split('').join('-')
  );
  // 7. Códigos letra-número (B-25, P-51): hífen -> espaço
  clean = clean.replace(/\b([A-Za-z]+)-(\d+)\b/g, '$1 $2');
  // 8. Ponto e vírgula -> reticências (pausa dramática)
  clean = clean.replace(/;/g, ' ... ').replace(/\s+/g, ' ').trim();
  // 9. Sem espaço antes do ponto final (tom "continua" no ElevenLabs)
  clean = clean.replace(/\s+\.\s*$/, '.');
  return clean;
}

/** Fingerprint do texto de narração (detectar se o roteiro mudou após gerar áudio). */
function fingerprintNarrationText(cleanText: string): string {
  const t = (cleanText || '').trim().slice(0, 4000);
  if (!t) return '';
  let h = 2166136261;
  for (let i = 0; i < t.length; i++) {
    h ^= t.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return (h >>> 0).toString(36);
}

/**
 * Texto base para Guia de Produção, PDF e Motor F (fatiamento por palavras / N cenas).
 * Prioriza `script` / `formatted_script` (roteiro do card) para a coluna "Narração" bater com o original;
 * usa `narration_ready_text` só se o roteiro estiver vazio ou muito curto.
 */
function getScriptTextForKitGuide(kit: KitViralPayload | null | undefined): string {
  if (!kit) return '';
  const fromScript = getCleanNarrationText(kit.script || kit.formatted_script || '').trim();
  if (fromScript.length >= 50) return fromScript;
  const ready = getCleanNarrationText(kit.narration_ready_text || '').trim();
  return ready || fromScript;
}

function getScriptTextForVisualMotor(kit: KitViralPayload | null | undefined): string {
  return getScriptTextForKitGuide(kit);
}

/**
 * Texto para legendas do vídeo final: evita meta-respostas da LLM em `narration_ready_text`
 * (ex.: "I'm ready to craft…", "TEXT TO EXPAND") quando existe roteiro do card.
 */
function pickSubtitlesScriptForVideo(kit: KitViralPayload | null | undefined): string {
  if (!kit) return '';
  const ready = (kit.narration_ready_text || '').trim();
  const head = ready.slice(0, 2500);
  const looksLikeLlmMeta =
    /\bI'?m ready to craft\b/i.test(head) ||
    /\bsource material you want mirrored\b/i.test(head) ||
    /\bTEXT\s+TO\s+EXPAND\b/i.test(head) ||
    /\bhigh[\s-]impact retention script\b/i.test(head);
  const fromCard = (kit.script || kit.formatted_script || '').trim();
  if (looksLikeLlmMeta && fromCard.length >= 20) {
    return getCleanNarrationText(kit.script || kit.formatted_script || '');
  }
  return getCleanNarrationText(ready || kit.script || '');
}

/**
 * Identifica de forma estável o roteiro enviado ao Motor F (texto completo + hash).
 * Evita tratar como “mesmo roteiro” só os 400 primeiros caracteres e divergência roteiro cru vs texto do motor.
 */
function getVisualScriptFingerprint(scriptForMotor: string): string {
  if (scriptForMotor.length < 50) return '';
  let h = 2166136261;
  for (let i = 0; i < scriptForMotor.length; i++) {
    h ^= scriptForMotor.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return `${scriptForMotor.length}_${(h >>> 0).toString(36)}`;
}

/** Normaliza itens vindos da API / plan_json (snake_case e defaults). */
function normalizeVisualScenesFromApi(scenes: unknown[] | null | undefined): VisualSceneItem[] {
  if (!Array.isArray(scenes)) return [];
  return scenes.map((raw) => {
    const r = raw as Record<string, unknown>;
    const ts = r.timestamp_estimated ?? r.timestampEstimated;
    const audio = r.audio_segment ?? r.audioSegment;
    const desc = r.scene_description_pt ?? r.sceneDescriptionPt;
    const prompt = r.scene_prompt_en ?? r.scenePromptEn;
    const stockQ =
      r.stock_video_query ?? r.stockVideoQuery ?? r.video_stock_query ?? r.stock_search_query;
    const vp = r.video_prompt_en ?? r.videoPromptEn;
    return {
      timestamp_estimated: typeof ts === 'string' ? ts : String(ts ?? ''),
      audio_segment: typeof audio === 'string' ? audio : String(audio ?? ''),
      scene_description_pt: typeof desc === 'string' ? desc : String(desc ?? ''),
      scene_prompt_en: typeof prompt === 'string' ? prompt : String(prompt ?? ''),
      video_prompt_en: typeof vp === 'string' ? vp : vp != null ? String(vp) : undefined,
      stock_video_query:
        typeof stockQ === 'string' ? stockQ : stockQ != null ? String(stockQ) : undefined,
    };
  });
}

/**
 * Prepara parágrafos para legendas SRT: remove só marcadores de cena ([GANCHO], etc.),
 * mantém numerais (1., 2., …) e texto igual ao que é falado na narração.
 */
function getSubtitlesParagraphs(script: string): string[] {
  if (!script || typeof script !== 'string') return [];
  let text = script.trim();
  // Remove apenas marcadores entre colchetes ([GANCHO], [DESENVOLVIMENTO], etc.) — não falados
  text = text.replace(/\[.*?\]/g, '');
  // Remove direções de cena (linha inteira)
  const scenePatterns =
    /^\s*(Cena\s*\d*\s*:|Visual\s*:|Corte\s+para\s*:|Imagem\s+de\s*:|HOOK\s*:|ROTEIRO\s*:).*$/gim;
  const lines = text
    .split(/\n/)
    .map((l) => l.trim())
    .filter(Boolean);
  const cleanLines = lines.filter((line) => !scenePatterns.test(line));
  // Remove instruções entre parênteses (ex.: (pausa))
  const noParentheses = cleanLines
    .map((line) => line.replace(/\(.*?\)/g, '').trim())
    .filter(Boolean);
  // Remove só markdown forte; mantém números e pontuação
  const noMarkdown = noParentheses.map((line) =>
    line
      .replace(/\*\*/g, '')
      .replace(/__/g, '')
      .replace(/^#+\s*/gm, '')
  );
  const textWithParagraphs = noMarkdown.join('\n').trim();

  let paragraphs = textWithParagraphs
    .split(/\n{2,}/g)
    .map((p) => p.trim())
    .filter(Boolean);

  if (paragraphs.length === 1 && paragraphs[0]!.length > 600) {
    const chunks = paragraphs[0]!.split(/(?<=[.!?])\s+(?=[A-ZÀ-ÿ"“])/);
    if (chunks.length > 1) {
      paragraphs = chunks.map((c) => c.trim()).filter((c) => c.length >= 20);
    }
  }

  if (paragraphs.length === 1) {
    const byLine = textWithParagraphs
      .split('\n')
      .map((l) => l.trim())
      .filter(Boolean);
    if (byLine.length > 3) {
      paragraphs = byLine.reduce((acc: string[], line) => {
        if (line.length < 50 && acc.length > 0) {
          acc[acc.length - 1] += ' ' + line;
        } else {
          acc.push(line);
        }
        return acc;
      }, []);
    }
  }

  return paragraphs.filter((p) => p.length >= 3 && !/^\d{1,3}$/.test(p) && !/^[\d.,\s]+$/.test(p));
}

/** Uma linha do Guia Viral de Produção: tempo, narração literal, descrição da cena (PT), prompt B-roll (EN). */
export interface ViralProductionGuideRow {
  timeLabel: string;
  /** Texto exato do roteiro nesta cena. */
  narrationText: string;
  /** Plano de cena em português (o que aparece na tela). */
  sceneDescriptionPt: string;
  /** Prompt EN para imagem (IA). */
  suggestedVisual: string;
  /** Prompt EN para vídeo por IA (text-to-video: movimento, câmera, ação). */
  videoPromptEn: string;
  /** Frase curta EN para busca em stock de vídeo (não é o prompt de imagem). */
  stockVideoQuery: string;
}

const WPM = 155;
/** Referência ~7s por batida no cálculo de N linhas (Motor F / API); durações reais no guia usam jitter. */
const GUIDE_SECONDS_PER_BEAT = 7;
/** Diferença mínima (s) entre fim do guia e duração do MP3 para mostrar aviso — áudio é referência do ritmo; guia deve ser regerado se divergir muito. */
const GUIDE_AUDIO_MISMATCH_THRESHOLD_SEC = 5;

/** Multiplicador determinístico ~[0.84, 1.20] por linha — evita cadência idêntica cena a cena. */
function guideJitterMultiplier(rowIndex: number): number {
  let h = 2166136261 ^ rowIndex;
  h = Math.imul(h ^ (h >>> 15), h | 1);
  h ^= h + Math.imul(h ^ (h >>> 7), h | 61);
  const u = ((h >>> 0) % 10000) / 10000;
  return Math.round((0.84 + u * 0.36) * 10000) / 10000;
}
const GUIDE_MAX_WORDS_PER_ROW = Math.max(10, Math.round((WPM * GUIDE_SECONDS_PER_BEAT) / 60));
const GUIDE_MAX_ROWS = 260;

/** Proporções para thumbnail e imagens de cenas (vídeo, Shorts, quadrado). Labels via `t('kitViral.aspectRatio*')`. */
const ASPECT_RATIO_IDS = ['16:9', '9:16', '1:1'] as const;

/** Modelos Workers AI (TubeQuant AI) para thumb + cenas. */
const CLOUDFLARE_SCENE_MODELS: { id: string; label: string }[] = [
  { id: '@cf/leonardo/phoenix-1.0', label: 'Leonardo Phoenix' },
  { id: '@cf/stabilityai/stable-diffusion-xl-base-1.0', label: 'Stable Diffusion XL' },
  { id: '@cf/lykon/dreamshaper-8-lcm', label: 'Dreamshaper 8 LCM' },
  { id: '@cf/bytedance/stable-diffusion-xl-lightning', label: 'SDXL Lightning' },
];

/** Modelos Gemini (Gemini Pro) para thumb + cenas. */
const GEMINI_SCENE_MODELS: { id: string; label: string }[] = [
  { id: 'gemini-3.1-flash-image-preview', label: 'Nano Banana 2' },
  { id: 'gemini-3-pro-image-preview', label: 'Nano Banana Pro' },
  { id: 'imagen-4.0-generate-001', label: 'Imagen 4' },
];

function formatMMSS(totalSeconds: number): string {
  const t = Math.max(0, Math.round(totalSeconds));
  const m = Math.floor(t / 60);
  const s = t % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

/** Primeira batida em 0:00 na UI/PDF (Motor F às vezes desloca o início). */
function rebaseGuideTimeLabelsToStartAtZero(
  rows: ViralProductionGuideRow[]
): ViralProductionGuideRow[] {
  if (rows.length === 0) return rows;
  const first = parseTimeLabelToStartEndSeconds(rows[0]!.timeLabel);
  if (first == null) return rows;
  const offset = first.start;
  if (offset <= 0) return rows;
  return rows.map((row) => {
    const p = parseTimeLabelToStartEndSeconds(row.timeLabel);
    if (p == null) return row;
    return {
      ...row,
      timeLabel: `${formatMMSS(p.start - offset)}-${formatMMSS(p.end - offset)}`,
    };
  });
}

/**
 * Rótulo de intervalo do guia: `00:00-00:06` (segundos inteiros).
 * Aceita `0:00-0:05`, `0:00 - 0:05`, `0:11-0:17.5`, travessões, etc.
 */
function formatTimeLabelCompact(raw: string): string {
  const p = parseTimeLabelToStartEndSeconds(raw);
  if (p) {
    return `${formatMMSS(p.start)}-${formatMMSS(p.end)}`;
  }
  const s = (raw || '').trim();
  return s || `${formatMMSS(0)}-${formatMMSS(GUIDE_SECONDS_PER_BEAT)}`;
}

/**
 * PicoClaw / retenção: cada linha pode começar por `m:ss-mm:ss` antes do texto da narração.
 * Devolve batidas na ordem do roteiro (corpo por linha, continuações sem novo timestamp acumulam).
 */
function parseRetentionInlineBeats(raw: string): Array<{ timeLabel: string; bodyRaw: string }> {
  const text = (raw || '').replace(/\r\n/g, '\n').replace(/[–—]/g, '-');
  const lines = text.split('\n');
  const head =
    /^\s*(\d{1,2}:\d{2})\s*-\s*(\d{1,2}:\d{2})\s*(.*)$/;
  type Acc = { timeLabel: string; bodyLines: string[] };
  const chunks: Acc[] = [];
  let current: Acc | null = null;
  for (const line of lines) {
    const m = line.match(head);
    if (m) {
      if (current) chunks.push(current);
      current = {
        timeLabel: `${m[1]}-${m[2]}`,
        bodyLines: [m[3].trim()].filter(Boolean),
      };
    } else if (current) {
      const t = line.trim();
      if (t) current.bodyLines.push(t);
    }
  }
  if (current) chunks.push(current);
  return chunks
    .map((c) => ({
      timeLabel: c.timeLabel,
      bodyRaw: c.bodyLines.join('\n').trim(),
    }))
    .filter((c) => c.bodyRaw.length > 0);
}

/**
 * Batidas PicoClaw no card + prompts do Motor F por índice (exige regenerar guia visual após PicoClaw
 * para N batidas = N cenas).
 */
function buildGuideFromRetentionBeats(
  beats: Array<{ timeLabel: string; bodyRaw: string }>,
  visualScenes: VisualSceneItem[] | undefined
): ViralProductionGuideRow[] {
  const vs = visualScenes ?? [];
  const rows: ViralProductionGuideRow[] = [];
  for (let i = 0; i < beats.length; i++) {
    const beat = beats[i]!;
    const s = vs[i];
    rows.push({
      timeLabel: formatTimeLabelCompact(beat.timeLabel),
      narrationText: getCleanNarrationText(beat.bodyRaw),
      sceneDescriptionPt: (s?.scene_description_pt || '').trim(),
      suggestedVisual: (s?.scene_prompt_en || '').trim(),
      videoPromptEn: (s?.video_prompt_en || '').trim(),
      stockVideoQuery: (s?.stock_video_query || '').trim(),
    });
  }
  return rows;
}

type VisualSceneLike = {
  timestamp_estimated?: string;
  audio_segment?: string;
  scene_description_pt?: string;
  scene_prompt_en?: string;
  video_prompt_en?: string;
  stock_video_query?: string;
};

/**
 * Uma linha do guia por cena do Motor F (áudio + prompt já alinhados).
 * Evita calculateSyncGuide, que com poucas cenas vs. muitas linhas repetia o prompt da 1.ª cena.
 */
function buildGuideFromAlignedVisualScenes(
  visualScenes: VisualSceneLike[]
): ViralProductionGuideRow[] {
  const rows: ViralProductionGuideRow[] = [];
  for (const s of visualScenes) {
    const nar = (s.audio_segment || '').trim();
    const pr = (s.scene_prompt_en || '').trim();
    if (!nar || !pr) continue;
    rows.push({
      timeLabel: formatTimeLabelCompact(s.timestamp_estimated || ''),
      narrationText: nar,
      sceneDescriptionPt: (s.scene_description_pt || '').trim(),
      suggestedVisual: pr,
      videoPromptEn: (s.video_prompt_en || '').trim(),
      stockVideoQuery: (s.stock_video_query || '').trim(),
    });
  }
  return rows;
}

/** Converte timeLabel `00:00-00:10` em duração em segundos. Sincronizado com o guia. */
function parseDurationFromTimeLabel(timeLabel: string): number {
  const p = parseTimeLabelToStartEndSeconds(timeLabel);
  if (p == null) return GUIDE_SECONDS_PER_BEAT;
  return Math.max(1, p.end - p.start);
}

/** Fim do último intervalo "MM:SS - MM:SS" do guia → duração total em segundos (SEO / capítulos). */
function parseEndSecondsFromTimeLabel(timeLabel: string): number | undefined {
  const p = parseTimeLabelToStartEndSeconds(timeLabel);
  if (p == null) return undefined;
  return p.end;
}

/**
 * Linhas do guia por batida (~7s referência para contagem de linhas). Durações efetivas variam
 * com o texto + `guideJitterMultiplier` (ritmo assimétrico).
 * Usado só quando o Motor F não traz todas as cenas com narração+preenchidas — senão prefira
 * `buildGuideFromAlignedVisualScenes` (uma linha por cena, sem repetir o prompt da 1.ª linha).
 */
function calculateSyncGuide(
  cleanScript: string,
  visualScenes: Array<{
    scene_prompt_en?: string;
    video_prompt_en?: string;
    scene_description_pt?: string;
    stock_video_query?: string;
  }>,
  wpm = WPM
): ViralProductionGuideRow[] {
  if (!cleanScript?.trim() || !visualScenes?.length) return [];
  const words = cleanScript.trim().split(/\s+/).filter(Boolean);
  const totalWords = words.length;
  if (totalWords === 0) return [];

  const numScenes = visualScenes.length;
  const minRowsForPacing = Math.max(1, Math.ceil(totalWords / GUIDE_MAX_WORDS_PER_ROW));
  const numRows = Math.min(GUIDE_MAX_ROWS, Math.max(minRowsForPacing, numScenes));

  const wordsPerSec = wpm / 60;
  const guide: ViralProductionGuideRow[] = [];
  let currentTime = 0;
  let wordIdx = 0;

  /** Distribui índices de cena ao longo de todas as linhas (evita blocos enormes na 1.ª cena). */
  const sceneSlotForRow = (rowIndex: number) => {
    if (numScenes <= 1) return 0;
    if (numRows <= 1) return 0;
    const t = (rowIndex + 0.5) / numRows;
    return Math.min(numScenes - 1, Math.floor(t * numScenes));
  };

  const baseWordsPerRow = Math.floor(totalWords / numRows);
  const extraWordSlots = totalWords % numRows;

  for (let i = 0; i < numRows; i++) {
    const startIdx = wordIdx;
    const wordsThisRow = baseWordsPerRow + (i < extraWordSlots ? 1 : 0);
    const endIdx = startIdx + wordsThisRow;
    wordIdx = endIdx;
    const sceneWords = words.slice(startIdx, endIdx);
    const sceneText = sceneWords.join(' ');
    const wordCount = sceneWords.length;
    let durationSec = wordCount / wordsPerSec;
    durationSec *= guideJitterMultiplier(i);
    durationSec = Math.max(1.5, Math.min(18, durationSec));
    const endTime = currentTime + durationSec;
    const slot = sceneSlotForRow(i);
    const scene = visualScenes[slot]!;
    guide.push({
      timeLabel: `${formatMMSS(currentTime)}-${formatMMSS(endTime)}`,
      narrationText: sceneText,
      sceneDescriptionPt: (scene.scene_description_pt || '').trim(),
      suggestedVisual: scene.scene_prompt_en ?? '',
      videoPromptEn: (scene.video_prompt_en ?? '').trim(),
      stockVideoQuery: (scene.stock_video_query ?? '').trim(),
    });
    currentTime = endTime;
  }
  return guide;
}

/**
 * Fallback quando não há visual_scenes: uma linha por frase, tempo ~155 wpm, B-roll vazio.
 */
function getEditingGuideFallback(narrationText: string, wpm = WPM): ViralProductionGuideRow[] {
  if (!narrationText || !narrationText.trim()) return [];
  const sentences = narrationText
    .split(/(?<=[.!?])\s+/)
    .map((s) => s.trim())
    .filter(Boolean);
  if (sentences.length === 0) return [];

  const rows: ViralProductionGuideRow[] = [];
  let startSec = 0;
  const wordsPerSec = wpm / 60;

  sentences.forEach((seg, si) => {
    const wordCount = seg.split(/\s+/).filter(Boolean).length;
    let durationSec = wordCount / wordsPerSec;
    durationSec *= guideJitterMultiplier(si);
    durationSec = Math.max(1.5, Math.min(18, durationSec));
    const endSec = startSec + durationSec;
    rows.push({
      timeLabel: `${formatMMSS(startSec)}-${formatMMSS(endSec)}`,
      narrationText: seg,
      sceneDescriptionPt: '',
      suggestedVisual: '',
      videoPromptEn: '',
      stockVideoQuery: '',
    });
    startSec = endSec;
  });
  return rows;
}

/** Frase para overlay: sempre máx. 4 palavras. Fonte única = Meu Lançamento → Kit Viral (nunca regerar). */
function toShortOverlay(text: string | undefined, maxWords = 4): string {
  if (!text || typeof text !== 'string') return '';
  const words = text.trim().toUpperCase().split(/\s+/).filter(Boolean).slice(0, maxWords);
  return words.join(' ');
}
function isShortOverlay(text: string | undefined, maxWords = 4): boolean {
  if (!text || typeof text !== 'string') return false;
  const words = text.trim().split(/\s+/).filter(Boolean);
  return words.length <= maxWords && words.length >= 1;
}

/** Formato universal para outras IAs: Typography Integration (sem contradição ZERO TEXT). */
function buildThumbPrompt(concept?: string, shortThumbText?: string): string {
  const central = (concept ?? '').trim() || 'Central visual based on the video topic.';
  const overlay = toShortOverlay(shortThumbText) || (shortThumbText ?? '').trim().toUpperCase();
  if (overlay) {
    return (
      `Cinematic YouTube thumbnail, high contrast, vibrant colors. Central Visual: ${central}. ` +
      `Typography Integration: Write the text "${overlay}" in a massive, bold yellow font in the upper left corner. ` +
      'Ensure the text is clear, legible, and integrated into the scene. NO other random letters or labels elsewhere.'
    );
  }
  return `Cinematic YouTube thumbnail, high contrast, vibrant colors. Central Visual: ${central}. The image must contain ZERO text.`;
}

/** Texto para copiar e colar em outras IAs (só a linha de tipografia). */
function copyTextForThumbFormat(shortThumbText: string): string {
  const t = (shortThumbText || '').trim().toUpperCase() || 'WATCH NOW';
  return `Typography Integration: Large bold text saying "${t}".`;
}

/** Gauge semicircular 0–100: gradiente Vermelho (0–40) → Amarelo (41–75) → Verde (76–100). Usado no Auto-Score. */
function AutoScoreGauge({ value }: { value: number }) {
  const v = Math.max(0, Math.min(100, value));
  const r = 48;
  const circumference = Math.PI * r;
  const strokeDash = (v / 100) * circumference;
  const centerX = 60;
  const centerY = 58;
  return (
    <div
      className="relative inline-flex items-center justify-center"
      style={{ width: 120, height: 72 }}
    >
      <svg width="120" height="72" viewBox="0 0 120 72" className="overflow-visible">
        <defs>
          <linearGradient id="auto-score-gauge-gradient" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="rgb(239,68,68)" />
            <stop offset="40%" stopColor="rgb(234,179,8)" />
            <stop offset="75%" stopColor="rgb(34,197,94)" />
            <stop offset="100%" stopColor="rgb(34,197,94)" />
          </linearGradient>
        </defs>
        <path
          d={`M ${24} ${72 - 24} A ${r} ${r} 0 0 1 ${120 - 24} ${72 - 24}`}
          fill="none"
          stroke="var(--muted)"
          strokeWidth="10"
          strokeLinecap="round"
        />
        <path
          d={`M ${24} ${72 - 24} A ${r} ${r} 0 0 1 ${120 - 24} ${72 - 24}`}
          fill="none"
          stroke="url(#auto-score-gauge-gradient)"
          strokeWidth="10"
          strokeLinecap="round"
          strokeDasharray={`${circumference} ${circumference}`}
          strokeDashoffset={circumference - strokeDash}
          style={{ transform: 'rotate(0deg)', transformOrigin: `${centerX}px ${centerY}px` }}
        />
      </svg>
      <span
        className="absolute text-2xl font-bold tabular-nums text-foreground"
        style={{ left: '50%', top: centerY - 4, transform: 'translate(-50%, -50%)' }}
        aria-hidden
      >
        {Math.round(v)}%
      </span>
    </div>
  );
}

/** Badge de status do Auto-Score (baixo / potencial / viral). */
function AutoScoreStatusBadge({
  score,
  t,
}: {
  score: number;
  t: (key: string, fallback: string) => string;
}) {
  if (score < 50) {
    return (
      <span className="mt-1 inline-flex items-center gap-1 rounded-full bg-red-500/20 px-2.5 py-0.5 text-xs font-medium text-red-600 dark:text-red-400">
        <AlertTriangle className="h-3 w-3" />
        {t('kitViral.autoScoreLow', 'Ajustar (legibilidade/contraste)')}
      </span>
    );
  }
  if (score >= 76) {
    return (
      <span className="mt-1 inline-flex items-center gap-1 rounded-full bg-emerald-500/20 px-2.5 py-0.5 text-xs font-medium text-emerald-600 dark:text-emerald-400">
        🔥 {t('kitViral.autoScoreViral', 'Viral Ready')}
      </span>
    );
  }
  return (
    <span className="mt-1 inline-flex items-center gap-1 rounded-full bg-amber-500/20 px-2.5 py-0.5 text-xs font-medium text-amber-600 dark:text-amber-400">
      <CheckCircle2 className="h-3 w-3" />
      {t('kitViral.autoScorePotencial', 'Potencial (bom desempenho)')}
    </span>
  );
}

export function KitViralDashboard() {
  useLocale();
  const [kit, setKit] = useState<KitViralPayload | null>(null);
  /** Nome do lançamento / canal (Meu Lançamento) ou `channel_title` no plan_json, para o cabeçalho. */
  const [kitHeaderChannelName, setKitHeaderChannelName] = useState<string | null>(null);
  const [loadingFromPlan, setLoadingFromPlan] = useState(false);
  const [copied, setCopied] = useState<'script' | 'narration' | 'thumb' | null>(null);
  const [copiedSceneIndex, setCopiedSceneIndex] = useState<number | null>(null);
  const [copiedVideoPromptIndex, setCopiedVideoPromptIndex] = useState<number | null>(null);
  const [generatingVisualScript, setGeneratingVisualScript] = useState(false);
  /** Etapas simuladas (0–2) enquanto o Motor F corre; reduz percepção de “travamento”. */
  const [visualGuideStageIndex, setVisualGuideStageIndex] = useState(0);
  const [exportingPdf, setExportingPdf] = useState(false);
  const [generatingThumbnail, setGeneratingThumbnail] = useState(false);
  const [generatingNarration, setGeneratingNarration] = useState(false);
  const [seoExtracting, setSeoExtracting] = useState(false);
  const [narrationProgress, setNarrationProgress] = useState<{
    progress: number;
    current_step?: string;
  } | null>(null);
  const [thumbnailProgress, setThumbnailProgress] = useState<{
    progress: number;
    current_step?: string;
  } | null>(null);
  const [finalVideoProgress, setFinalVideoProgress] = useState<{
    progress: number;
    current_step?: string;
  } | null>(null);
  const [generatingFinalVideo, setGeneratingFinalVideo] = useState(false);
  /** Task Celery ``render-stitch`` — o hook faz poll até ``completed`` / ``failed``. */
  const [renderStitchTaskId, setRenderStitchTaskId] = useState<string | null>(null);
  /** Stitch: trilha e estilo de legenda (só usado fora de local_stock / híbrido). */
  const [stitchBgmKey, setStitchBgmKey] = useState<StitchBgmChoice>('NONE');
  const [stitchSubtitleStyle, setStitchSubtitleStyle] = useState<StitchSubtitleStyle>('subtitle');
  const [audioBlobUrl, setAudioBlobUrl] = useState<string | null>(null);
  /** Duração real do ficheiro de narração (metadata); o guia não é escalado a isto — só aviso se divergir. */
  const [narrationProbeDurationSec, setNarrationProbeDurationSec] = useState<number | null>(null);
  const narrationAudioRef = useRef<HTMLAudioElement | null>(null);
  const [narrationUiPlaying, setNarrationUiPlaying] = useState(false);
  const [audioConfigs, setAudioConfigs] = useState<AudioConfig[]>([]);
  const [selectedAudioConfigId, setSelectedAudioConfigId] = useState<string>('');
  const [audioProviders, setAudioProviders] = useState<AudioProvider[]>([]);
  /** Vozes Noiz.ai por config_id (API GET /v1/voices built-in + custom). */
  const [noizVoicesByConfig, setNoizVoicesByConfig] = useState<
    Record<string, AudioProviderVoice[]>
  >({});
  const [noizVoicesLoading, setNoizVoicesLoading] = useState<Record<string, boolean>>({});
  /** Vozes AWS Polly por config (DescribeVoices na região da config). */
  const [pollyVoicesByConfig, setPollyVoicesByConfig] = useState<
    Record<string, AudioProviderVoice[]>
  >({});
  const [pollyEnginesByConfig, setPollyEnginesByConfig] = useState<
    Record<string, { id: string; name: string }[]>
  >({});
  const [pollyVoicesLoading, setPollyVoicesLoading] = useState<Record<string, boolean>>({});
  const [ttsOverridesByConfig, setTtsOverridesByConfig] = useState<
    Record<
      string,
      {
        voice_id?: string;
        model_id?: string;
        custom_voice_id?: string;
        voice_settings?: Record<string, unknown>;
      }
    >
  >({});
  const [thumbnailModelTier, setThumbnailModelTier] = useState<'pro' | 'cloudflare' | 'meta_ai'>(
    'cloudflare'
  );
  const [thumbnailQuota, setThumbnailQuota] = useState<ThumbnailQuotaResponse | null>(null);
  const [imageProviders, setImageProviders] = useState<ImageProvidersAvailability | null>(null);
  const [thumbnailHistory, setThumbnailHistory] = useState<ThumbnailHistoryItem[]>([]);
  const [thumbnailIdeas, setThumbnailIdeas] = useState<ThumbnailVariationItem[] | null>(null);
  const [loadingThumbnailIdeas, setLoadingThumbnailIdeas] = useState(false);
  const [pivotModalOpen, setPivotModalOpen] = useState(false);
  const [pivotFeedback, setPivotFeedback] = useState('');
  const [pivotLoading, setPivotLoading] = useState(false);
  const [deletingGalleryId, setDeletingGalleryId] = useState<string | null>(null);
  const [thumbnailPreviewPrompt, setThumbnailPreviewPrompt] = useState<string | null>(null);
  const lastPivotDataUrlRef = useRef<{ dataUrl: string; pathUrl: string } | null>(null);
  /** Índices das linhas em que a geração de imagem está a decorrer (permite várias em paralelo). */
  const [generatingSceneImageIndices, setGeneratingSceneImageIndices] = useState<Set<number>>(
    new Set()
  );
  /** Geração sequencial de todas as cenas com prompt (evita clique duplo). */
  const [generatingAllSceneImages, setGeneratingAllSceneImages] = useState(false);
  const batchSceneImagesLockRef = useRef(false);
  /** Geração sequencial de vídeos Meta por cena (após imagens no storage). */
  const [sceneImageModel, setSceneImageModel] = useState<string>(CLOUDFLARE_SCENE_MODELS[0].id);
  const [sceneImageAspectRatio, setSceneImageAspectRatio] = useState<'16:9' | '9:16' | '1:1'>(
    '16:9'
  );
  /** Pré-visualizações de cena: Meta quando o motor de geração (acima) é Meta AI; caso contrário Workers. */
  const [metaAiKitStatus, setMetaAiKitStatus] = useState<MetaAiKitAvailability | null>(null);
  const metaAiKitAvailable = metaAiKitStatus?.available === true;
  /** API nova: `feature_enabled`. API antiga só `available`: mostrar Meta só quando já estava “pronto”. */
  const metaAiKitFeatureEnabled =
    metaAiKitStatus != null &&
    (metaAiKitStatus.feature_enabled === true ||
      (metaAiKitStatus.feature_enabled == null && metaAiKitStatus.available === true));
  const [deletingAllSceneAssets, setDeletingAllSceneAssets] = useState(false);
  const sceneModelsByTier =
    thumbnailModelTier === 'pro' ? GEMINI_SCENE_MODELS : CLOUDFLARE_SCENE_MODELS;
  const effectiveSceneModel = sceneModelsByTier.some((m) => m.id === sceneImageModel)
    ? sceneImageModel
    : sceneModelsByTier[0].id;
  useEffect(() => {
    const models = thumbnailModelTier === 'pro' ? GEMINI_SCENE_MODELS : CLOUDFLARE_SCENE_MODELS;
    if (!models.some((m) => m.id === sceneImageModel)) {
      setSceneImageModel(models[0].id);
    }
  }, [thumbnailModelTier, sceneImageModel]);

  useEffect(() => {
    let cancelled = false;
    getMetaAiKitAvailability()
      .then((r) => {
        if (!cancelled) setMetaAiKitStatus(r);
      })
      .catch(() => {
        if (!cancelled)
          setMetaAiKitStatus({ available: false, feature_enabled: false, erro_codigo: null });
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    getImageProvidersAvailability()
      .then((r) => {
        if (!cancelled) setImageProviders(r);
      })
      .catch(() => {
        if (!cancelled) setImageProviders(null);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const cfEnabled = imageProviders?.cloudflare?.enabled !== false;
    const proEnabled = imageProviders?.pro?.enabled !== false;
    const metaEnabled = metaAiKitFeatureEnabled;

    if (!metaEnabled && thumbnailModelTier === 'meta_ai') {
      setThumbnailModelTier(cfEnabled ? 'cloudflare' : proEnabled ? 'pro' : 'cloudflare');
      return;
    }
    if (!cfEnabled && thumbnailModelTier === 'cloudflare') {
      setThumbnailModelTier(proEnabled ? 'pro' : metaEnabled ? 'meta_ai' : 'pro');
      return;
    }
    if (!proEnabled && thumbnailModelTier === 'pro') {
      setThumbnailModelTier(cfEnabled ? 'cloudflare' : metaEnabled ? 'meta_ai' : 'cloudflare');
    }
  }, [metaAiKitFeatureEnabled, imageProviders, thumbnailModelTier]);

  const metaAiKitSetupWarning = useMemo(() => {
    if (!metaAiKitFeatureEnabled || metaAiKitAvailable) return null;
    const code = metaAiKitStatus?.erro_codigo;
    if (code === 'meta_ai_missing_storage_state') {
      return t(
        'kitViral.metaAiAvailabilityMissingPath',
        'Defina o caminho do storage_state no Admin (ou META_AI_STORAGE_STATE_PATH). Sem isso o Kit não gera via Meta.'
      );
    }
    if (code === 'meta_ai_storage_state_not_found') {
      return t(
        'kitViral.metaAiAvailabilityFileNotFound',
        'O ficheiro de sessão não existe neste servidor (API). Use um caminho que o processo da API consiga ler (ex.: volume Docker).'
      );
    }
    if (code === 'meta_ai_storage_state_create_failed') {
      return t(
        'kitViral.metaAiAvailabilityCreateFailed',
        'Não foi possível criar o ficheiro storage_state (permissões ou disco). Verifique o caminho e o utilizador do processo da API.'
      );
    }
    return t(
      'kitViral.metaAiAvailabilityIncomplete',
      'Meta está ligado no Admin mas ainda não está pronto para gerar. Confirme o ficheiro storage_state e o contentor meta_ai_worker (make dev / compose).'
    );
  }, [metaAiKitFeatureEnabled, metaAiKitAvailable, metaAiKitStatus?.erro_codigo, t]);

  /** Índice da preview em destaque (modal); null = fechado. */
  const [previewModalIndex, setPreviewModalIndex] = useState<number | null>(null);
  /** Item da galeria em preview (modal); null = fechado. */
  const [galleryPreviewItem, setGalleryPreviewItem] = useState<ThumbnailHistoryItem | null>(null);
  /** URL resolvida para exibir imagem da galeria no modal (path → fetch + blob URL). */
  const [galleryPreviewImageUrl, setGalleryPreviewImageUrl] = useState<string | null>(null);

  /** content_plan_id do launch (para persistir kit no plano). Preenchido ao carregar com kitContext. */
  const contentPlanIdRef = useRef<string | null>(null);
  /** Evita closure obsoleta ao concluir narração assíncrona (merge de várias configs). */
  const kitRef = useRef<KitViralPayload | null>(null);
  useEffect(() => {
    kitRef.current = kit;
  }, [kit]);

  /** Serializa o enqueue Meta AI (POST) para o 1.º `ImageGenerationTask` existir no DB antes do 2.º. */
  const metaAiKitEnqueueChainRef = useRef<Promise<void>>(Promise.resolve());
  const enqueueMetaAiKitRequest = useCallback(async <T,>(fn: () => Promise<T>): Promise<T> => {
    const prev = metaAiKitEnqueueChainRef.current;
    let releaseNext!: () => void;
    const nextGate = new Promise<void>((resolve) => {
      releaseNext = resolve;
    });
    metaAiKitEnqueueChainRef.current = prev.then(() => nextGate);
    await prev;
    try {
      return await fn();
    } finally {
      releaseNext();
    }
  }, []);

  const searchParams = useSearchParams();
  const launchIdParam = searchParams.get('launch_id') ?? undefined;
  const dayParam = searchParams.get('day');
  const videoParam = searchParams.get('video');
  const draftIdParam = searchParams.get('draft_id') ?? undefined;
  const dayNumber = dayParam != null ? parseInt(dayParam, 10) : undefined;
  const videoIndex = videoParam != null ? parseInt(videoParam, 10) : undefined;
  const kitContext =
    launchIdParam != null &&
    dayNumber != null &&
    !isNaN(dayNumber) &&
    videoIndex != null &&
    !isNaN(videoIndex)
      ? { launchId: launchIdParam, dayNumber, videoIndex }
      : null;
  const draftContext = draftIdParam ? { draftId: draftIdParam } : null;

  /** planContext para persistKitToPlan: launch (Meu Lançamento) ou draft (Gerador). */
  const planContext: KitPlanContext | null = kitContext
    ? {
        type: 'launch',
        launchId: kitContext.launchId,
        dayNumber: kitContext.dayNumber,
        videoIndex: kitContext.videoIndex,
      }
    : draftContext
      ? { type: 'draft', draftId: draftContext.draftId }
      : null;

  const renderStitchPoll = useRenderStitchTaskPolling(renderStitchTaskId, {
    pollIntervalMs: 2500,
    onSuccess: async (r) => {
      const newUrls = r.download_url ? [r.download_url] : [];
      const updatedAt = new Date().toISOString();
      let mergedForPlan: KitViralPayload | null = null;
      setKit((prev) => {
        if (!prev) return prev;
        mergedForPlan = { ...prev, final_video_urls: newUrls, updated_at: updatedAt };
        return mergedForPlan;
      });
      if (mergedForPlan && planContext) {
        await persistKitToPlan(mergedForPlan, planContext, contentPlanIdRef);
      }
      toast.success(t('kitViral.finalVideoReady', 'Vídeo final renderizado!'));
      setGeneratingFinalVideo(false);
      setRenderStitchTaskId(null);
      setFinalVideoProgress({
        progress: 100,
        current_step: t('kitViral.finalVideoStepDone', 'Concluído'),
      });
    },
    onError: (msg) => {
      toast.error(msg);
      setGeneratingFinalVideo(false);
      setRenderStitchTaskId(null);
      setFinalVideoProgress(null);
    },
  });

  useEffect(() => {
    if (!generatingFinalVideo) return;
    if (
      !renderStitchPoll.isRendering &&
      renderStitchPoll.progress === 0 &&
      !renderStitchPoll.error
    ) {
      return;
    }
    setFinalVideoProgress({
      progress: renderStitchPoll.progress,
      current_step:
        renderStitchPoll.currentStep ??
        t(
          'kitViral.finalVideoQueue',
          'Seu vídeo de até 20 minutos está sendo processado na nossa fazenda de renderização. Você receberá um e-mail assim que estiver pronto.'
        ),
    });
  }, [
    generatingFinalVideo,
    renderStitchPoll.isRendering,
    renderStitchPoll.progress,
    renderStitchPoll.currentStep,
    renderStitchPoll.error,
    t,
  ]);

  /** B-roll com clipes Meta por cena foi descontinuado na UI: normaliza kits antigos. */
  useEffect(() => {
    setKit((prev) => {
      if (!prev || prev.final_broll_source !== 'meta_scene_videos') return prev;
      const u: KitViralPayload = {
        ...prev,
        final_broll_source: 'scene_images',
        updated_at: new Date().toISOString(),
      };
      persistKitToPlan(u, planContext, contentPlanIdRef);
      return u;
    });
  }, [kit?.final_broll_source, planContext]);

  const seoExtractorEmbedKey = planContext
    ? planContext.type === 'launch'
      ? `seo-kit-${planContext.launchId}-d${planContext.dayNumber}-v${planContext.videoIndex}`
      : `seo-kit-draft-${planContext.draftId}`
    : 'seo-kit';

  /** Carrega kit do plano (backend): kitContext (Meu Lançamento) ou draft_id (Gerador). Sem storage. */
  useEffect(() => {
    if (kitContext == null && draftContext == null) {
      contentPlanIdRef.current = null;
      setKit(null);
      setKitHeaderChannelName(null);
      setLoadingFromPlan(false);
      return;
    }

    setLoadingFromPlan(true);
    const loadFromPlan = async () => {
      let contentPlanId: string | null = null;
      let dayIdx: number;
      let vidIdx: number;
      let scriptLocale: string | undefined;
      let launchDisplayName: string | null = null;
      if (kitContext) {
        try {
          const roadmap = await getLaunchRoadmap();
          if (roadmap.launch_id === kitContext.launchId && roadmap.content_plan_id) {
            contentPlanId = roadmap.content_plan_id;
            if (roadmap.script_locale) scriptLocale = roadmap.script_locale;
            launchDisplayName = (roadmap.launch_name || '').trim() || null;
          }
        } catch {
          // ignore
        }
        if (!contentPlanId || !launchDisplayName) {
          try {
            const { launches } = await listLaunches();
            const launch = launches.find((l) => l.id === kitContext.launchId);
            if (!contentPlanId) {
              contentPlanId = launch?.content_plan_id ?? null;
              if (launch?.script_locale) scriptLocale = launch.script_locale;
            }
            if (!launchDisplayName) {
              launchDisplayName = (launch?.name || '').trim() || null;
            }
          } catch {
            // ignore
          }
        }
        dayIdx = kitContext.dayNumber - 9;
        vidIdx = kitContext.videoIndex - 1;
      } else if (draftContext) {
        contentPlanId = draftContext.draftId;
        dayIdx = 0;
        vidIdx = 0;
      } else {
        contentPlanIdRef.current = null;
        setKit(null);
        setKitHeaderChannelName(null);
        setLoadingFromPlan(false);
        return;
      }
      if (!contentPlanId) {
        contentPlanIdRef.current = null;
        setKit(null);
        setKitHeaderChannelName(null);
        setLoadingFromPlan(false);
        return;
      }
      contentPlanIdRef.current = contentPlanId;
      try {
        const res = await getContentPlanById(contentPlanId);
        const plan =
          (res as { plan?: { plan_json?: string; niche_name?: string; subniche_name?: string } })
            .plan ?? (res as { plan_json?: string; niche_name?: string; subniche_name?: string });
        const planData = JSON.parse(plan?.plan_json || '{}') as {
          niche?: string;
          subniche?: string;
          channel_title?: string;
          days?: Array<{ day?: number; videos?: Record<string, unknown>[] }>;
        };
        if (plan?.niche_name) planData.niche = plan.niche_name;
        if (plan?.subniche_name) planData.subniche = plan.subniche_name;
        const planChannelTitle = (planData.channel_title || '').trim();
        setKitHeaderChannelName(
          kitContext ? planChannelTitle || launchDisplayName || null : null
        );
        const days = planData.days ?? [];
        const targetDay = kitContext ? kitContext.dayNumber : 9;
        const dayEntry =
          days[dayIdx] ?? days.find((d) => (d as { day?: number }).day === targetDay);
        const videos = dayEntry?.videos ?? [];
        const v = videos[vidIdx] as Record<string, unknown> | undefined;
        const language = scriptLocale ?? 'pt-BR';
        const fromPlan = v ? kitFromPlanVideo(v, planData, language) : null;
        const planContextForSession: KitPlanContext | null = kitContext
          ? {
              type: 'launch',
              launchId: kitContext.launchId,
              dayNumber: kitContext.dayNumber,
              videoIndex: kitContext.videoIndex,
            }
          : draftContext
            ? { type: 'draft', draftId: draftContext.draftId }
            : null;
        let fromPlanWithThumb = fromPlan;
        if (fromPlan && planContextForSession && !kitHasPersistedThumbPath(fromPlan)) {
          const cached = readSessionPreviewThumb(kitViralThumbSessionKey(planContextForSession));
          if (cached?.path) {
            fromPlanWithThumb = normalizeKitThumbnailUrls({
              ...fromPlan,
              generated_image_url: cached.path,
              generated_image_download_url: cached.path,
            });
          }
        }
        setKit(fromPlanWithThumb ?? null);
        setThumbnailIdeas(fromPlanWithThumb?.thumbnail_ideas ?? null);
      } catch {
        setKit(null);
        setKitHeaderChannelName(null);
      } finally {
        setLoadingFromPlan(false);
      }
    };
    loadFromPlan();
  }, [kitContext?.launchId, kitContext?.dayNumber, kitContext?.videoIndex, draftContext?.draftId]);

  /** Blob URLs das cenas (path → blob). Chave de cache ``scene-preview:${índice}:${url}`` — só ``fullUrl`` fazia duas linhas partilharem o mesmo blob do cache. */
  const [scenePreviewBlobUrls, setScenePreviewBlobUrls] = useState<Record<number, string>>({});
  const scenePreviewBlobUrlsRef = useRef<Record<number, string>>({});
  const sceneImagePathByIdxRef = useRef<Record<number, string>>({});
  /** Regerar com o mesmo `download_url` no servidor: limpar cache+blob; senão a UI ficava com bytes antigos. */
  const bustSceneImagePreviewForRow = useCallback(
    (rowIndex: number, downloadPath: string | null | undefined) => {
      if (!downloadPath?.startsWith('/')) return;
      setScenePreviewBlobUrls((prev) => {
        if (prev[rowIndex] == null) return prev;
        const next = { ...prev };
        delete next[rowIndex];
        return next;
      });
      if (scenePreviewBlobUrlsRef.current[rowIndex] !== undefined) {
        const copy = { ...scenePreviewBlobUrlsRef.current };
        delete copy[rowIndex];
        scenePreviewBlobUrlsRef.current = copy;
      }
      const base = getApiBaseUrl();
      const fullUrl = `${base}${downloadPath}`;
      invalidateImageCache(`scene-preview:${rowIndex}:${fullUrl}`);
      invalidateImageCache(fullUrl);
    },
    []
  );
  useEffect(() => {
    const previews = kit?.scene_previews ?? [];
    const token = getStoredToken();
    const base = getApiBaseUrl();
    const pathByIdx = sceneImagePathByIdxRef.current;

    setScenePreviewBlobUrls((prev) => {
      let mutated = false;
      const next = { ...prev };
      const seenIdx = new Set<number>();
      previews.forEach((p, idx) => {
        seenIdx.add(idx);
        const path = p?.download_url?.startsWith('/') ? p.download_url! : '';
        const before = pathByIdx[idx];
        if (path === before) return;
        if (before) {
          invalidateImageCache(`scene-preview:${idx}:${base}${before}`);
          invalidateImageCache(`${base}${before}`);
          if (next[idx]) {
            delete next[idx];
            mutated = true;
          }
        }
        if (path) pathByIdx[idx] = path;
        else delete pathByIdx[idx];
      });
      for (const key of Object.keys(pathByIdx)) {
        const idx = Number(key);
        if (!seenIdx.has(idx) || idx >= previews.length) {
          const before = pathByIdx[idx];
          if (before) {
            invalidateImageCache(`scene-preview:${idx}:${base}${before}`);
            invalidateImageCache(`${base}${before}`);
          }
          delete pathByIdx[idx];
          if (next[idx]) {
            delete next[idx];
            mutated = true;
          }
        }
      }
      return mutated ? next : prev;
    });

    const toFetch = previews
      .map((p, idx) => (p?.download_url?.startsWith('/') ? { idx, url: p.download_url! } : null))
      .filter((x): x is { idx: number; url: string } => x != null);
    if (toFetch.length === 0) {
      sceneImagePathByIdxRef.current = {};
      scenePreviewBlobUrlsRef.current = {};
      setScenePreviewBlobUrls({});
      return () => {};
    }
    if (!token) return () => {};
    let cancelled = false;
    Promise.all(
      toFetch.map(async ({ idx, url }) => {
        const fullUrl = `${base}${url}`;
        const cacheKey = `scene-preview:${idx}:${fullUrl}`;
        const blobUrl = await getOrFetchImageBlobUrl(cacheKey, () =>
          fetch(fullUrl, {
            headers: { Authorization: `Bearer ${token}` },
            cache: 'no-store',
          }).then((r) => (r.ok ? r.blob() : null))
        );
        if (cancelled || !blobUrl) return null;
        return { idx, url: blobUrl };
      })
    )
      .then((results) => {
        if (cancelled) return;
        setScenePreviewBlobUrls((prev) => {
          const next = { ...prev };
          results.forEach((r) => {
            if (r) next[r.idx] = r.url;
          });
          scenePreviewBlobUrlsRef.current = next;
          return next;
        });
      })
      .catch(() => {
        if (cancelled) return;
        sceneImagePathByIdxRef.current = {};
        scenePreviewBlobUrlsRef.current = {};
        setScenePreviewBlobUrls({});
      });
    return () => {
      cancelled = true;
    };
  }, [kit?.scene_previews]);

  /** Blob URLs para preview de vídeo Meta.ai por linha (path autenticado). Chave de cache por índice+URL como as imagens, para não reutilizar o clip errado entre linhas. */
  const [sceneVideoBlobUrls, setSceneVideoBlobUrls] = useState<Record<number, string>>({});
  const sceneVideoBlobUrlsRef = useRef<Record<number, string>>({});
  /** Evita mostrar o clip anterior enquanto o fetch do novo MP4 não termina (key do <video> já muda com a URL nova). */
  const sceneVideoPathByIdxRef = useRef<Record<number, string>>({});
  useEffect(() => {
    const previews = kit?.scene_previews ?? [];
    const token = getStoredToken();
    const base = getApiBaseUrl();
    const pathByIdx = sceneVideoPathByIdxRef.current;

    setSceneVideoBlobUrls((prev) => {
      let mutated = false;
      const next = { ...prev };
      const seenIdx = new Set<number>();
      previews.forEach((p, idx) => {
        seenIdx.add(idx);
        const path = p?.video_download_url?.startsWith('/') ? p.video_download_url! : '';
        const before = pathByIdx[idx];
        if (path === before) return;
        if (before) {
          invalidateImageCache(`scene-video:${idx}:${base}${before}`);
          if (next[idx]) {
            delete next[idx];
            mutated = true;
          }
        }
        if (path) pathByIdx[idx] = path;
        else delete pathByIdx[idx];
      });
      for (const key of Object.keys(pathByIdx)) {
        const idx = Number(key);
        if (!seenIdx.has(idx) || idx >= previews.length) {
          const before = pathByIdx[idx];
          if (before) invalidateImageCache(`scene-video:${idx}:${base}${before}`);
          delete pathByIdx[idx];
          if (next[idx]) {
            delete next[idx];
            mutated = true;
          }
        }
      }
      return mutated ? next : prev;
    });

    const toFetch = previews
      .map((p, idx) =>
        p?.video_download_url?.startsWith('/') ? { idx, url: p.video_download_url! } : null
      )
      .filter((x): x is { idx: number; url: string } => x != null);
    if (toFetch.length === 0) {
      sceneVideoBlobUrlsRef.current = {};
      setSceneVideoBlobUrls({});
      return () => {};
    }
    if (!token) return () => {};
    let cancelled = false;
    Promise.all(
      toFetch.map(async ({ idx, url }) => {
        const fullUrl = `${base}${url}`;
        const cacheKey = `scene-video:${idx}:${fullUrl}`;
        const blobUrl = await getOrFetchImageBlobUrl(cacheKey, () =>
          fetch(fullUrl, {
            headers: { Authorization: `Bearer ${token}` },
            cache: 'no-store',
          }).then((r) => (r.ok ? r.blob() : null))
        );
        if (cancelled || !blobUrl) return null;
        return { idx, url: blobUrl };
      })
    )
      .then((results) => {
        if (cancelled) return;
        setSceneVideoBlobUrls((prev) => {
          const next = { ...prev };
          results.forEach((r) => {
            if (r) next[r.idx] = r.url;
          });
          sceneVideoBlobUrlsRef.current = next;
          return next;
        });
      })
      .catch(() => {
        if (cancelled) return;
        sceneVideoBlobUrlsRef.current = {};
        setSceneVideoBlobUrls({});
      });
    return () => {
      cancelled = true;
    };
  }, [kit?.scene_previews]);

  /** URL da narração do modelo atualmente selecionado. Só usa narration_by_config; narrações antigas (só audio_download_url) ficam no bloco "Narração anterior". */
  const currentNarrationUrl =
    kit && selectedAudioConfigId
      ? kit.narration_by_config?.[selectedAudioConfigId]?.download_url
      : undefined;

  /** Narração antiga (kit só tem audio_download_url, sem narration_by_config). Mostrada em bloco separado para não misturar com o modelo selecionado. */
  const hasLegacyNarration = Boolean(
    kit?.audio_download_url &&
    (!kit.narration_by_config || Object.keys(kit.narration_by_config).length === 0)
  );
  const legacyNarrationUrl = hasLegacyNarration ? kit!.audio_download_url! : undefined;

  /** Blob URL para áudio (download_url requer auth). */
  const audioBlobUrlRef = useRef<string | null>(null);
  const [currentAudioLoadFailed, setCurrentAudioLoadFailed] = useState(false);
  useEffect(() => {
    const path = currentNarrationUrl;
    if (!path?.startsWith('/')) {
      if (audioBlobUrlRef.current) {
        URL.revokeObjectURL(audioBlobUrlRef.current);
        audioBlobUrlRef.current = null;
      }
      setAudioBlobUrl(null);
      setCurrentAudioLoadFailed(false);
      return;
    }
    setCurrentAudioLoadFailed(false);
    let cancelled = false;
    fetchAudioAsBlobUrl(path)
      .then((url) => {
        if (cancelled) {
          URL.revokeObjectURL(url);
          return;
        }
        if (audioBlobUrlRef.current) URL.revokeObjectURL(audioBlobUrlRef.current);
        audioBlobUrlRef.current = url;
        setAudioBlobUrl(url);
      })
      .catch((err) => {
        if (cancelled) return;
        setAudioBlobUrl(null);
        setCurrentAudioLoadFailed(true);
        const statusCode = (err as { status?: number } | null)?.status;
        // Se o arquivo foi deletado (404), removemos a referência persistida para reexibir "Gerar narração".
        if (statusCode === 404 && selectedAudioConfigId) {
          setKit((prev) => {
            if (!prev?.narration_by_config?.[selectedAudioConfigId]?.download_url) return prev;
            const nextMap = { ...(prev.narration_by_config ?? {}) };
            delete nextMap[selectedAudioConfigId];
            const next: KitViralPayload = {
              ...prev,
              narration_by_config: Object.keys(nextMap).length ? nextMap : undefined,
              updated_at: new Date().toISOString(),
            };
            persistKitToPlan(next, planContext, contentPlanIdRef);
            return next;
          });
        }
      });
    return () => {
      cancelled = true;
      if (audioBlobUrlRef.current) {
        URL.revokeObjectURL(audioBlobUrlRef.current);
        audioBlobUrlRef.current = null;
      }
      setAudioBlobUrl(null);
    };
  }, [currentNarrationUrl]);

  /** Blob para narração legada (ex.: "Narração anterior") quando não há narration_by_config. Se o carregamento falhar (ex.: arquivo excluído), não exibimos o bloco. */
  const [legacyAudioBlobUrl, setLegacyAudioBlobUrl] = useState<string | null>(null);
  const [legacyAudioLoadFailed, setLegacyAudioLoadFailed] = useState(false);
  const legacyAudioBlobUrlRef = useRef<string | null>(null);
  useEffect(() => {
    const path = legacyNarrationUrl;
    if (!path?.startsWith('/')) {
      if (legacyAudioBlobUrlRef.current) {
        URL.revokeObjectURL(legacyAudioBlobUrlRef.current);
        legacyAudioBlobUrlRef.current = null;
      }
      setLegacyAudioBlobUrl(null);
      setLegacyAudioLoadFailed(false);
      return;
    }
    setLegacyAudioLoadFailed(false);
    let cancelled = false;
    fetchAudioAsBlobUrl(path)
      .then((url) => {
        if (cancelled) {
          URL.revokeObjectURL(url);
          return;
        }
        if (legacyAudioBlobUrlRef.current) URL.revokeObjectURL(legacyAudioBlobUrlRef.current);
        legacyAudioBlobUrlRef.current = url;
        setLegacyAudioBlobUrl(url);
      })
      .catch(() => {
        if (!cancelled) {
          setLegacyAudioBlobUrl(null);
          setLegacyAudioLoadFailed(true);
          setKit((prev) => {
            if (!prev?.audio_download_url) return prev;
            const next = {
              ...prev,
              audio_download_url: undefined,
              updated_at: new Date().toISOString(),
            };
            persistKitToPlan(next, planContext, contentPlanIdRef);
            return next;
          });
        }
      });
    return () => {
      cancelled = true;
      if (legacyAudioBlobUrlRef.current) {
        URL.revokeObjectURL(legacyAudioBlobUrlRef.current);
        legacyAudioBlobUrlRef.current = null;
      }
      setLegacyAudioBlobUrl(null);
    };
  }, [legacyNarrationUrl]);

  const narrationPlayerSrc = useMemo(() => {
    if (currentNarrationUrl && !currentAudioLoadFailed) {
      return audioBlobUrl || kit?.audio_url || null;
    }
    if (hasLegacyNarration && !legacyAudioLoadFailed) {
      return legacyAudioBlobUrl || kit?.audio_url || null;
    }
    return null;
  }, [
    currentNarrationUrl,
    currentAudioLoadFailed,
    audioBlobUrl,
    kit?.audio_url,
    hasLegacyNarration,
    legacyAudioLoadFailed,
    legacyAudioBlobUrl,
  ]);

  const narrationPlayerIsLegacy = Boolean(hasLegacyNarration && !currentNarrationUrl);

  useEffect(() => {
    const src = narrationPlayerSrc;
    if (!src) {
      setNarrationProbeDurationSec(null);
      return;
    }
    const audio = new Audio();
    audio.preload = 'metadata';
    const onLoaded = () => {
      const d = audio.duration;
      if (Number.isFinite(d) && d > 0) setNarrationProbeDurationSec(d);
      else setNarrationProbeDurationSec(null);
    };
    const onErr = () => setNarrationProbeDurationSec(null);
    audio.addEventListener('loadedmetadata', onLoaded);
    audio.addEventListener('error', onErr);
    audio.src = src;
    return () => {
      audio.removeEventListener('loadedmetadata', onLoaded);
      audio.removeEventListener('error', onErr);
      audio.removeAttribute('src');
      audio.load();
    };
  }, [narrationPlayerSrc]);

  /** Enviado ao Motor F para alinhar timestamp_estimated à duração real do MP3 (quando já conhecida). */
  const visualScriptDurationOpts = useMemo((): { narration_duration_sec: number } | undefined => {
    const d = narrationProbeDurationSec;
    if (typeof d === 'number' && Number.isFinite(d) && d > 1) {
      return { narration_duration_sec: d };
    }
    return undefined;
  }, [narrationProbeDurationSec]);

  const ttsDecorWaveHeights = useMemo(() => {
    const seed = `${selectedAudioConfigId}-${narrationPlayerSrc ?? ''}`;
    let h = 0;
    for (let i = 0; i < seed.length; i++) h = (h * 31 + seed.charCodeAt(i)) >>> 0;
    return Array.from({ length: 48 }, () => {
      h = (h * 1664525 + 1013904223) >>> 0;
      return 28 + (h % 52);
    });
  }, [selectedAudioConfigId, narrationPlayerSrc]);

  useEffect(() => {
    const el = narrationAudioRef.current;
    if (!el) return;
    const onPlay = () => setNarrationUiPlaying(true);
    const onPause = () => setNarrationUiPlaying(false);
    const onEnded = () => setNarrationUiPlaying(false);
    el.addEventListener('play', onPlay);
    el.addEventListener('pause', onPause);
    el.addEventListener('ended', onEnded);
    return () => {
      el.removeEventListener('play', onPlay);
      el.removeEventListener('pause', onPause);
      el.removeEventListener('ended', onEnded);
    };
  }, [narrationPlayerSrc]);

  /** project_id para histórico de thumbnails: um por vídeo (galeria só mostra thumbs deste vídeo). */
  const thumbnailProjectId = planContext
    ? planContext.type === 'launch'
      ? `launch_${planContext.launchId}_d${planContext.dayNumber}_v${planContext.videoIndex}`
      : `draft_${planContext.draftId}`
    : 'kit_viral_standalone';

  const planRestorationKey = useMemo(
    () =>
      planContext
        ? planContext.type === 'launch'
          ? `L:${planContext.launchId}:d${planContext.dayNumber}:v${planContext.videoIndex}`
          : `D:${planContext.draftId}`
        : null,
    [planContext]
  );

  /**
   * Se o plano não tiver salvo a URL (falha de sync, race) mas já existir thumb no backend
   * para este project_id, reidrata a pré-visualização a partir do histórico (mais recente).
   */
  const thumbRestoredForPlanKeyRef = useRef<string | null>(null);
  useEffect(() => {
    thumbRestoredForPlanKeyRef.current = null;
  }, [planRestorationKey]);
  useEffect(() => {
    if (loadingFromPlan || !planContext || !planRestorationKey) return;
    if (thumbnailProjectId === 'kit_viral_standalone') return;
    if (!kit) return;
    if (kitHasPersistedThumbPath(kit)) return;
    if (thumbRestoredForPlanKeyRef.current === planRestorationKey) return;
    let cancelled = false;
    (async () => {
      try {
        const r = await getThumbnailHistory({ project_id: thumbnailProjectId, limit: 1 });
        if (cancelled) return;
        const item = r.items?.[0];
        const path = item?.image_url?.startsWith('/') ? item.image_url : null;
        if (!path) {
          thumbRestoredForPlanKeyRef.current = planRestorationKey;
          return;
        }
        thumbRestoredForPlanKeyRef.current = planRestorationKey;
        setKit((prev) => {
          if (!prev) return prev;
          if (kitHasPersistedThumbPath(prev)) return prev;
          const next = normalizeKitThumbnailUrls({
            ...prev,
            generated_image_url: path,
            generated_image_download_url: path,
            thumbnail_model_used: item.model_used ?? prev.thumbnail_model_used,
          });
          void persistKitToPlan(next, planContext, contentPlanIdRef);
          writeSessionPreviewThumb(kitViralThumbSessionKey(planContext), path);
          return next;
        });
      } catch {
        // ignore
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [loadingFromPlan, planContext, planRestorationKey, thumbnailProjectId, kit]);

  /** Gera preview de uma cena; reutilizado pelo botão por linha e pelo lote (sem toast). */
  const runGenerateSceneImage = useCallback(
    async (prompt: string, rowIndex: number): Promise<void> => {
      const trimmed = prompt?.trim();
      if (!trimmed) return;

      setGeneratingSceneImageIndices((prev) => new Set(prev).add(rowIndex));
      const useMeta = thumbnailModelTier === 'meta_ai' && metaAiKitAvailable === true;
      try {
        if (useMeta) {
          const { task_id } = await enqueueMetaAiKitRequest(() =>
            startMetaAiKitImage({
              prompt: trimmed,
              aspect_ratio: sceneImageAspectRatio,
              project_id: thumbnailProjectId,
            })
          );
          const st = await waitImageTaskUntilTerminal(task_id, {
            intervalMs: 3000,
            timeoutMs: 660_000,
          });
          if (st.status !== 'completed' || !st.result_download_url) {
            throw new Error(st.error_message || 'Meta AI: falha ao gerar imagem');
          }
          bustSceneImagePreviewForRow(rowIndex, st.result_download_url);
          setKit((prev) => {
            if (!prev) return prev;
            const prevPreviews = prev.scene_previews ?? [];
            const nextPreviews = [...prevPreviews];
            while (nextPreviews.length <= rowIndex) nextPreviews.push(null);
            const prevCell = nextPreviews[rowIndex];
            nextPreviews[rowIndex] = {
              ...prevCell,
              download_url: st.result_download_url,
              image_url: undefined,
              video_download_url: prevCell?.video_download_url,
            };
            const updated: KitViralPayload = {
              ...prev,
              scene_previews: nextPreviews,
              updated_at: new Date().toISOString(),
            };
            persistKitToPlan(updated, planContext, contentPlanIdRef);
            return updated;
          });
          return;
        }

        const sceneModelForApi = CLOUDFLARE_SCENE_MODELS.some((m) => m.id === sceneImageModel)
          ? sceneImageModel
          : CLOUDFLARE_SCENE_MODELS[0].id;
        const res = await generateImage({
          prompt: trimmed,
          model: sceneModelForApi,
          aspect_ratio: sceneImageAspectRatio,
          project_id: thumbnailProjectId,
        });
        const preview = res.download_url
          ? { download_url: res.download_url }
          : { image_url: res.image_url };
        if (res.download_url?.startsWith('/')) {
          bustSceneImagePreviewForRow(rowIndex, res.download_url);
        }
        setKit((prev) => {
          if (!prev) return prev;
          const prevPreviews = prev.scene_previews ?? [];
          const nextPreviews = [...prevPreviews];
          while (nextPreviews.length <= rowIndex) nextPreviews.push(null);
          const prevCell = nextPreviews[rowIndex];
          nextPreviews[rowIndex] = {
            ...prevCell,
            ...(preview as { download_url?: string; image_url?: string }),
            video_download_url: prevCell?.video_download_url,
          };
          const updated: KitViralPayload = {
            ...prev,
            scene_previews: nextPreviews,
            updated_at: new Date().toISOString(),
          };
          persistKitToPlan(updated, planContext, contentPlanIdRef);
          return updated;
        });
      } finally {
        setGeneratingSceneImageIndices((prev) => {
          const next = new Set(prev);
          next.delete(rowIndex);
          return next;
        });
      }
    },
    [
      thumbnailModelTier,
      metaAiKitAvailable,
      sceneImageModel,
      sceneImageAspectRatio,
      thumbnailProjectId,
      planContext,
      enqueueMetaAiKitRequest,
      bustSceneImagePreviewForRow,
    ]
  );

  useEffect(() => {
    if (!kit?.script && !kit?.formatted_script) return;
    getThumbnailQuota()
      .then(setThumbnailQuota)
      .catch(() => setThumbnailQuota(null));
    getThumbnailHistory({ project_id: thumbnailProjectId, limit: 4 })
      .then((r) => setThumbnailHistory(r.items || []))
      .catch(() => setThumbnailHistory([]));
  }, [thumbnailProjectId, kit?.script, kit?.formatted_script, kit?.generated_image_url]);

  useEffect(() => {
    listAudioConfigs()
      .then((configs) => {
        const enabled = configs.filter((c) => c.is_enabled);
        setAudioConfigs(enabled);
        if (enabled.length > 0 && !selectedAudioConfigId) {
          const primary = enabled.find((c) => c.is_primary) ?? enabled[0];
          setSelectedAudioConfigId(primary.id);
        }
      })
      .catch(() => setAudioConfigs([]));
  }, []);

  useEffect(() => {
    listAudioProviders()
      .then((r) => setAudioProviders(r.providers || []))
      .catch(() => setAudioProviders([]));
  }, []);

  const selectedAudioConfig = useMemo(
    () => audioConfigs.find((c) => c.id === selectedAudioConfigId) ?? null,
    [audioConfigs, selectedAudioConfigId]
  );
  const selectedProvider = useMemo(() => {
    const pid = selectedAudioConfig?.provider_id;
    if (!pid) return null;
    return audioProviders.find((p) => p.id === pid) ?? null;
  }, [audioProviders, selectedAudioConfig?.provider_id]);

  const selectedOverrides = useMemo(() => {
    if (!selectedAudioConfigId) return undefined;
    return ttsOverridesByConfig[selectedAudioConfigId];
  }, [selectedAudioConfigId, ttsOverridesByConfig]);

  const updateSelectedOverrides = useCallback(
    (patch: {
      voice_id?: string;
      model_id?: string;
      custom_voice_id?: string;
      voice_settings?: Record<string, unknown>;
    }) => {
      if (!selectedAudioConfigId) return;
      setTtsOverridesByConfig((prev) => {
        const before = prev[selectedAudioConfigId] ?? {};
        const next = {
          ...before,
          ...patch,
          voice_settings: { ...(before.voice_settings ?? {}), ...(patch.voice_settings ?? {}) },
        };
        return { ...prev, [selectedAudioConfigId]: next };
      });
    },
    [selectedAudioConfigId]
  );

  const noizVoicesForConfig = useMemo(
    () =>
      selectedProvider?.id === 'noiz_ai' && selectedAudioConfigId
        ? (noizVoicesByConfig[selectedAudioConfigId] ?? [])
        : [],
    [selectedProvider?.id, selectedAudioConfigId, noizVoicesByConfig]
  );

  const noizLangFilterNorm = useMemo(() => {
    if (selectedProvider?.id !== 'noiz_ai') return '';
    const raw = (selectedOverrides?.voice_settings as Record<string, unknown> | undefined)
      ?.noiz_language_filter;
    return normalizeNoizLang(raw != null ? String(raw) : '');
  }, [selectedProvider?.id, selectedOverrides?.voice_settings]);

  const noizLangCodesInCatalog = useMemo(() => {
    const set = new Set<string>();
    for (const v of noizVoicesForConfig) {
      if (v.language) set.add(normalizeNoizLang(v.language));
    }
    return Array.from(set).sort();
  }, [noizVoicesForConfig]);

  const noizVoicesFiltered = useMemo(() => {
    if (!noizLangFilterNorm) return noizVoicesForConfig;
    return noizVoicesForConfig.filter(
      (v) => v.language && normalizeNoizLang(v.language) === noizLangFilterNorm
    );
  }, [noizVoicesForConfig, noizLangFilterNorm]);

  const noizVoiceSelectValue = useMemo(() => {
    const vid = selectedOverrides?.voice_id;
    if (vid && noizVoicesFiltered.some((x) => x.id === vid)) return String(vid);
    return noizVoicesFiltered[0]?.id ?? '';
  }, [selectedOverrides?.voice_id, noizVoicesFiltered]);

  const pollyVoicesForConfig = useMemo(
    () =>
      selectedProvider?.id === 'aws_polly' && selectedAudioConfigId
        ? (pollyVoicesByConfig[selectedAudioConfigId] ?? [])
        : [],
    [selectedProvider?.id, selectedAudioConfigId, pollyVoicesByConfig]
  );

  const pollyLangFilterNorm = useMemo(() => {
    if (selectedProvider?.id !== 'aws_polly') return '';
    const raw = (selectedOverrides?.voice_settings as Record<string, unknown> | undefined)
      ?.polly_language_filter;
    return String(raw ?? '').trim();
  }, [selectedProvider?.id, selectedOverrides?.voice_settings]);

  const pollyLangCodesInCatalog = useMemo(() => {
    const set = new Set<string>();
    for (const v of pollyVoicesForConfig) {
      if (v.language_code) set.add(v.language_code);
    }
    return Array.from(set).sort((a, b) => a.localeCompare(b));
  }, [pollyVoicesForConfig]);

  const pollyVoicesFiltered = useMemo(() => {
    if (!pollyLangFilterNorm) return pollyVoicesForConfig;
    return pollyVoicesForConfig.filter((v) => v.language_code === pollyLangFilterNorm);
  }, [pollyVoicesForConfig, pollyLangFilterNorm]);

  const pollyVoiceSelectValue = useMemo(() => {
    const vid = selectedOverrides?.voice_id;
    if (vid && pollyVoicesFiltered.some((x) => x.id === vid)) return String(vid);
    return pollyVoicesFiltered[0]?.id ?? '';
  }, [selectedOverrides?.voice_id, pollyVoicesFiltered]);

  const pollyEngineSelectOptions = useMemo(() => {
    if (selectedProvider?.id !== 'aws_polly') return [];
    const dyn = pollyEnginesByConfig[selectedAudioConfigId || ''] ?? [];
    const stat = selectedProvider.engines ?? [];
    const base = dyn.length ? dyn : stat;
    const v = pollyVoicesFiltered.find((x) => x.id === selectedOverrides?.voice_id);
    if (!v?.supported_engines?.length) return base;
    return v.supported_engines.map((id) => base.find((e) => e.id === id) ?? { id, name: id });
  }, [
    selectedProvider?.id,
    selectedProvider?.engines,
    selectedAudioConfigId,
    pollyEnginesByConfig,
    pollyVoicesFiltered,
    selectedOverrides?.voice_id,
  ]);

  useEffect(() => {
    if (selectedProvider?.id !== 'noiz_ai' || !selectedAudioConfigId) return;
    const list = noizVoicesFiltered;
    if (!list.length) return;
    const vid = selectedOverrides?.voice_id;
    if (!vid || !list.some((x) => x.id === vid)) {
      updateSelectedOverrides({ voice_id: list[0]!.id });
    }
  }, [
    selectedProvider?.id,
    selectedAudioConfigId,
    noizVoicesFiltered,
    selectedOverrides?.voice_id,
    updateSelectedOverrides,
  ]);

  useEffect(() => {
    if (selectedProvider?.id !== 'aws_polly' || !selectedAudioConfigId) return;
    const list = pollyVoicesFiltered;
    if (!list.length) return;
    const vid = selectedOverrides?.voice_id;
    if (!vid || !list.some((x) => x.id === vid)) {
      updateSelectedOverrides({ voice_id: list[0]!.id });
    }
  }, [
    selectedProvider?.id,
    selectedAudioConfigId,
    pollyVoicesFiltered,
    selectedOverrides?.voice_id,
    updateSelectedOverrides,
  ]);

  useEffect(() => {
    if (selectedProvider?.id !== 'aws_polly' || !selectedAudioConfigId) return;
    const v = pollyVoicesFiltered.find((x) => x.id === selectedOverrides?.voice_id);
    if (!v?.supported_engines?.length) return;
    const eng = String(
      (selectedOverrides?.voice_settings as Record<string, unknown> | undefined)?.engine ?? ''
    );
    if (eng && v.supported_engines.includes(eng)) return;
    updateSelectedOverrides({ voice_settings: { engine: v.supported_engines[0] } });
  }, [
    selectedProvider?.id,
    selectedAudioConfigId,
    pollyVoicesFiltered,
    selectedOverrides?.voice_id,
    selectedOverrides?.voice_settings,
    updateSelectedOverrides,
  ]);

  // Inicializa defaults por provider quando o usuário troca de config.
  useEffect(() => {
    if (!selectedAudioConfigId || !selectedProvider) return;
    setTtsOverridesByConfig((prev) => {
      if (prev[selectedAudioConfigId]) return prev;
      const pid = selectedProvider.id;
      if (pid === 'elevenlabs') {
        const voice = selectedProvider.voices?.[0]?.id;
        const model =
          selectedProvider.models?.find((m) => m.free)?.id ?? selectedProvider.models?.[0]?.id;
        return { ...prev, [selectedAudioConfigId]: { voice_id: voice, model_id: model } };
      }
      if (pid === 'noiz_ai') {
        return prev;
      }
      if (pid === 'aws_polly') {
        return prev;
      }
      if (pid === 'kokoro') {
        const lang = selectedProvider.languages?.[0]?.id ?? 'p';
        const voice =
          selectedProvider.voices?.find((v) => v.lang_hint === lang)?.id ??
          selectedProvider.voices?.[0]?.id;
        return {
          ...prev,
          [selectedAudioConfigId]: {
            voice_id: voice,
            voice_settings: { lang_code: lang, speed: 1 },
          },
        };
      }
      return prev;
    });
  }, [selectedAudioConfigId, selectedProvider]);

  useEffect(() => {
    if (!selectedAudioConfigId || selectedProvider?.id !== 'noiz_ai') return;
    let cancelled = false;
    setNoizVoicesLoading((prev) => ({ ...prev, [selectedAudioConfigId]: true }));
    listNoizVoices(selectedAudioConfigId)
      .then((res) => {
        if (cancelled) return;
        const voices: AudioProviderVoice[] = (res.voices || []).map((v) => ({
          id: v.id,
          name: v.type === 'custom' && v.labels ? `${v.name} (${v.labels})` : v.name,
          language: v.language ? normalizeNoizLang(v.language) : undefined,
        }));
        setNoizVoicesByConfig((p) => ({ ...p, [selectedAudioConfigId]: voices }));
        setTtsOverridesByConfig((prev) => {
          const cur = prev[selectedAudioConfigId];
          const first = voices[0]?.id;
          if (!first) return prev;
          if (cur?.voice_id && voices.some((x) => x.id === cur.voice_id)) return prev;
          return {
            ...prev,
            [selectedAudioConfigId]: { ...(cur ?? {}), voice_id: first },
          };
        });
      })
      .catch(() => {
        if (!cancelled) {
          setNoizVoicesByConfig((p) => ({ ...p, [selectedAudioConfigId]: [] }));
        }
      })
      .finally(() => {
        if (!cancelled) {
          setNoizVoicesLoading((prev) => ({ ...prev, [selectedAudioConfigId]: false }));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [selectedAudioConfigId, selectedProvider?.id]);

  useEffect(() => {
    if (!selectedAudioConfigId || selectedProvider?.id !== 'aws_polly') return;
    let cancelled = false;
    setPollyVoicesLoading((prev) => ({ ...prev, [selectedAudioConfigId]: true }));
    listPollyVoices(selectedAudioConfigId)
      .then((res) => {
        if (cancelled) return;
        const voices: AudioProviderVoice[] = (res.voices || []).map((v) => ({
          id: v.id,
          name: v.name,
          language_code: v.language_code,
          language_name: v.language_name ?? undefined,
          supported_engines: v.supported_engines,
        }));
        setPollyVoicesByConfig((p) => ({ ...p, [selectedAudioConfigId]: voices }));
        setPollyEnginesByConfig((p) => ({ ...p, [selectedAudioConfigId]: res.engines || [] }));
        setTtsOverridesByConfig((prev) => {
          const cur = prev[selectedAudioConfigId];
          const first = voices[0]?.id;
          if (!first) return prev;
          if (cur?.voice_id && voices.some((x) => x.id === cur.voice_id)) return prev;
          const firstEng = voices[0]?.supported_engines?.includes('neural')
            ? 'neural'
            : (voices[0]?.supported_engines?.[0] ?? 'neural');
          return {
            ...prev,
            [selectedAudioConfigId]: {
              ...(cur ?? {}),
              voice_id: first,
              voice_settings: { ...(cur?.voice_settings ?? {}), engine: firstEng },
            },
          };
        });
      })
      .catch(() => {
        if (!cancelled) {
          setPollyVoicesByConfig((p) => ({ ...p, [selectedAudioConfigId]: [] }));
          setPollyEnginesByConfig((p) => ({ ...p, [selectedAudioConfigId]: [] }));
        }
      })
      .finally(() => {
        if (!cancelled) {
          setPollyVoicesLoading((prev) => ({ ...prev, [selectedAudioConfigId]: false }));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [selectedAudioConfigId, selectedProvider?.id]);

  /** Blob URLs para miniaturas da Galeria de Versões (quando image_url é path, requer auth). Cache evita refetch. */
  const [galleryBlobUrls, setGalleryBlobUrls] = useState<Record<string, string>>({});
  const galleryBlobUrlsRef = useRef<Record<string, string>>({});
  useEffect(() => {
    const items = thumbnailHistory.filter((i) => i.image_url?.startsWith('/'));
    if (items.length === 0) {
      galleryBlobUrlsRef.current = {};
      setGalleryBlobUrls({});
      return () => {};
    }
    const token = getStoredToken();
    if (!token) return () => {};
    const base = getApiBaseUrl();
    let cancelled = false;
    const fetchWithRetry = async (
      item: (typeof items)[0],
      retries = 2
    ): Promise<{ id: string; url: string } | null> => {
      if (!item.image_url?.startsWith('/')) return null;
      const fullUrl = `${base}${item.image_url}`;
      const fetchBlob = (): Promise<Blob | null> => {
        const run = (attempt: number): Promise<Blob | null> =>
          fetch(fullUrl, { headers: { Authorization: `Bearer ${token}` } })
            .then((r) => (r.ok ? r.blob() : null))
            .catch(() => null)
            .then((blob) => {
              if (blob) return blob;
              if (attempt < retries)
                return new Promise((res) => setTimeout(() => run(attempt + 1).then(res), 600));
              return null;
            });
        return run(0);
      };
      const url = await getOrFetchImageBlobUrl(fullUrl, fetchBlob);
      if (cancelled || !url) return null;
      return { id: String(item.id), url };
    };
    Promise.all(items.map((item) => fetchWithRetry(item))).then((results) => {
      if (cancelled) return;
      const next: Record<string, string> = {};
      results.forEach((r) => {
        if (r) next[r.id] = r.url;
      });
      galleryBlobUrlsRef.current = next;
      setGalleryBlobUrls(next);
    });
    return () => {
      cancelled = true;
    };
  }, [thumbnailHistory]);

  const galleryPreviewBlobUrlRef = useRef<string | null>(null);
  useEffect(() => {
    if (!galleryPreviewItem?.image_url) {
      setGalleryPreviewImageUrl(null);
      return;
    }
    const url = galleryPreviewItem.image_url;
    if (url.startsWith('/')) {
      const token = getStoredToken();
      if (!token) {
        setGalleryPreviewImageUrl(null);
        return;
      }
      const base = getApiBaseUrl();
      const fullUrl = `${base}${url}`;
      let cancelled = false;
      getOrFetchImageBlobUrl(fullUrl, () =>
        fetch(fullUrl, { headers: { Authorization: `Bearer ${token}` } }).then((r) =>
          r.ok ? r.blob() : null
        )
      )
        .then((blobUrl) => {
          if (!cancelled && blobUrl) {
            galleryPreviewBlobUrlRef.current = blobUrl;
            setGalleryPreviewImageUrl(blobUrl);
          } else if (!cancelled) setGalleryPreviewImageUrl(null);
        })
        .catch(() => {
          if (!cancelled) setGalleryPreviewImageUrl(null);
        });
      return () => {
        cancelled = true;
        galleryPreviewBlobUrlRef.current = null;
        setGalleryPreviewImageUrl(null);
      };
    }
    setGalleryPreviewImageUrl(url);
    return () => {};
  }, [galleryPreviewItem?.id, galleryPreviewItem?.image_url]);

  const scriptTextForVisualMotor = useMemo(
    () => getScriptTextForVisualMotor(kit),
    [kit?.script, kit?.formatted_script, kit?.narration_ready_text]
  );
  const visualScriptFingerprint = useMemo(
    () =>
      scriptTextForVisualMotor.length >= 50
        ? getVisualScriptFingerprint(scriptTextForVisualMotor)
        : '',
    [scriptTextForVisualMotor]
  );

  // Gera guia visual de cenas na primeira abertura (ou quando o script mudou); persiste no kit
  const [generatingVisualScriptAuto, setGeneratingVisualScriptAuto] = useState(false);
  useEffect(() => {
    const scriptIdVs = visualScriptFingerprint;
    const scriptForMotor = scriptTextForVisualMotor;
    const hasVisualScenes = Boolean(kit?.visual_scenes?.length);
    const visualScriptChanged = scriptIdVs && kit?.visual_scenes_from_script_id !== scriptIdVs;
    const visualAlreadyFailed =
      scriptIdVs && kit?.visual_scenes_failed_for_script_id === scriptIdVs;
    const shouldGenerateVisual =
      scriptForMotor.length >= 50 &&
      (!hasVisualScenes || visualScriptChanged) &&
      !visualAlreadyFailed &&
      !generatingVisualScriptAuto &&
      kit;
    if (!shouldGenerateVisual) return;
    setGeneratingVisualScriptAuto(true);
    generateVisualScript(scriptForMotor, visualScriptDurationOpts)
      .then((res) => {
        const scenes = normalizeVisualScenesFromApi(res.scenes);
        const updated: KitViralPayload = {
          ...kit,
          visual_scenes: scenes,
          visual_scenes_from_script_id: scriptIdVs,
          visual_scenes_failed_for_script_id: undefined,
          scene_previews: [],
          updated_at: new Date().toISOString(),
        };
        setKit(updated);
        persistKitToPlan(updated, planContext, contentPlanIdRef);
      })
      .catch(() => {
        const failed: KitViralPayload = {
          ...kit,
          visual_scenes_failed_for_script_id: scriptIdVs,
          updated_at: new Date().toISOString(),
        };
        setKit(failed);
        persistKitToPlan(failed, planContext, contentPlanIdRef);
      })
      .finally(() => setGeneratingVisualScriptAuto(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps -- kit in body for latest ref
  }, [
    visualScriptFingerprint,
    scriptTextForVisualMotor,
    kit?.visual_scenes?.length,
    kit?.visual_scenes_from_script_id,
    kit?.visual_scenes_failed_for_script_id,
    generatingVisualScriptAuto,
    visualScriptDurationOpts,
  ]);

  const visualGuideStepLabels = useMemo(
    () =>
      [
        t('kitViral.visualGuideStep1', 'Analisando ritmo da narração...'),
        t('kitViral.visualGuideStep2', 'Gerando direção de arte com IA...'),
        t('kitViral.visualGuideStep3', 'Sincronizando cenas com o áudio gravado...'),
        t('kitViral.visualGuideStep4', 'Finalizando guia de produção...'),
      ] as const,
    [t]
  );

  const visualGuideStatusHint = useMemo(
    () =>
      t(
        'kitViral.visualGuideWaitHint',
        'O Motor F pode levar de segundos a vários minutos — quanto mais cenas, mais tempo (dezenas de cenas costumam passar de alguns minutos). Não feche este separador.'
      ),
    [t]
  );

  const visualGuideMicroTips = useMemo(
    () =>
      [
        t(
          'kitViral.visualGuideMicroTip1',
          'Legendas com bom contraste ajudam a segurar atenção nos primeiros segundos.'
        ),
        t(
          'kitViral.visualGuideMicroTip2',
          'O guia combina o seu texto com prompts visuais prontos para gerar imagens.'
        ),
        t(
          'kitViral.visualGuideMicroTip3',
          'Quando envia a duração real do áudio, os tempos nascem mais fiéis ao MP3.'
        ),
        t(
          'kitViral.visualGuideMicroTip4',
          'Depois disto, gere imagens por cena antes de montar o vídeo final.'
        ),
      ] as const,
    [t]
  );

  const visualGuideMotorBusy = generatingVisualScript || generatingVisualScriptAuto;

  useEffect(() => {
    if (!visualGuideMotorBusy) {
      setVisualGuideStageIndex(0);
      return;
    }
    setVisualGuideStageIndex(0);
    const id = window.setInterval(() => {
      setVisualGuideStageIndex((prev) => (prev < 2 ? prev + 1 : prev));
    }, 4000);
    return () => window.clearInterval(id);
  }, [visualGuideMotorBusy]);

  type KitTabLockKind = 'motor_f' | 'production_busy' | 'audio' | 'thumbnail' | 'seo';

  const productionGuideActionsBusy =
    generatingAllSceneImages ||
    generatingSceneImageIndices.size > 0 ||
    exportingPdf ||
    generatingFinalVideo ||
    deletingAllSceneAssets;

  const kitTabLock = useMemo((): KitTabLockKind | null => {
    if (visualGuideMotorBusy) return 'motor_f';
    if (productionGuideActionsBusy) return 'production_busy';
    if (generatingNarration) return 'audio';
    if (generatingThumbnail || loadingThumbnailIdeas || pivotLoading) return 'thumbnail';
    if (seoExtracting) return 'seo';
    return null;
  }, [
    visualGuideMotorBusy,
    productionGuideActionsBusy,
    generatingNarration,
    generatingThumbnail,
    loadingThumbnailIdeas,
    pivotLoading,
    seoExtracting,
  ]);

  const kitLockedTabTitle = useMemo(() => {
    if (!kitTabLock) return undefined;
    switch (kitTabLock) {
      case 'motor_f':
        return t(
          'kitViral.tabLockedMotorFGuide',
          'Guia visual em geração. Use o separador «Cenas e vídeo» e aguarde.'
        );
      case 'production_busy':
        return t(
          'kitViral.tabLockedProductionBusy',
          'Operação em curso no guia de cenas. Permaneça em «Cenas e vídeo» até terminar.'
        );
      case 'audio':
        return t(
          'kitViral.tabLockedGeneratingAudio',
          'Narração em geração. Permaneça no separador «Áudio» e aguarde.'
        );
      case 'thumbnail':
        return t(
          'kitViral.tabLockedGeneratingThumbnail',
          'Thumbnail ou ideias em geração. Permaneça no separador «Thumbnail» e aguarde.'
        );
      case 'seo':
        return t(
          'kitViral.tabLockedGeneratingSeo',
          'Extração SEO em curso. Permaneça no separador «SEO» e aguarde.'
        );
      default:
        return undefined;
    }
  }, [kitTabLock, t]);

  const kitTabDisabled = (
    tab: 'script' | 'thumbnail' | 'audio' | 'production' | 'seo' | 'checklist'
  ): boolean => {
    if (!kitTabLock) return false;
    if (kitTabLock === 'motor_f') return tab !== 'production';
    if (kitTabLock === 'production_busy') return tab !== 'production';
    if (kitTabLock === 'audio') return tab !== 'audio';
    if (kitTabLock === 'thumbnail') return tab !== 'thumbnail';
    if (kitTabLock === 'seo') return tab !== 'seo';
    return false;
  };

  const kitHeaderVideoTitle = useMemo(() => {
    const topic = (kit?.topic || '').trim();
    if (topic) return topic;
    const raw = (kit?.script || kit?.formatted_script || '').trim();
    if (!raw) return '';
    const first =
      raw
        .split('\n')
        .map((line) => line.trim())
        .find((line) => line.length > 0) ?? '';
    if (!first) return '';
    return first.length > 220 ? `${first.slice(0, 220)}…` : first;
  }, [kit?.topic, kit?.script, kit?.formatted_script]);

  /** MP3 carregou depois do guia: reescala tempos no cliente (idempotente se já coincidir com a API). */
  useEffect(() => {
    const d = narrationProbeDurationSec;
    if (d == null || !Number.isFinite(d) || d <= 1) return;
    if (!kit?.visual_scenes?.length) return;
    const rescaled = rescaleVisualSceneTimestamps(kit.visual_scenes, d);
    const unchanged = kit.visual_scenes.every(
      (s, i) => s.timestamp_estimated === rescaled[i]?.timestamp_estimated
    );
    if (unchanged) return;
    const updated: KitViralPayload = {
      ...kit,
      visual_scenes: rescaled,
      updated_at: new Date().toISOString(),
    };
    setKit(updated);
    void persistKitToPlan(updated, planContext, contentPlanIdRef);
  }, [narrationProbeDurationSec, kit, planContext]);

  const copyToClipboard = async (text: string, key: 'script' | 'narration' | 'thumb') => {
    await navigator.clipboard.writeText(text);
    setCopied(key);
    setTimeout(() => setCopied(null), 2000);
  };

  const handleGenerateNarration = async () => {
    const text = getCleanNarrationText(kit?.narration_ready_text || kit?.script || '');
    if (!text?.trim()) {
      toast.error(t('kitViral.audioErrorNoScript', 'Gere o roteiro primeiro.'));
      return;
    }
    const configIdCaptured = selectedAudioConfigId || 'default';
    const scriptFp = fingerprintNarrationText(text);
    const overrides = selectedAudioConfigId
      ? ttsOverridesByConfig[selectedAudioConfigId]
      : undefined;
    const cfg = audioConfigs.find((c) => c.id === selectedAudioConfigId);
    const pid = cfg?.provider_id;
    const customEl = overrides?.custom_voice_id?.trim();
    let voiceIdForRequest = pid === 'elevenlabs' && customEl ? customEl : overrides?.voice_id;
    if (pid === 'noiz_ai' && !(voiceIdForRequest || '').trim()) {
      voiceIdForRequest = noizVoicesByConfig[selectedAudioConfigId]?.[0]?.id ?? '883b6b7c';
    }
    if (pid === 'aws_polly' && !(voiceIdForRequest || '').trim()) {
      voiceIdForRequest = pollyVoicesByConfig[selectedAudioConfigId]?.[0]?.id ?? 'Camila';
    }
    setGeneratingNarration(true);
    setNarrationProgress({ progress: 0, current_step: undefined });
    try {
      const projectId = planContext
        ? planContext.type === 'launch'
          ? `launch_${planContext.launchId}_d${planContext.dayNumber}_v${planContext.videoIndex}`
          : `draft_${planContext.draftId}`
        : undefined;
      const { task_id } = await generateNarrationAsync({
        text: text.trim(),
        project_id: projectId,
        config_id: selectedAudioConfigId || undefined,
        voice_id: voiceIdForRequest,
        model_id: overrides?.model_id,
        voice_settings: overrides?.voice_settings,
      });
      const pollInterval = 1500;
      const poll = async (): Promise<void> => {
        const status = await getNarrationStatus(task_id);
        setNarrationProgress({
          progress: status.progress,
          current_step: status.current_step ?? undefined,
        });
        if (status.status === 'completed' && status.download_url) {
          const base = kitRef.current;
          if (!base) return;
          const prevByConfig = base.narration_by_config ?? {};
          const updated: KitViralPayload = {
            ...base,
            audio_download_url: status.download_url,
            narration_by_config: {
              ...prevByConfig,
              [configIdCaptured]: {
                download_url: status.download_url,
                script_fingerprint: scriptFp,
              },
            },
            updated_at: new Date().toISOString(),
          };
          setKit(updated);
          persistKitToPlan(updated, planContext, contentPlanIdRef);
          toast.success(t('kitViral.audioGenerated', 'Narração gerada com sucesso!'));
          return;
        }
        if (status.status === 'failed') {
          toast.error(status.error_message || t('kitViral.audioError', 'Erro ao gerar narração.'));
          return;
        }
        await new Promise((r) => setTimeout(r, pollInterval));
        return poll();
      };
      await poll();
    } catch (e) {
      toast.error(
        (e instanceof Error ? e.message : String(e)) ||
          t(
            'kitViral.audioError',
            'Erro ao gerar narração. Configure o áudio em Configuração de Dados Híbridos.'
          )
      );
    } finally {
      setGeneratingNarration(false);
      setNarrationProgress(null);
    }
  };

  const handleListenSample = useCallback(() => {
    const el = narrationAudioRef.current;
    if (el && narrationPlayerSrc) {
      void el.play().catch(() => {
        toast.error(t('kitViral.audioPlayError', 'Não foi possível reproduzir o áudio.'));
      });
    } else {
      toast.info(
        t('kitViral.listenSampleNoAudio', 'Gere uma narração primeiro para ouvir a amostra.')
      );
    }
  }, [narrationPlayerSrc]);

  const handleNarrationPlayPause = useCallback(() => {
    const el = narrationAudioRef.current;
    if (!narrationPlayerSrc) {
      toast.info(
        t('kitViral.listenSampleNoAudio', 'Gere uma narração primeiro para ouvir a amostra.')
      );
      return;
    }
    if (!el) return;
    if (el.paused) void el.play().catch(() => {});
    else el.pause();
  }, [narrationPlayerSrc]);

  // Overlay só do kit (veio do Meu Lançamento). Nunca usar título longo; nunca regerar.
  // Overlay só da ideia selecionada ("Usar esta") ou da última geração — sem pills/CTR Advisor
  const rawFromKit = kit?.thumbnail_text?.trim();
  const rawFromGenerated = kit?.generated_thumbnail_text?.trim();
  const currentOverlayText =
    (rawFromGenerated && isShortOverlay(rawFromGenerated)
      ? rawFromGenerated
      : toShortOverlay(rawFromGenerated) || undefined) ??
    (rawFromKit && isShortOverlay(rawFromKit)
      ? rawFromKit
      : toShortOverlay(rawFromKit) || undefined) ??
    undefined;
  const thumbnailHintForApi =
    currentOverlayText && isShortOverlay(currentOverlayText)
      ? currentOverlayText
      : toShortOverlay(kit?.thumbnail_text ?? kit?.generated_thumbnail_text) || undefined;

  const handleLoadThumbnailIdeas = async () => {
    const title = kit?.topic || (kit?.script ?? '').slice(0, 200) || '';
    if (!title.trim()) {
      toast.error(t('kitViral.thumbNeedTitle', 'Informe o título/tópico do vídeo no kit.'));
      return;
    }
    setLoadingThumbnailIdeas(true);
    setThumbnailIdeas(null);
    try {
      const scriptSample = (kit?.script ?? '').trim().slice(0, 100_000);
      const res = await getThumbnailVariations({
        video_title: title.trim(),
        niche: kit?.niche ?? undefined,
        variations: 5,
        language: kit?.language ?? undefined,
        script_sample: scriptSample || undefined,
      });
      const ideas = res.thumbnails ?? [];
      setThumbnailIdeas(ideas);
      if (kit && ideas.length > 0) {
        const updated: KitViralPayload = {
          ...kit,
          thumbnail_ideas: ideas,
          updated_at: new Date().toISOString(),
        };
        setKit(updated);
        persistKitToPlan(updated, planContext, contentPlanIdRef);
      }
      if (!ideas.length)
        toast.info(t('kitViral.noThumbnailIdeas', 'Nenhuma ideia retornada. Tente novamente.'));
    } catch (e) {
      toast.error(
        e instanceof Error
          ? e.message
          : t('kitViral.thumbIdeasError', 'Falha ao carregar ideias de thumbnail.')
      );
    } finally {
      setLoadingThumbnailIdeas(false);
    }
  };

  const handleUseThumbnailIdea = (variation: ThumbnailVariationItem) => {
    const updated: KitViralPayload = {
      ...kit!,
      thumbnail_concept: variation.visual_hook,
      generated_thumbnail_text: isShortOverlay(variation.text_overlay)
        ? variation.text_overlay
        : toShortOverlay(variation.text_overlay) || undefined,
      thumbnail_text: variation.text_overlay,
      updated_at: new Date().toISOString(),
    };
    setKit(updated);
    persistKitToPlan(updated, planContext, contentPlanIdRef);
    toast.success(
      t('kitViral.ideaApplied', 'Ideia aplicada. Clique em "Gerar thumbnail" para gerar a imagem.')
    );
  };

  /** URL da thumb atual para o pivot (backend extrai image_id deste path). */
  const pivotCurrentImageUrl =
    kit?.generated_image_download_url ??
    (kit?.generated_image_url?.startsWith('/') ? kit.generated_image_url : undefined);
  const canStrategicPivot = Boolean(
    pivotCurrentImageUrl && pivotCurrentImageUrl.includes('generated-image/')
  );

  /** Extrai o id da imagem do storage a partir da URL (path ou absoluta) para comparação. */
  const getPreviewImageId = (url: string | undefined) => {
    if (!url || !url.includes('generated-image/')) return null;
    return url.split('generated-image/')[1]?.split('?')[0]?.replace(/^\/+/, '') || null;
  };

  /** Chamado quando o fetch da imagem falha. Não limpamos o kit para não apagar a thumb recém-gerada (ex.: após pivot). */
  const handlePreviewLoadError = useCallback(() => {
    // Não limpar URLs: após pivot/geração o fetch pode falhar por timing ou rede; manter a URL evita preview vazio.
  }, []);

  /** Define a thumbnail da galeria como a do preview (e para Refinar Estratégia). */
  const handleUseGalleryItemAsPreview = (galleryItem: ThumbnailHistoryItem) => {
    if (!kit) return;
    lastPivotDataUrlRef.current = null;
    const imageUrl = galleryItem.image_url;
    const isPath = imageUrl?.startsWith('/');
    const updated: KitViralPayload = {
      ...kit,
      generated_image_url: isPath ? undefined : imageUrl,
      generated_image_download_url: isPath ? imageUrl : undefined,
      generated_prompt_used: galleryItem.prompt_text ?? kit.generated_prompt_used,
      thumbnail_model_used: galleryItem.model_used ?? kit.thumbnail_model_used,
      thumbnail_audit: undefined,
      updated_at: new Date().toISOString(),
    };
    setKit(updated);
    persistKitToPlan(updated, planContext, contentPlanIdRef);
    setGalleryPreviewItem(null);
    toast.success(
      t(
        'kitViral.galleryItemSetAsPreview',
        'Thumbnail selecionada para o preview. Use "Refinar Estratégia" com ela.'
      )
    );
  };

  const handleStrategicPivot = async () => {
    if (!kit || !pivotFeedback.trim() || !pivotCurrentImageUrl) return;
    setPivotLoading(true);
    setGeneratingThumbnail(true);
    setThumbnailProgress({ progress: 0, current_step: undefined });
    try {
      const { task_id } = await thumbnailPivotAsync({
        feedback: pivotFeedback.trim(),
        overlay_text: currentOverlayText || kit.generated_thumbnail_text || undefined,
        current_image_url: pivotCurrentImageUrl,
        project_id: thumbnailProjectId ?? undefined,
        niche: kit.niche,
        archetype: kit.thumbnail_concept ? '' : undefined,
      });
      const pollInterval = 1500;
      const poll = async (): Promise<void> => {
        const status = await getImageTaskStatus(task_id);
        setThumbnailProgress({
          progress: status.progress,
          current_step: status.current_step ?? undefined,
        });
        if (status.status === 'completed') {
          const meta = (status.result_metadata || {}) as {
            thumbnail_text?: string;
            prompt_used?: string;
            tier_at_generation?: string;
            model_used?: string;
            thumbnail_audit?: ThumbnailAudit | null;
            thumbnail_concept_used?: string;
          };
          const thumbDownloadUrl = status.result_download_url ?? undefined;
          const thumbImageUrl = status.result_image_url ?? undefined;
          const updated: KitViralPayload = {
            ...kit!,
            generated_image_url: thumbDownloadUrl ? undefined : thumbImageUrl,
            generated_image_download_url: thumbDownloadUrl ?? undefined,
            generated_thumbnail_text: isShortOverlay(meta.thumbnail_text)
              ? meta.thumbnail_text
              : toShortOverlay(meta.thumbnail_text) || undefined,
            generated_prompt_used: meta.prompt_used ?? undefined,
            thumbnail_concept: meta.thumbnail_concept_used ?? kit?.thumbnail_concept,
            thumbnail_tier_at_generation:
              (meta.tier_at_generation as 'pro' | 'cloudflare' | 'meta_ai') ?? undefined,
            thumbnail_model_used: meta.model_used ?? undefined,
            thumbnail_audit: meta.thumbnail_audit ?? undefined,
            updated_at: new Date().toISOString(),
          };
          setKit(updated);
          lastPivotDataUrlRef.current = null;
          const toPersist: KitViralPayload = thumbDownloadUrl
            ? { ...updated, generated_image_url: thumbDownloadUrl }
            : updated;
          await persistKitToPlan(toPersist, planContext, contentPlanIdRef);
          getThumbnailHistory({ project_id: thumbnailProjectId ?? undefined, limit: 50 })
            .then((r) => setThumbnailHistory(r.items ?? []))
            .catch(() => {});
          setPivotModalOpen(false);
          setPivotFeedback('');
          toast.success(
            t('kitViral.pivotSuccess', 'Nova thumbnail gerada com base no seu feedback.')
          );
          return;
        }
        if (status.status === 'failed') {
          setPivotModalOpen(false);
          setPivotFeedback('');
          toast.error(
            status.error_message || t('kitViral.pivotError', 'Falha na Regeneração Estratégica.')
          );
          return;
        }
        await new Promise((r) => setTimeout(r, pollInterval));
        return poll();
      };
      await poll();
    } catch (e) {
      toast.error(
        e instanceof Error
          ? e.message
          : t('kitViral.pivotError', 'Falha na Regeneração Estratégica.')
      );
    } finally {
      setPivotLoading(false);
      setGeneratingThumbnail(false);
      setThumbnailProgress(null);
    }
  };

  const handleGenerateThumbnail = async (forcePro = false) => {
    lastPivotDataUrlRef.current = null;
    const title = kit?.topic || (kit?.script ?? '').slice(0, 200) || '';
    if (!title.trim()) {
      toast.error(t('kitViral.thumbNeedTitle', 'Informe o título/tópico do vídeo no kit.'));
      return;
    }
    const tier = forcePro ? 'pro' : thumbnailModelTier;

    setGeneratingThumbnail(true);
    setThumbnailProgress({ progress: 0, current_step: undefined });
    try {
      const scriptToSend = (kit?.script || kit?.formatted_script || '').trim();
      const { task_id } = await generateThumbnailAsync({
        title: title.trim(),
        niche: kit?.niche,
        subniche: kit?.subniche,
        script: scriptToSend.length >= 50 ? scriptToSend : undefined,
        thumbnail_text_hint: thumbnailHintForApi,
        thumbnail_concept_used: kit?.thumbnail_concept?.trim() || undefined,
        model_tier: tier as 'pro' | 'cloudflare' | 'meta_ai',
        model:
          tier === 'cloudflare'
            ? sceneImageModel
            : tier === 'pro'
              ? effectiveSceneModel
              : undefined,
        aspect_ratio: sceneImageAspectRatio,
        project_id: thumbnailProjectId,
      });
      const pollInterval = 1500;
      const poll = async (): Promise<void> => {
        const status = await getImageTaskStatus(task_id);
        setThumbnailProgress({
          progress: status.progress,
          current_step: status.current_step ?? undefined,
        });
        if (status.status === 'completed') {
          const meta = (status.result_metadata || {}) as {
            thumbnail_text?: string;
            prompt_used?: string;
            tier_at_generation?: string;
            model_used?: string;
            thumbnail_audit?: ThumbnailAudit | null;
          };
          const thumbText = meta.thumbnail_text;
          const thumbDownloadUrl = status.result_download_url ?? undefined;
          const thumbImageUrl = status.result_image_url ?? undefined;
          const updated: KitViralPayload = {
            ...kit!,
            generated_image_url: thumbDownloadUrl ? undefined : thumbImageUrl,
            generated_image_download_url: thumbDownloadUrl ?? undefined,
            generated_thumbnail_text: isShortOverlay(thumbText)
              ? thumbText
              : toShortOverlay(thumbText) || undefined,
            generated_prompt_used: meta.prompt_used ?? undefined,
            thumbnail_tier_at_generation:
              (meta.tier_at_generation as 'pro' | 'cloudflare' | 'meta_ai') ?? undefined,
            thumbnail_model_used: meta.model_used ?? undefined,
            thumbnail_audit: meta.thumbnail_audit ?? undefined,
            updated_at: new Date().toISOString(),
          };
          setKit(updated);
          const toPersist: KitViralPayload = thumbDownloadUrl
            ? { ...updated, generated_image_url: thumbDownloadUrl }
            : updated;
          void persistKitToPlan(toPersist, planContext, contentPlanIdRef);
          getThumbnailHistory({ project_id: thumbnailProjectId, limit: 4 })
            .then((r) => setThumbnailHistory(r.items || []))
            .catch(() => {});
          toast.success(t('kitViral.thumbGenerated', 'Thumbnail viralizada com sucesso! 🚀'));
          return;
        }
        if (status.status === 'failed') {
          toast.error(
            status.error_message || t('kitViral.thumbError', 'Falha ao gerar thumbnail.')
          );
          return;
        }
        await new Promise((r) => setTimeout(r, pollInterval));
        return poll();
      };
      await poll();
    } catch (e) {
      const msg =
        e instanceof Error ? e.message : t('kitViral.thumbError', 'Falha ao gerar thumbnail.');
      toast.error(msg);
    } finally {
      setGeneratingThumbnail(false);
      setThumbnailProgress(null);
    }
  };

  const handleGenerateSceneImage = async (prompt: string, rowIndex: number) => {
    if (!prompt?.trim() || !kit || generatingAllSceneImages) return;
    try {
      await runGenerateSceneImage(prompt, rowIndex);
      toast.success(t('kitViral.sceneImageGenerated', 'Imagem gerada!'));
    } catch (e) {
      toast.error(
        e instanceof Error ? e.message : t('kitViral.sceneImageError', 'Falha ao gerar imagem.')
      );
    }
  };

  const handleDownloadScenePreview = async (rowIndex: number) => {
    const preview = kit?.scene_previews?.[rowIndex];
    if (!preview) return;
    if (preview.download_url) {
      const token = getStoredToken();
      if (!token) return;
      try {
        const base = getApiBaseUrl();
        const r = await fetch(`${base}${preview.download_url}`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (!r.ok) return;
        const blob = await r.blob();
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = `scene-${rowIndex + 1}-${Date.now()}.jpg`;
        a.click();
        URL.revokeObjectURL(a.href);
      } catch {
        if (preview.image_url) {
          const a = document.createElement('a');
          a.href = preview.image_url;
          a.download = `scene-${rowIndex + 1}.png`;
          a.click();
        }
      }
    } else if (preview.image_url) {
      const a = document.createElement('a');
      a.href = preview.image_url;
      a.download = `scene-${rowIndex + 1}.png`;
      a.click();
    }
  };

  const handleDownloadGalleryItem = async (item: ThumbnailHistoryItem) => {
    if (!item?.image_url) return;
    if (item.image_url.startsWith('/')) {
      const token = getStoredToken();
      if (!token) return;
      try {
        const base = getApiBaseUrl();
        const r = await fetch(`${base}${item.image_url}`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (!r.ok) return;
        const blob = await r.blob();
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = `thumb-${item.id}-${Date.now()}.jpg`;
        a.click();
        URL.revokeObjectURL(a.href);
      } catch {
        const a = document.createElement('a');
        a.href = item.image_url;
        a.download = `thumb-${item.id}.png`;
        a.click();
      }
    } else {
      const a = document.createElement('a');
      a.href = item.image_url;
      a.download = `thumb-${item.id}.png`;
      a.click();
    }
  };

  const handleGenerateVisualScript = async () => {
    const scriptToUse = getScriptTextForVisualMotor(kit);
    if (!scriptToUse || scriptToUse.length < 50) return;
    setGeneratingVisualScript(true);
    try {
      const res = await generateVisualScript(scriptToUse, visualScriptDurationOpts);
      const scriptIdVs = getVisualScriptFingerprint(scriptToUse);
      const scenes = normalizeVisualScenesFromApi(res.scenes);
      const updated: KitViralPayload = {
        ...kit!,
        visual_scenes: scenes,
        visual_scenes_from_script_id: scriptIdVs,
        visual_scenes_failed_for_script_id: undefined,
        scene_previews: [],
        updated_at: new Date().toISOString(),
      };
      setKit(updated);
      persistKitToPlan(updated, planContext, contentPlanIdRef);
      toast.success(t('kitViral.sceneGuideSuccess', 'Guia visual de cenas gerado!'));
    } catch (e) {
      toast.error(
        e instanceof Error
          ? e.message
          : t('kitViral.sceneGuideError', 'Falha ao gerar guia visual.')
      );
    } finally {
      setGeneratingVisualScript(false);
    }
  };

  /** Texto limpo para ElevenLabs/Play.ht: sem [GANCHO], direções de cena ou markdown. */
  const narrationText = getCleanNarrationText(kit?.narration_ready_text || kit?.script || '');
  /** Mesma base do Motor F e da tabela Guia Viral: roteiro original primeiro (não só o espelho TTS). */
  const guideNarrationText = getScriptTextForKitGuide(kit);
  const narrationFingerprint = useMemo(
    () => fingerprintNarrationText(narrationText),
    [narrationText]
  );
  const selectedNarrationEntry = kit?.narration_by_config?.[selectedAudioConfigId];
  const narrationStaleForSelected = Boolean(
    selectedNarrationEntry?.download_url &&
    selectedNarrationEntry.script_fingerprint &&
    selectedNarrationEntry.script_fingerprint !== narrationFingerprint
  );
  const savedNarrationSummaries = useMemo(() => {
    const m = kit?.narration_by_config;
    if (!m || !Object.keys(m).length) {
      return [] as { id: string; label: string; download_url?: string }[];
    }
    return Object.keys(m).map((id) => {
      const cfg = audioConfigs.find((c) => c.id === id);
      const label = cfg?.display_name?.trim() || cfg?.provider_id || id;
      const download_url = m[id]?.download_url;
      return { id, label, download_url };
    });
  }, [kit?.narration_by_config, audioConfigs]);
  const scriptDisplay = kit?.script || kit?.formatted_script || '';

  const thumbPrompt = buildThumbPrompt(
    kit?.thumbnail_concept,
    currentOverlayText ?? kit?.thumbnail_text
  );
  /** Prompt completo a copiar: o que foi enviado à IA quando gerou (com overlay), senão o montado com todas as instruções. */
  const thumbPromptToCopy = kit?.generated_prompt_used ?? thumbPrompt;
  /**
   * Guia Viral: batidas PicoClaw primeiro; depois Motor F. **A duração real da narração (MP3) é a referência**
   * para o vídeo final (stitch usa `totalNarrationDurationSec`); a tabela é estimativa para edição — regenere o guia se desalinhar.
   */
  const viralProductionGuide = useMemo(() => {
    const rawScript = (kit?.script || kit?.formatted_script || '').trim();
    const retentionBeats = parseRetentionInlineBeats(rawScript);
    let rows: ViralProductionGuideRow[] = [];

    if (retentionBeats.length >= 2) {
      const merged = buildGuideFromRetentionBeats(retentionBeats, kit?.visual_scenes);
      if (merged.length > 0) rows = merged;
    }

    if (rows.length === 0 && kit?.visual_scenes?.length) {
      const vs = kit.visual_scenes;
      const motorAligned = vs.every(
        (s) =>
          (s.audio_segment || '').trim().length > 0 && (s.scene_prompt_en || '').trim().length > 0
      );
      if (motorAligned) {
        const aligned = buildGuideFromAlignedVisualScenes(vs);
        if (aligned.length > 0) rows = aligned;
      }
      if (rows.length === 0) {
        rows = calculateSyncGuide(guideNarrationText, vs, WPM);
      }
    }

    if (rows.length === 0) {
      rows = getEditingGuideFallback(guideNarrationText, WPM);
    }

    return rebaseGuideTimeLabelsToStartAtZero(rows);
  }, [guideNarrationText, kit?.visual_scenes, kit?.script, kit?.formatted_script]);

  const guideTimelineEndSec = useMemo(() => {
    const rows = viralProductionGuide;
    if (!rows.length) return null;
    return parseEndSecondsFromTimeLabel(rows[rows.length - 1]!.timeLabel) ?? null;
  }, [viralProductionGuide]);

  /** Áudio ≠ fim do guia: informativo — o utilizador deve regerar o guia visual para alinhar à narração gravada. */
  const narrationVersusGuideMismatch = useMemo(() => {
    if (narrationStaleForSelected) return null;
    const ad = narrationProbeDurationSec;
    const gd = guideTimelineEndSec;
    if (ad == null || gd == null || ad <= 0 || gd <= 0) return null;
    if (Math.abs(ad - gd) < GUIDE_AUDIO_MISMATCH_THRESHOLD_SEC) return null;
    return { audioSec: ad, guideSec: gd };
  }, [narrationProbeDurationSec, guideTimelineEndSec, narrationStaleForSelected]);

  const seoEstimatedDurationSeconds = useMemo(() => {
    const rows = viralProductionGuide;
    if (!rows.length) return undefined;
    const end = parseEndSecondsFromTimeLabel(rows[rows.length - 1]!.timeLabel);
    return end != null && end >= GUIDE_SECONDS_PER_BEAT ? end : undefined;
  }, [viralProductionGuide]);

  const sceneImageBatchTaskCount = useMemo(
    () => viralProductionGuide.filter((row) => row.suggestedVisual?.trim()).length,
    [viralProductionGuide]
  );

  /** Cenas com prompt que ainda não têm imagem (lote só preenche estes). */
  const sceneImageBatchMissingCount = useMemo(() => {
    let n = 0;
    for (let idx = 0; idx < viralProductionGuide.length; idx++) {
      if (!viralProductionGuide[idx]?.suggestedVisual?.trim()) continue;
      const p = kit?.scene_previews?.[idx];
      if (!(p?.download_url ?? p?.image_url ?? '').trim()) n += 1;
    }
    return n;
  }, [viralProductionGuide, kit?.scene_previews]);

  /** Checklist de postagem: etapas do kit preenchidas automaticamente. */
  const postingChecklist = useMemo(() => {
    const scriptOk = Boolean((kit?.script || kit?.formatted_script || '').trim());
    const hasAnyNarrationByConfig = Boolean(
      kit?.narration_by_config &&
        Object.values(kit.narration_by_config).some(
          (e) => typeof e?.download_url === 'string' && e.download_url.trim().length > 0
        )
    );
    const audioOk = Boolean(
      hasAnyNarrationByConfig ||
        (hasLegacyNarration && Boolean(legacyNarrationUrl) && !legacyAudioLoadFailed) ||
        Boolean(typeof kit?.audio_url === 'string' && kit.audio_url.trim())
    );
    const thumbOk = Boolean(
      (typeof kit?.generated_image_url === 'string' && kit.generated_image_url.trim()) ||
        (typeof kit?.generated_image_download_url === 'string' && kit.generated_image_download_url.trim())
    );
    const guideOk = Boolean(kit?.visual_scenes?.length);
    const scenesOk =
      guideOk &&
      (sceneImageBatchTaskCount === 0 || sceneImageBatchMissingCount === 0);
    const seoOk = kit?.seo_extraction?.success === true;
    const finalVideoOk = Boolean(
      kit?.final_video_urls?.some((u) => typeof u === 'string' && u.trim().length > 0)
    );
    return {
      script: scriptOk,
      audio: audioOk,
      thumb: thumbOk,
      guide: guideOk,
      scenes: scenesOk,
      seo: seoOk,
      finalVideo: finalVideoOk,
    };
  }, [
    kit?.script,
    kit?.formatted_script,
    kit?.audio_url,
    kit?.generated_image_url,
    kit?.generated_image_download_url,
    kit?.visual_scenes?.length,
    kit?.seo_extraction,
    kit?.final_video_urls,
    kit?.narration_by_config,
    hasLegacyNarration,
    legacyNarrationUrl,
    legacyAudioLoadFailed,
    sceneImageBatchTaskCount,
    sceneImageBatchMissingCount,
  ]);

  /** Há células de preview preenchidas (paths API, data URL ou vídeo) — permite limpar kit e storage onde aplicável. */
  const hasKitScenePreviewsToClear = useMemo(() => {
    return (kit?.scene_previews ?? []).some(
      (p) =>
        p != null && Boolean((p.download_url ?? p.video_download_url ?? p.image_url ?? '').trim())
    );
  }, [kit?.scene_previews]);

  /** Estratégia efetiva (admin): `local_stock` não exige assets do kit no botão. */
  const [effectiveVideoRenderStrategy, setEffectiveVideoRenderStrategy] = useState<string | null>(
    null
  );
  useEffect(() => {
    if (viralProductionGuide.length === 0) {
      setEffectiveVideoRenderStrategy(null);
      return;
    }
    let cancelled = false;
    getEffectiveVideoRenderStrategy()
      .then((r) => {
        if (!cancelled) setEffectiveVideoRenderStrategy(r.video_render_strategy);
      })
      .catch(() => {
        if (!cancelled) setEffectiveVideoRenderStrategy(null);
      });
    return () => {
      cancelled = true;
    };
  }, [viralProductionGuide.length]);

  const effectiveFinalBrollSource: 'scene_images' | 'meta_scene_videos' = useMemo(() => {
    if (!metaAiKitFeatureEnabled) return 'scene_images';
    return kit?.final_broll_source === 'meta_scene_videos' ? 'meta_scene_videos' : 'scene_images';
  }, [metaAiKitFeatureEnabled, kit?.final_broll_source]);

  /** Híbrido stock+imagem: sempre imagens nas cenas pares (Meta B-roll não suportado neste modo). */
  const effectiveBrollForFinalVideo: 'scene_images' | 'meta_scene_videos' = useMemo(() => {
    if (effectiveVideoRenderStrategy === 'local_stock_hybrid') return 'scene_images';
    return effectiveFinalBrollSource;
  }, [effectiveVideoRenderStrategy, effectiveFinalBrollSource]);

  /** Linhas com prompt B-Roll têm imagem (URL ou path) alinhada ao índice do guia. */
  const allSceneImagesReadyForFinalVideo = useMemo(() => {
    const rows = viralProductionGuide;
    let need = 0;
    for (let idx = 0; idx < rows.length; idx++) {
      if (!rows[idx]?.suggestedVisual?.trim()) continue;
      need += 1;
      const p = kit?.scene_previews?.[idx];
      const src = (p?.download_url ?? p?.image_url ?? '').trim();
      if (!src) return false;
    }
    return need > 0;
  }, [viralProductionGuide, kit?.scene_previews]);

  const allSceneMetaVideosReadyForFinalVideo = useMemo(() => {
    const rows = viralProductionGuide;
    let need = 0;
    for (let idx = 0; idx < rows.length; idx++) {
      if (!rows[idx]?.suggestedVisual?.trim()) continue;
      need += 1;
      const vd = kit?.scene_previews?.[idx]?.video_download_url?.trim();
      if (!vd) return false;
    }
    return need > 0;
  }, [viralProductionGuide, kit?.scene_previews]);

  const canEnableFinalVideoButton = useMemo(() => {
    if (viralProductionGuide.length === 0) return false;
    if (effectiveVideoRenderStrategy == null) return false;
    if (effectiveVideoRenderStrategy === 'local_stock') return true;
    if (effectiveVideoRenderStrategy === 'local_stock_hybrid') {
      const rows = viralProductionGuide;
      const bad = rows.findIndex(
        (row) => !(row.stockVideoQuery?.trim() || row.suggestedVisual?.trim())
      );
      if (bad >= 0) return false;
      for (let idx = 0; idx < rows.length; idx++) {
        if ((idx + 1) % 2 === 1) continue;
        const p = kit?.scene_previews?.[idx];
        const src = (p?.download_url ?? p?.image_url ?? '').trim();
        if (!src) return false;
      }
      return true;
    }
    if (effectiveBrollForFinalVideo === 'meta_scene_videos') {
      return allSceneMetaVideosReadyForFinalVideo;
    }
    return allSceneImagesReadyForFinalVideo;
  }, [
    viralProductionGuide,
    effectiveVideoRenderStrategy,
    effectiveBrollForFinalVideo,
    kit?.scene_previews,
    allSceneMetaVideosReadyForFinalVideo,
    allSceneImagesReadyForFinalVideo,
  ]);

  const handleGenerateAllSceneImages = useCallback(async () => {
    if (!kit || batchSceneImagesLockRef.current) return;
    const tasks = viralProductionGuide
      .map((row, idx) => ({ prompt: row.suggestedVisual?.trim(), idx }))
      .filter((x): x is { prompt: string; idx: number } => Boolean(x.prompt));
    if (tasks.length === 0) {
      toast.error(
        t('kitViral.batchSceneImagesNoPrompts', 'Nenhuma cena com prompt B-Roll para gerar.')
      );
      return;
    }
    const toRun = tasks.filter(({ idx }) => {
      const p = kit.scene_previews?.[idx];
      return !(p?.download_url ?? p?.image_url ?? '').trim();
    });
    if (toRun.length === 0) {
      toast.info(
        t(
          'kitViral.batchSceneImagesAllExist',
          'Todas as cenas com prompt já têm imagem. Use o botão por linha para regerar.'
        )
      );
      return;
    }
    batchSceneImagesLockRef.current = true;
    setGeneratingAllSceneImages(true);
    let ok = 0;
    let fail = 0;
    try {
      for (const { prompt, idx } of toRun) {
        try {
          await runGenerateSceneImage(prompt, idx);
          ok += 1;
        } catch {
          fail += 1;
        }
      }
      const total = toRun.length;
      if (fail === 0) {
        toast.success(
          `${t('kitViral.batchSceneImagesSuccessLabel', 'Imagens geradas')}: ${ok}/${total}.`
        );
      } else if (ok === 0) {
        toast.error(t('kitViral.batchSceneImagesErrorAll', 'Falha ao gerar as imagens das cenas.'));
      } else {
        toast.warning(
          `${t('kitViral.batchSceneImagesPartialLabel', 'Resumo')}: ${ok}/${total} ${t('kitViral.batchSceneImagesOk', 'ok')}, ${fail} ${t('kitViral.batchSceneImagesFailed', 'falharam')}.`
        );
      }
    } finally {
      batchSceneImagesLockRef.current = false;
      setGeneratingAllSceneImages(false);
    }
  }, [kit, viralProductionGuide, runGenerateSceneImage, t, thumbnailModelTier]);

  const handleDeleteAllKitSceneAssets = useCallback(async () => {
    if (!kit) return;
    const confirmed = window.confirm(
      t(
        'kitViral.deleteAllScenesConfirm',
        'Apagar todas as pré-visualizações de cena e os ficheiros no servidor (R2/disco), quando existirem? Esta ação não pode ser desfeita.'
      )
    );
    if (!confirmed) return;
    const previews = kit.scene_previews ?? [];
    const imageIds = new Set<string>();
    const videoIds = new Set<string>();
    const base = getApiBaseUrl();
    previews.forEach((p, idx) => {
      if (p?.download_url?.startsWith('/')) {
        invalidateImageCache(`scene-preview:${idx}:${base}${p.download_url}`);
        invalidateImageCache(`${base}${p.download_url}`);
      }
      if (p?.video_download_url?.startsWith('/')) {
        invalidateImageCache(`scene-video:${idx}:${base}${p.video_download_url}`);
      }
      const iid = metaAiSourceImageIdFromPreviewUrl(p?.download_url);
      if (iid) imageIds.add(iid);
      const vid = storageVideoIdFromPreviewUrl(p?.video_download_url);
      if (vid) videoIds.add(vid);
    });

    const clearLocalKit = () => {
      setKit((prev) => {
        if (!prev) return prev;
        const updated: KitViralPayload = {
          ...prev,
          scene_previews: [],
          updated_at: new Date().toISOString(),
        };
        persistKitToPlan(updated, planContext, contentPlanIdRef);
        return updated;
      });
    };

    if (imageIds.size === 0 && videoIds.size === 0) {
      Object.values(scenePreviewBlobUrlsRef.current).forEach((u) => {
        try {
          if (u?.startsWith('blob:')) URL.revokeObjectURL(u);
        } catch {
          /* ignore */
        }
      });
      Object.values(sceneVideoBlobUrlsRef.current).forEach((u) => {
        try {
          if (u?.startsWith('blob:')) URL.revokeObjectURL(u);
        } catch {
          /* ignore */
        }
      });
      scenePreviewBlobUrlsRef.current = {};
      sceneImagePathByIdxRef.current = {};
      sceneVideoBlobUrlsRef.current = {};
      sceneVideoPathByIdxRef.current = {};
      setScenePreviewBlobUrls({});
      setSceneVideoBlobUrls({});
      clearLocalKit();
      toast.info(
        t(
          'kitViral.deleteAllScenesLocalOnly',
          'Pré-visualizações de cena removidas do kit (sem ficheiros no storage).'
        )
      );
      return;
    }

    setDeletingAllSceneAssets(true);
    try {
      const r = await deleteKitViralSceneAssets({
        image_ids: [...imageIds],
        video_ids: [...videoIds],
      });
      Object.values(scenePreviewBlobUrlsRef.current).forEach((u) => {
        try {
          if (u?.startsWith('blob:')) URL.revokeObjectURL(u);
        } catch {
          /* ignore */
        }
      });
      Object.values(sceneVideoBlobUrlsRef.current).forEach((u) => {
        try {
          if (u?.startsWith('blob:')) URL.revokeObjectURL(u);
        } catch {
          /* ignore */
        }
      });
      scenePreviewBlobUrlsRef.current = {};
      sceneImagePathByIdxRef.current = {};
      sceneVideoBlobUrlsRef.current = {};
      sceneVideoPathByIdxRef.current = {};
      setScenePreviewBlobUrls({});
      setSceneVideoBlobUrls({});
      clearLocalKit();
      toast.success(
        t(
          'kitViral.deleteAllScenesSuccess',
          'Removidos {{img}} imagem(ns) e {{vid}} vídeo(s) no servidor. As cenas foram limpas.'
        )
          .replace('{{img}}', String(r.deleted_images))
          .replace('{{vid}}', String(r.deleted_videos))
      );
    } catch (e) {
      toast.error(
        e instanceof Error
          ? e.message
          : t('kitViral.deleteAllScenesError', 'Falha ao apagar cenas no servidor.')
      );
    } finally {
      setDeletingAllSceneAssets(false);
    }
  }, [kit, planContext, t]);

  /** Cenas para PDF/API: sempre espelham as linhas do guia na UI (evita desvio para `visual_scenes` cru). */
  const scenesForExport = useMemo((): VisualSceneItem[] => {
    return viralProductionGuide.map((row) => ({
      timestamp_estimated: formatTimeLabelCompact(row.timeLabel),
      audio_segment: row.narrationText,
      scene_description_pt: row.sceneDescriptionPt || '',
      scene_prompt_en: row.suggestedVisual?.trim() || '—',
      stock_video_query: row.stockVideoQuery || '',
      video_prompt_en: row.videoPromptEn || '',
    }));
  }, [viralProductionGuide]);

  /** Paleta do nicho para identidade visual (legendas / borda da thumb). */

  const handleExportPdf = async () => {
    const scriptForPdf =
      viralProductionGuide.length > 0
        ? viralProductionGuide.map((r) => r.narrationText).join('\n\n').trim()
        : guideNarrationText.trim();
    if (!scriptForPdf) {
      toast.error(t('kitViral.exportPdfErrorNoData', 'Roteiro vazio. Gere o roteiro primeiro.'));
      return;
    }
    setExportingPdf(true);
    try {
      const thumbnailConceptForPdf =
        kit?.thumbnail_concept?.trim() ||
        kit?.generated_prompt_used?.trim() ||
        thumbPrompt.trim() ||
        '';
      const blob = await exportProductionGuide({
        script: scriptForPdf,
        scenes: scenesForExport,
        thumbnail_concept: thumbnailConceptForPdf,
        thumbnail_text: currentOverlayText ?? kit?.thumbnail_text ?? '',
        dark_mode: false,
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `guia-viral-producao-${Date.now()}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
      toast.success(t('kitViral.exportPdfSuccess', 'PDF baixado!'));
    } catch (e) {
      toast.error(
        e instanceof Error ? e.message : t('kitViral.exportPdfError', 'Falha ao gerar PDF.')
      );
    } finally {
      setExportingPdf(false);
    }
  };

  const handleGenerateFinalVideo = async () => {
    if (!kit) return;
    const guide = viralProductionGuide;
    if (guide.length === 0) {
      toast.error(
        t(
          'kitViral.finalVideoNoGuide',
          'Guia de produção vazio. Gere o roteiro e as cenas primeiro.'
        )
      );
      return;
    }

    let videoStrategy = '';
    try {
      const strat = await getEffectiveVideoRenderStrategy();
      videoStrategy = strat.video_render_strategy;
    } catch {
      toast.error(
        t(
          'kitViral.finalVideoStrategyError',
          'Não foi possível confirmar a estratégia de vídeo. Tente de novo.'
        )
      );
      return;
    }

    const isPureLocalStock = videoStrategy === 'local_stock';
    const isHybrid = videoStrategy === 'local_stock_hybrid';
    const isStockStyle = isPureLocalStock || isHybrid;

    const brollMode =
      videoStrategy === 'local_stock_hybrid' ? 'scene_images' : effectiveFinalBrollSource;

    if (!isStockStyle) {
      if (brollMode === 'meta_scene_videos') {
        if (!allSceneMetaVideosReadyForFinalVideo) {
          toast.error(
            t(
              'kitViral.finalVideoNeedAllSceneVideos',
              'Gere todos os vídeos das cenas (Meta) antes do vídeo final.'
            )
          );
          return;
        }
      } else if (!allSceneImagesReadyForFinalVideo) {
        toast.error(
          t(
            'kitViral.finalVideoNeedAllSceneImages',
            'Gere todas as imagens das cenas antes de renderizar o vídeo final.'
          )
        );
        return;
      }
    }

    if (isPureLocalStock || isHybrid) {
      const bad = guide.findIndex(
        (row) => !(row.stockVideoQuery?.trim() || row.suggestedVisual?.trim())
      );
      if (bad >= 0) {
        toast.error(
          t(
            'kitViral.finalVideoNoStockQuery',
            'Na estratégia com clipes stock, cada linha do guia precisa de busca stock (EN) ou prompt de imagem para o B-roll.'
          )
        );
        return;
      }
    }

    if (isHybrid) {
      for (let hi = 0; hi < guide.length; hi++) {
        if ((hi + 1) % 2 === 1) continue;
        const p = kit.scene_previews?.[hi];
        const src = (p?.download_url ?? p?.image_url ?? '').trim();
        if (!src) {
          toast.error(
            t(
              'kitViral.finalVideoHybridNeedEvenImages',
              'Na estratégia híbrida, gere imagens para todas as cenas pares (2.º, 4.º, …) antes do vídeo final.'
            )
          );
          return;
        }
      }
    }

    setGeneratingFinalVideo(true);
    setFinalVideoProgress({
      progress: 0,
      current_step: t('kitViral.finalVideoStepQueued', 'Enfileirado'),
    });
    // Limpa links antigos para não mostrar "Baixar vídeo 1" do vídeo anterior durante o novo render
    setKit((prev) => ({ ...prev, final_video_urls: [] }));
    setFinalVideoProgress({
      progress: 1,
      current_step: t(
        'kitViral.finalVideoQueue',
        'Seu vídeo de até 20 minutos está sendo processado na nossa fazenda de renderização. Você receberá um e-mail assim que estiver pronto.'
      ),
    });
    let usedStitchPipeline = false;
    try {
      const downloadUrl = currentNarrationUrl ?? kit.audio_download_url;
      const narration_path =
        downloadUrl?.replace(/^.*\/api\/audio\/download\//, '').trim() || undefined;

      // local_stock: worker usa só clipes stock. local_stock_hybrid: cenas ímpares stock, pares imagem do kit.
      // local / outros: uma imagem ou vídeo por linha do guia (índice alinhado a scene_previews).
      const metaUrlsAligned =
        !isStockStyle && brollMode === 'meta_scene_videos'
          ? alignScenePreviewUrls(
              guide.map((_, i) => kit.scene_previews?.[i]?.video_download_url?.trim() ?? '')
            )
          : [];
      const imageUrlsAligned =
        isHybrid || (!isStockStyle && brollMode !== 'meta_scene_videos')
          ? alignScenePreviewUrls(
              guide.map((_, i) =>
                (
                  kit.scene_previews?.[i]?.download_url ??
                  kit.scene_previews?.[i]?.image_url ??
                  ''
                ).trim()
              )
            )
          : [];

      if (!isStockStyle) {
        if (!narration_path) {
          toast.error(
            t(
              'kitViral.finalVideoNeedNarrationFile',
              'Gere e guarde a narração antes de renderizar o vídeo final.'
            )
          );
          return;
        }
        const stitchRows: GuideRowForStitch[] = guide.map((row, i) => {
          const visualUrl =
            brollMode === 'meta_scene_videos'
              ? (metaUrlsAligned[i] ?? '').trim()
              : (imageUrlsAligned[i] ?? '').trim();
          return {
            timeLabel: row.timeLabel,
            visualUrl,
            narrationText: row.narrationText,
          };
        });

        let payload;
        try {
          payload = guideRowsToKitStitchBeats(stitchRows, {
            narrationUrl: narration_path,
            style: stitchSubtitleStyle,
            bgmKey: stitchBgmKey,
            totalNarrationDurationSec: narrationProbeDurationSec ?? undefined,
          });
        } catch (mapErr) {
          toast.error(
            mapErr instanceof Error
              ? mapErr.message
              : t('kitViral.stitchPayloadError', 'Erro ao montar o pedido de renderização.')
          );
          return;
        }

        if (!payload) {
          toast.error(
            t(
              'kitViral.finalVideoNoGuide',
              'Guia de produção vazio. Gere o roteiro e as cenas primeiro.'
            )
          );
          return;
        }

        const projectIdStitch =
          planContext?.type === 'launch'
            ? `launch_${planContext.launchId}_d${planContext.dayNumber}_v${planContext.videoIndex}`
            : undefined;

        const start = await enqueueRenderStitch({
          ...payload,
          project_id: projectIdStitch,
          resolution: '1080x1920',
        });
        usedStitchPipeline = true;
        setRenderStitchTaskId(start.task_id);
        return;
      }

      const scenes = isPureLocalStock
        ? guide.map((row) => {
            const q = row.stockVideoQuery?.trim() || row.suggestedVisual?.trim() || '';
            return {
              b_roll_prompt: q,
              elements: [
                {
                  type: 'image' as const,
                  src: 'stock-broll-placeholder',
                  position: 'center-center' as const,
                  duration: parseDurationFromTimeLabel(row.timeLabel),
                  zoom: 1.7,
                },
              ],
            };
          })
        : isHybrid
          ? guide.map((row, i) => {
              const duration = parseDurationFromTimeLabel(row.timeLabel);
              const q = row.stockVideoQuery?.trim() || row.suggestedVisual?.trim() || '';
              if ((i + 1) % 2 === 1) {
                return {
                  b_roll_prompt: q,
                  elements: [
                    {
                      type: 'image' as const,
                      src: 'stock-broll-placeholder',
                      position: 'center-center' as const,
                      duration,
                      zoom: 1.7,
                    },
                  ],
                };
              }
              const src = imageUrlsAligned[i] ?? '';
              return {
                ...(q ? { b_roll_prompt: q } : {}),
                elements: [
                  {
                    type: 'image' as const,
                    src,
                    position: 'center-center' as const,
                    duration,
                    zoom: 1.7,
                  },
                ],
              };
            })
          : guide.map((row, i) => {
              const duration = parseDurationFromTimeLabel(row.timeLabel);
              const bRoll = row.stockVideoQuery?.trim();
              if (brollMode === 'meta_scene_videos') {
                const vd = metaUrlsAligned[i] ?? '';
                return {
                  ...(bRoll ? { b_roll_prompt: bRoll } : {}),
                  elements: [
                    {
                      type: 'video' as const,
                      src: vd,
                      position: 'center-center' as const,
                      duration,
                      zoom: 1.7,
                    },
                  ],
                };
              }
              const src = imageUrlsAligned[i] ?? '';
              return {
                ...(bRoll ? { b_roll_prompt: bRoll } : {}),
                elements: [
                  {
                    type: 'image' as const,
                    src,
                    position: 'center-center' as const,
                    duration,
                    zoom: 1.7,
                  },
                ],
              };
            });
      const config = [{ resolution: 'full-hd' as const, scenes }];
      const projectId =
        planContext?.type === 'launch'
          ? `launch_${planContext.launchId}_d${planContext.dayNumber}_v${planContext.videoIndex}`
          : undefined;

      const subtitles_paragraphs = getSubtitlesParagraphs(pickSubtitlesScriptForVideo(kit));

      const start = await generateFinalVideoFromJson({
        config,
        project_id: projectId,
        narration_path,
        subtitles_paragraphs: subtitles_paragraphs.length ? subtitles_paragraphs : undefined,
      });

      let attempts = 0;
      const maxAttempts = 4800; // ~120 min @ 1.5s (worker de vídeo pode levar mais em CPU-only)
      while (attempts < maxAttempts) {
        attempts += 1;
        await new Promise((r) => setTimeout(r, 1500));
        const st: VideoTaskStatusResponse = await getVideoTaskStatus(start.task_id);
        const backendProgress = Math.max(0, Math.min(100, st.progress ?? 0));
        const elapsedProgress = Math.max(
          1,
          Math.min(95, Math.round((attempts / maxAttempts) * 95))
        );
        const uiProgress =
          st.status === 'processing' ? Math.max(backendProgress, elapsedProgress) : backendProgress;
        setFinalVideoProgress({
          progress: uiProgress,
          current_step:
            st.current_step ??
            t(
              'kitViral.finalVideoQueue',
              'Seu vídeo de até 20 minutos está sendo processado na nossa fazenda de renderização. Você receberá um e-mail assim que estiver pronto.'
            ),
        });
        if (st.status === 'completed') {
          const newUrls = Array.isArray(st.output_files) ? [...st.output_files] : [];
          const updatedAt = new Date().toISOString();
          let mergedForPlan: KitViralPayload | null = null;
          setKit((prev) => {
            if (!prev) return prev;
            mergedForPlan = { ...prev, final_video_urls: newUrls, updated_at: updatedAt };
            return mergedForPlan;
          });
          if (mergedForPlan && planContext) {
            await persistKitToPlan(mergedForPlan, planContext, contentPlanIdRef);
          }
          toast.success(t('kitViral.finalVideoReady', 'Vídeo final renderizado!'));
          return;
        }
        if (st.status === 'failed') {
          throw new Error(
            st.error_message ?? t('kitViral.finalVideoFailed', 'Falha ao renderizar vídeo.')
          );
        }
      }
      throw new Error(
        t('kitViral.finalVideoTimeout', 'Tempo excedido ao renderizar vídeo. Tente novamente.')
      );
    } catch (e) {
      toast.error(
        e instanceof Error
          ? e.message
          : t('kitViral.finalVideoFailed', 'Falha ao renderizar vídeo.')
      );
    } finally {
      if (!usedStitchPipeline) {
        setGeneratingFinalVideo(false);
      }
    }
  };

  if (!kit?.script && !kit?.formatted_script) {
    if (loadingFromPlan && (kitContext || draftContext)) {
      return (
        <div
          data-slot="kit-viral-loading"
          className="card-neon flex flex-col items-center justify-center rounded-xl border border-brand/30 bg-surface-raised p-12 text-center"
        >
          <Loader2 className="mb-4 h-10 w-10 animate-spin text-brand" />
          <h2 className="mb-2 text-lg font-semibold text-foreground">
            {t('kitViral.preparingKit', 'Seu kit está sendo preparado')}
          </h2>
          <p className="max-w-md text-sm text-muted-foreground">
            {t('kitViral.preparingKitDesc', 'Aguarde, a página será carregada em instantes.')}
          </p>
        </div>
      );
    }
    return (
      <div
        data-slot="kit-viral-empty"
        className="card-neon flex flex-col items-center justify-center rounded-xl border bg-surface-raised p-12 text-center"
      >
        <div className="mb-4 rounded-full bg-muted p-4">
          <FileText className="h-10 w-10 text-muted-foreground" />
        </div>
        <h2 className="mb-2 text-lg font-semibold text-foreground">
          {t('kitViral.emptyTitle', 'Nenhum kit ainda')}
        </h2>
        <p className="mb-6 max-w-md text-sm text-muted-foreground">
          {t(
            'kitViral.emptyDesc',
            'Gere um roteiro no Gerador de Conteúdo e clique em "Abrir Central do Kit" para ver seu Kit Viral aqui.'
          )}
        </p>
        <Link href="/dashboard/content-generator">
          <Button variant="default" className="gap-2">
            <FileText className="h-4 w-4" />
            {t('kitViral.goToGenerator', 'Ir para Gerador de Conteúdo')}
          </Button>
        </Link>
      </div>
    );
  }

  const scriptForReady = (kit?.script || kit?.formatted_script || '').trim();
  const scriptIdForReady = scriptForReady.length >= 80 ? scriptForReady.slice(0, 400) : '';
  const hasOptions = Boolean(
    kit?.short_thumb_options?.length || kit?.extracted_thumb_options?.length
  );
  const scriptChangedForReady =
    scriptIdForReady && kit?.extracted_from_script_id !== scriptIdForReady;
  const alreadyFailedForThisScript =
    scriptIdForReady && kit?.extraction_failed_for_script_id === scriptIdForReady;
  const needsExtraction =
    scriptForReady.length >= 80 &&
    (!hasOptions || scriptChangedForReady) &&
    !alreadyFailedForThisScript;
  const hasVisualScenes = Boolean(kit?.visual_scenes?.length);
  const visualScriptChanged =
    Boolean(visualScriptFingerprint) &&
    kit?.visual_scenes_from_script_id !== visualScriptFingerprint;
  const visualFailedForScript =
    Boolean(visualScriptFingerprint) &&
    kit?.visual_scenes_failed_for_script_id === visualScriptFingerprint;
  const needsVisualScenes =
    scriptTextForVisualMotor.length >= 50 &&
    (!hasVisualScenes || visualScriptChanged) &&
    !visualFailedForScript;

  /** TubeQuant / Gemini / Meta + modelo específico e proporção — partilhado entre Thumbnail e Cenas e vídeo. */
  const sceneImageProviderPanel = (
    <div className="space-y-2 rounded-lg border border-border bg-muted/20 p-3">
      <p className="text-xs font-medium text-muted-foreground">
        {t('kitViral.thumbModelLabel', 'Modelo de geração')}
      </p>
      <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap">
        {imageProviders?.cloudflare?.enabled !== false && (
          <button
            type="button"
            onClick={() => setThumbnailModelTier('cloudflare')}
            className={`min-w-[140px] flex-1 rounded-lg border px-3 py-2 text-left text-sm transition-colors ${
              thumbnailModelTier === 'cloudflare'
                ? 'border-sky-500 bg-sky-500/10 text-foreground'
                : 'border-border bg-surface hover:bg-muted/50'
            }`}
          >
            <span className="font-medium">{t('kitViral.tubequantAI', 'TubeQuant AI')}</span>
            <p className="mt-1 text-xs text-muted-foreground">
              {t('kitViral.cloudflareStorageDownload', 'Storage + download')}
            </p>
          </button>
        )}
        {imageProviders?.pro?.enabled !== false && (
          <button
            type="button"
            onClick={() => setThumbnailModelTier('pro')}
            disabled={!thumbnailQuota?.pro?.available}
            className={`min-w-[140px] flex-1 rounded-lg border px-3 py-2 text-left text-sm transition-colors ${
              thumbnailModelTier === 'pro'
                ? 'border-amber-500 bg-amber-500/10 text-foreground'
                : thumbnailQuota?.pro?.available
                  ? 'border-border bg-surface hover:bg-muted/50'
                  : 'cursor-not-allowed border-border bg-muted/50 opacity-60'
            }`}
          >
            <span className="font-medium">{t('kitViral.geminiPro', 'Gemini Pro')}</span>
            {thumbnailQuota && (
              <p className="mt-1 text-xs text-muted-foreground">
                {thumbnailQuota.pro.remaining}/{thumbnailQuota.pro.limit}{' '}
                {t('kitViral.quotaToday', 'hoje')}
              </p>
            )}
            {!thumbnailQuota?.pro?.available && (
              <p className="mt-1 text-xs text-amber-600 dark:text-amber-400">
                {t('kitViral.proRequiresPlan', 'Requer plano + API key Gemini')}
              </p>
            )}
          </button>
        )}
        {metaAiKitFeatureEnabled && (
          <button
            type="button"
            onClick={() => setThumbnailModelTier('meta_ai')}
            disabled={!metaAiKitAvailable}
            className={`min-w-[140px] flex-1 rounded-lg border px-3 py-2 text-left text-sm transition-colors ${
              thumbnailModelTier === 'meta_ai'
                ? 'border-violet-500 bg-violet-500/10 text-foreground'
                : metaAiKitAvailable
                  ? 'border-border bg-surface hover:bg-muted/50'
                  : 'cursor-not-allowed border-border bg-muted/50 opacity-60'
            }`}
          >
            <span className="font-medium">{t('kitViral.metaAiThumb', 'Meta AI')}</span>
            <p className="mt-1 text-xs text-muted-foreground">
              {t('kitViral.metaAiThumbHint', 'Thumbnail na fila Playwright + texto (PIL)')}
            </p>
            {!metaAiKitAvailable && (
              <p className="mt-1 text-xs text-amber-600 dark:text-amber-400">
                {t(
                  'kitViral.metaAiThumbRequiresWorker',
                  'Requer worker meta_ai e sessão (Admin / make meta-ai-login)'
                )}
              </p>
            )}
          </button>
        )}
      </div>
      <div className="mt-2 flex flex-col gap-4 border-t border-border pt-2 sm:flex-row sm:flex-wrap">
        {thumbnailModelTier !== 'meta_ai' ? (
          <div className="flex min-w-0 flex-col gap-1">
            <span className="text-xs text-muted-foreground">
              {t('kitViral.sceneImageModel', 'Modelo (thumb + cenas):')}
            </span>
            <Select value={effectiveSceneModel} onValueChange={setSceneImageModel}>
              <SelectTrigger className="h-8 w-full min-w-0 rounded-md border-border bg-surface text-xs sm:w-[220px]">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {sceneModelsByTier.map((m) => (
                  <SelectItem key={m.id} value={m.id} className="text-xs">
                    {m.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        ) : null}
        <div className="flex min-w-0 flex-col gap-1">
          <span className="text-xs text-muted-foreground">
            {t('kitViral.aspectRatio', 'Proporção:')}
          </span>
          <Select
            value={sceneImageAspectRatio}
            onValueChange={(v) => setSceneImageAspectRatio(v as '16:9' | '9:16' | '1:1')}
          >
            <SelectTrigger className="h-8 w-full min-w-0 rounded-md border-border bg-surface text-xs sm:w-[140px]">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {ASPECT_RATIO_IDS.map((id) => (
                <SelectItem key={id} value={id} className="text-xs">
                  {id === '16:9'
                    ? thumbnailModelTier === 'meta_ai'
                      ? t('kitViral.aspectRatio169Image', '16:9 (horizontal)')
                      : t('kitViral.aspectRatio169', '16:9 (vídeo)')
                    : id === '9:16'
                      ? t('kitViral.aspectRatio916', '9:16 (Shorts)')
                      : t('kitViral.aspectRatio11', '1:1 (quadrado)')}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>
    </div>
  );

  return (
    <div data-slot="kit-viral-dashboard" className="space-y-6">
      {/* Header de Sucesso */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="min-w-0 flex-1">
          <h1 className="text-xl font-bold text-foreground sm:text-2xl">
            🚀 {t('kitViral.headerTitle', 'Seu Kit Viral está Pronto!')}
          </h1>
          {(kitHeaderVideoTitle || kitHeaderChannelName) && (
            <div className="mt-1.5 min-w-0 space-y-1">
              {kitHeaderChannelName ? (
                <p
                  className="truncate text-sm text-muted-foreground"
                  title={kitHeaderChannelName}
                >
                  <span className="font-medium text-foreground/80">
                    {t('kitViral.headerChannelLabel', 'Canal')}
                  </span>
                  {': '}
                  {kitHeaderChannelName}
                </p>
              ) : null}
              {kitHeaderVideoTitle ? (
                <p
                  className="truncate text-base font-semibold leading-snug text-foreground sm:text-lg"
                  title={kitHeaderVideoTitle}
                >
                  {kitHeaderVideoTitle}
                </p>
              ) : null}
            </div>
          )}
          <div className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1.5">
            <Link
              href="/dashboard/content-generator"
              className="inline-flex items-center gap-1.5 text-sm font-medium text-brand hover:underline"
            >
              {t('kitViral.newVariation', 'Gerar nova variação')}
            </Link>
            {kitContext && (
              <>
                <Link
                  href={`/dashboard/my-launch?launch_id=${kitContext.launchId}`}
                  className="inline-flex items-center gap-1.5 text-sm font-medium text-brand hover:underline"
                >
                  ← {t('kitViral.backToLaunch', 'Voltar ao Meu Lançamento')}
                </Link>
                <span
                  className="inline-flex items-center rounded-full border border-border bg-surface-raised px-3 py-1 text-xs font-medium text-foreground"
                  title={t('kitViral.kitFromLaunch', 'Kit deste vídeo do Meu Lançamento')}
                >
                  {t('kitViral.kitVideoLabel', 'Kit')}: {t('kitViral.dayShort', 'Dia')}{' '}
                  {kitContext.dayNumber} ·{' '}
                  {kitContext.videoIndex === 1
                    ? t('kitViral.video1Short', '1º vídeo')
                    : kitContext.videoIndex === 2
                      ? t('kitViral.video2Short', '2º vídeo')
                      : t('kitViral.video3Short', '3º vídeo')}
                </span>
              </>
            )}
            {draftContext && (
              <Link
                href="/dashboard/content-generator"
                className="inline-flex items-center gap-1.5 text-sm font-medium text-brand hover:underline"
              >
                ← {t('kitViral.backToGenerator', 'Voltar ao Gerador')}
              </Link>
            )}
            {kit.niche && (
              <span className="inline-flex items-center rounded-full bg-brand/15 px-3 py-1 text-xs font-medium text-brand">
                {kit.niche}
                {kit.subniche ? ` | ${kit.subniche}` : ''}
              </span>
            )}
            <span className="inline-flex items-center rounded-full bg-muted px-3 py-1 text-xs font-medium text-muted-foreground">
              {getCountryBadge(kit.language)}
            </span>
          </div>
        </div>
      </div>

      <Tabs defaultValue="script" className="space-y-6">
        <TabsList className="flex h-auto w-full justify-start gap-1 overflow-x-auto rounded-xl border border-border/70 bg-muted/30 p-1.5">
          <TabsTrigger
            value="script"
            disabled={kitTabDisabled('script')}
            title={kitTabDisabled('script') ? kitLockedTabTitle : undefined}
            className="shrink-0 gap-1.5 rounded-lg px-3 py-2 text-xs"
          >
            <FileText className="h-3.5 w-3.5" />
            {t('kitViral.tabScript', 'Roteiro')}
          </TabsTrigger>
          <TabsTrigger
            value="thumbnail"
            disabled={kitTabDisabled('thumbnail')}
            title={kitTabDisabled('thumbnail') ? kitLockedTabTitle : undefined}
            className="shrink-0 gap-1.5 rounded-lg px-3 py-2 text-xs"
          >
            <ImageIcon className="h-3.5 w-3.5" />
            {t('kitViral.tabThumbnail', 'Thumbnail')}
          </TabsTrigger>
          <TabsTrigger
            value="audio"
            disabled={kitTabDisabled('audio')}
            title={kitTabDisabled('audio') ? kitLockedTabTitle : undefined}
            className="shrink-0 gap-1.5 rounded-lg px-3 py-2 text-xs"
          >
            <Mic className="h-3.5 w-3.5" />
            {t('kitViral.tabAudio', 'Áudio')}
          </TabsTrigger>
          <TabsTrigger
            value="production"
            disabled={kitTabDisabled('production')}
            title={kitTabDisabled('production') ? kitLockedTabTitle : undefined}
            className="shrink-0 gap-1.5 rounded-lg px-3 py-2 text-xs"
          >
            <Film className="h-3.5 w-3.5" />
            {t('kitViral.tabProduction', 'Cenas e vídeo')}
          </TabsTrigger>
          <TabsTrigger
            value="seo"
            disabled={kitTabDisabled('seo')}
            title={kitTabDisabled('seo') ? kitLockedTabTitle : undefined}
            className="shrink-0 gap-1.5 rounded-lg px-3 py-2 text-xs"
          >
            <Lightbulb className="h-3.5 w-3.5" />
            {t('kitViral.tabSeo', 'SEO')}
          </TabsTrigger>
          <TabsTrigger
            value="checklist"
            disabled={kitTabDisabled('checklist')}
            title={kitTabDisabled('checklist') ? kitLockedTabTitle : undefined}
            className="shrink-0 gap-1.5 rounded-lg px-3 py-2 text-xs"
          >
            <CheckCircle2 className="h-3.5 w-3.5" />
            {t('kitViral.tabChecklist', 'Checklist')}
          </TabsTrigger>
        </TabsList>

        <TabsContent value="script" className="mt-0">
          <div className="flex min-h-[520px] min-w-0 flex-col">
            <Card className="flex min-h-0 flex-1 flex-col overflow-hidden h-full">
              <CardHeader className="shrink-0 border-b border-border pb-4">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="min-w-0 space-y-0.5">
                    <CardTitle className="flex items-center gap-2 text-base font-semibold tracking-tight">
                      <FileText className="h-5 w-5 shrink-0 text-brand" aria-hidden />
                      {t('kitViral.scriptSection', 'Roteiro')}
                    </CardTitle>
                    <p className="text-xs leading-relaxed text-muted-foreground">
                      {t(
                        'kitViral.scriptSectionSubtitle',
                        'Consulte e copie o roteiro deste vídeo para as etapas de produção.'
                      )}
                    </p>
                  </div>
                  <Button
                    variant="outline"
                    size="sm"
                    className="h-8 shrink-0 gap-1 text-xs sm:self-start"
                    onClick={() => copyToClipboard(scriptDisplay, 'script')}
                  >
                    <Copy className="h-3 w-3" />
                    {copied === 'script'
                      ? t('common.copied', 'Copiado!')
                      : t('kitViral.copyScript', 'Copiar roteiro')}
                  </Button>
                </div>
              </CardHeader>
              <CardContent className="flex min-h-0 flex-1 flex-col overflow-hidden space-y-4 pt-4">
                {/* Roteiro: altura fixa para scroll; scroll sempre visível quando há overflow */}
                <pre
                  className="min-h-0 flex-1 shrink overflow-x-auto overflow-y-scroll whitespace-pre-wrap rounded-lg bg-muted p-3 text-xs text-foreground"
                  style={{ minHeight: 0 }}
                >
                  {scriptDisplay}
                </pre>
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        <TabsContent value="thumbnail" className="mt-0">
          <div className="flex min-w-0 flex-col gap-4">
          <Card>
            <CardHeader className="border-b border-border pb-4">
              <div className="min-w-0 space-y-0.5">
                <CardTitle className="flex items-center gap-2 text-base font-semibold tracking-tight">
                  <ImageIcon className="h-5 w-5 shrink-0 text-brand" aria-hidden />
                  {t('kitViral.thumbSection', 'Estratégia de Thumbnail')}
                </CardTitle>
                <p className="text-xs leading-relaxed text-muted-foreground">
                  {t(
                    'kitViral.thumbSectionSubtitle',
                    'Defina o motor de imagem, gere a capa e variações com inteligência artificial.'
                  )}
                </p>
              </div>
            </CardHeader>
            <CardContent className="space-y-4 pt-4">
              {/* Motor de geração: TubeQuant / Gemini / Meta; cenas e thumbnail partilham estado (ver também Cenas e vídeo). */}
              {sceneImageProviderPanel}
              {/* Ideias de thumbnail (Thumbnail Prompt Engine): gera N variações para o usuário escolher. */}
              <div className="space-y-2 rounded-lg border border-border bg-muted/10 p-3">
                <p className="text-xs font-medium text-muted-foreground">
                  {t('kitViral.thumbIdeasLabel', 'Ideias de thumbnail')}
                </p>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleLoadThumbnailIdeas}
                  disabled={
                    loadingThumbnailIdeas || !(kit?.topic?.trim() || (kit?.script ?? '').trim())
                  }
                >
                  {loadingThumbnailIdeas ? (
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  ) : (
                    <Lightbulb className="mr-2 h-4 w-4" />
                  )}
                  {loadingThumbnailIdeas
                    ? t('kitViral.loadingIdeas', 'Gerando ideias…')
                    : t('kitViral.generateThumbIdeas', 'Gerar ideias de thumb')}
                </Button>
                {thumbnailIdeas && thumbnailIdeas.length > 0 && (
                  <div className="mt-3 grid grid-cols-1 gap-1.5">
                    {thumbnailIdeas.map((item, idx) => (
                      <div
                        key={idx}
                        className="flex flex-col gap-1.5 rounded border border-border bg-surface p-2 text-left"
                      >
                        <div className="grid grid-cols-1 gap-x-3 gap-y-1 sm:grid-cols-2">
                          <div className="min-w-0">
                            <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">
                              {t('kitViral.visualHook', 'Visual')}
                            </p>
                            <p className="line-clamp-1 text-xs">{item.visual_hook}</p>
                          </div>
                          <div className="min-w-0">
                            <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">
                              {t('kitViral.overlay', 'Overlay')}
                            </p>
                            <p className="line-clamp-1 text-xs font-medium">{item.text_overlay}</p>
                          </div>
                        </div>
                        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
                          {item.thumbnail_type != null && item.thumbnail_type !== '' && (
                            <span className="text-muted-foreground">
                              {t('kitViral.thumbType', 'Type')}:{' '}
                              <span className="text-foreground">
                                {item.thumbnail_type.charAt(0).toUpperCase() +
                                  item.thumbnail_type.slice(1)}
                              </span>
                            </span>
                          )}
                          {item.emotion != null && item.emotion !== '' && (
                            <span className="text-muted-foreground">
                              {t('kitViral.emotion', 'Emotion')}:{' '}
                              <span className="text-foreground">{item.emotion}</span>
                            </span>
                          )}
                          {item.ctr_score != null && (
                            <span className="flex items-center gap-1.5">
                              <span className="text-muted-foreground">
                                {t('kitViral.ctrPotential', 'CTR')}:
                              </span>
                              <Progress
                                value={(item.ctr_score / 10) * 100}
                                max={100}
                                className="h-1.5 w-12"
                              />
                              <span className="tabular-nums">{item.ctr_score}</span>
                            </span>
                          )}
                        </div>
                        <div className="flex flex-wrap gap-1.5 pt-0.5">
                          <Button
                            type="button"
                            variant="ghost"
                            size="sm"
                            className="h-6 text-xs"
                            onClick={() => setThumbnailPreviewPrompt(item.image_prompt)}
                          >
                            {t('kitViral.previewPrompt', 'Preview Prompt')} →
                          </Button>
                          <Button
                            type="button"
                            variant="secondary"
                            size="sm"
                            className="h-6 text-xs"
                            onClick={() => handleUseThumbnailIdea(item)}
                          >
                            {t('kitViral.useThisIdea', 'Usar esta')}
                          </Button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
              {/* Overlay e Prompt: acima da geração da thumb */}
              {currentOverlayText && (
                <div className="min-w-0 space-y-1">
                  <p className="wrap-break-word text-center text-lg font-bold uppercase tracking-wide text-foreground sm:text-2xl">
                    {currentOverlayText}
                  </p>
                  <p className="text-center text-xs text-muted-foreground">
                    {t('kitViral.overlayLabel', 'Texto para overlay')}
                  </p>
                </div>
              )}
              <div className="flex flex-wrap gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  className="gap-1 text-xs"
                  onClick={() => copyToClipboard(thumbPromptToCopy, 'thumb')}
                >
                  <Copy className="h-3 w-3" />
                  {copied === 'thumb'
                    ? t('common.copied', 'Copiado!')
                    : t('kitViral.copyThumbPrompt', 'Prompt da thumb')}
                </Button>
                {canStrategicPivot && (
                  <Button
                    type="button"
                    size="sm"
                    className="gap-2 bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-bold"
                    onClick={() => setPivotModalOpen(true)}
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                    {t('kitViral.refineStrategy', 'Refinar Estratégia')}
                  </Button>
                )}
              </div>
              <ThumbnailCard
                imageUrl={
                  kit?.generated_image_url?.startsWith('data:')
                    ? kit.generated_image_url
                    : lastPivotDataUrlRef.current &&
                        (kit?.generated_image_download_url ===
                          lastPivotDataUrlRef.current.pathUrl ||
                          kit?.generated_image_url === lastPivotDataUrlRef.current.pathUrl)
                      ? lastPivotDataUrlRef.current.dataUrl
                      : (kit?.generated_image_url ??
                        (kit?.generated_image_download_url?.startsWith('/')
                          ? kit.generated_image_download_url
                          : undefined))
                }
                downloadUrl={
                  kit?.generated_image_download_url ??
                  (kit?.generated_image_url?.startsWith('/') ? kit.generated_image_url : undefined)
                }
                isGenerating={generatingThumbnail}
                onRegenerate={() => handleGenerateThumbnail()}
                modelLabel={
                  kit?.thumbnail_model_used ||
                  (thumbnailModelTier === 'meta_ai'
                    ? 'Meta AI'
                    : thumbnailModelTier === 'cloudflare'
                      ? 'Tubequant AI'
                      : thumbnailModelTier === 'pro'
                        ? 'Nano Banana Pro'
                        : 'Imagen 4')
                }
                isLoading={!kit}
                onDownload={() => {}}
                onLoadError={handlePreviewLoadError}
              />
              {kit?.thumbnail_audit &&
                (kit.generated_image_url || kit.generated_image_download_url) && (
                  <div className="rounded-lg border border-border bg-muted/20 p-4 space-y-3">
                    <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground flex items-center gap-1">
                      <Gauge className="h-3.5 w-3.5" />
                      {t('kitViral.autoScore', 'Auto-Score')}
                    </p>
                    <div className="flex flex-col items-center">
                      <AutoScoreGauge value={kit.thumbnail_audit.technical_score} />
                      <AutoScoreStatusBadge score={kit.thumbnail_audit.technical_score} t={t} />
                      {kit.thumbnail_audit.technical_score >= 80 && (
                        <p className="mt-1.5 inline-flex items-center gap-1.5 rounded-full bg-emerald-500/15 px-2.5 py-1 text-xs font-medium text-emerald-700 dark:text-emerald-400">
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          {t('kitViral.ctrValidatedByAI', 'CTR Validado por IA')}:{' '}
                          {kit.thumbnail_audit.technical_score}/100
                        </p>
                      )}
                    </div>
                    <div className="flex items-center gap-3 flex-wrap justify-center border-t border-border pt-2">
                      <span
                        className={`text-xs font-medium ${kit.thumbnail_audit.readability === 'Good' ? 'text-green-600 dark:text-green-400' : 'text-amber-600 dark:text-amber-400'}`}
                      >
                        {kit.thumbnail_audit.readability === 'Good'
                          ? t('kitViral.readabilityGood', 'Legível')
                          : t('kitViral.readabilityBad', 'Legibilidade baixa')}
                      </span>
                      {kit.thumbnail_audit.contrast_issue && (
                        <span className="text-xs text-amber-600 dark:text-amber-400 flex items-center gap-1">
                          <AlertTriangle className="h-3.5 w-3.5" />
                          {t('kitViral.contrastIssue', 'Contraste')}
                        </span>
                      )}
                    </div>
                    {(kit.thumbnail_audit.strong_points?.trim() ?? '') && (
                      <div className="space-y-1 border-t border-border pt-2">
                        <p className="text-xs font-medium text-muted-foreground">
                          {t('kitViral.strongPoints', 'Pontos fortes')}:
                        </p>
                        <p className="text-xs text-foreground leading-relaxed">
                          {kit.thumbnail_audit.strong_points!.trim()}
                        </p>
                      </div>
                    )}
                    {kit.thumbnail_audit.critique &&
                      kit.thumbnail_audit.critique !== '—' &&
                      kit.thumbnail_audit.critique !== 'OK' && (
                        <p className="text-xs text-muted-foreground border-t border-border pt-2">
                          {kit.thumbnail_audit.critique}
                        </p>
                      )}
                    {kit.thumbnail_audit.fix_suggestion &&
                      kit.thumbnail_audit.fix_suggestion !== '—' && (
                        <p className="text-xs text-muted-foreground italic">
                          {kit.thumbnail_audit.fix_suggestion}
                        </p>
                      )}
                  </div>
                )}
              {kit &&
                (kit.generated_image_url || kit.generated_image_download_url) &&
                !kit.thumbnail_audit &&
                !generatingThumbnail && (
                  <p className="mt-3 text-xs text-muted-foreground leading-relaxed rounded-md border border-dashed border-border/80 bg-muted/10 px-3 py-2">
                    {t(
                      'kitViral.autoScoreHintGroq',
                      'Adicione uma chave Groq (BYOK) em Configurações de LLM para ver a análise automática da thumb (Auto-Score).'
                    )}
                  </p>
                )}
              {generatingThumbnail && thumbnailProgress != null && (
                <div className="mt-2 space-y-1">
                  <Progress value={thumbnailProgress.progress} max={100} className="h-2" />
                  {thumbnailProgress.current_step && (
                    <p className="text-xs text-muted-foreground">
                      {thumbnailProgress.current_step}
                    </p>
                  )}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Galeria de Versões (histórico de thumbnails) */}
          {thumbnailHistory.length > 0 && (
            <div className="w-full max-w-full">
              <Card>
                <CardHeader className="border-b border-border pb-4">
                  <CardTitle className="text-base">
                    {t('kitViral.galleryTitle', 'Galeria de Versões')}
                  </CardTitle>
                  <p className="text-xs text-muted-foreground">
                    {t(
                      'kitViral.galleryDesc',
                      'Compare variações Gemini Pro e TubeQuant AI pelo Simulador de CTR.'
                    )}
                  </p>
                </CardHeader>
                <CardContent className="overflow-hidden pt-4">
                  <div className="grid min-w-0 grid-cols-4 gap-1.5 sm:gap-2">
                    {thumbnailHistory.map((item) => {
                      const src = item.image_url?.startsWith('data:')
                        ? item.image_url
                        : item.image_url?.startsWith('/')
                          ? galleryBlobUrls[String(item.id)]
                          : undefined;
                      const isDeleting = deletingGalleryId === item.id;
                      return (
                        <div
                          key={item.id}
                          className="group relative min-w-0 overflow-hidden rounded-lg border border-border bg-muted/30 transition hover:border-brand/50"
                        >
                          <button
                            type="button"
                            onClick={() => setGalleryPreviewItem(item)}
                            className="block h-full w-full text-left"
                          >
                            {src ? (
                              <img
                                src={src}
                                alt=""
                                className="h-16 w-full object-cover sm:h-20"
                                loading="lazy"
                              />
                            ) : (
                              <div className="h-16 w-full sm:h-20">
                                {item.image_url?.startsWith('/') ? (
                                  <ImageSkeleton className="h-full w-full rounded-none" />
                                ) : (
                                  <div className="flex h-full w-full items-center justify-center bg-muted">
                                    <ImageIcon className="h-8 w-8 text-muted-foreground" />
                                  </div>
                                )}
                              </div>
                            )}
                            <div className="absolute bottom-0 left-0 right-0 bg-linear-to-t from-black/80 to-transparent p-1.5 text-left">
                              <span className="text-[10px] font-medium text-white">
                                {item.model_used}
                                {item.ctr_score != null ? ` · ${item.ctr_score}%` : ''}
                              </span>
                            </div>
                            {item.tier_at_generation === 'pro' && (
                              <span className="absolute right-1 top-1 rounded bg-amber-500/90 px-1.5 py-0.5 text-[10px] font-medium text-white">
                                Gemini Pro
                              </span>
                            )}
                            {item.tier_at_generation === 'cloudflare' && (
                              <span className="absolute right-1 top-1 rounded bg-sky-500/90 px-1.5 py-0.5 text-[10px] font-medium text-white">
                                TubeQuant AI
                              </span>
                            )}
                          </button>
                          <button
                            type="button"
                            aria-label={t('kitViral.deleteFromGallery', 'Excluir da galeria')}
                            onClick={(e) => {
                              e.stopPropagation();
                              if (isDeleting) return;
                              setDeletingGalleryId(item.id);
                              deleteThumbnailFromHistory(item.id)
                                .then(async () => {
                                  const currentId = getPreviewImageId(
                                    kit?.generated_image_download_url || kit?.generated_image_url
                                  );
                                  const deletedId = getPreviewImageId(item.image_url);
                                  const wasCurrentPreview =
                                    currentId != null &&
                                    deletedId != null &&
                                    currentId === deletedId;
                                  const next = thumbnailHistory.filter((i) => i.id !== item.id);
                                  setThumbnailHistory(next);
                                  if (wasCurrentPreview && kit) {
                                    const nextKit: KitViralPayload =
                                      next.length > 0
                                        ? {
                                            ...kit,
                                            generated_image_url: next[0].image_url?.startsWith('/')
                                              ? undefined
                                              : next[0].image_url,
                                            generated_image_download_url:
                                              next[0].image_url?.startsWith('/')
                                                ? next[0].image_url
                                                : undefined,
                                            generated_prompt_used:
                                              next[0].prompt_text ?? kit.generated_prompt_used,
                                            thumbnail_model_used:
                                              next[0].model_used ?? kit.thumbnail_model_used,
                                            thumbnail_audit: undefined,
                                            updated_at: new Date().toISOString(),
                                          }
                                        : {
                                            ...kit,
                                            generated_image_url: undefined,
                                            generated_image_download_url: undefined,
                                            generated_prompt_used: undefined,
                                            thumbnail_model_used: undefined,
                                            thumbnail_audit: undefined,
                                            updated_at: new Date().toISOString(),
                                          };
                                    setKit(nextKit);
                                    await persistKitToPlan(nextKit, planContext, contentPlanIdRef);
                                  }
                                  toast.success(
                                    t('kitViral.deletedFromGallery', 'Removido da galeria.')
                                  );
                                })
                                .catch((err) => {
                                  toast.error(
                                    err instanceof Error
                                      ? err.message
                                      : t(
                                          'kitViral.deleteGalleryError',
                                          'Não foi possível excluir.'
                                        )
                                  );
                                })
                                .finally(() => setDeletingGalleryId(null));
                            }}
                            disabled={isDeleting}
                            className="absolute right-1 top-1 z-10 flex h-6 w-6 items-center justify-center rounded-full bg-destructive/90 text-destructive-foreground opacity-0 transition-opacity hover:bg-destructive group-hover:opacity-100 disabled:opacity-50"
                          >
                            {isDeleting ? (
                              <Loader2 className="h-3.5 w-3.5 animate-spin" />
                            ) : (
                              <X className="h-3.5 w-3.5" />
                            )}
                          </button>
                        </div>
                      );
                    })}
                  </div>
                </CardContent>
              </Card>
            </div>
          )}
          </div>
        </TabsContent>

        <TabsContent value="audio" className="mt-0">
          <div className="flex min-h-[520px] min-w-0 flex-col">
            <Card className="flex min-h-0 flex-1 flex-col overflow-hidden h-full">
              <CardHeader className="shrink-0 border-b border-border pb-4">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="min-w-0 space-y-0.5">
                    <CardTitle className="flex items-center gap-2 text-base font-semibold tracking-tight">
                      <Mic className="h-5 w-5 shrink-0 text-brand" aria-hidden />
                      {t('kitViral.audioSection', 'Áudio (TTS)')}
                    </CardTitle>
                    <p className="text-xs leading-relaxed text-muted-foreground">
                      {t(
                        'kitViral.audioSectionSubtitle',
                        'Gere narrações realistas com inteligência artificial.'
                      )}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      className="h-9 gap-1.5 text-xs"
                      onClick={handleListenSample}
                    >
                      <Play className="h-3.5 w-3.5" aria-hidden />
                      {t('kitViral.listenSample', 'Ouvir amostra')}
                    </Button>
                    <Link
                      href="/dashboard/settings?tab=audio"
                      className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-md border border-border bg-muted/40 text-foreground transition-colors hover:bg-muted"
                      aria-label={t('kitViral.audioSettingsAria', 'Configurações de áudio')}
                    >
                      <Settings className="h-4 w-4" aria-hidden />
                    </Link>
                  </div>
                </div>
              </CardHeader>
              <CardContent className="flex min-h-0 flex-1 flex-col overflow-hidden space-y-4 pt-4">
                {audioConfigs.length >= 1 && (
                  <div className="flex flex-col gap-1.5">
                    <span className="text-[11px] font-medium text-muted-foreground">
                      {t('kitViral.audioConfigAccount', 'Conta / motor')}
                    </span>
                    <Select value={selectedAudioConfigId} onValueChange={setSelectedAudioConfigId}>
                      <SelectTrigger className="h-10 w-full border-border bg-muted/50 text-sm sm:max-w-md">
                        <SelectValue placeholder={t('kitViral.selectAudioConfig', 'Config de áudio')} />
                      </SelectTrigger>
                      <SelectContent>
                        {audioConfigs.map((cfg) => (
                          <SelectItem key={cfg.id} value={cfg.id}>
                            {cfg.display_name || cfg.provider_id}
                            {cfg.is_primary && ` (${t('kitViral.default', 'padrão')})`}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                )}

        {selectedProvider && selectedAudioConfigId && (
          <div className="grid grid-cols-1 gap-3 rounded-xl border border-border bg-muted/40 p-4 text-xs sm:grid-cols-2">
            {selectedProvider.id === 'elevenlabs' && (
              <>
                <div className="flex flex-col gap-1">
                  <span className="text-[11px] font-medium text-foreground/80">
                    {t('kitViral.ttsVoice', 'Voz')}
                  </span>
                  <select
                    value={String(selectedOverrides?.voice_id || '')}
                    onChange={(e) => updateSelectedOverrides({ voice_id: e.target.value })}
                    className="h-9 rounded-lg border border-border bg-muted/50 px-2 text-foreground"
                  >
                    {(selectedProvider.voices || []).map((v) => (
                      <option key={v.id} value={v.id}>
                        {v.name} {v.free ? '✓ free' : ''}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="flex flex-col gap-1">
                  <span className="text-[11px] font-medium text-foreground/80">
                    {t('kitViral.ttsModel', 'Modelo')}
                  </span>
                  <select
                    value={String(selectedOverrides?.model_id || '')}
                    onChange={(e) => updateSelectedOverrides({ model_id: e.target.value })}
                    className="h-9 rounded-lg border border-border bg-muted/50 px-2 text-foreground"
                  >
                    {(selectedProvider.models || []).map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name} {m.free ? '✓ free' : ''}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="flex flex-col gap-1 sm:col-span-2">
                  <span className="text-[11px] font-medium text-foreground/80">
                    {t('kitViral.ttsVoiceIdCustom', 'Voice ID da sua conta (opcional)')}
                  </span>
                  <Input
                    className="h-8 text-xs"
                    placeholder={t(
                      'kitViral.ttsVoiceIdCustomPlaceholder',
                      'Se preencher, substitui a voz da lista acima'
                    )}
                    value={String(selectedOverrides?.custom_voice_id ?? '')}
                    onChange={(e) => updateSelectedOverrides({ custom_voice_id: e.target.value })}
                  />
                </div>
              </>
            )}

            {selectedProvider.id === 'noiz_ai' && (
              <div className="flex flex-col gap-3 sm:col-span-2">
                <div
                  className={
                    noizLangCodesInCatalog.length > 0
                      ? 'flex flex-row flex-nowrap items-end gap-3'
                      : 'flex flex-col gap-3'
                  }
                >
                  {noizLangCodesInCatalog.length > 0 ? (
                    <div className="flex w-[min(11.5rem,36vw)] shrink-0 flex-col gap-1 sm:w-52">
                      <span className="text-[11px] font-medium text-foreground/80">
                        {t('kitViral.noizLanguageFilter', 'Idioma')}
                      </span>
                      <select
                        value={noizLangFilterNorm}
                        onChange={(e) => {
                          const langVal = e.target.value;
                          const all = noizVoicesForConfig;
                          const filtered = !langVal
                            ? all
                            : all.filter(
                                (x) =>
                                  x.language &&
                                  normalizeNoizLang(x.language) === normalizeNoizLang(langVal)
                              );
                          const curVid = selectedOverrides?.voice_id;
                          const nextVid =
                            curVid && filtered.some((x) => x.id === curVid)
                              ? curVid
                              : filtered[0]?.id;
                          updateSelectedOverrides({
                            voice_settings: { noiz_language_filter: langVal },
                            ...(nextVid ? { voice_id: nextVid } : {}),
                          });
                        }}
                        disabled={
                          noizVoicesLoading[selectedAudioConfigId] && !noizVoicesForConfig.length
                        }
                        className="h-9 w-full rounded-lg border border-border bg-muted/50 px-2 text-foreground"
                      >
                        <option value="">
                          {t('kitViral.noizLanguageAll', 'Todos os idiomas')}
                        </option>
                        {noizLangCodesInCatalog.map((code) => (
                          <option key={code} value={code}>
                            {noizLangMenuLabel(code, t)}
                          </option>
                        ))}
                      </select>
                    </div>
                  ) : null}
                  <div
                    className={
                      noizLangCodesInCatalog.length > 0
                        ? 'flex min-w-0 flex-1 flex-col gap-1'
                        : 'flex min-w-0 flex-col gap-1'
                    }
                  >
                    <span className="text-[11px] font-medium text-foreground/80">
                      {t('kitViral.ttsVoice', 'Voz')}
                    </span>
                    {noizVoicesLoading[selectedAudioConfigId] &&
                    !noizVoicesByConfig[selectedAudioConfigId]?.length ? (
                      <p className="text-[11px] text-muted-foreground">
                        {t('kitViral.noizVoicesLoading', 'A carregar vozes da API Noiz.ai…')}
                      </p>
                    ) : null}
                    <select
                      value={noizVoiceSelectValue}
                      onChange={(e) => updateSelectedOverrides({ voice_id: e.target.value })}
                      disabled={
                        (noizVoicesLoading[selectedAudioConfigId] && !noizVoicesForConfig.length) ||
                        !noizVoicesFiltered.length
                      }
                      className="h-9 w-full rounded-lg border border-border bg-muted/50 px-2 text-foreground"
                    >
                      {!noizVoicesFiltered.length ? (
                        <option value="">
                          {t(
                            'kitViral.noizVoicesEmptyFilter',
                            'Nenhuma voz neste idioma. Escolha outro filtro ou "Todos os idiomas".'
                          )}
                        </option>
                      ) : (
                        noizVoicesFiltered.map((v) => (
                          <option key={v.id} value={v.id}>
                            {v.name}
                          </option>
                        ))
                      )}
                    </select>
                  </div>
                </div>
                {!noizVoicesLoading[selectedAudioConfigId] &&
                !noizVoicesByConfig[selectedAudioConfigId]?.length ? (
                  <p className="text-[11px] text-destructive/90">
                    {t(
                      'kitViral.noizVoicesError',
                      'Não foi possível carregar vozes. Verifique a API key na config Noiz.ai.'
                    )}
                  </p>
                ) : null}
                <p className="text-[10px] text-muted-foreground">
                  {t(
                    'kitViral.noizVoicesDocs',
                    'Lista completa: contas Noiz.ai (built-in + vozes clonadas).'
                  )}
                </p>
              </div>
            )}

            {selectedProvider.id === 'aws_polly' && (
              <div className="flex flex-col gap-3 sm:col-span-2">
                <div
                  className={
                    pollyLangCodesInCatalog.length > 0
                      ? 'flex flex-row flex-nowrap items-end gap-3'
                      : 'flex flex-col gap-3'
                  }
                >
                  {pollyLangCodesInCatalog.length > 0 ? (
                    <div className="flex w-[min(11.5rem,36vw)] shrink-0 flex-col gap-1 sm:w-52">
                      <span className="text-[11px] font-medium text-foreground/80">
                        {t('kitViral.pollyLanguageFilter', 'Idioma')}
                      </span>
                      <select
                        value={pollyLangFilterNorm}
                        onChange={(e) => {
                          const langVal = e.target.value;
                          const all = pollyVoicesForConfig;
                          const filtered = !langVal
                            ? all
                            : all.filter((x) => x.language_code === langVal);
                          const curVid = selectedOverrides?.voice_id;
                          const nextVid =
                            curVid && filtered.some((x) => x.id === curVid)
                              ? curVid
                              : filtered[0]?.id;
                          const nextVoice = filtered.find((x) => x.id === nextVid);
                          const nextEng =
                            nextVoice?.supported_engines?.find((e) => e === 'neural') ??
                            nextVoice?.supported_engines?.[0];
                          updateSelectedOverrides({
                            voice_settings: {
                              polly_language_filter: langVal,
                              ...(nextEng ? { engine: nextEng } : {}),
                            },
                            ...(nextVid ? { voice_id: nextVid } : {}),
                          });
                        }}
                        disabled={
                          pollyVoicesLoading[selectedAudioConfigId] && !pollyVoicesForConfig.length
                        }
                        className="h-9 w-full rounded-lg border border-border bg-muted/50 px-2 text-foreground"
                      >
                        <option value="">
                          {t('kitViral.pollyLanguageAll', 'Todos os idiomas')}
                        </option>
                        {pollyLangCodesInCatalog.map((code) => (
                          <option key={code} value={code}>
                            {pollyLanguageOptionLabel(code, pollyVoicesForConfig)}
                          </option>
                        ))}
                      </select>
                    </div>
                  ) : null}
                  <div
                    className={
                      pollyLangCodesInCatalog.length > 0
                        ? 'flex min-w-0 flex-1 flex-col gap-1'
                        : 'flex min-w-0 flex-col gap-1'
                    }
                  >
                    <span className="text-[11px] font-medium text-foreground/80">
                      {t('kitViral.ttsVoice', 'Voz')}
                    </span>
                    {pollyVoicesLoading[selectedAudioConfigId] && !pollyVoicesForConfig.length ? (
                      <p className="text-[11px] text-muted-foreground">
                        {t('kitViral.pollyVoicesLoading', 'A carregar vozes da AWS Polly…')}
                      </p>
                    ) : null}
                    <select
                      value={pollyVoiceSelectValue}
                      onChange={(e) => updateSelectedOverrides({ voice_id: e.target.value })}
                      disabled={
                        (pollyVoicesLoading[selectedAudioConfigId] &&
                          !pollyVoicesForConfig.length) ||
                        !pollyVoicesFiltered.length
                      }
                      className="h-9 w-full rounded-lg border border-border bg-muted/50 px-2 text-foreground"
                    >
                      {!pollyVoicesFiltered.length ? (
                        <option value="">
                          {t(
                            'kitViral.pollyVoicesEmptyFilter',
                            'Nenhuma voz neste idioma. Escolha outro filtro ou «Todos os idiomas».'
                          )}
                        </option>
                      ) : (
                        pollyVoicesFiltered.map((v) => (
                          <option key={v.id} value={v.id}>
                            {v.name}
                          </option>
                        ))
                      )}
                    </select>
                  </div>
                </div>
                <div className="flex flex-col gap-1">
                  <span className="text-[11px] font-medium text-foreground/80">
                    {t('kitViral.ttsEngine', 'Engine')}
                  </span>
                  <select
                    value={String(
                      (selectedOverrides?.voice_settings as Record<string, unknown> | undefined)
                        ?.engine ||
                        pollyEngineSelectOptions[0]?.id ||
                        ''
                    )}
                    onChange={(e) =>
                      updateSelectedOverrides({ voice_settings: { engine: e.target.value } })
                    }
                    disabled={!pollyEngineSelectOptions.length}
                    className="h-9 rounded-lg border border-border bg-muted/50 px-2 text-foreground sm:max-w-md"
                  >
                    {pollyEngineSelectOptions.map((eng) => (
                      <option key={eng.id} value={eng.id}>
                        {eng.name}
                      </option>
                    ))}
                  </select>
                </div>
                {!pollyVoicesLoading[selectedAudioConfigId] && !pollyVoicesForConfig.length ? (
                  <p className="text-[11px] text-destructive/90">
                    {t(
                      'kitViral.pollyVoicesError',
                      'Não foi possível carregar vozes. Verifique as credenciais AWS e a região na config.'
                    )}
                  </p>
                ) : null}
                <p className="text-[10px] text-muted-foreground">
                  {t(
                    'kitViral.pollyVoicesDocs',
                    'Lista completa da região da sua conta (DescribeVoices).'
                  )}
                </p>
              </div>
            )}

            {selectedProvider.id === 'kokoro' && (
              <>
                <div className="flex flex-col gap-1">
                  <span className="text-[11px] font-medium text-foreground/80">
                    {t('kitViral.kokoroLang', 'Idioma (lang_code)')}
                  </span>
                  <select
                    value={String(
                      (selectedOverrides?.voice_settings as Record<string, unknown> | undefined)
                        ?.lang_code || 'p'
                    )}
                    onChange={(e) => {
                      const lang = e.target.value;
                      // Ajusta a voz para combinar com o idioma quando possível.
                      const v =
                        (selectedProvider.voices || []).find((x) => x.lang_hint === lang)?.id ||
                        (selectedProvider.voices || [])[0]?.id ||
                        '';
                      updateSelectedOverrides({ voice_id: v, voice_settings: { lang_code: lang } });
                    }}
                    className="h-9 rounded-lg border border-border bg-muted/50 px-2 text-foreground"
                  >
                    {(selectedProvider.languages || []).map((o) => (
                      <option key={o.id} value={o.id}>
                        {o.name} ({o.id})
                      </option>
                    ))}
                  </select>
                </div>
                <div className="flex flex-col gap-1">
                  <span className="text-[11px] font-medium text-foreground/80">
                    {t('kitViral.ttsVoice', 'Voz')}
                  </span>
                  <select
                    value={String(selectedOverrides?.voice_id || '')}
                    onChange={(e) => updateSelectedOverrides({ voice_id: e.target.value })}
                    className="h-9 rounded-lg border border-border bg-muted/50 px-2 text-foreground"
                  >
                    {(selectedProvider.voices || [])
                      .filter((v) => {
                        const lang = String(
                          (selectedOverrides?.voice_settings as Record<string, unknown> | undefined)
                            ?.lang_code || 'p'
                        )
                          .trim()
                          .toLowerCase()
                          .slice(0, 1);
                        return v.lang_hint == null || v.lang_hint === lang;
                      })
                      .map((v) => (
                        <option key={v.id} value={v.id}>
                          {v.name}
                        </option>
                      ))}
                  </select>
                </div>
                <div className="flex flex-col gap-2 sm:col-span-2">
                  <span className="text-[11px] font-medium text-foreground/80">
                    {t('kitViral.kokoroSpeed', 'Velocidade')}
                  </span>
                  {(() => {
                    const raw = (
                      selectedOverrides?.voice_settings as Record<string, unknown> | undefined
                    )?.speed;
                    const speed = Math.min(2, Math.max(0.5, Number(raw ?? 1) || 1));
                    const setSpeed = (n: number) =>
                      updateSelectedOverrides({
                        voice_settings: { speed: n },
                      });
                    return (
                      <>
                        <div className="flex flex-wrap items-center gap-2">
                          <Button
                            type="button"
                            variant="outline"
                            size="icon"
                            className="h-9 w-9 shrink-0 border-border bg-muted/60"
                            onClick={() =>
                              setSpeed(Math.round(Math.max(0.5, speed - 0.1) * 10) / 10)
                            }
                          >
                            <Minus className="h-3.5 w-3.5" aria-hidden />
                          </Button>
                          <input
                            type="range"
                            min={0.5}
                            max={2}
                            step={0.1}
                            value={speed}
                            onChange={(e) => setSpeed(parseFloat(e.target.value))}
                            className="h-2 min-w-[120px] flex-1 accent-emerald-500"
                          />
                          <Button
                            type="button"
                            variant="outline"
                            size="icon"
                            className="h-9 w-9 shrink-0 border-border bg-muted/60"
                            onClick={() => setSpeed(Math.round(Math.min(2, speed + 0.1) * 10) / 10)}
                          >
                            <Plus className="h-3.5 w-3.5" aria-hidden />
                          </Button>
                          <span className="min-w-11 text-xs font-semibold tabular-nums text-emerald-400/90">
                            {speed.toFixed(1)}x
                          </span>
                        </div>
                        <div className="flex justify-between px-1 text-[10px] text-muted-foreground">
                          <span>0.5x</span>
                          <span>1x</span>
                          <span>1.5x</span>
                          <span>2x</span>
                        </div>
                      </>
                    );
                  })()}
                </div>
              </>
            )}
          </div>
        )}
        {generatingNarration && narrationProgress != null && (
          <div className="mt-2 space-y-1">
            <Progress value={narrationProgress.progress} max={100} className="h-2" />
            {narrationProgress.current_step && (
              <p className="text-xs text-muted-foreground">{narrationProgress.current_step}</p>
            )}
          </div>
        )}
        {narrationPlayerSrc ? (
          <div className="space-y-3 rounded-xl border border-border bg-muted/40 p-4">
            <div className="flex gap-3">
              <div className="min-w-0 flex-1 space-y-2">
                <p className="text-sm font-medium text-foreground">
                  {narrationPlayerIsLegacy
                    ? t(
                        'kitViral.legacyNarrationLabel',
                        'Narração anterior (modelo não identificado)'
                      )
                    : t('kitViral.narrationTrackTitle', 'Narração do vídeo')}
                </p>
                <audio
                  ref={narrationAudioRef}
                  key={narrationPlayerSrc}
                  controls
                  className="h-9 w-full rounded-lg accent-emerald-500"
                  src={narrationPlayerSrc}
                  preload="metadata"
                />
              </div>
            </div>
          </div>
        ) : (currentNarrationUrl && !currentAudioLoadFailed) ||
          (hasLegacyNarration && !legacyAudioLoadFailed) ? (
          <div className="rounded-xl border border-border bg-muted/30 px-4 py-6 text-center">
            <p className="text-xs text-muted-foreground">
              {t('kitViral.loadingAudio', 'Carregando áudio…')}
            </p>
          </div>
        ) : null}
        {narrationStaleForSelected && (
          <p className="flex items-start gap-2 rounded-md border border-amber-500/40 bg-amber-500/10 px-2 py-1.5 text-xs text-amber-800 dark:text-amber-200">
            <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
            {t(
              'kitViral.narrationScriptChanged',
              'O roteiro mudou desde que este áudio foi gerado. Use Regerar para alinhar ao texto atual.'
            )}
          </p>
        )}
        <div className="space-y-2">
          <Button
            className="h-12 w-full gap-2 bg-emerald-600 text-white shadow-md shadow-emerald-900/20 hover:bg-emerald-500"
            onClick={handleGenerateNarration}
            disabled={
              generatingNarration || visualGuideMotorBusy || !narrationText?.trim()
            }
          >
            {generatingNarration ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                {t('kitViral.generating', 'Gerando…')}
              </>
            ) : currentNarrationUrl ? (
              <>
                <RefreshCw className="h-4 w-4" aria-hidden />
                {t('kitViral.regenerateNarration', 'Regerar narração')}
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4" aria-hidden />
                {t('kitViral.generateNarration', 'Gerar narração')}
              </>
            )}
          </Button>
          <p className="px-1 text-center text-[11px] leading-snug text-muted-foreground">
            {t(
              'kitViral.generateNarrationHint',
              'Gera uma nova narração com as configurações atuais.'
            )}
          </p>
          <div className="grid gap-2 sm:grid-cols-2">
            {narrationPlayerSrc ? (
              <Button
                variant="outline"
                className="h-auto flex-col items-stretch gap-1 border-border bg-muted/45 py-3"
                asChild
              >
                <a
                  href={narrationPlayerSrc}
                  download="narracao-tubequant.mp3"
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  <span className="flex items-center justify-center gap-2 text-sm font-medium">
                    <Download className="h-4 w-4" aria-hidden />
                    {t('kitViral.downloadNarration', 'Download Narração')}
                  </span>
                  <span className="text-center text-[10px] text-muted-foreground">
                    {t('kitViral.downloadNarrationMp3Hint', 'Baixar áudio em MP3')}
                  </span>
                </a>
              </Button>
            ) : (
              <Button
                variant="outline"
                disabled
                className="h-auto flex-col gap-1 border-border bg-muted/45 py-3 opacity-60"
              >
                <span className="flex items-center justify-center gap-2 text-sm font-medium">
                  <Download className="h-4 w-4" aria-hidden />
                  {t('kitViral.downloadNarration', 'Download Narração')}
                </span>
                <span className="text-center text-[10px] text-muted-foreground">
                  {t('kitViral.downloadNarrationMp3Hint', 'Baixar áudio em MP3')}
                </span>
              </Button>
            )}
            <Button
              variant="outline"
              className="h-auto flex-col gap-1 border-border bg-muted/45 py-3"
              onClick={() => copyToClipboard(narrationText, 'narration')}
            >
              <span className="flex items-center justify-center gap-2 text-sm font-medium">
                <Copy className="h-4 w-4" aria-hidden />
                {copied === 'narration'
                  ? t('common.copied', 'Copiado!')
                  : t('kitViral.copyNarration', 'Copiar texto')}
              </span>
              <span className="text-center text-[10px] text-muted-foreground">
                {t('kitViral.copyNarrationHint', 'Copiar o texto usado na narração')}
              </span>
            </Button>
          </div>
        </div>
        {savedNarrationSummaries.length > 0 && (
          <div className="rounded-xl border border-border bg-muted/40 p-4">
            <div className="mb-3 flex flex-wrap items-start justify-between gap-2">
              <div>
                <h5 className="flex items-center gap-2 text-sm font-semibold text-foreground">
                  <Clock className="h-4 w-4 text-brand" aria-hidden />
                  {t('kitViral.audioVersionsTitle', 'Versões de áudio')}
                </h5>
                <p className="mt-0.5 text-[11px] text-muted-foreground">
                  {t(
                    'kitViral.audioVersionsSubtitle',
                    'Histórico de narrações geradas para este vídeo.'
                  )}
                </p>
              </div>
              <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] font-medium text-emerald-200">
                {savedNarrationSummaries.length}{' '}
                {savedNarrationSummaries.length === 1
                  ? t('kitViral.audioVersionsSingular', 'versão')
                  : t('kitViral.audioVersionsPlural', 'versões')}
              </span>
            </div>
            <ul className="space-y-2">
              {savedNarrationSummaries.map((s) => {
                const spdRaw = (
                  ttsOverridesByConfig[s.id]?.voice_settings as Record<string, unknown> | undefined
                )?.speed;
                const spd =
                  typeof spdRaw === 'number' && Number.isFinite(spdRaw) ? spdRaw.toFixed(1) : null;
                return (
                  <li key={s.id}>
                    <button
                      type="button"
                      onClick={() => setSelectedAudioConfigId(s.id)}
                      className={`flex w-full items-center justify-between gap-3 rounded-lg border px-3 py-2.5 text-left transition-colors ${
                        s.id === selectedAudioConfigId
                          ? 'border-emerald-500/40 bg-emerald-500/10'
                          : 'border-border bg-muted/40 hover:bg-muted/70'
                      }`}
                    >
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-sm font-medium text-foreground">
                            {t('kitViral.audioVersionRowTitle', 'Narração do vídeo')}
                          </span>
                          {s.id === selectedAudioConfigId ? (
                            <span className="rounded-full bg-emerald-500/25 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-emerald-200">
                              {t('kitViral.audioVersionCurrent', 'Atual')}
                            </span>
                          ) : null}
                        </div>
                        <div className="mt-1 flex flex-wrap gap-x-3 text-[11px] text-muted-foreground">
                          {spd != null ? <span>{spd}x</span> : null}
                          <span className="truncate">{s.label}</span>
                        </div>
                      </div>
                      <Play
                        className="h-4 w-4 shrink-0 text-muted-foreground opacity-60"
                        aria-hidden
                      />
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        )}
        {(!hasLegacyNarration || legacyAudioLoadFailed) && !currentNarrationUrl ? (
          <p className="text-xs text-muted-foreground">
            {t('kitViral.audioHint', 'Configure o áudio em ')}
            <Link href="/dashboard/settings?tab=audio" className="text-brand hover:underline">
              {t('kitViral.audioConfigLink', 'Configurações → Áudio (TTS)')}
            </Link>
            {t('kitViral.audioHintSuffix', ': adicione chaves ElevenLabs, AWS Polly ou Noiz.ai.')}
          </p>
        ) : null}
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        <TabsContent value="production" className="mt-0">
          {/* Guia Viral de Produção: tabela Tempo | Narração | B-Roll | Preview | Ação */}
          {viralProductionGuide.length > 0 ? (
        <Card>
          <CardHeader className="space-y-3 border-b border-border pb-4">
            <div className="min-w-0 space-y-0.5">
                <CardTitle className="flex flex-wrap items-center gap-x-3 gap-y-1.5 text-base font-semibold tracking-tight">
                  <span className="flex items-center gap-2">
                    <Film className="h-5 w-5 shrink-0 text-brand" aria-hidden />
                    {t('kitViral.viralProductionGuideTitle', 'Guia Viral de Produção')}
                  </span>
                  <span
                    className="rounded-full border border-emerald-500/35 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-emerald-800 dark:text-emerald-300"
                    title={t('kitViral.sceneCountBadgeTitle', 'Cenas neste guia')}
                  >
                    {viralProductionGuide.length === 1
                      ? t('kitViral.sceneCountOne', '1 cena')
                      : t('kitViral.sceneCountMany', '{{count}} cenas').replace(
                          '{{count}}',
                          String(viralProductionGuide.length)
                        )}
                  </span>
                </CardTitle>
                <p className="text-xs leading-relaxed text-muted-foreground">
                  {t(
                    'kitViral.productionSectionSubtitle',
                    'Gere guia de cenas, imagens e o vídeo final com inteligência artificial.'
                  )}
                </p>
              </div>
              {narrationVersusGuideMismatch ? (
                <Alert className="mt-3 border-amber-500/35 bg-amber-500/10 text-foreground dark:border-amber-400/40 dark:bg-amber-400/10">
                  <AlertTriangle className="h-4 w-4 shrink-0 text-amber-700 dark:text-amber-300" />
                  <AlertTitle className="text-sm font-medium text-amber-950 dark:text-amber-100">
                    {t('kitViral.guideAudioMismatchTitle', 'Guia visual desalinhado do áudio')}
                  </AlertTitle>
                  <AlertDescription className="text-xs text-amber-950/90 dark:text-amber-50/95">
                    {t(
                      'kitViral.guideAudioMismatchBody',
                      'A narração atual tem {{audio}} de duração; o guia vai até {{guide}}. O áudio é a referência — regenere o guia visual de cenas para alinhar tempos e prompts.'
                    )
                      .replace(
                        '{{guide}}',
                        formatMMSS(Math.round(narrationVersusGuideMismatch.guideSec))
                      )
                      .replace(
                        '{{audio}}',
                        formatMMSS(Math.round(narrationVersusGuideMismatch.audioSec))
                      )}
                  </AlertDescription>
                </Alert>
              ) : null}
              {visualGuideMotorBusy ? (
                <VisualScriptGenerationStatus
                  className="mt-3"
                  stepIndex={visualGuideStageIndex}
                  stepLabels={visualGuideStepLabels}
                  hint={visualGuideStatusHint}
                  microTips={visualGuideMicroTips}
                />
              ) : null}
          </CardHeader>
          <CardContent className="space-y-4 pt-4">
            <div className="flex flex-col gap-4">
              {sceneImageProviderPanel}
              {/* B-roll / legendas / BGM (sem CTA de vídeo — o botão está na linha de ações abaixo) */}
              <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-end sm:gap-3">
                {effectiveVideoRenderStrategy &&
                effectiveVideoRenderStrategy !== 'local_stock' &&
                effectiveVideoRenderStrategy !== 'local_stock_hybrid' &&
                viralProductionGuide.length > 0 ? (
                  <div className="flex w-full min-w-0 flex-col gap-1 sm:w-auto sm:max-w-md sm:flex-1">
                    <span className="text-xs font-medium text-muted-foreground">
                      {t('kitViral.finalBrollSourceLabel', 'B-roll final')}
                    </span>
                    <p className="rounded-md border border-border bg-muted/20 px-3 py-2 text-left text-xs text-muted-foreground">
                      {t('kitViral.finalBrollFromImages', 'Imagens das cenas')}
                    </p>
                  </div>
                ) : null}
                {effectiveVideoRenderStrategy &&
                effectiveVideoRenderStrategy !== 'local_stock' &&
                effectiveVideoRenderStrategy !== 'local_stock_hybrid' &&
                viralProductionGuide.length > 0 ? (
                  <div className="flex w-full flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-end">
                    <div className="flex min-w-[140px] flex-col gap-1 sm:max-w-[200px]">
                      <span className="text-xs font-medium text-muted-foreground">
                        {t('kitViral.stitchSubtitleStyle', 'Estilo da legenda')}
                      </span>
                      <Select
                        value={stitchSubtitleStyle}
                        disabled={generatingFinalVideo}
                        onValueChange={(v) => setStitchSubtitleStyle(v as StitchSubtitleStyle)}
                      >
                        <SelectTrigger className="h-9">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="subtitle">
                            {t('kitViral.styleSubtitle', 'Legível (base)')}
                          </SelectItem>
                          <SelectItem value="viral">
                            {t('kitViral.styleViral', 'Viral (centro)')}
                          </SelectItem>
                          <SelectItem value="impact">
                            {t('kitViral.styleImpact', 'Impacto')}
                          </SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="flex min-w-[140px] flex-col gap-1 sm:max-w-[200px]">
                      <span className="text-xs font-medium text-muted-foreground">
                        {t('kitViral.stitchBgm', 'Trilha (BGM)')}
                      </span>
                      <Select
                        value={stitchBgmKey}
                        disabled={generatingFinalVideo}
                        onValueChange={(v) => setStitchBgmKey(v as StitchBgmChoice)}
                      >
                        <SelectTrigger className="h-9">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="NONE">
                            {t('kitViral.bgmNone', 'Sem trilha')}
                          </SelectItem>
                          <SelectItem value="LOFI_RELAX">Lo-fi relax</SelectItem>
                          <SelectItem value="UPBEAT_DANCE">Upbeat dance</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                  </div>
                ) : null}
              </div>

              {/* Ações secundárias + vídeo final (último, ao lado do PDF em desktop) */}
              <div className="grid grid-cols-1 gap-2 min-[480px]:grid-cols-2 md:flex md:flex-wrap md:items-center md:gap-2">
                <Button
                  variant={kit.visual_scenes?.length ? 'outline' : 'default'}
                  size="sm"
                  className="h-10 w-full justify-center gap-2 md:h-9 md:w-auto"
                  disabled={visualGuideMotorBusy}
                  onClick={handleGenerateVisualScript}
                >
                  {visualGuideMotorBusy ? (
                    <>
                      <Loader2 className="h-4 w-4 shrink-0 animate-spin" />
                      <span className="text-center leading-tight">
                        {t('kitViral.generatingScenes', 'Gerando cenas...')}
                      </span>
                    </>
                  ) : (
                    <>
                      <Film className="h-4 w-4 shrink-0" />
                      <span className="text-center leading-tight">
                        {kit.visual_scenes?.length
                          ? t('kitViral.regenerateSceneGuide', 'Regenerar guia visual')
                          : t('kitViral.generateSceneGuide', 'Gerar guia visual de cenas')}
                      </span>
                    </>
                  )}
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  className="h-10 w-full justify-center gap-2 md:h-9 md:w-auto"
                  disabled={
                    !kit ||
                    sceneImageBatchMissingCount === 0 ||
                    generatingAllSceneImages ||
                    visualGuideMotorBusy ||
                    exportingPdf ||
                    generatingFinalVideo ||
                    generatingSceneImageIndices.size > 0
                  }
                  title={
                    sceneImageBatchMissingCount === 0 && kit && sceneImageBatchTaskCount > 0
                      ? t(
                          'kitViral.batchSceneImagesAllExistTitle',
                          'Todas as imagens já existem. Use «Gerar imagem» na linha para substituir.'
                        )
                      : undefined
                  }
                  onClick={() => void handleGenerateAllSceneImages()}
                >
                  {generatingAllSceneImages ? (
                    <>
                      <Loader2 className="h-4 w-4 shrink-0 animate-spin" />
                      <span className="text-center leading-tight">
                        {t('kitViral.generatingAllSceneImages', 'Gerando imagens das cenas...')}
                      </span>
                    </>
                  ) : (
                    <>
                      <Images className="h-4 w-4 shrink-0" />
                      <span className="text-center leading-tight">
                        {t('kitViral.generateAllSceneImages', 'Gerar todas as imagens')}
                      </span>
                    </>
                  )}
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  className="h-10 w-full justify-center gap-2 border-destructive/35 text-destructive hover:bg-destructive/10 md:h-9 md:w-auto"
                  disabled={
                    !kit ||
                    !hasKitScenePreviewsToClear ||
                    deletingAllSceneAssets ||
                    generatingAllSceneImages ||
                    visualGuideMotorBusy ||
                    exportingPdf ||
                    generatingFinalVideo ||
                    generatingSceneImageIndices.size > 0
                  }
                  onClick={() => void handleDeleteAllKitSceneAssets()}
                >
                  {deletingAllSceneAssets ? (
                    <>
                      <Loader2 className="h-4 w-4 shrink-0 animate-spin" />
                      <span className="text-center leading-tight">
                        {t('kitViral.deletingAllScenes', 'A apagar...')}
                      </span>
                    </>
                  ) : (
                    <>
                      <Trash2 className="h-4 w-4 shrink-0" />
                      <span className="text-center leading-tight">
                        {t('kitViral.deleteAllScenes', 'Apagar todas as cenas')}
                      </span>
                    </>
                  )}
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  className="h-10 w-full justify-center gap-2 md:h-9 md:w-auto"
                  disabled={exportingPdf}
                  onClick={handleExportPdf}
                >
                  {exportingPdf ? (
                    <>
                      <Loader2 className="h-4 w-4 shrink-0 animate-spin" />
                      <span className="text-center leading-tight">
                        {t('kitViral.exportingPdf', 'Gerando PDF...')}
                      </span>
                    </>
                  ) : (
                    <>
                      <Download className="h-4 w-4 shrink-0" />
                      <span className="text-center leading-tight">
                        {t('kitViral.exportPdf', 'Exportar PDF')}
                      </span>
                    </>
                  )}
                </Button>
                <Button
                  variant="default"
                  size="sm"
                  className="h-10 w-full justify-center gap-2 font-semibold shadow-sm md:h-9 md:w-auto md:min-w-44"
                  disabled={
                    generatingFinalVideo || visualGuideMotorBusy || !canEnableFinalVideoButton
                  }
                  title={
                    generatingFinalVideo || canEnableFinalVideoButton
                      ? undefined
                      : effectiveVideoRenderStrategy == null
                        ? t('kitViral.finalVideoStrategyLoading', 'A obter estratégia de vídeo…')
                        : effectiveVideoRenderStrategy === 'local_stock' ||
                            effectiveVideoRenderStrategy === 'local_stock_hybrid'
                          ? undefined
                          : t(
                              'kitViral.finalVideoDisabledNeedImages',
                              'Gere todas as imagens das cenas primeiro.'
                            )
                  }
                  onClick={handleGenerateFinalVideo}
                >
                  {generatingFinalVideo ? (
                    <>
                      <Loader2 className="h-4 w-4 shrink-0 animate-spin" />
                      <span className="text-center leading-tight">
                        {t('kitViral.generatingFinalVideo', 'Renderizando vídeo...')}
                      </span>
                    </>
                  ) : (
                    <>
                      <Film className="h-4 w-4 shrink-0" />
                      <span className="text-center leading-tight">
                        {t('kitViral.generateFinalVideo', 'Gerar Vídeo Final')}
                      </span>
                    </>
                  )}
                </Button>
              </div>
            </div>
            {finalVideoProgress ? (
              <div className="mb-3 rounded-lg border border-border bg-muted/30 p-3">
                <div className="flex items-center justify-between gap-3">
                  <div className="text-sm font-medium text-foreground">
                    {t('kitViral.finalVideoStatus', 'Status do Vídeo Final')}
                  </div>
                  <div className="text-xs text-muted-foreground">
                    {finalVideoProgress.current_step ?? ''}
                  </div>
                </div>
                <div className="mt-2 flex items-center gap-3">
                  <Progress value={finalVideoProgress.progress ?? 0} className="h-2 flex-1" />
                  <div className="w-12 text-right text-xs text-muted-foreground">
                    {Math.round(finalVideoProgress.progress ?? 0)}%
                  </div>
                </div>
                {kit?.final_video_urls?.length ? (
                  <div className="mt-2 flex flex-wrap items-center gap-2">
                    {kit.final_video_urls.map((u, idx) => (
                      <button
                        key={u}
                        type="button"
                        onClick={() =>
                          downloadGeneratedVideo(u).catch((e) =>
                            toast.error(e instanceof Error ? e.message : 'Falha ao baixar')
                          )
                        }
                        className="text-xs text-brand underline hover:no-underline"
                      >
                        {t('kitViral.downloadFinalVideo', 'Baixar vídeo')} {idx + 1}
                      </button>
                    ))}
                  </div>
                ) : null}
              </div>
            ) : null}
            <div className="overflow-x-auto rounded-lg border border-border">
              <table className="w-full min-w-[920px] text-left text-xs sm:min-w-[1000px]">
                <thead>
                  <tr className="border-b border-border bg-muted/50">
                    <th className="w-20 shrink-0 px-0.5 py-1 text-left text-[8px] font-medium leading-[1.15] text-foreground sm:w-20 sm:px-1 sm:text-[9px]">
                      <span className="block min-w-0 whitespace-normal wrap-break-word">
                        {t('kitViral.viralProductionTime', 'Tempo (est.)')}
                      </span>
                    </th>
                    <th className="min-w-[140px] max-w-[min(32vw,18rem)] px-1.5 py-1.5 text-[10px] font-medium leading-tight text-foreground sm:min-w-[180px] sm:px-2 sm:text-[11px]">
                      {t('kitViral.viralProductionNarration', 'Narração (roteiro)')}
                    </th>
                    <th className="min-w-[150px] max-w-[min(40vw,22rem)] px-1.5 py-1.5 text-[10px] font-medium leading-tight text-foreground sm:min-w-[200px] sm:px-2 sm:text-[11px]">
                      {t('kitViral.viralProductionBroll', 'Prompt imagem (EN)')}
                    </th>
                    <th className="min-w-[120px] px-1.5 py-1.5 text-[10px] font-medium leading-tight text-foreground sm:min-w-[160px] sm:px-2 sm:text-[11px]">
                      {t('kitViral.viralProductionVideoPrompt', 'Prompt vídeo IA (EN)')}
                    </th>
                    <th className="min-w-[110px] px-1.5 py-1.5 text-[10px] font-medium leading-tight text-foreground sm:min-w-[150px] sm:px-2 sm:text-[11px]">
                      {t('kitViral.viralProductionStockVideo', 'Busca vídeo stock (EN)')}
                    </th>
                    <th className="w-16 shrink-0 px-1.5 py-1.5 pr-2 text-[10px] font-medium leading-tight text-foreground sm:w-20 sm:pr-2.5 sm:text-[11px]">
                      {t('kitViral.scenePreview', 'Preview')}
                    </th>
                    <th className="w-18 shrink-0 py-1.5 pl-1.5 pr-2.5 text-[10px] font-medium leading-tight text-foreground sm:w-24 sm:pl-2 sm:pr-3 sm:text-[11px]">
                      {t('kitViral.viralProductionAction', 'Ação')}
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {viralProductionGuide.map((row, idx) => (
                    <tr key={idx} className="border-b border-border last:border-0">
                      <td
                        className="w-20 max-w-20 shrink-0 whitespace-nowrap py-1 pl-1 pr-0.5 font-mono text-[9px] leading-tight [font-variant-numeric:tabular-nums] text-muted-foreground sm:pl-1.5 sm:pr-1 sm:text-[10px]"
                        title={formatTimeLabelCompact(row.timeLabel)}
                      >
                        {formatTimeLabelCompact(row.timeLabel)}
                      </td>
                      <td className="max-w-[min(32vw,18rem)] px-2 py-1.5 text-[11px] leading-snug text-foreground sm:text-xs">
                        {row.narrationText}
                      </td>
                      <td className="max-w-[min(40vw,22rem)] px-2 py-1.5 text-[11px] leading-snug text-muted-foreground sm:text-xs">
                        {row.suggestedVisual || '—'}
                      </td>
                      <td className="max-w-[16rem] min-w-[120px] px-2 py-1.5 align-top text-[11px] leading-snug text-muted-foreground sm:max-w-[20rem] sm:text-xs">
                        {row.videoPromptEn?.trim() ? (
                          <p className="whitespace-pre-wrap wrap-break-word text-muted-foreground">
                            {row.videoPromptEn}
                          </p>
                        ) : (
                          '—'
                        )}
                      </td>
                      <td className="max-w-[200px] px-2 py-1.5 text-[11px] leading-snug text-muted-foreground sm:text-xs">
                        {row.stockVideoQuery || '—'}
                      </td>
                      <td className="w-20 px-1.5 py-1.5 pr-2 align-middle sm:w-24 sm:pr-2.5">
                        <div className="flex min-h-14 flex-col items-center justify-center gap-1">
                          {(() => {
                            const p = kit?.scene_previews?.[idx];
                            const src = p?.image_url?.startsWith('data:')
                              ? p.image_url
                              : scenePreviewBlobUrls[idx];
                            const vSrc = sceneVideoBlobUrls[idx];
                            const hasVideoPath = Boolean(p?.video_download_url?.startsWith('/'));
                            /** Fetch do blob do MP4 ainda em curso (cenas antigas com vídeo Meta). */
                            const showVideoPlaceholder = !vSrc && hasVideoPath;
                            if (src) {
                              return (
                                <>
                                  <button
                                    type="button"
                                    onClick={() => setPreviewModalIndex(idx)}
                                    className="h-14 w-full max-w-full rounded border border-border overflow-hidden bg-muted/30 sm:h-16 focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-1 flex items-center justify-center"
                                  >
                                    <img
                                      src={src}
                                      alt=""
                                      className="max-h-full max-w-full w-full object-contain"
                                      loading="lazy"
                                    />
                                  </button>
                                  {vSrc ? (
                                    <video
                                      key={`scene-vid-${idx}-${p?.video_download_url ?? ''}`}
                                      src={vSrc}
                                      className="max-h-16 w-full rounded border border-border object-contain"
                                      controls
                                      playsInline
                                      muted
                                      preload="auto"
                                    />
                                  ) : showVideoPlaceholder ? (
                                    <ImageSkeleton className="h-16 w-full max-h-16 shrink-0 rounded border border-border" />
                                  ) : null}
                                </>
                              );
                            }
                            if (vSrc) {
                              return (
                                <video
                                  key={`scene-vid-only-${idx}-${p?.video_download_url ?? ''}`}
                                  src={vSrc}
                                  className="max-h-20 w-full rounded border border-border object-contain"
                                  controls
                                  playsInline
                                  muted
                                  preload="auto"
                                />
                              );
                            }
                            if (showVideoPlaceholder && !src) {
                              return (
                                <ImageSkeleton className="h-20 w-full rounded border border-border" />
                              );
                            }
                            if (
                              p?.download_url ||
                              p?.video_download_url ||
                              generatingSceneImageIndices.has(idx)
                            ) {
                              return (
                                <ImageSkeleton className="h-14 w-full rounded border border-border sm:h-16" />
                              );
                            }
                            return <span className="text-xs text-muted-foreground">—</span>;
                          })()}
                        </div>
                      </td>
                      <td className="px-2 py-1.5 pl-2 pr-3 align-top sm:pr-4">
                        {(() => {
                          const hasImg = Boolean(row.suggestedVisual?.trim());
                          const hasVid = Boolean(row.videoPromptEn?.trim());
                          if (!hasImg && !hasVid) {
                            return <span className="text-xs text-muted-foreground">—</span>;
                          }
                          return (
                            <div className="flex flex-col items-stretch gap-1 sm:gap-1.5">
                              {hasImg ? (
                                <>
                                  <Button
                                    variant="outline"
                                    size="sm"
                                    className="h-7 min-w-0 gap-1 rounded-md border-border bg-surface px-2 text-[11px] text-foreground antialiased shadow-none hover:bg-muted sm:min-w-22 sm:h-8 sm:text-xs"
                                    disabled={
                                      generatingAllSceneImages ||
                                      generatingSceneImageIndices.has(idx)
                                    }
                                    onClick={() =>
                                      handleGenerateSceneImage(row.suggestedVisual!, idx)
                                    }
                                  >
                                    {generatingSceneImageIndices.has(idx) ? (
                                      <Loader2
                                        className="h-3.5 w-3.5 shrink-0 animate-spin"
                                        aria-hidden
                                      />
                                    ) : (
                                      <ImageIcon className="h-3.5 w-3.5 shrink-0" aria-hidden />
                                    )}
                                    <span className="whitespace-nowrap">
                                      {generatingSceneImageIndices.has(idx)
                                        ? t('kitViral.generating', 'Gerando...')
                                        : thumbnailModelTier === 'meta_ai'
                                          ? t('kitViral.generateImageMeta', 'Imagem (Meta)')
                                          : t('kitViral.generateImage', 'Gerar imagem')}
                                    </span>
                                  </Button>

                                  <Button
                                    variant="outline"
                                    size="sm"
                                    className="h-7 min-w-0 gap-1 rounded-md border-border bg-surface px-2 text-[11px] text-foreground antialiased shadow-none hover:bg-muted sm:min-w-24 sm:h-8 sm:text-xs"
                                    onClick={async () => {
                                      await navigator.clipboard.writeText(row.suggestedVisual!);
                                      setCopiedSceneIndex(idx);
                                      setTimeout(() => setCopiedSceneIndex(null), 2000);
                                    }}
                                  >
                                    <Copy className="h-3.5 w-3.5 shrink-0" aria-hidden />
                                    <span className="whitespace-nowrap">
                                      {copiedSceneIndex === idx
                                        ? t('common.copied', 'Copiado!')
                                        : t('kitViral.copyPrompt', 'Prompt imagem')}
                                    </span>
                                  </Button>
                                </>
                              ) : null}
                              {hasVid ? (
                                <Button
                                  type="button"
                                  variant="outline"
                                  size="sm"
                                  className="h-7 min-w-0 gap-1 rounded-md border-border bg-surface px-2 text-[11px] text-foreground antialiased shadow-none hover:bg-muted sm:h-8 sm:text-xs"
                                  onClick={async () => {
                                    await navigator.clipboard.writeText(row.videoPromptEn);
                                    setCopiedVideoPromptIndex(idx);
                                    setTimeout(() => setCopiedVideoPromptIndex(null), 2000);
                                  }}
                                >
                                  <Copy className="h-3 w-3 shrink-0" aria-hidden />
                                  <span className="whitespace-nowrap">
                                    {copiedVideoPromptIndex === idx
                                      ? t('common.copied', 'Copiado!')
                                      : t('kitViral.copyVideoPrompt', 'Prompt vídeo')}
                                  </span>
                                </Button>
                              ) : null}
                            </div>
                          );
                        })()}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>
          ) : (
            <Card>
              <CardHeader className="border-b border-border pb-4">
                <div className="min-w-0 space-y-0.5">
                  <CardTitle className="flex items-center gap-2 text-base font-semibold tracking-tight">
                    <Film className="h-5 w-5 shrink-0 text-brand" aria-hidden />
                    {t('kitViral.viralProductionGuideTitle', 'Guia Viral de Produção')}
                  </CardTitle>
                  <p className="text-xs leading-relaxed text-muted-foreground">
                    {t(
                      'kitViral.productionSectionSubtitle',
                      'Gere guia de cenas, imagens e o vídeo final com inteligência artificial.'
                    )}
                  </p>
                </div>
              </CardHeader>
              <CardContent className="space-y-4 pt-4">
                {visualGuideMotorBusy ? (
                  <VisualScriptGenerationStatus
                    className="mb-4"
                    stepIndex={visualGuideStageIndex}
                    stepLabels={visualGuideStepLabels}
                    hint={visualGuideStatusHint}
                    microTips={visualGuideMicroTips}
                  />
                ) : null}
                <Button
                  variant="default"
                  size="sm"
                  className="gap-2"
                  disabled={visualGuideMotorBusy}
                  onClick={handleGenerateVisualScript}
                >
                  {visualGuideMotorBusy ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      {t('kitViral.generatingScenes', 'Gerando cenas...')}
                    </>
                  ) : (
                    <>
                      <Film className="h-4 w-4" />
                      {t('kitViral.generateSceneGuide', 'Gerar guia visual de cenas')}
                    </>
                  )}
                </Button>
              </CardContent>
            </Card>
          )}
        </TabsContent>

        <TabsContent value="seo" className="mt-0">
          {/* SEO Extractor Plus - Extração de elementos virais */}
          {scriptDisplay && (
        <Card>
          <CardHeader className="border-b border-border pb-4">
            <div className="min-w-0 space-y-0.5">
              <CardTitle className="flex items-center gap-2 text-base font-semibold tracking-tight">
                <Lightbulb className="h-5 w-5 shrink-0 text-brand" aria-hidden />
                {t('kitViral.seoExtractorTitle', 'SEO Extractor Plus')}
              </CardTitle>
              <p className="text-xs leading-relaxed text-muted-foreground">
                {t(
                  'kitViral.seoExtractorDesc',
                  'Extraia títulos, descrição, tags e hashtags do roteiro com inteligência artificial.'
                )}
              </p>
            </div>
          </CardHeader>
          <CardContent className="pt-4">
            <SeoExtractor
              key={seoExtractorEmbedKey}
              compact={true}
              initialContent={scriptDisplay}
              kitBound={!!planContext}
              persistedSeo={kit?.seo_extraction ?? null}
              videoDurationSeconds={seoEstimatedDurationSeconds}
              onExtractingChange={setSeoExtracting}
              onSeoExtracted={(seoData) => {
                if (seoData.success && planContext) {
                  setKit((prev) => {
                    if (!prev) return prev;
                    const next = { ...prev, seo_extraction: seoData };
                    persistKitToPlan(next, planContext, contentPlanIdRef);
                    return next;
                  });
                }
                toast.success(t('kitViral.seoExtractedSuccess', 'SEO extraído com sucesso!'));
              }}
            />
          </CardContent>
        </Card>
          )}
        </TabsContent>

        <TabsContent value="checklist" className="mt-0">
          {/* Checklist de Postagem */}
          <Card>
        <CardHeader className="border-b border-border pb-4">
          <div className="min-w-0 space-y-0.5">
            <CardTitle className="flex items-center gap-2 text-base font-semibold tracking-tight">
              <CheckCircle2 className="h-5 w-5 shrink-0 text-brand" aria-hidden />
              {t('kitViral.checklistTitle', 'Checklist de Postagem')}
            </CardTitle>
            <p className="text-xs leading-relaxed text-muted-foreground">
              {t('kitViral.checklistSectionSubtitle')}
            </p>
          </div>
        </CardHeader>
        <CardContent className="pt-4">
          <ul className="space-y-3">
            {(
              [
                {
                  key: 'script' as const,
                  label: t('kitViral.checkScript', 'Roteiro gerado e revisado'),
                },
                {
                  key: 'audio' as const,
                  label: t('kitViral.checkAudio', 'Narração gerada (TTS disponível)'),
                },
                {
                  key: 'thumb' as const,
                  label: t('kitViral.checkThumb', 'Thumbnail criada seguindo a estratégia'),
                },
                {
                  key: 'guide' as const,
                  label: t('kitViral.checkGuide', 'Guia visual de cenas gerado'),
                },
                {
                  key: 'scenes' as const,
                  label: t('kitViral.checkScenes', 'Imagens das cenas geradas'),
                },
                {
                  key: 'seo' as const,
                  label: t('kitViral.checkSeo', 'SEO extraído (títulos, tags, descrição)'),
                },
                {
                  key: 'finalVideo' as const,
                  label: t('kitViral.checkFinalVideo', 'Vídeo final renderizado'),
                },
              ] as const
            ).map(({ key, label }) => (
              <li key={key} className="flex items-center gap-3">
                <span
                  className="flex h-5 w-5 shrink-0 items-center justify-center rounded border border-border bg-surface text-muted-foreground"
                  aria-hidden
                >
                  {postingChecklist[key] ? (
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                  ) : (
                    <Square className="h-3 w-3" />
                  )}
                </span>
                <span className="text-sm text-foreground">{label}</span>
              </li>
            ))}
          </ul>
        </CardContent>
          </Card>
        </TabsContent>
      </Tabs>

      {/* Modal Regeneração Estratégica: feedback → Groq sugere novo prompt → nova thumb */}
      <Dialog
        open={pivotModalOpen}
        onOpenChange={(open) =>
          !open && !pivotLoading && (setPivotModalOpen(false), setPivotFeedback(''))
        }
        title={t('kitViral.refineStrategy', 'Refinar Estratégia')}
        description={t(
          'kitViral.pivotModalDesc',
          'Descreva o que quer mudar na thumbnail. A IA analisará a imagem atual e gerará uma nova versão.'
        )}
        showCloseButton={true}
        loading={pivotLoading}
        className="max-w-lg w-full"
      >
        <div className="space-y-4">
          <textarea
            value={pivotFeedback}
            onChange={(e) => setPivotFeedback(e.target.value)}
            placeholder={t(
              'kitViral.pivotPlaceholder',
              'Ex: mais sombrio, menos texto, cores mais fortes, foco no rosto...'
            )}
            className="min-h-[100px] w-full resize-y rounded-lg border border-border bg-background px-3 py-2 text-sm placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring"
            disabled={pivotLoading}
          />
          {pivotLoading && (
            <p className="text-xs text-muted-foreground">
              {t(
                'kitViral.pivotTakesTime',
                'Gerando nova imagem no Cloudflare (pode levar ~1 min, como o Gerar Viral).'
              )}
            </p>
          )}
          <div className="flex justify-end gap-2">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => !pivotLoading && (setPivotModalOpen(false), setPivotFeedback(''))}
              disabled={pivotLoading}
            >
              {t('common.cancel', 'Cancelar')}
            </Button>
            <Button
              size="sm"
              className="gap-2 bg-indigo-600 hover:bg-indigo-500 font-bold"
              onClick={handleStrategicPivot}
              disabled={pivotLoading || !pivotFeedback.trim()}
            >
              {pivotLoading ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <RefreshCw className="h-4 w-4" />
              )}
              {pivotLoading
                ? t('common.loading', 'Gerando...')
                : t('kitViral.pivotSubmit', 'Gerar nova versão')}
            </Button>
          </div>
        </div>
      </Dialog>

      {/* Modal de preview do prompt de thumbnail (ideias de thumb) */}
      <Dialog
        open={thumbnailPreviewPrompt !== null}
        onOpenChange={(open) => !open && setThumbnailPreviewPrompt(null)}
        title={t('kitViral.promptPreview', 'Preview do prompt')}
        showCloseButton={true}
        className="max-w-2xl w-full"
      >
        {thumbnailPreviewPrompt != null && (
          <div className="space-y-3">
            <pre className="whitespace-pre-wrap rounded-lg border border-border bg-muted/20 p-3 text-left text-sm font-mono">
              {thumbnailPreviewPrompt}
            </pre>
            <div className="flex justify-end">
              <Button variant="secondary" size="sm" onClick={() => setThumbnailPreviewPrompt(null)}>
                {t('common.close', 'Fechar')}
              </Button>
            </div>
          </div>
        )}
      </Dialog>

      {/* Modal de preview da galeria (clique na miniatura para abrir) */}
      <Dialog
        open={galleryPreviewItem !== null}
        onOpenChange={(open) => !open && setGalleryPreviewItem(null)}
        title={
          galleryPreviewItem != null
            ? t('kitViral.galleryPreview', 'Preview da thumbnail')
            : undefined
        }
        showCloseButton={true}
        className="max-w-4xl w-full"
      >
        {galleryPreviewItem != null && (
          <div className="space-y-3">
            <div className="flex min-h-[40vh] items-center justify-center rounded-lg border border-border bg-muted/20">
              {galleryPreviewImageUrl || galleryPreviewItem.image_url?.startsWith('data:') ? (
                <img
                  src={galleryPreviewImageUrl || galleryPreviewItem.image_url}
                  alt=""
                  className="max-h-[70vh] w-full max-w-full rounded-lg object-contain"
                  loading="lazy"
                />
              ) : (
                <ImageSkeleton className="min-h-[40vh] w-full max-w-full rounded-lg" />
              )}
            </div>
            <div className="flex justify-end gap-2">
              <Button
                variant="default"
                size="sm"
                className="gap-1.5"
                onClick={() =>
                  galleryPreviewItem && handleUseGalleryItemAsPreview(galleryPreviewItem)
                }
              >
                <ImageIcon className="h-4 w-4" />
                {t('kitViral.useAsPreview', 'Usar no preview')}
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => galleryPreviewItem && handleDownloadGalleryItem(galleryPreviewItem)}
              >
                <Download className="h-4 w-4 mr-1" />
                {t('common.download', 'Baixar')}
              </Button>
              <Button variant="secondary" size="sm" onClick={() => setGalleryPreviewItem(null)}>
                {t('common.close', 'Fechar')}
              </Button>
            </div>
          </div>
        )}
      </Dialog>

      {/* Modal de preview da cena (clique na miniatura para abrir) */}
      <Dialog
        open={previewModalIndex !== null}
        onOpenChange={(open) => !open && setPreviewModalIndex(null)}
        title={
          previewModalIndex != null ? t('kitViral.scenePreview', 'Preview da cena') : undefined
        }
        showCloseButton={true}
        className="max-w-4xl w-full"
      >
        {previewModalIndex != null &&
          (() => {
            const p = kit?.scene_previews?.[previewModalIndex];
            const src = p?.image_url?.startsWith('data:')
              ? p.image_url
              : scenePreviewBlobUrls[previewModalIndex];
            return src ? (
              <div className="space-y-3">
                <div className="flex min-h-[40vh] items-center justify-center rounded-lg border border-border bg-muted/20">
                  <img
                    src={src}
                    alt=""
                    className="max-h-[70vh] w-full max-w-full rounded-lg object-contain"
                    loading="lazy"
                  />
                </div>
                <div className="flex justify-end gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => handleDownloadScenePreview(previewModalIndex)}
                  >
                    <Download className="h-4 w-4 mr-1" />
                    Baixar
                  </Button>
                  <Button variant="secondary" size="sm" onClick={() => setPreviewModalIndex(null)}>
                    Fechar
                  </Button>
                </div>
              </div>
            ) : p?.download_url || p?.image_url ? (
              <div className="space-y-3">
                <ImageSkeleton className="min-h-[40vh] w-full max-w-full rounded-lg" />
                <div className="flex justify-end gap-2">
                  <Button variant="secondary" size="sm" onClick={() => setPreviewModalIndex(null)}>
                    Fechar
                  </Button>
                </div>
              </div>
            ) : null;
          })()}
      </Dialog>
    </div>
  );
}
