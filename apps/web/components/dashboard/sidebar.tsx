'use client';

import { useState, useEffect } from 'react';

import {
  LayoutDashboard,
  Compass,
  Radio,
  Music2,
  Settings,
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  ChevronUp,
  Zap,
  X,
  Search,
  ScanLine,
  BookOpen,
  BarChart2,
  BarChart3,
  Trophy,
  TrendingUp,
  DollarSign,
  HelpCircle,
  RefreshCw,
  Shield,
  Sparkles,
  Rocket,
  CreditCard,
  Wrench,
  Film,
  LayoutList,
  Wallet,
  Receipt,
  Globe,
} from 'lucide-react';
import { Link } from '@/components/link';
import { usePathname } from 'next/navigation';
import { cn } from '@/lib/utils';
import { useSidebar } from './sidebar-context';
import { useAuth } from '@/lib/contexts/auth-context';
import { PAGE_TITLES, type PageId } from './navigation-context';
import { useLocale } from '@/lib/contexts/locale-context';
import { t } from '@/lib/i18n/translate';
import { getSidebarModules, type SidebarModulesMap } from '@/lib/api/sidebar-modules';

type NavItem = { icon: typeof Rocket; page: PageId };
type NavGroupBase = { groupKey: string; items: NavItem[] };

const navGroupsBase: NavGroupBase[] = [
  {
    groupKey: 'creator',
    items: [
      { icon: LayoutDashboard, page: 'dashboard' },
      { icon: Rocket, page: 'my-launches' },
      { icon: BarChart2, page: 'keyword-analyzer' },
      { icon: Compass, page: 'niches' },
      { icon: Compass, page: 'explore-niches' },
      { icon: TrendingUp, page: 'channel-stats' },
      { icon: BarChart3, page: 'insights' },
      { icon: Trophy, page: 'ranking' },
    ],
  },
  {
    groupKey: 'ferramentas',
    items: [
      { icon: BookOpen, page: 'title-bank' },
      { icon: Search, page: 'channel-discovery' },
      { icon: ScanLine, page: 'channel-modeling' },
      { icon: Radio, page: 'channel-tracker' },
      { icon: Sparkles, page: 'content-generator' },
      { icon: Music2, page: 'music-studio' },
      { icon: DollarSign, page: 'earnings-estimator' },
    ],
  },
  {
    groupKey: 'seo',
    items: [{ icon: TrendingUp, page: 'seo-extractor' }],
  },
  {
    groupKey: 'config',
    items: [
      { icon: CreditCard, page: 'billing' },
      { icon: Settings, page: 'settings' },
    ],
  },
  { groupKey: 'support', items: [{ icon: HelpCircle, page: 'help' }] },
];

const adminNavGroupBase: NavGroupBase = {
  groupKey: 'admin',
  items: [
    { icon: Shield, page: 'admin-users' },
    { icon: Receipt, page: 'admin-payments' },
    { icon: LayoutList, page: 'admin-modules' },
    { icon: Globe, page: 'admin-discovery' },
    { icon: Film, page: 'admin-config' },
    { icon: Wallet, page: 'admin-gateways' },
  ],
};

const PAGE_ROUTES: Record<PageId, string> = {
  dashboard: '/dashboard',
  videos: '/dashboard/video-explorer',
  'starter-wizard': '/dashboard/starter-wizard',
  'my-launch': '/dashboard/my-launch',
  'my-launches': '/dashboard/my-launches',
  niches: '/dashboard/video-explorer',
  'content-plans': '/dashboard/content-plans',
  'content-generator': '/dashboard/content-generator',
  'kit-viral': '/dashboard/kit-viral',
  'music-studio': '/dashboard/music-studio',
  'keyword-analyzer': '/dashboard/keyword-analyzer',
  'explore-niches': '/dashboard/explore-niches',
  'channel-tracker': '/dashboard/channel-tracker',
  'title-bank': '/dashboard/title-bank',
  'channel-discovery': '/dashboard/channel-discovery',
  'channel-modeling': '/dashboard/channel-modeling',
  ranking: '/dashboard/ranking',
  'channel-stats': '/dashboard/channel-stats',
  insights: '/dashboard/insights',
  'earnings-estimator': '/dashboard/earnings-estimator',
  'seo-extractor': '/dashboard/seo-extractor',
  help: '/dashboard/help',
  'admin-scrapers': '/dashboard/admin-scrapers',
  'admin-users': '/dashboard/admin-users',
  'admin-payments': '/dashboard/admin-payments',
  'admin-modules': '/dashboard/admin-modules',
  'admin-discovery': '/dashboard/admin-discovery',
  'admin-config': '/dashboard/admin-config',
  'admin-gateways': '/dashboard/admin-gateways',
  settings: '/dashboard/settings',
  'llm-configs': '/dashboard/settings',
  billing: '/dashboard/billing',
};

