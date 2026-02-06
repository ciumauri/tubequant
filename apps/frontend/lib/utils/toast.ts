import { toast as sonnerToast } from 'sonner';

interface ToastOptions {
  description?: string;
  duration?: number;
  [key: string]: unknown;
}

export const toast = {
  success: (message: string, options?: ToastOptions | string) => {
    const opts = typeof options === 'string' ? { description: options } : options;
    return sonnerToast.success(message, { duration: 1000, ...opts });
  },
  error: (message: string, options?: ToastOptions | string) => {
    const opts = typeof options === 'string' ? { description: options } : options;
    return sonnerToast.error(message, { duration: 2000, ...opts });
  },
  info: (message: string, options?: ToastOptions | string) => {
    const opts = typeof options === 'string' ? { description: options } : options;
    return sonnerToast.info(message, { duration: 1000, ...opts });
  },
  warning: (message: string, options?: ToastOptions | string) => {
    const opts = typeof options === 'string' ? { description: options } : options;
    return sonnerToast.warning(message, { duration: 1500, ...opts });
  },
};
