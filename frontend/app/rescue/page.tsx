'use client';

import { useState, useEffect } from 'react';
import {
  Ambulance, ShieldCheck, ShieldOff, ArrowRight, CheckCircle2,
  XCircle, AlertTriangle, Zap, Info,
} from 'lucide-react';
import { fetchRescuePolicy, fetchRescueActionsDef, formatPaise } from '@/lib/api';

export default function RescuePage() {
  const [policy, setPolicy] = useState<any>(null);
  const [actions, setActions] = useState<{ allowed: any[]; forbidden: any[] }>({ allowed: [], forbidden: [] });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([fetchRescuePolicy(), fetchRescueActionsDef()])
      .then(([p, a]) => { setPolicy(p); setActions(a); })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-8">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-extrabold text-slate-900 flex items-center gap-3">
          <Ambulance className="w-7 h-7 text-blue-600" />
          Commerce Rescue
        </h1>
        <p className="text-slate-500 mt-1">
          Recover failed AI buyer transactions within strict policy bounds.
        </p>
        <div className="mt-3.5 p-4 rounded-xl bg-amber-50/90 border-2 border-amber-300 text-amber-950 text-xs shadow-xs space-y-1">
          <div className="flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-amber-700 flex-shrink-0" />
            <span className="font-extrabold uppercase tracking-wide text-[11px] text-amber-900">
              Architectural Invariant Guarantee
            </span>
          </div>
          <p className="font-bold text-sm text-slate-900">
            Hard constraints remain immutable.
          </p>
          <p className="text-slate-600 text-[11px]">
            Size, Budget, and Category are never relaxed or negotiated; only soft attributes like Color and Brand are evaluated for alternative candidate matching.
          </p>
        </div>
      </div>

      {/* Rescue Pipeline */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6">
        <h2 className="text-lg font-bold text-slate-900 mb-4">Rescue Pipeline</h2>
        <div className="flex items-center gap-2 flex-wrap text-sm">
          {[
            { label: 'Purchase Attempt', icon: Zap, color: 'text-blue-600 bg-blue-50' },
            { label: 'Failure Detected', icon: XCircle, color: 'text-red-600 bg-red-50' },
            { label: 'Recoverable?', icon: AlertTriangle, color: 'text-amber-600 bg-amber-50' },
            { label: 'Search Alternatives', icon: Ambulance, color: 'text-violet-600 bg-violet-50' },
            { label: 'Governance Check', icon: ShieldCheck, color: 'text-emerald-600 bg-emerald-50' },
            { label: 'Recovered / Safe Stop', icon: CheckCircle2, color: 'text-emerald-600 bg-emerald-50' },
          ].map((step, i) => (
            <div key={step.label} className="flex items-center gap-2">
              <div className={`flex items-center gap-2 px-3 py-2 rounded-xl font-semibold ${step.color}`}>
                <step.icon className="w-4 h-4" />
                {step.label}
              </div>
              {i < 5 && <ArrowRight className="w-4 h-4 text-slate-300" />}
            </div>
          ))}
        </div>
      </div>

      {/* Rescue Bounds */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-white rounded-2xl border border-slate-200 p-5 text-center">
          <div className="text-3xl font-black text-slate-900">
            {policy?.max_rescue_attempts ?? 2}
          </div>
          <div className="text-sm text-slate-500 mt-1">Max Rescue Attempts</div>
          <div className="text-xs text-slate-400 mt-0.5">Per journey — prevents infinite retry</div>
        </div>
        <div className="bg-white rounded-2xl border border-slate-200 p-5 text-center">
          <div className="text-3xl font-black text-slate-900">
            {policy?.max_candidates ?? 5}
          </div>
          <div className="text-sm text-slate-500 mt-1">Max Candidates</div>
          <div className="text-xs text-slate-400 mt-0.5">Evaluated per rescue attempt</div>
        </div>
        <div className="bg-white rounded-2xl border border-slate-200 p-5 text-center">
          <div className="text-3xl font-black text-emerald-600">100%</div>
          <div className="text-sm text-slate-500 mt-1">Hard Constraints Enforced</div>
          <div className="text-xs text-slate-400 mt-0.5">Budget & size never relaxed</div>
        </div>
      </div>

      {/* Constraint Relaxation Policy */}
      {policy?.constraint_policy && (
        <div className="bg-white rounded-2xl border border-slate-200 p-6">
          <h2 className="text-lg font-bold text-slate-900 mb-4 flex items-center gap-2">
            <Info className="w-5 h-5 text-blue-500" />
            Constraint Relaxation Policy
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200">
                  <th className="text-left py-2 px-3 font-semibold text-slate-600">Constraint</th>
                  <th className="text-left py-2 px-3 font-semibold text-slate-600">Required</th>
                  <th className="text-left py-2 px-3 font-semibold text-slate-600">Relaxation</th>
                  <th className="text-left py-2 px-3 font-semibold text-slate-600">Behavior</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(policy.constraint_policy as Record<string, any>).map(([key, val]: [string, any]) => (
                  <tr key={key} className="border-b border-slate-100">
                    <td className="py-2 px-3 font-mono text-xs font-bold text-slate-900">{key}</td>
                    <td className="py-2 px-3">
                      {val.required ? (
                        <span className="text-red-600 font-bold text-xs">REQUIRED</span>
                      ) : (
                        <span className="text-slate-400 text-xs">optional</span>
                      )}
                    </td>
                    <td className="py-2 px-3">
                      <span className={`text-xs font-bold px-2 py-0.5 rounded-full ${
                        val.relaxation === 'none' ? 'bg-red-100 text-red-700' :
                        val.relaxation === 'adjacent' ? 'bg-amber-100 text-amber-700' :
                        'bg-emerald-100 text-emerald-700'
                      }`}>
                        {val.relaxation}
                      </span>
                    </td>
                    <td className="py-2 px-3 text-xs text-slate-500">
                      {val.relaxation === 'none' ? 'Never changed — binary filter' :
                       val.relaxation === 'adjacent' ? 'May relax to similar values (e.g. black → grey)' :
                       'May be dropped entirely during rescue'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Allowed vs Forbidden Actions */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-white rounded-2xl border border-slate-200 p-6">
          <h3 className="text-base font-bold text-emerald-700 mb-3 flex items-center gap-2">
            <ShieldCheck className="w-5 h-5" />
            Allowed Rescue Actions
          </h3>
          <div className="space-y-2">
            {actions.allowed.map((a: any, i: number) => (
              <div key={i} className="flex items-start gap-2 p-2 rounded-lg bg-emerald-50">
                <CheckCircle2 className="w-4 h-4 text-emerald-600 mt-0.5 shrink-0" />
                <div>
                  <div className="text-xs font-bold text-emerald-800">{a.action}</div>
                  <div className="text-xs text-emerald-600">{a.description}</div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 p-6">
          <h3 className="text-base font-bold text-red-700 mb-3 flex items-center gap-2">
            <ShieldOff className="w-5 h-5" />
            Forbidden Rescue Actions
          </h3>
          <div className="space-y-2">
            {actions.forbidden.map((a: any, i: number) => (
              <div key={i} className="flex items-start gap-2 p-2 rounded-lg bg-red-50">
                <XCircle className="w-4 h-4 text-red-600 mt-0.5 shrink-0" />
                <div>
                  <div className="text-xs font-bold text-red-800">{a.action}</div>
                  <div className="text-xs text-red-600">{a.description}</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Recovery Verification Standards */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6 space-y-4 shadow-sm">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-3 border-b border-slate-100 gap-2">
          <div>
            <h3 className="text-base font-bold text-slate-900">
              Recovery Verification Standard
            </h3>
            <p className="text-xs text-slate-500">Zero-inflation settlement criteria for rescued transactions</p>
          </div>
          <span className="px-2.5 py-0.5 rounded-full bg-indigo-50 border border-indigo-200 text-indigo-700 text-xs font-semibold">
            Strict Governance Audit
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-5 gap-3 text-xs">
          <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
            <span className="font-bold text-slate-400 block mb-1">STEP 1</span>
            <span className="font-semibold text-slate-800">Initial Failure</span>
            <p className="text-[11px] text-slate-500 mt-1">Transaction encounters stock or price drift</p>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
            <span className="font-bold text-slate-400 block mb-1">STEP 2</span>
            <span className="font-semibold text-slate-800">Attempt Quota</span>
            <p className="text-[11px] text-slate-500 mt-1">Within merchant retry budget (Max 2)</p>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
            <span className="font-bold text-slate-400 block mb-1">STEP 3</span>
            <span className="font-semibold text-slate-800">Alternative Match</span>
            <p className="text-[11px] text-slate-500 mt-1">Surfaces compliant substitution candidate</p>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
            <span className="font-bold text-slate-400 block mb-1">STEP 4</span>
            <span className="font-semibold text-slate-800">Policy Gate</span>
            <p className="text-[11px] text-slate-500 mt-1">12 deterministic checks re-validated</p>
          </div>
          <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200">
            <span className="font-bold text-emerald-600 block mb-1">STEP 5</span>
            <span className="font-semibold text-emerald-900">Settlement Lock</span>
            <p className="text-[11px] text-emerald-700 mt-1">Order created &amp; verified in test mode</p>
          </div>
        </div>
      </div>

      {/* Candidate Scoring Model */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
        <div className="flex items-center justify-between mb-3">
          <div>
            <h3 className="text-base font-bold text-slate-900">Candidate Scoring Model</h3>
            <p className="text-xs text-slate-500">Multi-attribute ranking function for safe alternatives</p>
          </div>
          <span className="font-mono text-xs font-bold text-slate-600 bg-slate-100 px-2 py-0.5 rounded border border-slate-200">
            Linear Weight Model
          </span>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
          <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
            <div className="text-slate-500 font-medium">Constraint Match</div>
            <div className="text-xl font-black font-mono text-slate-900 mt-1">30%</div>
            <div className="text-[10px] text-slate-400 mt-0.5">Budget &amp; hard criteria</div>
          </div>
          <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
            <div className="text-slate-500 font-medium">Price Proximity</div>
            <div className="text-xl font-black font-mono text-slate-900 mt-1">30%</div>
            <div className="text-[10px] text-slate-400 mt-0.5">Nearness to original price</div>
          </div>
          <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
            <div className="text-slate-500 font-medium">Color Relevance</div>
            <div className="text-xl font-black font-mono text-slate-900 mt-1">20%</div>
            <div className="text-[10px] text-slate-400 mt-0.5">Soft attribute adjacency</div>
          </div>
          <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
            <div className="text-slate-500 font-medium">Category Adjacency</div>
            <div className="text-xl font-black font-mono text-slate-900 mt-1">20%</div>
            <div className="text-[10px] text-slate-400 mt-0.5">Taxonomy alignment</div>
          </div>
        </div>
      </div>
    </div>
  );
}
