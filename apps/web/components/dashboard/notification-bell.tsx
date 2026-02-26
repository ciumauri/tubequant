'use client';

import { useState } from 'react';
import { Bell, Check, Trash2, ExternalLink } from 'lucide-react';
import { cn } from '@/lib/utils';
import { t } from '@/lib/i18n/translate';
import { useNotifications, type Notification } from './notification-context';

export function NotificationBell() {
  const { notifications, unreadCount, markAsRead, markAllAsRead, clearNotifications } = useNotifications();
  const [isOpen, setIsOpen] = useState(false);

  const handleMarkAsRead = (id: string) => {
    markAsRead(id);
  };

  const handleNotificationClick = (notification: Notification) => {
    if (!notification.read) {
      markAsRead(notification.id);
    }
    if (notification.data?.videoId) {
      window.open(`https://youtube.com/watch?v=${notification.data.videoId}`, '_blank');
    }
  };

  return (
    <div className="relative">
      {/* Bell Button */}
      <button
        onClick={() => setIsOpen(!isOpen)}
        className={cn(
          'relative flex h-9 w-9 items-center justify-center rounded-lg bg-surface-overlay text-foreground-subtle transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
          unreadCount > 0 && 'text-brand'
        )}
        aria-label={t('common.unreadNotifications', '{{count}} notificações não lidas').replace('{{count}}', String(unreadCount))}
      >
        <Bell className="size-5" />
        {unreadCount > 0 && (
          <span className="absolute -top-1 -right-1 flex h-5 w-5 items-center justify-center rounded-full bg-brand text-xs font-bold text-brand-foreground animate-pulse">
            {unreadCount > 9 ? '9+' : unreadCount}
          </span>
        )}
      </button>

      {/* Dropdown */}
      {isOpen && (
        <>
          <div
            className="fixed inset-0 z-40"
            onClick={() => setIsOpen(false)}
          />
          <div className="absolute right-0 top-full z-50 mt-2 w-80 rounded-xl border border-border bg-surface shadow-lg">
            {/* Header */}
            <div className="flex items-center justify-between border-b border-border px-4 py-3">
              <h3 className="font-semibold text-foreground">{t('common.notificationsTitle', 'Notificações')}</h3>
              <div className="flex gap-1">
                {unreadCount > 0 && (
                  <button
                    onClick={markAllAsRead}
                    className="rounded p-1.5 text-foreground-subtle hover:bg-accent hover:text-foreground"
                    title={t('common.markAllRead', 'Marcar todas como lidas')}
                  >
                    <Check className="size-4" />
                  </button>
                )}
                {notifications.length > 0 && (
                  <button
                    onClick={clearNotifications}
                    className="rounded p-1.5 text-foreground-subtle hover:bg-accent hover:text-foreground"
                    title={t('common.clearAll', 'Limpar todas')}
                  >
                    <Trash2 className="size-4" />
                  </button>
                )}
              </div>
            </div>

            {/* Notifications List */}
            <div className="max-h-80 overflow-y-auto">
              {notifications.length === 0 ? (
                <div className="px-4 py-8 text-center text-sm text-foreground-subtle">
                  <Bell className="mx-auto mb-2 size-8 opacity-50" />
                  Nenhuma notificação ainda
                </div>
              ) : (
                notifications.map((notification) => (
                  <div
                    key={notification.id}
                    onClick={() => handleNotificationClick(notification)}
                    className={cn(
                      'group flex cursor-pointer items-start gap-3 border-b border-border px-4 py-3 transition-colors last:border-0 hover:bg-accent/50',
                      !notification.read && 'bg-accent/20'
                    )}
                  >
                    <div className="flex-1 min-w-0">
                      <p className={cn(
                        'text-sm',
                        !notification.read ? 'font-semibold text-foreground' : 'text-foreground'
                      )}>
                        {notification.title}
                      </p>
                      <p className="mt-0.5 text-xs text-foreground-subtle line-clamp-2">
                        {notification.message}
                      </p>
                      <p className="mt-1 text-[10px] text-foreground-subtle/70">
                        {new Date(notification.timestamp).toLocaleTimeString('pt-BR', {
                          hour: '2-digit',
                          minute: '2-digit',
                        })}
                      </p>
                    </div>
                    <div className="flex items-center gap-1 opacity-0 transition-opacity group-hover:opacity-100">
                      {!notification.read && (
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            handleMarkAsRead(notification.id);
                          }}
                          className="rounded p-1 text-foreground-subtle hover:bg-accent hover:text-foreground"
                          title={t('common.markAsRead', 'Marcar como lida')}
                        >
                          <Check className="size-3" />
                        </button>
                      )}
                      {notification.data?.videoId && (
                        <ExternalLink className="size-3 text-foreground-subtle" />
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