function filterNavGroupsByVisibility(
  groups: NavGroupBase[],
  visibility: SidebarModulesMap,
  isAdmin: boolean
): NavGroupBase[] {
  return groups
    .map((group) => ({
      ...group,
      items: group.items.filter((item) => {
        const vis = visibility[item.page] ?? 'active';
        if (vis === 'hidden') return false;
        if (vis === 'test') return isAdmin;
        return true;
      }),
    }))
    .filter((g) => g.items.length > 0);
}

export function Sidebar() {
  const { collapsed, mobileOpen, mounted, toggle, closeMobile } = useSidebar();
  const { user } = useAuth();
  const isAdmin = user?.role === 'ADMIN';
  const [visibilityMap, setVisibilityMap] = useState<SidebarModulesMap>({});

  useEffect(() => {
    getSidebarModules()
      .then(setVisibilityMap)
      .catch(() => setVisibilityMap({}));
  }, []);

  const filteredBase = filterNavGroupsByVisibility(navGroupsBase, visibilityMap, isAdmin);
  const navGroupsToShow: NavGroupBase[] = [
    ...filteredBase,
    ...(isAdmin ? [adminNavGroupBase] : []),
  ];

  return (
    <>
      {mobileOpen && (
        <div
          data-slot="sidebar-overlay"
          className="fixed inset-0 z-40 bg-black/60 md:hidden"
          onClick={closeMobile}
          onKeyDown={(e) => e.key === 'Escape' && closeMobile()}
          role="presentation"
        />
      )}

      <aside
        data-slot="sidebar"
        className={cn(
          'fixed left-0 top-0 z-50 flex h-screen flex-col border-r border-sidebar-border bg-sidebar sidebar-neon-edge transition-all duration-300',
          'max-md:hidden',
          mounted ? (collapsed ? 'w-[68px]' : 'w-[280px]') : 'w-[280px]'
        )}
      >
        <SidebarContent
          navGroups={navGroupsToShow}
          collapsed={mounted ? collapsed : false}
          toggle={toggle}
          showClose={false}
        />
      </aside>

      <aside
        data-slot="sidebar-mobile"
        className={cn(
          'fixed left-0 top-0 z-50 flex h-screen w-[280px] flex-col border-r border-sidebar-border bg-sidebar sidebar-neon-edge transition-transform duration-300 md:hidden',
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        )}
      >
        <SidebarContent
          navGroups={navGroupsToShow}
          collapsed={false}
          toggle={toggle}
          showClose
          onClose={closeMobile}
        />
      </aside>
    </>
  );
}

