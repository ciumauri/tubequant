import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom';
import { NotificationBell } from '@/components/dashboard/notification-bell';

const mockMarkAsRead = jest.fn();
const mockMarkAllAsRead = jest.fn();
const mockClearNotifications = jest.fn();

const mockNotifications = [
  {
    id: 'n1',
    type: 'new_outlier' as const,
    title: 'Novo Outlier',
    message: 'Vídeo X com 5k VPH',
    read: false,
    timestamp: new Date().toISOString(),
    data: { videoId: 'abc123' },
  },
];

jest.mock('@/components/dashboard/notification-context', () => ({
  useNotifications: () => ({
    notifications: mockNotifications,
    unreadCount: 1,
    markAsRead: mockMarkAsRead,
    markAllAsRead: mockMarkAllAsRead,
    clearNotifications: mockClearNotifications,
  }),
}));

describe('NotificationBell', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    window.open = jest.fn();
  });

  it('renders bell button with aria-label for unread count', () => {
    render(<NotificationBell />);
    expect(screen.getByRole('button', { name: /1 notificações não lidas/i })).toBeInTheDocument();
  });

  it('opens dropdown on bell click', () => {
    render(<NotificationBell />);
    fireEvent.click(screen.getByRole('button', { name: /1 notificações não lidas/i }));
    expect(screen.getByText('Notificações')).toBeInTheDocument();
    expect(screen.getByText('Novo Outlier')).toBeInTheDocument();
  });

  it('closes dropdown when overlay is clicked', () => {
    render(<NotificationBell />);
    fireEvent.click(screen.getByRole('button', { name: /1 notificações não lidas/i }));
    expect(screen.getByText('Notificações')).toBeInTheDocument();
    const overlay = document.querySelector('.fixed.inset-0.z-40');
    if (overlay) fireEvent.click(overlay);
    expect(screen.queryByText('Novo Outlier')).not.toBeInTheDocument();
  });

  it('calls markAllAsRead when mark all button is clicked', () => {
    render(<NotificationBell />);
    fireEvent.click(screen.getByRole('button', { name: /1 notificações não lidas/i }));
    const markAllBtn = screen.getByTitle('Marcar todas como lidas');
    fireEvent.click(markAllBtn);
    expect(mockMarkAllAsRead).toHaveBeenCalled();
  });

  it('calls clearNotifications when clear button is clicked', () => {
    render(<NotificationBell />);
    fireEvent.click(screen.getByRole('button', { name: /1 notificações não lidas/i }));
    const clearBtn = screen.getByTitle('Limpar todas');
    fireEvent.click(clearBtn);
    expect(mockClearNotifications).toHaveBeenCalled();
  });

  it('opens YouTube link when notification with videoId is clicked', () => {
    render(<NotificationBell />);
    fireEvent.click(screen.getByRole('button', { name: /1 notificações não lidas/i }));
    fireEvent.click(screen.getByText('Novo Outlier'));
    expect(window.open).toHaveBeenCalledWith('https://youtube.com/watch?v=abc123', '_blank');
  });

  it('calls markAsRead when notification is clicked (unread)', () => {
    render(<NotificationBell />);
    fireEvent.click(screen.getByRole('button', { name: /1 notificações não lidas/i }));
    fireEvent.click(screen.getByText('Novo Outlier'));
    expect(mockMarkAsRead).toHaveBeenCalledWith('n1');
  });
});
