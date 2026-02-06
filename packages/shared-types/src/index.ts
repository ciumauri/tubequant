/**
 * Tipos compartilhados entre web e api (espelho dos schemas do backend).
 */

export interface User {
  id: string;
  email: string;
  role: string;
}

export interface Channel {
  id: string;
  user_id: string;
  title: string | null;
  thumbnail_url: string | null;
  custom_url: string | null;
  sub_count: number | null;
  avg_views_baseline: number | null;
  last_updated: string | null;
}

export interface Video {
  id: string;
  channel_id: string;
  title: string | null;
  published_at: string | null;
  thumbnail_url: string | null;
  last_vph: number | null;
  total_views: number | null;
  is_outlier: boolean;
}

export interface MetricsHistory {
  id: number;
  video_id: string;
  view_count: number;
  collected_at: string;
}
