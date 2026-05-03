import type { Metadata } from 'next';
import { StubMarketingPage } from '@/components/landing/stub-marketing-page';

export const metadata: Metadata = {
  title: 'Tutoriais | TubeQuant',
  description: 'Tutoriais em vídeo e passo a passo para usar o TubeQuant.',
};

export default function TutorialsPage() {
  return <StubMarketingPage slug="tutorials" />;
}
