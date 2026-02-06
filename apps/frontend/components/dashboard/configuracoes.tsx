'use client'

import type { ReactNode } from 'react'
import { useState } from 'react'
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
} from 'lucide-react'
import { cn } from '@/lib/utils'

type SettingsTab = 'perfil' | 'notificacoes' | 'preferencias' | 'seguranca'

const tabs: { id: SettingsTab; label: string; icon: typeof User }[] = [
  { id: 'perfil', label: 'Perfil', icon: User },
  { id: 'notificacoes', label: 'Notificações', icon: Bell },
  { id: 'preferencias', label: 'Preferências', icon: Palette },
  { id: 'seguranca', label: 'Segurança', icon: Shield },
]

interface ToggleSwitchProps {
  enabled: boolean
  onToggle: () => void
  label: string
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
  )
}

interface SettingsSectionProps {
  title: string
  description: string
  children: ReactNode
}

function SettingsSection({ title, description, children }: SettingsSectionProps) {
  return (
    <div
      data-slot="settings-section"
      className="flex flex-col gap-4 rounded-xl border border-border bg-surface-raised p-6"
    >
      <div>
        <h3 className="text-sm font-semibold text-foreground">{title}</h3>
        <p className="mt-0.5 text-xs text-foreground-subtle">{description}</p>
      </div>
      {children}
    </div>
  )
}

function PerfilTab() {
  return (
    <div className="flex flex-col gap-6">
      <SettingsSection title="Informações Pessoais" description="Atualize seus dados do perfil">
        <div className="flex items-center gap-4">
          <div className="flex h-16 w-16 shrink-0 items-center justify-center rounded-full bg-primary text-xl font-bold text-primary-foreground">
            JD
          </div>
          <div className="flex flex-col gap-1">
            <p className="text-sm font-semibold text-foreground">João da Silva</p>
            <p className="text-xs text-foreground-subtle">Plano Pro - Ativo</p>
            <button
              type="button"
              className="mt-1 text-xs font-medium text-primary transition-colors hover:text-primary/80 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              Alterar foto
            </button>
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="flex flex-col gap-1.5">
            <label htmlFor="name" className="text-xs font-medium text-foreground-subtle">
              Nome
            </label>
            <input
              id="name"
              type="text"
              defaultValue="João da Silva"
              className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <label htmlFor="email" className="text-xs font-medium text-foreground-subtle">
              Email
            </label>
            <input
              id="email"
              type="email"
              defaultValue="joao@email.com"
              className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
            />
          </div>
        </div>
      </SettingsSection>

      <SettingsSection title="Plano Atual" description="Gerencie sua assinatura">
        <div className="flex items-center justify-between rounded-lg border border-primary/20 bg-primary-glow p-4">
          <div className="flex flex-col gap-0.5">
            <span className="text-sm font-bold text-foreground">TubeQuant Pro</span>
            <span className="text-xs text-foreground-subtle">R$ 97/mês - Renova em 15 Mar 2026</span>
          </div>
          <button
            type="button"
            className="rounded-lg border border-border px-3 py-1.5 text-xs font-medium text-foreground transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            Gerenciar
          </button>
        </div>
      </SettingsSection>
    </div>
  )
}

