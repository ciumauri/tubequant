'use client';

import { useState, useEffect } from 'react';
import { LayoutList, Loader2, CheckCircle } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { toast } from '@/lib/utils/toast';
import {
  getSidebarModules,
  updateSidebarModules,
  type SidebarModulesMap,
  type SidebarVisibility,
} from '@/lib/api/sidebar-modules';
import { useLocale } from '@/lib/contexts/locale-context';
import { t } from '@/lib/i18n/translate';
import { PAGE_TITLES, type PageId } from './navigation-context';

const SIDEBAR_PAGE_IDS: PageId[] = [
  'dashboard',
  'my-launches',
  'keyword-analyzer',
  'niches',
  'explore-niches',
  'channel-stats',
  'insights',
  'ranking',
  'title-bank',
  'seo-extractor',
  'channel-discovery',
  'channel-modeling',
  'channel-tracker',
  'content-generator',
  'music-studio',
  'earnings-estimator',
  'billing',
  'settings',
  'help',
];

const VISIBILITY_OPTIONS: { value: SidebarVisibility; labelKey: string; fallback: string }[] = [
  { value: 'active', labelKey: 'adminModules.visibilityActive', fallback: 'Ativo (todos)' },
  { value: 'test', labelKey: 'adminModules.visibilityTest', fallback: 'Teste (só admin)' },
  { value: 'hidden', labelKey: 'adminModules.visibilityHidden', fallback: 'Oculto' },
];

export function AdminModulesPage() {
  useLocale();
  const [modules, setModules] = useState<SidebarModulesMap>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    getSidebarModules()
      .then(setModules)
      .catch(() => {
        toast.error(t('adminModules.loadError', 'Erro ao carregar módulos'));
        setModules({});
      })
      .finally(() => setLoading(false));
  }, []);

  const setVisibility = (pageId: string, visibility: SidebarVisibility) => {
    setModules((prev) => ({ ...prev, [pageId]: visibility }));
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      await updateSidebarModules(modules);
      toast.success(t('adminModules.saveSuccess', 'Visibilidade dos módulos salva.'));
    } catch (err) {
      toast.error(t('adminModules.saveError', 'Erro ao salvar'), {
        description: err instanceof Error ? err.message : undefined,
      });
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div data-slot="admin-modules-page" className="flex flex-col gap-6">
        <div className="card-neon flex flex-col items-center justify-center rounded-xl border bg-surface-raised py-16">
          <Loader2 className="size-8 animate-spin text-muted-foreground" />
          <p className="mt-3 text-sm text-foreground-subtle">
            {t('adminModules.loading', 'Carregando…')}
          </p>
        </div>
      </div>
    );
  }

  return (
    <div data-slot="admin-modules-page" className="flex flex-col gap-6">
      <div className="card-neon rounded-xl border bg-surface-raised p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h3 className="text-sm font-semibold text-foreground flex items-center gap-2">
              <LayoutList className="size-4" />
              {t('adminModules.title', 'Módulos do menu (sidebar)')}
            </h3>
            <p className="mt-0.5 text-xs text-foreground-subtle">
              {t(
                'adminModules.description',
                'Defina quem vê cada item: Ativo (todos), Teste (só admin) ou Oculto. Use Teste para funcionalidades em desenvolvimento.'
              )}
            </p>
          </div>
          <Button onClick={handleSave} disabled={saving} size="sm" className="shrink-0 gap-2">
            {saving ? (
              <>
                <Loader2 className="size-4 animate-spin" />
                {t('adminModules.saving', 'Salvando…')}
              </>
            ) : (
              <>
                <CheckCircle className="size-4" />
                {t('adminModules.saveButton', 'Salvar')}
              </>
            )}
          </Button>
        </div>

        <div className="mt-6 space-y-3">
          {SIDEBAR_PAGE_IDS.map((pageId) => {
            const label = PAGE_TITLES[pageId]?.title ?? pageId;
            const visibility = (modules[pageId] ?? 'active') as SidebarVisibility;
            return (
              <div
                key={pageId}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-muted/20 px-4 py-3"
              >
                <Label className="text-sm font-medium text-foreground min-w-0">
                  {t(`nav.pages.${pageId}.title`, label)}
                </Label>
                <Select
                  value={visibility}
                  onValueChange={(v) => setVisibility(pageId, v as SidebarVisibility)}
                >
                  <SelectTrigger className="w-[180px]">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {VISIBILITY_OPTIONS.map((opt) => (
                      <SelectItem key={opt.value} value={opt.value}>
                        {t(opt.labelKey, opt.fallback)}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
