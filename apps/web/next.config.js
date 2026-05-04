/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  output: 'standalone',
  experimental: {
    serverActions: { bodySizeLimit: '2mb' },
  },
  async headers() {
    return [
      {
        source: '/:path*',
        headers: [
          { key: 'X-Frame-Options', value: 'SAMEORIGIN' },
          { key: 'X-Content-Type-Options', value: 'nosniff' },
          { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
          { key: 'Permissions-Policy', value: 'camera=(), microphone=(), geolocation=()' },
        ],
      },
    ];
  },
  // Rotas antigas (português) → rotas em inglês
  async redirects() {
    return [
      { source: '/dashboard/gerador-conteudo', destination: '/dashboard/content-generator', permanent: true },
      { source: '/dashboard/explorar-nichos', destination: '/dashboard/explore-niches', permanent: true },
      { source: '/dashboard/rastreador-canais', destination: '/dashboard/channel-tracker', permanent: true },
      { source: '/dashboard/banco-titulos', destination: '/dashboard/title-bank', permanent: true },
      { source: '/dashboard/estatisticas', destination: '/dashboard/channel-stats', permanent: true },
      { source: '/dashboard/ajuda', destination: '/dashboard/help', permanent: true },
      { source: '/dashboard/configuracoes', destination: '/dashboard/settings', permanent: true },
      { source: '/dashboard/llm-configs', destination: '/dashboard/settings', permanent: true },
      { source: '/dashboard/videos', destination: '/dashboard/video-explorer', permanent: true },
      { source: '/dashboard/niches', destination: '/dashboard/video-explorer', permanent: true },
    ];
  },
  // Encaminha /api/* para o backend (NEXT_PUBLIC_API_URL no Vercel). Assim o front sempre chama a mesma origem.
  async rewrites() {
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || process.env.NEXT_PUBLIC_SERVER_URL || '';
    const base = (typeof apiUrl === 'string' ? apiUrl : '').trim().replace(/\/$/, '');
    if (!base) return [];
    return [
      { source: '/api/:path*', destination: `${base}/api/:path*` },
    ];
  },
};

module.exports = nextConfig;
