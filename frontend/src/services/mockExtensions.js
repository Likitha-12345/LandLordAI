/**
 * Extended mock helpers supporting all 16 ClauseWise capabilities:
 *   - Scanned / OCR document metadata
 *   - Extracted text & detected contract sections
 *   - Plain-language legal terminology glossary
 *   - Interactive review checklist
 *   - Multilingual explanation summaries
 *   - RAG-style retrieved clause chunks for Q&A citations
 *
 * Strictly informational: never claims legal advice or legal validity.
 */

export const SUPPORTED_LANGUAGES = [
  { code: 'en', name: 'English', nativeName: 'English', dir: 'ltr' },
  { code: 'te', name: 'Telugu', nativeName: 'తెలుగు', dir: 'ltr' },
  { code: 'hi', name: 'Hindi', nativeName: 'हिन्दी', dir: 'ltr' },
  { code: 'ta', name: 'Tamil', nativeName: 'தமிழ்', dir: 'ltr' },
  { code: 'kn', name: 'Kannada', nativeName: 'ಕನ್ನಡ', dir: 'ltr' },
  { code: 'ml', name: 'Malayalam', nativeName: 'മലയാളം', dir: 'ltr' },
  { code: 'es', name: 'Spanish', nativeName: 'Español', dir: 'ltr' },
  { code: 'fr', name: 'French', nativeName: 'Français', dir: 'ltr' },
  { code: 'de', name: 'German', nativeName: 'Deutsch', dir: 'ltr' },
  { code: 'ar', name: 'Arabic', nativeName: 'العربية', dir: 'rtl' },
];

