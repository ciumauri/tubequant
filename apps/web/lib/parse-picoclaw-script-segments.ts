/**
 * Divide o roteiro em segmentos por linha inicial `m:ss-mm:ss` (alinhado ao parse da API / PicoClaw).
 */
export type PicoclawScriptSegment = {
  /** Rótulo tipo `0:00-0:09` */
  label: string;
  body: string;
};

export function splitPicoclawInlineSegments(raw: string): PicoclawScriptSegment[] {
  const text = (raw || '').replace(/\r\n/g, '\n');
  const normalized = text.replace(/\u2013/g, '-').replace(/\u2014/g, '-');
  const lines = normalized.split('\n');
  const head = /^\s*(\d{1,2}:\d{2})\s*-\s*(\d{1,2}:\d{2})\s*(.*)$/;
  type Chunk = { tl: string; lines: string[] };
  let current: Chunk | null = null;
  const chunks: Chunk[] = [];
  for (const line of lines) {
    const m = head.exec(line);
    if (m) {
      if (current) chunks.push(current);
      const tl = `${m[1]}-${m[2]}`;
      const rest = (m[3] || '').trim();
      current = { tl, lines: rest ? [rest] : [] };
    } else if (current) {
      const t = line.trim();
      if (t) current.lines.push(t);
    }
  }
  if (current) chunks.push(current);
  return chunks
    .map(({ tl, lines }) => ({
      label: tl,
      body: lines.join('\n').trim(),
    }))
    .filter((s) => s.body.length > 0);
}
