import * as React from "react"
import { cn } from "@/lib/utils"

interface BadgeProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?: 'default' | 'secondary' | 'destructive' | 'outline'
  children: React.ReactNode
}

const Badge = React.forwardRef<HTMLDivElement, BadgeProps>(
  ({ className, variant = 'default', children, ...props }, ref) => (
    <div
      ref={ref}
      className={cn(
        "inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold transition-colors focus:outline-none focus:ring-2 focus:ring-ring",
        variant === 'default' && "border-transparent bg-primary text-primary-foreground hover:bg-primary/80",
        variant === 'secondary' && "border-transparent bg-secondary text-secondary-foreground hover:bg-secondary/80",
        variant === 'destructive' && "border-transparent bg-destructive text-destructive-foreground hover:bg-destructive/80",
        variant === 'outline' && "text-foreground",
        className
      )}
      {...props}
    >
      {children}
    </div>
  )
)
Badge.displayName = "Badge"

export { Badge }
