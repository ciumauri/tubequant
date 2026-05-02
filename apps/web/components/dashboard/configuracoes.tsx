'use client';

import type { ReactNode } from 'react';
import { useState, useEffect, useCallback } from 'react';
import { useSearchParams } from 'next/navigation';
import { useAuth } from '@/lib/contexts/auth-context';
import { Link } from '@/components/link';
import {
  User,
  Bell,
  Shield,
  Palette,
  Save,
  Mail,
  Smartphone,
  Globe,
  Clock,
  X,
  Loader2,
  Database,
  Key,
  CreditCard,
  ChevronRight,
  Mic,
} from 'lucide-react';
import { Dialog, DialogHeader, DialogContent, DialogFooter } from '@/components/ui/dialog';
import { cn } from '@/lib/utils';
import { toast } from '@/lib/utils/toast';
import { useLocale } from '@/lib/contexts/locale-context';
import { t } from '@/lib/i18n/translate';
import { changePassword as apiChangePassword, exportUserData, deleteAccount } from '@/lib/api/auth';
import { getBillingMe, type BillingMeDto } from '@/lib/api/billing';
import { BillingSubscriptionHistory } from '@/components/dashboard/billing-subscription-history';
import { HybridDataConfigPage } from './configuracao/hybrid-data-config-page';
import { LLMConfigs } from './llm-configs';
import { AudioConfigs } from './audio-configs';

const SETTINGS_STORAGE_KEY = 'tubequant_settings';

interface StoredNotifications {
  emailOutliers: boolean;
  emailWeekly: boolean;
  pushNewOutlier: boolean;
  pushChannelAlert: boolean;
  pushNicheUpdate: boolean;
}

interface StoredPreferencias {
  language: string;
  timezone: string;
  vphThreshold: string;
}

const defaultNotifications: StoredNotifications = {
  emailOutliers: true,
  emailWeekly: true,
  pushNewOutlier: false,
  pushChannelAlert: true,
  pushNicheUpdate: false,
};

const defaultPreferencias: StoredPreferencias = {
  language: 'pt-BR',
  timezone: 'America/Sao_Paulo',
  vphThreshold: '3000',
};

function loadStoredNotifications(): StoredNotifications {
  if (typeof window === 'undefined') return defaultNotifications;
  try {
    const raw = localStorage.getItem(SETTINGS_STORAGE_KEY);
    if (!raw) return defaultNotifications;
    const data = JSON.parse(raw);
    return { ...defaultNotifications, ...data?.notificacoes };
  } catch {
    return defaultNotifications;
  }
}

function loadStoredPreferencias(): StoredPreferencias {
  if (typeof window === 'undefined') return defaultPreferencias;
  try {
    const raw = localStorage.getItem(SETTINGS_STORAGE_KEY);
    if (!raw) return defaultPreferencias;
    const data = JSON.parse(raw);
    return { ...defaultPreferencias, ...data?.preferencias };
  } catch {
    return defaultPreferencias;
  }
}

function saveSettings(notificacoes: StoredNotifications, preferencias: StoredPreferencias) {
  if (typeof window === 'undefined') return;
  try {
    localStorage.setItem(SETTINGS_STORAGE_KEY, JSON.stringify({ notificacoes, preferencias }));
  } catch {
    // ignore
  }
}

type SettingsTab =
  | 'perfil'
  | 'notificacoes'
  | 'preferencias'
  | 'seguranca'
  | 'dados_hibridos'
  | 'llm'
  | 'audio';

const tabs: { id: SettingsTab; labelKey: string; icon: typeof User }[] = [
  { id: 'perfil', labelKey: 'settings.tabProfile', icon: User },
  { id: 'notificacoes', labelKey: 'settings.tabNotifications', icon: Bell },
  { id: 'preferencias', labelKey: 'settings.tabPreferences', icon: Palette },
  { id: 'seguranca', labelKey: 'settings.tabSecurity', icon: Shield },
  { id: 'dados_hibridos', labelKey: 'settings.tabHybridData', icon: Database },
  { id: 'llm', labelKey: 'settings.tabLLM', icon: Key },
  { id: 'audio', labelKey: 'settings.tabAudio', icon: Mic },
];

