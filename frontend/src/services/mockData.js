/**
 * Realistic sample mock data used ONLY when VITE_USE_MOCK_API=true.
 * Structured to mirror docs/API_CONTRACT.md response schemas closely.
 *
 * All review flags use neutral descriptive labels only:
 *   "Needs Review" | "Important" | "Unclear" | "Missing Information"
 * No legal validity conclusions are claimed.
 */

const now = Date.now();
const hoursFromNow = (h) => new Date(now + h * 3600 * 1000).toISOString();
const hoursAgo = (h) => new Date(now - h * 3600 * 1000).toISOString();

export const INITIAL_DOCUMENTS = [
  {
    document_id: 'DOC-1042',
    filename: 'Riverside_Residential_Lease_2027.pdf',
    document_type: 'Residential Lease Agreement',
    file_size: 1482900,
    mime_type: 'application/pdf',
    pages: 14,
    upload_date: hoursAgo(3),
    expires_at: hoursFromNow(21),
    status: 'completed',
    encryption_status: 'Encrypted at rest (AES-256) & in transit (TLS 1.3)',
    report_status: 'ready',
    report_generated_at: hoursAgo(2.8),
  },
  {
    document_id: 'DOC-1041',
    filename: 'Harborview_Commercial_Office_Lease.docx',
    document_type: 'Commercial Lease',
    file_size: 2340112,
    mime_type:
      'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    pages: 26,
    upload_date: hoursAgo(9),
    expires_at: hoursFromNow(15),
    status: 'completed',
    encryption_status: 'Encrypted at rest (AES-256) & in transit (TLS 1.3)',
    report_status: 'ready',
    report_generated_at: hoursAgo(8.5),
  },
  {
    document_id: 'DOC-1040',
    filename: 'Vendor_Maintenance_Services_Agreement.pdf',
    document_type: 'Service Agreement',
    file_size: 894520,
    mime_type: 'application/pdf',
    pages: 9,
    upload_date: hoursAgo(1.2),
    expires_at: hoursFromNow(22.8),
    status: 'processing',
    encryption_status: 'Encrypted at rest (AES-256) & in transit (TLS 1.3)',
    report_status: 'pending',
    report_generated_at: null,
  },
  {
    document_id: 'DOC-1039',
    filename: 'Mutual_NDA_Property_Advisory.pdf',
    document_type: 'Non-Disclosure Agreement',
    file_size: 412300,
    mime_type: 'application/pdf',
    pages: 5,
    upload_date: hoursAgo(20),
    expires_at: hoursFromNow(4),
    status: 'completed',
    encryption_status: 'Encrypted at rest (AES-256) & in transit (TLS 1.3)',
    report_status: 'ready',
    report_generated_at: hoursAgo(19.5),
  },
];

