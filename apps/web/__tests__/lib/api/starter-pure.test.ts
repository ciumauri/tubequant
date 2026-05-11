/**
 * Funções puras / cliente sem efeitos de rede pesados em starter.ts
 */
import {
  buildScriptEngineOptionsFromConfigs,
  getScriptEngineOptions,
  isLlmConfigRowActiveForScript,
  isRetentionValidationResultPayload,
  RetentionValidationError,
  type LlmConfigRowForScriptSelect,
  type RetentionValidationResult,
} from '@/lib/api/starter';

jest.mock('@/lib/api/config', () => ({
  getApiBaseUrl: () => 'http://localhost:8000',
}));

const mockGetStoredToken = jest.fn();
jest.mock('@/lib/api/auth', () => ({
  getStoredToken: () => mockGetStoredToken(),
}));

describe('starter puras / script-engine', () => {
  beforeEach(() => {
    (global.fetch as jest.Mock).mockReset();
    mockGetStoredToken.mockReset();
  });

  describe('isLlmConfigRowActiveForScript', () => {
    it('false explícito / 0', () => {
      expect(isLlmConfigRowActiveForScript({ id: '1', provider: 'x', model: 'm', is_enabled: false })).toBe(false);
      expect(isLlmConfigRowActiveForScript({ id: '1', provider: 'x', model: 'm', is_enabled: 0 })).toBe(false);
    });

    it('true explícito / 1', () => {
      expect(isLlmConfigRowActiveForScript({ id: '1', provider: 'x', model: 'm', is_enabled: true })).toBe(true);
      expect(isLlmConfigRowActiveForScript({ id: '1', provider: 'x', model: 'm', is_enabled: 1 })).toBe(true);
    });

    it('strings off/on', () => {
      expect(isLlmConfigRowActiveForScript({ id: '1', provider: 'x', model: 'm', is_enabled: ' OFF ' })).toBe(false);
      expect(isLlmConfigRowActiveForScript({ id: '1', provider: 'x', model: 'm', is_enabled: 'yes' })).toBe(true);
    });

    it('undefined / ausente → ativo por omissão', () => {
      expect(isLlmConfigRowActiveForScript({ id: '1', provider: 'x', model: 'm' })).toBe(true);
    });
  });

  describe('buildScriptEngineOptionsFromConfigs', () => {
    it('filtra inativos, ordena e numera labels duplicados', () => {
      const rows: LlmConfigRowForScriptSelect[] = [
        { id: 'b', provider: 'groq', model: 'm1', display_name: 'B', is_enabled: false },
        { id: 'a', provider: 'openai', model: '', display_name: 'Same', sort_order: 2 },
        { id: 'c', provider: 'openai', model: '', display_name: 'Same', sort_order: 1 },
      ];
      const out = buildScriptEngineOptionsFromConfigs(rows);
      expect(out.map((o) => o.id)).toEqual(['c', 'a']);
      expect(out[0]!.label).toContain('Same');
      expect(out[1]!.label).toContain('Same');
      expect(out[0]!.label).not.toBe(out[1]!.label);
    });

    it('usa config_name e model no rótulo', () => {
      const rows: LlmConfigRowForScriptSelect[] = [
        { id: '1', provider: 'x', model: 'm', display_name: 'D', config_name: 'Cfg' },
      ];
      const out = buildScriptEngineOptionsFromConfigs(rows);
      expect(out[0]!.label).toContain('Cfg');
    });
  });

  describe('RetentionValidationError', () => {
    const base: RetentionValidationResult = {
      is_valid: false,
      error_codes: ['beat_overflow'],
    };

    it('usa message quando fornecida', () => {
      const e = new RetentionValidationError(base, '  msg fixa  ');
      expect(e.message).toBe('msg fixa');
      expect(e.details).toBe(base);
      expect(e.status).toBe(422);
    });

    it('prioriza error_report e error_codes', () => {
      expect(
        new RetentionValidationError({
          ...base,
          error_report: 'Relatório',
        }).message
      ).toBe('Relatório');
      expect(new RetentionValidationError({ is_valid: false, error_codes: ['a', 'b'] }).message).toBe(
        'a, b'
      );
    });

    it('fallback genérico', () => {
      expect(new RetentionValidationError({ is_valid: false }).message).toMatch(/retenção/);
    });
  });

  describe('isRetentionValidationResultPayload', () => {
    it('rejeita não-objeto / sem is_valid boolean', () => {
      expect(isRetentionValidationResultPayload(null)).toBe(false);
      expect(isRetentionValidationResultPayload({ is_valid: 'yes' })).toBe(false);
    });

    it('aceita com error_codes', () => {
      expect(isRetentionValidationResultPayload({ is_valid: false, error_codes: ['x'] })).toBe(true);
    });

    it('aceita com skipped, segments, parsed_segment_count, failed_beat_indices', () => {
      expect(isRetentionValidationResultPayload({ is_valid: true, skipped: true })).toBe(true);
      expect(isRetentionValidationResultPayload({ is_valid: true, segments: [] })).toBe(true);
      expect(isRetentionValidationResultPayload({ is_valid: false, parsed_segment_count: 0 })).toBe(true);
      expect(isRetentionValidationResultPayload({ is_valid: false, failed_beat_indices: [1] })).toBe(true);
    });
  });

  describe('getScriptEngineOptions', () => {
    it('sem token → erro', async () => {
      mockGetStoredToken.mockReturnValue(null);
      await expect(getScriptEngineOptions()).rejects.toThrow(/autenticado/);
    });

    it('script-engine-options ok → json directo', async () => {
      mockGetStoredToken.mockReturnValue('tok');
      const payload = { byok_configs: [], platform_runpod_available: true };
      (global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: async () => payload });
      await expect(getScriptEngineOptions()).resolves.toEqual(payload);
      expect(global.fetch).toHaveBeenCalledWith(
        'http://localhost:8000/api/llm/script-engine-options',
        expect.objectContaining({ headers: { Authorization: 'Bearer tok' } })
      );
    });

    it('fallback a /configs monta byok_configs', async () => {
      mockGetStoredToken.mockReturnValue('tok');
      (global.fetch as jest.Mock)
        .mockResolvedValueOnce({ ok: false, status: 404 })
        .mockResolvedValueOnce({
          ok: true,
          json: async () => [
            { id: '1', provider: 'p', model: 'm', display_name: 'N', is_enabled: true, sort_order: 0 },
          ],
        });
      const r = await getScriptEngineOptions();
      expect(r.platform_runpod_available).toBe(false);
      expect(r.byok_configs).toHaveLength(1);
      expect(r.byok_configs[0]!.id).toBe('1');
    });

    it('configs !ok com detail string', async () => {
      mockGetStoredToken.mockReturnValue('tok');
      (global.fetch as jest.Mock)
        .mockResolvedValueOnce({ ok: false })
        .mockResolvedValueOnce({ ok: false, json: async () => ({ detail: 'falhou configs' }) });
      await expect(getScriptEngineOptions()).rejects.toThrow('falhou configs');
    });

    it('configs !ok json inválido → mensagem default', async () => {
      mockGetStoredToken.mockReturnValue('tok');
      (global.fetch as jest.Mock)
        .mockResolvedValueOnce({ ok: false })
        .mockResolvedValueOnce({ ok: false, json: async () => { throw new Error('x'); } });
      await expect(getScriptEngineOptions()).rejects.toThrow(/opções de IA/);
    });
  });
});
