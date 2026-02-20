'use client'

import React from 'react'
import { X } from 'lucide-react'
import { cn } from '@/lib/utils'

interface DialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  title?: string
  description?: string
  children: React.ReactNode
  className?: string
  showCloseButton?: boolean
  preventCloseOnLoading?: boolean
  loading?: boolean
}

interface DialogHeaderProps {
  title?: string
  description?: string
  showCloseButton?: boolean
  onClose?: () => void
  loading?: boolean
}

interface DialogContentProps {
  children: React.ReactNode
  className?: string
}

interface DialogFooterProps {
  children: React.ReactNode
  className?: string
}

export function DialogHeader({ 
  title, 
  description, 
  showCloseButton = true, 
  onClose, 
  loading = false 
}: DialogHeaderProps) {
  return (
    <div className="flex items-center justify-between gap-4">
      <div className="flex-1 min-w-0">
        {title && (
          <h3 className="text-lg font-semibold text-foreground">
            {title}
          </h3>
        )}
        {description && (
          <p className="text-sm text-foreground-subtle mt-1">
            {description}
          </p>
        )}
      </div>
      {showCloseButton && (
        <button
          type="button"
          onClick={() => !loading && onClose?.()}
          className={cn(
            "rounded-lg p-2 text-foreground-subtle hover:bg-accent hover:text-foreground shrink-0",
            loading && "opacity-50 cursor-not-allowed"
          )}
          aria-label="Fechar"
          disabled={loading}
        >
          <X className="h-4 w-4" />
        </button>
      )}
    </div>
  )
}

export function DialogContent({ children, className }: DialogContentProps) {
  return (
    <div className={cn("flex-1", className)}>
      {children}
    </div>
  )
}

export function DialogFooter({ children, className }: DialogFooterProps) {
  return (
    <div className={cn("mt-6 flex justify-end gap-2", className)}>
      {children}
    </div>
  )
}

export function Dialog({ 
  open, 
  onOpenChange, 
  title, 
  description, 
  children, 
  className,
  showCloseButton = true,
  preventCloseOnLoading = false,
  loading = false
}: DialogProps) {
  if (!open) return null

  const handleBackdropClick = () => {
    if (!preventCloseOnLoading || !loading) {
      onOpenChange(false)
    }
  }

  const handleEscapeKey = (e: React.KeyboardEvent) => {
    if (e.key === 'Escape' && (!preventCloseOnLoading || !loading)) {
      onOpenChange(false)
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
      onClick={handleBackdropClick}
      onKeyDown={handleEscapeKey}
      role="dialog"
      aria-modal="true"
      aria-labelledby={title ? "dialog-title" : undefined}
    >
      <div
        className={cn(
          "w-full max-w-md rounded-xl border border-border bg-surface-raised p-6 shadow-lg",
          className
        )}
        onClick={(e) => e.stopPropagation()}
      >
        {title && (
          <div className="mb-4">
            <DialogHeader
              title={title}
              description={description}
              showCloseButton={showCloseButton}
              onClose={() => onOpenChange(false)}
              loading={loading}
            />
          </div>
        )}
        
        {children}
      </div>
    </div>
  )
}

// Componentes para facilitar uso
export function DialogRoot({ children, ...props }: DialogProps) {
  return <Dialog {...props}>{children}</Dialog>
}

export function DialogTitle({ children }: { children: React.ReactNode }) {
  return <h3 id="dialog-title" className="text-lg font-semibold text-foreground">{children}</h3>
}

export function DialogDescription({ children }: { children: React.ReactNode }) {
  return <p className="text-sm text-foreground-subtle mt-1">{children}</p>
}
