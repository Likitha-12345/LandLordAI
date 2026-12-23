import React from 'react';
import { Loader2 } from 'lucide-react';

export default function LoadingSpinner({
  size = 'md',
  label,
  fullHeight = false,
  className = '',
}) {
  const sizeMap = {
    xs: 'h-3.5 w-3.5',
    sm: 'h-4 w-4',
    md: 'h-6 w-6',
    lg: 'h-9 w-9',
  };

  return (
    <div
      className={`flex flex-col items-center justify-center gap-3 ${
        fullHeight ? 'min-h-[320px]' : ''
      } ${className}`}
      role="status"
      aria-live="polite"
    >
      <Loader2 className={`${sizeMap[size] || sizeMap.md} animate-spin text-navy-700`} />
      {label && <p className="text-sm font-medium text-slate-600">{label}</p>}
    </div>
  );
}