interface ToggleSwitchProps {
  enabled: boolean;
  onToggle: () => void;
  label: string;
}

function ToggleSwitch({ enabled, onToggle, label }: ToggleSwitchProps) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={enabled}
      aria-label={label}
      onClick={onToggle}
      className={cn(
        'relative inline-flex h-6 w-11 shrink-0 cursor-pointer items-center rounded-full transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-surface',
        enabled ? 'bg-primary' : 'bg-surface-overlay'
      )}
    >
      <span
        className={cn(
          'pointer-events-none inline-block size-4 rounded-full bg-primary-foreground shadow-lg transition-transform',
          enabled ? 'translate-x-6' : 'translate-x-1'
        )}
      />
    </button>
  );
}

interface SettingsSectionProps {
  title: string;
  description: string;
  children: ReactNode;
}

function SettingsSection({ title, description, children }: SettingsSectionProps) {
  return (
    <div
      data-slot="settings-section"
      className="card-neon flex flex-col gap-4 rounded-xl border bg-surface-raised p-6"
    >
      <div>
        <h3 className="text-sm font-semibold text-foreground">{title}</h3>
        <p className="mt-0.5 text-xs text-foreground-subtle">{description}</p>
      </div>
      {children}
    </div>
  );
}

function getInitials(email: string | null): string {
  if (!email) return '?';
  const parts = email.split('@')[0] || '';
  const words = parts
    .replace(/[^a-z0-9]/gi, ' ')
    .split(/\s+/)
    .filter(Boolean);
  if (words.length >= 2) return (words[0][0] + words[1][0]).toUpperCase();
  if (parts.length >= 2) return parts.slice(0, 2).toUpperCase();
  return parts[0]?.toUpperCase() ?? '?';
}

const PLAN_LABELS: Record<string, string> = {
  starter: 'Starter',
  creator: 'Creator',
  pro: 'Pro',
  enterprise: 'Enterprise',
  free: 'Plano gratuito',
};

function formatPlanExpiration(trialEndsAt: string | null | undefined): string | null {
  if (!trialEndsAt) return null;
  try {
    const d = new Date(trialEndsAt);
    if (Number.isNaN(d.getTime())) return null;
    return d.toLocaleDateString(undefined, { day: '2-digit', month: 'long', year: 'numeric' });
  } catch {
    return null;
  }
}