export const TRANSLATED_SUMMARIES = {
  'DOC-1042': {
    es: 'Este documento es un contrato de arrendamiento residencial de 12 meses entre Riverside Properties LLC (Arrendador) y Jordan Patel (Inquilino) para la Unidad 4B, 218 Riverfront Avenue. La renta mensual base es de $2,450, pagadera el día 1 de cada mes, con un depósito de seguridad de $4,900. El contrato se convierte automáticamente en mes a mes a menos que cualquiera de las partes envíe aviso por escrito al menos 60 días antes de la fecha de vencimiento. Los servicios de electricidad e internet corresponden al inquilino, mientras que agua y recolección de basura están incluidos.',
    fr: "Ce document est un bail résidentiel de 12 mois entre Riverside Properties LLC (Bailleur) et Jordan Patel (Locataire) pour l'Unité 4B, 218 Riverfront Avenue. Le loyer mensuel de base est de 2 450 $, dû le 1er de chaque mois, accompagné d'un dépôt de garantie de 4 900 $. Le bail se convertit automatiquement en location mensuelle sauf préavis écrit d'au moins 60 jours avant l'échéance. L'électricité et Internet sont à la charge du locataire ; l'eau et les ordures sont incluses.",
    hi: 'यह दस्तावेज़ Riverside Properties LLC (मकान मालिक) और Jordan Patel (किरायेदार) के बीच Unit 4B, 218 Riverfront Avenue के लिए 12 महीने का आवासीय किराया समझौता है। मासिक मूल किराया $2,450 है, जो हर महीने की 1 तारीख को देय है, साथ ही $4,900 की सुरक्षा जमा राशि है। समाप्ति तिथि से कम से कम 60 दिन पहले लिखित सूचना न देने पर यह स्वतः मासिक आधार पर जारी रहता है। बिजली और इंटरनेट किरायेदार की ज़िम्मेदारी है, जबकि पानी और कचरा निपटान मकान मालिक द्वारा कवर किए जाते हैं।',
    de: 'Dies ist ein 12-monatiger Wohnraummietvertrag zwischen Riverside Properties LLC (Vermieter) und Jordan Patel (Mieter) für Einheit 4B, 218 Riverfront Avenue. Die monatliche Grundmiete beträgt 2.450 $, fällig am 1. jedes Monats, zuzüglich einer Kaution von 4.900 $. Ohne schriftliche Kündigung mindestens 60 Tage vor Vertragsende verlängert sich der Vertrag automatisch monatlich. Strom und Internet trägt der Mieter, Wasser und Müllabfuhr sind enthalten.',
    te: 'ఈ పత్రం Unit 4B, 218 Riverfront Avenue కోసం Riverside Properties LLC (యజమాని) మరియు Jordan Patel (అద్దెదారు) మధ్య 12 నెలల నివాస అద్దె ఒప్పందం. నెలవారీ అద్దె $2,450 (ప్రతి నెల 1వ తేదీన చెల్లించాలి) మరియు సెక్యూరిటీ డిపాజిట్ $4,900. గడువు ముగియడానికి కనీసం 60 రోజుల ముందు రాతపూర్వక నోటీసు ఇవ్వకపోతే ఇది స్వయంచాలకంగా నెలవారీ ఒప్పందంగా మారుతుంది.',
    ta: 'இது Unit 4B, 218 Riverfront Avenue-க்கான Riverside Properties LLC (உரிமையாளர்) மற்றும் Jordan Patel (குத்தகைதாரர்) இடையிலான 12 மாத குடியிருப்பு வாடகை ஒப்பந்தம் ஆகும். மாத அடிப்படை வாடகை $2,450 (ஒவ்வொரு மாதமும் 1-ஆம் தேதி செலுத்த வேண்டும்), பாதுகாப்பு வைப்பு $4,900. ஒப்பந்தம் முடிவதற்கு குறைந்தது 60 நாட்களுக்கு முன் எழுத்துப்பூர்வ அறிவிப்பு வழங்காவிட்டால் தானாக மாதந்தோறும் தொடரும்.',
    ar: 'تمثل هذه الوثيقة عقد إيجار سكني لمدة 12 شهرًا بين Riverside Properties LLC (المؤجر) وJordan Patel (المستأجر) للوحدة 4B في 218 Riverfront Avenue. يبلغ الإيجار الشهري الأساسي 2,450 دولارًا يستحق في اليوم الأول من كل شهر، مع مبلغ تأمين قدره 4,900 دولار. يتحول العقد تلقائيًا إلى شهري ما لم يُقدّم إشعار كتابي قبل 60 يومًا على الأقل من تاريخ الانتهاء.',
  },
  'DOC-1041': {
    es: 'Contrato de arrendamiento comercial de 36 meses para Suite 900 (3,400 pies cuadrados) en Harborview Tower entre Harborview Holdings LP y Northbridge Analytics Corp. La renta base inicia en $11,900/mes con incrementos anuales del 3.5%, más gastos operativos NNN estimados en $2,380/mes.',
    fr: "Bail commercial de 36 mois portant sur la Suite 900 (3 400 pi²) à Harborview Tower entre Harborview Holdings LP et Northbridge Analytics Corp. Loyer de base initial de 11 900 $/mois avec majoration annuelle de 3,5 %, plus frais d'exploitation NNN estimés à 2 380 $/mois.",
    hi: 'यह Harborview Tower में Suite 900 के लिए 36 महीने का वाणिज्यिक कार्यालय पट्टा समझौता है। प्रारंभिक मूल किराया $11,900/माह है जिसमें प्रति वर्ष 3.5% वृद्धि शामिल है, साथ ही लगभग $2,380/माह के NNN परिचालन व्यय हैं।',
    de: 'Ein 36-monatiger Gewerberaummietvertrag für Suite 900 im Harborview Tower. Die anfängliche Grundmiete beträgt 11.900 $/Monat mit jährlicher Steigerung von 3,5 %, zuzüglich geschätzter NNN-Betriebskosten von 2.380 $/Monat.',
  },
  'DOC-1039': {
    es: 'Acuerdo mutuo de confidencialidad (NDA) de 2 años entre Meridian Advisory Group y Northbridge Analytics Corp. para proteger modelos financieros y datos estratégicos. Las obligaciones de confidencialidad continúan durante 3 años tras el vencimiento.',
    fr: "Accord mutuel de confidentialité (NDA) de 2 ans entre Meridian Advisory Group et Northbridge Analytics Corp. protégeant les modèles financiers et données stratégiques. Les obligations survivent 3 ans après l'expiration.",
    hi: 'यह Meridian Advisory Group और Northbridge Analytics Corp. के बीच 2 साल का पारस्परिक गोपनीयता समझौता (NDA) है, जो वित्तीय मॉडल और मूल्यांकन डेटा की सुरक्षा करता है। समाप्ति के बाद भी गोपनीयता दायित्व 3 वर्षों तक जारी रहते हैं।',
    de: 'Eine gegenseitige 2-jährige Geheimhaltungsvereinbarung (NDA) zwischen Meridian Advisory Group und Northbridge Analytics Corp. zum Schutz von Finanzmodellen und Bewertungsdaten. Die Geheimhaltungspflicht besteht 3 Jahre nach Ablauf fort.',
  },
};

