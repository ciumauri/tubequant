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

// Engine de Estimativa Avançada
export interface CPMBenchmark {
  niche: string;
  country_code: string;
  cpm_min: number;
  cpm_avg: number;
  cpm_max: number;
  confidence_level: 'high' | 'medium' | 'low';
}

export interface EarningsEstimate {
  channel_id: string;
  period: 'monthly' | 'annual';
  currency: string;
  estimated_views: number;
  earnings: {
    min_usd: number;
    avg_usd: number;
    max_usd: number;
  };
  cpm: {
    min: number;
    avg: number;
    max: number;
  };
  confidence: 'high' | 'medium' | 'low';
  last_updated: string;
}

export interface EarningsComparison {
  channel1: {
    id: string;
    title: string;
    earnings: EarningsEstimate;
  };
  channel2: {
    id: string;
    title: string;
    earnings: EarningsEstimate;
  };
  comparison: {
    earnings_diff_percent: number;
    views_diff_percent: number;
    winner: 'channel1' | 'channel2' | 'tie';
  };
}

// Scraping & Dados Híbridos
export interface DataSourceConfig {
  youtube_api: {
    enabled: boolean;
    api_key?: string;
    quota_limit: number;
  };
  ytdlp: {
    enabled: boolean;
    use_proxy: boolean;
  };
  playwright: {
    enabled: boolean;
    use_proxy: boolean;
  };
}

export interface ProxyStatus {
  enabled: boolean;
  provider: 'bright_data' | 'smartproxy' | 'custom' | null;
  providers_count: number;
  total_proxies: number;
  failed_proxies: number;
  current_index: number;
  last_rotation: string;
  rotation_interval: number;
}

// Sistema de Benchmarking
export interface GrowthProjection {
  channel_id: string;
  metric_type: 'subscribers' | 'views';
  current_value: number;
  target_value: number;
  projected_days: number;
  confidence: number;
  projection_method: 'linear' | 'polynomial';
  created_at: string;
}

export interface ChannelComparison {
  channel1_id: string;
  channel2_id: string;
  period_days: number;
  metrics: {
    views_growth: number;
    subs_growth: number;
    video_count_diff: number;
    vph_comparison: number;
  };
  winner: 'channel1' | 'channel2';
}

// Infraestrutura
export interface TimescaleDBStatus {
  enabled: boolean;
  version?: string;
  hypertables: Array<{
    name: string;
    dimensions: number;
    schema: string;
  }>;
  continuous_aggregates: Array<{
    name: string;
    definition: string;
  }>;
}

export interface InfrastructureHealth {
  status: 'healthy' | 'degraded' | 'unhealthy';
  timestamp: string;
  services: {
    proxy: {
      status: 'healthy' | 'degraded' | 'error' | 'disabled';
      details?: ProxyStatus;
    };
    timescaledb: {
      status: 'healthy' | 'degraded' | 'error' | 'disabled';
      details?: TimescaleDBStatus;
    };
    database: {
      status: 'healthy' | 'error';
      error?: string;
    };
  };
}
