/**
 * Admin: metadados do pipeline de vídeo stock (services/stock_video + worker CLI).
 * GET /api/admin/stock-video-pipeline
 */

import { getApiBaseUrl } from './config';
import { getStoredToken } from './auth';

export interface StockVideoPipelineInfo {
  pexels_configured: boolean;
  pixabay_configured: boolean;
  freepik_configured: boolean;
  documentation_repo_path: string;
  worker_script: string;
  docker_compose_service: string;
  kit_viral_note: string;
}

export async function getStockVideoPipelineInfo(): Promise<StockVideoPipelineInfo> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/admin/stock-video-pipeline`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) {
    let message = response.statusText;
    try {
      const data = await response.json();
      message = typeof data.detail === 'string' ? data.detail : message;
    } catch {
      // ignore
    }
    throw new Error(message);
  }
  return response.json();
}
