"use client"

import * as React from "react"
import { Circle } from "lucide-react"

import { cn } from "@/lib/utils"

interface RadioGroupProps extends React.HTMLAttributes<HTMLDivElement> {
  value?: string
  onValueChange?: (value: string) => void
}

interface RadioGroupItemProps extends React.HTMLAttributes<HTMLInputElement> {
  value: string
  checked?: boolean
}

const RadioGroupContext = React.createContext<{
  value?: string
  onValueChange?: (value: string) => void
}>({})

export const RadioGroup = React.forwardRef<HTMLDivElement, RadioGroupProps>(
  ({ className, value, onValueChange, children, ...props }, ref) => (
    <RadioGroupContext.Provider value={{ value, onValueChange }}>
      <div
        ref={ref}
        className={cn("grid gap-2", className)}
        {...props}
      >
        {children}
      </div>
    </RadioGroupContext.Provider>
  )
)
RadioGroup.displayName = "RadioGroup"

export const RadioGroupItem = React.forwardRef<HTMLInputElement, RadioGroupItemProps>(
  ({ className, value, checked, ...props }, ref) => {
    const context = React.useContext(RadioGroupContext)
    const isChecked = checked !== undefined ? checked : context.value === value
    
    return (
      <>
        <input
          ref={ref}
          type="radio"
          value={value}
          checked={isChecked}
          onChange={(e) => {
            if (e.target.checked && context.onValueChange) {
              context.onValueChange(value)
            }
          }}
          className={cn(
            "aspect-square h-4 w-4 rounded-full border border-primary text-primary ring-offset-background focus:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50",
            className
          )}
          {...props}
        />
        {isChecked && (
          <div className="flex items-center justify-center pointer-events-none">
            <Circle className="h-2.5 w-2.5 fill-current text-current" />
          </div>
        )}
      </>
    )
  }
)
RadioGroupItem.displayName = "RadioGroupItem"
