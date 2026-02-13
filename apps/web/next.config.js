/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  output: 'standalone',
  experimental: {
    serverActions: { bodySizeLimit: '2mb' },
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