export const INITIAL_ANALYSES = {
  'DOC-1042': {
    document_id: 'DOC-1042',
    filename: 'Riverside_Residential_Lease_2027.pdf',
    document_type: 'Residential Lease Agreement',
    status: 'completed',
    analyzed_at: hoursAgo(2.8),
    summary:
      'This document is a 12-month residential apartment lease between Riverside Properties LLC (Landlord) and Jordan Patel (Tenant) for Unit 4B, 218 Riverfront Avenue. Monthly base rent is $2,450, due on the 1st of each calendar month, accompanied by a $4,900 security deposit. The lease automatically converts to a month-to-month tenancy unless either party submits written notice at least 60 days before the expiration date. Utilities for electricity and internet are assigned to the tenant, while water and trash collection are covered by the landlord. Several provisions—including late-fee compounding language, entry notice exceptions, and early termination charges—are flagged for closer review.',
    parties: [
      {
        name: 'Riverside Properties LLC',
        role: 'Landlord / Lessor',
        responsibilities:
          'Maintain structural integrity, plumbing, heating, and shared common areas; provide water and trash removal; return the security deposit with an itemized statement within 30 days after move-out.',
        source: 'Page 1 – Section 1.1 (Parties)',
      },
      {
        name: 'Jordan Patel',
        role: 'Tenant / Lessee',
        responsibilities:
          'Pay monthly rent and utilities on time; maintain unit cleanliness; report repair issues promptly; refrain from unauthorized subleasing or structural alterations.',
        source: 'Page 1 – Section 1.1 (Parties)',
      },
      {
        name: 'Metro Property Management Inc.',
        role: 'Authorized Managing Agent',
        responsibilities:
          'Collect monthly payments, coordinate routine maintenance requests, and receive written notices on behalf of the Landlord.',
        source: 'Page 2 – Section 1.4 (Managing Agent)',
      },
    ],
    important_dates: [
      {
        label: 'Agreement Start Date',
        date: 'January 1, 2027',
        detail: 'Lease commencement and key handover window begins at 9:00 AM.',
        source: 'Page 1 – Section 2.1',
      },
      {
        label: 'Agreement End Date',
        date: 'December 31, 2027',
        detail: 'End of the initial 12-month fixed lease term.',
        source: 'Page 1 – Section 2.1',
      },
      {
        label: 'Renewal / Non-Renewal Notice Deadline',
        date: 'November 1, 2027',
        detail: '60 days prior to expiration to prevent automatic month-to-month conversion.',
        source: 'Page 4 – Section 5.2',
      },
      {
        label: 'Monthly Payment Deadline',
        date: '1st of each month (grace period through the 5th)',
        detail: 'Rent is considered past due on the 6th calendar day.',
        source: 'Page 2 – Section 3.1',
      },
      {
        label: 'Early Termination Notice Deadline',
        date: 'Minimum 45 days written notice',
        detail: 'Required before requested early move-out date, subject to lease-break fee.',
        source: 'Page 6 – Section 7.4',
      },
    ],
    payment_terms: [
      {
        item: 'Monthly Base Rent',
        amount: '$2,450.00',
        frequency: 'Monthly',
        due_date: '1st of each month',
        penalty: '$125.00 flat fee after 5-day grace period, plus $15/day thereafter.',
        additional_charges: 'Parking space optional at $140/month.',
        source: 'Page 2 – Section 3.1 & 3.3',
      },
      {
        item: 'Security Deposit',
        amount: '$4,900.00',
        frequency: 'One-time (prior to move-in)',
        due_date: 'December 28, 2026',
        penalty: 'Deductions permitted for unpaid rent or damage beyond normal wear and tear.',
        additional_charges: 'Refundable within 30 days of lease termination.',
        source: 'Page 3 – Section 3.4',
      },
      {
        item: 'Early Termination Fee',
        amount: '$4,900.00 (2 months rent)',
        frequency: 'One-time (if triggered)',
        due_date: 'With written termination notice',
        penalty: 'Forfeiture of promotional concessions if terminated during first 6 months.',
        additional_charges: 'Re-letting administrative fee of $350 mentioned separately.',
        source: 'Page 6 – Section 7.4',
      },
      {
        item: 'Pet Fee (if applicable)',
        amount: '$300.00 non-refundable + $45.00/month',
        frequency: 'One-time / Monthly',
        due_date: 'Upon pet approval',
        penalty: '$250 unauthorized pet notice charge.',
        additional_charges: 'Limit of 2 domestic pets under 50 lbs.',
        source: 'Page 7 – Section 8.2',
      },
    ],
    obligations: [
      {
        party: 'Tenant',
        obligation: 'Maintain active renters insurance with at least $100,000 personal liability coverage throughout the tenancy.',
        source: 'Page 5 – Section 6.3',
      },
      {
        party: 'Tenant',
        obligation: 'Provide written notice before installing fixtures, painting walls, or replacing locks.',
        source: 'Page 5 – Section 6.1',
      },
      {
        party: 'Tenant',
        obligation: 'Pay electricity, natural gas, and internet services directly to utility providers.',
        source: 'Page 3 – Section 4.1',
      },
      {
        party: 'Landlord',
        obligation: 'Provide at least 24 hours advance notice prior to non-emergency entry into the premises.',
        source: 'Page 8 – Section 9.1',
      },
      {
        party: 'Landlord',
        obligation: 'Respond to urgent habitability repairs (heat, water, electrical safety) within 24–48 hours.',
        source: 'Page 8 – Section 9.4',
      },
      {
        party: 'Landlord',
        obligation: 'Furnish written accounting of any security deposit deductions within 30 days after surrender.',
        source: 'Page 3 – Section 3.5',
      },
    ],
    clauses: [
      {
        category: 'Confidentiality',
        title: 'Privacy & Personal Data Handling',
        summary:
          'Personal contact and financial details submitted on the rental application are restricted to property management operations and credit verification unless disclosure is required by law.',
        label: 'Important',
        source: 'Page 11 – Section 12.6',
      },
      {
        category: 'Termination',
        title: 'Early Lease Break & Default',
        summary:
          'Tenant may exit early with 45 days written notice and a fee equal to two months of rent. Landlord may initiate termination proceedings after 7 days of written notice for unresolved non-payment.',
        label: 'Needs Review',
        source: 'Page 6 – Section 7.4',
      },
      {
        category: 'Renewal',
        title: 'Automatic Month-to-Month Conversion',
        summary:
          'If neither party sends written non-renewal notice at least 60 days before December 31, 2027, the agreement continues month-to-month at a 7% rate adjustment unless a new fixed term is signed.',
        label: 'Important',
        source: 'Page 4 – Section 5.2',
      },
      {
        category: 'Liability',
        title: 'Indemnification & Property Loss',
        summary:
          'Landlord is not described as responsible for theft or damage to tenant personal belongings caused by third parties or utility interruptions, except where caused by Landlord gross negligence.',
        label: 'Needs Review',
        source: 'Page 9 – Section 10.2',
      },
      {
        category: 'Dispute Resolution',
        title: 'Mediation Before Litigation',
        summary:
          'Both parties agree to attempt informal written resolution and non-binding mediation for disputes exceeding $1,500 before filing suit, except for urgent possession or safety filings.',
        label: 'Important',
        source: 'Page 12 – Section 13.3',
      },
      {
        category: 'Governing Law',
        title: 'State Jurisdiction',
        summary:
          'The agreement references the laws of the state and county in which the leased property is located. Specific court venue details are not explicitly named.',
        label: 'Missing Information',
        source: 'Page 12 – Section 13.1',
      },
    ],
    potential_risks: [
      {
        title: 'Daily Compounding Late Fee Description',
        label: 'Needs Review',
        description:
          'Section 3.3 combines a $125 flat late fee with an ongoing $15/day charge without specifying a maximum monthly cap. Clarify whether a statutory cap applies in your jurisdiction.',
        source: 'Page 2 – Section 3.3',
      },
      {
        title: 'Unspecified "Normal Wear and Tear" Criteria',
        label: 'Unclear',
        description:
          'Security deposit deductions reference "excessive wear" and "professional cleaning requirements" without providing a move-out checklist or standard depreciation schedule.',
        source: 'Page 3 – Section 3.5',
      },
      {
        title: 'Automatic Rent Increase on Month-to-Month Renewal',
        label: 'Needs Review',
        description:
          'Failure to submit a 60-day non-renewal notice automatically triggers a 7% monthly rent increase during holdover months.',
        source: 'Page 4 – Section 5.2',
      },
      {
        title: 'Missing Lead-Based Paint / Local Disclosure Addendum',
        label: 'Missing Information',
        description:
          'The lease references "Addendum C – Property Condition & Safety Disclosures," but that attachment does not appear in the uploaded 14-page document.',
        source: 'Page 13 – Exhibit List',
      },
      {
        title: 'Broad "Operational Necessity" Entry Exception',
        label: 'Unclear',
        description:
          'While Section 9.1 specifies 24-hour notice, Section 9.2 permits entry for "operational inspections" without defining how urgently notice must be delivered.',
        source: 'Page 8 – Section 9.2',
      },
    ],
    source_references: [
      { page: 1, clause: 'Section 1.1 & 2.1', topic: 'Parties and Lease Term' },
      { page: 2, clause: 'Section 3.1 & 3.3', topic: 'Monthly Rent and Late Fees' },
      { page: 3, clause: 'Section 3.4 & 3.5', topic: 'Security Deposit Rules' },
      { page: 4, clause: 'Section 5.2', topic: 'Renewal and Holdover Terms' },
      { page: 6, clause: 'Section 7.4', topic: 'Early Termination Conditions' },
      { page: 8, clause: 'Section 9.1 & 9.2', topic: 'Entry Notice and Repairs' },
      { page: 9, clause: 'Section 10.2', topic: 'Liability Allocation' },
      { page: 12, clause: 'Section 13.1 & 13.3', topic: 'Governing Law & Disputes' },
    ],
  },

  'DOC-1041': {
    document_id: 'DOC-1041',
    filename: 'Harborview_Commercial_Office_Lease.docx',
    document_type: 'Commercial Lease',
    status: 'completed',
    analyzed_at: hoursAgo(8.5),
    summary:
      'A 36-month commercial office lease covering Suite 900 (3,400 sq. ft.) at Harborview Tower between Harborview Holdings LP (Landlord) and Northbridge Analytics Corp. (Tenant). Base rent starts at $11,900/month with annual 3.5% escalations, plus proportional Triple Net (NNN) operating expenses estimated at $2,380/month. Includes a 180-day renewal option window and a corporate guarantee requirement. Several indemnity and CAM pass-through terms merit detailed review.',
    parties: [
      {
        name: 'Harborview Holdings LP',
        role: 'Landlord',
        responsibilities:
          'Deliver tenant improvement allowance, maintain building core/shell and elevators, administer annual CAM reconciliations.',
        source: 'Page 1 – Recitals',
      },
      {
        name: 'Northbridge Analytics Corp.',
        role: 'Tenant',
        responsibilities:
          'Pay base rent and NNN share, maintain commercial general liability insurance, restrict premises to general office use.',
        source: 'Page 1 – Recitals',
      },
    ],
    important_dates: [
      {
        label: 'Lease Commencement Date',
        date: 'March 1, 2027',
        detail: 'Follows substantial completion of Landlord work.',
        source: 'Page 2 – Article 2',
      },
      {
        label: 'Lease Expiration Date',
        date: 'February 28, 2030',
        detail: 'End of 36-month initial commercial term.',
        source: 'Page 2 – Article 2',
      },
      {
        label: 'Renewal Option Window',
        date: 'September 1, 2029',
        detail: 'At least 180 days prior notice required to exercise one 3-year option.',
        source: 'Page 14 – Article 11',
      },
      {
        label: 'Annual CAM Reconciliation',
        date: 'April 30 each calendar year',
        detail: 'Landlord provides itemized operating expense true-up.',
        source: 'Page 7 – Article 5.4',
      },
    ],
    payment_terms: [
      {
        item: 'Base Rent (Year 1)',
        amount: '$11,900.00',
        frequency: 'Monthly',
        due_date: '1st of each month',
        penalty: '5% late charge after 5 business days plus 10% annual interest.',
        additional_charges: '3.5% annual escalation each March 1.',
        source: 'Page 4 – Article 4.1',
      },
      {
        item: 'Estimated NNN / CAM Share',
        amount: '$2,380.00',
        frequency: 'Monthly',
        due_date: '1st of each month',
        penalty: 'Subject to same default schedule as Base Rent.',
        additional_charges: 'Adjusted annually based on actual building expenses.',
        source: 'Page 6 – Article 5.1',
      },
      {
        item: 'Security Deposit / Letter of Credit',
        amount: '$35,700.00',
        frequency: 'One-time',
        due_date: 'Upon lease execution',
        penalty: 'May be drawn upon uncured monetary default.',
        additional_charges: 'Returned within 45 days post-expiration.',
        source: 'Page 8 – Article 6.1',
      },
    ],
    obligations: [
      {
        party: 'Tenant',
        obligation: 'Maintain $2M per occurrence / $4M aggregate commercial general liability insurance.',
        source: 'Page 11 – Article 9.2',
      },
      {
        party: 'Tenant',
        obligation: 'Restore non-standard cabling or specialized partitions if requested prior to surrender.',
        source: 'Page 18 – Article 14.3',
      },
      {
        party: 'Landlord',
        obligation: 'Provide up to $85,000 tenant improvement allowance upon receipt of paid contractor invoices.',
        source: 'Page 22 – Exhibit B',
      },
    ],
    clauses: [
      {
        category: 'Confidentiality',
        title: 'Financial Terms Confidentiality',
        summary: 'Rent schedule and tenant improvement incentives are designated as confidential except to advisors, lenders, and auditors.',
        label: 'Important',
        source: 'Page 20 – Article 18.4',
      },
      {
        category: 'Termination',
        title: 'Default & Cure Periods',
        summary: '5 business days cure period for monetary default; 30 days for non-monetary default. No unilateral early exit right for Tenant.',
        label: 'Needs Review',
        source: 'Page 16 – Article 13.1',
      },
      {
        category: 'Renewal',
        title: 'Fair Market Value Option',
        summary: 'One optional 3-year renewal term at 95% of prevailing Fair Market Value, with no cap specified.',
        label: 'Needs Review',
        source: 'Page 14 – Article 11.2',
      },
      {
        category: 'Liability',
        title: 'Mutual Waiver of Subrogation',
        summary: 'Both parties waive property damage claims covered by required insurance policies.',
        label: 'Important',
        source: 'Page 12 – Article 9.5',
      },
      {
        category: 'Dispute Resolution',
        title: 'Bench Trial Waiver & Arbitration',
        summary: 'Disputes regarding Fair Market Value go to binding baseball-style appraisal; other disputes proceed in state court.',
        label: 'Needs Review',
        source: 'Page 21 – Article 19.2',
      },
      {
        category: 'Governing Law',
        title: 'State of Delaware / Property Location',
        summary: 'Constructed under laws of the state where Harborview Tower sits.',
        label: 'Important',
        source: 'Page 21 – Article 19.1',
      },
    ],
    potential_risks: [
      {
        title: 'Uncapped Controllable Operating Expense Pass-Throughs',
        label: 'Needs Review',
        description:
          'Article 5 does not set a yearly percentage cap on controllable Common Area Maintenance (CAM) expense increases.',
        source: 'Page 6 – Article 5.2',
      },
      {
        title: 'Undefined Audit Rights for CAM Charges',
        label: 'Missing Information',
        description:
          'The lease mentions annual reconciliation statements but does not clearly state how long Tenant has to review underlying invoices.',
        source: 'Page 7 – Article 5.4',
      },
      {
        title: 'Holdover Rent at 200%',
        label: 'Needs Review',
        description:
          'Remaining past expiration without Landlord consent incurs double base rent plus potential consequential damages.',
        source: 'Page 18 – Article 14.5',
      },
    ],
    source_references: [
      { page: 1, clause: 'Recitals', topic: 'Parties & Premises' },
      { page: 4, clause: 'Article 4.1', topic: 'Base Rent & Escalation' },
      { page: 6, clause: 'Article 5.1–5.4', topic: 'NNN & CAM Reconciliation' },
      { page: 14, clause: 'Article 11', topic: 'Renewal Option' },
      { page: 16, clause: 'Article 13.1', topic: 'Default & Cure Periods' },
    ],
  },

  'DOC-1039': {
    document_id: 'DOC-1039',
    filename: 'Mutual_NDA_Property_Advisory.pdf',
    document_type: 'Non-Disclosure Agreement',
    status: 'completed',
    analyzed_at: hoursAgo(19.5),
    summary:
      'A mutual 2-year Non-Disclosure Agreement between Meridian Advisory Group and Northbridge Analytics Corp. protecting financial models, tenant rolls, and strategic property evaluation materials. Confidentiality obligations survive for 3 years after expiration. The agreement excludes independently developed or publicly available information.',
    parties: [
      {
        name: 'Meridian Advisory Group',
        role: 'Disclosing / Receiving Party',
        responsibilities:
          'Protect shared valuation data, restrict internal access on a need-to-know basis, return or destroy copies upon written request.',
        source: 'Page 1 – Preamble',
      },
      {
        name: 'Northbridge Analytics Corp.',
        role: 'Disclosing / Receiving Party',
        responsibilities:
          'Safeguard proprietary portfolio metrics and notify the other party promptly of any compelled disclosure.',
        source: 'Page 1 – Preamble',
      },
    ],
    important_dates: [
      {
        label: 'Effective Date',
        date: 'December 22, 2026',
        detail: 'Date obligations begin upon mutual signature.',
        source: 'Page 1 – Preamble',
      },
      {
        label: 'Term Expiration',
        date: 'December 22, 2028',
        detail: '2-year disclosure period.',
        source: 'Page 3 – Section 6',
      },
      {
        label: 'Survival Period',
        date: 'December 22, 2031',
        detail: 'Confidentiality extends 3 years beyond expiration.',
        source: 'Page 3 – Section 6',
      },
    ],
    payment_terms: [
      {
        item: 'Monetary Consideration',
        amount: 'None specified',
        frequency: 'N/A',
        due_date: 'N/A',
        penalty: 'No liquidated damages amount listed; injunctive relief referenced.',
        additional_charges: 'Each party bears its own transaction costs.',
        source: 'Page 4 – Section 8',
      },
    ],
    obligations: [
      {
        party: 'Both Parties',
        obligation: 'Use confidential material solely for evaluating the potential advisory engagement.',
        source: 'Page 2 – Section 2.1',
      },
      {
        party: 'Both Parties',
        obligation: 'Destroy or certify deletion of confidential documents within 15 days of written demand.',
        source: 'Page 3 – Section 5',
      },
    ],
    clauses: [
      {
        category: 'Confidentiality',
        title: 'Standard Exceptions',
        summary: 'Excludes publicly known data, prior possessions, third-party lawful disclosures, and independent development.',
        label: 'Important',
        source: 'Page 2 – Section 3',
      },
      {
        category: 'Termination',
        title: 'Termination on 15 Days Notice',
        summary: 'Either party may halt further disclosures with 15 days written notice without affecting prior obligations.',
        label: 'Important',
        source: 'Page 3 – Section 6',
      },
      {
        category: 'Liability',
        title: 'No Consequential Damages Cap',
        summary: 'Document states equitable relief is available; monetary liability cap is not specified.',
        label: 'Missing Information',
        source: 'Page 4 – Section 8',
      },
      {
        category: 'Governing Law',
        title: 'New York Law',
        summary: 'Agreement specifies New York State law without regard to conflict-of-laws rules.',
        label: 'Important',
        source: 'Page 5 – Section 10',
      },
    ],
    potential_risks: [
      {
        title: 'Residuals Clause Absent / Broad Marking Language',
        label: 'Unclear',
        description:
          'Oral disclosures must be summarized in writing within 10 business days to remain protected, which can be operationally easy to miss.',
        source: 'Page 1 – Section 1.2',
      },
      {
        title: 'No Backup Retention Carve-Out Specified',
        label: 'Missing Information',
        description:
          'Section 5 calls for complete deletion of copies but does not explicitly address routine encrypted backup archives.',
        source: 'Page 3 – Section 5',
      },
    ],
    source_references: [
      { page: 1, clause: 'Section 1.2', topic: 'Oral Disclosure Summary Rule' },
      { page: 2, clause: 'Section 3', topic: 'Confidentiality Exclusions' },
      { page: 3, clause: 'Section 5 & 6', topic: 'Return of Materials & Survival' },
      { page: 5, clause: 'Section 10', topic: 'Governing Law' },
    ],
  },
};

