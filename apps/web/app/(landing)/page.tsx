import { Metadata } from 'next';
import { HeroSection } from '@/components/landing/hero-section';
import { PainPointsSection } from '@/components/landing/pain-points-section';
import { SolutionSection } from '@/components/landing/solution-section';
import { FeaturesSection } from '@/components/landing/features-section';
import { QuizSection } from '@/components/landing/quiz-section';
import { ComparisonSection } from '@/components/landing/comparison-section';
import { PricingSection } from '@/components/landing/pricing-section';
import { TestimonialsSection } from '@/components/landing/testimonials-section';
import { Footer } from '@/components/landing/footer';
import { ThemeToggleLanding } from '@/components/landing/theme-toggle-landing';
import { LocaleSwitcherLanding } from '@/components/landing/locale-switcher-landing';

export const metadata: Metadata = {
  title: 'TubeQuant - Plataforma Inteligente de Análise YouTube | Starter & Pro',
  description:
    'Descubra o TubeQuant: ferramenta completa para análise de canais YouTube. Estimativa de ganhos precisa, vídeos em alta, e insights de crescimento. Planos Starter e Pro para criadores de todos os níveis.',
  keywords: [
    'análise youtube',
    'estimativa ganhos youtube',
    'ferramenta youtube',
    'tubequant',
    'youtube analytics',
    'crescimento canal youtube',
    'monetização youtube',
  ],
  authors: [{ name: 'TubeQuant Team' }],
  openGraph: {
    title: 'TubeQuant - Plataforma Inteligente de Análise YouTube',
    description:
      'Ferramenta completa para análise de canais YouTube com estimativa de ganhos precisa e insights de crescimento',
    type: 'website',
    locale: 'pt_BR',
    siteName: 'TubeQuant',
  },
  twitter: {
    card: 'summary_large_image',
    title: 'TubeQuant - Plataforma Inteligente de Análise YouTube',
    description:
      'Ferramenta completa para análise de canais YouTube com estimativa de ganhos precisa',
  },
  robots: {
    index: true,
    follow: true,
    googleBot: {
      index: true,
      follow: true,
      'max-video-preview': -1,
      'max-image-preview': 'large',
      'max-snippet': -1,
    },
  },
  verification: {
    google: 'your-google-verification-code',
  },
};

export default function LandingPage() {
  return (
    <main className="min-h-screen bg-background">
      <div className="fixed top-4 right-4 z-50 flex items-center gap-2">
        <LocaleSwitcherLanding />
        <ThemeToggleLanding />
      </div>
      <HeroSection />
      <PainPointsSection />
      <SolutionSection />
      <FeaturesSection />
      <QuizSection />
      <ComparisonSection />
      <PricingSection />
      <TestimonialsSection />
      <Footer />
    </main>
  );
}
