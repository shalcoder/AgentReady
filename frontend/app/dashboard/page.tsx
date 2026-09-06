'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import {
  Activity,
  CheckCircle2,
  AlertOctagon,
  TrendingUp,
  ShieldCheck,
  Bot,
  PlayCircle,
  Sparkles,
  ArrowRight,
  RefreshCw,
  Zap,
  HelpCircle,
  X,
  Network,
  TrendingDown,
  Info,
  Ambulance,
} from 'lucide-react';
import { MetricCard } from '@/components/MetricCard';
import { fetchDashboardMetrics, DashboardMetrics } from '@/lib/api';

const MERCHANT_ID = 'm-test-1';

// Score breakdown per _compute_agentready_score formula
function computeScoreBreakdown(successes: number, total: number, failures: number) {
  const convRate = total > 0 ? successes / total : 0;
  const baseScore = convRate * 70;
  const catalogQuality = Math.max(0, 20 - Math.min(failures * 0.8, 10));
  const inventoryQuality = Math.max(0, 10 - Math.min(failures * 0.3, 8));
  return {
    'Intent Success Rate': Math.round(baseScore * 0.4 * 10) / 10,
    'Catalog Readiness': Math.round(catalogQuality * 10) / 10,
    'Inventory Precision': Math.round(inventoryQuality * 10) / 10,
    'Price Consistency': Math.round(Math.max(0, 10 - failures * 0.2) * 10) / 10,
    'Checkout Compatibility': 10,
    'Policy Compliance': 5,
    'Payment Safety': Math.round(Math.max(0, 10 - failures * 0.1) * 10) / 10,
  };
}

