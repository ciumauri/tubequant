export interface DataSourceConfig {
  youtube_api: {
    enabled: boolean
    api_key?: string
    quota_limit: number
  }
  ytdlp: {
    enabled: boolean
    use_proxy: boolean
  }
  playwright: {
    enabled: boolean
    use_proxy: boolean
  }
}

export interface SourceStatus {
  youtube_api: { status: string; message?: string }
  ytdlp: { status: string; message?: string }
  playwright: { status: string; message?: string }
}

export type DataSourceKey = 'youtube_api' | 'ytdlp' | 'playwright'
