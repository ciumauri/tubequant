/**
 * Tipagem para @heyputer/puter.js (https://www.npmjs.com/package/@heyputer/puter.js)
 * e fallback global quando usado via script.
 */
declare module '@heyputer/puter.js' {
  export const puter: {
    setAppId?: (appId: string) => void
    ai?: {
      txt2img: (
        prompt: string,
        options?: { model?: string; quality?: string; aspect_ratio?: string }
      ) => Promise<{ src?: string; url?: string } | HTMLImageElement>
    }
  }
}

declare global {
  interface Window {
    puter?: typeof import('@heyputer/puter.js').puter
  }
}

export {}
