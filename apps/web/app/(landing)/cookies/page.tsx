import type { Metadata } from 'next';
import { LegalDocumentPage } from '@/components/landing/legal-document-page';

export const metadata: Metadata = {
  title: 'Política de Cookies | TubeQuant',
  description: 'Como o TubeQuant utiliza cookies e tecnologias semelhantes.',
};

export default function CookiesPage() {
  return <LegalDocumentPage slug="cookies" />;
}
