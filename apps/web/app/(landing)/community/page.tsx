import type { Metadata } from 'next';
import { StubMarketingPage } from '@/components/landing/stub-marketing-page';

export const metadata: Metadata = {
  title: 'Comunidade | TubeQuant',
  description: 'Comunidade TubeQuant: redes e espaços para criadores.',
};

export default function CommunityPage() {
  return <StubMarketingPage slug="community" />;
}
