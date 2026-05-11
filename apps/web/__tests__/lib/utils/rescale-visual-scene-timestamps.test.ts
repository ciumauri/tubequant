import { rescaleVisualSceneTimestamps } from '@/lib/utils/rescale-visual-scene-timestamps';

describe('rescaleVisualSceneTimestamps', () => {
  it('expande o último intervalo para cobrir a duração alvo', () => {
    const scenes = [
      {
        timestamp_estimated: '0:00-5:00',
        audio_segment: 'a',
        scene_prompt_en: 'p1',
      },
      {
        timestamp_estimated: '5:00-10:00',
        audio_segment: 'b',
        scene_prompt_en: 'p2',
      },
    ];
    const out = rescaleVisualSceneTimestamps(scenes, 615);
    expect(out).toHaveLength(2);
    expect(out[1]!.timestamp_estimated).toContain('10:15');
  });

  it('é idempotente quando o span já coincide com o alvo', () => {
    const scenes = [{ timestamp_estimated: '0:00-5:00', audio_segment: 'x', scene_prompt_en: 'p' }];
    const once = rescaleVisualSceneTimestamps(scenes, 300);
    const twice = rescaleVisualSceneTimestamps(once, 300);
    expect(twice[0]!.timestamp_estimated).toBe(once[0]!.timestamp_estimated);
  });
});
