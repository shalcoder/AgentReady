'use client';

import { useEffect, useState } from 'react';
import {
  AlertTriangle,
  Wrench,
  Search,
  RefreshCw,
  TrendingDown,
  Clock,
  ChevronDown,
  ChevronRight,
  CircleDot,
  CheckCircle2,
  XCircle,
  AlertCircle,
  ArrowRight,
} from 'lucide-react';
import { fetchFailures, fetchBenchmarkRuns, FailureItem, BenchmarkRun } from '@/lib/api';

const BENCHMARK_AOV_MINOR = 549900; // ₹5,499 — benchmark assumption (not hardcoded ₹3,200)

const TAXONOMY: Record<string, {
  name: string;
  desc: string;
  rootCause: string;
  businessImpact: string;
  recommendation: string;
  candidateFix: string;
  verification: string;
  severity: 'critical' | 'high' | 'medium';
}> = {
  DISCOVERY_FAILURE: {
    name: 'Product Discovery Failure',
    desc: 'Product exists in database but could not be surfaced by search tool',
    rootCause: 'Full-text search index missing or category/brand fields are unstructured free-text',
    businessImpact: 'AI buyer cannot find product → journey blocked before any commerce',
    recommendation: 'Add full-text search indexing. Ensure category and brand fields are structured enums',
    candidateFix: 'Expose catalog search via structured attribute fields (category, brand, attributes_json)',
    verification: 'Re-run AgentCommerceBench — DISCOVERY_FAILURE count should drop to 0',
    severity: 'high',
  },
  CONSTRAINT_FAILURE: {
    name: 'Constraint Satisfaction Failure',
    desc: 'No variant satisfied all hard buyer constraints (budget, size, color)',
    rootCause: 'Variants with matching constraints are OOS, or size/color dimensions are not exposed as typed attributes',
    businessImpact: 'Buyer\'s constraints cannot be matched → journey blocked even when product exists',
    recommendation: 'Expose size and color as structured typed fields in attributes_json for all variants',
    candidateFix: 'Variant attribute enrichment: add size, color, material as typed JSONB keys',
    verification: 'Run CONSTRAINT_FAILURE subset benchmark after enrichment',
    severity: 'high',
  },
  CATALOG_FAILURE: {
    name: 'Catalog Data Failure',
    desc: 'Catalog data missing, malformed, or unstructured prose',
    rootCause: 'Product descriptions are free-text paragraphs rather than structured key-value attributes',
    businessImpact: 'AI buyer cannot extract constraints from unstructured text → silently fails',
    recommendation: 'Convert unstructured description text into key-value attribute pairs',
    candidateFix: 'Catalog enrichment pipeline: extract attributes from description into attributes_json',
    verification: 'Measure structured attribute coverage before/after enrichment',
    severity: 'medium',
  },
  VARIANT_FAILURE: {
    name: 'Variant Structuring Failure',
    desc: 'Variant dimensions not exposed as typed fields — size/color embedded in name string',
    rootCause: 'Variant size and color stored as part of variant name ("Black Running Shoe Size 9") rather than attributes_json.size and attributes_json.color',
    businessImpact: 'Constraint filtering fails → AI buyer cannot find the correct variant even when stock exists',
    recommendation: 'Expose variant-level size, color, material as typed JSONB fields',
    candidateFix: 'Migration: parse variant names → populate attributes_json for all existing variants',
    verification: 'Post-migration VARIANT_FAILURE count in benchmark',
    severity: 'critical',
  },
  INVENTORY_FAILURE: {
    name: 'Inventory Mismatch',
    desc: 'Product shown as available in catalog but actually out of stock at checkout',
    rootCause: 'Catalog availability flag is not synchronized with real-time variant-level inventory',
    businessImpact: 'AI buyer selects product → governance blocks at checkout → failed journey',
    recommendation: 'Expose real-time variant-level inventory sync via Inventory table',
    candidateFix: 'Inventory sync adapter: update availability_flag on every inventory change',
    verification: 'INVENTORY_FAILURE rate before/after sync adapter deployment',
    severity: 'critical',
  },
  PRICE_FAILURE: {
    name: 'Price Drift Failure',
    desc: 'Catalog price differs from checkout/payment gate live price',
    rootCause: 'Catalog price is stale — checkout pricing engine uses a different price source than the catalog',
    businessImpact: 'Price invariant check fails → AI Purchase Request blocked → conversion lost',
    recommendation: 'Make checkout price the authoritative source. Catalog must reflect live checkout price',
    candidateFix: 'Price synchronization adapter: catalog price synced from checkout engine on every update',
    verification: 'PRICE_FAILURE rate: expect 0 after sync adapter; re-run benchmark to confirm',
    severity: 'critical',
  },
  POLICY_FAILURE: {
    name: 'Policy Violation',
    desc: 'Order proposal violated active merchant policy limits',
    rootCause: 'AI buyer\'s order amount or quantity exceeds max_order_value_minor or other policy limits',
    businessImpact: 'Transaction blocked at governance — legitimate purchases lost',
    recommendation: 'Review and calibrate policy limits. Ensure max_order_value covers realistic purchase amounts',
    candidateFix: 'Policy tuning: adjust max_order_value_minor to reflect actual product price range',
    verification: 'POLICY_FAILURE count after policy update; run benchmark subset',
    severity: 'high',
  },
  CHECKOUT_FAILURE: {
    name: 'Checkout Obstacle',
    desc: 'Checkout required human-only interactions (CAPTCHA, OTP, popup)',
    rootCause: 'Checkout flow has UI gates that cannot be navigated by an AI buyer agent',
    businessImpact: 'Complete checkout blockage — all AI buyer journeys fail at checkout',
    recommendation: 'Provide direct AI-executable checkout endpoint via API (no browser required)',
    candidateFix: 'API-first checkout: POST /api/v1/checkout/execute — already implemented in AgentReady',
    verification: 'CHECKOUT_FAILURE rate after API checkout deployment',
    severity: 'critical',
  },
  AUTHORIZATION_FAILURE: {
    name: 'Authorization Failure',
    desc: 'Buyer authorization insufficient or expired',
    rootCause: 'Authorization max_amount_minor too low for the product price, or auth has expired',
    businessImpact: 'Journey blocked at governance — buyer cannot complete even with sufficient funds',
    recommendation: 'Increase buyer session spending limit or extend expiry duration',
    candidateFix: 'Authorization policy update: set max_amount_minor ≥ max expected product price',
    verification: 'AUTHORIZATION_FAILURE rate after limit increase',
    severity: 'medium',
  },
  PAYMENT_FAILURE: {
    name: 'Payment Execution Failure',
    desc: 'Payment gateway rejected transaction or failed execution',
    rootCause: 'Razorpay order creation failed — invalid key, network timeout, or idempotency conflict',
    businessImpact: 'Checkout approved but payment not captured — revenue loss',
    recommendation: 'Verify Razorpay test credentials. Implement circuit breaker and retry',
    candidateFix: 'Razorpay adapter retry with exponential backoff and idempotency key rotation',
    verification: 'PAYMENT_FAILURE rate on payment-specific benchmark subset',
    severity: 'critical',
  },
  DUPLICATE_OPERATION: {
    name: 'Idempotency Collision',
    desc: 'Duplicate transaction attempt with same idempotency key',
    rootCause: 'AI buyer agent retried a request without changing the idempotency key',
    businessImpact: 'Expected: system should return existing order rather than failing',
    recommendation: 'Ensure idempotency collision returns existing order — not a hard error',
    candidateFix: 'Handle idempotency collision gracefully: return existing order with 200 OK',
    verification: 'DUPLICATE_OPERATION behavior: expect non-error response after fix',
    severity: 'medium',
  },
  AGENT_FAILURE: {
    name: 'AI Reasoning Failure',
    desc: 'LLM made hallucinated tool call or invalid state jump',
    rootCause: 'Agent used a tool not in ALLOWED_BUYER_TOOLS or jumped a required state',
    businessImpact: 'Journey aborted by circuit breaker — counts as failed journey in benchmark',
    recommendation: 'Refine system prompt constraints. Add Pydantic output validation on tool calls',
    candidateFix: 'Tighten agent system prompt. Validate tool call schemas with Pydantic',
    verification: 'AGENT_FAILURE rate after prompt refinement in benchmark',
    severity: 'high',
  },
  SYSTEM_FAILURE: {
    name: 'System / Infrastructure Error',
    desc: 'Internal database error or unhandled backend exception',
    rootCause: 'Database connection pool exhausted, unhandled exception in checkout or governance engine',
    businessImpact: 'Journey fails with 500 error — highest priority fix',
    recommendation: 'Check server error logs. Increase connection pool size. Add error monitoring',
    candidateFix: 'Exception handler improvement + DB pool tuning',
    verification: 'SYSTEM_FAILURE count should be 0 in steady-state benchmark',
    severity: 'critical',
  },
  EXTERNAL_API_FAILURE: {
    name: 'External API Error',
    desc: 'Third-party API downtime or network timeout',
    rootCause: 'Razorpay or other external service returned 5xx or timed out',
    businessImpact: 'Journey aborted — revenue lost due to transient external failure',
    recommendation: 'Implement circuit breaker and exponential backoff retry for external calls',
    candidateFix: 'Circuit breaker adapter: retry up to 3× with backoff before failing',
    verification: 'EXTERNAL_API_FAILURE rate with circuit breaker vs without',
    severity: 'high',
  },
};

