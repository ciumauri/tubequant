import type { Metadata } from 'next';
import { StubMarketingPage } from '@/components/landing/stub-marketing-page';

export const metadata: Metadata = {
  title: 'Carreiras | TubeQuant',
  description: 'Trabalhe no TubeQuant. Vagas e cultura.',
};

export default function CareersPage() {
  return <StubMarketingPage slug="careers" />;
}
