import React from 'react';
import {
  CheckCircle2,
  Clock,
  UploadCloud,
  AlertCircle,
  AlertTriangle,
  Info,
  HelpCircle,
  FileWarning,
  FileCheck2,
} from 'lucide-react';

const STATUS_STYLES = {
  completed: {
    label: 'Completed',
    className: 'bg-emerald-50 text-emerald-700 border-emerald-200/80',
    icon: CheckCircle2,
  },
  ready: {
    label: 'Ready',
    className: 'bg-emerald-50 text-emerald-700 border-emerald-200/80',
    icon: FileCheck2,
  },
  processing: {
    label: 'Processing',
    className: 'bg-blue-50 text-blue-700 border-blue-200/80',
    icon: Clock,
  },
  pending: {
    label: 'Pending',
    className: 'bg-slate-100 text-slate-600 border-slate-200',
    icon: Clock,
  },
  uploaded: {
    label: 'Uploaded',
    className: 'bg-indigo-50 text-indigo-700 border-indigo-200/80',
    icon: UploadCloud,
  },
  expiring: {
    label: 'Expiring Soon',
    className: 'bg-amber-50 text-amber-800 border-amber-200/80',
    icon: AlertTriangle,
  },
  failed: {
    label: 'Failed',
    className: 'bg-red-50 text-red-700 border-red-200/80',
    icon: AlertCircle,
  },
  // Neutral analysis review labels (never claim legal validity)
  'needs review': {
    label: 'Needs Review',
    className: 'bg-amber-50 text-amber-800 border-amber-200',
    icon: AlertTriangle,
  },
  important: {
    label: 'Important',
    className: 'bg-blue-50 text-blue-800 border-blue-200',
    icon: Info,
  },
  unclear: {
    label: 'Unclear',
    className: 'bg-purple-50 text-purple-800 border-purple-200',
    icon: HelpCircle,
  },
  'missing information': {
    label: 'Missing Information',
    className: 'bg-slate-100 text-slate-700 border-slate-300',
    icon: FileWarning,
  },
};

export function formatFileSize(bytes = 0) {
  if (!bytes || bytes < 0) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function formatDate(dateStr) {
  if (!dateStr) return '—';
  const date = new Date(dateStr);
  if (Number.isNaN(date.getTime())) return dateStr;
  return date.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

export function formatDateTime(dateStr) {
  if (!dateStr) return '—';
  const date = new Date(dateStr);
  if (Number.isNaN(date.getTime())) return dateStr;
  return date.toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
}

export function formatTimeRemaining(expiresAt) {
  if (!expiresAt) return '24h scheduled';
  const diffMs = new Date(expiresAt).getTime() - Date.now();
  if (diffMs <= 0) return 'Scheduled for cleanup';
  const totalMins = Math.floor(diffMs / 60000);
  const hours = Math.floor(totalMins / 60);
  const mins = totalMins % 60;
  if (hours >= 1) return `${hours}h ${mins}m left`;
  return `${mins}m left`;
}

export default function StatusBadge({ status, labelOverride, size = 'sm' }) {
  const key = String(status || '').trim().toLowerCase();
  const config = STATUS_STYLES[key] || {
    label: status || 'Unknown',
    className: 'bg-slate-100 text-slate-600 border-slate-200',
    icon: Info,
  };
  const Icon = config.icon;
  const sizeClass =
    size === 'xs'
      ? 'px-2 py-0.5 text-[11px] gap-1'
      : 'px-2.5 py-1 text-xs gap-1.5';

  return (
    <span
      className={`inline-flex items-center whitespace-nowrap rounded-full border font-medium ${sizeClass} ${config.className}`}
    >
      <Icon
        className={`${size === 'xs' ? 'h-3 w-3' : 'h-3.5 w-3.5'} ${
          key === 'processing' ? 'animate-pulse' : ''
        }`}
      />
      <span>{labelOverride || config.label}</span>
    </span>
  );
}
