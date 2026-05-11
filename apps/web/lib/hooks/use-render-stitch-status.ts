'use client';

import { useCallback, useEffect, useRef, useState } from 'react';

import {
  getRenderStitchStatus,
  type RenderStitchStatusResponse,
} from '@/lib/api/starter';

const DEFAULT_POLL_INTERVAL_MS = 2500;

function isActiveStatus(status: string): boolean {
  const t = status.toLowerCase();
  return t === 'pending' || t === 'processing';
}

export interface UseRenderStitchStatusOptions {
  /** Intervalo entre pedidos (default 2500 ms). */
  pollIntervalMs?: number;
  /** Chamado uma vez quando ``status === completed`` (ex.: download ou abrir player). */
  onSuccess?: (response: RenderStitchStatusResponse) => void;
  /** Chamado em falha de API ou ``status === failed``. */
  onError?: (message: string) => void;
}

export interface UseRenderStitchStatusResult {
  isRendering: boolean;
  progress: number;
  error: string | null;
  /** Último ``current_step`` do backend (opcional para UI). */
  currentStep: string | null;
  /** Último ``status`` devolvido pela API (``idle`` antes do primeiro poll). */
  jobStatus: string;
  /** Resposta final quando ``completed`` (útil para ``download_url``). */
  result: RenderStitchStatusResponse | null;
  startPolling: (taskId: string) => void;
  stopPolling: () => void;
  reset: () => void;
}

/** Opções do modo declarativo (polling ligado ao ``task_id``). */
export interface UseRenderStitchTaskPollingOptions {
  pollIntervalMs?: number;
  /** Só a URL de download (atalho para CTAs). */
  onComplete?: (outputUrl: string) => void;
  /** Resposta completa do backend (persistência, toast, etc.). */
  onSuccess?: (response: RenderStitchStatusResponse) => void;
  onError?: (message: string) => void;
}

export interface UseRenderStitchTaskPollingResult {
  /** ``idle`` quando não há ``taskId``; caso contrário espelha o worker (pending, processing, …). */
  status: string;
  progress: number;
  /** Alias de ``download_url`` quando concluído. */
  outputUrl: string | null;
  isRendering: boolean;
  error: string | null;
  currentStep: string | null;
  result: RenderStitchStatusResponse | null;
  stopPolling: () => void;
  reset: () => void;
}

/**
 * Polling de ``/api/video/render-stitch-status/{task_id}`` até ``completed`` ou ``failed``.
 * Limpa intervalos ao desmontar ou ao terminar o job.
 */
