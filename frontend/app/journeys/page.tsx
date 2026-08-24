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
} from 'lucide-react';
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
      <div>
        <h1 className="text-2xl font-bold text-white tracking-tight flex items-center gap-2.5">
          <Compass className="w-7 h-7 text-indigo-400" />
          Autonomous Journeys Explorer
        </h1>
        <p className="text-sm text-slate-400 mt-1">
          Trace, replay, and audit every AI buyer agent session from initial goal to execution outcome.
        </p>
      </div>

      {/* Filter Tabs */}
      <div className="flex items-center gap-2 border-b border-[#1E293B] pb-4">
        {['ALL', 'SUCCESS', 'FAILURE', 'PAYMENT_PENDING', 'AWAITING_GOVERNANCE'].map((st) => (
          <button
            key={st}
            onClick={() => setFilterStatus(st)}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-all ${
              filterStatus === st
                ? 'bg-indigo-600 text-white'
                : 'bg-[#1E293B] text-slate-400 hover:text-slate-200'
            }`}
          >
            {st}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
        {/* Journeys List */}
        <div className="lg:col-span-5 space-y-3">
          <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">
            Recorded Sessions ({filtered.length})
          </h3>

          {filtered.length === 0 && !loading && (
            <div className="p-8 rounded-2xl bg-[#131B2E] border border-[#1E293B] text-center text-slate-400 text-sm">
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
                  className={`p-4 rounded-xl border cursor-pointer transition-all ${
                    isSelected
                      ? 'bg-indigo-950/30 border-indigo-500/50 shadow-md'
                      : 'bg-[#131B2E] border-[#1E293B] hover:border-slate-700'
                  }`}
                >
                  <div className="flex items-center justify-between mb-2">
                    <span className="font-mono text-xs text-slate-400">
                      {j.journey_id.slice(0, 8)}...
                    </span>
                    <StatusBadge status={j.result || j.status} />
                  </div>
                  <div className="flex items-center justify-between text-xs text-slate-300">
                    <span className="flex items-center gap-1 text-slate-400">
                      <Clock className="w-3.5 h-3.5" />
                      {j.latency_ms ? `${j.latency_ms}ms` : 'In progress'}
                    </span>
                    {j.failure_code && (
                      <span className="text-rose-400 font-medium">{j.failure_code}</span>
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
            <div className="p-6 rounded-2xl bg-[#131B2E] border border-[#1E293B] space-y-6">
              {/* Header */}
              <div className="flex items-center justify-between border-b border-[#1E293B] pb-4">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="font-bold text-white text-base">
                      Journey {selectedJourney.journey_id.slice(0, 12)}...
                    </h3>
                    <StatusBadge status={selectedJourney.status} />
                  </div>
                  <p className="text-xs text-slate-400 mt-1">
                    AI Provider: <strong className="text-slate-200">{selectedJourney.ai_provider || 'demo'}</strong>
                  </p>
                </div>
                <div className="text-right">
                  <div className="text-xs text-slate-400">Duration</div>
                  <div className="font-mono text-sm font-semibold text-white">
                    {selectedJourney.latency_ms ? `${selectedJourney.latency_ms} ms` : 'Active'}
                  </div>
                </div>
              </div>

              {/* Intent Summary */}
              {selectedJourney.intent && (
                <div className="p-3.5 rounded-xl bg-[#0B0F19] border border-slate-800 space-y-1 text-xs">
                  <span className="font-semibold text-indigo-400 uppercase tracking-wider text-[10px]">
                    Buyer Intent Spec
                  </span>
                  <pre className="text-emerald-400/90 overflow-x-auto text-[11px]">
                    {JSON.stringify(selectedJourney.intent, null, 2)}
                  </pre>
                </div>
              )}

              {/* Decision Step Sequence */}
              <div>
                <h4 className="font-semibold text-white text-sm mb-3">Decision Steps & Reasoning Chain</h4>
                {decisions.length === 0 ? (
                  <p className="text-xs text-slate-500">No decision steps recorded for this journey.</p>
                ) : (
                  <div className="space-y-3">
                    {decisions.map((d) => (
                      <div
                        key={d.step}
                        className="p-3.5 rounded-xl bg-[#0B0F19] border border-slate-800 space-y-2"
                      >
                        <div className="flex items-center justify-between text-xs">
                          <span className="font-bold text-indigo-300">
                            Step {d.step}: {d.type}
                          </span>
                          <StatusBadge status={d.result} />
                        </div>
                        {d.evidence && (
                          <pre className="p-2 rounded bg-[#070A11] text-[10px] text-slate-300 overflow-x-auto">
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
            <div className="p-12 rounded-2xl bg-[#131B2E] border border-[#1E293B] text-center text-slate-400">
              Select a journey on the left to inspect its decision chain.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
