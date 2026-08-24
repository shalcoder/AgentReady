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
      const data = await fetchAuditEvents(100);
      setEvents(data.events || []);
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
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight flex items-center gap-2.5">
            <ShieldCheck className="w-7 h-7 text-emerald-400" />
            Tamper-Evident Audit Trail
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Every financial state transition and governance grant produces an append-only SHA-256 hash-chained audit record.
          </p>
        </div>

        <button
          onClick={handleVerifyChain}
          disabled={verifying}
          className="px-5 py-2.5 rounded-xl bg-gradient-to-r from-emerald-600 to-indigo-600 hover:from-emerald-500 hover:to-indigo-500 text-white text-xs font-semibold flex items-center gap-2 shadow-lg shadow-emerald-900/20 transition-all disabled:opacity-50"
        >
          {verifying ? (
            <>
              <div className="w-3.5 h-3.5 border-2 border-white/20 border-t-white rounded-full animate-spin" />
              Verifying Chain...
            </>
          ) : (
            <>
              <Lock className="w-3.5 h-3.5" />
              Verify Chain Integrity
            </>
          )}
        </button>
      </div>

      {/* Verification Status Banner */}
      {verificationResult && (
        <div className={`p-4 rounded-2xl border flex items-center justify-between transition-all ${
          verificationResult.valid
            ? 'bg-emerald-950/40 border-emerald-500/40 text-emerald-300'
            : 'bg-rose-950/40 border-rose-500/40 text-rose-300'
        }`}>
          <div className="flex items-center gap-3">
            {verificationResult.valid ? (
              <CheckCircle2 className="w-5 h-5 text-emerald-400 shrink-0" />
            ) : (
              <AlertCircle className="w-5 h-5 text-rose-400 shrink-0" />
            )}
            <div>
              <div className="font-bold text-sm">
                {verificationResult.valid ? 'Audit Chain Valid — 100% Cryptographic Integrity' : 'Integrity Failure Detected!'}
              </div>
              <div className="text-xs opacity-80 mt-0.5">
                {verificationResult.valid
                  ? 'All SHA-256 previous_hash links verified back to GENESIS_0000000000000000.'
                  : `Broken chain link: ${verificationResult.error}`}
              </div>
            </div>
          </div>
          <span className="text-xs font-mono font-bold px-3 py-1 rounded-full bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
            SHA-256 VERIFIED
          </span>
        </div>
      )}

      {/* Hash Chained Event Timeline */}
      <div className="space-y-4">
        <h3 className="font-semibold text-white">Event Chain ({events.length} Blocks)</h3>

        {events.length === 0 ? (
          <div className="p-8 rounded-2xl bg-[#131B2E] border border-[#1E293B] text-center text-slate-400 text-sm">
            No audit events recorded yet. Run a journey in the Buyer Lab or Benchmark Suite.
          </div>
        ) : (
          <div className="space-y-4">
            {events.map((evt, idx) => (
              <div
                key={evt.id}
                className="p-5 rounded-2xl bg-[#131B2E] border border-[#1E293B] hover:border-slate-700 transition-all space-y-3 relative"
              >
                <div className="flex items-center justify-between border-b border-[#1E293B] pb-3">
                  <div className="flex items-center gap-3">
                    <span className="font-mono text-xs font-bold text-indigo-400 px-2 py-0.5 rounded bg-indigo-500/10 border border-indigo-500/20">
                      Block #{evt.sequence}
                    </span>
                    <span className="text-sm font-bold text-white">{evt.event_type}</span>
                    <span className="text-xs text-slate-400">by <strong className="text-slate-300">{evt.actor}</strong></span>
                  </div>
                  <span className="text-xs text-slate-500 font-mono">{evt.created_at}</span>
                </div>

                {/* Hash Details */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-[11px] font-mono">
                  <div className="p-2.5 rounded-lg bg-[#0B0F19] border border-slate-800 space-y-1">
                    <span className="text-slate-500 uppercase text-[9px] font-bold">Event SHA-256 Hash</span>
                    <div className="text-emerald-400 truncate font-semibold">{evt.event_hash}</div>
                  </div>

                  <div className="p-2.5 rounded-lg bg-[#0B0F19] border border-slate-800 space-y-1">
                    <span className="text-slate-500 uppercase text-[9px] font-bold flex items-center gap-1">
                      <LinkIcon className="w-2.5 h-2.5 text-slate-400" />
                      Previous Hash Link
                    </span>
                    <div className="text-indigo-400 truncate">{evt.previous_hash || 'GENESIS_0000000000000000'}</div>
                  </div>
                </div>

                {/* Payload */}
                {evt.payload && (
                  <pre className="p-2.5 rounded-lg bg-[#070A11] border border-slate-900 text-[10px] text-slate-300 overflow-x-auto max-h-32">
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
