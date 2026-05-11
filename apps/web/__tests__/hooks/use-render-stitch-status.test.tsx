import React, { ReactNode } from 'react';
import { renderHook, act, waitFor } from '@testing-library/react';

const mockGetRenderStitchStatus = jest.fn();

jest.mock('@/lib/api/starter', () => ({
  ...jest.requireActual('@/lib/api/starter'),
  getRenderStitchStatus: (...args: unknown[]) => mockGetRenderStitchStatus(...args),
}));

import {
  useRenderStitchStatus,
  useRenderStitchTaskPolling,
} from '@/lib/hooks/use-render-stitch-status';

const wrapper = ({ children }: { children: ReactNode }) => <>{children}</>;

describe('useRenderStitchStatus', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('para com completed, progress 100 e chama onSuccess', async () => {
    jest.useFakeTimers();
    const onSuccess = jest.fn();
    mockGetRenderStitchStatus.mockResolvedValueOnce({
      task_id: 't1',
      status: 'processing',
      progress: 40,
      current_step: 'Rendering',
    });
    mockGetRenderStitchStatus.mockResolvedValueOnce({
      task_id: 't1',
      status: 'completed',
      progress: 100,
      download_url: '/api/video/generated-video/vid1',
    });

    const { result } = renderHook(
      () =>
        useRenderStitchStatus({
          pollIntervalMs: 1000,
          onSuccess,
        }),
      { wrapper }
    );

    act(() => {
      result.current.startPolling('t1');
    });

    await act(async () => {
      await Promise.resolve();
    });

    await waitFor(() => {
      expect(mockGetRenderStitchStatus).toHaveBeenCalledWith('t1');
      expect(result.current.progress).toBe(40);
    });

    expect(result.current.isRendering).toBe(true);

    await act(async () => {
      jest.advanceTimersByTime(1000);
      await Promise.resolve();
    });

    await waitFor(() => {
      expect(result.current.isRendering).toBe(false);
      expect(result.current.progress).toBe(100);
      expect(result.current.error).toBeNull();
      expect(onSuccess).toHaveBeenCalledTimes(1);
      expect(onSuccess.mock.calls[0][0].download_url).toBe('/api/video/generated-video/vid1');
    });

    jest.useRealTimers();
  });

  it('para com failed e define error', async () => {
    mockGetRenderStitchStatus.mockResolvedValueOnce({
      task_id: 't2',
      status: 'failed',
      progress: 0,
      error_message: 'ffmpeg morreu',
    });

    const onError = jest.fn();
    const { result } = renderHook(() => useRenderStitchStatus({ onError }), { wrapper });

    act(() => {
      result.current.startPolling('t2');
    });

    await act(async () => {
      await Promise.resolve();
    });

    await waitFor(() => {
      expect(result.current.isRendering).toBe(false);
      expect(result.current.error).toBe('ffmpeg morreu');
      expect(onError).toHaveBeenCalledWith('ffmpeg morreu');
    });
  });

  it('stopPolling cancela antes do próximo tick', async () => {
    jest.useFakeTimers();
    mockGetRenderStitchStatus.mockResolvedValue({
      task_id: 't3',
      status: 'processing',
      progress: 10,
    });

    const { result } = renderHook(() => useRenderStitchStatus({ pollIntervalMs: 500 }), {
      wrapper,
    });

    act(() => {
      result.current.startPolling('t3');
    });

    await waitFor(() => expect(mockGetRenderStitchStatus).toHaveBeenCalled());

    act(() => {
      result.current.stopPolling();
    });

    const callsAfterStop = mockGetRenderStitchStatus.mock.calls.length;

    await act(async () => {
      jest.advanceTimersByTime(2000);
      await Promise.resolve();
    });

    expect(mockGetRenderStitchStatus.mock.calls.length).toBe(callsAfterStop);
    jest.useRealTimers();
  });
});

describe('useRenderStitchTaskPolling', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('dispara polling quando taskId deixa de ser null', async () => {
    mockGetRenderStitchStatus.mockResolvedValue({
      task_id: 'job-1',
      status: 'completed',
      progress: 100,
      download_url: '/api/video/out.mp4',
    });

    const onSuccess = jest.fn();
    const { result, rerender } = renderHook(
      ({ tid }: { tid: string | null }) => useRenderStitchTaskPolling(tid, { onSuccess }),
      { wrapper, initialProps: { tid: null as string | null } }
    );

    expect(result.current.status).toBe('idle');

    rerender({ tid: 'job-1' });

    await waitFor(() => {
      expect(mockGetRenderStitchStatus).toHaveBeenCalledWith('job-1');
      expect(onSuccess).toHaveBeenCalledTimes(1);
      expect(result.current.outputUrl).toBe('/api/video/out.mp4');
      expect(result.current.progress).toBe(100);
    });
  });
});
