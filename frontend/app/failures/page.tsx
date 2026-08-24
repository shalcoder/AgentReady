'use client';

import { useEffect, useState } from 'react';
import {
  AlertTriangle,
  HelpCircle,
  Wrench,
  Layers,
  Search,
  Filter,
} from 'lucide-react';
import { StatusBadge } from '@/components/StatusBadge';
import { fetchFailures, FailureItem } from '@/lib/api';

const TAXONOMY_DEFINITIONS = [
  { code: 'DISCOVERY_FAILURE', name: 'Discovery Failure', desc: 'Product exists in database but could not be surfaced by search tool', hint: 'Add full-text search indexing and ensure category/brand fields are structured.' },
  { code: 'CONSTRAINT_FAILURE', name: 'Constraint Failure', desc: 'No variant satisfied all hard buyer constraints (budget, size, color)', hint: 'Expose size/color dimensions as structured attributes in attributes_json.' },
  { code: 'CATALOG_FAILURE', name: 'Catalog Data Failure', desc: 'Catalog data missing, malformed, or unstructured prose', hint: 'Convert unstructured description text into key-value attribute pairs.' },
  { code: 'VARIANT_FAILURE', name: 'Variant Structuring Failure', desc: 'Variant dimensions not exposed as typed fields', hint: 'Expose variant-level size/color/material as typed JSONB fields.' },
  { code: 'INVENTORY_FAILURE', name: 'Inventory Mismatch', desc: 'Product shown as available in catalog but actually OOS at checkout', hint: 'Expose real-time variant-level inventory sync.' },
  { code: 'PRICE_FAILURE', name: 'Price Drift Failure', desc: 'Catalog price differed from checkout/payment gate live price', hint: 'Ensure catalog prices update synchronously with checkout pricing engine.' },
  { code: 'POLICY_FAILURE', name: 'Policy Violation', desc: 'Order proposal violated active merchant policy limits', hint: 'Review and calibrate policy max_order_value or return window limits.' },
  { code: 'CHECKOUT_FAILURE', name: 'Checkout Obstacle', desc: 'Checkout required human-only interactions (CAPTCHA, popup)', hint: 'Provide direct AI-executable checkout endpoint via API.' },
  { code: 'AUTHORIZATION_FAILURE', name: 'Authorization Failure', desc: 'Buyer authorization insufficient or expired', hint: 'Increase buyer session spending limit or extend expiry duration.' },
  { code: 'PAYMENT_FAILURE', name: 'Payment Execution Failure', desc: 'Payment gateway rejected transaction or failed execution', hint: 'Verify Razorpay test credentials and webhook signatures.' },
  { code: 'EXTERNAL_API_FAILURE', name: 'External API Error', desc: 'Third-party API downtime or network timeout', hint: 'Implement circuit breaker and exponential backoff retry.' },
  { code: 'DUPLICATE_OPERATION', name: 'Idempotency Collision', desc: 'Duplicate transaction attempt with same idempotency key', hint: 'Expected behavior: return existing order rather than failing.' },
  { code: 'AGENT_FAILURE', name: 'AI Reasoning Failure', desc: 'LLM made hallucinated tool call or invalid state jump', hint: 'Refine system prompt constraints and Pydantic output validation.' },
  { code: 'SYSTEM_FAILURE', name: 'System / Infrastructure Error', desc: 'Internal database error or unhandled backend exception', hint: 'Check server error logs and database connection pool.' },
];

