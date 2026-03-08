'use client'

import { getApiBaseUrl, getAuthHeaders } from './config'

export interface StyleConfigInput {
  genre_base: string
  energy?: number
  nostalgia?: number
  era?: string | null
  genre_fusion?: string | null
  instrumental?: boolean
}

export interface GenerateAudioPromptResponse {
  prompt: string
  instrumental: boolean
}

export interface MusicTrack {
  title?: string
  audio_url?: string
  image_url?: string
  duration?: number
}

export interface GenerateMusicKitResponse {
  tracks: MusicTrack[]
  youtube_ready_txt: string
  seo_txt: string
  task_ids?: string[]
  id?: string
  created_at?: string
}

export interface MusicKitFromApi {
  id: string
  album_title: string
  tracks: MusicTrack[]
  youtube_ready_txt: string
  seo_txt: string
  created_at: string | null
}

export interface ListMusicKitsResponse {
  kits: MusicKitFromApi[]
}

export async function generateAudioPrompt(body: StyleConfigInput): Promise<GenerateAudioPromptResponse> {
  const res = await fetch(`${getApiBaseUrl()}/api/music/generate-audio-prompt`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify({
      genre_base: body.genre_base,
      energy: body.energy ?? 50,
      nostalgia: body.nostalgia ?? 30,
      era: body.era ?? null,
      genre_fusion: body.genre_fusion ?? null,
      instrumental: body.instrumental ?? true,
    }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error((err.detail as string) || `Erro ${res.status}`)
  }
  return res.json()
}

export async function generateMusicKit(body: {
  genre_base: string
  energy?: number
  nostalgia?: number
  era?: string | null
  genre_fusion?: string | null
  instrumental?: boolean
  num_tracks?: number
  album_title?: string
  model?: string
}): Promise<GenerateMusicKitResponse> {
  const res = await fetch(`${getApiBaseUrl()}/api/music/generate-music-kit`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify({
      genre_base: body.genre_base,
      energy: body.energy ?? 50,
      nostalgia: body.nostalgia ?? 30,
      era: body.era ?? null,
      genre_fusion: body.genre_fusion ?? null,
      instrumental: body.instrumental ?? true,
      num_tracks: body.num_tracks ?? 5,
      album_title: body.album_title ?? 'Mix 2026',
      model: body.model ?? 'V4',
    }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error((err.detail as string) || `Erro ${res.status}`)
  }
  return res.json()
}

export async function getMusicKits(): Promise<ListMusicKitsResponse> {
  const res = await fetch(`${getApiBaseUrl()}/api/music/kits`, {
    method: 'GET',
    headers: getAuthHeaders(),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error((err.detail as string) || `Erro ${res.status}`)
  }
  return res.json()
}

export async function deleteMusicKit(kitId: string): Promise<void> {
  const res = await fetch(`${getApiBaseUrl()}/api/music/kits/${encodeURIComponent(kitId)}`, {
    method: 'DELETE',
    headers: getAuthHeaders(),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error((err.detail as string) || `Erro ${res.status}`)
  }
}

export async function buildKitZip(body: {
  tracks: MusicTrack[]
  youtube_ready_txt: string
  seo_txt: string
  album_title?: string
}): Promise<Blob> {
  const res = await fetch(`${getApiBaseUrl()}/api/music/build-kit-zip`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify({
      tracks: body.tracks,
      youtube_ready_txt: body.youtube_ready_txt,
      seo_txt: body.seo_txt,
      album_title: body.album_title ?? 'Mix 2026',
    }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error((err.detail as string) || `Erro ${res.status}`)
  }
  return res.blob()
}
