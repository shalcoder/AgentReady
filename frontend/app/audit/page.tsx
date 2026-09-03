'use client';

import { useEffect, useState } from 'react';
import {
  ShieldCheck,
  CheckCircle2,
  AlertCircle,
  Link as LinkIcon,
  RefreshCw,
  Search,
  Lock,
} from 'lucide-react';
import { StatusBadge } from '@/components/StatusBadge';
import { fetchAuditEvents, verifyAuditChain, AuditEventItem } from '@/lib/api';

export default function AuditPage() {
  const [events, setEvents] = useState<AuditEventItem[]>([]);
  const [verificationResult, setVerificationResult] = useState<{ valid: boolean; error: string | null } | null>(null);
  const [loading, setLoading] = useState(true);
  const [verifying, setVerifying] = useState(false);

  async function loadData() {
    setLoading(true);
    try {
      const [data, verifyRes] = await Promise.all([
        fetchAuditEvents(100),
        verifyAuditChain().catch(() => null),
      ]);
      setEvents(data.events || []);
      if (verifyRes) setVerificationResult(verifyRes);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
  }, []);

  async function handleVerifyChain() {
    setVerifying(true);
    try {
      const res = await verifyAuditChain();
      setVerificationResult(res);
    } catch (err) {
      console.error(err);
    } finally {
      setVerifying(false);
    }
  }

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-200 pb-6">
        <div>
          <h1 className="text-3xl font-extrabold text-slate-900 tracking-tight flex items-center gap-2.5">
            <ShieldCheck className="w-8 h-8 text-emerald-600" />
            Tamper-Evident SHA-256 Audit Trail
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Every financial state transition and governance grant produces an append-only SHA-256 hash-chained audit record.
          </p>
        </div>

        <button
          onClick={handleVerifyChain}
          disabled={verifying}
          className="px-6 py-3 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-xs font-bold flex items-center gap-2 shadow-sm hover:shadow-neon-cyan transition-all disabled:opacity-50"
        >
          {verifying ? (
            <>
              <div className="w-3.5 h-3.5 border-2 border-white/20 border-t-white rounded-full animate-spin" />
              <span>Verifying Cryptographic Links...</span>
            </>
          ) : (
            <>
              <Lock className="w-3.5 h-3.5 text-neon-cyan" />
              <span>Verify Chain Integrity</span>
            </>
          )}
        </button>
      </div>

      {/* Verification Status Banner */}
      {verificationResult && (
        <div className={`p-5 rounded-2xl border flex items-center justify-between transition-all ${
          verificationResult.valid
            ? 'bg-emerald-50 border-emerald-300 text-emerald-900 shadow-sm'
            : 'bg-rose-50 border-rose-300 text-rose-900 shadow-sm'
        }`}>
          <div className="flex items-center gap-3">
            {verificationResult.valid ? (
              <CheckCircle2 className="w-6 h-6 text-emerald-600 shrink-0" />
            ) : (
              <AlertCircle className="w-6 h-6 text-rose-600 shrink-0" />
            )}
            <div>
              <div className="font-extrabold text-sm">
                {verificationResult.valid ? 'Audit Chain 100% Valid — Cryptographic Integrity Confirmed' : 'Integrity Failure Detected!'}
              </div>
              <div className="text-xs opacity-90 mt-0.5 font-medium">
                {verificationResult.valid
                  ? 'All SHA-256 previous_hash links verified back to GENESIS_0000000000000000.'
                  : `Broken chain link: ${verificationResult.error}`}
              </div>
            </div>
          </div>
          <span className="text-xs font-mono font-bold px-3 py-1 rounded-full bg-emerald-100 text-emerald-800 border border-emerald-300">
            SHA-256 VERIFIED ✓
          </span>
        </div>
      )}

      {/* Hash Chained Event Timeline */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="font-bold text-slate-900 text-base">Event Chain ({events.length} Blocks)</h3>
          <span className="text-xs text-slate-500 font-mono">Algorithm: Hash_n = SHA-256(Event_n + Hash_n-1)</span>
        </div>

        {events.length === 0 ? (
          <div className="p-8 rounded-2xl bg-white border border-slate-200 text-center text-slate-500 text-sm shadow-sm">
            No audit events recorded yet. Run a journey in the Buyer Lab or Benchmark Suite.
          </div>
        ) : (
          <div className="space-y-4">
            {events.map((evt) => (
              <div
                key={evt.id}
                className="p-6 rounded-2xl bg-white border border-slate-200 hover:shadow-md transition-all space-y-3 relative shadow-2xs"
              >
                <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                  <div className="flex items-center gap-3">
                    <span className="font-mono text-xs font-bold text-indigo-700 px-2 py-0.5 rounded bg-indigo-50 border border-indigo-200">
                      Block #{evt.sequence}
                    </span>
                    <span className="text-sm font-extrabold text-slate-900">{evt.event_type}</span>
                    <span className="text-xs text-slate-500">by <strong className="text-slate-800">{evt.actor}</strong></span>
                  </div>
                  <span className="text-xs text-slate-400 font-mono">{evt.created_at}</span>
                </div>

                {/* Hash Details */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-[11px] font-mono">
                  <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
                    <span className="text-slate-500 uppercase text-[9px] font-bold">Event SHA-256 Hash</span>
                    <div className="text-emerald-700 truncate font-bold">{evt.event_hash}</div>
                  </div>

                  <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
                    <span className="text-slate-500 uppercase text-[9px] font-bold flex items-center gap-1">
                      <LinkIcon className="w-2.5 h-2.5 text-slate-500" />
                      Previous Hash Link
                    </span>
                    <div className="text-indigo-700 truncate font-semibold">{evt.previous_hash || 'GENESIS_0000000000000000'}</div>
                  </div>
                </div>

                {/* Payload */}
                {evt.payload && (
                  <pre className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-[10px] font-mono text-slate-700 overflow-x-auto max-h-32">
                    {JSON.stringify(evt.payload, null, 2)}
                  </pre>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
