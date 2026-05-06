'use client';

import { useState, useEffect } from 'react';
import { CHANNEL_SCRIPT_LOCALE_OPTIONS } from '@/lib/channel-languages';
import { getStarterScriptLocales, type ScriptLocaleOption } from '@/lib/api/script-locales';

/** Opções de idioma do canal (subset configurável no Admin); fallback estático se a API falhar. */
export function useScriptLocaleOptions(): ScriptLocaleOption[] {
  const [options, setOptions] = useState<ScriptLocaleOption[]>(() =>
    CHANNEL_SCRIPT_LOCALE_OPTIONS.map((o) => ({ value: o.value, label: o.label }))
  );
  useEffect(() => {
    getStarterScriptLocales()
      .then((locales) => {
        if (locales?.length) setOptions(locales);
      })
      .catch(() => {
        /* mantém fallback */
      });
  }, []);
  return options;
}
