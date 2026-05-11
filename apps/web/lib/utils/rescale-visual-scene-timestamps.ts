/**
 * Reescala timestamps das cenas do Motor F para a duração real do áudio (MP3),
 * espelhando `rescale_visual_scenes_timestamps_to_total_duration` na API.
 */
import { parseTimeLabelToStartEndSeconds } from '@/lib/stitch-time-label';

function formatMmSsRange(startSec: number, endSec: number): string {
  const sm = Math.floor(startSec / 60);
  const ss = Math.floor(startSec % 60);
  const em = Math.floor(endSec / 60);
  const es = Math.floor(endSec % 60);
  return `${sm}:${String(ss).padStart(2, '0')}-${em}:${String(es).padStart(2, '0')}`;
}

export type SceneRowWithTimestamp = {
  timestamp_estimated: string;
};

export function rescaleVisualSceneTimestamps<T extends SceneRowWithTimestamp>(
  scenes: T[],
  targetTotalSec: number
): T[] {
  if (targetTotalSec <= 1 || !scenes.length) {
    return scenes.map((s) => ({ ...s }));
  }

  const bounds: { start: number; end: number }[] = [];
  for (const row of scenes) {
    const p = parseTimeLabelToStartEndSeconds(row.timestamp_estimated);
    if (p) {
      bounds.push(p);
    } else {
      bounds.push({ start: 0, end: 0 });
    }
  }

  const minS = Math.min(...bounds.map((b) => b.start));
  const maxE = Math.max(...bounds.map((b) => b.end));
  const span = maxE - minS;
  const n = scenes.length;

  if (span <= 0) {
    const chunk = targetTotalSec / Math.max(1, n);
    return scenes.map((row, i) => {
      const ns = Math.round(i * chunk * 1000) / 1000;
      const ne =
        i === n - 1
          ? targetTotalSec
          : Math.round((i + 1) * chunk * 1000) / 1000;
      return {
        ...row,
        timestamp_estimated: formatMmSsRange(ns, ne),
      };
    });
  }

  const scale = targetTotalSec / span;
  return scenes.map((row, i) => {
    const { start: a, end: b } = bounds[i]!;
    const ns = (a - minS) * scale;
    const ne = (b - minS) * scale;
    return {
      ...row,
      timestamp_estimated: formatMmSsRange(ns, ne),
    };
  });
}