function PerfilTab() {
  const { user } = useAuth();
  const [billingMe, setBillingMe] = useState<BillingMeDto | null>(null);
  const [billingLoading, setBillingLoading] = useState(true);

  const loadBilling = useCallback(() => {
    setBillingLoading(true);
    void getBillingMe()
      .then((d) => setBillingMe(d))
      .catch(() => setBillingMe(null))
      .finally(() => setBillingLoading(false));
  }, []);

  useEffect(() => {
    loadBilling();
  }, [loadBilling]);

  const displayEmail = user?.email ?? '';
  const displayRole = user?.role ?? 'USER';
  const planKey = (
    billingMe?.subscription.plan ??
    user?.subscription_plan ??
    'starter'
  ).toLowerCase();
  const planLabel = PLAN_LABELS[planKey] ?? planKey;
  /** Pro é o último plano com checkout; Enterprise só por contato — sem CTA para billing. */
  const canSelfServeUpgrade = planKey !== 'pro' && planKey !== 'enterprise';

  const sub = billingMe?.subscription;
  const trialEndsAtUser = user?.trial_ends_at;
  const expirationFormattedLegacy = formatPlanExpiration(trialEndsAtUser ?? null);

  let dueLine: string;
  if (billingLoading) {
    dueLine = t('settings.planLoading', 'A carregar…');
  } else if (sub?.trial_active && sub.trial_ends_at) {
    dueLine = `${t('billing.trialUntil', 'Trial ativo até')} ${new Date(
      sub.trial_ends_at
    ).toLocaleString('pt-BR', {
      dateStyle: 'short',
      timeStyle: 'short',
    })}`;
  } else {
    dueLine = `${t('settings.planDueDate', 'Data de vencimento')}: ${expirationFormattedLegacy ?? t('settings.planRenewalAuto', 'Renovação automática')}`;
  }

  const slotsLine =
    !billingLoading && billingMe
      ? `${t('billing.launchSlots', 'Slots de lançamentos')}: ${billingMe.subscription.launch_slots_max}`
      : null;

  return (
    <div className="flex flex-col gap-6">
      <SettingsSection
        title={t('settings.personalInfo', 'Informações Pessoais')}
        description={t('settings.personalInfoDesc', 'Seus dados do perfil')}
      >
        <div className="flex items-center gap-4">
          <div
            data-slot="avatar"
            className="flex h-16 w-16 shrink-0 items-center justify-center rounded-full bg-primary text-xl font-bold text-primary-foreground"
          >
            {getInitials(user?.email ?? null)}
          </div>
          <div className="flex flex-col gap-1">
            <p className="text-sm font-semibold text-foreground">{displayEmail || '—'}</p>
            <p className="text-xs text-foreground-subtle capitalize">{displayRole}</p>
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="flex flex-col gap-1.5">
            <label htmlFor="email" className="text-xs font-medium text-foreground-subtle">
              {t('settings.emailLabel', 'Email')}
            </label>
            <input
              id="email"
              type="email"
              value={displayEmail}
              readOnly
              className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring read-only:cursor-default read-only:opacity-80"
            />
          </div>
        </div>
      </SettingsSection>

      <SettingsSection
        title={t('settings.planCurrent', 'Plano Atual')}
        description={t(
          'settings.planCurrentDesc',
          'Seu plano, slots e vencimento (dados da assinatura)'
        )}
      >
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between rounded-lg border border-primary/20 bg-primary-glow p-4">
          <div className="flex min-w-0 flex-col gap-1">
            {billingLoading ? (
              <div className="flex items-center gap-2 text-foreground-subtle">
                <Loader2 className="size-4 animate-spin shrink-0" />
                <span className="text-sm">{t('settings.planLoading', 'A carregar…')}</span>
              </div>
            ) : (
              <>
                <span className="text-sm font-bold text-foreground">{planLabel}</span>
                {slotsLine ? (
                  <span className="text-xs text-foreground-subtle">{slotsLine}</span>
                ) : null}
                <span className="text-xs text-foreground-subtle">{dueLine}</span>
                {planKey === 'starter' && !sub?.trial_active && !expirationFormattedLegacy && (
                  <span className="text-xs text-foreground-subtle">
                    {t('settings.planStarterUpgradeHint', 'Faça upgrade para mais slots.')}
                  </span>
                )}
              </>
            )}
          </div>
          {canSelfServeUpgrade ? (
            <Link
              href="/dashboard/billing"
              className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-lg bg-brand px-4 py-2.5 text-sm font-medium text-brand-foreground transition-colors hover:bg-brand/90"
            >
              <CreditCard className="size-4" />
              {t('settings.upgradePlan', 'Fazer upgrade')}
              <ChevronRight className="size-4" />
            </Link>
          ) : (
            <div className="flex shrink-0 flex-col items-stretch gap-2 sm:items-end">
              <button
                type="button"
                disabled
                className="inline-flex cursor-not-allowed items-center justify-center gap-1.5 rounded-lg bg-muted px-4 py-2.5 text-sm font-medium text-muted-foreground opacity-70"
              >
                <CreditCard className="size-4" />
                {t('settings.upgradePlan', 'Fazer upgrade')}
                <ChevronRight className="size-4" />
              </button>
            </div>
          )}
        </div>
      </SettingsSection>

      <SettingsSection
        title={t('settings.platformPayments', 'Pagamentos na plataforma')}
        description={t(
          'settings.platformPaymentsDesc',
          'Histórico de tentativas de pagamento (cartão, PIX, etc.)'
        )}
      >
        <BillingSubscriptionHistory
          billingMe={billingMe}
          loading={billingLoading}
          mode="payments-only"
        />
      </SettingsSection>
    </div>
  );
}

