import React, { useState } from 'react';
import {
  Plus,
  Search,
  MessageSquare,
  Trash2,
  Pencil,
  Check,
  X,
  FileText,
} from 'lucide-react';

function formatRelativeTime(isoString) {
  if (!isoString) return '';
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return '';
  const diffMin = Math.floor((Date.now() - date.getTime()) / 60000);
  if (diffMin < 1) return 'Just now';
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  return date.toLocaleDateString();
}

export default function ChatHistorySidebar({
  conversations = [],
  activeConversationId = null,
  searchQuery = '',
  onSearchChange,
  onSelectConversation,
  onNewConversation,
  onRenameConversation,
  onDeleteConversation,
}) {
  const [editingId, setEditingId] = useState(null);
  const [draftTitle, setDraftTitle] = useState('');

  const beginRename = (conv) => {
    setEditingId(conv.conversation_id);
    setDraftTitle(conv.title || '');
  };

  const commitRename = async (convId) => {
    const trimmed = draftTitle.trim();
    if (!trimmed) {
      setEditingId(null);
      return;
    }
    await onRenameConversation(convId, trimmed);
    setEditingId(null);
  };

  return (
    <aside className="flex h-full w-full flex-col border-b border-slate-200 bg-white lg:w-64 lg:shrink-0 lg:border-b-0 lg:border-r">
      <div className="border-b border-slate-100 p-3">
        <button
          type="button"
          onClick={onNewConversation}
          className="btn-primary w-full justify-center py-2 text-xs"
        >
          <Plus className="h-3.5 w-3.5" />
          <span>New Conversation</span>
        </button>

        <div className="relative mt-2.5">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search chats..."
            aria-label="Search conversations"
            className="input-field py-1.5 pl-8 text-xs"
          />
        </div>
      </div>

      <div className="flex-1 space-y-1 overflow-y-auto p-2 max-h-48 lg:max-h-none">
        {conversations.length === 0 ? (
          <div className="px-3 py-6 text-center text-[11px] text-slate-400">
            No saved conversations yet. Start chatting to save history automatically.
          </div>
        ) : (
          conversations.map((conv) => {
            const isActive = conv.conversation_id === activeConversationId;
            const isEditing = editingId === conv.conversation_id;

            return (
              <div
                key={conv.conversation_id}
                className={`group rounded-lg border px-2.5 py-2 text-xs transition-colors ${
                  isActive
                    ? 'border-blue-300 bg-blue-50/70 text-navy-900'
                    : 'border-transparent hover:border-slate-200 hover:bg-slate-50 text-slate-700'
                }`}
              >
                {isEditing ? (
                  <div className="flex items-center gap-1">
                    <input
                      type="text"
                      value={draftTitle}
                      onChange={(e) => setDraftTitle(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') commitRename(conv.conversation_id);
                        if (e.key === 'Escape') setEditingId(null);
                      }}
                      autoFocus
                      className="min-w-0 flex-1 rounded border border-blue-400 px-1.5 py-0.5 text-xs focus:outline-none"
                    />
                    <button
                      type="button"
                      onClick={() => commitRename(conv.conversation_id)}
                      aria-label="Save title"
                      className="rounded p-0.5 text-emerald-700 hover:bg-emerald-100"
                    >
                      <Check className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => setEditingId(null)}
                      aria-label="Cancel rename"
                      className="rounded p-0.5 text-slate-400 hover:bg-slate-200"
                    >
                      <X className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ) : (
                  <>
                    <button
                      type="button"
                      onClick={() => onSelectConversation(conv.conversation_id)}
                      className="flex w-full items-start gap-2 text-left"
                    >
                      <MessageSquare className="mt-0.5 h-3.5 w-3.5 shrink-0 text-blue-600" />
                      <div className="min-w-0 flex-1">
                        <p className="truncate font-semibold text-navy-900">
                          {conv.title || 'New Conversation'}
                        </p>
                        {Array.isArray(conv.document_names) && conv.document_names.length > 0 && (
                          <p className="mt-0.5 flex items-center gap-1 truncate text-[10px] text-slate-500">
                            <FileText className="h-2.5 w-2.5 shrink-0" />
                            <span className="truncate">
                              {conv.document_names.join(', ')}
                            </span>
                          </p>
                        )}
                        <p className="mt-0.5 text-[10px] text-slate-400">
                          {formatRelativeTime(conv.updated_at)}
                        </p>
                      </div>
                    </button>
                    <div className="mt-1 flex items-center justify-end gap-1 opacity-80 lg:opacity-0 lg:group-hover:opacity-100">
                      <button
                        type="button"
                        onClick={() => beginRename(conv)}
                        aria-label={`Rename ${conv.title}`}
                        className="rounded p-1 text-slate-400 hover:bg-slate-200 hover:text-navy-900"
                      >
                        <Pencil className="h-3 w-3" />
                      </button>
                      <button
                        type="button"
                        onClick={() => onDeleteConversation(conv.conversation_id)}
                        aria-label={`Delete ${conv.title}`}
                        className="rounded p-1 text-slate-400 hover:bg-red-100 hover:text-red-600"
                      >
                        <Trash2 className="h-3 w-3" />
                      </button>
                    </div>
                  </>
                )}
              </div>
            );
          })
        )}
      </div>
    </aside>
  );
}
