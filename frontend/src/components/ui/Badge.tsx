import React from 'react';

export type BadgeVariant =
  | 'navy'
  | 'gold'
  | 'green'
  | 'red'
  | 'amber'
  | 'gray'
  | 'blue';

interface BadgeProps {
  variant?: BadgeVariant;
  size?: 'xs' | 'sm';
  children: React.ReactNode;
  className?: string;
}

const variantClasses: Record<BadgeVariant, string> = {
  navy:  'bg-navy/8  text-navy   border-navy/15',
  gold:  'bg-gold/10 text-gold-muted border-gold/25',
  green: 'bg-green-50  text-green-700  border-green-200',
  red:   'bg-red-50    text-red-700    border-red-200',
  amber: 'bg-amber-50  text-amber-700  border-amber-200',
  gray:  'bg-gray-100  text-gray-600   border-gray-200',
  blue:  'bg-blue-50   text-blue-700   border-blue-200',
};

const sizeClasses = {
  xs: 'px-1.5 py-0.5 text-[10px]',
  sm: 'px-2    py-0.5 text-xs',
};

export function Badge({
  variant = 'gray',
  size = 'sm',
  children,
  className = '',
}: BadgeProps) {
  return (
    <span
      className={`
        inline-flex items-center gap-1 rounded font-medium border leading-none
        ${variantClasses[variant]}
        ${sizeClasses[size]}
        ${className}
      `}
    >
      {children}
    </span>
  );
}
