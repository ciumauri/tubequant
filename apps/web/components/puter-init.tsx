'use client'

import Script from 'next/script'

const PUTER_SCRIPT = 'https://js.puter.com/v2/'

export function PuterInit() {
  const appId = typeof process.env.NEXT_PUBLIC_PUTER_APP_ID === 'string'
    ? process.env.NEXT_PUBLIC_PUTER_APP_ID.trim()
    : ''

  const onLoad = () => {
    if (appId && typeof window !== 'undefined' && window.puter?.setAppId) {
      window.puter.setAppId(appId)
    }
  }

  return <Script src={PUTER_SCRIPT} strategy="afterInteractive" onLoad={onLoad} />
}
