import React from 'react';

export type BadgeVariant = 'olive' | 'neutral' | 'warning';

interface BadgeProps {
  variant?: BadgeVariant;
  size?: 'xs' | 'sm';
  children: React.ReactNode;
  className?: string;
}

const variantClasses: Record<BadgeVariant, string> = {
  olive: 'bg-olive-wash text-olive-light border-olive/40',
  neutral: 'bg-charcoal text-sage-support border-charcoal-line',
  warning: 'bg-warning-bg text-warning-text border-warning-border',
};

const sizeClasses = {
  xs: 'px-1.5 py-0.5 text-[10px]',
  sm: 'px-2 py-0.5 text-xs',
};

export function Badge({
  variant = 'neutral',
  size = 'sm',
  children,
  className = '',
}: BadgeProps) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-sm font-mono font-medium border leading-none ${variantClasses[variant]} ${sizeClasses[size]} ${className}`}
    >
      {children}
    </span>
  );
}
