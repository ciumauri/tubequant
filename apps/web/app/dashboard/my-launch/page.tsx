'use client';

import { Suspense, type Dispatch, type SetStateAction } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { Link } from '@/components/link';
import { useCallback, useEffect, useState } from 'react';
import { useAuth } from '@/lib/contexts/auth-context';
import { DashboardShell } from '@/components/dashboard/dashboard-shell';
import { LaunchSelector } from '@/components/dashboard/launch-selector';
import {
  getLaunchRoadmap,
  updateLaunchRoadmapTask,
  getChannelConfigChecklist,
  getContentPlanStatus,
  getNicheIntelligence,
  getSubnicheIntelligence,
  getContentPlanById,
  generateContentPlan,
  updatePlanDay,
  generatePlanDayIdeas,
  generatePlanDayScripts,
  RetentionValidationError,
  getScriptEngineOptions,
  resetLaunchState,
  setActiveLaunch,
  createLaunch,
  archiveLaunch,
  updateLaunch,
  getValidationProgress,
  markAlertViewed,
  generateChannelNames,
  generateKeywordSuggestions,
  getOutlierFavorites,
  toggleOutlierFavorite,
  LaunchLimitError,
  type LaunchRoadmapResponse,
  type LaunchRoadmapTask as TaskType,
  type ChannelConfigChecklistItem,
  type ChannelConfigChecklistSubItem,
  type LaunchLimitExceededError,
  type LaunchListItem,
  type OutlierFavoriteItem,
  type ScriptEngineByokOption,
  type ScriptEngineOptionsResponse,
} from '@/lib/api/starter';
import { createLaunchFromChannelUrlLikeDiscovery } from '@/lib/utils/bootstrap-launch-from-channel-model';
import { DAY1_OUTLIER_FAVORITES_REQUIRED } from '@/lib/utils/niche-video-modeling';
import { type ChannelScriptLocale } from '@/lib/channel-languages';
import { useScriptLocaleOptions } from '@/lib/hooks/use-script-locale-options';

/** Frase para overlay: sempre máx. 4 palavras (fonte única Meu Lançamento → Kit Viral). Nunca usar título longo. */
function toShortOverlay(text: string | undefined, maxWords = 4): string {
  if (!text || typeof text !== 'string') return 'WATCH NOW';
  const words = text.trim().toUpperCase().split(/\s+/).filter(Boolean).slice(0, maxWords);
  return words.length ? words.join(' ') : 'WATCH NOW';
}

/** Agrupa chaves BYOK pelo nome do provedor (Google Gemini, Groq, …) para o seletor de roteiro. */
function groupScriptEngineByokOptions(
  configs: ScriptEngineByokOption[]
): { group: string; items: ScriptEngineByokOption[] }[] {
  const m = new Map<string, ScriptEngineByokOption[]>();
  for (const c of configs) {
    const g = (c.display_name || c.provider || 'BYOK').trim() || 'BYOK';
    const arr = m.get(g) ?? [];
    arr.push(c);
    m.set(g, arr);
  }
  return [...m.entries()]
    .sort(([a], [b]) => a.localeCompare(b, 'pt', { sensitivity: 'base' }))
    .map(([group, items]) => ({ group, items }));
}

/** Texto da linha sem repetir o cabeçalho do grupo (ex.: só o modelo ou o nome da chave). */
/** Destaca termos envoltos em `**termo**` na string de tradução (UI mais legível). */
function tWithBoldMarkers(key: string, fallback: string) {
  const s = t(key, fallback);
  const parts = s.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, i) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return (
        <span key={i} className="font-medium text-foreground/85">
          {part.slice(2, -2)}
        </span>
      );
    }
    return part ? <span key={i}>{part}</span> : null;
  });
}

function scriptEngineSelectItemCaption(c: ScriptEngineByokOption): string {
  const dn = (c.display_name || c.provider || '').trim();
  if (dn && c.label.startsWith(dn)) {
    const rest = c.label
      .slice(dn.length)
      .replace(/^\s*[—-]\s*/, '')
      .trim();
    return rest || c.label;
  }
  return c.label;
}

/** Cartão «IA para gerar os roteiros» (BYOK / RunPod plataforma) — ao lado do limite de palavras nas abas de vídeo. */
function RecordingDayScriptEngineCard({
  dayNumber,
  scriptEngineOptions,
  scriptEngineByDay,
  setScriptEngineByDay,
  scriptEngineLoadError,
  className,
}: {
  dayNumber: number;
  scriptEngineOptions: ScriptEngineOptionsResponse | undefined;
  scriptEngineByDay: Record<number, string>;
  setScriptEngineByDay: Dispatch<SetStateAction<Record<number, string>>>;
  scriptEngineLoadError: string | null;
  className?: string;
}) {
  return (
    <div
      className={cn(
        'flex w-full min-w-0 flex-col rounded-xl border border-border/70 bg-card/50 p-3 shadow-sm',
        className
      )}
    >
      <p className="text-sm font-semibold tracking-tight text-foreground">
        {t('dashboard.myLaunch.scriptEngineLabel', 'IA para gerar os roteiros')}
      </p>
      {scriptEngineOptions === undefined ? (
        <div className="flex flex-col items-center justify-center gap-2 py-3 text-xs text-muted-foreground">
          <Loader2 className="size-4 animate-spin shrink-0 opacity-70" />
          {t('dashboard.myLaunch.scriptEngineLoading', 'Carregando opções…')}
        </div>
      ) : (
        <>
          <div className="mt-2 min-h-0 shrink-0">
            <Select
              value={scriptEngineByDay[dayNumber] || '_auto'}
              onValueChange={(v) =>
                setScriptEngineByDay((prev) => ({
                  ...prev,
                  [dayNumber]: v === '_auto' ? '' : v,
                }))
              }
            >
              <SelectTrigger className="h-10 w-full text-xs shadow-sm ring-1 ring-border/50 transition-shadow hover:ring-border/80 data-[state=open]:ring-border">
                <SelectValue
                  placeholder={t('dashboard.myLaunch.scriptEnginePlaceholder', 'Escolha a IA')}
                />
              </SelectTrigger>
              <SelectContent className="max-h-[min(70vh,24rem)]">
                <SelectItem value="_auto">
                  {t('dashboard.myLaunch.scriptEngineAuto', 'Automático (fila BYOK)')}
                </SelectItem>
                {groupScriptEngineByokOptions(scriptEngineOptions.byok_configs).map(
                  ({ group, items }) => (
                    <SelectGroup key={group}>
                      <SelectLabel className="text-[11px] font-semibold text-muted-foreground">
                        {group}
                      </SelectLabel>
                      {items.map((c) => (
                        <SelectItem key={c.id} value={c.id} className="text-xs">
                          {scriptEngineSelectItemCaption(c)}
                        </SelectItem>
                      ))}
                    </SelectGroup>
                  )
                )}
                {scriptEngineOptions.platform_runpod_available ? (
                  <SelectGroup>
                    <SelectLabel className="text-[11px] font-semibold text-muted-foreground">
                      {t('dashboard.myLaunch.scriptEngineRunpodGroup', 'RunPod (plataforma)')}
                    </SelectLabel>
                    <SelectItem value="__platform__" className="text-xs">
                      {t(
                        'dashboard.myLaunch.scriptEnginePlatformRunpod',
                        'Refinaria Qwen+Granite — Pro/Enterprise'
                      )}
                    </SelectItem>
                  </SelectGroup>
                ) : null}
              </SelectContent>
            </Select>
          </div>
          <div className="mt-2 border-t border-border/50 pt-2">
            {scriptEngineLoadError ? (
              <p className="text-[11px] leading-snug text-destructive">
                {t(
                  'dashboard.myLaunch.scriptEngineLoadErrorDetail',
                  'Não foi possível listar as suas chaves BYOK ({{msg}}). Confirme que a API está a correr e atualize a página.'
                ).replace('{{msg}}', scriptEngineLoadError)}
              </p>
            ) : scriptEngineOptions.byok_configs.length === 0 &&
              !scriptEngineOptions.platform_runpod_available ? (
              <p className="text-[11px] leading-snug text-amber-800 dark:text-amber-400/95">
                {t(
                  'dashboard.myLaunch.scriptEngineNoByok',
                  'Nenhuma chave BYOK ativa. Ative as chaves em Configurações (ícone de energia) ou adicione um provedor.'
                )}
              </p>
            ) : (
              <p className="text-[11px] leading-snug text-muted-foreground/95">
                {tWithBoldMarkers(
                  'dashboard.myLaunch.scriptEngineHint',
                  'Vale para «Gerar roteiros do dia» e para cada vídeo. Padrão: ordem das chaves em **Configurações**. **RunPod** da plataforma: **Pro/Enterprise** com chave no **Admin**.'
                )}
              </p>
            )}
          </div>
        </>
      )}
    </div>
  );
}

import {
  HOOK_LABELS,
  SCRIPT_BLOCK_MARKERS,
  SCRIPT_BLOCK_CONFIG,
  isHookStyle,
  parseScriptBlocks,
  scriptForStructuredDisplay,
  type HookStyle,
} from '@/lib/hook-templates';
import { UpgradeModal } from '@/components/dashboard/upgrade-modal';
import { translateNicheName, t } from '@/lib/i18n/translate';
import { splitPicoclawInlineSegments } from '@/lib/parse-picoclaw-script-segments';
import { useLocale } from '@/lib/contexts/locale-context';
import { listChannels, type Channel } from '@/lib/api/channels';
import {
  Check,
  Circle,
  Loader2,
  ExternalLink,
  Lock,
  Video,
  Users,
  ChevronDown,
  ChevronUp,
  Copy,
  X,
  Info,
  Pencil,
  RotateCcw,
  Plus,
} from 'lucide-react';
import { cn } from '@/lib/utils';
import { toast } from '@/lib/utils/toast';
import { Badge } from '@/components/ui/badge';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Dialog } from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectLabel,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';

/** Vídeo do dia (roteiro + dados gerados persistidos no plano). */
interface PlanDayVideo {
  title?: string;
  hook?: string;
  script?: string | string[];
  /** ID do vídeo Outlier usado na modelagem (persistido para regerar sem seleção atual). */
  reference_video_id?: string;
  reference_video_title?: string;
  hook_style?: string;
  modeled?: boolean;
  /** Guia de cenas (persistido após "Gerar guia de cenas"). */
  visual_scenes?: Array<{
    scene_number?: number;
    description?: string;
    duration_seconds?: number;
    [k: string]: unknown;
  }>;
  /** Conceito da thumbnail (persistido após Gerar Prompt / Gerar Thumbnail). */
  thumbnail_concept?: string;
  generated_image_url?: string;
  generated_thumbnail_text?: string;
  generated_prompt_used?: string;
  thumbnail_model_used?: string;
  thumbnail_tier_at_generation?: string;
  /** Avisos do pipeline espelho (ex.: 429 no Groq). */
  mirror_warnings?: string[];
  generation_warnings?: string[];
  [k: string]: unknown;
}

/** Dia do plano (plan_json.days[i]) para exibir no card de execução (Dias 9-18). */
interface PlanDay {
  day: number;
  /** Metadados da última geração modelada de ideias (persistido no plano). */
  modeled?: boolean;
  reference_video_title?: string;
  hook_style?: string;
  /** 3 ideias geradas para este dia (Meu Lançamento). */
  ideas?: Array<{
    title?: string;
    description?: string;
    viral_potential?: number;
    estimated_views?: string;
    difficulty?: string;
  }>;
  /** 3 roteiros (título, hook, script) + dados de kit persistidos. */
  videos?: PlanDayVideo[];
  // Legado (plano antigo com 1 roteiro por dia)
  topic?: string;
  title?: string;
  hook?: string;
  script?: string[];
  cta?: string;
  duration?: string;
  retention_tip?: string;
}

/** Remove HTML e markdown bruto para exibição em texto plano (evita <br>, ** literais). */
function sanitizeDisplayText(text: string | undefined): string {
  if (text == null || typeof text !== 'string') return '';
  return text
    .replace(/<br\s*\/?>/gi, '\n')
    .replace(/\*\*([^*]+)\*\*/g, '$1')
    .replace(/\*([^*]+)\*/g, '$1')
    .trim();
}

/** Banner + batidas com realce após HTTP 422 `RetentionValidationError` (strict_retention). */
function RetentionValidationUx({
  slotKey,
  rawScript,
  error,
  onDismiss,
  onIgnoreContinue,
  busy,
}: {
  slotKey: string;
  rawScript: string;
  error: RetentionValidationError;
  onDismiss: () => void;
  onIgnoreContinue: () => void;
  busy: boolean;
}) {
  const mismatch =
    error.details.error_codes?.includes('ERR_BEAT_COUNT_MISMATCH') ?? false;
  const failed = new Set(error.details.failed_beat_indices ?? []);
  const segs = splitPicoclawInlineSegments(rawScript);
  const failedJoined = (error.details.failed_beat_indices ?? []).join(',');

  useEffect(() => {
    if (mismatch || !failedJoined) return;
    const indices = failedJoined.split(',').map((x) => parseInt(x, 10)).filter((n) => !Number.isNaN(n));
    if (indices.length === 0) return;
    const first = Math.min(...indices);
    const id = `picoclaw-seg-${slotKey}-${first}`;
    const timer = window.setTimeout(() => {
      document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }, 120);
    return () => window.clearTimeout(timer);
  }, [slotKey, mismatch, failedJoined, error]);

  const codes = error.details.error_codes?.length
    ? error.details.error_codes.join(', ')
    : '';

  return (
    <div className="space-y-3">
      <Alert
        variant="destructive"
        className="border-red-500/45 bg-red-50/90 dark:bg-red-950/40 dark:border-red-500/50"
      >
        <AlertTitle className="text-sm font-semibold">
          {t(
            'dashboard.myLaunch.retentionAlertTitle',
            'Roteiro não passou na validação de retenção'
          )}
        </AlertTitle>
        <AlertDescription className="space-y-2 text-sm text-foreground/90">
          <p className="whitespace-pre-wrap">
            {error.details.error_report?.trim() || error.message}
          </p>
          {codes ? (
            <p className="text-xs font-mono text-muted-foreground">{codes}</p>
          ) : null}
        </AlertDescription>
        <div className="mt-3 flex flex-wrap gap-2">
          <Button
            type="button"
            size="sm"
            variant="secondary"
            className="font-medium"
            disabled={busy}
            onClick={onIgnoreContinue}
          >
            {t(
              'dashboard.myLaunch.retentionIgnoreContinue',
              'Ignorar e continuar'
            )}
          </Button>
          <Button type="button" size="sm" variant="ghost" onClick={onDismiss}>
            {t('dashboard.myLaunch.retentionDismissAlert', 'Fechar aviso')}
          </Button>
        </div>
      </Alert>

      {mismatch ? (
        <p className="text-xs leading-relaxed text-muted-foreground">
          {t(
            'dashboard.myLaunch.retentionMismatchHint',
            'O número de batidas não combina com o vídeo de referência; o realce por trecho está desativado. Você pode ignorar e seguir ou ajustar o vídeo no editor.'
          )}
        </p>
      ) : null}

      {!mismatch && segs.length > 0 ? (
        <div className="space-y-2">
          <p className="text-xs font-medium text-muted-foreground">
            {t(
              'dashboard.myLaunch.retentionBeatStripLabel',
              'Trechos com tempo (PicoClaw)'
            )}
          </p>
          {segs.map((seg, idx) => {
            const isFail = failed.has(idx);
            const meta = error.details.segments?.[idx];
            const tw = meta?.target_words;
            const aw = meta?.actual_words;
            const tip =
              tw != null && aw != null
                ? `${aw} / ${tw} ${t('dashboard.myLaunch.retentionWordsTooltip', 'palavras (alvo)')}`
                : undefined;
            return (
              <div
                key={`${slotKey}-seg-${idx}`}
                id={`picoclaw-seg-${slotKey}-${idx}`}
                title={tip}
                className={cn(
                  'rounded-lg border p-2.5 text-xs transition-colors',
                  isFail
                    ? 'border-red-500 bg-red-50 dark:bg-red-950/40 dark:border-red-400/55'
                    : 'border-border/80 bg-muted/15'
                )}
              >
                <span className="font-mono text-[11px] text-muted-foreground">{seg.label}</span>
                <p className="mt-1 whitespace-pre-wrap text-foreground">
                  {sanitizeDisplayText(seg.body)}
                </p>
              </div>
            );
          })}
        </div>
      ) : null}
    </div>
  );
}

const PHASE_TITLE_KEYS: Record<string, string> = {
  choose_niche: 'dashboard.myLaunch.phaseChooseNiche',
  channel_setup: 'dashboard.myLaunch.phaseChannelSetup',
  generating_videos: 'dashboard.myLaunch.phaseGeneratingVideos',
  upload_videos: 'dashboard.myLaunch.phaseUploadVideos',
};

function getTaskTitleKey(task: {
  task_id: string;
  day_number?: number;
  action_type?: string;
}): string {
  if (task.action_type === 'video_execution' && task.day_number != null) {
    return 'dashboard.myLaunch.taskVideoGenTitle';
  }
  const keyMap: Record<string, string> = {
    day_1_niche: 'dashboard.myLaunch.taskDay1NicheTitle',
    day_2_niche: 'dashboard.myLaunch.taskDay2NicheTitle',
    day_3_channel_name: 'dashboard.myLaunch.taskDay3ChannelNameTitle',
    day_4_make_channel: 'dashboard.myLaunch.taskDay4MakeChannelTitle',
    day_5_art_logo: 'dashboard.myLaunch.taskDay5ArtLogoTitle',
    day_6_optimize: 'dashboard.myLaunch.taskDay6OptimizeTitle',
    day_7_keywords: 'dashboard.myLaunch.taskDay7KeywordsTitle',
    day_8_review: 'dashboard.myLaunch.taskDay8ReviewTitle',
    day_19_upload_private: 'dashboard.myLaunch.taskDay19UploadTitle',
    day_20_optimize_videos: 'dashboard.myLaunch.taskDay20OptimizeTitle',
    day_21_schedule: 'dashboard.myLaunch.taskDay21ScheduleTitle',
  };
  return keyMap[task.task_id] ?? '';
}

function getTaskDescKey(task: {
  task_id: string;
  day_number?: number;
  action_type?: string;
}): string {
  if (task.action_type === 'video_execution' && task.day_number != null) {
    return 'dashboard.myLaunch.taskVideoGenDesc';
  }
  const keyMap: Record<string, string> = {
    day_1_niche: 'dashboard.myLaunch.taskDay1NicheDesc',
    day_2_niche: 'dashboard.myLaunch.taskDay2NicheDesc',
    day_3_channel_name: 'dashboard.myLaunch.taskDay3ChannelNameDesc',
    day_4_make_channel: 'dashboard.myLaunch.taskDay4MakeChannelDesc',
    day_5_art_logo: 'dashboard.myLaunch.taskDay5ArtLogoDesc',
    day_6_optimize: 'dashboard.myLaunch.taskDay6OptimizeDesc',
    day_7_keywords: 'dashboard.myLaunch.taskDay7KeywordsDesc',
    day_8_review: 'dashboard.myLaunch.taskDay8ReviewDesc',
    day_19_upload_private: 'dashboard.myLaunch.taskDay19UploadDesc',
    day_20_optimize_videos: 'dashboard.myLaunch.taskDay20OptimizeDesc',
    day_21_schedule: 'dashboard.myLaunch.taskDay21ScheduleDesc',
  };
  return keyMap[task.task_id] ?? '';
}

