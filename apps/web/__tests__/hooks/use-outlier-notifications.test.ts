import { renderHook } from '@testing-library/react';
import { useOutlierNotifications } from '@/components/dashboard/use-outlier-notifications';
import { NotificationProvider } from '@/components/dashboard/notification-context';
import { ReactNode } from 'react';

// Mock the API and toast
jest.mock('@/lib/api/dashboard', () => ({
  getOutliers: jest.fn(),
}));

jest.mock('sonner', () => ({
  toast: {
    success: jest.fn(),
    info: jest.fn(),
  },
}));

const wrapper = ({ children }: { children: ReactNode }) => (
  <NotificationProvider>{children}</NotificationProvider>
);

describe('useOutlierNotifications', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    localStorage.clear();
  });

  it('initializes with correct default values', () => {
    const { result } = renderHook(
      () => useOutlierNotifications({ enabled: false }),
      { wrapper }
    );

    expect(result.current).toBeUndefined(); // Hook returns void
  });

  it('does not fetch when disabled', () => {
    const { getOutliers } = require('@/lib/api/dashboard');
    
    renderHook(
      () => useOutlierNotifications({ enabled: false }),
      { wrapper }
    );

    expect(getOutliers).not.toHaveBeenCalled();
  });
});
