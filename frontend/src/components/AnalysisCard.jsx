import React from 'react';
import { BookOpen } from 'lucide-react';
import StatusBadge from './StatusBadge';

/**
 * Reusable card for displaying extracted contract analysis items
 * with optional neutral review flag and source clause/page reference.
 */
export default function AnalysisCard({
  title,
  subtitle,
  description,
  label,
  source,
  icon: Icon,
  children,
  className = '',
}) {
  return (
    <div className={`card p-5 transition-colors hover:border-slate-300 ${className}`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex min-w-0 items-start gap-3">
          {Icon && (
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-navy-700">
              <Icon className="h-4 w-4" />
            </div>
          )}
          <div className="min-w-0">
            {subtitle && (
              <p className="text-[11px] font-semibold uppercase tracking-wider text-blue-700">
                {subtitle}
              </p>
            )}
            <h4 className="text-sm font-semibold text-navy-900 sm:text-[15px]">
              {title}
            </h4>
          </div>
        </div>

        {label && <StatusBadge status={label} size="xs" />}
      </div>

      {description && (
        <p className="mt-3 text-sm leading-relaxed text-slate-600">{description}</p>
      )}

      {children && <div className="mt-3">{children}</div>}

      {source && (
        <div className="mt-4 flex items-center gap-1.5 border-t border-slate-100 pt-3 text-xs text-slate-500">
          <BookOpen className="h-3.5 w-3.5 shrink-0 text-slate-400" />
          <span className="font-medium text-slate-600">Source:</span>
          <span>{source}</span>
        </div>
      )}
    </div>
  );
}
