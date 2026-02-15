import type { Metadata } from 'next';
import { Toaster } from '@/components/toaster';
import { ThemeProvider } from '@/components/theme-provider';
import { AuthProvider } from '@/lib/contexts/auth-context';
import { DiscoveryProvider } from '@/contexts/DiscoveryContext';
import './fonts.css';
import './globals.css';

export const metadata: Metadata = {
  title: 'TubeQuant - Monitoramento estratégico de YouTube',
  description: 'VPH, outliers e métricas em tempo real para canais.',
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="pt-BR" suppressHydrationWarning>
      <body className="font-sans antialiased">
        <ThemeProvider
          attribute="class"
          defaultTheme="system"
          enableSystem
          disableTransitionOnChange
        >
          <AuthProvider>
            <DiscoveryProvider>{children}</DiscoveryProvider>
          </AuthProvider>
        </ThemeProvider>
        <Toaster />
      </body>
    </html>
  );
}