const NICHES_TO_AVOID = [
  'Compilações',
  'Kids',
  'Meditação',
  'Motivacional Genérico',
  'Compliation',
  'Kids Content',
  'Meditation',
  'Generic Motivation',
];

function Day1ValidationStepper({
  launchId,
  validationProgress,
  onProgressChange,
  onAlertViewed,
  explorerHref,
  keywordHref,
  t,
}: {
  launchId: string;
  validationProgress: {
    alert_viewed: boolean;
    searches_count: number;
    favorites_count: number;
    keyword_favorites_count?: number;
  } | null;
  onProgressChange: () => void;
  onAlertViewed: () => void | Promise<void>;
  explorerHref: string;
  keywordHref: string;
  t: (key: string, fallback: string) => string;
}) {
  const alertViewed = validationProgress?.alert_viewed ?? false;
  const searchesOk = (validationProgress?.keyword_favorites_count ?? 0) >= 3;
  const favoritesOk = (validationProgress?.favorites_count ?? 0) >= DAY1_OUTLIER_FAVORITES_REQUIRED;

  return (
    <div className="mt-4 space-y-4 rounded-lg border border-border bg-muted/20 p-4">
      <h4 className="text-sm font-semibold text-foreground">
        {t('myLaunchExt.day1StepperTitle', 'Validação de Nicho — 3 passos')}
      </h4>
      {/* 1.1 Alerta */}
      <div className="flex items-start gap-3">
        {alertViewed ? (
          <Check className="size-5 shrink-0 text-green-600" />
        ) : (
          <Circle className="size-5 shrink-0 text-muted-foreground" />
        )}
        <div className="min-w-0 flex-1">
          <p className="font-medium text-foreground">
            {t('myLaunchExt.day1Task1Title', '1.1 Guia de Nichos Proibidos')}
          </p>
          <p className="mt-0.5 text-sm text-foreground-subtle">
            {t('myLaunchExt.day1Task1Desc', 'Evite nichos de baixo CPM:')}{' '}
            {NICHES_TO_AVOID.slice(0, 4).join(', ')}...
          </p>
          {!alertViewed && (
            <Button
              type="button"
              size="sm"
              className="mt-2"
              onClick={async () => {
                await onAlertViewed();
              }}
            >
              {t('myLaunchExt.markAlertViewed', 'Li e entendi')}
            </Button>
          )}
        </div>
      </div>
      {/* 1.2 Pesquisa */}
      <div className="flex items-start gap-3">
        {searchesOk ? (
          <Check className="size-5 shrink-0 text-green-600" />
        ) : (
          <Circle className="size-5 shrink-0 text-muted-foreground" />
        )}
        <div className="min-w-0 flex-1">
          <p className="font-medium text-foreground">
            {t('myLaunchExt.day1Task2Title', '1.2 Pesquisa de Keywords')}
          </p>
          <p className="mt-0.5 text-sm text-foreground-subtle">
            {t(
              'myLaunchExt.day1Task2Desc',
              'Favorite pelo menos 3 keywords no Análise de Keywords.'
            )}{' '}
            ({validationProgress?.keyword_favorites_count ?? 0}/3).{' '}
            <button type="button" onClick={onProgressChange} className="text-brand hover:underline">
              {t('myLaunchExt.refreshProgress', 'Atualizar')}
            </button>
          </p>
          <Link href={keywordHref}>
            <Button type="button" size="sm" variant="outline" className="mt-2">
              {t('myLaunchExt.goToExplorer', 'Ir para Explorador')}
            </Button>
          </Link>
        </div>
      </div>
      {/* 1.3 Favoritos */}
      <div className="flex items-start gap-3">
        {favoritesOk ? (
          <Check className="size-5 shrink-0 text-green-600" />
        ) : (
          <Circle className="size-5 shrink-0 text-muted-foreground" />
        )}
        <div className="min-w-0 flex-1">
          <p className="font-medium text-foreground">
            {t('myLaunchExt.day1Task3Title', '1.3 Salvar Outliers')}
          </p>
          <p className="mt-0.5 text-sm text-foreground-subtle">
            {t(
              'myLaunchExt.day1Task3Desc',
              `Favorite pelo menos ${DAY1_OUTLIER_FAVORITES_REQUIRED} vídeos com selo 🔥 OUTLIER.`
            )}{' '}
            (
            {validationProgress?.favorites_count ?? 0}/{DAY1_OUTLIER_FAVORITES_REQUIRED}).{' '}
            <button type="button" onClick={onProgressChange} className="text-brand hover:underline">
              {t('myLaunchExt.refreshProgress', 'Atualizar')}
            </button>
          </p>
          <Link href={explorerHref}>
            <Button type="button" size="sm" variant="outline" className="mt-2">
              {t('myLaunchExt.goToExplorer', 'Ir para Explorador')}
            </Button>
          </Link>
        </div>
      </div>
    </div>
  );
}