const GENERIC_LANGUAGE_NOTE = {
  es: 'Resumen traducido (vista previa)',
  fr: 'Résumé traduit (aperçu)',
  hi: 'अनुवादित सारांश (पूर्वावलोकन)',
  de: 'Übersetzte Zusammenfassung (Vorschau)',
  te: 'అనువదించబడిన సారాంశం (ప్రివ్యూ)',
  ta: 'மொழிபெயர்க்கப்பட்ட சுருக்கம் (முன்னோட்டம்)',
  ar: 'ملخص مترجم (معاينة)',
};

export function getTranslatedSummary(analysis, langCode = 'en') {
  if (!analysis || langCode === 'en') {
    return {
      text: analysis?.summary || '',
      language: 'en',
      isFallback: false,
    };
  }
  const byDoc = TRANSLATED_SUMMARIES[analysis.document_id];
  if (byDoc && byDoc[langCode]) {
    return {
      text: byDoc[langCode],
      language: langCode,
      isFallback: false,
      note: GENERIC_LANGUAGE_NOTE[langCode] || 'Translated preview',
    };
  }
  return {
    text: analysis.summary || '',
    language: langCode,
    isFallback: true,
    note:
      'Live translation for this document and language is powered by the backend NLP/RAG API (VITE_USE_MOCK_API=false). Showing English source summary in preview mode.',
  };
}

