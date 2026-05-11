/**
 * Trilhas pré-definidas para stitch (BGM). Chaves R2 alinhadas ao bucket ``tubequant/``.
 * Checklist deploy: ficheiros ``assets/bgm/lofi_relax.mp3`` e ``assets/bgm/upbeat_dance.mp3``
 * no prefixo do bucket (ou equivalente) para os URLs abaixo resolverem.
 */
export const BGM_LIBRARY = {
  LOFI_RELAX: 'r2://tubequant/assets/bgm/lofi_relax.mp3',
  UPBEAT_DANCE: 'r2://tubequant/assets/bgm/upbeat_dance.mp3',
} as const;

export type BgmLibraryKey = keyof typeof BGM_LIBRARY;

/** ``NONE`` = vídeo só com narração (sem ``background_music`` no payload). */
export type StitchBgmChoice = BgmLibraryKey | 'NONE';