function NotificacoesTab() {
  const [emailOutliers, setEmailOutliers] = useState(true)
  const [emailWeekly, setEmailWeekly] = useState(true)
  const [pushNewOutlier, setPushNewOutlier] = useState(false)
  const [pushChannelAlert, setPushChannelAlert] = useState(true)
  const [pushNicheUpdate, setPushNicheUpdate] = useState(false)

  return (
    <div className="flex flex-col gap-6">
      <SettingsSection title="Notificações por Email" description="Configure quais emails você deseja receber">
        <div className="flex flex-col gap-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Mail className="size-4 text-foreground-subtle" />
              <div>
                <p className="text-sm font-medium text-foreground">Alertas de Outliers</p>
                <p className="text-xs text-foreground-subtle">Receba emails quando novos outliers forem detectados</p>
              </div>
            </div>
            <ToggleSwitch enabled={emailOutliers} onToggle={() => setEmailOutliers(!emailOutliers)} label="Alertas de outliers por email" />
          </div>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Mail className="size-4 text-foreground-subtle" />
              <div>
                <p className="text-sm font-medium text-foreground">Relatório Semanal</p>
                <p className="text-xs text-foreground-subtle">Resumo semanal dos nichos monitorados</p>
              </div>
            </div>
            <ToggleSwitch enabled={emailWeekly} onToggle={() => setEmailWeekly(!emailWeekly)} label="Relatório semanal por email" />
          </div>
        </div>
      </SettingsSection>

      <SettingsSection title="Notificações Push" description="Notificações em tempo real no navegador">
        <div className="flex flex-col gap-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Smartphone className="size-4 text-foreground-subtle" />
              <div>
                <p className="text-sm font-medium text-foreground">Novo Outlier Detectado</p>
                <p className="text-xs text-foreground-subtle">Notificação imediata ao detectar um outlier</p>
              </div>
            </div>
            <ToggleSwitch enabled={pushNewOutlier} onToggle={() => setPushNewOutlier(!pushNewOutlier)} label="Push de novo outlier" />
          </div>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Smartphone className="size-4 text-foreground-subtle" />
              <div>
                <p className="text-sm font-medium text-foreground">Alerta de Canal</p>
                <p className="text-xs text-foreground-subtle">Quando um canal rastreado publicar novo vídeo</p>
              </div>
            </div>
            <ToggleSwitch enabled={pushChannelAlert} onToggle={() => setPushChannelAlert(!pushChannelAlert)} label="Push de alerta de canal" />
          </div>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Smartphone className="size-4 text-foreground-subtle" />
              <div>
                <p className="text-sm font-medium text-foreground">Atualização de Nicho</p>
                <p className="text-xs text-foreground-subtle">Mudanças significativas nos nichos monitorados</p>
              </div>
            </div>
            <ToggleSwitch enabled={pushNicheUpdate} onToggle={() => setPushNicheUpdate(!pushNicheUpdate)} label="Push de atualização de nicho" />
          </div>
        </div>
      </SettingsSection>
    </div>
  )
}

function PreferenciasTab() {
  const [language, setLanguage] = useState('pt-BR')
  const [timezone, setTimezone] = useState('America/Sao_Paulo')
  const [vphThreshold, setVphThreshold] = useState('3000')

  return (
    <div className="flex flex-col gap-6">
      <SettingsSection title="Localização" description="Idioma e fuso horário da aplicação">
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="flex flex-col gap-1.5">
            <label htmlFor="language" className="flex items-center gap-1.5 text-xs font-medium text-foreground-subtle">
              <Globe className="size-3.5" />
              Idioma
            </label>
            <select
              id="language"
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
            >
              <option value="pt-BR">Português (BR)</option>
              <option value="en">English</option>
              <option value="es">Español</option>
            </select>
          </div>
          <div className="flex flex-col gap-1.5">
            <label htmlFor="timezone" className="flex items-center gap-1.5 text-xs font-medium text-foreground-subtle">
              <Clock className="size-3.5" />
              Fuso Horário
            </label>
            <select
              id="timezone"
              value={timezone}
              onChange={(e) => setTimezone(e.target.value)}
              className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
            >
              <option value="America/Sao_Paulo">Brasília (GMT-3)</option>
              <option value="America/New_York">Nova York (GMT-5)</option>
              <option value="Europe/London">Londres (GMT+0)</option>
            </select>
          </div>
        </div>
      </SettingsSection>

      <SettingsSection title="Detecção de Outliers" description="Configure os parâmetros de detecção">
        <div className="flex flex-col gap-4">
          <div className="flex flex-col gap-1.5">
            <label htmlFor="vph-threshold" className="text-xs font-medium text-foreground-subtle">
              Limite mínimo de VPH para outlier
            </label>
            <input
              id="vph-threshold"
              type="number"
              value={vphThreshold}
              onChange={(e) => setVphThreshold(e.target.value)}
              className="max-w-[200px] rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
            />
            <p className="text-[11px] text-foreground-subtle">
              Vídeos com VPH acima deste valor serão classificados como outliers
            </p>
          </div>
        </div>
      </SettingsSection>

      <SettingsSection title="Dados e Privacidade" description="Controle seus dados na plataforma">
        <div className="flex flex-col gap-3">
          <button
            type="button"
            className="w-fit rounded-lg border border-border px-4 py-2 text-sm font-medium text-foreground transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            Exportar Meus Dados
          </button>
          <button
            type="button"
            className="w-fit rounded-lg border border-destructive/30 px-4 py-2 text-sm font-medium text-destructive transition-colors hover:bg-destructive/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            Excluir Minha Conta
          </button>
        </div>
      </SettingsSection>
    </div>
  )
}