export const SUGGESTED_CHAT_QUESTIONS = [
  'Who are the parties involved?',
  'What are my responsibilities?',
  'What are the payment conditions?',
  'How can this agreement be terminated?',
  'What are the penalties?',
  'Does this contract contain a confidentiality clause?',
];

export function buildMockChatAnswer(analysis, question) {
  const q = question.toLowerCase();

  if (!analysis) {
    return {
      answer:
        'This document does not yet have a completed analysis. Run contract analysis first so answers can cite specific pages and clauses.',
      source: 'System Notice',
    };
  }

  if (q.includes('part')) {
    const names = analysis.parties
      .map((p) => `${p.name} (${p.role})`)
      .join(', ');
    return {
      answer: `Based on the uploaded document, the parties identified are: ${names}. ${analysis.parties[0]?.responsibilities || ''}`,
      source: analysis.parties[0]?.source || 'Page 1 – Parties Section',
    };
  }

  if (q.includes('responsibilit') || q.includes('obligation')) {
    const items = analysis.obligations
      .slice(0, 3)
      .map((o) => `• ${o.party}: ${o.obligation}`)
      .join('\n');
    return {
      answer: `Key responsibilities described in the document include:\n${items}`,
      source: analysis.obligations[0]?.source || 'Obligations Section',
    };
  }

  if (q.includes('payment') || q.includes('rent') || q.includes('deposit') || q.includes('fee')) {
    const main = analysis.payment_terms[0];
    return {
      answer: main
        ? `${main.item} is listed as ${main.amount} (${main.frequency}), due ${main.due_date}. Penalties noted: ${main.penalty} Additional charges: ${main.additional_charges}`
        : 'No explicit payment amounts were extracted from this document.',
      source: main?.source || 'Payment Terms Section',
    };
  }

  if (q.includes('terminat') || q.includes('cancel') || q.includes('break')) {
    const term = analysis.clauses.find((c) => c.category.toLowerCase().includes('terminat'));
    return {
      answer: term
        ? `${term.summary} Note: This summarizes the wording in the document and is flagged "${term.label}" for your review.`
        : 'No standalone termination clause was identified in the current extraction.',
      source: term?.source || 'Termination Clause',
    };
  }

  if (q.includes('penalt') || q.includes('late') || q.includes('fine')) {
    const penalties = analysis.payment_terms
      .filter((p) => p.penalty && p.penalty !== 'N/A')
      .map((p) => `• ${p.item}: ${p.penalty}`)
      .join('\n');
    return {
      answer: penalties
        ? `The document notes the following charges and penalty terms:\n${penalties}`
        : 'No explicit monetary penalty amounts were detected in the extracted sections.',
      source: analysis.payment_terms[0]?.source || 'Payment & Default Section',
    };
  }

  if (q.includes('confidential') || q.includes('privacy') || q.includes('nda')) {
    const conf = analysis.clauses.find((c) => c.category.toLowerCase().includes('confidential'));
    return {
      answer: conf
        ? `Yes. ${conf.title}: ${conf.summary}`
        : 'No dedicated confidentiality clause was detected in the extracted summary. You may want to verify the full document directly.',
      source: conf?.source || 'General Provisions',
    };
  }

  if (q.includes('renew') || q.includes('expir') || q.includes('date')) {
    const dates = analysis.important_dates
      .slice(0, 3)
      .map((d) => `• ${d.label}: ${d.date} (${d.detail})`)
      .join('\n');
    return {
      answer: `Key dates extracted from this contract:\n${dates}`,
      source: analysis.important_dates[0]?.source || 'Term & Dates Section',
    };
  }

  return {
    answer: `Based on the current extraction for "${analysis.filename}", ${analysis.summary.slice(0, 260)}... For specific wording, review the relevant tab in Contract Analysis or ask about parties, payment conditions, renewal dates, penalties, confidentiality, or termination.`,
    source: analysis.source_references?.[0]
      ? `Page ${analysis.source_references[0].page} – ${analysis.source_references[0].clause}`
      : 'Document Summary',
  };
}