function NotificacoesTab() {
  const [settings, setSettings] = useState<StoredNotifications>(defaultNotifications);

  useEffect(() => {
    setSettings(loadStoredNotifications());
  }, []);

  const persist = (next: Partial<StoredNotifications>) => {
    const nextFull = { ...settings, ...next };
    setSettings(nextFull);
    saveSettings(nextFull, loadStoredPreferencias());
  };

  return (
    <div className="flex flex-col gap-6">
      <SettingsSection
        title={t('settings.emailNotifications', 'Notificações por Email')}
        description={t(
          'settings.emailNotificationsDesc',
          'Configure quais emails você deseja receber'
        )}
      >
        <div className="flex flex-col gap-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Mail className="size-4 text-foreground-subtle" />
              <div>
                <p className="text-sm font-medium text-foreground">
                  {t('settings.notifOutlierTitle', 'Alertas de Outliers')}
                </p>
                <p className="text-xs text-foreground-subtle">
                  {t(
                    'settings.notifOutlierDesc',
                    'Receba emails quando novos outliers forem detectados'
                  )}
                </p>
              </div>
            </div>
            <ToggleSwitch
              enabled={settings.emailOutliers}
              onToggle={() => persist({ emailOutliers: !settings.emailOutliers })}
              label={t('settings.outlierAlertsLabel', 'Alertas de outliers por email')}
            />
          </div>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Mail className="size-4 text-foreground-subtle" />
              <div>
                <p className="text-sm font-medium text-foreground">
                  {t('settings.notifWeeklyTitle', 'Relatório Semanal')}
                </p>
                <p className="text-xs text-foreground-subtle">
                  {t('settings.notifWeeklyDesc', 'Resumo semanal dos nichos monitorados')}
                </p>
              </div>
            </div>
            <ToggleSwitch
              enabled={settings.emailWeekly}
              onToggle={() => persist({ emailWeekly: !settings.emailWeekly })}
              label={t('settings.weeklyReportLabel', 'Relatório semanal por email')}
            />
          </div>
        </div>
      </SettingsSection>

      <SettingsSection
        title={t('settings.pushNotifications', 'Notificações Push')}
        description={t('settings.pushNotificationsDesc', 'Notificações em tempo real no navegador')}
      >
        <div className="flex flex-col gap-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Smartphone className="size-4 text-foreground-subtle" />
              <div>
                <p className="text-sm font-medium text-foreground">
                  {t('settings.pushNewOutlierTitle', 'Novo Outlier Detectado')}
                </p>
                <p className="text-xs text-foreground-subtle">
                  {t('settings.pushNewOutlierDesc', 'Notificação imediata ao detectar um outlier')}
                </p>
              </div>
            </div>
            <ToggleSwitch
              enabled={settings.pushNewOutlier}
              onToggle={() => persist({ pushNewOutlier: !settings.pushNewOutlier })}
              label={t('settings.pushOutlierLabel', 'Push de novo outlier')}
            />
          </div>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Smartphone className="size-4 text-foreground-subtle" />
              <div>
                <p className="text-sm font-medium text-foreground">
                  {t('settings.pushChannelTitle', 'Alerta de Canal')}
                </p>
                <p className="text-xs text-foreground-subtle">
                  {t('settings.pushChannelDesc', 'Quando um canal rastreado publicar novo vídeo')}
                </p>
              </div>
            </div>
            <ToggleSwitch
              enabled={settings.pushChannelAlert}
              onToggle={() => persist({ pushChannelAlert: !settings.pushChannelAlert })}
              label={t('settings.pushChannelLabel', 'Push de alerta de canal')}
            />
          </div>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Smartphone className="size-4 text-foreground-subtle" />
              <div>
                <p className="text-sm font-medium text-foreground">
                  {t('settings.pushNicheTitle', 'Atualização de Nicho')}
                </p>
                <p className="text-xs text-foreground-subtle">
                  {t('settings.pushNicheDesc', 'Mudanças significativas nos nichos monitorados')}
                </p>
              </div>
            </div>
            <ToggleSwitch
              enabled={settings.pushNicheUpdate}
              onToggle={() => persist({ pushNicheUpdate: !settings.pushNicheUpdate })}
              label={t('settings.pushNicheLabel', 'Push de atualização de nicho')}
            />
          </div>
        </div>
      </SettingsSection>
    </div>
  );
}

