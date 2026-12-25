import api, { USE_MOCK_API } from './api';
import {
  INITIAL_DOCUMENTS,
  INITIAL_ANALYSES,
  MOCK_COMPARISON_RESULT,
  buildMockChatAnswer,
} from './mockData';
import {
  buildExtractedSections,
  buildGlossaryTerms,
  buildReviewChecklist,
  buildRagCitations,
  getTranslatedSummary,
} from './mockExtensions';

const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// In-memory store for temporary mock services (reset on hard reload)
let mockDocuments = [...INITIAL_DOCUMENTS];
let mockAnalyses = { ...INITIAL_ANALYSES };

function inferDocType(filename = '') {
  const lower = filename.toLowerCase();
  if (lower.includes('lease') && lower.includes('commercial')) return 'Commercial Lease';
  if (lower.includes('lease') || lower.includes('rental')) return 'Residential Lease Agreement';
  if (lower.includes('nda') || lower.includes('disclosure')) return 'Non-Disclosure Agreement';
  if (lower.includes('service') || lower.includes('vendor')) return 'Service Agreement';
  if (lower.includes('employ')) return 'Employment Agreement';
  if (lower.includes('scan')) return 'Scanned Contract (OCR)';
  return 'Contract / Agreement';
}

function isImageOrScanned(file) {
  if (!file) return false;
  const lower = (file.name || '').toLowerCase();
  return (
    file.type?.startsWith('image/') ||
    ['.png', '.jpg', '.jpeg', '.tif', '.tiff', '.webp'].some((ext) =>
      lower.endsWith(ext)
    )
  );
}

function enrichAnalysis(analysis, lang = 'en') {
  if (!analysis) return analysis;
  const translation = getTranslatedSummary(analysis, lang);
  return {
    ...analysis,
    selected_language: lang,
    translated_summary: translation,
    sections: buildExtractedSections(analysis),
    glossary: buildGlossaryTerms(analysis),
    checklist: buildReviewChecklist(analysis),
  };
}

/**
 * GET /documents
 */
export async function getDocuments() {
  if (USE_MOCK_API) {
    await delay(350);
    return [...mockDocuments].sort(
      (a, b) => new Date(b.upload_date) - new Date(a.upload_date)
    );
  }
  const response = await api.get('/documents');
  return Array.isArray(response.data) ? response.data : response.data?.documents || [];
}

/**
 * GET /documents/{id}
 */
export async function getDocumentById(documentId) {
  if (USE_MOCK_API) {
    await delay(250);
    const found = mockDocuments.find((doc) => doc.document_id === documentId);
    if (!found) {
      throw { isNormalized: true, status: 404, message: 'Document not found.' };
    }
    return { ...found };
  }
  const response = await api.get(`/documents/${encodeURIComponent(documentId)}`);
  return response.data;
}

/**
 * POST /documents/upload (multipart/form-data, fields: file, ocr_enabled, language)
 * Supports PDF, DOCX, and scanned image documents (PNG, JPG, TIFF, WebP).
 */
export async function uploadDocument(file, onUploadProgress, options = {}) {
  const { isScanned = false, language = 'en' } = options;
  const detectedScanned = isScanned || isImageOrScanned(file);

  if (USE_MOCK_API) {
    for (let pct = 15; pct <= 100; pct += 17) {
      await delay(140);
      onUploadProgress?.(Math.min(pct, 100));
    }

    const now = new Date();
    const expires = new Date(now.getTime() + 24 * 3600 * 1000);
    const newId = `DOC-${Math.floor(1100 + Math.random() * 8800)}`;

    const record = {
      document_id: newId,
      filename: file.name,
      document_type: inferDocType(file.name),
      file_size: file.size,
      mime_type: file.type || 'application/pdf',
      is_scanned: detectedScanned,
      ocr_used: detectedScanned,
      preferred_language: language,
      pages: detectedScanned
        ? 1
        : Math.max(3, Math.min(48, Math.round(file.size / 65000) || 6)),
      upload_date: now.toISOString(),
      expires_at: expires.toISOString(),
      status: 'uploaded',
      encryption_status: 'Encrypted at rest (AES-256) & in transit (TLS 1.3)',
      report_status: 'pending',
      report_generated_at: null,
    };

    mockDocuments = [record, ...mockDocuments];
    return {
      document_id: record.document_id,
      filename: record.filename,
      status: record.status,
      is_scanned: detectedScanned,
      document: record,
    };
  }

  const formData = new FormData();
  formData.append('file', file);
  if (detectedScanned) formData.append('ocr_enabled', 'true');
  if (language) formData.append('language', language);

  const response = await api.post('/documents/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: (progressEvent) => {
      if (progressEvent.total) {
        const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total);
        onUploadProgress?.(percent);
      }
    },
  });
  return response.data;
}

