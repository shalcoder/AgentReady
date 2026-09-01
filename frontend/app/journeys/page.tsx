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
              return (
                <div
                  key={j.journey_id}
                  onClick={() => selectJourney(j.journey_id)}
                  className={`p-4 rounded-2xl border cursor-pointer transition-all ${
                    isSelected
                      ? 'bg-slate-900 text-white border-slate-900 shadow-md ring-2 ring-slate-900/10'
                      : 'bg-white text-slate-800 border-slate-200 hover:border-slate-300 hover:shadow-xs'
                  }`}
                >
                  <div className="flex items-center justify-between mb-2">
                    <span className="font-mono text-xs font-bold">
                      {j.journey_id.slice(0, 8)}...
                    </span>
                    <StatusBadge status={j.result || j.status} />
                  </div>
                  <div className="flex items-center justify-between text-xs font-medium">
                    <span className="flex items-center gap-1 opacity-80">
                      <Clock className="w-3.5 h-3.5" />
                      {j.latency_ms ? `${j.latency_ms}ms` : 'In progress'}
                    </span>
                    {j.failure_code && (
                      <span className={isSelected ? 'text-rose-300 font-bold' : 'text-rose-600 font-bold'}>
                        {j.failure_code}
                      </span>
                    )}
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
              {/* Header */}
              <div className="flex items-center justify-between border-b border-slate-100 pb-4">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="font-bold text-slate-900 text-base">
                      Journey {selectedJourney.journey_id.slice(0, 12)}...
                    </h3>
                    <StatusBadge status={selectedJourney.status} />
                  </div>
                  <p className="text-xs text-slate-500 mt-1">
                    AI Provider: <strong className="text-slate-800">{selectedJourney.ai_provider || 'demo'}</strong>
                  </p>
                </div>
                <div className="text-right">
                  <div className="text-xs text-slate-400 font-medium">Execution Latency</div>
                  <div className="font-mono text-sm font-bold text-slate-900">
                    {selectedJourney.latency_ms ? `${selectedJourney.latency_ms} ms` : 'Active'}
                  </div>
                </div>
              </div>

              {/* Intent Summary */}
              {selectedJourney.intent && (
                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5 text-xs">
                  <span className="font-bold text-indigo-700 uppercase tracking-wider text-[10px]">
                    Buyer Intent Specification
                  </span>
                  <pre className="text-slate-800 font-mono overflow-x-auto text-[11px] bg-white p-3 rounded-lg border border-slate-200">
                    {JSON.stringify(selectedJourney.intent, null, 2)}
                  </pre>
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
