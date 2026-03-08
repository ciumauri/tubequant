'use client'

import type { MusicTrack } from '@/lib/api/music'

export interface StoredMusicKit {
  id: string
  album_title: string
  generated_at: string
  tracks: MusicTrack[]
  youtube_ready_txt: string
  seo_txt: string
}

const STORAGE_KEY = 'tubequant_music_studio_kits'
const MAX_KITS = 20

export function loadMusicStudioKits(): StoredMusicKit[] {
  if (typeof window === 'undefined') return []
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY)
    if (!raw) return []
    const parsed = JSON.parse(raw)
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

export function saveMusicStudioKits(kits: StoredMusicKit[]): void {
  if (typeof window === 'undefined') return
  try {
    const toStore = kits.slice(-MAX_KITS)
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(toStore))
  } catch {
    // ignore
  }
}

export function addMusicStudioKit(
  kit: Omit<StoredMusicKit, 'id' | 'generated_at'>
): StoredMusicKit {
  const list = loadMusicStudioKits()
  const newKit: StoredMusicKit = {
    ...kit,
    id: crypto.randomUUID?.() ?? `kit-${Date.now()}`,
    generated_at: new Date().toISOString(),
  }
  const updated = [...list, newKit].slice(-MAX_KITS)
  saveMusicStudioKits(updated)
  return newKit
}

export function removeMusicStudioKit(id: string): StoredMusicKit[] {
  const list = loadMusicStudioKits().filter((k) => k.id !== id)
  saveMusicStudioKits(list)
  return list
}