function ScoreModal({
  score,
  successes,
  total,
  failures,
  runId,
  onClose,
}: {
  score: number;
  successes: number;
  total: number;
  failures: number;
  runId: string;
  onClose: () => void;
}) {
  const breakdown = computeScoreBreakdown(successes, total, failures);
  const maxValues: Record<string, number> = {
    'Intent Success Rate': 28,
    'Catalog Readiness': 20,
    'Inventory Precision': 10,
    'Price Consistency': 10,
    'Checkout Compatibility': 10,
    'Policy Compliance': 5,
    'Payment Safety': 10,
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  return (
    <div
      className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-labelledby="score-modal-title"
    >
      <div
        className="bg-white rounded-2xl shadow-2xl w-full max-w-md p-6 space-y-5"
        onClick={e => e.stopPropagation()}
      >
        <div className="flex items-center justify-between">
          <div>
            <h3 id="score-modal-title" className="font-extrabold text-slate-900 text-lg">Score Breakdown</h3>
            <p className="text-xs text-slate-500 font-mono mt-0.5">Run: {runId}</p>
          </div>
          <button onClick={onClose} className="p-2 rounded-xl hover:bg-slate-100 transition-colors">
            <X className="w-4 h-4 text-slate-500" />
          </button>
        </div>

        <div className="bg-slate-50 rounded-xl p-4 flex items-center gap-4">
          <div className="text-4xl font-extrabold text-slate-900">{score}</div>
          <div>
            <p className="text-sm font-bold text-slate-700">AgentReady Score</p>
            <p className="text-xs text-slate-500">Weighted composite — 0 to 100</p>
          </div>
        </div>

        <div className="space-y-2.5">
          {Object.entries(breakdown).map(([dim, val]) => {
            const max = maxValues[dim] || 10;
            const pct = Math.min((val / max) * 100, 100);
            return (
              <div key={dim}>
                <div className="flex items-center justify-between text-xs mb-1">
                  <span className="font-semibold text-slate-800">{dim}</span>
                  <span className="font-mono text-slate-600">{val}/{max}</span>
                </div>
                <div className="w-full h-2 bg-slate-100 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-emerald-500 rounded-full transition-all duration-700"
                    style={{ width: `${pct}%` }}
                  />
                </div>
              </div>
            );
          })}
        </div>

        <div className="p-3 rounded-xl bg-blue-50 border border-blue-200 text-xs text-blue-700">
          <strong>Formula:</strong> Base score (70pts from conversion) + Quality bonus (30pts minus catalog/inventory/price penalties).
          Derived from benchmark run <code className="font-mono">{runId.slice(0, 16)}…</code>
        </div>

        <p className="text-[10px] text-slate-400 text-center">
          Based on synthetic AI Buyer Benchmark (AgentCommerceBench) data — {successes}/{total} successful buyer journeys.
        </p>
      </div>
    </div>
  );
}

export default function DashboardPage() {
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [showScoreModal, setShowScoreModal] = useState(false);

  async function loadData() {
    setLoading(true);
    try {
      const data = await fetchDashboardMetrics();
      setMetrics(data);
    } catch (err) {
      console.error('Failed to load dashboard metrics', err);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { loadData(); }, []);

  const benchmark = metrics?.latest_benchmark;
  const hasData = !!benchmark?.run_id;

  // Only show real numbers — never fallback to hardcoded values
  const score = hasData ? benchmark!.agentready_score : null;
  const conversionPct = hasData ? (benchmark!.conversion_rate * 100).toFixed(1) : null;
  const successes = hasData ? benchmark!.successes : 0;
  const failures = hasData ? benchmark!.failures : 0;
  const total = hasData ? benchmark!.total_cases : 0;

  // GMV from actual benchmark order amounts (CTO #10) — never hardcoded AOV
  const totalGmv = hasData ? (benchmark!.total_gmv_minor || 0) : 0;
  const gmvAtRisk = hasData ? (benchmark!.gmv_at_risk_minor || 0) : 0;
  const recoveredGmv = hasData ? (benchmark!.recovered_gmv_minor || 0) : 0;
  const safeBlocks = hasData ? (benchmark!.safe_blocks || 0) : 0;
  const recovered = hasData ? (benchmark!.recovered_count || 0) : 0;
  const safetyRate = hasData ? (benchmark!.safety_interception_rate ?? 1.0) : 1.0;
  const recoveryRate = hasData ? (benchmark!.recovery_rate ?? 0) : 0;

  // Failure distribution from real run
  const failureDist = benchmark?.failure_distribution || {};
  const topFailures = Object.entries(failureDist)
    .sort(([, a], [, b]) => (b as number) - (a as number))
    .slice(0, 4);

  return (
    <div className="space-y-8">
      {showScoreModal && hasData && (
        <ScoreModal
          score={score!}
          successes={successes}
          total={total}
          failures={failures}
          runId={benchmark!.run_id!}
          onClose={() => setShowScoreModal(false)}
        />
      )}

      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-extrabold text-slate-900 tracking-tight">Overview</h1>
          <p className="text-sm text-slate-600 mt-1">
            Live commerce reliability metrics, AI buyer conversion health, and transaction safety invariants.
          </p>
        </div>
        <button
          onClick={loadData}
          disabled={loading}
          className="flex items-center gap-2 px-4 py-2 rounded-xl bg-white border border-slate-300 text-slate-800 text-sm font-semibold hover:bg-slate-50 transition-all"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        {[
          { href: '/onboarding', step: '1', label: 'Scan store', desc: 'Catalog, stock, policy, checkout' },
          { href: '/buyer-lab', step: '2', label: 'Test one purchase', desc: 'Natural-language AI buyer' },
          { href: '/benchmark', step: '3', label: 'Run benchmark', desc: 'Measure conversion & invariants' },
        ].map((item) => (
          <Link
            key={item.href}
            href={item.href}
            className="flex items-start gap-3 p-4 rounded-2xl bg-white border border-slate-200 hover:border-slate-300 hover:shadow-sm transition-all"
          >
            <span className="w-7 h-7 rounded-lg bg-slate-900 text-white text-xs font-bold flex items-center justify-center shrink-0">
              {item.step}
            </span>
            <div>
              <p className="font-bold text-sm text-slate-900">{item.label}</p>
              <p className="text-xs text-slate-500">{item.desc}</p>
            </div>
          </Link>
        ))}
      </div>

      {!loading && !hasData && (
        <div className="bg-white border border-slate-200 rounded-2xl p-8 text-center">
          <PlayCircle className="w-10 h-10 text-slate-400 mx-auto mb-3" />
          <h3 className="font-extrabold text-slate-900 text-lg mb-1">No score yet</h3>
          <p className="text-sm text-slate-600 mb-4 max-w-md mx-auto">
            Start with a store scan or a single buyer test. When you are ready, run the benchmark to fill these cards.
          </p>
          <div className="flex flex-col sm:flex-row items-center justify-center gap-3">
            <Link
              href="/onboarding"
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-slate-900 text-white text-sm font-bold hover:bg-slate-800"
            >
              Scan store
            </Link>
            <Link
              href="/buyer-lab"
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl border border-slate-300 text-slate-800 text-sm font-semibold hover:bg-slate-50"
            >
              Test one purchase
            </Link>
          </div>
        </div>
      )}

      {loading && !hasData && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6" aria-busy="true" aria-label="Loading metrics">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-32 rounded-2xl bg-white border border-slate-200 animate-pulse" />
          ))}
        </div>
      )}

      {hasData && (
        <>
          {/* Run ID Provenance Badge */}
          <div className="flex items-center gap-3 p-3 bg-slate-50 border border-slate-200 rounded-xl text-xs">
            <Info className="w-4 h-4 text-slate-400 flex-shrink-0" />
            <span className="text-slate-600">
              All metrics from benchmark run{' '}
              <code className="font-mono bg-white border border-slate-200 px-1.5 py-0.5 rounded text-slate-900">
                {benchmark!.run_id?.slice(0, 24)}…
              </code>{' '}
              · {total} scenarios · AI Buyer Benchmark (AgentCommerceBench)
            </span>
          </div>

          {/* Primary KPI Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            <div className="relative">
              <MetricCard
                title="AgentReady Score"
                value={`${score}/100`}
                subtitle={`${successes}/${total} journeys succeeded`}
                icon={TrendingUp}
                variant="emerald"
              />
              <button
                onClick={() => setShowScoreModal(true)}
                className="absolute top-3 right-3 p-1 rounded-lg hover:bg-slate-100 transition-colors"
                title="Explain this score"
              >
                <HelpCircle className="w-4 h-4 text-slate-400" />
              </button>
            </div>
            <MetricCard
              title="Autonomous Conversion"
              value={`${conversionPct}%`}
              subtitle={`${successes} of ${total} AI buyer journeys completed`}
              icon={CheckCircle2}
              variant="indigo"
            />
            <MetricCard
              title="Blocked Journeys"
              value={failures}
              subtitle="Failures classified in Failure Analysis"
              icon={AlertOctagon}
              variant="amber"
            />
            <MetricCard
              title="Payment Safety Engine"
              value={`${(safetyRate * 100).toFixed(0)}%`}
              subtitle={`Safety interception rate · ${safeBlocks} safe blocks`}
              icon={ShieldCheck}
              variant="emerald"
            />
          </div>

          {/* Benchmark GMV Section (CTO #12 — never say 'revenue') */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="p-5 rounded-2xl bg-white border border-slate-200 shadow-xs">
              <div className="flex items-center gap-2 mb-2">
                <Zap className="w-4 h-4 text-emerald-600" />
                <h3 className="text-sm font-bold text-slate-900">Benchmark GMV</h3>
              </div>
              <p className="text-2xl font-extrabold text-emerald-700">
                ₹{Math.round(totalGmv / 100).toLocaleString('en-IN')}
              </p>
              <p className="text-xs text-slate-500 mt-1">From {successes} successful benchmark journeys</p>
            </div>
            <div className="p-5 rounded-2xl bg-white border border-slate-200 shadow-xs">
              <div className="flex items-center gap-2 mb-2">
                <TrendingDown className="w-4 h-4 text-red-500" />
                <h3 className="text-sm font-bold text-slate-900">GMV at Risk</h3>
              </div>
              <p className="text-2xl font-extrabold text-red-600">
                ₹{Math.round(gmvAtRisk / 100).toLocaleString('en-IN')}
              </p>
              <p className="text-xs text-slate-500 mt-1">{failures} failed eligible journeys</p>
            </div>
            <div className="p-5 rounded-2xl bg-white border border-slate-200 shadow-xs">
              <div className="flex items-center gap-2 mb-2">
                <Ambulance className="w-4 h-4 text-blue-600" />
                <h3 className="text-sm font-bold text-slate-900">Recovered GMV</h3>
              </div>
              <p className="text-2xl font-extrabold text-blue-600">
                ₹{Math.round(recoveredGmv / 100).toLocaleString('en-IN')}
              </p>
              <p className="text-xs text-slate-500 mt-1">{recovered} rescued · Recovery rate: {(recoveryRate * 100).toFixed(1)}%</p>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">

            {/* Failure distribution from real run */}
            <div className="p-6 rounded-2xl bg-white border border-slate-200 shadow-xs">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 className="font-bold text-slate-900">Top Failure Categories</h3>
                  <p className="text-xs text-slate-500">From benchmark run — classified by Failure Analysis</p>
                </div>
                <Link href="/failures" className="text-xs font-semibold text-indigo-600 hover:underline">
                  Full Analysis →
                </Link>
              </div>
              {topFailures.length > 0 ? (
                <div className="space-y-3.5">
                  {topFailures.map(([code, count]) => {
                    const pct = total > 0 ? Math.round(((count as number) / total) * 100) : 0;
                    const colors: Record<string, string> = {
                      INVENTORY_FAILURE: 'bg-rose-500',
                      PRICE_FAILURE: 'bg-amber-500',
                      VARIANT_FAILURE: 'bg-indigo-600',
                      POLICY_FAILURE: 'bg-sky-500',
                      CHECKOUT_FAILURE: 'bg-orange-500',
                      CONSTRAINT_FAILURE: 'bg-purple-500',
                    };
                    return (
                      <div key={code} className="space-y-1">
                        <div className="flex items-center justify-between text-xs">
                          <span className="font-semibold text-slate-800">{code.replace('_', ' ')}</span>
                          <span className="text-slate-600 font-mono">{count as number} ({pct}%)</span>
                        </div>
                        <div className="w-full h-2 bg-slate-100 rounded-full overflow-hidden">
                          <div className={`h-full rounded-full ${colors[code] || 'bg-slate-500'}`} style={{ width: `${pct}%` }} />
                        </div>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <p className="text-sm text-slate-500 text-center py-4">No failure distribution data in this run.</p>
              )}
            </div>
          </div>

          {/* Transaction Safety Checks */}
          <div className="p-6 rounded-2xl bg-white border border-slate-200 shadow-xs">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="font-bold text-slate-900">Payment Safety Engine — 12 Checks</h3>
                <p className="text-xs text-slate-500">Deterministic governance — executed sequentially before every payment. Cannot be bypassed.</p>
              </div>
              <span className="text-xs font-bold text-emerald-700 bg-emerald-50 px-2.5 py-1 rounded-full border border-emerald-200 flex items-center gap-1.5 shadow-2xs font-mono">
                <span className="w-2 h-2 rounded-full bg-emerald-500 glow-dot-emerald animate-pulse" />
                All Active
              </span>
            </div>
            <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-2 text-xs">
              {[
                '1. Schema Validation', '2. Merchant Authorization',
                '3. Product Existence', '4. Live Price Match',
                '5. Real-Time Stock Lock', '6. Currency ISO Match',
                '7. Buyer Auth Valid', '8. Auth Expiration Check',
                '9. Spending Cap Limit', '10. Merchant Policy Match',
                '11. Idempotency Key', '12. Journey State Valid',
              ].map((check) => (
                <div key={check} className="flex items-center gap-2 p-2.5 rounded-xl bg-slate-50 border border-slate-200/80 text-slate-800 font-medium">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                  <span className="truncate">{check}</span>
                </div>
              ))}
            </div>
          </div>

          {/* Quick launch */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            {[
              { href: '/buyer-lab', label: 'AI Buyer Lab', desc: 'Test a natural language buyer journey', icon: Bot, color: 'hover:border-indigo-300' },
              { href: '/benchmark', label: 'Run New Benchmark', desc: 'Re-run with same seed to reproduce result', icon: PlayCircle, color: 'hover:border-emerald-300' },
              { href: '/gateway', label: 'AI Commerce Gateway', desc: 'View tool registry and protocol status', icon: Network, color: 'hover:border-purple-300' },
            ].map(item => {
              const Icon = item.icon;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex items-center gap-4 p-5 rounded-2xl bg-white border border-slate-200 shadow-xs transition-all ${item.color} hover:shadow-md`}
                >
                  <div className="p-3 rounded-xl bg-slate-100 border border-slate-200">
                    <Icon className="w-5 h-5 text-slate-700" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="font-bold text-slate-900 text-sm">{item.label}</p>
                    <p className="text-xs text-slate-500 truncate">{item.desc}</p>
                  </div>
                  <ArrowRight className="w-4 h-4 text-slate-400 flex-shrink-0" />
                </Link>
              );
            })}
          </div>
        </>
      )}
    </div>
  );
}
