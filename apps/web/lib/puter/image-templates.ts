/**
 * Paleta e prompts base por nicho para o Kit Viral.
 * Uso: estilos de UI (getNicheStyle) e templates de prompt para thumbnails/cenas.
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

/** Configuração por nicho: prompt base para imagens + cores para legendas/UI. */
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

/** Mapeia nome de nicho (do kit/API) para slug usado em NICHE_CONFIGS. */
export function nicheToSlug(nicheName: string | undefined): NicheSlug {
  if (!nicheName || typeof nicheName !== 'string') return 'default'
  const n = nicheName.toLowerCase().trim()
  if (n.includes('curiosidad') || n.includes('fato') || n.includes('documentár')) return 'curiosidades'
  if (n.includes('negócio') || n.includes('sucesso') || n.includes('business') || n.includes('financ')) return 'negocios'
  if (n.includes('terror') || n.includes('mistério') || n.includes('horror')) return 'terror'
  return 'default'
}

/**
 * Retorna a paleta do nicho para aplicar em legendas, barras de progresso e UI do vídeo.
 * Ex.: legenda usa style.primary; fundo de barra style.secondary; texto destaque style.accent; font-family: style.font.
 */
export const ImageFactory = {
  getNicheStyle(nicheName: string | undefined): NicheStyle {
    const slug = nicheToSlug(nicheName)
    const config = NICHE_CONFIGS[slug] ?? NICHE_CONFIGS.default
    return config.colors
  },
}
