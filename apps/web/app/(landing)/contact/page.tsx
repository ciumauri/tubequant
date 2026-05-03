import type { Metadata } from 'next';
import { StubMarketingPage } from '@/components/landing/stub-marketing-page';

export const metadata: Metadata = {
  title: 'Contato | TubeQuant',
  description: 'Fale com o TubeQuant: suporte, parcerias e dúvidas gerais.',
};

export default function ContactPage() {
  return <StubMarketingPage slug="contact" />;
}
