/**
 * Prompts de ouro e paleta por nicho para o ImageFactory (Puter).
 * Uso: thumbnails e imagens de cena no Kit Viral com estilo consistente por nicho.
 * Puter é carregado via script (js.puter.com/v2/) e acessado em window.puter.
 */

export type NicheSlug = 'curiosidades' | 'negocios' | 'terror' | 'default'

export interface NicheStyle {
  primary: string
  secondary: string
  accent: string
  font: string
}

export interface NicheConfig {
  prompt: string
  colors: NicheStyle
}

/** Configuração por nicho: prompt base para txt2img + cores para legendas/UI. */
export const NICHE_CONFIGS: Record<NicheSlug, NicheConfig> = {
  curiosidades: {
    prompt:
      'Cinematic hyper-realistic shot of {subject}, 8k resolution, National Geographic style, deep bokeh background, vibrant colors, sharp details, dramatic lighting, shot on 35mm lens.',
    colors: {
      primary: '#22c55e',
      secondary: '#166534',
      accent: '#ffffff',
      font: 'Montserrat',
    },
  },
  negocios: {
    prompt:
      'Ultra-modern luxury aesthetic, {subject}, minimalist composition, soft studio lighting, metallic textures, high-end commercial photography, sleek design, 8k resolution, trending on ArtStation.',
    colors: {
      primary: '#eab308',
      secondary: '#854d0e',
      accent: '#000000',
      font: 'Inter',
    },
  },
  terror: {
    prompt:
      'Dark eerie atmosphere, {subject}, found footage style, heavy shadows, creepy lighting, misty environment, high contrast, cinematic horror aesthetic, grainy texture, mysterious vibes.',
    colors: {
      primary: '#ef4444',
      secondary: '#7f1d1d',
      accent: '#000000',
      font: 'Creepster',
    },
  },
  default: {
    prompt:
      'Cinematic hyper-realistic shot of {subject}, 8k resolution, professional lighting, vibrant colors, sharp details, 16:9 aspect ratio.',
    colors: {
      primary: '#6366f1',
      secondary: '#4338ca',
      accent: '#ffffff',
      font: 'Inter',
    },
  },
}

/**
 * IDs de modelo válidos no Puter (https://puter.com/puterai/image/models).
 * Usar o ID completo com provedor, ex.: togetherai:black-forest-labs/flux.1-schnell
 */
export const PUTER_IMAGE_MODELS = {
  /** Flux Schnell — rápido, bom para cenas e thumbnails (Together). */
  fluxSchnell: 'togetherai:black-forest-labs/flux.1-schnell',
  /** DALL-E 3 — alto custo, ideal para nicho negócios/luxo (OpenAI). */
  dallE3: 'openai:openai/dall-e-3',
} as const

/** Mapeia nome de nicho (do kit/API) para slug usado em NICHE_CONFIGS. */
export function nicheToSlug(nicheName: string | undefined): NicheSlug {
  if (!nicheName || typeof nicheName !== 'string') return 'default'
  const n = nicheName.toLowerCase().trim()
  if (n.includes('curiosidad') || n.includes('fato') || n.includes('documentár')) return 'curiosidades'
  if (n.includes('negócio') || n.includes('sucesso') || n.includes('business') || n.includes('financ')) return 'negocios'
  if (n.includes('terror') || n.includes('mistério') || n.includes('horror')) return 'terror'
  return 'default'
}

export interface GenerateSceneResult {
  imageUrl: string | null
  style: NicheStyle
  font: string
}

/** Acesso ao Puter no browser (carregado via script). */
function getPuter(): typeof window.puter | undefined {
  if (typeof window === 'undefined') return undefined
  return window.puter
}

/**
 * Opções para geração de cena (Puter txt2img).
 * overlayText: se informado, acrescenta ao prompt sugestão de texto na imagem (ex.: neon) — Flux lida bem com texto.
 */
export interface GenerateSceneOptions {
  aspect_ratio?: string
  model?: string
  quality?: string
  /** Texto para aparecer na imagem (ex.: "SECRET"); o prompt ganha sufixo estilo neon/bold. */
  overlayText?: string
}

/**
 * ImageFactory: gera imagem de cena via Puter.ai (txt2img) usando o template do nicho.
 * Requer script https://js.puter.com/v2/ no layout (PuterInit).
 */
export const ImageFactory = {
  async generateScene(
    subject: string,
    nicheName?: string,
    options?: GenerateSceneOptions
  ): Promise<GenerateSceneResult> {
    const slug = nicheToSlug(nicheName)
    const config = NICHE_CONFIGS[slug] ?? NICHE_CONFIGS.default
    let finalPrompt = config.prompt.replace(/\{subject\}/g, subject.trim())
    if (options?.overlayText?.trim()) {
      finalPrompt += ` with a large neon sign that says "${options.overlayText.trim()}" written in bold letters.`
    }

    const puter = getPuter()
    if (!puter?.ai?.txt2img) {
      return {
        imageUrl: null,
        style: config.colors,
        font: config.colors.font,
      }
    }

    try {
      const defaultModel =
        slug === 'negocios' ? PUTER_IMAGE_MODELS.dallE3 : PUTER_IMAGE_MODELS.fluxSchnell
      const result = await puter.ai.txt2img(finalPrompt, {
        model: options?.model ?? defaultModel,
        aspect_ratio: options?.aspect_ratio ?? '16:9',
        quality: options?.quality ?? 'high',
      })
      const url = result?.src ?? result?.url ?? (result as HTMLImageElement)?.src ?? null
      return {
        imageUrl: typeof url === 'string' ? url : null,
        style: config.colors,
        font: config.colors.font,
      }
    } catch {
      return {
        imageUrl: null,
        style: config.colors,
        font: config.colors.font,
      }
    }
  },

  /**
   * Retorna a paleta do nicho para aplicar em legendas, barras de progresso e UI do vídeo.
   * Ex.: legenda usa style.primary; fundo de barra style.secondary; texto destaque style.accent; font-family: style.font.
   */
  getNicheStyle(nicheName: string | undefined): NicheStyle {
    const slug = nicheToSlug(nicheName)
    const config = NICHE_CONFIGS[slug] ?? NICHE_CONFIGS.default
    return config.colors
  },
}
