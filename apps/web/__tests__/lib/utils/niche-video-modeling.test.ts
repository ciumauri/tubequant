import {
  DAY1_OUTLIER_FAVORITES_REQUIRED,
  NICHE_MODEL_VIDEO_COUNT_MAX,
  NICHE_MODEL_VIDEO_COUNT_MIN,
  getTargetDurationRangeForNicheNames,
  selectTopVideosForNicheModeling,
} from '@/lib/utils/niche-video-modeling';

describe('niche-video-modeling', () => {
  it('exporta constantes alinhadas à validação Dia 1', () => {
    expect(NICHE_MODEL_VIDEO_COUNT_MIN).toBe(6);
    expect(NICHE_MODEL_VIDEO_COUNT_MAX).toBe(10);
    expect(DAY1_OUTLIER_FAVORITES_REQUIRED).toBe(6);
  });

  describe('getTargetDurationRangeForNicheNames', () => {
    const cases: Array<[string, string | undefined, { minSec: number; maxSec: number }]> = [
      ['Shorts verticais', undefined, { minSec: 15, maxSec: 120 }],
      ['Canal de notícias', 'Política', { minSec: 120, maxSec: 1200 }],
      ['Música e covers', undefined, { minSec: 90, maxSec: 600 }],
      ['Gaming stream', undefined, { minSec: 480, maxSec: 10800 }],
      ['Curso online', 'aprenda rápido', { minSec: 360, maxSec: 3600 }],
      ['Tech review', 'smartphone', { minSec: 240, maxSec: 1800 }],
      ['Vlog rotina', undefined, { minSec: 300, maxSec: 1200 }],
      ['ASMR sleep', undefined, { minSec: 600, maxSec: 14_400 }],
      ['True crime mystery', undefined, { minSec: 480, maxSec: 3600 }],
      ['Nicho genérico', undefined, { minSec: 300, maxSec: 2400 }],
    ];

    it.each(cases)('%s (+ %s) → faixa esperada', (niche, sub, expected) => {
      expect(getTargetDurationRangeForNicheNames(niche, sub)).toEqual(expected);
    });

    it('combina nicho e subnicho no texto de matching', () => {
      expect(getTargetDurationRangeForNicheNames('X', 'Shorts')).toEqual({ minSec: 15, maxSec: 120 });
    });
  });

  describe('selectTopVideosForNicheModeling', () => {
    const win = { minSec: 100, maxSec: 500 };

    it('devolve vazio sem vídeos válidos', () => {
      expect(selectTopVideosForNicheModeling([], win, { minCount: 6, maxCount: 10 })).toEqual([]);
      expect(selectTopVideosForNicheModeling([{ id: '' }], win, { minCount: 6, maxCount: 10 })).toEqual([]);
    });

    it('prioriza in-range, depois sem duração, depois fora; ordena por views', () => {
      const videos = [
        { id: 'a', view_count: 100, duration_seconds: 50 },
        { id: 'b', view_count: 900, duration_seconds: 200 },
        { id: 'c', view_count: 500, duration_seconds: 300 },
        { id: 'd', view_count: 800, duration_seconds: null },
        { id: 'e', view_count: 2000, duration_seconds: 10 },
      ];
      const out = selectTopVideosForNicheModeling(videos, win, { minCount: 6, maxCount: 10 });
      expect(out.map((v) => v.id)).toEqual(['b', 'c', 'd', 'e', 'a']);
    });

    it('deduplica por id e respeita maxCount', () => {
      const videos = [
        { id: 'x', view_count: 10, duration_seconds: 200 },
        { id: 'x', view_count: 99, duration_seconds: 200 },
        { id: 'y', view_count: 5, duration_seconds: 200 },
      ];
      const out = selectTopVideosForNicheModeling(videos, win, { minCount: 2, maxCount: 2 });
      expect(out).toHaveLength(2);
      expect(out.every((v) => v.id === 'x' || v.id === 'y')).toBe(true);
    });

    it('quando há poucos vídeos vs minCount, limita ao tamanho real', () => {
      const videos = [
        { id: '1', view_count: 1, duration_seconds: 200 },
        { id: '2', view_count: 2, duration_seconds: 200 },
      ];
      const out = selectTopVideosForNicheModeling(videos, win, { minCount: 6, maxCount: 10 });
      expect(out).toHaveLength(2);
    });
  });
});
