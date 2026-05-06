/**
 * Idioma do canal / roteiro / narração — alinhado ao pipeline Kokoro (KPipeline)
 * e às rotas comuns de TTS (ElevenLabs, Polly, …).
 * Valor = tag BCP-47 curta (compatível com `UserLaunch.script_locale` e POST /generate-script).
 */
export const CHANNEL_SCRIPT_LOCALE_OPTIONS = [
  { value: 'pt-BR', label: 'Português (Brasil)' },
  { value: 'pt-PT', label: 'Português (Portugal)' },
  { value: 'en-US', label: 'English (US)' },
  { value: 'en-GB', label: 'English (UK)' },
  { value: 'es', label: 'Español' },
  { value: 'es-ES', label: 'Español (España)' },
  { value: 'es-MX', label: 'Español (Latam)' },
  { value: 'fr', label: 'Français' },
  { value: 'fr-FR', label: 'Français (France)' },
  { value: 'it', label: 'Italiano' },
  { value: 'it-IT', label: 'Italiano (Italia)' },
  { value: 'de', label: 'Deutsch' },
  { value: 'hi', label: 'Hindi' },
  { value: 'ja', label: '日本語' },
  { value: 'zh-CN', label: '中文 (简体)' },
] as const;

export type ChannelScriptLocale = (typeof CHANNEL_SCRIPT_LOCALE_OPTIONS)[number]['value'];

export function isChannelScriptLocale(s: string | undefined): s is ChannelScriptLocale {
  return Boolean(
    s && (CHANNEL_SCRIPT_LOCALE_OPTIONS as readonly { value: string }[]).some((o) => o.value === s)
  );
}
