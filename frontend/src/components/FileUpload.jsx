import React, { useRef, useState } from 'react';
import { UploadCloud, FileText, X, AlertCircle, CheckCircle2 } from 'lucide-react';
import { formatFileSize } from './StatusBadge';

const ALLOWED_EXTENSIONS = ['.pdf', '.docx', '.png', '.jpg', '.jpeg', '.tif', '.tiff', '.webp'];
const ALLOWED_MIME_TYPES = [
  'application/pdf',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  'image/png',
  'image/jpeg',
  'image/tiff',
  'image/webp',
];
const MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024; // 20 MB

export default function FileUpload({
  label = 'Drop your contract here, or browse',
  helperText = 'Supports PDF, DOCX, and scanned images (PNG, JPG, TIFF, WebP) up to 20 MB',
  file = null,
  onFileSelect,
  onFileRemove,
  progress = null,
  disabled = false,
  compact = false,
  inputId = 'contract-file-input',
}) {
  const inputRef = useRef(null);
  const [isDragging, setIsDragging] = useState(false);
  const [validationError, setValidationError] = useState('');

  const validateFile = (candidate) => {
    if (!candidate) return false;
    const lowerName = candidate.name.toLowerCase();
    const hasValidExt = ALLOWED_EXTENSIONS.some((ext) => lowerName.endsWith(ext));
    const hasValidMime =
      !candidate.type || ALLOWED_MIME_TYPES.includes(candidate.type);

    if (!hasValidExt || !hasValidMime) {
      setValidationError(
        'Unsupported file format. Please upload a PDF (.pdf), Word (.docx), or scanned image (.png, .jpg, .jpeg, .tiff, .webp) document.'
      );
      return false;
    }

    if (candidate.size > MAX_FILE_SIZE_BYTES) {
      setValidationError(
        'File exceeds the 20 MB maximum size limit. Please upload a smaller document.'
      );
      return false;
    }

    setValidationError('');
    return true;
  };

  const handleFiles = (fileList) => {
    if (disabled || !fileList?.length) return;
    const candidate = fileList[0];
    if (validateFile(candidate)) {
      onFileSelect?.(candidate);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
    handleFiles(e.dataTransfer?.files);
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (!disabled) setIsDragging(true);
  };

  const handleDragLeave = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
  };

  const getFriendlyType = (selected) => {
    if (!selected) return '';
    const lower = selected.name.toLowerCase();
    if (lower.endsWith('.docx')) return 'DOCX Document';
    if (['.png', '.jpg', '.jpeg', '.tif', '.tiff', '.webp'].some((ext) => lower.endsWith(ext))) {
      return 'Scanned Image (OCR)';
    }
    return 'PDF Document';
  };

  return (
    <div className="w-full">
      {!file ? (
        <div
          onDrop={handleDrop}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onClick={() => !disabled && inputRef.current?.click()}
          role="button"
          tabIndex={disabled ? -1 : 0}
          onKeyDown={(e) => {
            if ((e.key === 'Enter' || e.key === ' ') && !disabled) {
              e.preventDefault();
              inputRef.current?.click();
            }
          }}
          className={`group flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed text-center transition-all duration-150 ${
            compact ? 'px-5 py-8' : 'px-6 py-12'
          } ${
            isDragging
              ? 'border-blue-600 bg-blue-50/70'
              : 'border-slate-300 bg-slate-50/60 hover:border-navy-400 hover:bg-slate-50'
          } ${disabled ? 'cursor-not-allowed opacity-60' : ''}`}
        >
          <input
            ref={inputRef}
            id={inputId}
            type="file"
            accept=".pdf,.docx,.png,.jpg,.jpeg,.tif,.tiff,.webp,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,image/*"
            className="hidden"
            onChange={(e) => {
              handleFiles(e.target.files);
              e.target.value = '';
            }}
            disabled={disabled}
          />

          <div
            className={`mb-4 flex items-center justify-center rounded-xl transition-colors ${
              compact ? 'h-11 w-11' : 'h-14 w-14'
            } ${
              isDragging
                ? 'bg-blue-600 text-white'
                : 'bg-white text-navy-700 shadow-sm ring-1 ring-slate-200 group-hover:text-blue-600'
            }`}
          >
            <UploadCloud className={compact ? 'h-5 w-5' : 'h-7 w-7'} />
          </div>

          <p className="text-sm font-semibold text-navy-900">{label}</p>
          <p className="mt-1 text-xs text-slate-500">{helperText}</p>

          <button
            type="button"
            disabled={disabled}
            onClick={(e) => {
              e.stopPropagation();
              inputRef.current?.click();
            }}
            className="btn-secondary mt-5 py-2 text-xs"
          >
            Browse Files
          </button>
        </div>
      ) : (
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5">
          <div className="flex items-start justify-between gap-4">
            <div className="flex min-w-0 items-start gap-3.5">
              <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-blue-700">
                <FileText className="h-5 w-5" />
              </div>
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold text-navy-900">
                  {file.name}
                </p>
                <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
                  <span>{getFriendlyType(file)}</span>
                  <span>•</span>
                  <span>{formatFileSize(file.size)}</span>
                  {progress === 100 && (
                    <span className="inline-flex items-center gap-1 font-medium text-emerald-700">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Uploaded
                    </span>
                  )}
                </div>
              </div>
            </div>

            {!disabled && (
              <button
                type="button"
                onClick={() => {
                  setValidationError('');
                  onFileRemove?.();
                }}
                className="rounded-lg p-1.5 text-slate-400 transition-colors hover:bg-red-50 hover:text-red-600"
                aria-label="Remove selected file"
                title="Remove file"
              >
                <X className="h-4 w-4" />
              </button>
            )}
          </div>

          {typeof progress === 'number' && progress > 0 && (
            <div className="mt-4">
              <div className="mb-1.5 flex items-center justify-between text-xs font-medium text-slate-600">
                <span>{progress < 100 ? 'Uploading securely...' : 'Upload complete'}</span>
                <span>{progress}%</span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  className={`h-full rounded-full transition-all duration-300 ${
                    progress === 100 ? 'bg-emerald-600' : 'bg-blue-600'
                  }`}
                  style={{ width: `${Math.min(100, progress)}%` }}
                />
              </div>
            </div>
          )}
        </div>
      )}

      {validationError && (
        <div
          className="mt-3 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-700"
          role="alert"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{validationError}</span>
        </div>
      )}
    </div>
  );
}
