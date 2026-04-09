import React, { ReactNode } from 'react';
import { renderHook, act, waitFor } from '@testing-library/react';
import { useOutlierNotifications } from '@/components/dashboard/use-outlier-notifications';
import { NotificationProvider } from '@/components/dashboard/notification-context';

const mockGetOutliers = jest.fn();
const mockAddNotification = jest.fn();
const mockUpdateLastChecked = jest.fn();

jest.mock('@/lib/api/dashboard', () => ({
  ...jest.requireActual('@/lib/api/dashboard'),
  getOutliers: (...args: unknown[]) => mockGetOutliers(...args),
}));

jest.mock('@/components/dashboard/notification-context', () => ({
  NotificationProvider: ({ children }: { children: ReactNode }) => <>{children}</>,
  useNotifications: () => ({
    addNotification: mockAddNotification,
    lastCheckedAt: null,
    updateLastChecked: mockUpdateLastChecked,
  }),
}));

jest.mock('sonner', () => ({
  toast: { success: jest.fn(), info: jest.fn() },
}));

const wrapper = ({ children }: { children: ReactNode }) => <>{children}</>;

describe('useOutlierNotifications', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    localStorage.clear();
  });

  it('initializes with correct default values', () => {
    const { result } = renderHook(
      () => useOutlierNotifications({ enabled: false }),
      { wrapper }
    );

    expect(result.current).toBeDefined();
    expect(result.current).toHaveProperty('checkNow');
    expect(typeof (result.current as { checkNow: () => void }).checkNow).toBe('function');
  });

  it('does not fetch when disabled', () => {
    renderHook(
      () => useOutlierNotifications({ enabled: false }),
      { wrapper }
    );

    expect(mockGetOutliers).not.toHaveBeenCalled();
  });

  it('calls getOutliers when enabled on mount and passes limit 50', async () => {
    mockGetOutliers.mockResolvedValue([]);

    renderHook(
      () => useOutlierNotifications({ enabled: true, checkInterval: 999999 }),
      { wrapper }
    );

    await waitFor(() => {
      expect(mockGetOutliers).toHaveBeenCalledWith({ limit: 50 });
    });
  });

  it('on first checkNow stores IDs and calls updateLastChecked', async () => {
    mockGetOutliers.mockResolvedValue([
      { id: 'v1', title: 'Video 1', channel_title: 'C1', last_vph: 1000 },
    ]);

    const { result } = renderHook(
      () => useOutlierNotifications({ enabled: false }),
      { wrapper }
    );

    await act(async () => {
      await result.current!.checkNow();
    });

    expect(mockGetOutliers).toHaveBeenCalledWith({ limit: 50 });
    expect(mockUpdateLastChecked).toHaveBeenCalled();
    expect(mockAddNotification).not.toHaveBeenCalled();
  });

  it('on second checkNow with new outliers calls addNotification', async () => {
    const firstList = [{ id: 'v1', title: 'V1', channel_title: 'C1', last_vph: 500 }];
    const secondList = [
      ...firstList,
      { id: 'v2', title: 'Novo Vídeo', channel_title: 'C2', last_vph: 2000 },
    ];
    mockGetOutliers
      .mockResolvedValueOnce(firstList)
      .mockResolvedValueOnce(secondList);

    const { result } = renderHook(
      () => useOutlierNotifications({ enabled: false }),
      { wrapper }
    );

    await act(async () => {
      await result.current!.checkNow();
    });
    await act(async () => {
      await result.current!.checkNow();
    });

    expect(mockGetOutliers).toHaveBeenCalledTimes(2);
    expect(mockAddNotification).toHaveBeenCalledWith(
      expect.objectContaining({
        type: 'new_outlier',
        title: '🎉 Novo Outlier Detectado!',
        message: expect.stringContaining('Novo Vídeo'),
        data: expect.objectContaining({ videoId: 'v2', vph: 2000 }),
      })
    );
    expect(mockUpdateLastChecked).toHaveBeenCalled();
  });

  it('handles getOutliers error without throwing', async () => {
    const spy = jest.spyOn(console, 'error').mockImplementation(() => {});
    mockGetOutliers.mockRejectedValue(new Error('API error'));

    const { result } = renderHook(
      () => useOutlierNotifications({ enabled: false }),
      { wrapper }
    );

    await act(async () => {
      await result.current!.checkNow();
    });

    expect(spy).toHaveBeenCalledWith('Erro ao verificar novos outliers:', expect.any(Error));
    spy.mockRestore();
  });
});
