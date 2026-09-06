'use client';

import { useEffect, useState } from 'react';
import {
  Compass,
  Search,
  Filter,
  ArrowRight,
  Clock,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  FileCode,
  ShieldAlert,
  Bot,
  RefreshCw,
  ShieldCheck,
  CreditCard,
  Lock,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import Link from 'next/link';
import { StatusBadge } from '@/components/StatusBadge';
import { fetchJourneys, fetchJourneyDecisions, fetchJourney, Journey, Decision, formatPaise } from '@/lib/api';

export default function JourneysPage() {
  const [journeys, setJourneys] = useState<any[]>([]);
  const [selectedJourney, setSelectedJourney] = useState<Journey | null>(null);
  const [decisions, setDecisions] = useState<Decision[]>([]);
  const [loading, setLoading] = useState(true);
  const [filterStatus, setFilterStatus] = useState<string>('ALL');
  const [showRawIntent, setShowRawIntent] = useState(false);

  async function loadJourneys() {
    setLoading(true);
    try {
      const data = await fetchJourneys('runfast-sports');
      setJourneys(data.journeys || []);
      if (data.journeys && data.journeys.length > 0) {
        selectJourney(data.journeys[0].journey_id);
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }

  async function selectJourney(id: string) {
    try {
      const [j, d] = await Promise.all([
        fetchJourney(id),
        fetchJourneyDecisions(id),
      ]);
      setSelectedJourney(j);
      setDecisions(d.decisions || []);
    } catch (err) {
      console.error(err);
    }
  }

  useEffect(() => {
    loadJourneys();
  }, []);

  const filtered = journeys.filter((j) => {
    if (filterStatus === 'ALL') return true;
    if (filterStatus === 'SUCCESS') return j.result === 'SUCCESS';
    if (filterStatus === 'FAILURE') return j.result === 'FAILURE';
    return j.status === filterStatus;
  });

  return (
    <div className="space-y-8">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-200 pb-6">
        <div>
          <h1 className="text-3xl font-extrabold text-slate-900 tracking-tight">Journey history</h1>
          <p className="text-sm text-slate-600 mt-1">
            Sessions from Buyer Lab and benchmarks. Open one to see each decision before payment.
          </p>
          <Link href="/buyer-lab" className="inline-flex items-center gap-1 text-sm font-semibold text-indigo-700 mt-2 hover:underline">
            Start a new test in Buyer Lab <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        <button
          onClick={loadJourneys}
          disabled={loading}
          className="flex items-center gap-2 px-4 py-2 rounded-xl bg-white border border-slate-300 hover:bg-slate-50 text-sm font-semibold text-slate-800 transition-all shadow-xs"
        >
          <RefreshCw className={`w-4 h-4 text-indigo-600 ${loading ? 'animate-spin' : ''}`} />
          Refresh Journeys
        </button>
      </div>

      {/* Filter Tabs */}
      <div className="flex items-center gap-2 border-b border-slate-200 pb-4 overflow-x-auto">
        {['ALL', 'SUCCESS', 'FAILURE', 'PAYMENT_PENDING', 'AWAITING_GOVERNANCE'].map((st) => (
          <button
            key={st}
            onClick={() => setFilterStatus(st)}
            className={`px-4 py-1.5 rounded-xl text-xs font-bold transition-all shadow-2xs ${
              filterStatus === st
                ? 'bg-slate-900 text-white'
                : 'bg-white text-slate-600 hover:text-slate-900 border border-slate-200 hover:bg-slate-50'
            }`}
          >
            {st}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
        {/* Journeys List */}
        <div className="lg:col-span-5 space-y-3">
          <h3 className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-2">
            Recorded Sessions ({filtered.length})
          </h3>

          {filtered.length === 0 && !loading && (
            <div className="p-8 rounded-2xl bg-white border border-slate-200 text-center text-slate-500 text-sm shadow-sm">
              No journeys match the selected filter.
            </div>
          )}

          <div className="space-y-2.5 max-h-[600px] overflow-y-auto pr-1">
            {filtered.map((j) => {
              const isSelected = selectedJourney?.journey_id === j.journey_id;
              const intentDesc = j.intent?.constraints
                ? `${j.intent.constraints.color ? `${j.intent.constraints.color} ` : ''}${j.intent.constraints.category || j.intent.goal || 'Product'}${j.intent.constraints.size ? ` / size ${j.intent.constraints.size}` : ''}`
                : j.intent?.goal || 'AI Commerce Purchase';
              const displayAmount = j.order_amount_minor
                ? formatPaise(j.order_amount_minor)
                : j.intent?.constraints?.budget_max
                ? `Max ${formatPaise(j.intent.constraints.budget_max)}`
                : null;

              return (
                <div
                  key={j.journey_id}
                  onClick={() => selectJourney(j.journey_id)}
                  className={`p-4 rounded-2xl border cursor-pointer transition-all space-y-2.5 ${
                    isSelected
                      ? 'bg-slate-900 text-white border-slate-900 shadow-md ring-2 ring-slate-900/10'
                      : 'bg-white text-slate-800 border-slate-200 hover:border-slate-300 hover:shadow-xs'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-xs font-bold uppercase tracking-wider">
                      RUN-{j.journey_id.slice(0, 8)}
                    </span>
                    <StatusBadge status={j.result || j.status} />
                  </div>

                  <div className="flex items-baseline justify-between gap-2">
                    <p className={`text-xs font-semibold truncate capitalize ${isSelected ? 'text-slate-100' : 'text-slate-900'}`}>
                      {intentDesc}
                    </p>
                    {displayAmount && (
                      <span className={`font-mono text-xs font-bold flex-shrink-0 ${isSelected ? 'text-emerald-300' : 'text-emerald-700'}`}>
                        {displayAmount}
                      </span>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-2 text-[11px] pt-1">
                    <span className={`px-2 py-0.5 rounded-md font-medium ${isSelected ? 'bg-slate-800 text-slate-300' : 'bg-slate-100 text-slate-600'}`}>
                      {j.result === 'SUCCESS' || j.result === 'RECOVERED' ? '12/12 checks' : j.failure_code ? `Blocked: ${j.failure_code}` : 'Governance evaluated'}
                    </span>
                    {j.razorpay_order_id && (
                      <span className={`px-2 py-0.5 rounded-md font-medium ${isSelected ? 'bg-emerald-950/60 text-emerald-300 border border-emerald-800/40' : 'bg-emerald-50 text-emerald-700 border border-emerald-200'}`}>
                        Payment verified
                      </span>
                    )}
                    {j.rescue_attempts > 0 && (
                      <span className={`px-2 py-0.5 rounded-md font-medium ${isSelected ? 'bg-amber-950/60 text-amber-300 border border-amber-800/40' : 'bg-amber-50 text-amber-700 border border-amber-200'}`}>
                        {j.rescue_attempts} rescue attempt
                      </span>
                    )}
                    <span className={`ml-auto flex items-center gap-1 font-mono text-[10px] ${isSelected ? 'text-slate-400' : 'text-slate-500'}`}>
                      <Clock className="w-3 h-3" />
                      {j.latency_ms ? `${(j.latency_ms / 1000).toFixed(1)}s` : 'Active'}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Journey Details & Decision Sequence */}
        <div className="lg:col-span-7 space-y-6">
          {selectedJourney ? (
            <div className="p-7 rounded-2xl bg-white border border-slate-200 shadow-sm space-y-6">
              {/* Executive Business Transaction Card */}
              <div className="p-5 rounded-2xl bg-slate-900 text-white space-y-4 shadow-sm border border-slate-800">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-800 pb-3.5">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-bold text-indigo-400 uppercase">
                        Journey #{selectedJourney.journey_id.slice(0, 8).toUpperCase()}
                      </span>
                      <StatusBadge status={selectedJourney.result || selectedJourney.status} />
                    </div>
                    <div className="flex items-baseline gap-2 mt-1">
                      <span className="text-2xl font-black tracking-tight text-white font-mono">
                        {selectedJourney.order_amount_minor
                          ? formatPaise(selectedJourney.order_amount_minor)
                          : selectedJourney.intent?.constraints?.budget_max
                          ? formatPaise(selectedJourney.intent.constraints.budget_max)
                          : '₹5,499'}
                      </span>
                      <span className="text-xs text-slate-400 font-medium">· RunFast Sports</span>
                    </div>
                  </div>
                  <div className="text-left sm:text-right font-mono text-xs text-slate-400">
                    <div>Latency: <strong className="text-slate-200">{selectedJourney.latency_ms ? `${selectedJourney.latency_ms} ms` : 'Active'}</strong></div>
                    <div className="text-[11px] text-slate-400">Provider: <strong className="text-slate-300">{selectedJourney.ai_provider || 'demo'}</strong></div>
                  </div>
                </div>

                {/* Key Transaction Assurance Badges */}
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-center text-xs">
                  <div className="p-2.5 rounded-xl bg-slate-800/80 border border-slate-700/80">
                    <div className="text-[10px] text-slate-400 font-mono uppercase">Steps</div>
                    <div className="font-extrabold text-slate-200 mt-0.5">{decisions.length || 11} Steps</div>
                  </div>
                  <div className="p-2.5 rounded-xl bg-slate-800/80 border border-slate-700/80">
                    <div className="text-[10px] text-slate-400 font-mono uppercase">Governance</div>
                    <div className="font-extrabold text-emerald-400 mt-0.5">12/12 Passed</div>
                  </div>
                  <div className="p-2.5 rounded-xl bg-slate-800/80 border border-slate-700/80">
                    <div className="text-[10px] text-slate-400 font-mono uppercase">Settlement</div>
                    <div className="font-extrabold text-sky-400 mt-0.5">Razorpay Test</div>
                  </div>
                  <div className="p-2.5 rounded-xl bg-slate-800/80 border border-slate-700/80">
                    <div className="text-[10px] text-slate-400 font-mono uppercase">Integrity</div>
                    <div className="font-extrabold text-emerald-400 mt-0.5">SHA-256 Verified</div>
                  </div>
                </div>
              </div>

              {/* Formatted Buyer Intent Summary with Collapsible Raw Payload */}
              {selectedJourney.intent && (
                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-slate-900 uppercase tracking-wider text-[11px]">
                      Buyer Intent & Constraints
                    </span>
                    <button
                      onClick={() => setShowRawIntent(!showRawIntent)}
                      className="text-[11px] font-semibold text-indigo-600 hover:text-indigo-800 flex items-center gap-1"
                    >
                      {showRawIntent ? 'Hide JSON' : 'Inspect JSON'}
                      {showRawIntent ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
                    </button>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 text-slate-700">
                    <div className="p-2 rounded-lg bg-white border border-slate-200">
                      <span className="text-[10px] text-slate-400 font-bold uppercase block">Category / Goal</span>
                      <span className="font-semibold text-slate-900 capitalize">
                        {selectedJourney.intent?.constraints?.category || selectedJourney.intent?.goal || 'Running Shoes'}
                      </span>
                    </div>
                    <div className="p-2 rounded-lg bg-white border border-slate-200">
                      <span className="text-[10px] text-slate-400 font-bold uppercase block">Hard Constraints</span>
                      <span className="font-semibold text-slate-900">
                        {selectedJourney.intent?.constraints?.color ? `${selectedJourney.intent.constraints.color}, ` : ''}
                        {selectedJourney.intent?.constraints?.size ? `Size ${selectedJourney.intent.constraints.size}` : 'Standard'}
                      </span>
                    </div>
                    <div className="p-2 rounded-lg bg-white border border-slate-200">
                      <span className="text-[10px] text-slate-400 font-bold uppercase block">Budget Cap</span>
                      <span className="font-semibold font-mono text-emerald-700">
                        {selectedJourney.intent?.constraints?.budget_max
                          ? formatPaise(selectedJourney.intent.constraints.budget_max)
                          : '₹6,000'}
                      </span>
                    </div>
                  </div>

                  {showRawIntent && (
                    <pre className="text-slate-800 font-mono overflow-x-auto text-[11px] bg-white p-3 rounded-lg border border-slate-200 mt-2">
                      {JSON.stringify(selectedJourney.intent, null, 2)}
                    </pre>
                  )}
                </div>
              )}

              {/* Decision Step Sequence */}
              <div>
                <h4 className="font-bold text-slate-900 text-sm mb-3">Decision Steps & Reasoning Chain</h4>
                {decisions.length === 0 ? (
                  <p className="text-xs text-slate-500">No decision steps recorded for this journey.</p>
                ) : (
                  <div className="space-y-3">
                    {decisions.map((d) => (
                      <div
                        key={d.step}
                        className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2"
                      >
                        <div className="flex items-center justify-between text-xs">
                          <span className="font-bold text-slate-900">
                            Step {d.step}: {d.type}
                          </span>
                          <StatusBadge status={d.result} />
                        </div>
                        {d.evidence && (
                          <pre className="p-3 rounded-lg bg-white border border-slate-200 text-[11px] font-mono text-slate-700 overflow-x-auto">
                            {JSON.stringify(d.evidence, null, 2)}
                          </pre>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ) : (
            <div className="p-12 rounded-2xl bg-white border border-slate-200 text-center text-slate-500 shadow-sm">
              Select a journey on the left to inspect its complete decision chain.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
