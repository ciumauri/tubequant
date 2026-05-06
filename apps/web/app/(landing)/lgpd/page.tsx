import type { Metadata } from 'next';
import { LegalDocumentPage } from '@/components/landing/legal-document-page';

export const metadata: Metadata = {
  title: 'LGPD | TubeQuant',
  description:
    'Informações sobre a Lei Geral de Proteção de Dados e seus direitos como titular no TubeQuant.',
};

export default function LgpdPage() {
  return <LegalDocumentPage slug="lgpd" />;
}