export function useRenderStitchStatus(
  options: UseRenderStitchStatusOptions = {}
): UseRenderStitchStatusResult {
  const { pollIntervalMs = DEFAULT_POLL_INTERVAL_MS, onSuccess, onError } = options;

  const onSuccessRef = useRef(onSuccess);
  const onErrorRef = useRef(onError);
  onSuccessRef.current = onSuccess;
  onErrorRef.current = onError;

  const [isRendering, setIsRendering] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [currentStep, setCurrentStep] = useState<string | null>(null);
  const [jobStatus, setJobStatus] = useState<string>('idle');
  const [result, setResult] = useState<RenderStitchStatusResponse | null>(null);

  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const taskIdRef = useRef<string | null>(null);
  const cancelledRef = useRef(false);
  const tickInFlightRef = useRef(false);

  const clearPoll = useCallback(() => {
    if (intervalRef.current != null) {
      clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
  }, []);

  const tick = useCallback(async () => {
    const tid = taskIdRef.current;
    if (!tid || cancelledRef.current || tickInFlightRef.current) return;
    tickInFlightRef.current = true;
    try {
      const st = await getRenderStitchStatus(tid);
      if (cancelledRef.current) return;

      const p = Math.max(0, Math.min(100, Number(st.progress) || 0));
      setProgress(p);
      setCurrentStep(st.current_step ?? null);

      const stat = (st.status || '').toLowerCase();
      if (stat) setJobStatus(stat);

      if (stat === 'completed') {
        clearPoll();
        setIsRendering(false);
        setProgress(100);
        setError(null);
        setResult(st);
        onSuccessRef.current?.(st);
        return;
      }

      if (stat === 'failed') {
        clearPoll();
        setIsRendering(false);
        const msg = (st.error_message || '').trim() || 'Render stitch falhou.';
        setError(msg);
        setResult(null);
        onErrorRef.current?.(msg);
        return;
      }

      if (!isActiveStatus(stat)) {
        clearPoll();
        setIsRendering(false);
      }
    } catch (e) {
      if (cancelledRef.current) return;
      clearPoll();
      setIsRendering(false);
      const msg = e instanceof Error ? e.message : 'Erro ao consultar status do stitch.';
      setError(msg);
      setResult(null);
      onErrorRef.current?.(msg);
    } finally {
      tickInFlightRef.current = false;
    }
  }, [clearPoll]);

  const startPolling = useCallback(
    (taskId: string) => {
      const id = taskId.trim();
      if (!id) {
        setError('task_id vazio.');
        return;
      }

      cancelledRef.current = false;
      taskIdRef.current = id;
      setError(null);
      setResult(null);
      setProgress(0);
      setCurrentStep(null);
      setJobStatus('pending');
      setIsRendering(true);

      clearPoll();
      void tick();
      intervalRef.current = setInterval(() => void tick(), pollIntervalMs);
    },
    [clearPoll, tick, pollIntervalMs]
  );

  const stopPolling = useCallback(() => {
    cancelledRef.current = true;
    taskIdRef.current = null;
    clearPoll();
    setIsRendering(false);
    setJobStatus('idle');
  }, [clearPoll]);

  const reset = useCallback(() => {
    cancelledRef.current = true;
    taskIdRef.current = null;
    clearPoll();
    setIsRendering(false);
    setProgress(0);
    setError(null);
    setCurrentStep(null);
    setJobStatus('idle');
    setResult(null);
  }, [clearPoll]);

  useEffect(() => {
    return () => {
      cancelledRef.current = true;
      clearPoll();
    };
  }, [clearPoll]);

  return {
    isRendering,
    progress,
    error,
    currentStep,
    jobStatus,
    result,
    startPolling,
    stopPolling,
    reset,
  };
}

/**
 * Polling declarativo: passa ``task_id`` após ``enqueueRenderStitch``; o hook faz poll a ~2,5s até terminal.
 * Alternativa imperativa: ``useRenderStitchStatus`` + ``startPolling``.
 */
export function useRenderStitchTaskPolling(
  taskId: string | null | undefined,
  options: UseRenderStitchTaskPollingOptions = {}
): UseRenderStitchTaskPollingResult {
  const { pollIntervalMs = DEFAULT_POLL_INTERVAL_MS, onComplete, onSuccess, onError } = options;

  const onCompleteRef = useRef(onComplete);
  const onSuccessRef = useRef(onSuccess);
  const onErrorRef = useRef(onError);
  onCompleteRef.current = onComplete;
  onSuccessRef.current = onSuccess;
  onErrorRef.current = onError;

  const imperative = useRenderStitchStatus({
    pollIntervalMs,
    onSuccess: (r) => {
      const url = (r.download_url || '').trim();
      if (url) onCompleteRef.current?.(url);
      onSuccessRef.current?.(r);
    },
    onError: (msg) => onErrorRef.current?.(msg),
  });

  const imperativeRef = useRef(imperative);
  imperativeRef.current = imperative;

  useEffect(() => {
    const id = typeof taskId === 'string' ? taskId.trim() : '';
    if (!id) {
      imperativeRef.current.reset();
      return;
    }
    imperativeRef.current.startPolling(id);
    return () => imperativeRef.current.stopPolling();
  }, [taskId]);

  const outputUrl = (imperative.result?.download_url || '').trim() || null;

  return {
    status: imperative.jobStatus,
    progress: imperative.progress,
    outputUrl,
    isRendering: imperative.isRendering,
    error: imperative.error,
    currentStep: imperative.currentStep,
    result: imperative.result,
    stopPolling: imperative.stopPolling,
    reset: imperative.reset,
  };
}