/**
 * DELETE /documents/{id}
 */
export async function deleteDocument(documentId) {
  if (USE_MOCK_API) {
    await delay(300);
    mockDocuments = mockDocuments.filter((doc) => doc.document_id !== documentId);
    delete mockAnalyses[documentId];
    return { document_id: documentId, deleted: true };
  }
  const response = await api.delete(`/documents/${encodeURIComponent(documentId)}`);
  return response.data;
}

/**
 * Deletes all documents belonging to the user sequentially via DELETE /documents/{id}.
 */
export async function deleteAllDocuments(documentIds = []) {
  if (USE_MOCK_API) {
    await delay(500);
    mockDocuments = [];
    mockAnalyses = {};
    return { deleted_count: documentIds.length };
  }
  const results = await Promise.allSettled(
    documentIds.map((id) => deleteDocument(id))
  );
  const failed = results.filter((r) => r.status === 'rejected').length;
  if (failed > 0) {
    throw {
      isNormalized: true,
      message: `${failed} document(s) could not be deleted. Please try again.`,
    };
  }
  return { deleted_count: results.length };
}

/**
 * POST /analysis/{id}/run
 */
export async function runContractAnalysis(documentId, options = {}) {
  const { language = 'en' } = options;

  if (USE_MOCK_API) {
    const doc = mockDocuments.find((d) => d.document_id === documentId);
    if (doc) {
      doc.status = 'processing';
    }
    await delay(1400);

    const template = INITIAL_ANALYSES['DOC-1042'];
    const generated = {
      ...template,
      document_id: documentId,
      filename: doc?.filename || 'Uploaded_Contract.pdf',
      document_type: doc?.document_type || 'Contract / Agreement',
      ocr_used: Boolean(doc?.ocr_used || doc?.is_scanned),
      status: 'completed',
      analyzed_at: new Date().toISOString(),
      summary: doc?.ocr_used
        ? `Preview mode OCR & NLP analysis for scanned document "${doc.filename}". In production (VITE_USE_MOCK_API=false), the backend OCR engine extracts text from scanned pages before identifying clauses, parties, dates, and RAG index chunks.`
        : `Preview mode analysis for "${doc?.filename || documentId}". When connected to the live FastAPI backend (VITE_USE_MOCK_API=false), ClauseWise will extract clauses, dates, parties, payment terms, glossary definitions, and source citations directly from your uploaded file.`,
    };
    mockAnalyses[documentId] = generated;
    if (doc) {
      doc.status = 'completed';
      doc.report_status = 'ready';
      doc.report_generated_at = generated.analyzed_at;
    }
    return enrichAnalysis(generated, language);
  }

  const response = await api.post(`/analysis/${encodeURIComponent(documentId)}/run`, {
    language,
  });
  return response.data;
}

/**
 * GET /analysis/{id}?lang=<code>
 */
export async function getContractAnalysis(documentId, language = 'en') {
  if (USE_MOCK_API) {
    await delay(350);
    const existing = mockAnalyses[documentId];
    if (!existing) {
      const doc = mockDocuments.find((d) => d.document_id === documentId);
      if (!doc) {
        throw { isNormalized: true, status: 404, message: 'Document analysis not found.' };
      }
      return {
        document_id: doc.document_id,
        filename: doc.filename,
        document_type: doc.document_type,
        ocr_used: Boolean(doc.ocr_used || doc.is_scanned),
        status: doc.status,
        summary: '',
        parties: [],
        important_dates: [],
        payment_terms: [],
        obligations: [],
        clauses: [],
        potential_risks: [],
        source_references: [],
        sections: [],
        glossary: [],
        checklist: [],
        selected_language: language,
      };
    }
    return enrichAnalysis(existing, language);
  }

  const response = await api.get(`/analysis/${encodeURIComponent(documentId)}`, {
    params: language && language !== 'en' ? { lang: language } : undefined,
  });
  return response.data;
}

