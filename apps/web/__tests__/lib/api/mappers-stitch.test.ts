import { buildKitStitchPayload } from '@/lib/api/mappers';

describe('buildKitStitchPayload', () => {
  it('monta segmentos com audio_start_sec e narração partilhada', () => {
    const body = buildKitStitchPayload(
      [
        { startTime: 0, duration: 2, visualUrl: 'https://x/v0.mp4', text: 'Olá' },
        { startTime: 2, duration: 3, visualUrl: '/api/llm/generated-image/abc', cues: [{ text: 'a', start: 0, end: 1 }] },
      ],
      'narration_async_test.mp3',
      { style: 'viral', bgmKey: 'NONE' }
    );
    expect(body.burn_subtitles).toBe(true);
    expect(body.subtitle_style).toBe('viral');
    expect(body.background_music).toBeUndefined();
    expect(body.segments).toHaveLength(2);
    expect(body.segments[0]).toMatchObject({
      index: 0,
      audio_path: 'narration_async_test.mp3',
      audio_start_sec: 0,
      duration_sec: 2,
      subtitle_text: 'Olá',
    });
    expect(body.segments[0].cues).toBeUndefined();
    expect(body.segments[1]).toMatchObject({
      index: 1,
      audio_path: 'narration_async_test.mp3',
      audio_start_sec: 2,
      duration_sec: 3,
    });
    expect(body.segments[1].cues).toEqual([{ text: 'a', start: 0, end: 1 }]);
  });

  it('injeta BGM quando bgmKey não é NONE', () => {
    const body = buildKitStitchPayload(
      [{ startTime: 0, duration: 1, visualUrl: 'v.mp4' }],
      'n.mp3',
      { style: 'subtitle', bgmKey: 'LOFI_RELAX' }
    );
    expect(body.background_music?.source).toContain('lofi_relax');
    expect(body.background_music?.ducking).toBe(true);
  });

  it('rejeita narração vazia', () => {
    expect(() =>
      buildKitStitchPayload([{ startTime: 0, duration: 1, visualUrl: 'v.mp4' }], '  ', {
        style: 'impact',
        bgmKey: 'NONE',
      })
    ).toThrow(/Narração vazia/);
  });
});
