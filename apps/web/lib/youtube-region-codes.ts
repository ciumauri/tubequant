/**
 * Códigos ISO 3166-1 alpha-2 aceitos como região YouTube (gl / regionCode).
 * Alinhado à aba Outliers em Descoberta de canais.
 */
const PRIMARY = [
  'BR',
  'US',
  'PT',
  'GB',
  'ES',
  'MX',
  'DE',
  'FR',
  'IT',
  'JP',
  'KR',
  'IN',
  'CA',
  'AU',
] as const

const EXTRA = [
  'AR',
  'CO',
  'CL',
  'PE',
  'NL',
  'BE',
  'PL',
  'SE',
  'NO',
  'DK',
  'FI',
  'CH',
  'AT',
  'IE',
  'ID',
  'TH',
  'VN',
  'PH',
  'MY',
  'SG',
  'NZ',
  'ZA',
  'NG',
  'EG',
  'AE',
  'SA',
  'TR',
  'RU',
  'UA',
  'HK',
  'TW',
] as const

const primarySet = new Set<string>(PRIMARY)

export const YOUTUBE_REGION_ISO_CODES: readonly string[] = [
  ...PRIMARY,
  ...EXTRA.filter((c) => !primarySet.has(c)),
]