/**
 * POST /chat/{id}
 * Payload matches docs/API_CONTRACT.md: { question, language }
 * Returns RAG-grounded answer + retrieved clause chunk citations.
 */
export async function askContractQuestion(documentId, question, language = 'en') {
  if (USE_MOCK_API) {
    await delay(750);
    const analysis = mockAnalyses[documentId];
    const base = buildMockChatAnswer(analysis, question);
    const citations = buildRagCitations(analysis, question);
    const langPrefix =
      language && language !== 'en'
        ? `[Preview mode: Full multilingual RAG answers in "${language.toUpperCase()}" require the live backend API.]\n\n`
        : '';

    return {
      answer: `${langPrefix}${base.answer}`,
      source: base.source,
      rag_chunks: citations,
      retrieval_mode: 'RAG (Clause-Grounded Retrieval)',
      language,
    };
  }

  const response = await api.post(`/chat/${encodeURIComponent(documentId)}`, {
    question,
    language,
  });
  return response.data;
}

/**
 * POST /compare (multipart/form-data, fields: file1, file2)
 */
export async function compareContracts(file1, file2) {
  if (USE_MOCK_API) {
    await delay(1400);
    return {
      original_filename: file1.name,
      revised_filename: file2.name,
      compared_at: new Date().toISOString(),
      ...MOCK_COMPARISON_RESULT,
    };
  }

  const formData = new FormData();
  formData.append('file1', file1);
  formData.append('file2', file2);

  const response = await api.post('/compare', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return response.data;
}

function escapeHtml(text = '') {
  return String(text)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function buildPrintableHtmlReport(analysis, checkedIds = [], language = 'en') {
  const checkedSet = new Set(checkedIds);
  const summaryInfo =
    analysis.translated_summary || getTranslatedSummary(analysis, language);

  return `<!doctype html>
<html lang="${escapeHtml(language)}">
<head>
  <meta charset="utf-8" />
  <title>ClauseWise Report - ${escapeHtml(analysis.filename)}</title>
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; color: #1e293b; max-width: 900px; margin: 32px auto; padding: 0 24px; line-height: 1.55; }
    h1 { color: #0b1f33; margin-bottom: 4px; font-size: 26px; }
    h2 { color: #0b1f33; border-bottom: 2px solid #e2e8f0; padding-bottom: 6px; margin-top: 28px; font-size: 17px; }
    .meta { color: #64748b; font-size: 13px; margin-bottom: 18px; }
    .disclaimer { background: #eff6ff; border: 1px solid #bfdbfe; padding: 12px 14px; border-radius: 8px; font-size: 12px; color: #1e3a8a; }
    .item { border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px 14px; margin: 10px 0; page-break-inside: avoid; }
    .badge { display: inline-block; font-size: 11px; font-weight: 600; padding: 2px 8px; border-radius: 999px; background: #f1f5f9; color: #334155; margin-left: 6px; }
    .source { color: #64748b; font-size: 11px; margin-top: 6px; }
    @media print { body { margin: 12px; } }
  </style>
</head>
<body>
  <h1>ClauseWise – Simplified Contract Report</h1>
  <div class="meta">
    <strong>Document:</strong> ${escapeHtml(analysis.filename)} (${escapeHtml(analysis.document_id)})<br/>
    <strong>Type:</strong> ${escapeHtml(analysis.document_type || 'Agreement')} |
    <strong>Language:</strong> ${escapeHtml(language.toUpperCase())} |
    <strong>Generated:</strong> ${escapeHtml(new Date().toLocaleString())}
  </div>
  <div class="disclaimer">
    <strong>Disclaimer:</strong> This report summarizes document text for informational understanding only.
    ClauseWise does not provide professional legal advice or determine whether any contract is legally valid.
  </div>

  <h2>1. Complete Contract Summary</h2>
  <p>${escapeHtml(summaryInfo.text)}</p>

  <h2>2. Parties Involved</h2>
  ${(analysis.parties || [])
    .map(
      (p) =>
        `<div class="item"><strong>${escapeHtml(p.name)}</strong> <span class="badge">${escapeHtml(p.role)}</span><p>${escapeHtml(p.responsibilities)}</p><div class="source">Source: ${escapeHtml(p.source)}</div></div>`
    )
    .join('')}

  <h2>3. Duration, Dates &amp; Renewal Deadlines</h2>
  ${(analysis.important_dates || [])
    .map(
      (d) =>
        `<div class="item"><strong>${escapeHtml(d.label)}:</strong> ${escapeHtml(d.date)}<p>${escapeHtml(d.detail)}</p><div class="source">Source: ${escapeHtml(d.source)}</div></div>`
    )
    .join('')}

  <h2>4. Payment Terms, Penalties &amp; Charges</h2>
  ${(analysis.payment_terms || [])
    .map(
      (p) =>
        `<div class="item"><strong>${escapeHtml(p.item)}</strong> — ${escapeHtml(p.amount)} (${escapeHtml(p.frequency)})<p>Due: ${escapeHtml(p.due_date)} | Penalties: ${escapeHtml(p.penalty)} | Additional: ${escapeHtml(p.additional_charges)}</p><div class="source">Source: ${escapeHtml(p.source)}</div></div>`
    )
    .join('')}

  <h2>5. Responsibilities &amp; Obligations</h2>
  ${(analysis.obligations || [])
    .map(
      (o) =>
        `<div class="item"><strong>${escapeHtml(o.party)}:</strong> ${escapeHtml(o.obligation)}<div class="source">Source: ${escapeHtml(o.source)}</div></div>`
    )
    .join('')}

  <h2>6. Important Clauses (incl. Confidentiality &amp; Termination)</h2>
  ${(analysis.clauses || [])
    .map(
      (c) =>
        `<div class="item"><strong>${escapeHtml(c.category)} — ${escapeHtml(c.title)}</strong> <span class="badge">${escapeHtml(c.label)}</span><p>${escapeHtml(c.summary)}</p><div class="source">Source: ${escapeHtml(c.source)}</div></div>`
    )
    .join('')}

  <h2>7. Potential Risk Flags &amp; Missing Information</h2>
  ${(analysis.potential_risks || [])
    .map(
      (r) =>
        `<div class="item"><strong>${escapeHtml(r.title)}</strong> <span class="badge">${escapeHtml(r.label)}</span><p>${escapeHtml(r.description)}</p><div class="source">Source: ${escapeHtml(r.source)}</div></div>`
    )
    .join('')}

  <h2>8. Plain-Language Legal Glossary</h2>
  ${(analysis.glossary || [])
    .map(
      (g) =>
        `<div class="item"><strong>${escapeHtml(g.term)}</strong><p>${escapeHtml(g.plain_english)}</p><div class="source">Source: ${escapeHtml(g.source)}</div></div>`
    )
    .join('')}

  <h2>9. Review Checklist</h2>
  ${(analysis.checklist || [])
    .map(
      (item) =>
        `<div class="item"><strong>[${checkedSet.has(item.id) ? 'REVIEWED' : 'PENDING'}] ${escapeHtml(item.title)}</strong> <span class="badge">${escapeHtml(item.label)}</span><p>${escapeHtml(item.detail)}</p><div class="source">Source: ${escapeHtml(item.source)}</div></div>`
    )
    .join('')}
</body>
</html>`;
}

/**
 * GET /reports/{id}?lang=<code>&format=<pdf|txt>
 * Downloads PDF blob from backend in live mode, or a formatted printable HTML
 * report / plain-text summary in preview mode.
 */
export async function downloadReport(
  documentId,
  filenameHint = 'contract-report',
  options = {}
) {
  const { language = 'en', format = 'pdf', checkedIds = [] } = options;

  if (USE_MOCK_API) {
    await delay(450);
    const raw = mockAnalyses[documentId];
    if (!raw) {
      throw {
        isNormalized: true,
        status: 404,
        message: 'No completed report is available for this document yet.',
      };
    }

    const analysis = enrichAnalysis(raw, language);
    const baseName = filenameHint.replace(/\.[^/.]+$/, '');

    if (format === 'txt') {
      const lines = [
        'ClauseWise – Simplified Contract Summary (Preview Mode)',
        '=======================================================',
        `Document: ${analysis.filename} (${analysis.document_id})`,
        `Type: ${analysis.document_type} | Language: ${language.toUpperCase()}`,
        `Generated: ${new Date().toLocaleString()}`,
        '',
        'DISCLAIMER: Informational explanation only. Not legal advice.',
        '',
        '1. SUMMARY',
        analysis.translated_summary?.text || analysis.summary,
        '',
        '2. PARTIES INVOLVED',
        ...analysis.parties.map((p) => `- ${p.name} (${p.role}) [${p.source}]`),
        '',
        '3. IMPORTANT DATES',
        ...analysis.important_dates.map((d) => `- ${d.label}: ${d.date} [${d.source}]`),
        '',
        '4. PAYMENT TERMS',
        ...analysis.payment_terms.map(
          (p) =>
            `- ${p.item}: ${p.amount} (${p.frequency}) | Due: ${p.due_date} | Penalties: ${p.penalty} [${p.source}]`
        ),
        '',
        '5. PLAIN-LANGUAGE GLOSSARY',
        ...(analysis.glossary || []).map((g) => `- ${g.term}: ${g.plain_english}`),
        '',
        '6. REVIEW CHECKLIST',
        ...(analysis.checklist || []).map(
          (c) => `- [${checkedIds.includes(c.id) ? 'x' : ' '}] ${c.title} (${c.label})`
        ),
      ];
      const blob = new Blob([lines.join('\n')], { type: 'text/plain;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `${baseName}_summary_${language}.txt`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      return { downloaded: true, format: 'txt' };
    }

    const html = buildPrintableHtmlReport(analysis, checkedIds, language);
    const blob = new Blob([html], { type: 'text/html;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${baseName}_report_${language}.html`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    return { downloaded: true, format: 'html-printable' };
  }

  const response = await api.get(`/reports/${encodeURIComponent(documentId)}`, {
    params: { lang: language, format },
    responseType: 'blob',
  });
  const mime = format === 'txt' ? 'text/plain' : 'application/pdf';
  const ext = format === 'txt' ? 'txt' : 'pdf';
  const blob = new Blob([response.data], { type: mime });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `${filenameHint.replace(/\.[^/.]+$/, '')}_report.${ext}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
  return { downloaded: true, format: ext };
}

/**
 * GET /chat/documents — list all active documents available for universal RAG chat.
 */
export async function getChatDocuments() {
  if (USE_MOCK_API) {
    return getDocuments();
  }
  const response = await api.get('/chat/documents');
  return Array.isArray(response.data) ? response.data : [];
}

/**
 * POST /chat/upload — upload & index one or multiple documents directly inside chatbot.
 * Supports PDF, DOCX, TXT, MD, CSV, XLSX, PPTX, PNG, JPG.
 */
export async function uploadChatDocuments(files, onUploadProgress, language = 'en') {
  if (USE_MOCK_API) {
    const uploaded = [];
    for (const file of files) {
      const res = await uploadDocument(file, onUploadProgress, { language });
      uploaded.push({
        document_id: res.document_id,
        filename: res.filename,
        file_type: (file.name.split('.').pop() || '').toLowerCase(),
        file_size: file.size,
        status: 'ready',
        indexed_chunks: 1,
      });
    }
    return { uploaded_count: uploaded.length, failed_count: 0, documents: uploaded };
  }

  const formData = new FormData();
  for (const file of files) {
    formData.append('files', file);
  }
  formData.append('language', language || 'en');

  const response = await api.post('/chat/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 120000,
    onUploadProgress: (event) => {
      if (event.total) {
        onUploadProgress?.(Math.round((event.loaded * 100) / event.total));
      }
    },
  });
  return response.data;
}

/**
 * POST /chat/multi-document — query across one or more selected documents.
 */
export async function askMultiDocumentQuestion(
  documentIds,
  question,
  language = 'en',
  conversationId = null
) {
  if (USE_MOCK_API) {
    const targetId = documentIds[0];
    const reply = await askContractQuestion(targetId, question, language);
    return {
      conversation_id: conversationId || `CONV-MOCK`,
      document_ids: documentIds,
      question,
      citations: [],
      ...reply,
    };
  }

  const payload = {
    document_ids: documentIds,
    question,
    language: language || 'en',
  };
  if (conversationId) payload.conversation_id = conversationId;

  const response = await api.post('/chat/multi-document', payload, {
    timeout: 60000,
  });
  return response.data;
}

/**
 * DELETE /chat/documents/{id} — delete chat document and its ChromaDB vectors.
 */
export async function deleteChatDocument(documentId) {
  if (USE_MOCK_API) {
    return deleteDocument(documentId);
  }
  const response = await api.delete(`/chat/documents/${encodeURIComponent(documentId)}`);
  return response.data;
}

/**
 * DELETE /chat/{id}/history — clear chat history for a single document.
 */
export async function clearDocumentChatHistory(documentId) {
  if (USE_MOCK_API) return { cleared: true, deleted_count: 0 };
  const response = await api.delete(`/chat/${encodeURIComponent(documentId)}/history`);
  return response.data;
}

/**
 * DELETE /chat/conversations/{conversationId} — clear a multi-document conversation.
 */
export async function clearConversationHistory(conversationId) {
  if (USE_MOCK_API) return { cleared: true, deleted_count: 0 };
  const response = await api.delete(`/chat/conversations/${encodeURIComponent(conversationId)}`);
  return response.data;
}

/**
 * POST /analysis/{id}/summary — generate (or retrieve cached) multilingual summary.
 */
export async function generateLocalizedSummary(documentId, language = 'en', forceRegenerate = false) {
  if (USE_MOCK_API) {
    const analysis = await getContractAnalysis(documentId, language);
    return {
      document_id: documentId,
      language,
      text: analysis?.translated_summary?.text || analysis?.summary || '',
      sections: {},
      cached: false,
      isFallback: Boolean(analysis?.translated_summary?.isFallback),
      note: analysis?.translated_summary?.note || '',
    };
  }
  const response = await api.post(
    `/analysis/${encodeURIComponent(documentId)}/summary`,
    { language, force_regenerate: Boolean(forceRegenerate) },
    { timeout: 60000 }
  );
  return response.data;
}

/**
 * Persistent chat conversation management endpoints.
 */
export async function listConversations(search = '') {
  if (USE_MOCK_API) return [];
  const response = await api.get('/chat/conversations', {
    params: search?.trim() ? { q: search.trim() } : undefined,
  });
  return Array.isArray(response.data) ? response.data : [];
}

export async function createConversation({ title = '', documentIds = [], language = 'en' } = {}) {
  if (USE_MOCK_API) {
    return {
      conversation_id: `CONV-MOCK-${Date.now()}`,
      title: title || 'New Conversation',
      document_ids: documentIds,
      language,
      message_count: 0,
    };
  }
  const response = await api.post('/chat/conversations', {
    title,
    document_ids: documentIds,
    language,
  });
  return response.data;
}

export async function getConversation(conversationId) {
  if (USE_MOCK_API) return null;
  const response = await api.get(`/chat/conversations/${encodeURIComponent(conversationId)}`);
  return response.data;
}

export async function sendConversationMessage(conversationId, { question, language = 'auto', documentIds = null }) {
  if (USE_MOCK_API) {
    return askMultiDocumentQuestion(documentIds || [], question, language, conversationId);
  }
  const payload = { question, language: language || 'auto' };
  if (Array.isArray(documentIds) && documentIds.length > 0) {
    payload.document_ids = documentIds;
  }
  const response = await api.post(
    `/chat/conversations/${encodeURIComponent(conversationId)}/messages`,
    payload,
    { timeout: 60000 }
  );
  return response.data;
}

export async function renameConversation(conversationId, title) {
  if (USE_MOCK_API) return { conversation_id: conversationId, title };
  const response = await api.patch(`/chat/conversations/${encodeURIComponent(conversationId)}`, {
    title,
  });
  return response.data;
}
