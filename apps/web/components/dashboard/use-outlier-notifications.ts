'use client';

import { useEffect, useCallback, useRef } from 'react';
import { useNotifications } from './notification-context';
import { getOutliers, isApiAuthError, type OutlierVideoItem } from '@/lib/api/dashboard';

interface UseOutlierNotificationsOptions {
  checkInterval?: number; // in milliseconds, default: 60000 (1 minute)
  enabled?: boolean;
}

export function useOutlierNotifications(options: UseOutlierNotificationsOptions = {}) {
  const { checkInterval = 60000, enabled = true } = options;
  const { addNotification, lastCheckedAt, updateLastChecked } = useNotifications();
  const previousOutliersRef = useRef<Set<string>>(new Set());
  const isFirstCheckRef = useRef(true);

  const checkForNewOutliers = useCallback(async () => {
    try {
      const outliers = await getOutliers({ limit: 50 });
      const currentOutlierIds = new Set(outliers.map(o => o.id));

      // On first check, just store the IDs without notifying
      if (isFirstCheckRef.current) {
        previousOutliersRef.current = currentOutlierIds;
        isFirstCheckRef.current = false;
        updateLastChecked();
        return;
      }

      // Find new outliers (present now but not in previous check)
      const newOutliers = outliers.filter(
        o => !previousOutliersRef.current.has(o.id)
      );

      // Notify for each new outlier
      newOutliers.forEach(outlier => {
        addNotification({
          type: 'new_outlier',
          title: '🎉 Novo Outlier Detectado!',
          message: `"${outlier.title || 'Vídeo sem título'}" está performando acima da média com ${outlier.last_vph?.toLocaleString('pt-BR') || 0} VPH`,
          data: {
            videoId: outlier.id,
            videoTitle: outlier.title || undefined,
            channelTitle: outlier.channel_title || undefined,
            vph: outlier.last_vph || undefined,
          },
        });
      });

      // Update previous outliers set
      previousOutliersRef.current = currentOutlierIds;
      
      // Update last checked time
      if (newOutliers.length > 0) {
        updateLastChecked();
      }
    } catch (error) {
      // Token expirado: não spammar o console a cada minuto
      if (isApiAuthError(error)) {
        return;
      }
      console.error('Erro ao verificar novos outliers:', error);
    }
  }, [addNotification, updateLastChecked]);

  useEffect(() => {
    if (!enabled) return;

    // Initial check
    checkForNewOutliers();

    // Set up interval
    const intervalId = setInterval(checkForNewOutliers, checkInterval);

    return () => clearInterval(intervalId);
  }, [checkForNewOutliers, checkInterval, enabled]);

  return {
    checkNow: checkForNewOutliers,
  };
}
