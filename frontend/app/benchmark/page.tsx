'use client';

import { useEffect, useState } from 'react';
import {
  PlayCircle,
  CheckCircle2,
  XCircle,
  AlertOctagon,
  Layers,
  Sparkles,
  RefreshCw,
  Sliders,
} from 'lucide-react';
import { StatusBadge } from '@/components/StatusBadge';
import {
  fetchBenchmarkCases,
  fetchBenchmarkRuns,
  runBenchmark,
  BenchmarkCase,
  BenchmarkRun,
} from '@/lib/api';

export default function BenchmarkPage() {
  const [cases, setCases] = useState<BenchmarkCase[]>([]);
  const [runs, setRuns] = useState<BenchmarkRun[]>([]);
  const [selectedRun, setSelectedRun] = useState<BenchmarkRun | null>(null);
  const [running, setRunning] = useState(false);
  const [selectedCategory, setSelectedCategory] = useState<string>('ALL');
  const [maxCases, setMaxCases] = useState<number>(20);
  const [loading, setLoading] = useState(true);

  async function loadData() {
    setLoading(true);
    try {
      const [casesData, runsData] = await Promise.all([
        fetchBenchmarkCases(),
        fetchBenchmarkRuns(),
      ]);
      setCases(casesData.cases || []);
      setRuns(runsData.runs || []);
      if (runsData.runs && runsData.runs.length > 0) {
        setSelectedRun(runsData.runs[0]);
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
  }, []);

  async function handleRunSuite() {
    setRunning(true);
    try {
      const res = await runBenchmark({
        merchant_id: 'm-test-1',
        label: `Suite Run (${selectedCategory === 'ALL' ? 'Full' : selectedCategory})`,
        category: selectedCategory === 'ALL' ? undefined : selectedCategory,
        max_cases: maxCases,
        random_seed: 42,
      });
      await loadData();
    } catch (err) {
      console.error('Benchmark execution failed', err);
    } finally {
      setRunning(false);
    }
  }

  const filteredCases = cases.filter((c) => {
    if (selectedCategory === 'ALL') return true;
    return c.category === selectedCategory;
  });

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight flex items-center gap-2.5">
            <PlayCircle className="w-7 h-7 text-emerald-400" />
            AgentCommerceBench
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Standardized 100-scenario evaluation suite with guaranteed state isolation and regression detection.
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

      {/* Benchmark Control Bar */}
      <div className="p-6 rounded-2xl bg-[#131B2E] border border-[#1E293B] flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-4">
          <div>
            <label className="block text-[11px] font-semibold text-slate-400 uppercase mb-1">Category Filter</label>
            <select
              value={selectedCategory}
              onChange={(e) => setSelectedCategory(e.target.value)}
              className="px-3 py-1.5 rounded-lg bg-[#0B0F19] border border-slate-700 text-xs text-white focus:outline-none focus:border-indigo-500"
            >
              <option value="ALL">All Categories (100 Scenarios)</option>
              <option value="happy_path">Happy Path (30)</option>
              <option value="constraint_heavy">Constraint Heavy (25)</option>
              <option value="inventory_failure">Inventory Mutation (10)</option>
              <option value="price_failure">Price Drift Mutation (10)</option>
              <option value="policy_check">Policy Check (15)</option>
              <option value="adversarial">Adversarial (10)</option>
            </select>
          </div>

          <div>
            <label className="block text-[11px] font-semibold text-slate-400 uppercase mb-1">Scenario Count</label>
            <select
              value={maxCases}
              onChange={(e) => setMaxCases(parseInt(e.target.value))}
              className="px-3 py-1.5 rounded-lg bg-[#0B0F19] border border-slate-700 text-xs text-white focus:outline-none focus:border-indigo-500"
            >
              <option value={10}>10 Quick Cases</option>
              <option value={20}>20 Cases (Standard)</option>
              <option value={50}>50 Cases (Extended)</option>
              <option value={100}>100 Full Suite</option>
            </select>
          </div>
        </div>

        <button
          onClick={handleRunSuite}
          disabled={running}
          className="px-6 py-2.5 rounded-xl bg-gradient-to-r from-emerald-600 to-indigo-600 hover:from-emerald-500 hover:to-indigo-500 text-white font-semibold text-sm flex items-center gap-2 shadow-lg shadow-emerald-900/20 transition-all disabled:opacity-50"
        >
          {running ? (
            <>
              <div className="w-4 h-4 border-2 border-white/20 border-t-white rounded-full animate-spin" />
              Running Suite...
            </>
          ) : (
            <>
              <PlayCircle className="w-4 h-4" />
              Execute Benchmark Suite
            </>
          )}
        </button>
      </div>

      {/* Latest Run Results Banner */}
      {selectedRun && (
        <div className="p-6 rounded-2xl bg-gradient-to-r from-indigo-950/40 via-[#131B2E] to-emerald-950/40 border border-indigo-500/20 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <span className="text-xs text-indigo-400 uppercase font-bold tracking-wider">Latest Benchmark Result</span>
              <h3 className="text-lg font-bold text-white mt-0.5">{selectedRun.label}</h3>
            </div>
            <div className="text-right">
              <div className="text-2xl font-bold text-emerald-400 font-mono">
                {(selectedRun.conversion_rate * 100).toFixed(1)}%
              </div>
              <div className="text-xs text-slate-400">Conversion Rate</div>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-4 pt-2 border-t border-slate-800/80 text-xs">
            <div>
              <span className="text-slate-400">Total Scenarios:</span>
              <span className="ml-2 font-bold text-white">{selectedRun.total_cases}</span>
            </div>
            <div>
              <span className="text-slate-400">Pass:</span>
              <span className="ml-2 font-bold text-emerald-400">{selectedRun.successes}</span>
            </div>
            <div>
              <span className="text-slate-400">Fail / Friction:</span>
              <span className="ml-2 font-bold text-rose-400">{selectedRun.failures}</span>
            </div>
          </div>
        </div>
      )}

      {/* 100 Scenarios Table */}
      <div className="p-6 rounded-2xl bg-[#131B2E] border border-[#1E293B] space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="font-semibold text-white">Scenario Library ({filteredCases.length})</h3>
          <span className="text-xs text-slate-400 font-mono">State Isolation: Active</span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs text-slate-300">
            <thead className="border-b border-[#1E293B] text-[11px] font-semibold text-slate-400 uppercase tracking-wider">
              <tr>
                <th className="py-3 px-3">ID</th>
                <th className="py-3 px-3">Title</th>
                <th className="py-3 px-3">Category</th>
                <th className="py-3 px-3">Difficulty</th>
                <th className="py-3 px-3">Mutations</th>
                <th className="py-3 px-3">Expected</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E293B]">
              {filteredCases.slice(0, maxCases).map((c) => (
                <tr key={c.id || c.scenario_id} className="hover:bg-[#1E293B]/40 transition-colors">
                  <td className="py-3 px-3 font-mono text-indigo-300 font-semibold">{c.scenario_id}</td>
                  <td className="py-3 px-3 font-medium text-slate-200">{c.title}</td>
                  <td className="py-3 px-3">
                    <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700">
                      {c.category}
                    </span>
                  </td>
                  <td className="py-3 px-3">
                    <span className={`px-2 py-0.5 rounded font-semibold ${
                      c.difficulty === 'easy' ? 'bg-emerald-950 text-emerald-400 border border-emerald-800/40' :
                      c.difficulty === 'medium' ? 'bg-amber-950 text-amber-400 border border-amber-800/40' :
                      'bg-rose-950 text-rose-400 border border-rose-800/40'
                    }`}>
                      {c.difficulty}
                    </span>
                  </td>
                  <td className="py-3 px-3 text-slate-400 font-mono text-[11px]">
                    {c.mutations_json?.length ? `${c.mutations_json.length} mutation(s)` : 'None'}
                  </td>
                  <td className="py-3 px-3 font-mono text-[11px] text-emerald-400">
                    {c.expected_json?.payment_executed ? 'PASS (Payment)' : `FAIL (${c.expected_json?.failure_code || 'DENY'})`}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