function SegurancaTab() {
  const [twoFactor, setTwoFactor] = useState(false)

  return (
    <div className="flex flex-col gap-6">
      <SettingsSection title="Alterar Senha" description="Mantenha sua conta segura com uma senha forte">
        <div className="flex flex-col gap-4">
          <div className="flex flex-col gap-1.5">
            <label htmlFor="current-password" className="text-xs font-medium text-foreground-subtle">
              Senha Atual
            </label>
            <input
              id="current-password"
              type="password"
              placeholder="Digite sua senha atual"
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
              placeholder="Digite a nova senha"
              className="max-w-sm rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring"
            />
          </div>
          <button
            type="button"
            className="w-fit rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            Atualizar Senha
          </button>
        </div>
      </SettingsSection>

      <SettingsSection title="Autenticação de Dois Fatores" description="Adicione uma camada extra de segurança">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Shield className="size-5 text-foreground-subtle" />
            <div>
              <p className="text-sm font-medium text-foreground">2FA via Aplicativo</p>
              <p className="text-xs text-foreground-subtle">
                {twoFactor ? 'Ativado - Proteção extra habilitada' : 'Desativado - Recomendamos ativar'}
              </p>
            </div>
          </div>
          <ToggleSwitch enabled={twoFactor} onToggle={() => setTwoFactor(!twoFactor)} label="Autenticação de dois fatores" />
        </div>
      </SettingsSection>

      <SettingsSection title="Sessões Ativas" description="Gerencie os dispositivos conectados">
        <div className="flex flex-col gap-3">
          {[
            { device: 'Chrome - macOS', location: 'São Paulo, BR', current: true },
            { device: 'Safari - iPhone', location: 'São Paulo, BR', current: false },
          ].map((session) => (
            <div key={session.device} className="flex items-center justify-between rounded-lg border border-border p-3">
              <div className="flex flex-col gap-0.5">
                <p className="text-sm font-medium text-foreground">
                  {session.device}
                  {session.current && (
                    <span className="ml-2 inline-flex items-center rounded-full bg-primary-glow px-2 py-0.5 text-[10px] font-bold text-success">
                      Atual
                    </span>
                  )}
                </p>
                <p className="text-xs text-foreground-subtle">{session.location}</p>
              </div>
              {!session.current && (
                <button
                  type="button"
                  className="rounded-lg px-3 py-1.5 text-xs font-medium text-destructive transition-colors hover:bg-destructive/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  Encerrar
                </button>
              )}
            </div>
          ))}
        </div>
      </SettingsSection>
    </div>
  )
}

export function Configuracoes() {
  const [activeTab, setActiveTab] = useState<SettingsTab>('perfil')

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
              activeTab === tab.id ? 'bg-accent text-foreground' : 'text-foreground-subtle hover:text-foreground'
            )}
          >
            <tab.icon className="size-4" />
            {tab.label}
          </button>
        ))}
      </div>

      <div data-slot="settings-content">
        {activeTab === 'perfil' && <PerfilTab />}
        {activeTab === 'notificacoes' && <NotificacoesTab />}
        {activeTab === 'preferencias' && <PreferenciasTab />}
        {activeTab === 'seguranca' && <SegurancaTab />}
      </div>

      <div data-slot="settings-save" className="flex justify-end">
        <button
          type="button"
          className="flex items-center gap-2 rounded-lg bg-primary px-5 py-2.5 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <Save className="size-4" />
          Salvar Alterações
        </button>
      </div>
    </div>
  )
}