export default function FailuresPage() {
  const [failures, setFailures] = useState<FailureItem[]>([]);
  const [selectedCode, setSelectedCode] = useState<string>('ALL');
  const [loading, setLoading] = useState(true);

  async function loadFailures() {
    setLoading(true);
    try {
      const data = await fetchFailures();
      setFailures(data.failures || []);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadFailures();
  }, []);

  const filtered = failures.filter((f) => {
    if (selectedCode === 'ALL') return true;
    return f.failure_code === selectedCode;
  });

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-white tracking-tight flex items-center gap-2.5">
          <AlertTriangle className="w-7 h-7 text-amber-400" />
          Failure Taxonomy & Friction Diagnostics
        </h1>
        <p className="text-sm text-slate-400 mt-1">
          Agent B classifies journey drop-offs across the 14-item standard failure taxonomy to guide autonomous catalog healing.
        </p>
      </div>

      {/* 14 Taxonomy Cards Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
        {TAXONOMY_DEFINITIONS.map((tax) => {
          const count = failures.filter((f) => f.failure_code === tax.code).length;
          const isSelected = selectedCode === tax.code;

          return (
            <div
              key={tax.code}
              onClick={() => setSelectedCode(isSelected ? 'ALL' : tax.code)}
              className={`p-4 rounded-xl border cursor-pointer transition-all ${
                isSelected
                  ? 'bg-amber-950/40 border-amber-500/50 shadow-md'
                  : 'bg-[#131B2E] border-[#1E293B] hover:border-slate-700'
              }`}
            >
              <div className="flex items-center justify-between mb-2">
                <span className="font-mono text-[10px] uppercase font-bold text-amber-400 px-2 py-0.5 rounded bg-amber-500/10 border border-amber-500/20">
                  {tax.code}
                </span>
                <span className="text-xs font-mono font-bold text-slate-300">
                  {count} cases
                </span>
              </div>
              <h4 className="font-semibold text-white text-xs mb-1">{tax.name}</h4>
              <p className="text-[11px] text-slate-400 leading-relaxed mb-3">{tax.desc}</p>
              <div className="p-2 rounded-lg bg-[#0B0F19] border border-slate-800 text-[10px] text-emerald-400 flex items-start gap-1.5">
                <Wrench className="w-3 h-3 shrink-0 text-emerald-400 mt-0.5" />
                <span>{tax.hint}</span>
              </div>
            </div>
          );
        })}
      </div>

      {/* Filtered Incidents Table */}
      <div className="p-6 rounded-2xl bg-[#131B2E] border border-[#1E293B] space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="font-semibold text-white">
            Recorded Failure Incidents ({filtered.length})
            {selectedCode !== 'ALL' && (
              <span className="ml-2 text-xs text-amber-400 font-mono">
                [Filtered: {selectedCode}]
              </span>
            )}
          </h3>
          {selectedCode !== 'ALL' && (
            <button
              onClick={() => setSelectedCode('ALL')}
              className="text-xs text-indigo-400 hover:underline"
            >
              Clear Filter
            </button>
          )}
        </div>

        {filtered.length === 0 ? (
          <div className="text-center py-8 text-slate-500 text-xs">
            No incidents recorded for the selected taxonomy category.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs text-slate-300">
              <thead className="border-b border-[#1E293B] text-[11px] font-semibold text-slate-400 uppercase tracking-wider">
                <tr>
                  <th className="py-3 px-3">Taxonomy Code</th>
                  <th className="py-3 px-3">Step / Trigger</th>
                  <th className="py-3 px-3">Detail</th>
                  <th className="py-3 px-3">Evidence Payload</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1E293B]">
                {filtered.map((f) => (
                  <tr key={f.id} className="hover:bg-[#1E293B]/40">
                    <td className="py-3 px-3 font-mono font-bold text-amber-400">{f.failure_code}</td>
                    <td className="py-3 px-3 text-slate-400">{f.step || 'JOURNEY'}</td>
                    <td className="py-3 px-3 text-slate-300">{f.failure_detail || 'Standard friction point'}</td>
                    <td className="py-3 px-3">
                      <pre className="p-1.5 rounded bg-[#0B0F19] text-[10px] text-slate-400 max-w-xs truncate overflow-x-auto">
                        {JSON.stringify(f.evidence || {})}
                      </pre>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
