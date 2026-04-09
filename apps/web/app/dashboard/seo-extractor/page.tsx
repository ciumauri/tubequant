'use client';

import { useRouter } from 'next/navigation';
import { useEffect } from 'react';
import { useAuth } from '@/lib/contexts/auth-context';
import { DashboardShell } from '@/components/dashboard/dashboard-shell';
import { SeoExtractor } from '@/components/dashboard/llm/seo-extractor';

export default function SeoExtractorPage() {
  const { user, isLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && !user) {
      router.replace('/login');
    }
  }, [user, isLoading, router]);

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-surface">
        <div className="size-8 animate-spin rounded-full border-2 border-brand border-t-transparent" />
      </div>
    );
  }

  if (!user) return null;

  return (
    <DashboardShell>
      <SeoExtractor />
    </DashboardShell>
  );
}
