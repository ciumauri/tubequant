export interface DataSourceConfig {
  youtube_api: {
    enabled: boolean
    api_key?: string
    quota_limit: number
    priority: number
  }
  ytdlp: {
    enabled: boolean
    use_proxy: boolean
    priority: number
  }
  playwright: {
    enabled: boolean
    use_proxy: boolean
    priority: number
  }
}

export interface SourceStatus {
  youtube_api: { status: string; message?: string }
  ytdlp: { status: string; message?: string }
  playwright: { status: string; message?: string }
}

export type DataSourceKey = 'youtube_api' | 'ytdlp' | 'playwright'
