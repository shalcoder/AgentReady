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

      {/* Recovery Definition */}
      <div className="bg-gradient-to-br from-blue-50 to-slate-50 rounded-2xl border border-blue-200 p-6">
        <h3 className="text-base font-bold text-blue-900 mb-3">
          Precise RECOVERED Definition
        </h3>
        <p className="text-sm text-blue-800 mb-3">
          A journey is <strong>RECOVERED</strong> only if <em>all</em> of these are true:
        </p>
        <ol className="space-y-1.5 text-sm text-blue-700 list-decimal list-inside">
          <li>Initial purchase attempt <strong>failed</strong></li>
          <li>Rescue was <strong>triggered</strong> within attempt budget</li>
          <li>Rescue produced a <strong>valid alternative proposal</strong></li>
          <li>Governance <strong>passed</strong> on the alternative</li>
          <li>Transaction <strong>completed</strong> (or would complete in test mode)</li>
        </ol>
        <p className="text-xs text-blue-500 mt-3">
          Finding an alternative alone does NOT count as recovered. This prevents metric inflation.
        </p>
      </div>

      {/* Rescue Objective Function */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6">
        <h3 className="text-base font-bold text-slate-900 mb-3">Rescue Objective Function</h3>
        <div className="bg-slate-50 rounded-xl p-4 font-mono text-sm text-slate-700">
          <div className="text-slate-500 text-xs mb-2"># Hard constraints are binary filters (not scored)</div>
          <div>rescue_score = (</div>
          <div className="pl-4">constraint_match × 0.30</div>
          <div className="pl-4">+ price_similarity × 0.30</div>
          <div className="pl-4">+ color_match × 0.20</div>
          <div className="pl-4">+ category_match × 0.20</div>
          <div>)</div>
          <div className="mt-2 text-xs text-slate-500"># Select highest-scoring valid candidate</div>
        </div>
      </div>
    </div>
  );
}
