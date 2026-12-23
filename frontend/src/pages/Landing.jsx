import React from 'react';
import { Link } from 'react-router-dom';
import {
  Upload,
  FileSearch,
  MessageSquareText,
  GitCompare,
  CalendarClock,
  ShieldCheck,
  Lock,
  Clock,
  FileText,
  CheckCircle2,
  AlertTriangle,
  ArrowRight,
  Download,
  BookOpen,
} from 'lucide-react';
import Navbar, { BrandLogo } from '../components/Navbar';

const FEATURES = [
  {
    icon: FileText,
    title: 'Plain-Language Summaries',
    description:
      'Turn dense leases, NDAs, and service agreements into concise, readable executive summaries without legal jargon.',
  },
  {
    icon: FileSearch,
    title: 'Clause Identification',
    description:
      'Automatically surfaces confidentiality, termination, renewal, liability, dispute resolution, and governing law terms.',
  },
  {
    icon: CalendarClock,
    title: 'Dates & Payment Schedules',
    description:
      'Extracts effective dates, notice deadlines, renewal windows, rent/payment amounts, and stated penalty conditions.',
  },
  {
    icon: AlertTriangle,
    title: 'Neutral Flags & Review Checklist',
    description:
      'Highlights unclear wording, missing references, or unusual terms and builds an interactive pre-signing checklist.',
  },
  {
    icon: MessageSquareText,
    title: 'RAG Q&A & Multilingual Explanations',
    description:
      'Ask clause-grounded questions with retrieved excerpts and read plain-language explanations across multiple languages.',
  },
  {
    icon: GitCompare,
    title: 'Contract Version Comparison',
    description:
      'Upload original and revised drafts side by side to spot added, removed, and modified wording instantly.',
  },
];

const STEPS = [
  {
    step: '01',
    icon: Upload,
    title: 'Upload your agreement',
    description:
      'Securely upload PDF, DOCX, or scanned image contracts with OCR mode and choose your explanation language.',
  },
  {
    step: '02',
    icon: FileSearch,
    title: 'AI analyzes the document',
    description:
      'ClauseWise parses structure, dates, obligations, and key sections while linking each finding back to its source.',
  },
  {
    step: '03',
    icon: BookOpen,
    title: 'Understand important clauses',
    description:
      'Review organized tabs covering parties, payment terms, obligations, clauses, and items flagged for closer attention.',
  },
  {
    step: '04',
    icon: Download,
    title: 'Ask questions and download reports',
    description:
      'Ask RAG-grounded questions with clause citations, complete your review checklist, and export simplified reports.',
  },
];

