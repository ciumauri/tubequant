import type { Metadata } from 'next';
import { StubMarketingPage } from '@/components/landing/stub-marketing-page';

export const metadata: Metadata = {
  title: 'Blog | TubeQuant',
  description: 'Artigos e novidades sobre crescimento no YouTube e uso do TubeQuant.',
};

export default function BlogPage() {
  return <StubMarketingPage slug="blog" />;
}