export function buildExtractedSections(analysis) {
  if (!analysis) return [];
  if (Array.isArray(analysis.sections) && analysis.sections.length > 0) {
    return analysis.sections;
  }

  const sections = [];

  sections.push({
    id: 'SEC-1',
    section_number: '1',
    title: 'Preamble & Parties',
    category: 'Parties & Scope',
    page_range: 'Page 1',
    extraction_method: analysis.ocr_used ? 'OCR + NLP' : 'Native Text Extraction',
    content: (analysis.parties || [])
      .map(
        (p) =>
          `${p.name}, identified in this agreement as ${p.role}. Responsibilities summarized: ${p.responsibilities}`
      )
      .join(' '),
  });

  if (analysis.important_dates?.length) {
    sections.push({
      id: 'SEC-2',
      section_number: '2',
      title: 'Term, Duration & Renewal Schedule',
      category: 'Duration & Renewal',
      page_range: 'Pages 1–4',
      extraction_method: analysis.ocr_used ? 'OCR + NLP' : 'Native Text Extraction',
      content: analysis.important_dates
        .map((d) => `${d.label}: ${d.date}. ${d.detail}`)
        .join(' '),
    });
  }

  if (analysis.payment_terms?.length) {
    sections.push({
      id: 'SEC-3',
      section_number: '3',
      title: 'Payment Conditions, Deposits & Penalties',
      category: 'Financial Terms',
      page_range: 'Pages 2–7',
      extraction_method: analysis.ocr_used ? 'OCR + NLP' : 'Native Text Extraction',
      content: analysis.payment_terms
        .map(
          (p) =>
            `${p.item}: ${p.amount} (${p.frequency}), due ${p.due_date}. Penalty language: ${p.penalty}. Additional charges: ${p.additional_charges}.`
        )
        .join(' '),
    });
  }

  if (analysis.obligations?.length) {
    sections.push({
      id: 'SEC-4',
      section_number: '4',
      title: 'Mutual & Party-Specific Obligations',
      category: 'Obligations',
      page_range: 'Pages 3–9',
      extraction_method: analysis.ocr_used ? 'OCR + NLP' : 'Native Text Extraction',
      content: analysis.obligations
        .map((o) => `[${o.party}] ${o.obligation}`)
        .join(' '),
    });
  }

  (analysis.clauses || []).forEach((clause, idx) => {
    sections.push({
      id: `SEC-C-${idx + 1}`,
      section_number: String(5 + idx),
      title: `${clause.category}: ${clause.title}`,
      category: clause.category,
      page_range: clause.source?.split('–')?.[0]?.trim() || 'See document',
      extraction_method: analysis.ocr_used ? 'OCR + NLP' : 'Native Text Extraction',
      content: clause.summary,
    });
  });

  if (analysis.potential_risks?.length) {
    sections.push({
      id: 'SEC-REV',
      section_number: String(5 + (analysis.clauses?.length || 0)),
      title: 'Items & Missing References Flagged for Review',
      category: 'Review Notes',
      page_range: 'Multiple pages',
      extraction_method: 'NLP Structure & Gap Check',
      content: analysis.potential_risks
        .map((r) => `(${r.label}) ${r.title}: ${r.description}`)
        .join(' '),
    });
  }

  return sections;
}