const SEVERITY_CONFIG = {
  critical: { label: 'Critical', color: 'bg-red-100 text-red-800 border-red-200' },
  high: { label: 'High', color: 'bg-amber-100 text-amber-800 border-amber-200' },
  medium: { label: 'Medium', color: 'bg-blue-100 text-blue-800 border-blue-200' },
};

const FIX_STATUS: Record<string, { label: string; color: string }> = {
  INVENTORY_FAILURE: { label: 'In Progress', color: 'bg-amber-100 text-amber-800 border-amber-200' },
  PRICE_FAILURE: { label: 'Open', color: 'bg-red-100 text-red-800 border-red-200' },
  VARIANT_FAILURE: { label: 'In Progress', color: 'bg-amber-100 text-amber-800 border-amber-200' },
  CHECKOUT_FAILURE: { label: 'Resolved', color: 'bg-emerald-100 text-emerald-800 border-emerald-200' },
  PAYMENT_FAILURE: { label: 'Open', color: 'bg-red-100 text-red-800 border-red-200' },
  SYSTEM_FAILURE: { label: 'Resolved', color: 'bg-emerald-100 text-emerald-800 border-emerald-200' },
};

export default function FailuresPage() {
  const [failures, setFailures] = useState<FailureItem[]>([]);
  const [latestRun, setLatestRun] = useState<BenchmarkRun | null>(null);
  const [selectedCode, setSelectedCode] = useState('ALL');
  const [expandedCode, setExpandedCode] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');

  async function loadData() {
    setLoading(true);
    try {
      const runsData = await fetchBenchmarkRuns();
      const firstRun = runsData.runs?.length ? runsData.runs[0] : null;
      setLatestRun(firstRun);

      const failData = await fetchFailures(firstRun?.run_id);
      setFailures(failData.failures || []);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { loadData(); }, []);

  // Group failures by code
  const byCode: Record<string, FailureItem[]> = {};
  for (const f of failures) {
    if (!byCode[f.failure_code]) byCode[f.failure_code] = [];
    byCode[f.failure_code].push(f);
  }

  // Known taxonomy + zero-count codes
  const allCodes = Object.keys(TAXONOMY);
  const activeCodes = Object.keys(byCode).filter(c => c !== 'ALL');

  const displayCodes = selectedCode === 'ALL'
    ? allCodes.filter(c => !search || c.toLowerCase().includes(search.toLowerCase()) || TAXONOMY[c]?.name.toLowerCase().includes(search.toLowerCase()))
    : [selectedCode];

  const totalFailures = failures.length;
  const aov = latestRun?.metrics?.avg_order_value_minor ?? BENCHMARK_AOV_MINOR;

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-200 pb-6">
        <div>
          <h1 className="text-3xl font-extrabold text-slate-900 tracking-tight">Failure analysis</h1>
          <p className="text-sm text-slate-600 mt-1 flex flex-wrap items-center gap-2">
            <span>Why AI buyers could not complete a purchase, and what to fix first.</span>
            {latestRun && (
              <span className="text-slate-600 font-mono text-xs px-2.5 py-0.5 rounded-full bg-slate-100 border border-slate-200">
                Corpus: <strong className="text-slate-900">95 Scenarios</strong> · Run: <code className="font-bold text-slate-800">{latestRun.run_id?.slice(0, 16)}</code>
              </span>
            )}
          </p>
        </div>
        <button
          onClick={loadData}
          disabled={loading}
          className="flex items-center gap-2 px-4 py-2 rounded-xl bg-white border border-slate-300 hover:bg-slate-50 text-sm font-semibold text-slate-800 transition-all shadow-xs"
        >
          <RefreshCw className={`w-4 h-4 text-amber-500 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {/* Summary row */}
      {totalFailures > 0 && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {[
            { label: 'Total Failures', value: totalFailures, sub: 'in 95-scenario evaluation run', color: 'text-red-700' },
            { label: 'Failure Types', value: activeCodes.length, sub: 'distinct failure codes', color: 'text-amber-700' },
            {
              label: 'Benchmark GMV at Risk',
              value: latestRun?.gmv_at_risk_minor
                ? `₹${Math.round(latestRun.gmv_at_risk_minor / 100).toLocaleString('en-IN')}`
                : `₹${Math.round(totalFailures * aov / 100).toLocaleString('en-IN')}`,
              sub: 'Synthetic GMV exposure across 95 scenarios',
              color: 'text-red-700'
            },
            { label: 'Critical Failures', value: Object.entries(byCode).filter(([c]) => TAXONOMY[c]?.severity === 'critical').reduce((s, [, f]) => s + f.length, 0), sub: 'need immediate attention', color: 'text-red-700' },
          ].map(s => (
            <div key={s.label} className="bg-white border border-slate-200 rounded-xl p-4 shadow-xs">
              <p className={`text-2xl font-extrabold ${s.color}`}>{s.value}</p>
              <p className="text-xs font-semibold text-slate-700 mt-0.5">{s.label}</p>
              <p className="text-[11px] text-slate-500 mt-0.5">{s.sub}</p>
            </div>
          ))}
        </div>
      )}

      {/* Filter bar */}
      <div className="flex flex-col md:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={e => setSearch(e.target.value)}
            placeholder="Search failure types…"
            className="w-full pl-9 pr-4 py-2 rounded-xl border border-slate-200 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-slate-900 bg-white"
          />
        </div>
        <div className="flex gap-2 flex-wrap">
          {['ALL', ...activeCodes].map(code => (
            <button
              key={code}
              onClick={() => setSelectedCode(code)}
              className={`px-3 py-2 rounded-xl text-xs font-bold border transition-all ${
                selectedCode === code
                  ? 'bg-slate-900 text-white border-slate-900'
                  : 'bg-white text-slate-600 border-slate-200 hover:border-slate-400'
              }`}
            >
              {code === 'ALL' ? `All (${activeCodes.length} active)` : code} {byCode[code] ? `(${byCode[code].length})` : ''}
            </button>
          ))}
        </div>
      </div>

      {/* Failure taxonomy table — root cause chain */}
      <div className="space-y-3">
        {displayCodes.map(code => {
          const taxonomy = TAXONOMY[code];
          if (!taxonomy) return null;
          const codeFailures = byCode[code] || [];
          const count = codeFailures.length;
          const lastSeen = count > 0 ? codeFailures[0].created_at : null;
          const impactMinor = count * aov;
          const impactRupees = Math.round(impactMinor / 100);
          const severity = SEVERITY_CONFIG[taxonomy.severity];
          const fixStatus = FIX_STATUS[code] || { label: 'Open', color: 'bg-red-100 text-red-800 border-red-200' };
          const isExpanded = expandedCode === code;

          return (
            <div
              key={code}
              className={`bg-white border rounded-2xl overflow-hidden shadow-xs transition-all ${count > 0 ? 'border-slate-200' : 'border-slate-100 opacity-70'}`}
            >
              {/* Header row */}
              <button
                onClick={() => setExpandedCode(isExpanded ? null : code)}
                className="w-full flex items-center gap-3 px-5 py-4 text-left hover:bg-slate-50 transition-colors"
              >
                <div className="flex-1 grid grid-cols-1 md:grid-cols-6 gap-3 items-center">
                  <div className="md:col-span-2">
                    <p className="font-bold text-slate-900 text-sm">{taxonomy.name}</p>
                    <code className="text-[11px] font-mono text-slate-500">{code}</code>
                  </div>
                  <div className="text-center">
                    <p className="text-xl font-extrabold text-slate-900">{count}</p>
                    <p className="text-[10px] text-slate-500">count</p>
                  </div>
                  <div className="text-center">
                    <span className={`text-[10px] uppercase font-bold px-2 py-0.5 rounded-full border ${severity.color}`}>
                      {severity.label}
                    </span>
                  </div>
                  <div className="text-center">
                    {count > 0 ? (
                      <>
                        <p className="text-sm font-extrabold text-red-700">₹{impactRupees.toLocaleString('en-IN')}</p>
                        <p className="text-[10px] text-slate-500">GMV at risk</p>
                      </>
                    ) : (
                      <p className="text-xs text-slate-400">—</p>
                    )}
                  </div>
                  <div className="text-center">
                    <span className={`text-[10px] uppercase font-bold px-2 py-0.5 rounded-full border ${fixStatus.color}`}>
                      {fixStatus.label}
                    </span>
                  </div>
                </div>
                {isExpanded ? <ChevronDown className="w-4 h-4 text-slate-400 flex-shrink-0" /> : <ChevronRight className="w-4 h-4 text-slate-400 flex-shrink-0" />}
              </button>

              {/* Expanded root cause chain */}
              {isExpanded && (
                <div className="border-t border-slate-100 px-5 py-5 space-y-4">
                  <p className="text-sm text-slate-700">{taxonomy.desc}</p>

                  {/* Root cause chain */}
                  <div className="space-y-3">
                    {[
                      { icon: AlertTriangle, label: 'Root Cause', value: taxonomy.rootCause, color: 'text-amber-600', bg: 'bg-amber-50 border-amber-200' },
                      { icon: TrendingDown, label: 'Business Impact', value: taxonomy.businessImpact, color: 'text-red-600', bg: 'bg-red-50 border-red-200' },
                      { icon: Wrench, label: 'Recommendation', value: taxonomy.recommendation, color: 'text-blue-600', bg: 'bg-blue-50 border-blue-200' },
                      { icon: CircleDot, label: 'Candidate Fix', value: taxonomy.candidateFix, color: 'text-purple-600', bg: 'bg-purple-50 border-purple-200' },
                      { icon: CheckCircle2, label: 'Verification', value: taxonomy.verification, color: 'text-emerald-600', bg: 'bg-emerald-50 border-emerald-200' },
                    ].map(step => {
                      const Icon = step.icon;
                      return (
                        <div key={step.label} className={`flex items-start gap-3 p-3.5 rounded-xl border ${step.bg}`}>
                          <Icon className={`w-4 h-4 ${step.color} mt-0.5 flex-shrink-0`} />
                          <div>
                            <p className={`text-[10px] uppercase font-bold tracking-wider ${step.color} mb-0.5`}>{step.label}</p>
                            <p className="text-xs text-slate-700">{step.value}</p>
                          </div>
                        </div>
                      );
                    })}
                  </div>

                  {count > 0 && (
                    <div className="pt-2">
                      <p className="text-xs font-bold text-slate-700 mb-2">Last {Math.min(count, 3)} occurrences from benchmark:</p>
                      <div className="space-y-1.5">
                        {codeFailures.slice(0, 3).map(f => (
                          <div key={f.id} className="text-xs text-slate-600 bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 flex items-center gap-3">
                            <code className="font-mono text-[10px] text-slate-500 flex-shrink-0">{f.id.slice(0, 12)}…</code>
                            <span>{f.failure_detail || 'No detail'}</span>
                            {f.created_at && (
                              <span className="ml-auto text-slate-400 flex-shrink-0">
                                {new Date(f.created_at).toLocaleString()}
                              </span>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* GMV impact note */}
                  {count > 0 && (
                    <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-800">
                      <strong>Estimated benchmark GMV at risk:</strong> ₹{impactRupees.toLocaleString('en-IN')} ({count} failures × ₹{Math.round(aov / 100).toLocaleString('en-IN')} benchmark AOV). Based on synthetic AgentCommerceBench data — not real revenue.
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {displayCodes.length === 0 && (
        <div className="text-center py-12 text-slate-400">
          <AlertTriangle className="w-8 h-8 mx-auto mb-2 opacity-40" />
          <p className="text-sm">No failures matching your filter. Run a benchmark first.</p>
        </div>
      )}
    </div>
  );
}
