import { splitPicoclawInlineSegments } from '@/lib/parse-picoclaw-script-segments';

describe('splitPicoclawInlineSegments', () => {
  it('divide por linhas m:ss-mm:ss e junta continuação', () => {
    const s =
      '0:00-0:10 primeira linha\n' +
      'continua no mesmo beat\n' +
      '0:10-0:20 segundo beat curto';
    const out = splitPicoclawInlineSegments(s);
    expect(out).toHaveLength(2);
    expect(out[0].label).toBe('0:00-0:10');
    expect(out[0].body).toContain('primeira linha');
    expect(out[0].body).toContain('continua no mesmo beat');
    expect(out[1].label).toBe('0:10-0:20');
    expect(out[1].body).toContain('segundo beat curto');
  });

  it('devolve vazio sem marcadores', () => {
    expect(splitPicoclawInlineSegments('[GANCHO]\nSó texto')).toHaveLength(0);
  });
});