export function buildGlossaryTerms(analysis) {
  if (!analysis) return [];
  if (Array.isArray(analysis.glossary) && analysis.glossary.length > 0) {
    return analysis.glossary;
  }

  const docType = (analysis.document_type || '').toLowerCase();

  if (docType.includes('non-disclosure') || docType.includes('nda')) {
    return [
      {
        term: 'Disclosing / Receiving Party',
        plain_english:
          'The party sharing private information (Disclosing) and the party promising to keep it safe (Receiving). In a mutual NDA, both sides play both roles.',
        why_it_matters: 'Determines whose obligations apply to each shared document.',
        source: 'Page 1 – Preamble',
      },
      {
        term: 'Residuals / Oral Disclosure Marking',
        plain_english:
          'A rule requiring spoken confidential information to be written down shortly afterward (e.g., within 10 business days) so both sides clearly know it is protected.',
        why_it_matters: 'If you forget to confirm verbal talks in writing, protection may not clearly apply.',
        source: 'Page 1 – Section 1.2',
      },
      {
        term: 'Injunctive / Equitable Relief',
        plain_english:
          'Asking a court to immediately stop someone from sharing confidential data, rather than only asking for money after the leak has happened.',
        why_it_matters: 'Allows fast protective action if sensitive data is at risk of exposure.',
        source: 'Page 4 – Section 8',
      },
      {
        term: 'Survival Period',
        plain_english:
          'The extra time a duty continues even after the main agreement ends (here, 3 more years after the 2-year term expires).',
        why_it_matters: 'Confidential information cannot be freely shared immediately when the NDA expires.',
        source: 'Page 3 – Section 6',
      },
      {
        term: 'Independently Developed Information',
        plain_english:
          'Ideas or materials a party created on its own without using the other side’s private data. Usually excluded from confidentiality rules.',
        why_it_matters: 'Prevents an NDA from blocking normal internal projects you already work on.',
        source: 'Page 2 – Section 3',
      },
    ];
  }

  if (docType.includes('commercial')) {
    return [
      {
        term: 'Triple Net (NNN) Lease',
        plain_english:
          'A lease where the tenant pays monthly base rent PLUS a share of the building’s property taxes, insurance, and common-area maintenance costs.',
        why_it_matters: 'Your real monthly cost is higher than base rent alone and can fluctuate yearly.',
        source: 'Page 6 – Article 5.1',
      },
      {
        term: 'CAM Reconciliation',
        plain_english:
          'A once-a-year bill balancing the estimated Common Area Maintenance costs you already paid against the actual building expenses for that year.',
        why_it_matters: 'Can result in an unexpected extra bill if actual operating costs exceeded estimates.',
        source: 'Page 7 – Article 5.4',
      },
      {
        term: 'Waiver of Subrogation',
        plain_english:
          'Both sides agree that if insurance pays for property damage, the insurance company will not try to recover that money by suing the other party.',
        why_it_matters: 'Reduces legal disputes over insured building or equipment damage.',
        source: 'Page 12 – Article 9.5',
      },
      {
        term: 'Cure Period',
        plain_english:
          'The grace window given to fix a contract violation (like a late payment or maintenance issue) before the other party can declare a formal default.',
        why_it_matters: 'Monetary cure periods (5 business days here) are often much shorter than non-monetary ones.',
        source: 'Page 16 – Article 13.1',
      },
      {
        term: 'Holdover Rent',
        plain_english:
          'A higher rent rate charged if a tenant stays past the contract end date without signing a renewal or getting written permission.',
        why_it_matters: 'Here it is listed at 200% of base rent—double the usual rate.',
        source: 'Page 18 – Article 14.5',
      },
      {
        term: 'Fair Market Value (FMV)',
        plain_english:
          'The typical rent similar office spaces in the area would charge at the time you renew, rather than a fixed number agreed today.',
        why_it_matters: 'Without a cap, renewal rent can move substantially with the real estate market.',
        source: 'Page 14 – Article 11.2',
      },
    ];
  }

  return [
    {
      term: 'Lessor / Lessee',
      plain_english:
        'Legal labels for the Landlord (Lessor, who owns/rents out the property) and the Tenant (Lessee, who rents and occupies it).',
      why_it_matters: 'Clarifies who carries each right and responsibility throughout the document.',
      source: 'Page 1 – Section 1.1',
    },
    {
      term: 'Indemnification',
      plain_english:
        'A promise by one party to cover losses, damages, or legal costs if a certain claim or problem happens.',
      why_it_matters: 'Shifts financial responsibility for accidents or third-party claims.',
      source: 'Page 9 – Section 10.2',
    },
    {
      term: 'Normal Wear and Tear',
      plain_english:
        'Expected minor aging from everyday living—like light carpet wear or faded paint—as opposed to accidental damage or neglect.',
      why_it_matters: 'Typically determines whether deductions can be taken from a security deposit.',
      source: 'Page 3 – Section 3.5',
    },
    {
      term: 'Automatic Month-to-Month Conversion (Holdover)',
      plain_english:
        'If neither side cancels in time, the lease keeps running one month at a time instead of simply ending on the final date.',
      why_it_matters: 'Missing the 60-day notice window triggers ongoing rent and a 7% rate increase here.',
      source: 'Page 4 – Section 5.2',
    },
    {
      term: 'Non-Binding Mediation',
      plain_english:
        'Bringing in a neutral third person to help both sides talk through a disagreement. "Non-binding" means neither side is forced to accept a suggestion.',
      why_it_matters: 'Offers a lower-cost step before going to court.',
      source: 'Page 12 – Section 13.3',
    },
    {
      term: 'Governing Law & Venue',
      plain_english:
        'States which region’s laws apply to interpret the contract and which local court handles formal disputes.',
      why_it_matters: 'Specific court venue is not explicitly named here—worth confirming.',
      source: 'Page 12 – Section 13.1',
    },
  ];
}

