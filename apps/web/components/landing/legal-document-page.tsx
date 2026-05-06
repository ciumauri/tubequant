'use client';

import { useEffect } from 'react';
import { ArrowLeft } from 'lucide-react';
import { Link } from '@/components/link';
import { Footer } from '@/components/landing/footer';
import { LocaleSwitcher } from '@/components/dashboard/locale-switcher';
import { ThemeToggleLanding } from '@/components/landing/theme-toggle-landing';
import { useLocale } from '@/lib/contexts/locale-context';
import {
  getLegalCommon,
  getLegalDocument,
  type LegalPageSlug,
} from '@/lib/legal-pages';

export function LegalDocumentPage({ slug }: { slug: LegalPageSlug }) {
  const { locale } = useLocale();
  const doc = getLegalDocument(locale, slug);
  const common = getLegalCommon(locale);

  useEffect(() => {
    document.title = doc.metaTitle;
    let meta = document.querySelector('meta[name="description"]');
    if (!meta) {
      meta = document.createElement('meta');
      meta.setAttribute('name', 'description');
      document.head.appendChild(meta);
    }
    meta.setAttribute('content', doc.metaDescription);
  }, [doc.metaTitle, doc.metaDescription]);

  return (
    <main className="min-h-screen bg-background">
      <div className="fixed top-4 right-4 z-50 flex items-center gap-4">
        <LocaleSwitcher />
        <ThemeToggleLanding />
      </div>
      <article className="mx-auto max-w-3xl px-4 pb-24 pt-16 md:pt-20">
        <Link
          href="/"
          className="mb-8 inline-flex items-center gap-2 text-sm text-muted-foreground transition-colors hover:text-foreground"
        >
          <ArrowLeft className="h-4 w-4 shrink-0" />
          {common.backToHome}
        </Link>
        <h1 className="mb-2 text-3xl font-bold tracking-tight text-foreground md:text-4xl">
          {doc.title}
        </h1>
        <p className="mb-10 text-sm text-muted-foreground">{doc.updated}</p>
        <div className="max-w-none">
          {doc.sections.map((section, i) => (
            <section key={i} className="mb-10 scroll-mt-24">
              <h2 className="mb-4 text-xl font-semibold text-foreground">{section.heading}</h2>
              {section.paragraphs.map((p, j) => (
                <p
                  key={j}
                  className="mb-4 leading-relaxed text-muted-foreground last:mb-0"
                >
                  {p}
                </p>
              ))}
            </section>
          ))}
        </div>
      </article>
      <Footer />
    </main>
  );
}
