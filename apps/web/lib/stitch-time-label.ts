/**
 * Parser de timeLabel alinhado ao Guia Viral (``kit-viral-dashboard``).
 * Formato: ``mm:ss-mm:ss`` (travessão normalizado; decimais no fim do intervalo).
 */
export function parseTimeLabelToStartEndSeconds(
  timeLabel: string
): { start: number; end: number } | null {
  const s0 = (timeLabel || '').trim().replace(/[–—]/g, '-');
  const m = s0.match(/(\d{1,2}):(\d{1,2}(?:\.\d+)?)\s*-\s*(\d{1,2}):(\d{1,2}(?:\.\d+)?)/);
  if (!m) return null;
  const start = parseInt(m[1]!, 10) * 60 + Math.round(parseFloat(m[2]!));
  const end = parseInt(m[3]!, 10) * 60 + Math.round(parseFloat(m[4]!));
  if (!Number.isFinite(start) || !Number.isFinite(end)) return null;
  if (end <= start) return { start, end: start + 1 };
  return { start, end };
}
