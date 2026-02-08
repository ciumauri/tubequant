'use client';

import React, { createContext, useContext, useState, useCallback, useEffect } from 'react';
import { toast } from 'sonner';

export interface Notification {
  id: string;
  type: 'new_outlier' | 'system';
  title: string;
  message: string;
  data?: {
    videoId?: string;
    videoTitle?: string;
    channelTitle?: string;
    vph?: number;
  };
  timestamp: Date;
  read: boolean;
}

interface NotificationContextType {
  notifications: Notification[];
  unreadCount: number;
  addNotification: (notification: Omit<Notification, 'id' | 'timestamp' | 'read'>) => void;
  markAsRead: (id: string) => void;
  markAllAsRead: () => void;
  clearNotifications: () => void;
  lastCheckedAt: Date | null;
  updateLastChecked: () => void;
}

const NotificationContext = createContext<NotificationContextType | undefined>(undefined);

export function NotificationProvider({ children }: { children: React.ReactNode }) {
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [lastCheckedAt, setLastCheckedAt] = useState<Date | null>(null);

  const unreadCount = notifications.filter(n => !n.read).length;

  const addNotification = useCallback((notification: Omit<Notification, 'id' | 'timestamp' | 'read'>) => {
    const newNotification: Notification = {
      ...notification,
      id: Math.random().toString(36).substring(7),
      timestamp: new Date(),
      read: false,
    };

    setNotifications(prev => [newNotification, ...prev]);

    // Show toast for new outliers
    if (notification.type === 'new_outlier') {
      toast.success(notification.title, {
        description: notification.message,
        duration: 5000,
        action: notification.data?.videoId ? {
          label: 'Ver',
          onClick: () => window.open(`https://youtube.com/watch?v=${notification.data?.videoId}`, '_blank'),
        } : undefined,
      });
    }
  }, []);

  const markAsRead = useCallback((id: string) => {
    setNotifications(prev =>
      prev.map(n => n.id === id ? { ...n, read: true } : n)
    );
  }, []);

  const markAllAsRead = useCallback(() => {
    setNotifications(prev =>
      prev.map(n => ({ ...n, read: true }))
    );
  }, []);

  const clearNotifications = useCallback(() => {
    setNotifications([]);
  }, []);

  const updateLastChecked = useCallback(() => {
    setLastCheckedAt(new Date());
    localStorage.setItem('outliersLastChecked', new Date().toISOString());
  }, []);

  // Load last checked time from localStorage on mount
  useEffect(() => {
    const saved = localStorage.getItem('outliersLastChecked');
    if (saved) {
      setLastCheckedAt(new Date(saved));
    }
  }, []);

  return (
    <NotificationContext.Provider
      value={{
        notifications,
        unreadCount,
        addNotification,
        markAsRead,
        markAllAsRead,
        clearNotifications,
        lastCheckedAt,
        updateLastChecked,
      }}
    >
      {children}
    </NotificationContext.Provider>
  );
}

export function useNotifications() {
  const context = useContext(NotificationContext);
  if (context === undefined) {
    throw new Error('useNotifications must be used within a NotificationProvider');
  }
  return context;
}
