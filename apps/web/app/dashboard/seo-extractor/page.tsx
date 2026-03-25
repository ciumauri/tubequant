import { Metadata } from 'next';
import { SeoExtractor } from '@/components/dashboard/llm/seo-extractor';

export const metadata: Metadata = {
  title: 'SEO Extractor Plus | TubeQuant',
  description: 'Extraia elementos SEO virais de roteiros e transcrições',
};

export default function SeoExtractorPage() {
  return (
    <div className="container mx-auto py-6">
      <SeoExtractor />
    </div>
  );
}
