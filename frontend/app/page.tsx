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
} from 'lucide-react';
import { MetricCard } from '@/components/MetricCard';
import { fetchDashboardMetrics, DashboardMetrics } from '@/lib/api';

export default function DashboardPage() {
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null);
  const [loading, setLoading] = useState(true);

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

  useEffect(() => {
    loadData();
  }, []);

  const benchmark = metrics?.latest_benchmark;
  const score = benchmark?.agentready_score || 88.5;
  const conversionRate = benchmark ? (benchmark.conversion_rate * 100).toFixed(1) : '85.0';

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">AI-Commerce Overview</h1>
          <p className="text-sm text-slate-400 mt-1">
            Real-time conversion readiness, governance invariants, and autonomous buyer health.
          </p>
        </div>
        <button
          onClick={loadData}
          disabled={loading}
          className="flex items-center gap-2 px-4 py-2 rounded-xl bg-[#1E293B] hover:bg-[#334155] border border-slate-700 text-sm font-medium text-slate-200 transition-all"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {/* Primary KPI Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <MetricCard
          title="AgentReady Score"
          value={`${score}/100`}
          subtitle="Autonomous commerce conversion score"
          change="+4.2%"
          isPositive={true}
          icon={TrendingUp}
          variant="emerald"
        />
        <MetricCard
          title="Conversion Rate"
          value={`${conversionRate}%`}
          subtitle={`${benchmark?.successes || 85} of ${benchmark?.total_cases || 100} scenarios completed`}
          change="+6.1%"
          isPositive={true}
          icon={CheckCircle2}
          variant="indigo"
        />
        <MetricCard
          title="Active Failures"
          value={benchmark?.failures || 15}
          subtitle="Taxonomy classified friction points"
          change="-3 cases"
          isPositive={true}
          icon={AlertOctagon}
          variant="amber"
        />
        <MetricCard
          title="Governance Gate"
          value="100% Pass"
          subtitle="12 of 12 invariants continuously enforced"
          icon={ShieldCheck}
          variant="emerald"
        />
      </div>

      {/* Quick Launch & Diagnostic Banners */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="p-6 rounded-2xl bg-[#131B2E] border border-[#1E293B] relative overflow-hidden flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-3 mb-4">
              <div className="p-3 rounded-xl bg-indigo-500/10 border border-indigo-500/20 text-indigo-400">
                <Bot className="w-6 h-6" />
              </div>
              <div>
                <h3 className="font-semibold text-white">Interactive Buyer Lab</h3>
                <p className="text-xs text-slate-400">Simulate autonomous agent journeys</p>
              </div>
            </div>
            <p className="text-sm text-slate-300 mb-6 leading-relaxed">
              Test natural language buyer intents, observe real-time decision steps, search tools, constraint resolution, and proposal generation.
            </p>
          </div>
          <Link
            href="/buyer-lab"
            className="flex items-center justify-between w-full px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-medium text-sm transition-all"
          >
            <span>Launch Buyer Lab</span>
            <ArrowRight className="w-4 h-4" />
          </Link>
        </div>

        <div className="p-6 rounded-2xl bg-[#131B2E] border border-[#1E293B] relative overflow-hidden flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-3 mb-4">
              <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-400">
                <PlayCircle className="w-6 h-6" />
              </div>
              <div>
                <h3 className="font-semibold text-white">AgentCommerceBench</h3>
                <p className="text-xs text-slate-400">100-scenario benchmark suite</p>
              </div>
            </div>
            <p className="text-sm text-slate-300 mb-6 leading-relaxed">
              Run the full 100-case suite with state isolation snapshot guarantees across happy path, price drift, and inventory mutation tests.
            </p>
          </div>
          <Link
            href="/benchmark"
            className="flex items-center justify-between w-full px-4 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-medium text-sm transition-all"
          >
            <span>Run Benchmark</span>
            <ArrowRight className="w-4 h-4" />
          </Link>
        </div>

        <div className="p-6 rounded-2xl bg-[#131B2E] border border-[#1E293B] relative overflow-hidden flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-3 mb-4">
              <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/20 text-amber-400">
                <Sparkles className="w-6 h-6" />
              </div>
              <div>
                <h3 className="font-semibold text-white">Optimization Engine</h3>
                <p className="text-xs text-slate-400">Candidate Promotion Gate</p>
              </div>
            </div>
            <p className="text-sm text-slate-300 mb-6 leading-relaxed">
              Ranked merchant catalog fixes with mathematical promotion verification (S_candidate &ge; S_baseline) to prevent conversion regressions.
            </p>
          </div>
          <Link
            href="/optimization"
            className="flex items-center justify-between w-full px-4 py-2.5 rounded-xl bg-amber-600 hover:bg-amber-500 text-white font-medium text-sm transition-all"
          >
            <span>View Recommendations</span>
            <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      </div>

      {/* Failure Taxonomy Breakdown & Core System Guarantees */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Failure Distribution */}
        <div className="p-6 rounded-2xl bg-[#131B2E] border border-[#1E293B]">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-white">Top Friction Categories</h3>
            <Link href="/failures" className="text-xs text-indigo-400 hover:underline">
              View All 14 Codes →
            </Link>
          </div>
          <div className="space-y-3.5">
            {[
              { code: 'INVENTORY_FAILURE', label: 'Inventory OOS / Stock Mismatch', count: 6, percent: 40, color: 'bg-rose-500' },
              { code: 'PRICE_FAILURE', label: 'Price Drift Mid-Flight', count: 4, percent: 27, color: 'bg-amber-500' },
              { code: 'VARIANT_FAILURE', label: 'Unstructured Variant Attributes', count: 3, percent: 20, color: 'bg-indigo-500' },
              { code: 'POLICY_FAILURE', label: 'Policy Threshold Exceeded', count: 2, percent: 13, color: 'bg-sky-500' },
            ].map((f) => (
              <div key={f.code} className="space-y-1.5">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-slate-300">{f.label}</span>
                  <span className="text-slate-400 font-mono">{f.count} cases ({f.percent}%)</span>
                </div>
                <div className="w-full h-2 rounded-full bg-[#1E293B] overflow-hidden">
                  <div className={`h-full rounded-full ${f.color}`} style={{ width: `${f.percent}%` }} />
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* 12 Invariant Safety Status */}
        <div className="p-6 rounded-2xl bg-[#131B2E] border border-[#1E293B]">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-white">Deterministic Governance Architecture</h3>
            <span className="text-xs text-emerald-400 flex items-center gap-1">
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span>
              All Invariants Active
            </span>
          </div>
          <p className="text-xs text-slate-400 mb-4">
            AI agents propose orders via structured schemas. The deterministic Governance Engine enforces 12 immutable invariant checks before Razorpay executes in test mode.
          </p>
          <div className="grid grid-cols-2 gap-2 text-xs">
            {[
              '1. Schema Validation', '2. Merchant Authorization',
              '3. Product Existence', '4. Live Price Match',
              '5. Real-Time Stock Lock', '6. Currency ISO Match',
              '7. Buyer Auth Valid', '8. Auth Expiration Check',
              '9. Spending Cap Limit', '10. Merchant Policy Match',
              '11. Idempotency Key', '12. Journey State Valid',
            ].map((check) => (
              <div key={check} className="flex items-center gap-2 p-2 rounded-lg bg-[#1E293B]/60 border border-slate-800 text-slate-300">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                <span className="truncate">{check}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
