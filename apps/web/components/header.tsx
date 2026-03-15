"use client";

import { Link } from '@/components/link'
import { useAuth } from "@/lib/contexts/auth-context";
import { Button } from "@/components/ui/button";
import { BarChart3, LogOut, LayoutDashboard } from "lucide-react";
import { useLocale } from "@/lib/contexts/locale-context";
import { t } from "@/lib/i18n/translate";

export function Header() {
  useLocale();
  const { user, logout, isLoading } = useAuth();

  return (
    <header className="sticky top-0 z-50 border-b border-border bg-surface/95 backdrop-blur supports-backdrop-filter:bg-surface/80">
      <div className="mx-auto flex h-14 max-w-7xl items-center justify-between px-4 sm:px-6">
        <Link href="/" className="flex items-center gap-2">
          <BarChart3 className="h-7 w-7 text-brand" />
          <span className="text-lg font-semibold tracking-tight">TubeQuant</span>
        </Link>
        <nav className="flex items-center gap-3">
          {!isLoading && user && (
            <>
              <Link href="/dashboard">
                <Button variant="ghost" size="sm">
                  <LayoutDashboard className="h-4 w-4 mr-1" />
                  Dashboard
                </Button>
              </Link>
              <Button variant="ghost" size="sm" onClick={logout}>
                <LogOut className="h-4 w-4 mr-1" />
                {t('common.logout', 'Sair')}
              </Button>
            </>
          )}
          {!isLoading && !user && (
            <>
              <Link href="/login">
                <Button variant="ghost" size="sm">{t('auth.signIn', 'Entrar')}</Button>
              </Link>
              <Link href="/cadastro">
                <Button size="sm">{t('auth.signUp', 'Cadastre-se')}</Button>
              </Link>
            </>
          )}
        </nav>
      </div>
    </header>
  );
}
