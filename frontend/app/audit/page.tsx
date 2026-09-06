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
import { fetchAuditEvents, verifyAuditChain, AuditEventItem, AuditVerifyResult } from '@/lib/api';

export default function AuditPage() {
  const [events, setEvents] = useState<AuditEventItem[]>([]);
  const [verificationResult, setVerificationResult] = useState<AuditVerifyResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [verifying, setVerifying] = useState(false);

  async function loadData() {
    setLoading(true);
    try {
      const [data, verifyRes] = await Promise.all([
        fetchAuditEvents(500),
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

  const [actionLoading, setActionLoading] = useState(false);

  async function handleTamperDemo() {
    setActionLoading(true);
    try {
      const { tamperAuditChain } = await import('@/lib/api');
      await tamperAuditChain();
      const res = await verifyAuditChain();
      setVerificationResult(res);
      const data = await fetchAuditEvents(500);
      setEvents(data.events || []);
    } catch (err) {
      console.error(err);
    } finally {
      setActionLoading(false);
    }
  }

  async function handleRestoreDemo() {
    setActionLoading(true);
    try {
      const { restoreAuditChain } = await import('@/lib/api');
      await restoreAuditChain();
      const res = await verifyAuditChain();
      setVerificationResult(res);
      const data = await fetchAuditEvents(500);
      setEvents(data.events || []);
    } catch (err) {
      console.error(err);
    } finally {
      setActionLoading(false);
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
            Sequential SHA-256 hash-chained financial records. Every checkout state change and invariant check is cryptographically linked.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={handleTamperDemo}
            disabled={verifying || actionLoading}
            className="px-4 py-2.5 rounded-xl bg-amber-50 hover:bg-amber-100 border border-amber-200 text-amber-900 text-xs font-bold flex items-center gap-1.5 transition-all disabled:opacity-50"
            title="Simulate attacker altering a block payload directly in database"
          >
            <AlertCircle className="w-3.5 h-3.5 text-amber-600" />
            <span>Simulate Tamper</span>
          </button>

          <button
            onClick={handleRestoreDemo}
            disabled={verifying || actionLoading}
            className="px-4 py-2.5 rounded-xl bg-slate-100 hover:bg-slate-200 border border-slate-300 text-slate-800 text-xs font-bold flex items-center gap-1.5 transition-all disabled:opacity-50"
            title="Restore pristine authentic audit chain"
          >
            <RefreshCw className={`w-3.5 h-3.5 text-slate-600 ${actionLoading ? 'animate-spin' : ''}`} />
            <span>Restore Demo Chain</span>
          </button>

          <button
            onClick={handleVerifyChain}
            disabled={verifying || actionLoading}
            className="px-5 py-2.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-xs font-bold flex items-center gap-2 shadow-sm hover:shadow-glow-indigo transition-all disabled:opacity-50"
          >
            {verifying ? (
              <>
                <div className="w-3.5 h-3.5 border-2 border-white/20 border-t-white rounded-full animate-spin" />
                <span>Verifying Hashes...</span>
              </>
            ) : (
              <>
                <Lock className="w-3.5 h-3.5 text-indigo-300" />
                <span>Verify Chain Integrity</span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* Deterministic Verification State Card */}
      {verificationResult && (
        <div className={`p-6 rounded-2xl border transition-all ${
          verificationResult.valid
            ? 'bg-emerald-50/90 border-emerald-300 text-emerald-950 shadow-sm'
            : 'bg-rose-50/90 border-rose-300 text-rose-950 shadow-sm'
        }`}>
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-200/60">
            <div className="flex items-center gap-3">
              {verificationResult.valid ? (
                <div className="p-2 rounded-xl bg-emerald-100 text-emerald-700">
                  <CheckCircle2 className="w-6 h-6" />
                </div>
              ) : (
                <div className="p-2 rounded-xl bg-rose-100 text-rose-700">
                  <AlertCircle className="w-6 h-6" />
                </div>
              )}
              <div>
                <h3 className="font-extrabold text-base tracking-tight">
                  {verificationResult.valid ? 'CHAIN STATUS: VERIFIED' : 'CHAIN STATUS: INVALID'}
                </h3>
                <p className="text-xs font-medium opacity-80 mt-0.5">
                  {verificationResult.valid
                    ? 'All sequential SHA-256 hashes match cryptographic payload signatures. 0 broken links.'
                    : 'Cryptographic anomaly detected. Payload signature does not match recorded block hash.'}
                </p>
              </div>
            </div>

            <span className={`self-start sm:self-auto text-xs font-mono font-black px-3.5 py-1.5 rounded-full border tracking-wide ${
              verificationResult.valid
                ? 'bg-emerald-100 text-emerald-900 border-emerald-300'
                : 'bg-rose-100 text-rose-900 border-rose-300'
            }`}>
              {verificationResult.valid ? 'CHAIN VERIFIED ✓' : 'CHAIN INVALID ✕'}
            </span>
          </div>

          {/* Verification Metrics Breakdown */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mt-4 text-xs font-mono">
            <div className="bg-white/80 border border-slate-200/80 rounded-xl p-3">
              <span className="text-[10px] uppercase font-bold text-slate-400 font-sans">Audit Events</span>
              <p className="text-sm font-extrabold text-slate-900 mt-0.5">
                {verificationResult.total_events ?? events.length}
              </p>
            </div>
            <div className="bg-white/80 border border-slate-200/80 rounded-xl p-3">
              <span className="text-[10px] uppercase font-bold text-slate-400 font-sans">Hashes Valid</span>
              <p className={`text-sm font-extrabold mt-0.5 ${verificationResult.valid ? 'text-emerald-700' : 'text-amber-700'}`}>
                {verificationResult.verified_hashes ?? (verificationResult.valid ? events.length : events.length - 1)} / {verificationResult.total_events ?? events.length}
              </p>
            </div>
            <div className="bg-white/80 border border-slate-200/80 rounded-xl p-3">
              <span className="text-[10px] uppercase font-bold text-slate-400 font-sans">Broken Links</span>
              <p className={`text-sm font-extrabold mt-0.5 ${verificationResult.valid ? 'text-emerald-700' : 'text-rose-700'}`}>
                {verificationResult.broken_links ?? (verificationResult.valid ? 0 : 1)}
              </p>
            </div>
            <div className="bg-white/80 border border-slate-200/80 rounded-xl p-3">
              <span className="text-[10px] uppercase font-bold text-slate-400 font-sans">Genesis Anchor</span>
              <p className="text-[11px] font-bold text-indigo-700 mt-0.5 truncate" title="GENESIS_0000000000000000">
                GENESIS_0000…
              </p>
            </div>
          </div>

          {!verificationResult.valid && (
            <div className="mt-4 p-4 rounded-xl bg-white border-2 border-rose-300 space-y-3">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-2 border-b border-rose-100">
                <span className="font-extrabold text-xs text-rose-800 uppercase tracking-wide">
                  Cryptographic Anomaly Detected · Broken Hash Link
                </span>
                <button
                  onClick={handleRestoreDemo}
                  disabled={actionLoading}
                  className="px-3.5 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-700 text-white font-bold text-xs shrink-0 shadow-xs transition-all"
                >
                  Restore Demo Chain
                </button>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs font-mono">
                <div className="p-3 rounded-lg bg-rose-50 border border-rose-200">
                  <span className="text-[10px] uppercase font-bold text-rose-600 font-sans block">Broken Link</span>
                  <p className="font-extrabold text-rose-900 mt-0.5 text-sm">
                    {verificationResult.broken_details?.broken_link || 'Block #1 → #2'}
                  </p>
                </div>
                <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200">
                  <span className="text-[10px] uppercase font-bold text-emerald-700 font-sans block">Expected Hash</span>
                  <p className="font-bold text-emerald-800 mt-0.5 truncate" title={verificationResult.broken_details?.expected_hash || '8a93…'}>
                    {verificationResult.broken_details?.expected_hash || '8a93d04f…'}
                  </p>
                </div>
                <div className="p-3 rounded-lg bg-rose-50 border border-rose-200">
                  <span className="text-[10px] uppercase font-bold text-rose-600 font-sans block">Received Hash</span>
                  <p className="font-bold text-rose-800 mt-0.5 truncate" title={verificationResult.broken_details?.received_hash || '02bc…'}>
                    {verificationResult.broken_details?.received_hash || '02bca81e…'}
                  </p>
                </div>
              </div>

              {verificationResult.error && (
                <p className="text-[11px] text-slate-600 font-mono pt-1">
                  <strong>Verification Engine:</strong> {verificationResult.error}
                </p>
              )}
            </div>
          )}
        </div>
      )}


      {/* Hash Chained Event Timeline */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="font-bold text-slate-900 text-base">
            Event Chain — {verificationResult?.total_events ?? events.length} Audit Events
          </h3>
          <span className="text-xs text-slate-500 font-mono">Sequential SHA-256 append-only ledger</span>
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