function SidebarContent({
  navGroups,
  collapsed,
  toggle,
  showClose,
  onClose,
}: {
  navGroups: NavGroupBase[];
  collapsed: boolean;
  toggle: () => void;
  showClose: boolean;
  onClose?: () => void;
}) {
  useLocale();
  const pathname = usePathname();
  const { closeMobile, mobileOpen } = useSidebar();
  const isOnChannelPage = pathname?.startsWith('/dashboard/channel/');
  const noSubmenuGroupKeys = new Set(['creator']);
  const [expandedGroups, setExpandedGroups] = useState<string[]>(() =>
    navGroups.map((g) => g.groupKey)
  );

  const toggleGroup = (groupKey: string) => {
    setExpandedGroups((prev) =>
      prev.includes(groupKey) ? prev.filter((g) => g !== groupKey) : [...prev, groupKey]
    );
  };

  return (
    <>
      <div
        data-slot="sidebar-header"
        className="flex h-16 shrink-0 items-center justify-between gap-2 border-b border-sidebar-border px-4"
      >
        <div className="flex items-center gap-2 overflow-hidden">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-brand">
            <Zap className="size-5 text-brand-foreground" />
          </div>
          {!collapsed && (
            <span className="whitespace-nowrap text-lg font-bold tracking-tight text-foreground">
              TubeQuant
            </span>
          )}
        </div>
        {showClose && onClose && (
          <button
            type="button"
            onClick={onClose}
            aria-label={t('common.closeMenu', 'Fechar menu')}
            className="rounded-lg p-1.5 text-muted-foreground hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <X className="size-4" />
          </button>
        )}
      </div>

      <nav
        data-slot="sidebar-nav"
        className="flex flex-1 flex-col gap-3 px-3 py-4 overflow-y-auto scrollbar-thin scrollbar-thumb-gray-300 dark:scrollbar-thumb-gray-600 scrollbar-track-transparent hover:scrollbar-thumb-gray-400 dark:hover:scrollbar-thumb-gray-500"
      >
        {navGroups.map((group) => {
          const groupLabel = t(`nav.groups.${group.groupKey}`, group.groupKey);
          const isExpanded = expandedGroups.includes(group.groupKey);
          const noSubmenu = noSubmenuGroupKeys.has(group.groupKey);

          return (
            <div key={group.groupKey} className="space-y-2">
              {!collapsed &&
                (noSubmenu ? (
                  <div className="px-3 py-1.5">
                    <span className="text-xs font-semibold uppercase tracking-wider opacity-70 text-muted-foreground">
                      {groupLabel}
                    </span>
                  </div>
                ) : (
                  <button
                    type="button"
                    onClick={() => toggleGroup(group.groupKey)}
                    className={cn(
                      'flex w-full items-center justify-between rounded-lg px-3 py-2 text-sm font-medium transition-all duration-200',
                      'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background',
                      'hover:bg-accent hover:text-foreground',
                      'text-muted-foreground'
                    )}
                  >
                    <span className="text-xs font-semibold uppercase tracking-wider opacity-70">
                      {groupLabel}
                    </span>
                    {isExpanded ? (
                      <ChevronUp className="size-4" />
                    ) : (
                      <ChevronDown className="size-4" />
                    )}
                  </button>
                ))}

              <div className={cn('space-y-1', !collapsed && (noSubmenu || isExpanded) && 'px-2')}>
                {group.items.map((item) => {
                  const itemLabel = t(`nav.pages.${item.page}.title`, PAGE_TITLES[item.page].title);
                  const route = PAGE_ROUTES[item.page];
                  const isActive = isOnChannelPage
                    ? item.page === 'channel-stats'
                    : pathname === route;

                  if (!collapsed && !noSubmenu && !isExpanded) return null;

                  return (
                    <Link
                      key={item.page}
                      href={route}
                      data-slot="sidebar-nav-item"
                      data-active={isActive ? '' : undefined}
                      onClick={() => mobileOpen && closeMobile()}
                      className={cn(
                        'group flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-all duration-200 text-left',
                        'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background',
                        'hover:translate-x-0.5',
                        isActive
                          ? 'bg-accent text-foreground shadow-sm'
                          : 'text-muted-foreground hover:bg-accent hover:text-foreground',
                        collapsed && 'justify-center px-2'
                      )}
                      aria-current={isActive ? 'page' : undefined}
                      title={collapsed ? itemLabel : undefined}
                    >
                      <item.icon
                        className={cn(
                          'size-[18px] shrink-0 transition-colors',
                          isActive
                            ? 'text-brand'
                            : 'text-muted-foreground group-hover:text-foreground'
                        )}
                      />
                      {!collapsed && <span>{itemLabel}</span>}
                    </Link>
                  );
                })}
              </div>
            </div>
          );
        })}
      </nav>

      {!showClose && (
        <div data-slot="sidebar-footer" className="border-t border-sidebar-border px-3 py-3">
          <button
            type="button"
            onClick={toggle}
            aria-label={
              collapsed
                ? t('common.sidebarExpand', 'Expandir menu')
                : t('common.sidebarCollapse', 'Recolher menu')
            }
            className="flex w-full items-center justify-center rounded-lg p-2 text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {collapsed ? <ChevronRight className="size-4" /> : <ChevronLeft className="size-4" />}
          </button>
        </div>
      )}
    </>
  );
}