function PreferenciasTab() {
  const [prefs, setPrefs] = useState<StoredPreferencias>(defaultPreferencias);
  const [exportLoading, setExportLoading] = useState(false);
  const [deleteModalOpen, setDeleteModalOpen] = useState(false);
  const [deleteConfirm, setDeleteConfirm] = useState(false);
  const [deletePassword, setDeletePassword] = useState('');
  const [deleteLoading, setDeleteLoading] = useState(false);
  const { logout } = useAuth();

  useEffect(() => {
    setPrefs(loadStoredPreferencias());
  }, []);

  const persist = (next: Partial<StoredPreferencias>) => {
    const nextFull = { ...prefs, ...next };
    setPrefs(nextFull);
    saveSettings(loadStoredNotifications(), nextFull);
  };

  const handleExport = async () => {
    setExportLoading(true);
    try {
      const data = await exportUserData();
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `tubequant-export-${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
      URL.revokeObjectURL(url);
      toast.success(t('settings.exportSuccess', 'Dados exportados com sucesso'));
    } catch (e) {
      toast.error(
        e instanceof Error ? e.message : t('settings.exportError', 'Erro ao exportar dados')
      );
    } finally {
      setExportLoading(false);
    }
  };

  const handleDeleteAccount = async () => {
    if (!deleteConfirm) {
      toast.error(t('settings.deleteConfirmHint', 'Marque a confirmação para excluir sua conta'));
      return;
    }
    setDeleteLoading(true);
    try {
      await deleteAccount({ password: deletePassword || undefined, confirm: deleteConfirm });
      toast.success(t('settings.deleteSuccess', 'Conta excluída'));
      logout();
      window.location.href = '/';
    } catch (e) {
      toast.error(
        e instanceof Error ? e.message : t('settings.deleteError', 'Erro ao excluir conta')
      );
    } finally {
      setDeleteLoading(false);
    }
  };

  return (
    <div className="flex flex-col gap-6">
      <SettingsSection
        title={t('settings.location', 'Localização')}
        description={t('settings.locationDesc', 'Idioma e fuso horário da aplicação')}
      >
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="flex flex-col gap-1.5">
            <label
              htmlFor="language"
              className="flex items-center gap-1.5 text-xs font-medium text-foreground-subtle"
            >
              <Globe className="size-3.5" />
              {t('settings.languageLabel', 'Idioma')}
            </label>
            <select
              id="language"
              value={prefs.language}
              onChange={(e) => persist({ language: e.target.value })}
              className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
            >
              <option value="pt-BR">{t('settings.langPtBr', 'Português (BR)')}</option>
              <option value="en">{t('settings.langEn', 'English')}</option>
              <option value="es">{t('settings.langEs', 'Español')}</option>
            </select>
          </div>
          <div className="flex flex-col gap-1.5">
            <label
              htmlFor="timezone"
              className="flex items-center gap-1.5 text-xs font-medium text-foreground-subtle"
            >
              <Clock className="size-3.5" />
              {t('settings.timezoneLabel', 'Fuso Horário')}
            </label>
            <select
              id="timezone"
              value={prefs.timezone}
              onChange={(e) => persist({ timezone: e.target.value })}
              className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
            >
              <option value="America/Sao_Paulo">
                {t('settings.brasiliaTz', 'Brasília (GMT-3)')}
              </option>
              <option value="America/New_York">Nova York (GMT-5)</option>
              <option value="Europe/London">Londres (GMT+0)</option>
            </select>
          </div>
        </div>
      </SettingsSection>

      <SettingsSection
        title={t('settings.outlierDetection', 'Detecção de Outliers')}
        description={t(
          'settings.outlierDetectionDesc',
          'Configure os parâmetros de detecção (salvo localmente)'
        )}
      >
        <div className="flex flex-col gap-4">
          <div className="flex flex-col gap-1.5">
            <label htmlFor="vph-threshold" className="text-xs font-medium text-foreground-subtle">
              {t('settings.vphThresholdLabel', 'Limite mínimo de VPH para outlier')}
            </label>
            <input
              id="vph-threshold"
              type="number"
              value={prefs.vphThreshold}
              onChange={(e) => persist({ vphThreshold: e.target.value })}
              className="max-w-[200px] rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
            />
            <p className="text-[11px] text-foreground-subtle">
              {t(
                'settings.vphThresholdHint',
                'Vídeos com VPH acima deste valor serão classificados como outliers'
              )}
            </p>
          </div>
        </div>
      </SettingsSection>

      <SettingsSection
        title={t('settings.dataPrivacy', 'Dados e Privacidade')}
        description={t('settings.dataPrivacyDesc', 'Controle seus dados na plataforma')}
      >
        <div className="flex flex-col gap-3">
          <button
            type="button"
            onClick={handleExport}
            disabled={exportLoading}
            className="w-fit rounded-lg border border-border px-4 py-2 text-sm font-medium text-foreground transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
          >
            {exportLoading ? (
              <>
                <Loader2 className="mr-2 inline size-4 animate-spin" />
                {t('settings.exporting', 'Exportando…')}
              </>
            ) : (
              t('settings.exportMyData', 'Exportar Meus Dados')
            )}
          </button>
          <button
            type="button"
            onClick={() => setDeleteModalOpen(true)}
            className="w-fit rounded-lg border border-destructive/30 px-4 py-2 text-sm font-medium text-destructive transition-colors hover:bg-destructive/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {t('settings.deleteMyAccount', 'Excluir Minha Conta')}
          </button>
        </div>
      </SettingsSection>

      <Dialog
        open={deleteModalOpen}
        onOpenChange={setDeleteModalOpen}
        title={t('settings.deleteAccount', 'Excluir Conta')}
        description="Tem certeza que deseja excluir sua conta?"
        preventCloseOnLoading={true}
        loading={deleteLoading}
      >
        <DialogContent>
          <div className="flex flex-col gap-3">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={deleteConfirm}
                onChange={(e) => setDeleteConfirm(e.target.checked)}
                className="rounded border-border"
                disabled={deleteLoading}
              />
              <span className="text-sm text-foreground">
                Confirmo que desejo excluir minha conta
              </span>
            </label>
            <div className="flex flex-col gap-1.5">
              <label
                htmlFor="delete-password"
                className="text-xs font-medium text-foreground-subtle"
              >
                Senha (se sua conta usa email/senha)
              </label>
              <input
                id="delete-password"
                type="password"
                value={deletePassword}
                onChange={(e) => setDeletePassword(e.target.value)}
                placeholder={t('settings.passwordPlaceholder', 'Digite sua senha')}
                className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                disabled={deleteLoading}
              />
            </div>
          </div>
        </DialogContent>

        <DialogFooter>
          <button
            type="button"
            onClick={() => !deleteLoading && setDeleteModalOpen(false)}
            className="rounded-lg border border-border px-4 py-2 text-sm font-medium text-foreground hover:bg-accent"
            disabled={deleteLoading}
          >
            {t('common.cancel', 'Cancelar')}
          </button>
          <button
            type="button"
            onClick={handleDeleteAccount}
            disabled={deleteLoading || !deleteConfirm}
            className="rounded-lg bg-destructive px-4 py-2 text-sm font-semibold text-destructive-foreground hover:bg-destructive/90 disabled:opacity-50"
          >
            {deleteLoading ? (
              <>
                <Loader2 className="mr-2 inline size-4 animate-spin" />
                Excluindo…
              </>
            ) : (
              t('settings.deleteAccount', 'Excluir Conta')
            )}
          </button>
        </DialogFooter>
      </Dialog>
    </div>
  );
}

function SegurancaTab() {
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmitPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!currentPassword.trim() || !newPassword.trim()) {
      toast.error('Preencha a senha atual e a nova senha.');
      return;
    }
    setLoading(true);
    try {
      await apiChangePassword({
        current_password: currentPassword,
        new_password: newPassword,
      });
      toast.success(t('settings.passwordChangedSuccess', 'Senha alterada com sucesso.'));
      setCurrentPassword('');
      setNewPassword('');
    } catch (err) {
      toast.error(
        err instanceof Error
          ? err.message
          : t('settings.passwordChangeError', 'Não foi possível alterar a senha.')
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col gap-6">
      <SettingsSection
        title={t('settings.changePassword', 'Alterar Senha')}
        description={t(
          'settings.changePasswordDesc',
          'Mantenha sua conta segura com uma senha forte'
        )}
      >
        <form onSubmit={handleSubmitPassword} className="flex flex-col gap-4">
          <div className="flex flex-col gap-1.5">
            <label
              htmlFor="current-password"
              className="text-xs font-medium text-foreground-subtle"
            >
              Senha Atual
            </label>
            <input
              id="current-password"
              type="password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              placeholder={t('settings.passwordCurrentPlaceholder', 'Digite sua senha atual')}
              className="max-w-sm rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring"
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <label htmlFor="new-password" className="text-xs font-medium text-foreground-subtle">
              Nova Senha
            </label>
            <input
              id="new-password"
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder={t('settings.passwordNewPlaceholder', 'Digite a nova senha')}
              className="max-w-sm rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="w-fit rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
          >
            {loading
              ? t('settings.savingPassword', 'Salvando…')
              : t('settings.updatePasswordButton', 'Atualizar Senha')}
          </button>
        </form>
      </SettingsSection>

      <SettingsSection
        title={t('settings.twoFactorTitle', 'Autenticação de Dois Fatores')}
        description={t('settings.twoFactorDesc', 'Adicione uma camada extra de segurança')}
      >
        <div className="flex items-center justify-between rounded-lg border border-border bg-surface/50 p-4">
          <div className="flex items-center gap-3">
            <Shield className="size-5 text-foreground-subtle" />
            <div>
              <p className="text-sm font-medium text-foreground">2FA via Aplicativo</p>
              <p className="text-xs text-foreground-subtle">
                {t('settings.comingSoon', 'Em breve.')}
              </p>
            </div>
          </div>
        </div>
      </SettingsSection>

      <SettingsSection
        title={t('settings.activeSessions', 'Sessões Ativas')}
        description={t('settings.activeSessionsDesc', 'Gerencie os dispositivos conectados')}
      >
        <div className="rounded-lg border border-border bg-surface/50 p-4">
          <p className="text-sm text-foreground-subtle">
            {t('settings.sessionsComingSoon', 'Visualização e encerramento de sessões em breve.')}
          </p>
        </div>
      </SettingsSection>
    </div>
  );
}

export function Configuracoes() {
  useLocale();
  const searchParams = useSearchParams();
  const tabParam = (searchParams?.get('tab') ?? null) as SettingsTab | null;
  const [activeTab, setActiveTab] = useState<SettingsTab>('perfil');

  useEffect(() => {
    if (tabParam && tabs.some((t) => t.id === tabParam)) {
      setActiveTab(tabParam);
    }
  }, [tabParam]);

  return (
    <div data-slot="configuracoes-page" className="flex flex-col gap-6">
      <div
        data-slot="settings-tabs"
        className="flex gap-1 overflow-x-auto rounded-xl border border-border bg-surface-raised p-1.5"
      >
        {tabs.map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setActiveTab(tab.id)}
            className={cn(
              'flex items-center gap-2 whitespace-nowrap rounded-lg px-4 py-2.5 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
              activeTab === tab.id
                ? 'bg-accent text-foreground'
                : 'text-foreground-subtle hover:text-foreground'
            )}
          >
            <tab.icon className="size-4" />
            {t(tab.labelKey, '')}
          </button>
        ))}
      </div>

      <div data-slot="settings-content">
        {activeTab === 'perfil' && <PerfilTab />}
        {activeTab === 'notificacoes' && <NotificacoesTab />}
        {activeTab === 'preferencias' && <PreferenciasTab />}
        {activeTab === 'seguranca' && <SegurancaTab />}
        {activeTab === 'dados_hibridos' && <HybridDataConfigPage />}
        {activeTab === 'llm' && <LLMConfigs />}
        {activeTab === 'audio' && <AudioConfigs />}
      </div>

      {(activeTab === 'notificacoes' || activeTab === 'preferencias') && (
        <div data-slot="settings-save" className="flex justify-end">
          <button
            type="button"
            onClick={() => {
              saveSettings(loadStoredNotifications(), loadStoredPreferencias());
              toast.success(t('settings.settingsSaved', 'Configurações salvas.'));
            }}
            className="flex items-center gap-2 rounded-lg bg-primary px-5 py-2.5 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <Save className="size-4" />
            {t('settings.saveChanges', 'Salvar Alterações')}
          </button>
        </div>
      )}
    </div>
  );
}
