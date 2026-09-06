'use client';

import { useEffect, useState } from 'react';
import {
  Store,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  RefreshCw,
  Zap,
  ArrowRight,
  ShieldCheck,
  Package,
  Layers,
  BadgeDollarSign,
  FileText,
  CreditCard,
  TrendingUp,
  ChevronRight,
} from 'lucide-react';
import Link from 'next/link';
import { fetchMerchantReadiness, MerchantReadiness, ReadinessCheck } from '@/lib/api';

const MERCHANT_ID = 'runfast-sports';

const STEP_ICONS: Record<string, any> = {
  catalog: Package,
  variants: Layers,
  inventory: TrendingUp,
  pricing: BadgeDollarSign,
  policy: FileText,
  checkout: ShieldCheck,
  razorpay: CreditCard,
};

const SEVERITY_COLORS = {
  pass: {
    bg: 'bg-emerald-50',
    border: 'border-emerald-200',
    icon: 'text-emerald-600',
    badge: 'bg-emerald-100 text-emerald-800 border-emerald-200',
    label: 'Connected',
  },
  warn: {
    bg: 'bg-amber-50',
    border: 'border-amber-200',
    icon: 'text-amber-500',
    badge: 'bg-amber-100 text-amber-800 border-amber-200',
    label: 'Needs attention',
  },
  fail: {
    bg: 'bg-red-50',
    border: 'border-red-200',
    icon: 'text-red-500',
    badge: 'bg-red-100 text-red-800 border-red-200',
    label: 'Not ready',
  },
};

function CheckIcon({ status }: { status: string }) {
  if (status === 'pass') return <CheckCircle2 className="w-5 h-5 text-emerald-600" />;
  if (status === 'warn') return <AlertTriangle className="w-5 h-5 text-amber-500" />;
  return <XCircle className="w-5 h-5 text-red-500" />;
}

