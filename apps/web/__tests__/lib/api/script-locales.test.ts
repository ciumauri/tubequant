import {
  getAdminScriptLocales,
  getStarterScriptLocales,
  updateAdminScriptLocales,
} from '@/lib/api/script-locales';

jest.mock('@/lib/api/config', () => ({
  getApiBaseUrl: () => 'http://localhost:8000',
  getAuthHeaders: () => ({ Authorization: 'Bearer t' }),
}));

describe('script-locales API', () => {
  beforeEach(() => {
    (global.fetch as jest.Mock).mockReset();
  });

  it('getStarterScriptLocales devolve locales e valida resposta', async () => {
    (global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: true,
      json: async () => ({ locales: [{ value: 'pt-BR', label: 'PT-BR' }] }),
    });
    const out = await getStarterScriptLocales();
    expect(out).toEqual([{ value: 'pt-BR', label: 'PT-BR' }]);
    expect(global.fetch).toHaveBeenCalledWith(
      'http://localhost:8000/api/starter/script-locales',
      expect.objectContaining({ headers: { Authorization: 'Bearer t' } })
    );
  });

  it('getStarterScriptLocales lança em HTTP erro', async () => {
    (global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false, status: 500 });
    await expect(getStarterScriptLocales()).rejects.toThrow(/Falha ao carregar idiomas/);
  });

  it('getAdminScriptLocales faz GET', async () => {
    const body: Awaited<ReturnType<typeof getAdminScriptLocales>> = {
      catalog: [{ value: 'en', label: 'EN' }],
      enabled_values: ['pt-BR'],
      restriction_active: true,
      enabled_values_source: 'db',
    };
    (global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: async () => body });
    await expect(getAdminScriptLocales()).resolves.toEqual(body);
    expect(global.fetch).toHaveBeenCalledWith(
      'http://localhost:8000/api/admin/script-locales',
      expect.objectContaining({ headers: expect.objectContaining({ Authorization: 'Bearer t' }) })
    );
  });

  it('updateAdminScriptLocales faz PUT com corpo JSON', async () => {
    const body: Awaited<ReturnType<typeof updateAdminScriptLocales>> = {
      catalog: [],
      enabled_values: ['pt-BR', 'en'],
      restriction_active: false,
      enabled_values_source: 'db',
    };
    (global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: async () => body });
    const out = await updateAdminScriptLocales(['pt-BR', 'en']);
    expect(out).toEqual(body);
    const call = (global.fetch as jest.Mock).mock.calls[0];
    expect(call[0]).toBe('http://localhost:8000/api/admin/script-locales');
    expect(call[1].method).toBe('PUT');
    expect(JSON.parse(call[1].body)).toEqual({ enabled_locale_values: ['pt-BR', 'en'] });
  });

  it('adminFetch inclui mensagem de detail string em erro', async () => {
    (global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: false,
      status: 422,
      statusText: 'Unprocessable',
      json: async () => ({ detail: 'Whitelist inválida' }),
    });
    await expect(getAdminScriptLocales()).rejects.toThrow('Whitelist inválida');
  });

  it('adminFetch serializa detail não-string', async () => {
    (global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: false,
      status: 400,
      statusText: 'Bad',
      json: async () => ({ detail: { foo: 'bar' } }),
    });
    await expect(updateAdminScriptLocales([])).rejects.toThrow(/bar|"foo"/);
  });

  it('adminFetch usa statusText se json falhar', async () => {
    (global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: false,
      status: 500,
      statusText: 'Server',
      json: async () => {
        throw new Error('bad json');
      },
    });
    await expect(getAdminScriptLocales()).rejects.toThrow('Server');
  });
});
