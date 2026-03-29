'use client';

import {
  Youtube,
  Twitter,
  Instagram,
  Linkedin,
  Mail,
  Phone,
  MapPin,
  ChevronRight,
} from 'lucide-react';
import { Link } from '@/components/link';
import { t } from '@/lib/i18n/translate';
import { useLocale } from '@/lib/contexts/locale-context';

export function Footer() {
  useLocale(); // Force re-render when locale changes

  const footerLinks = {
    product: [
      { name: t('landing.footer.product.resources', 'Recursos'), href: '#features' },
      { name: t('landing.footer.product.pricing', 'Preços'), href: '#pricing' },
      { name: t('landing.footer.product.cases', 'Cases de Sucesso'), href: '#testimonials' },
      { name: t('landing.footer.product.api', 'API'), href: '/api/docs' },
    ],
    company: [
      { name: t('landing.footer.company.about', 'Sobre Nós'), href: '/about' },
      { name: t('landing.footer.company.blog', 'Blog'), href: '/blog' },
      { name: t('landing.footer.company.careers', 'Carreiras'), href: '/careers' },
      { name: t('landing.footer.company.contact', 'Contato'), href: '/contact' },
    ],
    resources: [
      { name: t('landing.footer.resources.docs', 'Documentação'), href: '/docs' },
      { name: t('landing.footer.resources.tutorials', 'Tutoriais'), href: '/tutorials' },
      { name: t('landing.footer.resources.webinars', 'Webinars'), href: '/webinars' },
      { name: t('landing.footer.resources.community', 'Comunidade'), href: '/community' },
    ],
    legal: [
      { name: t('landing.footer.legal.terms', 'Termos de Uso'), href: '/terms' },
      { name: t('landing.footer.legal.privacy', 'Política de Privacidade'), href: '/privacy' },
      { name: t('landing.footer.legal.lgpd', 'LGPD'), href: '/lgpd' },
      { name: t('landing.footer.legal.cookies', 'Cookies'), href: '/cookies' },
    ],
  };

  const socialLinks = [
    { icon: Youtube, href: 'https://youtube.com/@tubequant', label: 'YouTube' },
    { icon: Twitter, href: 'https://twitter.com/tubequant', label: 'Twitter' },
    { icon: Instagram, href: 'https://instagram.com/tubequant', label: 'Instagram' },
    { icon: Linkedin, href: 'https://linkedin.com/company/tubequant', label: 'LinkedIn' },
  ];

  return (
    <footer className="bg-surface text-foreground border-t border-(--neon-border)">
      {/* Main Footer */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-6 gap-8">
          {/* Brand & Description */}
          <div className="lg:col-span-2">
            <div className="flex items-center mb-4">
              <div className="w-8 h-8 bg-primary rounded-lg mr-3 shadow-[0_0_12px_var(--primary-glow)]"></div>
              <span className="text-xl font-bold">TubeQuant</span>
            </div>
            <p className="text-muted-foreground mb-6 max-w-sm">
              {t(
                'landing.footer.description',
                'Plataforma inteligente para análise de canais YouTube. Transforme dados em crescimento real com nossas ferramentas avançadas.'
              )}
            </p>

            {/* Social Links */}
            <div className="flex space-x-4">
              {socialLinks.map((social, index) => (
                <a
                  key={index}
                  href={social.href}
                  className="w-10 h-10 bg-surface-raised rounded-lg flex items-center justify-center hover:bg-primary/10 hover:border hover:border-(--neon-border) transition-colors"
                  aria-label={social.label}
                >
                  <social.icon className="w-5 h-5" />
                </a>
              ))}
            </div>
          </div>

          {/* Product Links */}
          <div>
            <h3 className="font-semibold mb-4">{t('landing.footer.product.title', 'Produto')}</h3>
            <ul className="space-y-2">
              {footerLinks.product.map((link, index) => (
                <li key={index}>
                  <a
                    href={link.href}
                    className="text-muted-foreground hover:text-foreground transition-colors flex items-center"
                  >
                    <ChevronRight className="w-3 h-3 mr-1" />
                    {link.name}
                  </a>
                </li>
              ))}
            </ul>
          </div>

          {/* Company Links */}
          <div>
            <h3 className="font-semibold mb-4">{t('landing.footer.company.title', 'Empresa')}</h3>
            <ul className="space-y-2">
              {footerLinks.company.map((link, index) => (
                <li key={index}>
                  <a
                    href={link.href}
                    className="text-muted-foreground hover:text-foreground transition-colors flex items-center"
                  >
                    <ChevronRight className="w-3 h-3 mr-1" />
                    {link.name}
                  </a>
                </li>
              ))}
            </ul>
          </div>

          {/* Resources Links */}
          <div>
            <h3 className="font-semibold mb-4">
              {t('landing.footer.resources.title', 'Recursos')}
            </h3>
            <ul className="space-y-2">
              {footerLinks.resources.map((link, index) => (
                <li key={index}>
                  <a
                    href={link.href}
                    className="text-muted-foreground hover:text-foreground transition-colors flex items-center"
                  >
                    <ChevronRight className="w-3 h-3 mr-1" />
                    {link.name}
                  </a>
                </li>
              ))}
            </ul>
          </div>

          {/* Legal Links */}
          <div>
            <h3 className="font-semibold mb-4">{t('landing.footer.legal.title', 'Legal')}</h3>
            <ul className="space-y-2">
              {footerLinks.legal.map((link, index) => (
                <li key={index}>
                  <a
                    href={link.href}
                    className="text-muted-foreground hover:text-foreground transition-colors flex items-center"
                  >
                    <ChevronRight className="w-3 h-3 mr-1" />
                    {link.name}
                  </a>
                </li>
              ))}
            </ul>
          </div>
        </div>

        {/* Contact Info */}
        <div className="border-t border-border mt-12 pt-8">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <div className="flex items-center">
              <Mail className="w-5 h-5 text-primary mr-3" />
              <div>
                <div className="text-sm text-muted-foreground">
                  {t('landing.footer.contact.email', 'Email')}
                </div>
                <div className="text-foreground">contato@tubequant.com</div>
              </div>
            </div>
            <div className="flex items-center">
              <Phone className="w-5 h-5 text-primary mr-3" />
              <div>
                <div className="text-sm text-muted-foreground">
                  {t('landing.footer.contact.phone', 'Telefone')}
                </div>
                <div className="text-foreground">+55 11 9999-9999</div>
              </div>
            </div>
            <div className="flex items-center">
              <MapPin className="w-5 h-5 text-primary mr-3" />
              <div>
                <div className="text-sm text-muted-foreground">
                  {t('landing.footer.contact.address', 'Endereço')}
                </div>
                <div className="text-foreground">São Paulo, SP - Brasil</div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Bottom Footer */}
      <div className="border-t border-border">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
          <div className="flex flex-col md:flex-row justify-between items-center">
            <div className="text-muted-foreground text-sm mb-4 md:mb-0">
              {t('landing.footer.copyright', '© 2024 TubeQuant. Todos os direitos reservados.')}
            </div>
            <div className="flex items-center space-x-6 text-sm">
              <span className="text-muted-foreground">
                {t('landing.footer.madeWith', 'Feito com ❤️ no Brasil')}
              </span>
              <div className="flex items-center space-x-2">
                <img
                  src="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 16'%3E%3Crect width='24' height='16' fill='%23009739'/%3E%3Cpath d='M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z' fill='%23FEDD00'/%3E%3C/svg%3E"
                  alt="Brasil"
                  className="w-4 h-3"
                />
                <span className="text-muted-foreground">
                  {t('landing.footer.brazilian', 'Orgulhosamente brasileiro')}
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </footer>
  );
}
