import type { Metadata } from 'next';
import { StubMarketingPage } from '@/components/landing/stub-marketing-page';

export const metadata: Metadata = {
  title: 'Sobre nós | TubeQuant',
  description:
    'Conheça o TubeQuant: análise inteligente de canais YouTube para criadores e equipes.',
};

export default function AboutPage() {
  return <StubMarketingPage slug="about" />;
}