export function buildReviewChecklist(analysis) {
  if (!analysis) return [];
  if (Array.isArray(analysis.checklist) && analysis.checklist.length > 0) {
    return analysis.checklist;
  }

  const items = [];

  (analysis.potential_risks || []).forEach((flag, idx) => {
    items.push({
      id: `CHK-FLAG-${idx + 1}`,
      category: 'Flagged Clause',
      label: flag.label || 'Needs Review',
      title: flag.title,
      detail: flag.description,
      source: flag.source,
    });
  });

  (analysis.important_dates || []).slice(0, 3).forEach((d, idx) => {
    items.push({
      id: `CHK-DATE-${idx + 1}`,
      category: 'Dates & Deadlines',
      label: 'Important',
      title: `Confirm ${d.label} (${d.date})`,
      detail: d.detail,
      source: d.source,
    });
  });

  (analysis.payment_terms || []).slice(0, 2).forEach((p, idx) => {
    items.push({
      id: `CHK-PAY-${idx + 1}`,
      category: 'Financial Terms',
      label: 'Important',
      title: `Verify ${p.item}: ${p.amount}`,
      detail: `Frequency: ${p.frequency} • Due: ${p.due_date}. Penalty: ${p.penalty}`,
      source: p.source,
    });
  });

  const missingGoverning = (analysis.clauses || []).find(
    (c) => c.label === 'Missing Information'
  );
  if (
    missingGoverning &&
    !items.some((i) => i.source === missingGoverning.source)
  ) {
    items.push({
      id: 'CHK-MISS-1',
      category: 'Missing Details',
      label: 'Missing Information',
      title: `Clarify ${missingGoverning.category}: ${missingGoverning.title}`,
      detail: missingGoverning.summary,
      source: missingGoverning.source,
    });
  }

  items.push({
    id: 'CHK-SIGN-1',
    category: 'Final Verification',
    label: 'Needs Review',
    title: 'Cross-check referenced exhibits, addenda, and signature blocks',
    detail:
      'Confirm that every attachment named inside the agreement is physically included before signing.',
    source: 'Full Document',
  });

  return items;
}

export function buildRagCitations(analysis, question = '') {
  if (!analysis) return [];
  const q = question.toLowerCase();
  const candidates = [];

  if (q.includes('part')) {
    (analysis.parties || []).forEach((p) => {
      candidates.push({
        clause: p.source,
        excerpt: `${p.name} (${p.role}) — ${p.responsibilities}`,
        relevance: 0.96,
      });
    });
  } else if (q.includes('payment') || q.includes('rent') || q.includes('fee') || q.includes('penalt')) {
    (analysis.payment_terms || []).slice(0, 2).forEach((p, idx) => {
      candidates.push({
        clause: p.source,
        excerpt: `${p.item}: ${p.amount} (${p.frequency}), due ${p.due_date}. Penalty: ${p.penalty}`,
        relevance: idx === 0 ? 0.95 : 0.87,
      });
    });
  } else if (q.includes('terminat') || q.includes('confidential') || q.includes('renew') || q.includes('nda')) {
    (analysis.clauses || [])
      .filter((c) => {
        const cat = c.category.toLowerCase();
        return (
          (q.includes('terminat') && cat.includes('terminat')) ||
          ((q.includes('confidential') || q.includes('nda')) && cat.includes('confidential')) ||
          (q.includes('renew') && cat.includes('renew'))
        );
      })
      .forEach((c) => {
        candidates.push({
          clause: c.source,
          excerpt: `${c.title}: ${c.summary}`,
          relevance: 0.94,
        });
      });
  } else if (q.includes('responsibilit') || q.includes('obligation')) {
    (analysis.obligations || []).slice(0, 3).forEach((o, idx) => {
      candidates.push({
        clause: o.source,
        excerpt: `[${o.party}] ${o.obligation}`,
        relevance: 0.93 - idx * 0.04,
      });
    });
  }

  if (candidates.length === 0) {
    (analysis.source_references || []).slice(0, 2).forEach((ref, idx) => {
      candidates.push({
        clause: `Page ${ref.page} – ${ref.clause}`,
        excerpt: `Relevant section covering ${ref.topic}.`,
        relevance: 0.84 - idx * 0.06,
      });
    });
  }

  return candidates.slice(0, 3);
}
