import type { Metadata } from 'next';
import { LegalDocumentPage } from '@/components/landing/legal-document-page';

export const metadata: Metadata = {
  title: 'Termos de Uso | TubeQuant',
  description:
    'Termos e condições de uso da plataforma TubeQuant para análise de dados de YouTube.',
};

export default function TermsPage() {
  return <LegalDocumentPage slug="terms" />;
}
