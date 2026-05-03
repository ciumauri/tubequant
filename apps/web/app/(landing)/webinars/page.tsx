import type { Metadata } from 'next';
import { StubMarketingPage } from '@/components/landing/stub-marketing-page';

export const metadata: Metadata = {
  title: 'Webinars | TubeQuant',
  description: 'Webinars e eventos ao vivo do TubeQuant.',
};

export default function WebinarsPage() {
  return <StubMarketingPage slug="webinars" />;
}