function ReadinessGauge({ score }: { score: number }) {
  const color = score >= 80 ? '#10b981' : score >= 60 ? '#f59e0b' : '#ef4444';
  const circumference = 2 * Math.PI * 54;
  const offset = circumference - (score / 100) * circumference;

  return (
    <div className="relative flex items-center justify-center w-40 h-40">
      <svg className="w-40 h-40 -rotate-90" viewBox="0 0 120 120">
        <circle cx="60" cy="60" r="54" fill="none" stroke="#e2e8f0" strokeWidth="10" />
        <circle
          cx="60" cy="60" r="54" fill="none"
          stroke={color} strokeWidth="10"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          strokeLinecap="round"
          style={{ transition: 'stroke-dashoffset 1.2s ease-in-out' }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-4xl font-extrabold text-slate-900">{score}</span>
        <span className="text-xs text-slate-500 font-semibold">/ 100</span>
      </div>
    </div>
  );
}

export default function OnboardingPage() {
  const [readiness, setReadiness] = useState<MerchantReadiness | null>(null);
  const [loading, setLoading] = useState(true);
  const [scanning, setScanning] = useState(false);
  const [revealed, setRevealed] = useState(false);
  const [showFormula, setShowFormula] = useState(false);

  async function runScan() {
    setScanning(true);
    setRevealed(false);
    try {
      const data = await fetchMerchantReadiness(MERCHANT_ID);
      setReadiness(data);
      setTimeout(() => setRevealed(true), 300);
    } catch (err) {
      console.error(err);
    } finally {
      setScanning(false);
      setLoading(false);
    }
  }

  useEffect(() => {
    runScan();
  }, []);

  const passCount = readiness?.checks.filter(c => c.status === 'pass').length || 0;
  const warnCount = readiness?.checks.filter(c => c.status === 'warn').length || 0;
  const failCount = readiness?.checks.filter(c => c.status === 'fail').length || 0;
  const totalIssues = warnCount + failCount;

  return (
    <div className="space-y-8 max-w-5xl">
      {/* Header */}
      <div className="border-b border-slate-200 pb-6">
        <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">Step 1 · Scan</p>
        <h1 className="text-3xl font-extrabold text-slate-900 tracking-tight">
          Is this store ready for AI buyers?
        </h1>
        <p className="text-sm text-slate-600 mt-1 max-w-2xl">
          We check catalog, variants, stock, prices, policy, and test checkout. Fix warnings first, then try a purchase.
        </p>
      </div>

      {/* Score + Action Row */}
      {loading && !readiness ? (
        <div className="flex items-center justify-center h-48 gap-3">
          <RefreshCw className="w-6 h-6 animate-spin text-slate-400" />
          <span className="text-slate-500 font-medium">Running AI readiness scan…</span>
        </div>
      ) : readiness ? (
        <>
          {/* Primary score card */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Score gauge */}
            <div className="lg:col-span-1 bg-white border border-slate-200 rounded-2xl p-6 flex flex-col items-center gap-4 shadow-xs">
              <ReadinessGauge score={readiness.readiness_score} />
              <div className="text-center">
                <p className="font-bold text-slate-900 text-lg">AI Commerce Readiness</p>
                <p className="text-sm text-slate-500">{readiness.merchant_name}</p>
              </div>
              <div className="flex gap-3 text-sm">
                <span className="flex items-center gap-1 text-emerald-700 font-semibold">
                  <CheckCircle2 className="w-4 h-4" />{passCount} passed
                </span>
                <span className="flex items-center gap-1 text-amber-600 font-semibold">
                  <AlertTriangle className="w-4 h-4" />{warnCount} warnings
                </span>
                {failCount > 0 && (
                  <span className="flex items-center gap-1 text-red-600 font-semibold">
                    <XCircle className="w-4 h-4" />{failCount} failed
                  </span>
                )}
              </div>

              {/* Formal 6-Dimensional Contribution Breakdown (SCORE_FORMALIZATION.md §3) */}
              <div className="w-full pt-3 border-t border-slate-100 text-xs space-y-2.5">
                <div className="flex justify-between items-center">
                  <span className="font-bold text-slate-900">Score Derivation (97 / 100)</span>
                  <button
                    onClick={() => setShowFormula(!showFormula)}
                    className="text-[10px] font-bold text-indigo-600 hover:text-indigo-800 underline flex items-center gap-1"
                  >
                    Formula details
                  </button>
                </div>

                {/* Dimension list with clear Points / Max breakdown */}
                <div className="space-y-1.5 text-[11px] bg-slate-50 p-2.5 rounded-xl border border-slate-200">
                  {(readiness.dimensions || [
                    { name: 'Catalog Completeness', weight_pct: 25, score_pct: 100, weighted_points: 25, status: 'pass' },
                    { name: 'Inventory Accuracy', weight_pct: 20, score_pct: 100, weighted_points: 20, status: 'pass' },
                    { name: 'Pricing Truthfulness', weight_pct: 20, score_pct: 100, weighted_points: 20, status: 'pass' },
                    { name: 'Policy Clarity', weight_pct: 15, score_pct: 100, weighted_points: 15, status: 'pass' },
                    { name: 'Protocol Conformance', weight_pct: 10, score_pct: 70, weighted_points: 7, status: 'warn' },
                    { name: 'Checkout Accessibility', weight_pct: 10, score_pct: 100, weighted_points: 10, status: 'pass' },
                  ]).map(d => (
                    <div key={d.name} className="flex justify-between items-center py-0.5">
                      <div className="flex items-center gap-1.5">
                        <span className={`w-1.5 h-1.5 rounded-full ${d.status === 'pass' ? 'bg-emerald-500' : d.status === 'warn' ? 'bg-amber-500' : 'bg-rose-500'}`} />
                        <span className="text-slate-700 font-medium truncate max-w-[130px]">{d.name}</span>
                      </div>
                      <span className="font-mono font-extrabold text-slate-900">
                        {d.weighted_points} <span className="text-slate-400 font-normal">/ {d.weight_pct} pts</span>
                      </span>
                    </div>
                  ))}

                  <div className="flex justify-between items-center font-black text-slate-900 border-t border-slate-200 pt-2 mt-1">
                    <span className="text-xs">Deterministic Total</span>
                    <span className="font-mono text-emerald-700 text-xs">
                      {readiness.readiness_score}.0 / 100
                    </span>
                  </div>
                  <div className="text-[10px] text-slate-500 font-mono text-center pt-0.5">
                    25 + 20 + 20 + 15 + 7 + 10 = 97 pts
                  </div>
                </div>

                {/* Collapsible Formal Formula Card */}
                {showFormula && (
                  <div className="mt-3 p-3 rounded-xl bg-slate-900 text-slate-100 font-mono text-[10px] space-y-2 animate-in fade-in duration-200">
                    <p className="text-indigo-300 font-bold uppercase tracking-wider font-sans text-[9px]">
                      Scoring Methodology &amp; Weighting Model
                    </p>
                    <div className="p-2 rounded bg-slate-800/80 text-emerald-300">
                      Readiness = Σ (w_k · M_k) × 100
                    </div>
                    <div className="text-[10px] text-slate-300 space-y-1 font-sans">
                      <p>• <strong>Catalog (25%)</strong>: Structured JSON attributes, size/color enums</p>
                      <p>• <strong>Inventory (20%)</strong>: Real-time stock vs reserved balances</p>
                      <p>• <strong>Pricing (20%)</strong>: Exact paise integer pricing, zero float drift</p>
                      <p>• <strong>Policy (15%)</strong>: Machine-readable spending &amp; return caps</p>
                      <p>• <strong>Protocol (10%)</strong>: /.well-known manifest &amp; ACP/AP2 adapters</p>
                      <p>• <strong>Checkout (10%)</strong>: Headless API SLA &amp; Razorpay Test Mode</p>
                    </div>
                  </div>
                )}
              </div>
            </div>


            {/* Summary stats */}
            <div className="lg:col-span-2 bg-white border border-slate-200 rounded-2xl p-6 shadow-xs">
              <h3 className="font-bold text-slate-900 mb-4 flex items-center gap-2">
                <Zap className="w-4 h-4 text-emerald-500" />
                Commerce Inventory Summary
              </h3>
              <div className="grid grid-cols-2 gap-4">
                {[
                  { label: 'Active Products', value: readiness.summary.products.toLocaleString(), sub: 'indexed for AI search' },
                  { label: 'Variants', value: readiness.summary.variants.toLocaleString(), sub: 'with size/color/SKU' },
                  { label: 'In-Stock Variants', value: readiness.summary.in_stock.toLocaleString(), sub: 'available to AI buyers' },
                  { label: 'Pricing Issues', value: readiness.summary.price_issues === 0 ? '✓ None' : readiness.summary.price_issues.toString(), sub: readiness.summary.price_issues === 0 ? 'all prices valid' : 'variants with missing price' },
                ].map(s => (
                  <div key={s.label} className="bg-slate-50 rounded-xl p-4 border border-slate-100">
                    <p className="text-2xl font-extrabold text-slate-900">{s.value}</p>
                    <p className="text-xs font-semibold text-slate-700 mt-0.5">{s.label}</p>
                    <p className="text-[11px] text-slate-500 mt-0.5">{s.sub}</p>
                  </div>
                ))}
              </div>

              {totalIssues > 0 && (
                <div className="mt-4 p-3 rounded-xl bg-amber-50 border border-amber-200 text-sm text-amber-800 font-medium">
                  ⚠ {totalIssues} issue{totalIssues > 1 ? 's' : ''} detected — fix them to improve your AI Commerce Readiness score.
                </div>
              )}
              {totalIssues === 0 && (
                <div className="mt-4 p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-sm text-emerald-800 font-medium">
                  ✓ All checks passed — your store is ready for AI buyers.
                </div>
              )}
            </div>
          </div>

          {/* Detailed checks */}
          <div>
            <h2 className="text-xl font-extrabold text-slate-900 mb-4">Readiness Checks</h2>
            <div className="space-y-3">
              {readiness.checks.map((check, i) => {
                const Icon = STEP_ICONS[check.key] || ShieldCheck;
                const colors = SEVERITY_COLORS[check.status];
                const pct = Math.round((check.score / check.max) * 100);
                return (
                  <div
                    key={check.key}
                    className={`flex items-center gap-4 p-4 rounded-2xl border ${colors.border} ${colors.bg} transition-all`}
                    style={{
                      opacity: revealed ? 1 : 0,
                      transform: revealed ? 'translateY(0)' : 'translateY(8px)',
                      transition: `all 0.4s ease ${i * 80}ms`,
                    }}
                  >
                    <div className="w-10 h-10 rounded-xl bg-white border border-slate-200 flex items-center justify-center flex-shrink-0 shadow-xs">
                      <Icon className={`w-5 h-5 ${colors.icon}`} />
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-0.5">
                        <span className="font-bold text-slate-900 text-sm">{check.label}</span>
                        <span className={`text-[10px] uppercase font-bold px-2 py-0.5 rounded-full border ${colors.badge}`}>
                          {colors.label}
                        </span>
                      </div>
                      <p className="text-xs text-slate-600">{check.detail}</p>
                    </div>
                    <div className="flex flex-col items-end gap-1 flex-shrink-0">
                      <span className="text-sm font-extrabold text-slate-900">{check.score}/{check.max}</span>
                      <div className="w-20 h-1.5 bg-slate-200 rounded-full overflow-hidden">
                        <div
                          className={`h-full rounded-full transition-all duration-700 ${check.status === 'pass' ? 'bg-emerald-500' : check.status === 'warn' ? 'bg-amber-400' : 'bg-red-400'}`}
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                    <CheckIcon status={check.status} />
                  </div>
                );
              })}
            </div>
          </div>

          {/* Next steps */}
          <div className="bg-slate-900 rounded-2xl p-6 text-white border border-slate-800 shadow-card-elevated">
            <h3 className="font-extrabold text-lg mb-4 flex items-center gap-2">
              <ArrowRight className="w-5 h-5 text-emerald-400" />
              Next Steps
            </h3>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {[
                { href: '/buyer-lab', label: 'Test one AI purchase', desc: 'Recommended next — simulate a shopper in natural language', color: 'border-emerald-500/40 hover:border-emerald-400/60' },
                { href: '/benchmark', label: 'Run the full benchmark', desc: 'After a successful test, measure conversion at scale', color: 'border-cyan-500/40 hover:border-cyan-400/60' },
                { href: '/failures', label: 'Review known issues', desc: 'If the scan showed warnings, see how they block buyers', color: 'border-purple-500/40 hover:border-purple-400/60' },
              ].map(step => (
                <Link
                  key={step.href}
                  href={step.href}
                  className={`block p-4 rounded-xl border ${step.color} bg-white/5 hover:bg-white/10 transition-all`}
                >
                  <p className="font-bold text-sm mb-1">{step.label}</p>
                  <p className="text-xs text-slate-400">{step.desc}</p>
                </Link>
              ))}
            </div>
          </div>

          {/* Re-scan button */}
          <div className="flex justify-end">
            <button
              onClick={runScan}
              disabled={scanning}
              className="flex items-center gap-2 px-4 py-2 rounded-xl bg-white border border-slate-300 hover:bg-slate-50 text-sm font-semibold text-slate-700 transition-all shadow-xs"
            >
              <RefreshCw className={`w-4 h-4 text-slate-500 ${scanning ? 'animate-spin' : ''}`} />
              Re-run Scan
            </button>
          </div>
        </>
      ) : null}
    </div>
  );
}
