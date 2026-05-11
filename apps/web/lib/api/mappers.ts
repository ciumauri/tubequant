import { BGM_LIBRARY, type StitchBgmChoice } from '@/lib/api/constants';
import { parseTimeLabelToStartEndSeconds } from '@/lib/stitch-time-label';
import type {
  RenderStitchCueInput,
  RenderStitchRequestBody,
  StitchSubtitleStyle,
} from '@/lib/api/starter';

/**
 * Um beat na timeline do Kit → um segmento do stitch (visual + fatia da narração).
 */
export interface KitStitchBeatInput {
  /** Segundos desde o início do MP3 de narração (timeline global). */
  startTime: number;
  duration: number;
  visualUrl: string;
  text?: string;
  cues?: RenderStitchCueInput[];
}

/**
 * Traduz o estado do Kit para ``POST /api/video/render-stitch``.
 *
 * - O mesmo ``globalNarrationSource`` (URL/path relativo) é enviado em todos os beats;
 *   ``audio_start_sec`` + ``duration_sec`` definem a fatia no FFmpeg.
 * - BGM opcional via ``bgmKey`` (constantes em ``constants.ts``).
 */
/** Linha do guia já com ``visualUrl`` resolvido pelo Kit (orquestrador de assets). */
export interface GuideRowForStitch {
  timeLabel: string;
  visualUrl: string;
  /** Texto para burn-in / legenda (equivale a ``narrationText`` no guia). */
  narrationText?: string;
  cues?: RenderStitchCueInput[];
}

export interface GuideRowsToStitchOptions {
  narrationUrl: string;
  style: StitchSubtitleStyle;
  bgmKey: StitchBgmChoice;
  /** Duração real do MP3 (s); corta o último beat para não ultrapassar o ficheiro. */
  totalNarrationDurationSec?: number;
  /** Mínimo por beat após clamp (default 0.1). */
  minDurationSec?: number;
}

/**
 * Converte linhas do guia (timeLabels + visuais) em payload do stitch.
 * Timeline **0-based**: o primeiro ``start`` absoluto vira offset; ``audio_start_sec`` é relativo ao início da narração exportada.
 */
export function guideRowsToKitStitchBeats(
  rows: GuideRowForStitch[] | null | undefined,
  options: GuideRowsToStitchOptions
): RenderStitchRequestBody | null {
  if (!rows?.length) return null;

  const first = parseTimeLabelToStartEndSeconds(rows[0]!.timeLabel);
  if (!first) {
    throw new Error(
      `TimeLabel inválido na primeira linha do guia: ${JSON.stringify(rows[0]?.timeLabel)}`
    );
  }
  const globalOffset = first.start;

  const minDur = options.minDurationSec ?? 0.1;
  const cap = options.totalNarrationDurationSec;

  const beats: KitStitchBeatInput[] = [];

  for (let i = 0; i < rows.length; i++) {
    const row = rows[i]!;
    const parsed = parseTimeLabelToStartEndSeconds(row.timeLabel);
    if (!parsed) {
      throw new Error(`TimeLabel inválido (linha ${i}): ${JSON.stringify(row.timeLabel)}`);
    }

    const relativeStart = Math.max(0, parsed.start - globalOffset);
    let duration = parsed.end - parsed.start;
    if (!Number.isFinite(duration) || duration <= 0) {
      duration = minDur;
    }

    if (cap != null && Number.isFinite(cap) && cap > 0) {
      if (relativeStart >= cap) {
        throw new Error(
          `Beat ${i}: audio_start_sec (${relativeStart.toFixed(3)}s) está além da narração (${cap}s).`
        );
      }
      const maxDur = cap - relativeStart;
      duration = Math.min(duration, maxDur);
    }

    if (duration < minDur) {
      if (cap != null && Number.isFinite(cap) && cap > 0 && relativeStart + minDur > cap) {
        duration = Math.max(0, cap - relativeStart);
      } else {
        duration = minDur;
      }
    }

    if (duration <= 0) {
      throw new Error(
        `Beat ${i}: sem duração de áudio disponível após clamp (narração ou timeLabel).`
      );
    }

    const visual = (row.visualUrl || '').trim();
    if (!visual) {
      throw new Error(`Beat ${i}: visualUrl vazio — resolva o asset antes do stitch.`);
    }

    const text = (row.narrationText ?? '').trim() || undefined;
    const cues = row.cues && row.cues.length > 0 ? row.cues : undefined;

    beats.push({
      startTime: relativeStart,
      duration,
      visualUrl: visual,
      text,
      cues,
    });
  }

  return buildKitStitchPayload(beats, options.narrationUrl, {
    style: options.style,
    bgmKey: options.bgmKey,
  });
}

export function buildKitStitchPayload(
  beats: KitStitchBeatInput[],
  globalNarrationSource: string,
  options: { style: StitchSubtitleStyle; bgmKey: StitchBgmChoice }
): RenderStitchRequestBody {
  const narration = globalNarrationSource.trim();
  if (!narration) {
    throw new Error('Narração vazia: globalNarrationSource é obrigatório para o stitch.');
  }
  if (!beats.length) {
    throw new Error('Lista de beats vazia.');
  }

  const background_music =
    options.bgmKey !== 'NONE'
      ? { source: BGM_LIBRARY[options.bgmKey], volume: 0.15, ducking: true as const }
      : undefined;

  return {
    burn_subtitles: true,
    subtitle_style: options.style,
    background_music,
    segments: beats.map((beat, index) => ({
      index,
      audio_path: narration,
      audio_start_sec: beat.startTime,
      duration_sec: beat.duration,
      visual_path: beat.visualUrl.trim(),
      subtitle_text: beat.text?.trim() || undefined,
      cues: beat.cues && beat.cues.length > 0 ? beat.cues : undefined,
    })),
  };
}