function MyLaunchPageContent() {
  const scriptLocaleOptions = useScriptLocaleOptions();
  const { user, isLoading } = useAuth();
  const { locale: appLocale } = useLocale(); // re-render ao trocar idioma + formatação numérica
  const router = useRouter();
  const searchParams = useSearchParams();
  const launchIdFromUrl = searchParams.get('launch_id');
  const [data, setData] = useState<LaunchRoadmapResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [updating, setUpdating] = useState<string | null>(null);
  const [nicheIntelligence, setNicheIntelligence] = useState<{
    rpm_benchmark?: number | null;
    example_channels: Array<{ name?: string; url: string }>;
  } | null>(null);
  const [nicheStatus, setNicheStatus] = useState<{
    selected_niche?: string;
    selected_subniche?: string;
  } | null>(null);
  const [planGenerationPayload, setPlanGenerationPayload] = useState<{
    nicheName: string;
    subnicheId?: number;
  } | null>(null);
  const [isGeneratingPlan, setIsGeneratingPlan] = useState(false);
  const [trackedChannels, setTrackedChannels] = useState<Channel[]>([]);
  const [planDays, setPlanDays] = useState<PlanDay[]>([]);
  const [planDaysLoadFailed, setPlanDaysLoadFailed] = useState(false);
  const [generatingIdeasDay, setGeneratingIdeasDay] = useState<number | null>(null);
  const [generatingScriptsDay, setGeneratingScriptsDay] = useState<number | null>(null);
  const [resettingDay, setResettingDay] = useState<number | null>(null);
  const [isResettingLaunch, setIsResettingLaunch] = useState(false);
  const [createModalOpen, setCreateModalOpen] = useState(false);
  const [newLaunchName, setNewLaunchName] = useState('');
  const [newLaunchChannel, setNewLaunchChannel] = useState('');
  const [newLaunchTargetMarket, setNewLaunchTargetMarket] = useState<'BR' | 'GLOBAL'>('BR');
  const [newScriptLocale, setNewScriptLocale] = useState<ChannelScriptLocale>('pt-BR');
  const [resetConfirmOpen, setResetConfirmOpen] = useState(false);
  const [editModalOpen, setEditModalOpen] = useState(false);
  const [editLaunchName, setEditLaunchName] = useState('');
  const [editTargetMarket, setEditTargetMarket] = useState<'BR' | 'GLOBAL'>('BR');
  const [editScriptLocale, setEditScriptLocale] = useState<ChannelScriptLocale>('pt-BR');
  const [isUpdatingLaunch, setIsUpdatingLaunch] = useState(false);
  /** IDs das tarefas com card expandido (quando concluído, inicia recolhido). */
  const [expandedTasks, setExpandedTasks] = useState<Set<string>>(new Set());
  /** Checklist de configuração do canal (itens com subitens). */
  const [channelConfigChecklist, setChannelConfigChecklist] = useState<
    ChannelConfigChecklistItem[]
  >([]);
  /** Itens do checklist de configuração expandidos (item_id). */
  const [expandedChannelConfigItems, setExpandedChannelConfigItems] = useState<Set<string>>(
    new Set()
  );
  /** Progresso da validação Dia 1 (alert, searches, favorites). */
  const [validationProgress, setValidationProgress] = useState<{
    alert_viewed: boolean;
    searches_count: number;
    favorites_count: number;
    keyword_favorites_count?: number;
  } | null>(null);
  /** Modal de upgrade (limite de slots). */
  const [upgradeModalOpen, setUpgradeModalOpen] = useState(false);
  const [upgradeLimitInfo, setUpgradeLimitInfo] = useState<LaunchLimitExceededError | null>(null);
  /** ID do lançamento sendo arquivado. */
  const [archivingLaunchId, setArchivingLaunchId] = useState<string | null>(null);
  /** Nome do canal definido no Dia 3 — persiste em localStorage por launch. */
  const [channelName, setChannelName] = useState<string>('');
  const [channelNameSuggestions, setChannelNameSuggestions] = useState<string[]>([]);
  const [isGeneratingChannelNames, setIsGeneratingChannelNames] = useState(false);
  /** Modal de seleção de canais para otimização deste lançamento. */
  const [optimizerChannelsModalOpen, setOptimizerChannelsModalOpen] = useState(false);
  /** IDs selecionados no modal (estado local ao editar). */
  const [selectedOptimizerChannelIds, setSelectedOptimizerChannelIds] = useState<string[]>([]);
  const [savingOptimizerChannels, setSavingOptimizerChannels] = useState(false);
  /** Sugestões de palavras-chave (Dia 7) — geradas por IA. */
  const [keywordSuggestions, setKeywordSuggestions] = useState<string[]>([]);
  const [isGeneratingKeywords, setIsGeneratingKeywords] = useState(false);

  // ── Modelagem de conteúdo (dias 9-18) ───────────────────────────────────
  /** Lista de vídeos Outlier favoritados do launch atual. */
  const [outlierFavorites, setOutlierFavorites] = useState<OutlierFavoriteItem[]>([]);
  /** Mapa dayNumber → videoId selecionado como referência de modelagem. */
  const [selectedOutlierRef, setSelectedOutlierRef] = useState<Record<number, string>>({});
  /** Mapa dayNumber → estilo de gancho selecionado. */
  const [selectedHookStyle, setSelectedHookStyle] = useState<Record<number, HookStyle>>({});
  /** Dia → `_auto` | uuid BYOK | `__platform__` (RunPod plataforma). */
  const [scriptEngineByDay, setScriptEngineByDay] = useState<Record<number, string>>({});
  const [scriptEngineOptions, setScriptEngineOptions] = useState<
    ScriptEngineOptionsResponse | undefined
  >(undefined);
  /** Erro ao carregar opções de IA (não confundir com «sem BYOK»). */
  const [scriptEngineLoadError, setScriptEngineLoadError] = useState<string | null>(null);
  /** Por slot `day-v{N}`: último erro HTTP 422 de validação de retenção (strict_retention). */
  const [retentionValidationBySlot, setRetentionValidationBySlot] = useState<
    Record<string, RetentionValidationError>
  >({});
  /** Aba ativa no bloco “Dia X de 10” (ideias vs vídeo). Limite + IA de roteiro só nas abas de vídeo. */
  const [recordingDayTab, setRecordingDayTab] = useState<Record<number, string>>({});
  const toggleTaskExpanded = (taskId: string) => {
    setExpandedTasks((prev) => {
      const next = new Set(prev);
      if (next.has(taskId)) next.delete(taskId);
      else next.add(taskId);
      return next;
    });
  };

  const refreshPlanDays = async () => {
    if (!data?.content_plan_id) return;
    try {
      const res = await getContentPlanById(data.content_plan_id);
      const plan =
        (res as { plan?: { plan_json?: string | object } }).plan ??
        (res as { plan_json?: string | object });
      const raw = plan?.plan_json;
      const parsed: { days?: PlanDay[] } =
        typeof raw === 'string'
          ? (JSON.parse(raw || '{}') as { days?: PlanDay[] })
          : typeof raw === 'object' && raw != null
            ? (raw as { days?: PlanDay[] })
            : {};
      setPlanDays(parsed.days ?? []);
    } catch {
      setPlanDays([]);
    }
  };

  useEffect(() => {
    if (!isLoading && !user) {
      router.replace('/login');
    }
  }, [user, isLoading, router]);

  const refreshRoadmap = useCallback(() => {
    if (!user) return;
    setLoading(true);
    getLaunchRoadmap()
      .then(setData)
      .catch(() => toast.error(t('myLaunchExt.loadRoadmapError', 'Erro ao carregar roadmap')))
      .finally(() => setLoading(false));
  }, [user]);

  useEffect(() => {
    if (!user) return;
    if (launchIdFromUrl) {
      setActiveLaunch(launchIdFromUrl)
        .then(() => refreshRoadmap())
        .catch(() => refreshRoadmap());
    } else {
      refreshRoadmap();
    }
  }, [user, launchIdFromUrl, refreshRoadmap]);

  useEffect(() => {
    if (!user) return;
    setScriptEngineLoadError(null);
    setScriptEngineOptions(undefined);
    getScriptEngineOptions()
      .then((opts) => {
        setScriptEngineOptions(opts);
        setScriptEngineLoadError(null);
      })
      .catch((err: unknown) => {
        setScriptEngineOptions({ byok_configs: [], platform_runpod_available: false });
        setScriptEngineLoadError(
          err instanceof Error ? err.message : 'Falha ao carregar as opções de IA.'
        );
      });
  }, [user]);

  const launchId = data?.launch_id ?? launchIdFromUrl;

  // Carrega última consulta à IA do localStorage (evita novo gasto de tokens ao dar refresh)
  useEffect(() => {
    if (!launchId) return;
    const savedName = localStorage.getItem(`channelName_${launchId}`);
    if (savedName !== null) setChannelName(savedName);
    const savedSuggestions = localStorage.getItem(`channelNameSuggestions_${launchId}`);
    if (savedSuggestions) {
      try {
        setChannelNameSuggestions(JSON.parse(savedSuggestions));
      } catch {
        /* ignore */
      }
    }
    const savedKeywords = localStorage.getItem(`keywordSuggestions_${launchId}`);
    if (savedKeywords) {
      try {
        setKeywordSuggestions(JSON.parse(savedKeywords));
      } catch {
        /* ignore */
      }
    }
  }, [launchId]);

  // Carrega favoritos Outlier + restaura seleções de modelagem do localStorage (só mantém refs que ainda estão nos favoritos)
  useEffect(() => {
    if (!launchId) return;
    getOutlierFavorites(launchId)
      .then((favorites) => {
        const list = favorites ?? [];
        setOutlierFavorites(list);
        const favIds = new Set(list.map((f) => f.video_id));
        try {
          const savedRefs = localStorage.getItem(`outlierRefs_${launchId}`);
          const savedHooks = localStorage.getItem(`hookStyles_${launchId}`);
          let mergedRefs: Record<number, string> = {};
          if (savedRefs) {
            const parsed = JSON.parse(savedRefs) as Record<string, string>;
            const sanitized: Record<number, string> = {};
            for (const [dayStr, videoId] of Object.entries(parsed)) {
              if (favIds.has(videoId)) sanitized[Number(dayStr)] = videoId;
            }
            mergedRefs = sanitized;
            setSelectedOutlierRef(sanitized);
            if (Object.keys(sanitized).length !== Object.keys(parsed).length) {
              localStorage.setItem(`outlierRefs_${launchId}`, JSON.stringify(sanitized));
            }
          }
          if (savedHooks) {
            try {
              const parsedHooks = JSON.parse(savedHooks) as Record<string, unknown>;
              const sanitizedHooks: Record<number, HookStyle> = {};
              for (const [dayStr, style] of Object.entries(parsedHooks)) {
                const d = Number(dayStr);
                const vid = mergedRefs[d];
                if (!vid || !favIds.has(vid) || !isHookStyle(style)) continue;
                sanitizedHooks[d] = style;
              }
              setSelectedHookStyle(sanitizedHooks);
              if (JSON.stringify(sanitizedHooks) !== savedHooks) {
                localStorage.setItem(`hookStyles_${launchId}`, JSON.stringify(sanitizedHooks));
              }
            } catch {
              /* ignore */
            }
          }

          if (typeof window !== 'undefined') {
            try {
              window.localStorage.removeItem(`maxWords_${launchId}`);
            } catch {
              /* ignore */
            }
          }
        } catch {
          /* ignore */
        }
      })
      .catch(() => {});
  }, [launchId]);

  const handleChannelNameChange = (value: string) => {
    setChannelName(value);
    if (launchId) localStorage.setItem(`channelName_${launchId}`, value);
  };

  const handleSelectOutlierRef = (dayNumber: number, fav: OutlierFavoriteItem) => {
    const next = { ...selectedOutlierRef };
    const togglingOff = next[dayNumber] === fav.video_id;
    if (togglingOff) {
      delete next[dayNumber];
    } else {
      next[dayNumber] = fav.video_id;
    }
    setSelectedOutlierRef(next);
    if (launchId) localStorage.setItem(`outlierRefs_${launchId}`, JSON.stringify(next));
    if (togglingOff) {
      const nextHooks = { ...selectedHookStyle };
      delete nextHooks[dayNumber];
      setSelectedHookStyle(nextHooks);
      if (launchId) localStorage.setItem(`hookStyles_${launchId}`, JSON.stringify(nextHooks));
    }
  };

  const handleSelectHookStyle = (dayNumber: number, style: HookStyle) => {
    const next = { ...selectedHookStyle };
    if (next[dayNumber] === style) {
      delete next[dayNumber];
    } else {
      next[dayNumber] = style;
    }
    setSelectedHookStyle(next);
    if (launchId) localStorage.setItem(`hookStyles_${launchId}`, JSON.stringify(next));
  };

  const [removingOutlierId, setRemovingOutlierId] = useState<string | null>(null);
  const handleRemoveOutlierFavorite = async (fav: OutlierFavoriteItem) => {
    if (!launchId || removingOutlierId) return;
    setRemovingOutlierId(fav.video_id);
    try {
      const res = await toggleOutlierFavorite(launchId, fav.video_id, {
        title: fav.title,
        title_translated: fav.title_translated,
        thumbnail_url: fav.thumbnail_url,
        channel_title: fav.channel_title,
        view_count_text: fav.view_count_text,
        published_time_text: fav.published_time_text,
      });
      if (!res.is_favorited) {
        const daysToClearHooks = Object.entries(selectedOutlierRef)
          .filter(([, videoId]) => videoId === fav.video_id)
          .map(([dayStr]) => Number(dayStr));
        setOutlierFavorites((prev) => prev.filter((f) => f.video_id !== fav.video_id));
        setSelectedOutlierRef((prev) => {
          const next = { ...prev };
          let changed = false;
          for (const [dayStr, videoId] of Object.entries(next)) {
            if (videoId === fav.video_id) {
              delete next[Number(dayStr)];
              changed = true;
            }
          }
          if (changed && launchId)
            localStorage.setItem(`outlierRefs_${launchId}`, JSON.stringify(next));
          return next;
        });
        if (daysToClearHooks.length) {
          setSelectedHookStyle((prevHooks) => {
            const nh = { ...prevHooks };
            for (const d of daysToClearHooks) delete nh[d];
            if (launchId) localStorage.setItem(`hookStyles_${launchId}`, JSON.stringify(nh));
            return nh;
          });
        }
        toast.success(
          t('dashboard.myLaunch.outlierRemoved', 'Vídeo removido dos favoritos e da referência.')
        );
      }
    } catch {
      toast.error(
        t(
          'dashboard.myLaunch.outlierRemoveFailed',
          'Não foi possível remover o vídeo dos favoritos.'
        )
      );
    } finally {
      setRemovingOutlierId(null);
    }
  };

  const handleLaunchSelect = (launch: LaunchListItem) => {
    setActiveLaunch(launch.id)
      .then(() => refreshRoadmap())
      .catch(() => refreshRoadmap());
  };
  useEffect(() => {
    if (!launchId) return;
    getValidationProgress(launchId)
      .then(setValidationProgress)
      .catch(() => setValidationProgress(null));
  }, [launchId, data?.phases]);

  const handleResetLaunchClick = () => {
    setResetConfirmOpen(true);
  };

  const handleConfirmResetLaunch = async () => {
    setIsResettingLaunch(true);
    try {
      await resetLaunchState();
      toast.success(t('myLaunchExt.resetSuccess', 'Lançamento resetado'), {
        description: t(
          'myLaunchExt.resetSuccessDesc',
          'Todas as etapas foram limpas. Você pode escolher um novo nicho no Starter AI ou criar um novo lançamento.'
        ),
      });
      setResetConfirmOpen(false);
      setValidationProgress(null);
      refreshRoadmap();
      getChannelConfigChecklist()
        .then((r) => setChannelConfigChecklist(r.items))
        .catch(() => setChannelConfigChecklist([]));
      setPlanDays([]);
      setPlanDaysLoadFailed(false);
      setNicheStatus(null);
      setNicheIntelligence(null);
      setPlanGenerationPayload(null);
    } catch (e) {
      toast.error(t('myLaunchExt.resetError', 'Erro ao resetar'), {
        description: e instanceof Error ? e.message : undefined,
      });
    } finally {
      setIsResettingLaunch(false);
    }
  };

  const handleCreateNewLaunch = () => {
    setNewLaunchName('');
    setNewLaunchChannel('');
    setNewScriptLocale(newLaunchTargetMarket === 'GLOBAL' ? 'en-US' : 'pt-BR');
    setCreateModalOpen(true);
  };

  const handleEditLaunch = () => {
    setEditLaunchName(data?.launch_name || '');
    setEditTargetMarket((data?.target_market === 'GLOBAL' ? 'GLOBAL' : 'BR') as 'BR' | 'GLOBAL');
    const loc = data?.script_locale;
    const fromList =
      loc && scriptLocaleOptions.some((o) => o.value === loc)
        ? (loc as ChannelScriptLocale)
        : null;
    const fallbackMarket =
      data?.target_market === 'GLOBAL'
        ? ('en-US' as ChannelScriptLocale)
        : ('pt-BR' as ChannelScriptLocale);
    const fb =
      scriptLocaleOptions.some((o) => o.value === fallbackMarket)
        ? fallbackMarket
        : ((scriptLocaleOptions[0]?.value ?? 'pt-BR') as ChannelScriptLocale);
    setEditScriptLocale(fromList ?? fb);
    setEditModalOpen(true);
  };

  const handleConfirmEditLaunch = async () => {
    if (!data?.launch_id) return;
    setIsUpdatingLaunch(true);
    try {
      await updateLaunch(data.launch_id, {
        name: editLaunchName.trim() || undefined,
        target_market: editTargetMarket,
        script_locale: editScriptLocale,
      });
      const fresh = await getLaunchRoadmap();
      setData(fresh);
      toast.success(t('myLaunchExt.launchUpdated', 'Lançamento atualizado!'));
      setEditModalOpen(false);
    } catch (e) {
      toast.error(t('myLaunchExt.updateError', 'Erro ao atualizar'), {
        description: e instanceof Error ? e.message : undefined,
      });
    } finally {
      setIsUpdatingLaunch(false);
    }
  };

  const handleConfirmCreateNewLaunch = async () => {
    setIsResettingLaunch(true);
    try {
      const channel = newLaunchChannel.trim();
      let launchId: string;
      if (channel) {
        const r = await createLaunchFromChannelUrlLikeDiscovery(channel, {
          name: newLaunchName.trim() || undefined,
          target_market: newLaunchTargetMarket,
        });
        launchId = r.launchId;
      } else {
        const newLaunch = await createLaunch({
          name: newLaunchName.trim() || undefined,
          target_market: newLaunchTargetMarket,
          script_locale: newScriptLocale,
        });
        launchId = newLaunch.id;
      }
      toast.success(t('myLaunchExt.launchCreated', 'Lançamento criado!'));
      setCreateModalOpen(false);
      router.push(`/dashboard/my-launch?launch_id=${launchId}`);
    } catch (e) {
      if (e instanceof LaunchLimitError) {
        setCreateModalOpen(false);
        setUpgradeLimitInfo(e.info);
        setUpgradeModalOpen(true);
        return;
      }
      toast.error(t('myLaunchExt.createError', 'Erro ao criar'), {
        description: e instanceof Error ? e.message : undefined,
      });
    } finally {
      setIsResettingLaunch(false);
    }
  };

  const handleArchiveLaunch = async (launchId: string) => {
    setArchivingLaunchId(launchId);
    try {
      await archiveLaunch(launchId);
      toast.success(t('myLaunchExt.launchArchived', 'Lançamento arquivado'), {
        description: t(
          'myLaunchExt.launchArchivedDesc',
          'O slot foi liberado. Podes criar um novo lançamento.'
        ),
      });
      refreshRoadmap();
    } catch (e) {
      toast.error(t('myLaunchExt.archiveError', 'Erro ao arquivar'), {
        description: e instanceof Error ? e.message : undefined,
      });
    } finally {
      setArchivingLaunchId(null);
    }
  };

  useEffect(() => {
    if (!user) return;
    getChannelConfigChecklist()
      .then((r) => setChannelConfigChecklist(r.items))
      .catch(() => setChannelConfigChecklist([]));
  }, [user]);

  useEffect(() => {
    if (!user) return;
    listChannels()
      .then(setTrackedChannels)
      .catch(() => setTrackedChannels([]));
  }, [user]);

  useEffect(() => {
    if (!user || !data?.content_plan_id) {
      setPlanDays([]);
      setPlanDaysLoadFailed(false);
      return;
    }
    setPlanDaysLoadFailed(false);
    getContentPlanById(data.content_plan_id)
      .then((res) => {
        const plan =
          (res as { plan?: { plan_json?: string | object } }).plan ??
          (res as { plan_json?: string | object });
        const raw = plan?.plan_json;
        try {
          const parsed: { days?: PlanDay[] } =
            typeof raw === 'string'
              ? (JSON.parse(raw || '{}') as { days?: PlanDay[] })
              : typeof raw === 'object' && raw != null
                ? (raw as { days?: PlanDay[] })
                : {};
          const days = parsed.days ?? [];
          setPlanDays(days);
          setPlanDaysLoadFailed(days.length === 0);
        } catch {
          setPlanDays([]);
          setPlanDaysLoadFailed(true);
        }
      })
      .catch(() => {
        setPlanDays([]);
        setPlanDaysLoadFailed(true);
      });
  }, [user, data?.content_plan_id]);

  useEffect(() => {
    if (!user || !data) return;
    getContentPlanStatus()
      .then((status) => {
        setNicheStatus(
          status.selected_niche || status.selected_subniche
            ? {
                selected_niche: status.selected_niche ?? undefined,
                selected_subniche: status.selected_subniche ?? undefined,
              }
            : null
        );
        if (status.niche_id && (status.selected_niche || status.selected_subniche)) {
          setPlanGenerationPayload({
            nicheName: (status.selected_niche ?? status.selected_subniche) as string,
            subnicheId: status.subniche_id ?? undefined,
          });
        } else {
          setPlanGenerationPayload(null);
        }
        if (status.subniche_id) {
          return getSubnicheIntelligence(status.subniche_id).then((r) =>
            setNicheIntelligence({
              rpm_benchmark: r.rpm_benchmark,
              example_channels: r.example_channels ?? [],
            })
          );
        }
        if (status.niche_id) {
          return getNicheIntelligence(status.niche_id).then((r) =>
            setNicheIntelligence({
              rpm_benchmark: r.rpm_benchmark,
              example_channels: r.example_channels ?? [],
            })
          );
        }
        setNicheIntelligence(null);
      })
      .catch(() => {
        setNicheIntelligence(null);
        setNicheStatus(null);
        setPlanGenerationPayload(null);
      });
  }, [user, data?.launch_id, data?.content_plan_id]);

  const handleGeneratePlan = async () => {
    if (!planGenerationPayload || isGeneratingPlan) return;
    setIsGeneratingPlan(true);
    try {
      await generateContentPlan({
        niche_id: planGenerationPayload.nicheName,
        subniche_id: planGenerationPayload.subnicheId,
        period_days: 21,
      });
      const fresh = await getLaunchRoadmap();
      setData(fresh);
      toast.success(t('dashboard.myLaunch.recordingPhaseStarted', 'Fase de gravação iniciada!'), {
        description: t(
          'dashboard.myLaunch.recordingPhaseDescription',
          'Gere ideias por dia nos Dias 9-18 (cada dia desbloqueia ao marcar o anterior).'
        ),
      });
      if (fresh.content_plan_id) {
        const res = await getContentPlanById(fresh.content_plan_id);
        const plan =
          (res as { plan?: { plan_json?: string | object } }).plan ??
          (res as { plan_json?: string | object });
        const raw = plan?.plan_json;
        try {
          const parsed: { days?: PlanDay[] } =
            typeof raw === 'string'
              ? (JSON.parse(raw || '{}') as { days?: PlanDay[] })
              : typeof raw === 'object' && raw != null
                ? (raw as { days?: PlanDay[] })
                : {};
          setPlanDays(parsed.days ?? []);
        } catch {
          setPlanDays([]);
        }
      }
    } catch (err) {
      toast.error(t('myLaunchExt.generatePlanError', 'Erro ao gerar plano'), {
        description: err instanceof Error ? err.message : 'Tente novamente.',
      });
    } finally {
      setIsGeneratingPlan(false);
    }
  };

  const handleTaskToggle = async (task: TaskType) => {
    if (task.locked) return;
    const nextStatus = task.status === 'completed' ? 'pending' : 'completed';
    setUpdating(task.task_id);
    try {
      await updateLaunchRoadmapTask({ task_id: task.task_id, status: nextStatus });
      if (nextStatus === 'completed') {
        setExpandedTasks((prev) => {
          const next = new Set(prev);
          next.delete(task.task_id);
          return next;
        });
      }
      const fresh = await getLaunchRoadmap();
      setData(fresh);
      if (nextStatus === 'completed') {
        toast.success(t('dashboard.myLaunch.taskCompleted', 'Tarefa concluída!'), {
          description: t(
            'dashboard.myLaunch.nextStepsUnlocked',
            'As próximas etapas foram desbloqueadas.'
          ),
        });
      }
    } catch {
      toast.error(t('dashboard.myLaunch.taskUpdateError', 'Erro ao atualizar tarefa'));
    } finally {
      setUpdating(null);
    }
  };

  const handleChannelConfigToggle = async (taskId: string, currentStatus: string) => {
    const nextStatus = currentStatus === 'completed' ? 'pending' : 'completed';
    setUpdating(taskId);
    try {
      await updateLaunchRoadmapTask({ task_id: taskId, status: nextStatus });
      const fresh = await getChannelConfigChecklist();
      setChannelConfigChecklist(fresh.items);
    } catch (err) {
      const message =
        err instanceof Error
          ? err.message
          : t('dashboard.myLaunch.checklistUpdateError', 'Erro ao atualizar checklist');
      toast.error(t('dashboard.myLaunch.checklistUpdateError', 'Erro ao atualizar checklist'), {
        description: message,
      });
    } finally {
      setUpdating(null);
    }
  };

  const toggleChannelConfigItemExpanded = (itemId: string) => {
    setExpandedChannelConfigItems((prev) => {
      const next = new Set(prev);
      if (next.has(itemId)) next.delete(itemId);
      else next.add(itemId);
      return next;
    });
  };

  /** Referência de modelagem já salva no vídeo do plano (quando o outlier não está selecionado na UI). */
  type ScriptGenPersistedRef = {
    reference_video_id: string;
    reference_video_title?: string;
    hook_style?: HookStyle;
  };

  const _buildPersistedRefFromSlot = (
    slot: PlanDayVideo | undefined
  ): ScriptGenPersistedRef | undefined => {
    const id = slot?.reference_video_id;
    if (!id) return undefined;
    return {
      reference_video_id: String(id),
      reference_video_title: slot.reference_video_title,
      hook_style: slot.hook_style as HookStyle | undefined,
    };
  };

  const _hasOutlierUiSelection = (dayNumber: number) => {
    const videoId = selectedOutlierRef[dayNumber];
    return Boolean(videoId && outlierFavorites.some((f) => f.video_id === videoId));
  };

  const _getScriptGenerationContext = (dayNumber: number, persisted?: ScriptGenPersistedRef) => {
    const eng = scriptEngineByDay[dayNumber] ?? '';
    const engineBits =
      eng === '__platform__'
        ? { use_platform_runpod: true as const }
        : eng && eng !== '_auto'
          ? { llm_config_id: eng }
          : {};
    const videoId = selectedOutlierRef[dayNumber];
    const fav = outlierFavorites.find((f) => f.video_id === videoId);
    if (fav) {
      return {
        reference_video_id: fav.video_id,
        reference_video_title: fav.title ?? undefined,
        hook_style: selectedHookStyle[dayNumber],
        ...engineBits,
      };
    }
    if (persisted?.reference_video_id) {
      return {
        reference_video_id: persisted.reference_video_id,
        reference_video_title: persisted.reference_video_title,
        hook_style: persisted.hook_style || selectedHookStyle[dayNumber],
        ...engineBits,
      };
    }
    return {
      ...engineBits,
    };
  };

  /** Só referência + gancho — ideias não usam limite de palavras (é só para roteiros). */
  const _getIdeasModelingPayload = (dayNumber: number, persisted?: ScriptGenPersistedRef) => {
    const videoId = selectedOutlierRef[dayNumber];
    const fav = outlierFavorites.find((f) => f.video_id === videoId);
    if (fav) {
      return {
        reference_video_id: fav.video_id,
        reference_video_title: fav.title ?? undefined,
        hook_style: selectedHookStyle[dayNumber],
      };
    }
    if (persisted?.reference_video_id) {
      return {
        reference_video_id: persisted.reference_video_id,
        reference_video_title: persisted.reference_video_title,
        hook_style: persisted.hook_style || selectedHookStyle[dayNumber],
      };
    }
    return {};
  };

  const handleGenerateDayIdeas = async (dayNumber: number) => {
    if (!data?.content_plan_id || generatingIdeasDay !== null) return;
    const refId = selectedOutlierRef[dayNumber];
    const hasReference = Boolean(refId && outlierFavorites.some((f) => f.video_id === refId));
    const hasHookStyle = isHookStyle(selectedHookStyle[dayNumber]);
    if (!hasReference || !hasHookStyle) {
      toast.error(
        t(
          'dashboard.myLaunch.selectRefVideoToGenerateIdeas',
          'Selecione um vídeo de referência acima para gerar ideias.'
        )
      );
      return;
    }
    const modeling = _getIdeasModelingPayload(dayNumber);
    setGeneratingIdeasDay(dayNumber);
    try {
      await generatePlanDayIdeas(data.content_plan_id, dayNumber, modeling);
      await refreshPlanDays();
      if (launchId) {
        if (modeling.reference_video_id && isHookStyle(modeling.hook_style)) {
          localStorage.setItem(
            `ideasGenSnap_${launchId}_${dayNumber}`,
            JSON.stringify({
              reference_video_id: modeling.reference_video_id,
              hook_style: modeling.hook_style,
            })
          );
        } else {
          localStorage.removeItem(`ideasGenSnap_${launchId}_${dayNumber}`);
        }
      }
      const msg = modeling.reference_video_title
        ? t('dashboard.myLaunch.ideasGeneratedModeled', 'Ideias modeladas geradas!')
        : t('dashboard.myLaunch.ideasGenerated', 'Ideias geradas!');
      toast.success(msg, {
        description: t(
          'dashboard.myLaunch.ideasGeneratedDesc',
          'Agora você pode gerar os roteiros do dia.'
        ),
      });
    } catch (e) {
      toast.error(t('myLaunchExt.generateIdeasError', 'Erro ao gerar ideias'), {
        description: e instanceof Error ? e.message : undefined,
      });
    } finally {
      setGeneratingIdeasDay(null);
    }
  };

  /** Snapshot da última geração modelada (ref+gancho) para decidir «Regerar» vs «Resetar ideias». */
  const readIdeasGenerationSnapshot = (dayNumber: number) => {
    if (!launchId) return null;
    try {
      const raw = localStorage.getItem(`ideasGenSnap_${launchId}_${dayNumber}`);
      if (!raw) return null;
      const o = JSON.parse(raw) as { reference_video_id?: string; hook_style?: unknown };
      if (!o.reference_video_id || !isHookStyle(o.hook_style)) return null;
      return {
        reference_video_id: o.reference_video_id,
        hook_style: o.hook_style,
      };
    } catch {
      return null;
    }
  };

  const ideasModelingChangedFromLastGen = (dayNumber: number, pd: PlanDay | null) => {
    const snap = readIdeasGenerationSnapshot(dayNumber);
    const curId = selectedOutlierRef[dayNumber];
    const curHook = selectedHookStyle[dayNumber];
    if (snap) {
      if (!isHookStyle(curHook)) return false;
      return curId !== snap.reference_video_id || curHook !== snap.hook_style;
    }
    if (pd?.modeled && isHookStyle(pd.hook_style)) {
      if (!isHookStyle(curHook)) return false;
      if (curHook !== pd.hook_style) return true;
      const fav = outlierFavorites.find((f) => f.video_id === curId);
      const persistedTitle = (pd.reference_video_title ?? '').trim();
      const curTitle = (fav?.title ?? '').trim();
      if (persistedTitle && fav && curTitle !== persistedTitle) return true;
      const vidFromScripts = pd.videos?.find((v) => v?.reference_video_id)?.reference_video_id;
      if (vidFromScripts && curId && curId !== vidFromScripts) return true;
      return false;
    }
    return false;
  };

  /** Limpa ideias+roteiros e gera novas ideias com a modelagem atual (referência + gancho). */
  const handleRegenerateModeledIdeas = async (dayNumber: number) => {
    if (!data?.content_plan_id || generatingIdeasDay !== null || resettingDay !== null) return;
    const refId = selectedOutlierRef[dayNumber];
    const hasReference = Boolean(refId && outlierFavorites.some((f) => f.video_id === refId));
    const hasHookStyle = isHookStyle(selectedHookStyle[dayNumber]);
    if (!hasReference || !hasHookStyle) {
      toast.error(
        t(
          'dashboard.myLaunch.selectRefVideoAndHookToGenerateIdeas',
          'Selecione um vídeo de referência e o estilo de gancho para gerar ideias.'
        )
      );
      return;
    }
    const modeling = _getIdeasModelingPayload(dayNumber);
    setGeneratingIdeasDay(dayNumber);
    try {
      await updatePlanDay(data.content_plan_id, dayNumber, { ideas: [], videos: [] });
      await generatePlanDayIdeas(data.content_plan_id, dayNumber, modeling);
      await refreshPlanDays();
      if (launchId) {
        if (modeling.reference_video_id && isHookStyle(modeling.hook_style)) {
          localStorage.setItem(
            `ideasGenSnap_${launchId}_${dayNumber}`,
            JSON.stringify({
              reference_video_id: modeling.reference_video_id,
              hook_style: modeling.hook_style,
            })
          );
        } else {
          localStorage.removeItem(`ideasGenSnap_${launchId}_${dayNumber}`);
        }
      }
      const regenMsg = modeling.reference_video_title
        ? t('dashboard.myLaunch.ideasGeneratedModeled', 'Ideias modeladas geradas!')
        : t('dashboard.myLaunch.ideasGenerated', 'Ideias geradas!');
      toast.success(regenMsg, {
        description: t(
          'dashboard.myLaunch.ideasGeneratedDesc',
          'Agora você pode gerar os roteiros do dia.'
        ),
      });
    } catch (e) {
      toast.error(t('myLaunchExt.generateIdeasError', 'Erro ao gerar ideias'), {
        description: e instanceof Error ? e.message : undefined,
      });
    } finally {
      setGeneratingIdeasDay(null);
    }
  };

  const handleGenerateDayScripts = async (
    dayNumber: number,
    remodelHookStyle?: HookStyle,
    videoIndex?: number,
    persistedRef?: ScriptGenPersistedRef,
    opts?: { ignoreStrictRetention?: boolean }
  ) => {
    if (!data?.content_plan_id || generatingScriptsDay !== null) return;
    const slotKey =
      videoIndex != null ? `${dayNumber}-v${videoIndex}` : `${dayNumber}-all`;
    setGeneratingScriptsDay(dayNumber);
    try {
      let modeling = _getScriptGenerationContext(dayNumber, persistedRef);
      if (modeling && remodelHookStyle) {
        modeling = { ...modeling, hook_style: remodelHookStyle };
      }
      if (modeling?.reference_video_id) {
        modeling = {
          ...modeling,
          strict_retention: opts?.ignoreStrictRetention ? false : true,
        };
      }
      await generatePlanDayScripts(data.content_plan_id, dayNumber, modeling, videoIndex);
      await refreshPlanDays();
      setRetentionValidationBySlot((prev) => {
        const next = { ...prev };
        delete next[slotKey];
        return next;
      });
      const msg = modeling?.reference_video_id
        ? t('dashboard.myLaunch.scriptsGeneratedModeled', 'Roteiros modelados gerados!')
        : t('dashboard.myLaunch.scriptsGenerated', 'Roteiros gerados!');
      toast.success(msg, {
        description: t(
          'dashboard.myLaunch.scriptsGeneratedDesc',
          'Marque o dia como postado para desbloquear o próximo.'
        ),
      });
    } catch (e) {
      if (e instanceof RetentionValidationError) {
        setRetentionValidationBySlot((prev) => ({ ...prev, [slotKey]: e }));
        toast.error(
          t(
            'dashboard.myLaunch.retentionValidationToastTitle',
            'Validação de retenção'
          ),
          {
            description:
              e.details.error_report?.slice(0, 280)?.trim() ||
              e.message ||
              undefined,
          }
        );
      } else {
        toast.error(t('myLaunchExt.generateScriptsError', 'Erro ao gerar roteiros'), {
          description: e instanceof Error ? e.message : undefined,
        });
      }
    } finally {
      setGeneratingScriptsDay(null);
    }
  };

  const handleResetDay = async (dayNumber: number) => {
    if (!data?.content_plan_id || resettingDay !== null || generatingIdeasDay !== null) return;
    setResettingDay(dayNumber);
    try {
      await updatePlanDay(data.content_plan_id, dayNumber, { ideas: [], videos: [] });
      if (launchId) {
        localStorage.removeItem(`ideasGenSnap_${launchId}_${dayNumber}`);
      }
      await refreshPlanDays();
      toast.success(t('dashboard.myLaunch.dayCleared', 'Dia limpo.'), {
        description: t(
          'dashboard.myLaunch.dayClearedDesc',
          'Ideias e roteiros foram removidos. Gere novas ideias quando quiser.'
        ),
      });
    } catch (e) {
      toast.error(t('myLaunchExt.resetDayError', 'Erro ao resetar dia'), {
        description: e instanceof Error ? e.message : undefined,
      });
    } finally {
      setResettingDay(null);
    }
  };

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-surface">
        <div className="size-8 animate-spin rounded-full border-2 border-brand border-t-transparent" />
      </div>
    );
  }

  if (!user) return null;

  return (
    <DashboardShell>
      <div data-slot="my-launch-page" className="w-full min-w-0 max-w-full flex-1 space-y-8">
        <div className="flex w-full min-w-0 flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between sm:gap-4">
          <div className="flex min-w-0 w-full flex-col gap-2 sm:flex-1 sm:flex-row sm:flex-wrap sm:items-center sm:gap-3">
            <div className="min-w-0 w-full sm:w-auto sm:max-w-md">
              <LaunchSelector
                className="w-full min-w-0 sm:max-w-md [&_button]:w-full [&_button]:min-w-0 [&_button]:justify-between sm:[&_button]:w-auto sm:[&_button]:justify-start"
                currentLaunchId={launchId}
                onSelect={handleLaunchSelect}
                currentLaunchDisplay={
                  data
                    ? { name: data.launch_name ?? '', target_market: data.target_market ?? 'BR' }
                    : undefined
                }
              />
            </div>
            {data?.can_generate_content_plan && (
              <Badge
                className="w-fit shrink-0 bg-green-600/20 text-green-700 dark:text-green-400"
                data-slot="eligibility-badge"
              >
                {t('dashboard.myLaunch.contentPlanUnlocked', 'Plano de conteúdo desbloqueado')}
              </Badge>
            )}
          </div>
          <div
            className="flex w-full min-w-0 shrink-0 flex-col gap-2 rounded-xl border border-border/80 bg-muted/25 p-2 sm:w-auto sm:flex-row sm:flex-wrap sm:items-stretch sm:justify-end sm:gap-2 sm:p-1.5"
            role="toolbar"
            aria-label={t('myLaunchExt.launchActionsToolbar', 'Ações do lançamento')}
          >
            {data?.launch_id && (
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={handleEditLaunch}
                disabled={loading || isUpdatingLaunch}
                className="min-h-10 w-full justify-center border-border/80 shadow-sm sm:min-h-9 sm:w-auto"
              >
                <Pencil className="size-3.5 shrink-0 opacity-80" aria-hidden />
                {t('myLaunchExt.editLaunch', 'Editar lançamento')}
              </Button>
            )}
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={handleResetLaunchClick}
              disabled={isResettingLaunch || loading}
              className="min-h-10 w-full justify-center border-destructive/45 text-destructive hover:border-destructive/70 hover:bg-destructive/10 hover:text-destructive sm:min-h-9 sm:w-auto"
            >
              {isResettingLaunch ? (
                <Loader2 className="size-3.5 shrink-0 animate-spin" aria-hidden />
              ) : (
                <RotateCcw className="size-3.5 shrink-0 opacity-90" aria-hidden />
              )}
              {t('myLaunchExt.resetLaunch', 'Resetar lançamento')}
            </Button>
            <Button
              type="button"
              variant="default"
              size="sm"
              onClick={handleCreateNewLaunch}
              disabled={isResettingLaunch || loading}
              className="min-h-10 w-full justify-center shadow-sm sm:min-h-9 sm:w-auto"
            >
              {isResettingLaunch ? (
                <Loader2 className="size-3.5 shrink-0 animate-spin" aria-hidden />
              ) : (
                <Plus className="size-3.5 shrink-0" aria-hidden />
              )}
              {t('myLaunchExt.createNewLaunch', 'Criar novo lançamento')}
            </Button>
          </div>
        </div>

        {loading ? (
          <div className="flex justify-center py-12">
            <Loader2 className="size-8 animate-spin text-brand" />
          </div>
        ) : data ? (
          <div className="w-full min-w-0 max-w-full space-y-6">
            {data.phases.map((phase) => (
              <section
                key={phase.phase_id}
                data-slot="roadmap-phase"
                className="w-full min-w-0 max-w-full rounded-xl border border-border bg-surface-raised overflow-hidden"
              >
                <div className="flex items-center justify-between px-2 py-4 border-b border-border bg-surface sm:px-4 md:px-6">
                  <h2 className="text-base font-semibold text-foreground sm:text-lg">
                    {t(PHASE_TITLE_KEYS[phase.phase_id] ?? '', phase.title)}
                  </h2>
                  {!(phase.phase_id === 'generating_videos' && data && !data.content_plan_id) && (
                    <span className="text-xs text-foreground-subtle sm:text-sm">
                      {t('dashboard.myLaunch.days', 'Dias')} {phase.days_range}
                    </span>
                  )}
                </div>
                <div className="w-full min-w-0 divide-y divide-border">
                  {phase.phase_id === 'channel_setup' &&
                    channelConfigChecklist.length > 0 &&
                    channelConfigChecklist[0]?.item_id === 'google_account' &&
                    (() => {
                      const item = channelConfigChecklist[0];
                      const isCompleted = item.status === 'completed';
                      const isGoogleExpanded = expandedChannelConfigItems.has('google_account');
                      const day3Task = data?.phases
                        ?.flatMap((p) => p.tasks)
                        .find((t) => t.task_id === 'day_3_channel_name');
                      const isGoogleLocked = !day3Task || day3Task.status !== 'completed';
                      return (
                        <div
                          data-slot="roadmap-task"
                          className={cn(
                            'px-6 py-4 transition-colors',
                            isGoogleLocked && 'bg-muted/30 opacity-75',
                            isCompleted && 'bg-green-500/5 border-l-4 border-l-green-500'
                          )}
                        >
                          <div className="flex w-full min-w-0 items-start gap-2 sm:gap-3">
                            <button
                              type="button"
                              onClick={() =>
                                !isGoogleLocked &&
                                item.task_id &&
                                !(updating === item.task_id) &&
                                handleChannelConfigToggle(item.task_id, item.status ?? 'pending')
                              }
                              disabled={
                                isGoogleLocked || !item.task_id || updating === item.task_id
                              }
                              className={cn(
                                'shrink-0 rounded-full p-0.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                                isGoogleLocked && 'cursor-not-allowed'
                              )}
                              aria-label={
                                isCompleted
                                  ? t('dashboard.myLaunch.unmark', 'Desmarcar')
                                  : t('dashboard.myLaunch.markAsCompleted', 'Marcar como concluída')
                              }
                            >
                              {isGoogleLocked ? (
                                <Lock className="size-5 text-muted-foreground" />
                              ) : item.task_id && updating === item.task_id ? (
                                <Loader2 className="size-5 animate-spin text-brand" />
                              ) : isCompleted ? (
                                <span className="flex size-5 items-center justify-center rounded-full bg-green-600 text-white">
                                  <Check className="size-3" />
                                </span>
                              ) : (
                                <Circle className="size-5 text-muted-foreground hover:text-foreground" />
                              )}
                            </button>
                            <div className="min-w-0 flex-1 w-full">
                              <div className="flex items-center justify-between gap-2">
                                <p
                                  className={cn(
                                    'font-medium text-foreground',
                                    isCompleted && 'line-through text-foreground-subtle'
                                  )}
                                >
                                  {t(
                                    'dashboard.myLaunch.firstStepGoogle',
                                    'Primeiro passo: conta Google'
                                  )}
                                </p>
                                {isCompleted && (
                                  <Button
                                    type="button"
                                    variant="ghost"
                                    size="sm"
                                    className="shrink-0 text-muted-foreground hover:text-foreground h-8"
                                    onClick={() =>
                                      toggleChannelConfigItemExpanded('google_account')
                                    }
                                  >
                                    {isGoogleExpanded ? (
                                      <>
                                        {t('common.collapse', 'Recolher')}{' '}
                                        <ChevronUp className="ml-1 size-4" />
                                      </>
                                    ) : (
                                      <>
                                        {t('common.expand', 'Expandir')}{' '}
                                        <ChevronDown className="ml-1 size-4" />
                                      </>
                                    )}
                                  </Button>
                                )}
                              </div>
                              {isGoogleLocked && (
                                <p className="mt-1 text-sm text-muted-foreground">
                                  {t(
                                    'dashboard.myLaunch.completePreviousToUnlock',
                                    'Conclua a tarefa anterior para desbloquear.'
                                  )}
                                </p>
                              )}
                              {!isGoogleLocked && (!isCompleted || isGoogleExpanded) && (
                                <>
                                  <p className="mt-0.5 text-sm text-foreground-subtle">
                                    {t(
                                      'dashboard.myLaunch.firstStepGoogleDescription',
                                      'Crie ou use uma conta Google segura antes de criar o canal.'
                                    )}
                                  </p>
                                  <div className="mt-4 rounded-lg border border-border bg-muted/20 p-4">
                                    <h4 className="text-sm font-semibold text-foreground mb-2 flex items-center gap-2">
                                      <Check className="size-4 text-brand" />
                                      {t(
                                        'dashboard.myLaunch.channelConfigChecklistTitle',
                                        'Checklist de configuração do canal'
                                      )}
                                    </h4>
                                    <p className="text-xs text-foreground-subtle mb-3">
                                      {t(
                                        'dashboard.myLaunch.channelConfigChecklistHint',
                                        'Marque cada item conforme for concluindo.'
                                      )}
                                    </p>
                                    <ul className="space-y-2">
                                      {item.sub_items.map((sub: ChannelConfigChecklistSubItem) => {
                                        const isSubCompleted = sub.status === 'completed';
                                        return (
                                          <li
                                            key={sub.task_id}
                                            className="rounded-lg border border-border bg-surface p-3"
                                          >
                                            <div className="flex items-center gap-2">
                                              <button
                                                type="button"
                                                onClick={() =>
                                                  !isGoogleLocked &&
                                                  !(updating === sub.task_id) &&
                                                  handleChannelConfigToggle(sub.task_id, sub.status)
                                                }
                                                disabled={
                                                  isGoogleLocked || updating === sub.task_id
                                                }
                                                className="shrink-0 rounded-full p-0.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                                                aria-label={
                                                  isSubCompleted
                                                    ? t('dashboard.myLaunch.unmark', 'Desmarcar')
                                                    : t(
                                                        'dashboard.myLaunch.markAsDone',
                                                        'Marcar como concluído'
                                                      )
                                                }
                                              >
                                                {updating === sub.task_id ? (
                                                  <Loader2 className="size-5 animate-spin text-brand" />
                                                ) : isSubCompleted ? (
                                                  <span className="flex size-5 items-center justify-center rounded-full bg-green-600 text-white">
                                                    <Check className="size-3" />
                                                  </span>
                                                ) : (
                                                  <Circle className="size-5 text-muted-foreground hover:text-foreground" />
                                                )}
                                              </button>
                                              <span
                                                className={cn(
                                                  'text-sm font-medium',
                                                  isSubCompleted &&
                                                    'text-foreground-subtle line-through'
                                                )}
                                              >
                                                {sub.title}
                                              </span>
                                            </div>
                                          </li>
                                        );
                                      })}
                                    </ul>
                                  </div>
                                </>
                              )}
                            </div>
                          </div>
                        </div>
                      );
                    })()}
                  {phase.phase_id === 'generating_videos' &&
                    data &&
                    !data.content_plan_id &&
                    data.can_generate_content_plan &&
                    planGenerationPayload && (
                      <div className="px-6 py-4 bg-primary-glow/30 border-b border-border">
                        <p className="text-sm text-foreground mb-2">
                          {t(
                            'dashboard.myLaunch.createPlanPrompt',
                            'Crie seu plano para gerar ideias e roteiros por dia nos próximos 10 dias (cada dia desbloqueia ao marcar o anterior).'
                          )}
                        </p>
                        <Button
                          type="button"
                          size="sm"
                          onClick={handleGeneratePlan}
                          disabled={isGeneratingPlan}
                        >
                          {isGeneratingPlan ? (
                            <>
                              <Loader2 className="size-4 animate-spin mr-1" />
                              {t('dashboard.myLaunch.creatingPlan', 'Criando…')}
                            </>
                          ) : (
                            t('dashboard.myLaunch.createMyPlan', 'Criar meu plano')
                          )}
                        </Button>
                      </div>
                    )}
                  {phase.phase_id === 'generating_videos' &&
                    data &&
                    !data.content_plan_id &&
                    !data.can_generate_content_plan && (
                      <div className="px-6 py-4 border-b border-border bg-muted/10">
                        <p className="text-sm text-muted-foreground">
                          {t(
                            'dashboard.myLaunch.actionPlanPhaseLockedHint',
                            'Conclua as etapas dos dias 1–8 para desbloquear a criação do seu plano de ação e ideias.'
                          )}
                        </p>
                      </div>
                    )}
                  {phase.phase_id === 'generating_videos' &&
                    data &&
                    !data.content_plan_id &&
                    data.can_generate_content_plan &&
                    !planGenerationPayload && (
                      <div className="px-6 py-4 border-b border-border bg-muted/10">
                        <p className="text-sm text-muted-foreground">
                          {t(
                            'dashboard.myLaunch.actionPlanNicheSyncHint',
                            'Quando o nicho estiver sincronizado com o Starter, o botão Criar meu plano ficará disponível abaixo.'
                          )}
                        </p>
                      </div>
                    )}
                  {(phase.phase_id === 'generating_videos' && data && !data.content_plan_id
                    ? phase.tasks.filter((t) => t.action_type !== 'video_execution')
                    : phase.tasks
                  ).map((task) => {
                    const isDay1Niche = task.task_id === 'day_1_niche';
                    const isDay2Niche = task.task_id === 'day_2_niche';
                    const isDay6Channels = task.task_id === 'day_6_optimize';
                    const isVideoExecution = task.action_type === 'video_execution';
                    // Meu Lançamento: planDays[0]=dia9, planDays[1]=dia10, ... (índice = day_number - 9)
                    const videoIndex =
                      isVideoExecution && task.day_number >= 9 && task.day_number <= 18
                        ? task.day_number - 9
                        : -1;
                    const rawDay = videoIndex >= 0 ? planDays[videoIndex] : undefined;
                    const planDay =
                      videoIndex >= 0
                        ? rawDay != null
                          ? {
                              ...rawDay,
                              day: rawDay.day ?? task.day_number,
                              ideas: rawDay.ideas ?? [],
                              videos: rawDay.videos ?? [],
                            }
                          : ({ day: task.day_number, ideas: [], videos: [] } as PlanDay)
                        : null;
                    const isLocked = task.locked;
                    const isCompleted = task.status === 'completed';
                    const canCompleteVideoDay =
                      isVideoExecution && planDay != null
                        ? (planDay.ideas?.length ?? 0) >= 3 && (planDay.videos?.length ?? 0) >= 3
                        : true;
                    const vp = validationProgress;
                    const hasNicheChosen = Boolean(
                      (nicheStatus?.selected_niche ?? '').trim() ||
                      (nicheStatus?.selected_subniche ?? '').trim()
                    );
                    const canCompleteDay1 =
                      isDay1Niche &&
                      (vp?.alert_viewed ?? false) &&
                      (vp?.keyword_favorites_count ?? 0) >= 3 &&
                      (vp?.favorites_count ?? 0) >= DAY1_OUTLIER_FAVORITES_REQUIRED;
                    const canCompleteDay2Choice = isDay2Niche && hasNicheChosen;
                    return (
                      <div
                        key={task.task_id}
                        data-slot="roadmap-task"
                        className={cn(
                          'px-2 py-4 transition-colors sm:px-4 md:px-6',
                          isLocked && 'bg-muted/30 opacity-75',
                          isCompleted && 'bg-green-500/5 border-l-4 border-l-green-500'
                        )}
                      >
                        <div className="flex w-full min-w-0 items-start gap-2 sm:gap-3">
                          <button
                            type="button"
                            onClick={() => !isLocked && handleTaskToggle(task)}
                            disabled={
                              updating === task.task_id ||
                              isLocked ||
                              (isVideoExecution && !isCompleted && !canCompleteVideoDay) ||
                              (isDay1Niche && !isCompleted && !canCompleteDay1) ||
                              (isDay2Niche && !isCompleted && !canCompleteDay2Choice)
                            }
                            className={cn(
                              'shrink-0 rounded-full p-0.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                              (isLocked ||
                                (isVideoExecution && !isCompleted && !canCompleteVideoDay) ||
                                (isDay1Niche && !isCompleted && !canCompleteDay1) ||
                                (isDay2Niche && !isCompleted && !canCompleteDay2Choice)) &&
                                'cursor-not-allowed'
                            )}
                            aria-label={
                              isCompleted
                                ? t('dashboard.myLaunch.unmark', 'Desmarcar')
                                : t('dashboard.myLaunch.markAsCompleted', 'Marcar como concluída')
                            }
                          >
                            {isLocked ? (
                              <Lock className="size-5 text-muted-foreground" />
                            ) : updating === task.task_id ? (
                              <Loader2 className="size-5 animate-spin text-brand" />
                            ) : isCompleted ? (
                              <span className="flex size-5 items-center justify-center rounded-full bg-green-600 text-white">
                                <Check className="size-3" />
                              </span>
                            ) : (
                              <Circle className="size-5 text-muted-foreground hover:text-foreground" />
                            )}
                          </button>
                          <div className="min-w-0 flex-1 w-full">
                            <div className="flex items-start justify-between gap-3">
                              {task.action_type === 'video_execution' && task.day_number != null ? (
                                <div className={cn('min-w-0 flex-1', isCompleted && 'opacity-80')}>
                                  <p
                                    className={cn(
                                      'text-base font-semibold leading-snug tracking-tight text-foreground sm:text-lg',
                                      isCompleted && 'line-through text-foreground-subtle'
                                    )}
                                  >
                                    {t(
                                      'dashboard.myLaunch.videoGenTitleLead',
                                      'Geração de vídeos — Dia {{day}} de 10'
                                    ).replace('{{day}}', String(task.day_number - 8))}
                                    <span
                                      className={cn(
                                        'ml-1.5 text-sm font-normal text-muted-foreground sm:text-base',
                                        isCompleted && 'line-through'
                                      )}
                                    >
                                      {t('dashboard.myLaunch.videoGenTitleMeta', '(3 vídeos)')}
                                    </span>
                                  </p>
                                </div>
                              ) : (
                                <p
                                  className={cn(
                                    'min-w-0 flex-1 text-sm font-medium text-foreground sm:text-base',
                                    isCompleted && 'line-through text-foreground-subtle'
                                  )}
                                >
                                  {t(getTaskTitleKey(task), task.title)}
                                </p>
                              )}
                              {isVideoExecution &&
                                !isCompleted &&
                                !canCompleteVideoDay &&
                                !isLocked && (
                                  <span className="max-w-44 shrink-0 text-right text-[11px] leading-snug text-muted-foreground/75 sm:max-w-xs sm:text-xs">
                                    {t(
                                      'dashboard.myLaunch.generateIdeasToAdvance',
                                      'Gere ideias e roteiros para avançar'
                                    )}
                                  </span>
                                )}
                              {isCompleted && !isLocked && (
                                <Button
                                  type="button"
                                  variant="ghost"
                                  size="sm"
                                  className="shrink-0 text-muted-foreground hover:text-foreground h-8"
                                  onClick={() => toggleTaskExpanded(task.task_id)}
                                >
                                  {expandedTasks.has(task.task_id) ? (
                                    <>
                                      {t('common.collapse', 'Recolher')}{' '}
                                      <ChevronUp className="ml-1 size-4" />
                                    </>
                                  ) : (
                                    <>
                                      {t('common.expand', 'Expandir')}{' '}
                                      <ChevronDown className="ml-1 size-4" />
                                    </>
                                  )}
                                </Button>
                              )}
                            </div>
                            {isLocked && (
                              <p className="mt-1 text-sm text-muted-foreground">
                                {t(
                                  'dashboard.myLaunch.completePreviousToUnlock',
                                  'Conclua a tarefa anterior para desbloquear.'
                                )}
                              </p>
                            )}
                            {!isLocked && (!isCompleted || expandedTasks.has(task.task_id)) && (
                              <>
                                {task.description && !isVideoExecution && (
                                  <p className="mt-0.5 text-sm text-foreground-subtle">
                                    {t(getTaskDescKey(task), task.description)}
                                  </p>
                                )}
                                {isDay1Niche && !isLocked && (
                                  <Day1ValidationStepper
                                    launchId={launchId ?? ''}
                                    validationProgress={validationProgress}
                                    onProgressChange={() =>
                                      launchId &&
                                      getValidationProgress(launchId).then(setValidationProgress)
                                    }
                                    onAlertViewed={async () => {
                                      if (launchId) {
                                        await markAlertViewed(launchId);
                                        setValidationProgress((p) =>
                                          p ? { ...p, alert_viewed: true } : null
                                        );
                                      }
                                    }}
                                    keywordHref={
                                      launchId
                                        ? `/dashboard/keyword-analyzer?launch_id=${launchId}`
                                        : '/dashboard/keyword-analyzer'
                                    }
                                    explorerHref={
                                      launchId
                                        ? `/dashboard/video-explorer?launch_id=${launchId}`
                                        : '/dashboard/video-explorer'
                                    }
                                    t={t}
                                  />
                                )}
                                {!isLocked && isDay1Niche && (canCompleteDay1 || isCompleted) && (
                                  <div className="mt-3">
                                    <Button
                                      type="button"
                                      variant="outline"
                                      size="sm"
                                      onClick={() => handleTaskToggle(task)}
                                      disabled={updating === task.task_id}
                                    >
                                      {isCompleted
                                        ? t('dashboard.myLaunch.undo', 'Desfazer')
                                        : t(
                                            'dashboard.myLaunch.confirmValidation',
                                            'Confirmar validação'
                                          )}
                                    </Button>
                                  </div>
                                )}
                                {task.task_id === 'day_3_channel_name' && !isLocked && (
                                  <div className="mt-3 space-y-3">
                                    <Button
                                      type="button"
                                      variant="outline"
                                      size="sm"
                                      disabled={isGeneratingChannelNames}
                                      onClick={async () => {
                                        const niche = nicheStatus?.selected_subniche
                                          ? `${nicheStatus.selected_subniche} (${nicheStatus.selected_niche})`
                                          : (nicheStatus?.selected_niche ?? 'conteúdo geral');
                                        setIsGeneratingChannelNames(true);
                                        setChannelNameSuggestions([]);
                                        try {
                                          const names = await generateChannelNames(niche);
                                          setChannelNameSuggestions(names);
                                          if (launchId)
                                            localStorage.setItem(
                                              `channelNameSuggestions_${launchId}`,
                                              JSON.stringify(names)
                                            );
                                        } catch {
                                          toast.error(
                                            t(
                                              'dashboard.myLaunch.channelNameError',
                                              'Erro ao gerar sugestões. Verifique sua chave de API nas Configurações.'
                                            )
                                          );
                                        } finally {
                                          setIsGeneratingChannelNames(false);
                                        }
                                      }}
                                      className="flex items-center gap-1.5"
                                    >
                                      {isGeneratingChannelNames ? (
                                        <Loader2 className="size-3.5 animate-spin" />
                                      ) : (
                                        <svg
                                          viewBox="0 0 24 24"
                                          className="size-3.5 shrink-0"
                                          fill="currentColor"
                                          aria-hidden="true"
                                        >
                                          <path d="M12 1.5C9.9 6.57 6.57 9.9 1.5 12c5.07 2.1 8.4 5.43 10.5 10.5C14.1 17.43 17.43 14.1 22.5 12 17.43 9.9 14.1 6.57 12 1.5z" />
                                        </svg>
                                      )}
                                      {isGeneratingChannelNames
                                        ? t('dashboard.myLaunch.generatingNames', 'Gerando...')
                                        : t(
                                            'dashboard.myLaunch.suggestWithAI',
                                            'Sugerir nomes com IA'
                                          )}
                                    </Button>
                                    {channelNameSuggestions.length > 0 && (
                                      <div className="rounded-lg border border-border bg-muted/30 p-3 space-y-2">
                                        <div className="flex flex-wrap gap-2">
                                          {channelNameSuggestions.map((name) => (
                                            <button
                                              key={name}
                                              type="button"
                                              onClick={() => handleChannelNameChange(name)}
                                              className={cn(
                                                'rounded-full border px-3 py-1 text-xs transition-colors',
                                                channelName === name
                                                  ? 'border-brand bg-brand/10 text-brand font-medium'
                                                  : 'border-border bg-surface text-foreground hover:border-brand hover:text-brand'
                                              )}
                                            >
                                              {name}
                                            </button>
                                          ))}
                                        </div>
                                      </div>
                                    )}
                                    <div className="space-y-1.5">
                                      <p className="text-xs text-muted-foreground font-medium">
                                        {t(
                                          'dashboard.myLaunch.clickOrTypeName',
                                          'Clique para escolher o nome ou digite o nome escolhido'
                                        )}
                                      </p>
                                      <label className="block text-xs font-medium text-foreground">
                                        {t('dashboard.myLaunch.channelNameLabel', 'Nome do canal')}
                                      </label>
                                      <input
                                        type="text"
                                        value={channelName}
                                        onChange={(e) => handleChannelNameChange(e.target.value)}
                                        placeholder={t(
                                          'dashboard.myLaunch.channelNamePlaceholder',
                                          'Ex: Finanças Simples, TechMinuto...'
                                        )}
                                        className="w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                                      />
                                      {channelName.trim() && (
                                        <p className="text-xs text-brand font-medium">
                                          ✓ {channelName.trim()}
                                        </p>
                                      )}
                                      <div className="mt-3">
                                        <Button
                                          type="button"
                                          variant="outline"
                                          size="sm"
                                          onClick={() => handleTaskToggle(task)}
                                          disabled={
                                            updating === task.task_id ||
                                            (task.status !== 'completed' && !channelName.trim())
                                          }
                                        >
                                          {updating === task.task_id ? (
                                            <Loader2 className="size-3.5 animate-spin" />
                                          ) : task.status === 'completed' ? (
                                            t('dashboard.myLaunch.undo', 'Desfazer')
                                          ) : (
                                            t(
                                              'dashboard.myLaunch.confirmChannelName',
                                              'Confirmar nome do canal'
                                            )
                                          )}
                                        </Button>
                                      </div>
                                    </div>
                                  </div>
                                )}
                                {task.task_id === 'day_7_keywords' && !isLocked && (
                                  <div className="mt-3 space-y-3">
                                    <Button
                                      type="button"
                                      variant="outline"
                                      size="sm"
                                      disabled={isGeneratingKeywords}
                                      onClick={async () => {
                                        const niche = nicheStatus?.selected_subniche
                                          ? `${nicheStatus.selected_subniche} (${nicheStatus.selected_niche})`
                                          : (nicheStatus?.selected_niche ?? 'conteúdo geral');
                                        setIsGeneratingKeywords(true);
                                        setKeywordSuggestions([]);
                                        try {
                                          const keywords = await generateKeywordSuggestions(
                                            niche,
                                            channelName.trim() || undefined
                                          );
                                          setKeywordSuggestions(keywords);
                                          if (launchId)
                                            localStorage.setItem(
                                              `keywordSuggestions_${launchId}`,
                                              JSON.stringify(keywords)
                                            );
                                        } catch {
                                          toast.error(
                                            t(
                                              'dashboard.myLaunch.keywordSuggestionsError',
                                              'Erro ao gerar sugestões. Verifique sua chave de API nas Configurações.'
                                            )
                                          );
                                        } finally {
                                          setIsGeneratingKeywords(false);
                                        }
                                      }}
                                      className="flex items-center gap-1.5"
                                    >
                                      {isGeneratingKeywords ? (
                                        <Loader2 className="size-3.5 animate-spin" />
                                      ) : (
                                        <svg
                                          viewBox="0 0 24 24"
                                          className="size-3.5 shrink-0"
                                          fill="currentColor"
                                          aria-hidden="true"
                                        >
                                          <path d="M12 1.5C9.9 6.57 6.57 9.9 1.5 12c5.07 2.1 8.4 5.43 10.5 10.5C14.1 17.43 17.43 14.1 22.5 12 17.43 9.9 14.1 6.57 12 1.5z" />
                                        </svg>
                                      )}
                                      {isGeneratingKeywords
                                        ? t('dashboard.myLaunch.generatingKeywords', 'Gerando...')
                                        : t(
                                            'dashboard.myLaunch.suggestKeywordsWithAI',
                                            'Sugerir palavras-chave com IA'
                                          )}
                                    </Button>
                                    {keywordSuggestions.length > 0 && (
                                      <div className="rounded-lg border border-border bg-muted/30 p-3 space-y-2">
                                        <p className="text-xs text-muted-foreground font-medium">
                                          {t(
                                            'dashboard.myLaunch.keywordSuggestionsHint',
                                            'Use estas sugestões no Análise de Keywords ou adicione às pesquisas do seu canal.'
                                          )}
                                        </p>
                                        <div className="flex flex-wrap gap-2">
                                          {keywordSuggestions.map((kw) => (
                                            <span
                                              key={kw}
                                              className="rounded-full border border-border bg-surface px-3 py-1 text-xs text-foreground"
                                            >
                                              {kw}
                                            </span>
                                          ))}
                                        </div>
                                      </div>
                                    )}
                                    <Link
                                      href={
                                        launchId
                                          ? `/dashboard/keyword-analyzer?launch_id=${launchId}`
                                          : '/dashboard/keyword-analyzer'
                                      }
                                    >
                                      <Button type="button" size="sm" variant="outline">
                                        {t(
                                          'dashboard.myLaunch.goToKeywordAnalyzer',
                                          'Ir para Análise de Keywords'
                                        )}
                                      </Button>
                                    </Link>
                                  </div>
                                )}
                                {task.task_id === 'day_4_make_channel' &&
                                  channelConfigChecklist.filter(
                                    (i) => i.item_id !== 'google_account'
                                  ).length > 0 && (
                                    <div className="mt-4 rounded-lg border border-border bg-muted/20 p-4">
                                      <h4 className="text-sm font-semibold text-foreground mb-2 flex items-center gap-2">
                                        <Check className="size-4 text-brand" />
                                        {t(
                                          'dashboard.myLaunch.channelConfigChecklistTitle',
                                          'Checklist de configuração do canal'
                                        )}
                                      </h4>
                                      <p className="text-xs text-foreground-subtle mb-3">
                                        {t(
                                          'dashboard.myLaunch.channelConfigChecklistHint',
                                          'Marque cada item conforme for concluindo.'
                                        )}
                                      </p>
                                      <ul className="space-y-2">
                                        {channelConfigChecklist
                                          .filter((item) => item.item_id !== 'google_account')
                                          .map((item) => (
                                            <li
                                              key={item.item_id}
                                              className="rounded-lg border border-border bg-surface p-3"
                                            >
                                              {item.sub_items.length > 0 ? (
                                                <>
                                                  <div className="flex items-center gap-2">
                                                    <Button
                                                      type="button"
                                                      variant="ghost"
                                                      size="sm"
                                                      className="h-8 w-8 p-0 shrink-0"
                                                      onClick={() =>
                                                        toggleChannelConfigItemExpanded(
                                                          item.item_id
                                                        )
                                                      }
                                                      aria-expanded={expandedChannelConfigItems.has(
                                                        item.item_id
                                                      )}
                                                    >
                                                      {expandedChannelConfigItems.has(
                                                        item.item_id
                                                      ) ? (
                                                        <ChevronUp className="size-4" />
                                                      ) : (
                                                        <ChevronDown className="size-4" />
                                                      )}
                                                    </Button>
                                                    <span className="font-medium text-foreground">
                                                      {item.title}
                                                    </span>
                                                  </div>
                                                  {expandedChannelConfigItems.has(item.item_id) && (
                                                    <ul className="mt-3 ml-6 space-y-2 border-l-2 border-border pl-4">
                                                      {item.sub_items.map(
                                                        (sub: ChannelConfigChecklistSubItem) => {
                                                          const isSubCompleted =
                                                            sub.status === 'completed';
                                                          return (
                                                            <li
                                                              key={sub.task_id}
                                                              className="flex items-center gap-2"
                                                            >
                                                              <button
                                                                type="button"
                                                                onClick={() =>
                                                                  !(updating === sub.task_id) &&
                                                                  handleChannelConfigToggle(
                                                                    sub.task_id,
                                                                    sub.status
                                                                  )
                                                                }
                                                                disabled={updating === sub.task_id}
                                                                className="shrink-0 rounded-full p-0.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                                                                aria-label={
                                                                  isSubCompleted
                                                                    ? t(
                                                                        'dashboard.myLaunch.unmark',
                                                                        'Desmarcar'
                                                                      )
                                                                    : t(
                                                                        'dashboard.myLaunch.markAsDone',
                                                                        'Marcar como concluído'
                                                                      )
                                                                }
                                                              >
                                                                {updating === sub.task_id ? (
                                                                  <Loader2 className="size-5 animate-spin text-brand" />
                                                                ) : isSubCompleted ? (
                                                                  <span className="flex size-5 items-center justify-center rounded-full bg-green-600 text-white">
                                                                    <Check className="size-3" />
                                                                  </span>
                                                                ) : (
                                                                  <Circle className="size-5 text-muted-foreground hover:text-foreground" />
                                                                )}
                                                              </button>
                                                              <span
                                                                className={cn(
                                                                  'text-sm',
                                                                  isSubCompleted &&
                                                                    'text-foreground-subtle line-through'
                                                                )}
                                                              >
                                                                {sub.title}
                                                              </span>
                                                            </li>
                                                          );
                                                        }
                                                      )}
                                                    </ul>
                                                  )}
                                                </>
                                              ) : (
                                                <div className="flex items-center gap-2">
                                                  <button
                                                    type="button"
                                                    onClick={() =>
                                                      item.task_id &&
                                                      !(updating === item.task_id) &&
                                                      handleChannelConfigToggle(
                                                        item.task_id,
                                                        item.status ?? 'pending'
                                                      )
                                                    }
                                                    disabled={
                                                      !item.task_id || updating === item.task_id
                                                    }
                                                    className="shrink-0 rounded-full p-0.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                                                    aria-label={
                                                      item.status === 'completed'
                                                        ? t(
                                                            'dashboard.myLaunch.unmark',
                                                            'Desmarcar'
                                                          )
                                                        : t(
                                                            'dashboard.myLaunch.markAsDone',
                                                            'Marcar como concluído'
                                                          )
                                                    }
                                                  >
                                                    {item.task_id && updating === item.task_id ? (
                                                      <Loader2 className="size-5 animate-spin text-brand" />
                                                    ) : item.status === 'completed' ? (
                                                      <span className="flex size-5 items-center justify-center rounded-full bg-green-600 text-white">
                                                        <Check className="size-3" />
                                                      </span>
                                                    ) : (
                                                      <Circle className="size-5 text-muted-foreground hover:text-foreground" />
                                                    )}
                                                  </button>
                                                  <span
                                                    className={cn(
                                                      'text-sm font-medium',
                                                      item.status === 'completed' &&
                                                        'text-foreground-subtle line-through'
                                                    )}
                                                  >
                                                    {item.title}
                                                  </span>
                                                </div>
                                              )}
                                            </li>
                                          ))}
                                      </ul>
                                    </div>
                                  )}
                                {isVideoExecution && planDay && (
                                  <div className="mt-3 w-full min-w-0 overflow-hidden rounded-2xl border border-border/70 bg-card shadow-sm dark:bg-card/80 p-4 sm:p-6">
                                    <header className="-mx-4 -mt-4 border-b border-border/40 bg-muted/20 px-4 py-2.5 sm:-mx-6 sm:-mt-6 sm:px-6">
                                      <div className="flex items-center gap-2 text-xs text-muted-foreground sm:text-sm">
                                        <Video
                                          className="size-4 shrink-0 text-muted-foreground/70"
                                          strokeWidth={1.75}
                                        />
                                        <span>
                                          {t(
                                            'dashboard.myLaunch.dayXOf10',
                                            'Dia {{day}} de 10 · 3 vídeos'
                                          ).replace('{{day}}', String(task.day_number - 8))}
                                        </span>
                                      </div>
                                    </header>

                                    <div className="mt-5 space-y-4">
                                      {/* ── Ideias = referência + gancho | Abas de vídeo = limite de palavras + IA de roteiro ── */}
                                      {!isLocked ? (
                                        (recordingDayTab[task.day_number] ?? 'ideias') ===
                                        'ideias' ? (
                                          <>
                                            <div className="w-full min-w-0 space-y-2 rounded-xl border border-border/70 bg-muted/15 p-3.5 shadow-sm ring-1 ring-border/30 sm:p-4">
                                              <p className="text-sm font-semibold tracking-tight text-foreground flex items-center gap-1.5">
                                                🎯{' '}
                                                {t(
                                                  'dashboard.myLaunch.referenceVideo',
                                                  'Vídeo de referência (Outlier)'
                                                )}
                                              </p>
                                              {outlierFavorites.length === 0 ? (
                                                <p className="text-xs text-muted-foreground">
                                                  {t(
                                                    'dashboard.myLaunch.noOutlierFavorites',
                                                    'Favorite vídeos Outliers no Explorador para usar como referência de modelagem.'
                                                  )}
                                                </p>
                                              ) : (
                                                <div className="grid w-full grid-cols-1 gap-2 min-[520px]:grid-cols-2 lg:grid-cols-3">
                                                  {outlierFavorites.map((fav) => {
                                                    const displayTitle =
                                                      fav.title_translated ??
                                                      fav.title ??
                                                      fav.video_id;
                                                    const titleTooltip =
                                                      fav.title_translated && fav.title
                                                        ? `${fav.title_translated} (Original: ${fav.title})`
                                                        : (fav.title ?? fav.video_id);
                                                    const isRemoving =
                                                      removingOutlierId === fav.video_id;
                                                    return (
                                                      <div
                                                        key={fav.video_id}
                                                        className={cn(
                                                          'group/card relative flex min-w-0 w-full items-center gap-2 rounded-lg border px-2 py-1.5 text-xs transition-colors',
                                                          selectedOutlierRef[task.day_number] ===
                                                            fav.video_id
                                                            ? 'border-brand bg-brand/10 text-brand'
                                                            : 'border-border bg-surface text-foreground hover:border-brand hover:text-brand'
                                                        )}
                                                      >
                                                        <button
                                                          type="button"
                                                          onClick={() =>
                                                            handleSelectOutlierRef(
                                                              task.day_number,
                                                              fav
                                                            )
                                                          }
                                                          title={titleTooltip}
                                                          className="flex min-w-0 flex-1 items-start gap-2 text-left"
                                                        >
                                                          {fav.thumbnail_url && (
                                                            <img
                                                              src={fav.thumbnail_url}
                                                              alt=""
                                                              className="size-7 shrink-0 rounded object-cover"
                                                            />
                                                          )}
                                                          <span className="min-w-0 flex-1 line-clamp-2 wrap-break-word text-left">
                                                            {displayTitle}
                                                          </span>
                                                        </button>
                                                        <button
                                                          type="button"
                                                          aria-label={t(
                                                            'dashboard.myLaunch.removeFromFavorites',
                                                            'Remover dos favoritos'
                                                          )}
                                                          onClick={(e) => {
                                                            e.stopPropagation();
                                                            handleRemoveOutlierFavorite(fav);
                                                          }}
                                                          disabled={isRemoving}
                                                          className={cn(
                                                            'absolute right-1 top-1/2 flex -translate-y-1/2 items-center justify-center rounded p-0.5 transition-opacity',
                                                            'opacity-0 hover:opacity-100 focus:opacity-100 group-hover/card:opacity-100',
                                                            'text-muted-foreground hover:bg-destructive/20 hover:text-destructive',
                                                            isRemoving && 'opacity-100'
                                                          )}
                                                        >
                                                          {isRemoving ? (
                                                            <Loader2 className="size-3.5 animate-spin" />
                                                          ) : (
                                                            <X className="size-3.5" />
                                                          )}
                                                        </button>
                                                      </div>
                                                    );
                                                  })}
                                                </div>
                                              )}

                                              {/* ── Seletor de Estilo de Gancho ── */}
                                              {selectedOutlierRef[task.day_number] && (
                                                <div className="pt-1 space-y-1.5">
                                                  <p className="text-xs font-semibold text-foreground flex items-center gap-1.5">
                                                    🪝{' '}
                                                    {t(
                                                      'dashboard.myLaunch.hookStyle',
                                                      'Estilo de Gancho'
                                                    )}
                                                  </p>
                                                  <div className="flex flex-wrap gap-2">
                                                    {(
                                                      Object.entries(HOOK_LABELS) as [
                                                        HookStyle,
                                                        (typeof HOOK_LABELS)[HookStyle],
                                                      ][]
                                                    ).map(([key, val]) => (
                                                      <button
                                                        key={key}
                                                        type="button"
                                                        onClick={() =>
                                                          handleSelectHookStyle(
                                                            task.day_number,
                                                            key
                                                          )
                                                        }
                                                        title={val.description}
                                                        className={cn(
                                                          'rounded-full border px-3 py-1 text-xs transition-colors',
                                                          selectedHookStyle[task.day_number] === key
                                                            ? 'border-brand bg-brand/10 text-brand font-medium'
                                                            : 'border-border bg-surface text-foreground hover:border-brand hover:text-brand'
                                                        )}
                                                      >
                                                        {val.emoji} {val.label}
                                                      </button>
                                                    ))}
                                                  </div>
                                                </div>
                                              )}

                                              <div className="border-t border-border pt-2 mt-2 space-y-1">
                                                <p className="text-[11px] font-medium text-foreground">
                                                  {t(
                                                    'dashboard.myLaunch.recordingModelingFootnote',
                                                    'Antes das ideias'
                                                  )}
                                                </p>
                                                <p className="text-[11px] text-muted-foreground leading-snug">
                                                  {t(
                                                    'dashboard.myLaunch.recordingIdeasOnlyHint',
                                                    'Escolha o vídeo de referência e o estilo de gancho, depois gere as ideias. Nas abas «1º», «2º» e «3º vídeo» escolha a IA dos roteiros e use «Gerar roteiro» — o tamanho do roteiro é calibrado automaticamente pelo PicoClaw com base na duração e ritmo do vídeo de referência.'
                                                  )}
                                                </p>
                                              </div>
                                            </div>
                                          </>
                                        ) : (
                                          <div className="w-full min-w-0 space-y-3 rounded-xl border border-border/70 bg-muted/15 p-4 shadow-sm sm:p-5">
                                            <p className="text-[11px] font-medium uppercase tracking-wide text-muted-foreground">
                                              {t(
                                                'dashboard.myLaunch.recordingScriptPrefsHeadingVideo',
                                                'Opções de roteiro'
                                              )}
                                            </p>
                                            <div className="grid w-full min-w-0 grid-cols-1 gap-3 sm:items-start sm:gap-4">
                                              <RecordingDayScriptEngineCard
                                                dayNumber={task.day_number}
                                                scriptEngineOptions={scriptEngineOptions}
                                                scriptEngineByDay={scriptEngineByDay}
                                                setScriptEngineByDay={setScriptEngineByDay}
                                                scriptEngineLoadError={scriptEngineLoadError}
                                                className="min-w-0"
                                              />
                                            </div>
                                          </div>
                                        )
                                      ) : null}

                                      <Tabs
                                        value={recordingDayTab[task.day_number] ?? 'ideias'}
                                        onValueChange={(v) =>
                                          setRecordingDayTab((prev) => ({
                                            ...prev,
                                            [task.day_number]: v,
                                          }))
                                        }
                                        className="w-full min-w-0"
                                        style={{ width: '100%' }}
                                      >
                                        <TabsList className="grid h-auto w-full grid-cols-2 gap-1.5 rounded-xl border border-border/60 bg-muted/30 p-1.5 shadow-inner sm:grid-cols-4">
                                          <TabsTrigger
                                            value="ideias"
                                            className="relative rounded-lg px-2 py-2.5 text-xs font-medium text-muted-foreground transition-colors hover:bg-muted/80 hover:text-foreground data-[state=active]:bg-background data-[state=active]:font-semibold data-[state=active]:text-foreground data-[state=active]:shadow-md data-[state=active]:ring-1 data-[state=active]:ring-border/70 sm:px-3 sm:text-sm data-[state=active]:after:pointer-events-none data-[state=active]:after:absolute data-[state=active]:after:inset-x-2 data-[state=active]:after:top-1 data-[state=active]:after:h-0.5 data-[state=active]:after:rounded-full data-[state=active]:after:bg-brand"
                                          >
                                            {t('dashboard.myLaunch.ideas', 'Ideias')}
                                          </TabsTrigger>
                                          <TabsTrigger
                                            value="video-1"
                                            className="relative rounded-lg px-2 py-2.5 text-xs font-medium text-muted-foreground transition-colors hover:bg-muted/80 hover:text-foreground data-[state=active]:bg-background data-[state=active]:font-semibold data-[state=active]:text-foreground data-[state=active]:shadow-md data-[state=active]:ring-1 data-[state=active]:ring-border/70 sm:px-3 sm:text-sm data-[state=active]:after:pointer-events-none data-[state=active]:after:absolute data-[state=active]:after:inset-x-2 data-[state=active]:after:top-1 data-[state=active]:after:h-0.5 data-[state=active]:after:rounded-full data-[state=active]:after:bg-brand"
                                          >
                                            {t('dashboard.myLaunch.video1', '1º vídeo')}
                                          </TabsTrigger>
                                          <TabsTrigger
                                            value="video-2"
                                            className="relative rounded-lg px-2 py-2.5 text-xs font-medium text-muted-foreground transition-colors hover:bg-muted/80 hover:text-foreground data-[state=active]:bg-background data-[state=active]:font-semibold data-[state=active]:text-foreground data-[state=active]:shadow-md data-[state=active]:ring-1 data-[state=active]:ring-border/70 sm:px-3 sm:text-sm data-[state=active]:after:pointer-events-none data-[state=active]:after:absolute data-[state=active]:after:inset-x-2 data-[state=active]:after:top-1 data-[state=active]:after:h-0.5 data-[state=active]:after:rounded-full data-[state=active]:after:bg-brand"
                                          >
                                            {t('dashboard.myLaunch.video2', '2º vídeo')}
                                          </TabsTrigger>
                                          <TabsTrigger
                                            value="video-3"
                                            className="relative rounded-lg px-2 py-2.5 text-xs font-medium text-muted-foreground transition-colors hover:bg-muted/80 hover:text-foreground data-[state=active]:bg-background data-[state=active]:font-semibold data-[state=active]:text-foreground data-[state=active]:shadow-md data-[state=active]:ring-1 data-[state=active]:ring-border/70 sm:px-3 sm:text-sm data-[state=active]:after:pointer-events-none data-[state=active]:after:absolute data-[state=active]:after:inset-x-2 data-[state=active]:after:top-1 data-[state=active]:after:h-0.5 data-[state=active]:after:rounded-full data-[state=active]:after:bg-brand"
                                          >
                                            {t('dashboard.myLaunch.video3', '3º vídeo')}
                                          </TabsTrigger>
                                        </TabsList>
                                        <TabsContent
                                          value="ideias"
                                          className="w-full min-w-0 max-w-full space-y-3 mt-3"
                                        >
                                          {planDay.ideas && planDay.ideas.length > 0 ? (
                                            <>
                                              {planDay.ideas.map((idea, idx) => (
                                                <div
                                                  key={idx}
                                                  className="w-full min-w-0 rounded-lg border border-border bg-surface-raised p-3"
                                                >
                                                  <p className="font-medium text-foreground">
                                                    {sanitizeDisplayText(idea.title) ||
                                                      t(
                                                        'dashboard.myLaunch.ideaN',
                                                        'Ideia {{n}}'
                                                      ).replace('{{n}}', String(idx + 1))}
                                                  </p>
                                                  {idea.description && (
                                                    <p className="mt-1 text-sm text-foreground-subtle whitespace-pre-wrap">
                                                      {sanitizeDisplayText(idea.description)}
                                                    </p>
                                                  )}
                                                </div>
                                              ))}
                                              <div className="flex flex-col items-end gap-2 pt-1">
                                                {(!planDay.videos || planDay.videos.length === 0) &&
                                                  !isLocked && (
                                                    <p className="text-xs text-muted-foreground text-right max-w-md">
                                                      {t(
                                                        'dashboard.myLaunch.generateScriptsByVideoHint',
                                                        'Gere o roteiro individualmente em cada aba de vídeo.'
                                                      )}
                                                    </p>
                                                  )}
                                                {!isLocked &&
                                                  data?.content_plan_id &&
                                                  (() => {
                                                    const refVideoId =
                                                      selectedOutlierRef[task.day_number];
                                                    const refStillInFavorites =
                                                      Boolean(refVideoId) &&
                                                      outlierFavorites.some(
                                                        (f) => f.video_id === refVideoId
                                                      );
                                                    const hookOk = isHookStyle(
                                                      selectedHookStyle[task.day_number]
                                                    );
                                                    const canGenModeledIdeas =
                                                      refStillInFavorites && hookOk;
                                                    const modelingChanged =
                                                      ideasModelingChangedFromLastGen(
                                                        task.day_number,
                                                        planDay
                                                      );
                                                    const useRegenerate =
                                                      modelingChanged && canGenModeledIdeas;
                                                    const busyIdeasOrReset =
                                                      resettingDay !== null ||
                                                      generatingIdeasDay !== null;
                                                    return (
                                                      <Button
                                                        size="sm"
                                                        type="button"
                                                        variant="default"
                                                        className="h-9 min-w-44 px-4 font-semibold tracking-tight shadow-md shadow-primary/15 transition-[transform,box-shadow] hover:shadow-lg hover:shadow-primary/25 active:scale-[0.99]"
                                                        onClick={() =>
                                                          useRegenerate
                                                            ? handleRegenerateModeledIdeas(
                                                                task.day_number
                                                              )
                                                            : handleResetDay(task.day_number)
                                                        }
                                                        disabled={busyIdeasOrReset}
                                                      >
                                                        {generatingIdeasDay === task.day_number ? (
                                                          <>
                                                            <Loader2 className="size-4 animate-spin mr-1" />
                                                            {t(
                                                              'dashboard.myLaunch.generatingIdeas',
                                                              'Gerando ideias…'
                                                            )}
                                                          </>
                                                        ) : resettingDay === task.day_number ? (
                                                          <>
                                                            <Loader2 className="size-4 animate-spin mr-1" />
                                                            {t(
                                                              'dashboard.myLaunch.clearingDay',
                                                              'Limpando…'
                                                            )}
                                                          </>
                                                        ) : useRegenerate ? (
                                                          t(
                                                            'dashboard.myLaunch.regenerateIdeas',
                                                            'Regerar ideias'
                                                          )
                                                        ) : (
                                                          t(
                                                            'dashboard.myLaunch.resetIdeasOnly',
                                                            'Resetar ideias'
                                                          )
                                                        )}
                                                      </Button>
                                                    );
                                                  })()}
                                              </div>
                                            </>
                                          ) : (
                                            <>
                                              {!isLocked && data?.content_plan_id ? (
                                                <>
                                                  {(() => {
                                                    const refVideoId =
                                                      selectedOutlierRef[task.day_number];
                                                    const refStillInFavorites =
                                                      Boolean(refVideoId) &&
                                                      outlierFavorites.some(
                                                        (f) => f.video_id === refVideoId
                                                      );
                                                    const hookOk = isHookStyle(
                                                      selectedHookStyle[task.day_number]
                                                    );
                                                    const canGenerateModeled = Boolean(
                                                      refStillInFavorites && hookOk
                                                    );
                                                    const ideasHint =
                                                      !refStillInFavorites && !hookOk
                                                        ? t(
                                                            'dashboard.myLaunch.selectRefVideoAndHookToGenerateIdeas',
                                                            'Selecione um vídeo de referência e o estilo de gancho para gerar ideias.'
                                                          )
                                                        : !refStillInFavorites
                                                          ? t(
                                                              'dashboard.myLaunch.selectRefVideoToGenerateIdeas',
                                                              'Selecione um vídeo de referência acima para gerar ideias.'
                                                            )
                                                          : !hookOk
                                                            ? t(
                                                                'dashboard.myLaunch.selectHookStyleToGenerateIdeas',
                                                                'Selecione o estilo de gancho acima para gerar ideias.'
                                                              )
                                                            : '';
                                                    return (
                                                      <div className="rounded-xl border border-border/70 bg-muted/25 px-4 py-3.5 shadow-sm ring-1 ring-border/30">
                                                        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
                                                          <p
                                                            className={cn(
                                                              'min-w-0 flex-1 text-left text-xs leading-relaxed',
                                                              !canGenerateModeled
                                                                ? 'text-amber-800 dark:text-amber-400/95'
                                                                : 'text-muted-foreground/80'
                                                            )}
                                                          >
                                                            {!canGenerateModeled
                                                              ? ideasHint
                                                              : t(
                                                                  'dashboard.myLaunch.ideasActionBarReady',
                                                                  'Referência e gancho definidos. Gere as ideias para preencher os 3 slots do dia.'
                                                                )}
                                                          </p>
                                                          <Button
                                                            size="sm"
                                                            type="button"
                                                            variant="default"
                                                            className="h-9 w-full shrink-0 px-4 font-semibold tracking-tight shadow-md shadow-primary/15 transition-[transform,box-shadow] hover:shadow-lg hover:shadow-primary/25 active:scale-[0.99] sm:w-auto sm:min-w-44"
                                                            onClick={() =>
                                                              handleGenerateDayIdeas(
                                                                task.day_number
                                                              )
                                                            }
                                                            disabled={
                                                              generatingIdeasDay !== null ||
                                                              !canGenerateModeled
                                                            }
                                                          >
                                                            {generatingIdeasDay ===
                                                            task.day_number ? (
                                                              <>
                                                                <Loader2 className="size-4 animate-spin mr-1" />
                                                                {t(
                                                                  'dashboard.myLaunch.generatingIdeas',
                                                                  'Gerando ideias…'
                                                                )}
                                                              </>
                                                            ) : (
                                                              t(
                                                                'dashboard.myLaunch.generateModeledIdeas',
                                                                'Gerar ideias modeladas'
                                                              )
                                                            )}
                                                          </Button>
                                                        </div>
                                                      </div>
                                                    );
                                                  })()}
                                                </>
                                              ) : isLocked ? (
                                                <p className="text-sm text-foreground-subtle">
                                                  {t(
                                                    'dashboard.myLaunch.completePreviousToUnlock',
                                                    'Conclua a tarefa anterior para desbloquear.'
                                                  )}
                                                </p>
                                              ) : null}
                                            </>
                                          )}
                                        </TabsContent>
                                        {[1, 2, 3].map((num) => {
                                          const v = planDay.videos?.[num - 1];
                                          const canGenerateThisVideo =
                                            !isLocked &&
                                            Boolean(planDay.ideas && planDay.ideas.length >= num);
                                          const rawScriptForBlocks = (() => {
                                            const fs = v?.formatted_script
                                            if (
                                              typeof fs === 'string' &&
                                              fs.trim().length > 0
                                            ) {
                                              return fs.trim()
                                            }
                                            if (!v?.script) return ''
                                            return Array.isArray(v.script)
                                              ? v.script.join('\n')
                                              : String(v.script)
                                          })()
                                          const hasScriptText =
                                            rawScriptForBlocks.trim().length > 0;
                                          const displayScriptForBlocks = rawScriptForBlocks
                                            ? scriptForStructuredDisplay(
                                                rawScriptForBlocks,
                                                v?.hook
                                              )
                                            : '';
                                          const scriptBlocks = displayScriptForBlocks
                                            ? parseScriptBlocks(displayScriptForBlocks)
                                            : null;
                                          const mirrorWarnings = Array.isArray(v?.mirror_warnings)
                                            ? (v?.mirror_warnings ?? [])
                                            : [];
                                          const genWarnings = Array.isArray(v?.generation_warnings)
                                            ? (v?.generation_warnings ?? [])
                                            : [];
                                          const isModeled = v?.modeled === true;
                                          const videoKit = null;
                                          return (
                                            <TabsContent
                                              key={num}
                                              value={`video-${num}`}
                                              className="mt-3 space-y-3"
                                            >
                                              {!isLocked && data?.content_plan_id && (
                                                <div className="rounded-2xl border border-border/70 bg-muted/20 px-3.5 py-3.5 shadow-sm ring-1 ring-border/30 sm:px-4 sm:py-4">
                                                  {hasScriptText ? (
                                                    <>
                                                      <div className="grid w-full min-w-0 grid-cols-1 gap-3 sm:grid-cols-[auto_minmax(0,1fr)_auto] sm:items-center sm:gap-x-4 sm:gap-y-0">
                                                        <Button
                                                          type="button"
                                                          variant="default"
                                                          size="sm"
                                                          className="h-9 w-full min-w-0 justify-center gap-2 px-3.5 font-medium shadow-md shadow-primary/15 transition-[transform,box-shadow] hover:shadow-lg hover:shadow-primary/20 active:scale-[0.99] sm:h-9 sm:w-auto sm:max-w-[16rem] sm:shrink-0"
                                                          onClick={() => {
                                                            router.push(
                                                              launchId
                                                                ? `/dashboard/kit-viral?launch_id=${launchId}&day=${task.day_number}&video=${num}`
                                                                : '/dashboard/kit-viral'
                                                            );
                                                          }}
                                                        >
                                                          <ExternalLink
                                                            className="size-3.5 shrink-0"
                                                            aria-hidden
                                                          />
                                                          <span className="truncate">
                                                            {t(
                                                              'dashboard.myLaunch.openKitViral',
                                                              'Abrir no Kit Viral'
                                                            )}
                                                          </span>
                                                        </Button>
                                                        <p
                                                          className={cn(
                                                            'min-w-0 self-center text-left text-xs leading-relaxed sm:py-0.5 sm:text-[13px] sm:leading-snug',
                                                            !canGenerateThisVideo
                                                              ? 'text-amber-800 dark:text-amber-400/95'
                                                              : 'text-muted-foreground/90'
                                                          )}
                                                        >
                                                          {!canGenerateThisVideo
                                                            ? t(
                                                                'dashboard.myLaunch.generateIdeasFirst',
                                                                'Gere as ideias primeiro na aba «Ideias».'
                                                              )
                                                            : t(
                                                                'dashboard.myLaunch.scriptActionBarHasScript',
                                                                'Quer outra versão? Regenere; o texto abaixo é atualizado.'
                                                              )}
                                                        </p>
                                                        <Button
                                                          size="sm"
                                                          type="button"
                                                          variant="default"
                                                          className="h-9 w-full min-w-0 justify-center px-4 font-semibold tracking-tight shadow-md shadow-primary/15 transition-[transform,box-shadow] hover:shadow-lg hover:shadow-primary/25 active:scale-[0.99] sm:w-auto sm:min-w-42 sm:max-w-48 sm:shrink-0"
                                                          onClick={() =>
                                                            handleGenerateDayScripts(
                                                              task.day_number,
                                                              undefined,
                                                              num,
                                                              _buildPersistedRefFromSlot(
                                                                planDay.videos?.[num - 1]
                                                              )
                                                            )
                                                          }
                                                          disabled={
                                                            generatingScriptsDay !== null ||
                                                            !canGenerateThisVideo
                                                          }
                                                        >
                                                          {generatingScriptsDay ===
                                                          task.day_number ? (
                                                            <>
                                                              <Loader2 className="size-4 shrink-0 animate-spin" />
                                                              <span className="ml-1">
                                                                {t(
                                                                  'dashboard.myLaunch.generatingScripts',
                                                                  'Gerando roteiros…'
                                                                )}
                                                              </span>
                                                            </>
                                                          ) : (
                                                            t(
                                                              'dashboard.myLaunch.regenerateScriptForVideo',
                                                              'Regenerar roteiro'
                                                            )
                                                          )}
                                                        </Button>
                                                      </div>
                                                      <p className="mt-3.5 border-t border-border/45 pt-3.5 text-left text-xs leading-relaxed text-muted-foreground/90 sm:mt-4 sm:pt-4">
                                                        {t(
                                                          'dashboard.myLaunch.openKitViralHint',
                                                          'O mesmo roteiro abre na central: lá você gera narração, thumbnail e exportações. Não é outra etapa de “modelar” o texto.'
                                                        )}
                                                      </p>
                                                    </>
                                                  ) : (
                                                    <div className="flex w-full min-w-0 flex-col gap-3 sm:flex-row sm:items-center sm:gap-4">
                                                      <p
                                                        className={cn(
                                                          'min-w-0 flex-1 text-left text-xs leading-relaxed sm:text-[13px]',
                                                          !canGenerateThisVideo
                                                            ? 'text-amber-800 dark:text-amber-400/95'
                                                            : 'text-muted-foreground/80'
                                                        )}
                                                      >
                                                        {!canGenerateThisVideo
                                                          ? t(
                                                              'dashboard.myLaunch.generateIdeasFirst',
                                                              'Gere as ideias primeiro na aba «Ideias».'
                                                            )
                                                          : t(
                                                              'dashboard.myLaunch.scriptWillAppearHere',
                                                              'O roteiro aparece aqui em blocos depois de gerar.'
                                                            )}
                                                      </p>
                                                      <Button
                                                        size="sm"
                                                        type="button"
                                                        variant="default"
                                                        className="h-9 w-full shrink-0 px-4 font-semibold tracking-tight shadow-md shadow-primary/15 transition-[transform,box-shadow] hover:shadow-lg hover:shadow-primary/25 active:scale-[0.99] sm:min-w-44 sm:max-w-sm"
                                                        onClick={() =>
                                                          handleGenerateDayScripts(
                                                            task.day_number,
                                                            undefined,
                                                            num,
                                                            _buildPersistedRefFromSlot(
                                                              planDay.videos?.[num - 1]
                                                            )
                                                          )
                                                        }
                                                        disabled={
                                                          generatingScriptsDay !== null ||
                                                          !canGenerateThisVideo
                                                        }
                                                      >
                                                        {generatingScriptsDay ===
                                                        task.day_number ? (
                                                          <>
                                                            <Loader2 className="size-4 shrink-0 animate-spin" />
                                                            <span className="ml-1">
                                                              {t(
                                                                'dashboard.myLaunch.generatingScripts',
                                                                'Gerando roteiros…'
                                                              )}
                                                            </span>
                                                          </>
                                                        ) : (
                                                          t(
                                                            'dashboard.myLaunch.generateScriptForVideo',
                                                            'Gerar roteiro'
                                                          )
                                                        )}
                                                      </Button>
                                                    </div>
                                                  )}
                                                </div>
                                              )}
                                              {v ? (
                                                <>
                                                  {(() => {
                                                    const rk = `${task.day_number}-v${num}`;
                                                    const rv = retentionValidationBySlot[rk];
                                                    if (!rv) return null;
                                                    return (
                                                      <RetentionValidationUx
                                                        slotKey={rk}
                                                        rawScript={rawScriptForBlocks}
                                                        error={rv}
                                                        busy={
                                                          generatingScriptsDay === task.day_number
                                                        }
                                                        onDismiss={() =>
                                                          setRetentionValidationBySlot((p) => {
                                                            const n = { ...p };
                                                            delete n[rk];
                                                            return n;
                                                          })
                                                        }
                                                        onIgnoreContinue={() =>
                                                          handleGenerateDayScripts(
                                                            task.day_number,
                                                            undefined,
                                                            num,
                                                            _buildPersistedRefFromSlot(
                                                              planDay.videos?.[num - 1]
                                                            ),
                                                            { ignoreStrictRetention: true }
                                                          )
                                                        }
                                                      />
                                                    );
                                                  })()}
                                                  {/* Badge de modelagem */}
                                                  {isModeled && v.reference_video_title && (
                                                    <p className="text-xs text-muted-foreground italic flex items-center gap-1">
                                                      <span>🎯</span>
                                                      <span>
                                                        Modelado com base em:{' '}
                                                        <span className="font-medium text-foreground">
                                                          {v.reference_video_title}
                                                        </span>
                                                      </span>
                                                    </p>
                                                  )}

                                                  {v.title && (
                                                    <p className="font-medium text-foreground">
                                                      {sanitizeDisplayText(v.title)}
                                                    </p>
                                                  )}

                                                  {!hasScriptText && (
                                                    <div
                                                      role="alert"
                                                      className={cn(
                                                        'rounded-lg border p-3 text-sm space-y-2',
                                                        mirrorWarnings.length + genWarnings.length >
                                                          0
                                                          ? 'border-destructive/40 bg-destructive/10'
                                                          : 'border-amber-500/40 bg-amber-500/10'
                                                      )}
                                                    >
                                                      <p
                                                        className={cn(
                                                          'font-medium',
                                                          mirrorWarnings.length +
                                                            genWarnings.length >
                                                            0
                                                            ? 'text-destructive'
                                                            : 'text-amber-700 dark:text-amber-400'
                                                        )}
                                                      >
                                                        {t(
                                                          'dashboard.myLaunch.scriptMissingTitle',
                                                          'Roteiro não foi gerado ou veio vazio'
                                                        )}
                                                      </p>
                                                      <p className="text-foreground-subtle text-xs">
                                                        {t(
                                                          'dashboard.myLaunch.scriptMissingHint',
                                                          'Se o provedor de IA estiver no limite (ex.: erro 429), a modelagem pela transcrição pode falhar — o sistema tenta um roteiro alternativo. Toque em «Regenerar roteiro» ou aguarde alguns minutos.'
                                                        )}
                                                      </p>
                                                      {(mirrorWarnings.length > 0 ||
                                                        genWarnings.length > 0) && (
                                                        <ul className="list-disc pl-4 text-xs text-muted-foreground space-y-1 max-h-40 overflow-y-auto">
                                                          {[...mirrorWarnings, ...genWarnings].map(
                                                            (w, wi) => (
                                                              <li key={wi}>
                                                                {sanitizeDisplayText(w)}
                                                              </li>
                                                            )
                                                          )}
                                                        </ul>
                                                      )}
                                                    </div>
                                                  )}

                                                  {/* Roteiro sempre em 4 blocos (Gancho → Fechamento) */}
                                                  {hasScriptText && scriptBlocks && (
                                                    <div className="space-y-2">
                                                      {SCRIPT_BLOCK_MARKERS.map((marker) => {
                                                        const content = scriptBlocks[marker];
                                                        const cfg = SCRIPT_BLOCK_CONFIG[marker];
                                                        return (
                                                          <div
                                                            key={marker}
                                                            className={cn(
                                                              'rounded-lg border p-3',
                                                              cfg.bg,
                                                              cfg.border
                                                            )}
                                                          >
                                                            <p
                                                              className={cn(
                                                                'text-xs font-semibold mb-1',
                                                                cfg.color
                                                              )}
                                                            >
                                                              {cfg.emoji} {cfg.label}
                                                            </p>
                                                            <p className="text-sm text-foreground whitespace-pre-wrap min-h-5">
                                                              {content?.trim()
                                                                ? sanitizeDisplayText(content)
                                                                : t(
                                                                    'dashboard.myLaunch.scriptBlockEmpty',
                                                                    '—'
                                                                  )}
                                                            </p>
                                                          </div>
                                                        );
                                                      })}
                                                    </div>
                                                  )}

                                                </>
                                              ) : null}
                                            </TabsContent>
                                          );
                                        })}
                                      </Tabs>
                                    </div>
                                  </div>
                                )}
                                {isVideoExecution && !planDay && data?.content_plan_id && (
                                  <p className="mt-2 text-sm text-foreground-subtle">
                                    {planDaysLoadFailed
                                      ? t(
                                          'dashboard.myLaunch.planNoScripts',
                                          'Plano sem roteiros. Crie o plano novamente.'
                                        )
                                      : t(
                                          'dashboard.myLaunch.loadingScripts',
                                          'Carregando roteiros…'
                                        )}
                                  </p>
                                )}
                                {isVideoExecution && !data?.content_plan_id && (
                                  <p className="mt-2 text-sm text-foreground-subtle">
                                    {t(
                                      'dashboard.myLaunch.createPlanToUnlock',
                                      'Crie seu plano no card acima para desbloquear a geração de ideias e roteiros por dia.'
                                    )}
                                  </p>
                                )}
                                {isDay6Channels &&
                                  (() => {
                                    const optIds = data?.optimizer_channel_ids ?? [];
                                    const useFilter = optIds.length > 0;
                                    const channelsForLaunch = useFilter
                                      ? trackedChannels.filter((ch) => optIds.includes(ch.id))
                                      : trackedChannels;
                                    return (
                                      <div className="mt-3 rounded-lg border border-border bg-surface p-3 text-sm space-y-3">
                                        {trackedChannels.length > 0 ? (
                                          <>
                                            <p className="font-medium text-foreground flex items-center gap-2">
                                              <Users className="size-4 text-brand" />
                                              {useFilter
                                                ? t(
                                                    'dashboard.myLaunch.channelsForThisLaunch',
                                                    '{{count}} canal(is) para este lançamento'
                                                  ).replace(
                                                    '{{count}}',
                                                    String(channelsForLaunch.length)
                                                  )
                                                : t(
                                                    'dashboard.myLaunch.channelsInTrackerGlobal',
                                                    '{{count}} canal(is) no Rastreador (todos usados)'
                                                  ).replace(
                                                    '{{count}}',
                                                    String(trackedChannels.length)
                                                  )}
                                            </p>
                                            <div className="flex flex-wrap gap-3">
                                              {channelsForLaunch.slice(0, 10).map((ch) => (
                                                <div
                                                  key={ch.id}
                                                  className="flex items-center gap-2 rounded-lg border border-border bg-surface-raised p-2 min-w-0 max-w-[220px]"
                                                >
                                                  <div className="size-10 shrink-0 overflow-hidden rounded-full bg-muted">
                                                    {ch.thumbnail_url ? (
                                                      <img
                                                        src={ch.thumbnail_url}
                                                        alt=""
                                                        className="size-10 object-cover"
                                                      />
                                                    ) : (
                                                      <div className="flex size-10 items-center justify-center text-muted-foreground">
                                                        <Users className="size-5" />
                                                      </div>
                                                    )}
                                                  </div>
                                                  <div className="min-w-0 flex-1 w-full">
                                                    <p className="truncate font-medium text-foreground">
                                                      {ch.title || ch.custom_url || ch.id}
                                                    </p>
                                                    {(ch.sub_count != null ||
                                                      ch.video_count != null) && (
                                                      <p className="text-xs text-foreground-subtle">
                                                        {ch.sub_count != null
                                                          ? `${(ch.sub_count / 1000).toFixed(1)}K inscritos`
                                                          : ''}
                                                        {ch.sub_count != null &&
                                                        ch.video_count != null
                                                          ? ' · '
                                                          : ''}
                                                        {ch.video_count != null
                                                          ? `${ch.video_count} vídeos`
                                                          : ''}
                                                      </p>
                                                    )}
                                                  </div>
                                                </div>
                                              ))}
                                            </div>
                                            {channelsForLaunch.length > 10 && (
                                              <p className="text-xs text-foreground-subtle">
                                                {t(
                                                  'dashboard.myLaunch.moreChannels',
                                                  '+ {{count}} mais'
                                                ).replace(
                                                  '{{count}}',
                                                  String(channelsForLaunch.length - 10)
                                                )}
                                              </p>
                                            )}
                                            <div className="flex flex-wrap gap-2">
                                              {launchId && (
                                                <Button
                                                  type="button"
                                                  size="sm"
                                                  variant="outline"
                                                  onClick={() => {
                                                    const ids =
                                                      (data?.optimizer_channel_ids ?? []).length > 0
                                                        ? data!.optimizer_channel_ids!
                                                        : trackedChannels.map((c) => c.id);
                                                    setSelectedOptimizerChannelIds([...ids]);
                                                    setOptimizerChannelsModalOpen(true);
                                                  }}
                                                >
                                                  {t(
                                                    'dashboard.myLaunch.selectChannelsForOptimizer',
                                                    'Selecionar canais para otimização'
                                                  )}
                                                </Button>
                                              )}
                                              <Link
                                                href={
                                                  task.action_route ??
                                                  '/dashboard/channel-discovery'
                                                }
                                              >
                                                <Button type="button" size="sm" variant="outline">
                                                  {task.action_label ??
                                                    t(
                                                      'dashboard.myLaunch.goToDiscovery',
                                                      'Ir para Descoberta'
                                                    )}
                                                </Button>
                                              </Link>
                                            </div>
                                          </>
                                        ) : (
                                          <>
                                            <p className="text-foreground-subtle">
                                              {t(
                                                'dashboard.myLaunch.noChannelsInTracker',
                                                'Nenhum canal no Rastreador ainda. Use a Descoberta de Canais para adicionar canais do seu nicho; depois você poderá criar seu plano e gerar ideias por dia.'
                                              )}
                                            </p>
                                            <Link
                                              href={
                                                task.action_route ?? '/dashboard/channel-discovery'
                                              }
                                            >
                                              <Button type="button" size="sm">
                                                {t(
                                                  'dashboard.myLaunch.goToChannelDiscovery',
                                                  'Ir para Descoberta de Canais'
                                                )}
                                              </Button>
                                            </Link>
                                          </>
                                        )}
                                      </div>
                                    );
                                  })()}
                                {isDay2Niche && (
                                  <div className="mt-3 rounded-lg border border-border bg-surface p-3 text-sm space-y-3">
                                    {(nicheStatus?.selected_niche ||
                                      nicheStatus?.selected_subniche) && (
                                      <div className="flex flex-wrap items-center gap-2">
                                        <p className="text-foreground">
                                          <span className="font-medium">
                                            {t('dashboard.myLaunch.yourNiche', 'Seu nicho:')}
                                          </span>{' '}
                                          {nicheStatus.selected_subniche
                                            ? `${translateNicheName(nicheStatus.selected_niche ?? '')} → ${translateNicheName(nicheStatus.selected_subniche)}`
                                            : translateNicheName(nicheStatus.selected_niche ?? '')}
                                        </p>
                                        <Link
                                          href={
                                            launchId
                                              ? `/dashboard/starter-wizard?launch_id=${launchId}`
                                              : '/dashboard/starter-wizard'
                                          }
                                        >
                                          <Button type="button" variant="outline" size="sm">
                                            {t('dashboard.myLaunch.changeNiche', 'Alterar nicho')}
                                          </Button>
                                        </Link>
                                      </div>
                                    )}
                                    {nicheIntelligence ? (
                                      <>
                                        {nicheIntelligence.rpm_benchmark != null &&
                                          nicheIntelligence.rpm_benchmark > 0 && (
                                            <div className="text-foreground-subtle">
                                              <span className="font-medium text-foreground">
                                                {t(
                                                  'starterExt.typicalRpm',
                                                  'RPM típico neste nicho:'
                                                )}
                                              </span>{' '}
                                              <Badge variant="secondary">
                                                ${nicheIntelligence.rpm_benchmark.toFixed(2)} / 1k
                                                views
                                              </Badge>
                                            </div>
                                          )}
                                        {nicheIntelligence.example_channels.length > 0 && (
                                          <>
                                            <p className="font-medium text-foreground">
                                              {t(
                                                'myLaunchExt.referenceChannels',
                                                'Canais de referência'
                                              )}
                                            </p>
                                            <ul className="flex flex-wrap gap-2">
                                              {nicheIntelligence.example_channels
                                                .slice(0, 5)
                                                .map((c, i) => (
                                                  <li key={i}>
                                                    <a
                                                      href={typeof c === 'string' ? c : c.url}
                                                      target="_blank"
                                                      rel="noopener noreferrer"
                                                      className="inline-flex items-center gap-1 rounded bg-muted px-2 py-0.5 text-xs text-foreground hover:bg-accent"
                                                    >
                                                      <ExternalLink className="size-3" />
                                                      {typeof c === 'object' && c.name
                                                        ? c.name
                                                        : t(
                                                            'starterExt.channelLabel',
                                                            'Canal {{n}}'
                                                          ).replace('{{n}}', String(i + 1))}
                                                    </a>
                                                  </li>
                                                ))}
                                            </ul>
                                          </>
                                        )}
                                      </>
                                    ) : (
                                      <>
                                        <p className="text-foreground-subtle">
                                          {t(
                                            'myLaunchExt.rpmChannelsHint',
                                            'Para ver RPM e canais de referência do seu nicho, escolha um no Starter AI.'
                                          )}
                                        </p>
                                        <Link
                                          href={
                                            launchId
                                              ? `/dashboard/starter-wizard?launch_id=${launchId}`
                                              : '/dashboard/starter-wizard'
                                          }
                                        >
                                          <Button type="button" size="sm">
                                            {t('myLaunchExt.chooseNicheStarter', 'Escolher Nicho')}
                                          </Button>
                                        </Link>
                                      </>
                                    )}
                                  </div>
                                )}
                                {!isLocked &&
                                  !isVideoExecution &&
                                  (task.action_label || task.action_type === 'confirm') &&
                                  task.task_id !== 'day_1_niche' &&
                                  task.task_id !== 'day_2_niche' &&
                                  task.task_id !== 'day_6_optimize' && (
                                    <div className="mt-3">
                                      {task.action_route ? (
                                        <Link
                                          href={
                                            task.action_route === '/dashboard/video-explorer' &&
                                            data?.launch_id
                                              ? `${task.action_route}?launch_id=${data.launch_id}`
                                              : task.action_route
                                          }
                                        >
                                          <Button type="button" variant="outline" size="sm">
                                            {task.action_label}
                                          </Button>
                                        </Link>
                                      ) : task.action_url ? (
                                        <Button
                                          type="button"
                                          variant="outline"
                                          size="sm"
                                          onClick={() => window.open(task.action_url, '_blank')}
                                        >
                                          {task.action_label}
                                          <ExternalLink className="ml-1 size-3.5" />
                                        </Button>
                                      ) : null}
                                    </div>
                                  )}
                                {!isLocked && isDay2Niche && (nicheIntelligence || nicheStatus) && (
                                  <div className="mt-3">
                                    <Button
                                      type="button"
                                      variant="outline"
                                      size="sm"
                                      onClick={() => handleTaskToggle(task)}
                                      disabled={
                                        updating === task.task_id ||
                                        (!isCompleted && !hasNicheChosen)
                                      }
                                    >
                                      {task.status === 'completed'
                                        ? t('dashboard.myLaunch.undo', 'Desfazer')
                                        : t(
                                            'dashboard.myLaunch.confirmNiche',
                                            'Confirmar meu nicho'
                                          )}
                                    </Button>
                                  </div>
                                )}
                              </>
                            )}
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </section>
            ))}
          </div>
        ) : (
          <p className="text-foreground-subtle">
            {t('myLaunchExt.roadmapLoadFailed', 'Não foi possível carregar o roadmap.')}
          </p>
        )}
      </div>

      <Dialog
        open={editModalOpen}
        onOpenChange={setEditModalOpen}
        title={t('myLaunchExt.editLaunch', 'Editar lançamento')}
        description={t(
          'myLaunchExt.editLaunchDesc',
          'Altere o nome ou outros dados do lançamento.'
        )}
        loading={isUpdatingLaunch}
        preventCloseOnLoading
      >
        <div className="space-y-4">
          <div>
            <label
              htmlFor="edit-launch-name-my"
              className="block text-sm font-medium text-foreground mb-1"
            >
              {t('myLaunchExt.launchName', 'Nome do lançamento')}
            </label>
            <Input
              id="edit-launch-name-my"
              type="text"
              placeholder={t('myLaunchExt.launchNamePlaceholder', 'Ex: Canal de Tecnologia')}
              value={editLaunchName}
              onChange={(e) => setEditLaunchName(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleConfirmEditLaunch()}
              disabled={isUpdatingLaunch}
              maxLength={200}
              className="w-full"
            />
          </div>
          <div>
            <label
              className="block text-sm font-medium text-foreground mb-1"
              title={t(
                'myLaunchExt.tooltipKeyword',
                'Ative para pesquisar tendências diretamente no mercado americano e encontrar nichos de alto CPM.'
              )}
            >
              {t('myLaunchExt.targetMarket', 'Mercado alvo')}
            </label>
            <Select
              value={editTargetMarket}
              onValueChange={(v) => setEditTargetMarket(v as 'BR' | 'GLOBAL')}
              disabled={isUpdatingLaunch}
            >
              <SelectTrigger className="h-9 w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent position="popper" className="z-100">
                <SelectItem value="BR">
                  {t('myLaunchExt.marketNational', 'BR — tendências e volume no Brasil')}
                </SelectItem>
                <SelectItem value="GLOBAL">
                  {t('myLaunchExt.marketGlobal', 'Global — tendências EUA/UK (CPM típico mais alto)')}
                </SelectItem>
              </SelectContent>
            </Select>
            <p className="mt-1 text-xs text-muted-foreground">
              {t(
                'myLaunchExt.marketHint',
                'O mercado define as fontes de tendências; o idioma do roteiro é escolhido abaixo.'
              )}
            </p>
          </div>
          <div>
            <label
              htmlFor="edit-script-locale-my"
              className="block text-sm font-medium text-foreground mb-1"
            >
              {t('myLaunchExt.scriptLocaleLabel', 'Idioma dos roteiros (geração por IA)')}
            </label>
            <Select
              value={editScriptLocale}
              onValueChange={(v) => setEditScriptLocale(v as ChannelScriptLocale)}
              disabled={isUpdatingLaunch}
            >
              <SelectTrigger id="edit-script-locale-my" className="h-9 w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent position="popper" className="z-100">
                {scriptLocaleOptions.map((o) => (
                  <SelectItem key={o.value} value={o.value}>
                    {o.label} ({o.value})
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setEditModalOpen(false)}
              disabled={isUpdatingLaunch}
            >
              {t('common.cancel', 'Cancelar')}
            </Button>
            <Button
              type="button"
              onClick={handleConfirmEditLaunch}
              disabled={isUpdatingLaunch || !editLaunchName.trim()}
              className="gap-2"
            >
              {isUpdatingLaunch ? <Loader2 className="size-4 animate-spin" /> : null}
              {t('common.save', 'Salvar')}
            </Button>
          </div>
        </div>
      </Dialog>

      <Dialog
        open={createModalOpen}
        onOpenChange={setCreateModalOpen}
        title={t('myLaunchExt.createNewLaunch', 'Criar novo lançamento')}
        description={t(
          'myLaunchExt.createNewLaunchDesc',
          'Crie um lançamento vazio ou informe um canal para importar nicho e otimizador automaticamente.'
        )}
        loading={isResettingLaunch}
        preventCloseOnLoading
      >
        <div className="space-y-4">
          <div>
            <label
              htmlFor="launch-channel-my"
              className="block text-sm font-medium text-foreground mb-1"
            >
              {t('myLaunchExt.launchChannelOptional', 'Canal do YouTube (opcional)')}
            </label>
            <Input
              id="launch-channel-my"
              type="text"
              placeholder={t('myLaunchExt.launchChannelPlaceholder', 'Ex: https://www.youtube.com/@CazeTV')}
              value={newLaunchChannel}
              onChange={(e) => setNewLaunchChannel(e.target.value)}
              disabled={isResettingLaunch}
              className="w-full"
            />
          </div>
          <div>
            <label
              htmlFor="launch-name-my"
              className="block text-sm font-medium text-foreground mb-1"
            >
              {t('myLaunchExt.launchName', 'Nome do lançamento')}
            </label>
            <Input
              id="launch-name-my"
              type="text"
              placeholder={t('myLaunchExt.launchNamePlaceholder', 'Ex: Canal de Tecnologia')}
              value={newLaunchName}
              onChange={(e) => setNewLaunchName(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleConfirmCreateNewLaunch()}
              disabled={isResettingLaunch}
              maxLength={200}
              className="w-full"
            />
          </div>
          <div>
            <label
              className="block text-sm font-medium text-foreground mb-1"
              title={t(
                'myLaunchExt.tooltipKeyword',
                'Ative para pesquisar tendências diretamente no mercado americano e encontrar nichos de alto CPM.'
              )}
            >
              {t('myLaunchExt.targetMarket', 'Mercado alvo')}
            </label>
            <Select
              value={newLaunchTargetMarket}
              onValueChange={(v) => setNewLaunchTargetMarket(v as 'BR' | 'GLOBAL')}
              disabled={isResettingLaunch}
            >
              <SelectTrigger className="h-9 w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent position="popper" className="z-100">
                <SelectItem value="BR">
                  {t('myLaunchExt.marketNational', 'BR — tendências e volume no Brasil')}
                </SelectItem>
                <SelectItem value="GLOBAL">
                  {t('myLaunchExt.marketGlobal', 'Global — tendências EUA/UK (CPM típico mais alto)')}
                </SelectItem>
              </SelectContent>
            </Select>
            <p className="mt-1 text-xs text-muted-foreground">
              {t(
                'myLaunchExt.marketHint',
                'O mercado define as fontes de tendências; o idioma do roteiro é escolhido abaixo.'
              )}
            </p>
          </div>
          <div>
            <label
              htmlFor="new-script-locale-my"
              className="block text-sm font-medium text-foreground mb-1"
            >
              {t('myLaunchExt.scriptLocaleLabel', 'Idioma do canal (roteiros e narração)')}
            </label>
            <Select
              value={newScriptLocale}
              onValueChange={(v) => setNewScriptLocale(v as ChannelScriptLocale)}
              disabled={isResettingLaunch}
            >
              <SelectTrigger id="new-script-locale-my" className="h-9 w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent position="popper" className="z-100">
                {scriptLocaleOptions.map((o) => (
                  <SelectItem key={o.value} value={o.value}>
                    {o.label} ({o.value})
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setCreateModalOpen(false)}
              disabled={isResettingLaunch}
            >
              {t('common.cancel', 'Cancelar')}
            </Button>
            <Button
              type="button"
              onClick={handleConfirmCreateNewLaunch}
              disabled={isResettingLaunch}
              className="gap-2"
            >
              {isResettingLaunch ? <Loader2 className="size-4 animate-spin" /> : null}
              {t('myLaunchExt.createAndContinue', 'Criar e continuar')}
            </Button>
          </div>
        </div>
      </Dialog>

      <Dialog
        open={resetConfirmOpen}
        onOpenChange={setResetConfirmOpen}
        title={t('myLaunchExt.resetLaunchConfirmTitle', 'Resetar lançamento?')}
        description={t(
          'myLaunchExt.resetLaunchConfirmDesc',
          'Todas as etapas preenchidas serão apagadas (nicho, plano, progresso). Você poderá recomeçar do zero.'
        )}
        loading={isResettingLaunch}
        preventCloseOnLoading
      >
        <div className="flex justify-end gap-2">
          <Button
            type="button"
            variant="outline"
            onClick={() => setResetConfirmOpen(false)}
            disabled={isResettingLaunch}
          >
            {t('common.cancel', 'Cancelar')}
          </Button>
          <Button
            type="button"
            variant="outline"
            onClick={handleConfirmResetLaunch}
            disabled={isResettingLaunch}
            className="gap-2 border-destructive text-destructive hover:bg-destructive/10"
          >
            {isResettingLaunch ? <Loader2 className="size-4 animate-spin" /> : null}
            {t('myLaunchExt.resetLaunchConfirm', 'Sim, resetar')}
          </Button>
        </div>
      </Dialog>

      <Dialog
        open={optimizerChannelsModalOpen}
        onOpenChange={setOptimizerChannelsModalOpen}
        title={t(
          'dashboard.myLaunch.selectChannelsForOptimizerTitle',
          'Canais para otimização deste lançamento'
        )}
        description={t(
          'dashboard.myLaunch.selectChannelsForOptimizerDesc',
          'Marque os canais que a IA usará para gerar sua estratégia. Se nenhum for marcado, todos os canais do Rastreador serão usados.'
        )}
      >
        <div className="space-y-3 max-h-[60vh] overflow-y-auto">
          {trackedChannels.length === 0 ? (
            <p className="text-sm text-foreground-subtle">
              {t(
                'dashboard.myLaunch.noChannelsInTracker',
                'Nenhum canal no Rastreador ainda. Use a Descoberta de Canais para adicionar canais.'
              )}
            </p>
          ) : (
            <>
              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => setSelectedOptimizerChannelIds(trackedChannels.map((c) => c.id))}
                >
                  {t('dashboard.myLaunch.selectAll', 'Marcar todos')}
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => setSelectedOptimizerChannelIds([])}
                >
                  {t('dashboard.myLaunch.selectNone', 'Desmarcar todos')}
                </Button>
              </div>
              <ul className="space-y-2">
                {trackedChannels.map((ch) => (
                  <li
                    key={ch.id}
                    className="flex items-center gap-2 rounded border border-border p-2"
                  >
                    <input
                      type="checkbox"
                      id={`opt-ch-${ch.id}`}
                      checked={selectedOptimizerChannelIds.includes(ch.id)}
                      onChange={(e) => {
                        if (e.target.checked) {
                          setSelectedOptimizerChannelIds((prev) => [...prev, ch.id]);
                        } else {
                          setSelectedOptimizerChannelIds((prev) =>
                            prev.filter((id) => id !== ch.id)
                          );
                        }
                      }}
                      className="h-4 w-4 rounded border-border"
                    />
                    <label
                      htmlFor={`opt-ch-${ch.id}`}
                      className="flex-1 min-w-0 cursor-pointer flex items-center gap-2"
                    >
                      <div className="size-8 shrink-0 overflow-hidden rounded-full bg-muted">
                        {ch.thumbnail_url ? (
                          <img src={ch.thumbnail_url} alt="" className="size-8 object-cover" />
                        ) : (
                          <div className="flex size-8 items-center justify-center text-muted-foreground">
                            <Users className="size-4" />
                          </div>
                        )}
                      </div>
                      <span className="truncate font-medium text-foreground">
                        {ch.title || ch.custom_url || ch.id}
                      </span>
                      {(ch.sub_count != null || ch.video_count != null) && (
                        <span className="text-xs text-foreground-subtle shrink-0">
                          {ch.sub_count != null ? `${(ch.sub_count / 1000).toFixed(1)}K` : ''}
                          {ch.sub_count != null && ch.video_count != null ? ' · ' : ''}
                          {ch.video_count != null ? `${ch.video_count} vídeos` : ''}
                        </span>
                      )}
                    </label>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
        <div className="flex justify-end gap-2 mt-4">
          <Button
            type="button"
            variant="outline"
            onClick={() => setOptimizerChannelsModalOpen(false)}
            disabled={savingOptimizerChannels}
          >
            {t('common.cancel', 'Cancelar')}
          </Button>
          <Button
            type="button"
            disabled={trackedChannels.length === 0 || savingOptimizerChannels}
            onClick={async () => {
              if (!launchId) return;
              setSavingOptimizerChannels(true);
              try {
                const payload =
                  selectedOptimizerChannelIds.length === trackedChannels.length
                    ? []
                    : selectedOptimizerChannelIds;
                await updateLaunch(launchId, { optimizer_channel_ids: payload });
                const fresh = await getLaunchRoadmap();
                setData(fresh);
                setOptimizerChannelsModalOpen(false);
              } catch (err) {
                console.error(err);
              } finally {
                setSavingOptimizerChannels(false);
              }
            }}
          >
            {savingOptimizerChannels ? <Loader2 className="size-4 animate-spin" /> : null}
            {t('common.save', 'Salvar')}
          </Button>
        </div>
      </Dialog>

      {/* Modal de upgrade ao atingir limite de slots */}
      <UpgradeModal
        open={upgradeModalOpen}
        onClose={() => setUpgradeModalOpen(false)}
        limitInfo={upgradeLimitInfo}
        onArchive={() => {
          // Rola para a lista de lançamentos onde o usuário pode arquivar
          const el = document.getElementById('launches-list');
          if (el) el.scrollIntoView({ behavior: 'smooth' });
        }}
      />
    </DashboardShell>
  );
}

export default function MyLaunchPage() {
  return (
    <Suspense
      fallback={
        <DashboardShell>
          <div className="flex min-h-[50vh] items-center justify-center">
            <Loader2 className="size-8 animate-spin text-muted-foreground" />
          </div>
        </DashboardShell>
      }
    >
      <MyLaunchPageContent />
    </Suspense>
  );
}