export const MOCK_COMPARISON_RESULT = {
  summary: {
    total_changes: 4,
    added: 1,
    deleted: 1,
    modified: 2,
    overview:
      'The revised draft introduces an explicit utility maintenance reimbursement clause, removes the complimentary parking incentive, shortens the non-renewal notice requirement from 60 to 45 days, and adjusts the early termination charge upward. Review these changes alongside your original copy before signing.',
  },
  changes: [
    {
      id: 'CHG-1',
      type: 'added',
      clause: 'Section 4.3 – Smart Thermostat & HVAC Filter Maintenance',
      page_ref: 'Revised Page 3',
      original_text: '(Not present in original agreement)',
      updated_text:
        'Tenant shall replace standard HVAC air filters every 90 days and reimburse Landlord up to $85 per visit for technician replacements caused by missed filter maintenance.',
      explanation:
        'Adds a recurring tenant maintenance task and potential service reimbursement fee that did not appear in the original contract.',
    },
    {
      id: 'CHG-2',
      type: 'deleted',
      clause: 'Section 3.6 – Complimentary Parking Allocation',
      page_ref: 'Original Page 3',
      original_text:
        'One uncovered reserved parking space (Space #P-14) is provided to Tenant at no additional monthly charge during the initial 12-month lease term.',
      updated_text: '(Removed in revised agreement)',
      explanation:
        'Removes the free parking benefit included in the initial draft; parking is now only referenced as an optional paid add-on.',
    },
    {
      id: 'CHG-3',
      type: 'modified',
      clause: 'Section 5.2 – Renewal & Non-Renewal Notice Window',
      page_ref: 'Page 4',
      original_text:
        'Either party must provide written notice of non-renewal at least sixty (60) days prior to the end of the fixed lease term.',
      updated_text:
        'Either party must provide written notice of non-renewal at least forty-five (45) days prior to the end of the fixed lease term.',
      explanation:
        'Shortens the required advance notice period by 15 days, giving both parties slightly more flexibility before automatic renewal.',
    },
    {
      id: 'CHG-4',
      type: 'modified',
      clause: 'Section 7.4 – Early Termination Charge',
      page_ref: 'Page 6',
      original_text:
        'Early termination requires 45 days written notice and a lease-break fee equal to one and one-half (1.5) months of base rent.',
      updated_text:
        'Early termination requires 60 days written notice and a lease-break fee equal to two (2.0) months of base rent, plus forfeiture of move-in concessions.',
      explanation:
        'Increases the required notice period from 45 to 60 days, raises the fee from 1.5 to 2 months of rent, and adds repayment of any move-in discounts.',
    },
  ],
};
