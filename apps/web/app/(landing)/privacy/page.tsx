import type { Metadata } from 'next';
import { LegalDocumentPage } from '@/components/landing/legal-document-page';

export const metadata: Metadata = {
  title: 'Política de Privacidade | TubeQuant',
  description:
    'Como o TubeQuant coleta, usa e protege dados pessoais, em conformidade com a LGPD.',
};

export default function PrivacyPage() {
  return <LegalDocumentPage slug="privacy" />;
}
