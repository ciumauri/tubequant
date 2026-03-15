'use client'

/**
 * Wrapper around next/link with prefetch={false} by default.
 * Evita erro "Cannot access unstable_prefetch.mode on the server" no Next.js 16/Turbopack
 * quando o módulo do Link é avaliado em contexto de Server Component.
 */
import NextLink from 'next/link'
import type { ComponentProps } from 'react'

export function Link({ prefetch, ...props }: ComponentProps<typeof NextLink>) {
  return <NextLink prefetch={prefetch ?? false} {...props} />
}
