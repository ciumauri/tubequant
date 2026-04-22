/**
 * Cache em memória para imagens carregadas por path/URL (com auth).
 * Evita refetch da mesma imagem ao reabrir modais, trocar de aba e voltar, etc.
 * Imagens que não mudam (ex: histórico de thumbnails por ID) ficam em cache até eviction.
 */

const MAX_ENTRIES = 80
const CACHE_TTL_MS = 30 * 60 * 1000 // 30 min; após isso pode refetch em background

type Entry = { blobUrl: string; at: number }

const cache = new Map<string, Entry>()
const order: string[] = []

function evictOne(): void {
  if (order.length === 0) return
  const key = order.shift()!
  const entry = cache.get(key)
  cache.delete(key)
  if (entry?.blobUrl) {
    try {
      URL.revokeObjectURL(entry.blobUrl)
    } catch {
      // ignore
    }
  }
}

function touch(key: string): void {
  const idx = order.indexOf(key)
  if (idx !== -1) order.splice(idx, 1)
  order.push(key)
}

/**
 * Retorna a blob URL em cache para a chave, ou null se não houver ou estiver expirada.
 */
export function getCachedBlobUrl(cacheKey: string): string | null {
  const entry = cache.get(cacheKey)
  if (!entry) return null
  const expired = Date.now() - entry.at > CACHE_TTL_MS
  if (expired) {
    cache.delete(cacheKey)
    const i = order.indexOf(cacheKey)
    if (i !== -1) order.splice(i, 1)
    try {
      URL.revokeObjectURL(entry.blobUrl)
    } catch {
      // ignore
    }
    return null
  }
  touch(cacheKey)
  return entry.blobUrl
}

/**
 * Armazena uma blob URL no cache sob a chave. Faz eviction se necessário.
 */
export function setCachedBlobUrl(cacheKey: string, blobUrl: string): void {
  if (cache.has(cacheKey)) {
    const old = cache.get(cacheKey)!
    try {
      URL.revokeObjectURL(old.blobUrl)
    } catch {
      // ignore
    }
    touch(cacheKey)
  } else {
    while (cache.size >= MAX_ENTRIES) evictOne()
    order.push(cacheKey)
  }
  cache.set(cacheKey, { blobUrl, at: Date.now() })
}

/**
 * Busca a imagem (fetch + blob) e retorna a blob URL, usando cache quando existir.
 * cacheKey: identificador estável (ex: fullUrl ou path).
 * fetchBlob: () => Promise<Blob | null> que faz o fetch autenticado.
 */
export async function getOrFetchImageBlobUrl(
  cacheKey: string,
  fetchBlob: () => Promise<Blob | null>
): Promise<string | null> {
  const cached = getCachedBlobUrl(cacheKey)
  if (cached) return cached
  let blob: Blob | null = null
  try {
    blob = await fetchBlob()
  } catch {
    // API offline, CORS, rede, URL inválida — não rebentar o runtime do Next (Promise.all no Kit).
    return null
  }
  if (!blob) return null
  const blobUrl = URL.createObjectURL(blob)
  setCachedBlobUrl(cacheKey, blobUrl)
  return blobUrl
}

/**
 * Remove uma entrada do cache (ex.: quando a imagem foi regenerada e o path é o mesmo).
 */
export function invalidateImageCache(cacheKey: string): void {
  const entry = cache.get(cacheKey)
  cache.delete(cacheKey)
  const i = order.indexOf(cacheKey)
  if (i !== -1) order.splice(i, 1)
  if (entry?.blobUrl) {
    try {
      URL.revokeObjectURL(entry.blobUrl)
    } catch {
      // ignore
    }
  }
}

/** Esvazia o cache (testes ou logout). */
export function clearImageCache(): void {
  const keys = [...cache.keys()]
  for (const k of keys) {
    invalidateImageCache(k)
  }
}
