import type { Metadata } from 'next';
import { StubMarketingPage } from '@/components/landing/stub-marketing-page';

export const metadata: Metadata = {
  title: 'Documentação | TubeQuant',
  description: 'Documentação e referência da API do TubeQuant.',
};

export default function DocsPage() {
  return <StubMarketingPage slug="docs" />;
}
