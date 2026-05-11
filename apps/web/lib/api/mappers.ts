import { BGM_LIBRARY, type StitchBgmChoice } from '@/lib/api/constants';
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
