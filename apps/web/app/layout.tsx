import type { Metadata } from 'next';
import { Toaster } from '@/components/toaster';
import { ThemeProvider } from '@/components/theme-provider';
import { AuthProvider } from '@/lib/contexts/auth-context';
import { LocaleProvider } from '@/lib/contexts/locale-context';
import { DiscoveryProvider } from '@/contexts/DiscoveryContext';
import { PuterInit } from '@/components/puter-init';
import './fonts.css';
import './globals.css';

export const metadata: Metadata = {
  title: 'TubeQuant - Monitoramento estratégico de YouTube',
  description: 'VPH, outliers e métricas em tempo real para canais.',
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  const apiUrl = (process.env.NEXT_PUBLIC_API_URL || process.env.NEXT_PUBLIC_SERVER_URL || '').trim().replace(/\/$/, '');
  const scriptContent = apiUrl
    ? `window.__TUBEQUANT_API_URL__=${JSON.stringify(apiUrl)};`
    : '';
  return (
    <html lang="pt-BR" suppressHydrationWarning>
      <body className="font-sans antialiased">
        {scriptContent ? <script dangerouslySetInnerHTML={{ __html: scriptContent }} /> : null}
        <ThemeProvider
          attribute="class"
          defaultTheme="system"
          enableSystem
          disableTransitionOnChange
        >
          <AuthProvider>
            <LocaleProvider>
              <DiscoveryProvider>{children}</DiscoveryProvider>
            </LocaleProvider>
          </AuthProvider>
        </ThemeProvider>
        <PuterInit />
        <Toaster />
      </body>
    </html>
  );
}