export default function Landing() {
  return (
    <div id="home" className="min-h-screen bg-[#f7f8fa] text-slate-800">
      <Navbar />

      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-slate-200/80 bg-white">
        <div
          className="pointer-events-none absolute inset-0 bg-[radial-gradient(#e2e8f0_1px,transparent_1px)] opacity-45 [background-size:24px_24px]"
          aria-hidden="true"
        />

        <div className="relative mx-auto max-w-7xl px-4 pb-20 pt-14 sm:px-6 lg:grid lg:grid-cols-12 lg:items-center lg:gap-12 lg:px-8 lg:pb-24 lg:pt-20">
          {/* Left Copy */}
          <div className="lg:col-span-6">
            <div className="inline-flex items-center gap-2 rounded-full border border-blue-200 bg-blue-50/80 px-3 py-1 text-xs font-semibold text-blue-800">
              <ShieldCheck className="h-3.5 w-3.5" />
              <span>AI-Powered Document Clarity Platform</span>
            </div>

            <h1 className="mt-6 text-4xl font-extrabold leading-[1.12] tracking-tight text-navy-900 sm:text-5xl">
              Understand Every Contract. Make Informed Decisions.
            </h1>

            <p className="mt-5 max-w-xl text-base leading-relaxed text-slate-600 sm:text-lg">
              ClauseWise helps renters, founders, and teams decode complex legal
              agreements into plain-language summaries, structured clauses, key dates,
              neutral review flags, and cited answers—in minutes.
            </p>

            <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:items-center">
              <Link to="/upload" className="btn-primary px-6 py-3 text-sm">
                <Upload className="h-4 w-4" />
                <span>Upload Your Contract</span>
              </Link>
              <a href="#features" className="btn-secondary px-6 py-3 text-sm">
                <span>Explore Features</span>
                <ArrowRight className="h-4 w-4" />
              </a>
            </div>

            <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-2 text-xs font-medium text-slate-500">
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                PDF, DOCX &amp; scanned docs (OCR)
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                RAG clause citations
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                Multilingual &amp; review checklists
              </span>
            </div>
          </div>

          {/* Right Product Preview Mockup */}
          <div className="mt-12 lg:col-span-6 lg:mt-0">
            <div className="relative mx-auto max-w-lg rounded-2xl border border-slate-200 bg-white p-5 shadow-soft sm:p-6">
              {/* Top Window Bar */}
              <div className="flex items-center justify-between border-b border-slate-100 pb-4">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-navy-900 text-white">
                    <FileText className="h-4 w-4" />
                  </div>
                  <div>
                    <p className="text-xs font-semibold text-navy-900">
                      Riverside_Lease_2027.pdf
                    </p>
                    <p className="text-[11px] text-slate-500">
                      14 pages • Residential Lease Agreement
                    </p>
                  </div>
                </div>
                <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[11px] font-medium text-emerald-700">
                  <CheckCircle2 className="h-3 w-3" />
                  Analyzed
                </span>
              </div>

              {/* Plain-language Summary Block */}
              <div className="mt-4 rounded-xl border border-blue-100 bg-blue-50/50 p-4">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-blue-800">
                  Plain-Language Summary
                </p>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-700">
                  12-month fixed lease at <strong>$2,450/month</strong> due on the 1st.
                  Auto-converts to month-to-month unless written notice is given{' '}
                  <strong>60 days before Dec 31, 2027</strong>.
                </p>
              </div>

              {/* Extracted Flags */}
              <div className="mt-4 space-y-2.5">
                <div className="flex items-start justify-between gap-3 rounded-lg border border-slate-200/80 bg-white p-3">
                  <div>
                    <p className="text-xs font-semibold text-navy-900">
                      Early Termination Fee
                    </p>
                    <p className="mt-0.5 text-[11px] text-slate-500">
                      45 days notice + 2 months rent ($4,900)
                    </p>
                  </div>
                  <span className="shrink-0 rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                    Needs Review
                  </span>
                </div>

                <div className="flex items-start justify-between gap-3 rounded-lg border border-slate-200/80 bg-white p-3">
                  <div>
                    <p className="text-xs font-semibold text-navy-900">
                      Addendum C Disclosure
                    </p>
                    <p className="mt-0.5 text-[11px] text-slate-500">
                      Referenced on page 13 but missing from upload
                    </p>
                  </div>
                  <span className="shrink-0 rounded-full border border-slate-300 bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700">
                    Missing Information
                  </span>
                </div>

                <div className="flex items-start justify-between gap-3 rounded-lg border border-slate-200/80 bg-white p-3">
                  <div>
                    <p className="text-xs font-semibold text-navy-900">
                      Confidentiality &amp; Privacy
                    </p>
                    <p className="mt-0.5 text-[11px] text-slate-500">
                      Data limited to property management operations
                    </p>
                  </div>
                  <span className="shrink-0 rounded-full border border-blue-200 bg-blue-50 px-2 py-0.5 text-[10px] font-semibold text-blue-800">
                    Important
                  </span>
                </div>
              </div>

              {/* Mini Source Bar */}
              <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 text-[11px] text-slate-500">
                <span className="inline-flex items-center gap-1.5">
                  <BookOpen className="h-3.5 w-3.5 text-purple-600" />
                  Every item cites exact page &amp; section
                </span>
                <span className="font-medium text-navy-700">Page 6 • §7.4</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section id="features" className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-blue-700">
            Capabilities
          </p>
          <h2 className="mt-2 text-3xl font-bold tracking-tight text-navy-900 sm:text-4xl">
            Built for clear, structured contract review
          </h2>
          <p className="mt-4 text-base text-slate-600">
            ClauseWise organizes key facts, deadlines, and clauses from your documents
            so you can read faster and ask sharper questions.
          </p>
        </div>

        <div className="mt-12 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map(({ icon: Icon, title, description }) => (
            <div key={title} className="card-hover p-6">
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-navy-50 text-navy-800 ring-1 ring-navy-100">
                <Icon className="h-5 w-5" />
              </div>
              <h3 className="mt-5 text-base font-semibold text-navy-900">{title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">
                {description}
              </p>
            </div>
          ))}
        </div>
      </section>

      {/* How It Works */}
      <section
        id="how-it-works"
        className="border-y border-slate-200/80 bg-white py-20"
      >
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-2xl text-center">
            <p className="text-xs font-semibold uppercase tracking-[0.14em] text-purple-700">
              Workflow
            </p>
            <h2 className="mt-2 text-3xl font-bold tracking-tight text-navy-900 sm:text-4xl">
              How It Works
            </h2>
            <p className="mt-4 text-base text-slate-600">
              Four straightforward steps from raw document to clear, source-backed
              insights.
            </p>
          </div>

          <div className="mt-14 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {STEPS.map(({ step, icon: Icon, title, description }) => (
              <div
                key={step}
                className="relative flex flex-col rounded-xl border border-slate-200/80 bg-slate-50/60 p-6"
              >
                <div className="flex items-center justify-between">
                  <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-navy-900 text-white">
                    <Icon className="h-5 w-5" />
                  </div>
                  <span className="text-xs font-bold tracking-wider text-slate-400">
                    STEP {step}
                  </span>
                </div>
                <h3 className="mt-5 text-base font-semibold text-navy-900">{title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">
                  {description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Security & Privacy + About */}
      <section id="about" className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
        <div className="grid gap-10 lg:grid-cols-12 lg:items-center">
          <div className="lg:col-span-5">
            <p className="text-xs font-semibold uppercase tracking-[0.14em] text-blue-700">
              Security &amp; Privacy
            </p>
            <h2 className="mt-2 text-3xl font-bold tracking-tight text-navy-900">
              Designed around transparency and short-lived retention
            </h2>
            <p className="mt-4 text-sm leading-relaxed text-slate-600 sm:text-base">
              Contracts contain sensitive personal and financial details. ClauseWise
              avoids indefinite application storage and is built so users always know
              where document data sits, how it is protected, and when it is scheduled
              for cleanup.
            </p>
            <Link
              to="/register"
              className="btn-primary mt-7 inline-flex"
            >
              <span>Create a Free Account</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:col-span-7">
            <div className="card p-5">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-50 text-blue-700">
                <Lock className="h-5 w-5" />
              </div>
              <h3 className="mt-4 text-sm font-semibold text-navy-900">
                Encrypted Transmission &amp; Storage
              </h3>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-600">
                Designed for TLS-encrypted transport and authenticated, user-scoped
                document access with JWT protection.
              </p>
            </div>

            <div className="card p-5">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-purple-50 text-purple-700">
                <Clock className="h-5 w-5" />
              </div>
              <h3 className="mt-4 text-sm font-semibold text-navy-900">
                24-Hour Scheduled Deletion
              </h3>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-600">
                Application-controlled document data is scheduled for removal 24 hours
                after upload, or earlier on manual deletion.
              </p>
            </div>

            <div className="card p-5 sm:col-span-2">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-slate-100 text-navy-800">
                <ShieldCheck className="h-5 w-5" />
              </div>
              <h3 className="mt-4 text-sm font-semibold text-navy-900">
                Clear AI Limitations &amp; Retention Notice
              </h3>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-600">
                Third-party AI processing and infrastructure backups may follow separate
                retention policies. ClauseWise explains document text using neutral
                review labels and never claims to determine legal validity or replace
                advice from a qualified attorney.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-200 bg-navy-900 text-slate-300">
        <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
          <div className="flex flex-col justify-between gap-8 md:flex-row md:items-start">
            <div className="max-w-sm">
              <BrandLogo dark />
              <p className="mt-4 text-xs leading-relaxed text-slate-400">
                An AI-powered contract and agreement explainer helping everyday readers
                and teams review complex terms with clarity and source citations.
              </p>
            </div>

            <div className="grid grid-cols-2 gap-8 text-xs sm:grid-cols-3">
              <div>
                <p className="font-semibold uppercase tracking-wider text-white">
                  Product
                </p>
                <ul className="mt-3 space-y-2 text-slate-400">
                  <li><a href="#features" className="hover:text-white">Features</a></li>
                  <li><a href="#how-it-works" className="hover:text-white">How It Works</a></li>
                  <li><Link to="/upload" className="hover:text-white">Upload Contract</Link></li>
                </ul>
              </div>
              <div>
                <p className="font-semibold uppercase tracking-wider text-white">
                  Account
                </p>
                <ul className="mt-3 space-y-2 text-slate-400">
                  <li><Link to="/login" className="hover:text-white">Login</Link></li>
                  <li><Link to="/register" className="hover:text-white">Register</Link></li>
                  <li><Link to="/dashboard" className="hover:text-white">Dashboard</Link></li>
                </ul>
              </div>
              <div>
                <p className="font-semibold uppercase tracking-wider text-white">
                  Trust
                </p>
                <ul className="mt-3 space-y-2 text-slate-400">
                  <li><Link to="/privacy" className="hover:text-white">Privacy &amp; Security</Link></li>
                  <li><a href="#about" className="hover:text-white">Data Retention</a></li>
                </ul>
              </div>
            </div>
          </div>

          <div className="mt-10 border-t border-navy-800 pt-6">
            <p className="text-[11px] leading-relaxed text-slate-400">
              <strong className="text-slate-300">Disclaimer:</strong> ClauseWise
              provides AI-assisted explanations of uploaded contract text for
              informational purposes only. It is not a law firm, does not provide legal
              advice, and does not determine the legal validity or enforceability of any
              agreement. Always consult a qualified attorney before making legal
              decisions.
            </p>
            <p className="mt-3 text-[11px] text-slate-500">
              © {new Date().getFullYear()} ClauseWise – AI Contract Explainer. All rights reserved.
            </p>
          </div>
        </div>
      </footer>
    </div>
  );
}
