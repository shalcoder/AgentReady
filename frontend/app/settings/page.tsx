'use client';

import { useEffect, useState } from 'react';
import {
  Settings as SettingsIcon,
  ShieldCheck,
  Zap,
  Save,
  CheckCircle2,
  Lock,
  KeyRound,
  RefreshCw,
} from 'lucide-react';
import { fetchPolicy, updatePolicy } from '@/lib/api';

export default function SettingsPage() {
  const [maxOrderRupees, setMaxOrderRupees] = useState(100000);
  const [minOrderRupees, setMinOrderRupees] = useState(1);
  const [maxDiscountPercent, setMaxDiscountPercent] = useState(10);
  const [returnWindowDays, setReturnWindowDays] = useState(30);
  const [allowIndividual, setAllowIndividual] = useState(true);
  const [allowEnterprise, setAllowEnterprise] = useState(true);
  const [allowSubstitution, setAllowSubstitution] = useState(true);
  const [maxPriceDeltaPct, setMaxPriceDeltaPct] = useState(5);
  const [deliveryToleranceDays, setDeliveryToleranceDays] = useState(3);
  const [savedSuccess, setSavedSuccess] = useState(false);
  const [saving, setSaving] = useState(false);
  const [policyVersion, setPolicyVersion] = useState<number>(1);
  const [policyCreatedAt, setPolicyCreatedAt] = useState<string | null>(null);
  const [changedBy, setChangedBy] = useState<string>('merchant_admin');
  const [effectiveScope, setEffectiveScope] = useState<string>('Effective for new journeys only');

  useEffect(() => {
    async function load() {
      try {
        const p = await fetchPolicy('m-test-1');
        if (p) {
          if (p.version) setPolicyVersion(p.version);
          if (p.created_at) setPolicyCreatedAt(p.created_at);
          if (p.changed_by) setChangedBy(p.changed_by);
          if (p.effective_scope) setEffectiveScope(p.effective_scope);
          setMaxOrderRupees(Math.floor((p.max_order_value_minor || 10000000) / 100));
          setMinOrderRupees(Math.floor((p.min_order_value_minor || 100) / 100));
          setReturnWindowDays(p.return_policy_json?.return_window_days || 30);
          if (p.allow_substitution !== undefined) setAllowSubstitution(p.allow_substitution);
          if (p.max_substitution_price_delta_pct !== undefined) setMaxPriceDeltaPct(p.max_substitution_price_delta_pct);
          if (p.delivery_tolerance_days !== undefined) setDeliveryToleranceDays(p.delivery_tolerance_days);
        }
      } catch (err) {
        console.error(err);
      }
    }
    load();
  }, []);

  async function handleSave() {
    setSaving(true);
    setSavedSuccess(false);
    try {
      const allowed = [];
      if (allowIndividual) allowed.push('individual');
      if (allowEnterprise) allowed.push('enterprise');

      const res = await updatePolicy('m-test-1', {
        max_order_value_minor: maxOrderRupees * 100,
        min_order_value_minor: minOrderRupees * 100,
        max_discount_percent: maxDiscountPercent,
        allow_substitution: allowSubstitution,
        max_substitution_price_delta_pct: maxPriceDeltaPct,
        delivery_tolerance_days: deliveryToleranceDays,
        allowed_buyer_types: allowed,
        return_policy_json: {
          return_allowed: true,
          return_window_days: returnWindowDays,
          conditions: ['unopened'],
        },
      });
      if (res?.version) {
        setPolicyVersion(res.version);
        setPolicyCreatedAt(new Date().toISOString());
      }
      setSavedSuccess(true);
      setTimeout(() => setSavedSuccess(false), 3000);
    } catch (err) {
      console.error(err);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-8 max-w-4xl">
      <div className="border-b border-slate-200 pb-6">
        <h1 className="text-3xl font-extrabold text-slate-900 tracking-tight flex items-center gap-2.5">
          <SettingsIcon className="w-8 h-8 text-indigo-600" />
          Settings & Merchant Policy Manager
        </h1>
        <p className="text-sm text-slate-600 mt-1">
          Calibrate deterministic governance policies, verify Razorpay test credentials, and configure AI runtime bounds.
        </p>
      </div>

      {/* Razorpay Invariant Badge */}
      <div className="p-6 rounded-2xl bg-emerald-50 border border-emerald-200 shadow-xs space-y-2">
        <div className="flex items-center gap-2.5 text-emerald-900 font-extrabold text-sm">
          <ShieldCheck className="w-5 h-5 text-emerald-600" />
          <span>Zero-Real-Money Safety Invariant Active</span>
        </div>
        <p className="text-xs text-slate-700 leading-relaxed font-medium">
          The backend enforces at boot time that <code className="font-mono font-bold text-emerald-800 bg-white px-1.5 py-0.5 rounded border border-emerald-200">RAZORPAY_KEY_ID</code> starts with <code className="font-mono font-bold text-emerald-800 bg-white px-1.5 py-0.5 rounded border border-emerald-200">rzp_test_</code>. Any non-test key crashes the process immediately. No real currency can ever move through this platform.
        </p>
      </div>

      {/* Executive Operational Policy Bounds Card */}
      <div className="p-6 rounded-2xl bg-slate-900 text-white shadow-sm space-y-4 border border-slate-800">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-800 pb-3">
          <div>
            <span className="text-[10px] font-mono uppercase tracking-widest text-indigo-400 font-bold">
              Current Deterministic Constraints (Policy v{policyVersion})
            </span>
            <h3 className="text-base font-extrabold text-white mt-0.5">
              Active Commercial Operational Bounds
            </h3>
          </div>
          <span className="self-start sm:self-auto text-[10px] font-mono text-emerald-400 font-bold bg-emerald-950/70 border border-emerald-800/40 px-3 py-1 rounded-full">
            ENFORCED ON EVERY AI TRANSACTION
          </span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-center">
          <div className="bg-slate-800/80 p-3 rounded-xl border border-slate-700/80">
            <span className="text-[10px] text-slate-400 uppercase font-semibold block">Max Purchase</span>
            <span className="text-base font-black font-mono text-white mt-1 block">
              ₹{maxOrderRupees.toLocaleString('en-IN')}
            </span>
            <span className="text-[9px] text-slate-400 block mt-0.5">Ceiling cap</span>
          </div>
          <div className="bg-slate-800/80 p-3 rounded-xl border border-slate-700/80">
            <span className="text-[10px] text-slate-400 uppercase font-semibold block">Max Discount</span>
            <span className="text-base font-black font-mono text-white mt-1 block">
              {maxDiscountPercent}%
            </span>
            <span className="text-[9px] text-slate-400 block mt-0.5">Promotion limit</span>
          </div>
          <div className="bg-slate-800/80 p-3 rounded-xl border border-slate-700/80">
            <span className="text-[10px] text-slate-400 uppercase font-semibold block">Return Window</span>
            <span className="text-base font-black font-mono text-white mt-1 block">
              {returnWindowDays} Days
            </span>
            <span className="text-[9px] text-slate-400 block mt-0.5">Unopened items</span>
          </div>
          <div className="bg-slate-800/80 p-3 rounded-xl border border-slate-700/80">
            <span className="text-[10px] text-slate-400 uppercase font-semibold block">Price Tolerance</span>
            <span className="text-base font-black font-mono text-white mt-1 block">
              ±{maxPriceDeltaPct}%
            </span>
            <span className="text-[9px] text-slate-400 block mt-0.5">Drift guard</span>
          </div>
          <div className="bg-slate-800/80 p-3 rounded-xl border border-slate-700/80">
            <span className="text-[10px] text-slate-400 uppercase font-semibold block">Delivery Tolerance</span>
            <span className="text-base font-black font-mono text-white mt-1 block">
              {deliveryToleranceDays} Days
            </span>
            <span className="text-[9px] text-slate-400 block mt-0.5">SLA buffer</span>
          </div>
        </div>

        <p className="text-[11px] text-slate-400 leading-relaxed text-center font-medium pt-1">
          These constraints govern every autonomous transaction proposal at the Governance Gate before payment execution.
          An AI buyer agent cannot bypass or negotiate beyond these limits under any circumstances.
        </p>
      </div>

      {/* Merchant Policy Controls */}
      <div className="p-7 rounded-2xl bg-white border border-slate-200 shadow-sm space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between border-b border-slate-100 pb-4 gap-3">
          <div>
            <div className="flex items-center gap-2.5 mb-1">
              <h3 className="font-bold text-slate-900 text-base">Merchant Commercial Policies</h3>
              <span className="px-2.5 py-0.5 rounded-full bg-indigo-50 border border-indigo-200 text-indigo-700 font-mono text-xs font-bold">
                Policy v{policyVersion}
              </span>
            </div>
            <p className="text-xs text-slate-500">
              Active since {policyCreatedAt ? new Date(policyCreatedAt).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '14:32'} · Changed by <span className="font-semibold text-slate-700">{changedBy}</span> · <span className="text-emerald-700 font-semibold">{effectiveScope}</span> (Audited via SHA-256)
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase mb-2">Max Order Value (₹)</label>
            <input
              type="number"
              value={maxOrderRupees}
              onChange={(e) => setMaxOrderRupees(parseInt(e.target.value) || 100000)}
              className="w-full px-4 py-2.5 rounded-xl bg-slate-50 border border-slate-300 text-sm text-slate-900 font-mono font-semibold focus:outline-none focus:border-indigo-600 focus:bg-white"
            />
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase mb-2">Min Order Value (₹)</label>
            <input
              type="number"
              value={minOrderRupees}
              onChange={(e) => setMinOrderRupees(parseInt(e.target.value) || 1)}
              className="w-full px-4 py-2.5 rounded-xl bg-slate-50 border border-slate-300 text-sm text-slate-900 font-mono font-semibold focus:outline-none focus:border-indigo-600 focus:bg-white"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase mb-2">Max Policy Discount (%)</label>
            <input
              type="number"
              min="0"
              max="100"
              value={maxDiscountPercent}
              onChange={(e) => setMaxDiscountPercent(parseInt(e.target.value) || 0)}
              className="w-full px-4 py-2.5 rounded-xl bg-slate-50 border border-slate-300 text-sm text-slate-900 font-mono font-semibold focus:outline-none focus:border-indigo-600 focus:bg-white"
            />
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase mb-2">Return Window (Days)</label>
            <input
              type="number"
              min="0"
              value={returnWindowDays}
              onChange={(e) => setReturnWindowDays(parseInt(e.target.value) || 7)}
              className="w-full px-4 py-2.5 rounded-xl bg-slate-50 border border-slate-300 text-sm text-slate-900 font-mono font-semibold focus:outline-none focus:border-indigo-600 focus:bg-white"
            />
          </div>
        </div>

        <div className="pt-2 border-t border-slate-100">
          <label className="block text-xs font-bold text-slate-700 uppercase mb-2">Commerce Rescue Controls</label>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-3">
            <div className="flex items-center gap-2 pt-2">
              <label className="flex items-center gap-2 cursor-pointer text-sm text-slate-800 font-medium">
                <input
                  type="checkbox"
                  checked={allowSubstitution}
                  onChange={(e) => setAllowSubstitution(e.target.checked)}
                  className="w-4 h-4 rounded accent-slate-900"
                />
                Allow Substitution
              </label>
            </div>
            <div>
              <label className="block text-[11px] font-bold text-slate-600 uppercase mb-1">Max Price Delta (%)</label>
              <input
                type="number"
                min="0"
                max="50"
                value={maxPriceDeltaPct}
                onChange={(e) => setMaxPriceDeltaPct(parseInt(e.target.value) || 0)}
                className="w-full px-3 py-2 rounded-xl bg-slate-50 border border-slate-300 text-xs text-slate-900 font-mono font-semibold focus:outline-none focus:border-indigo-600 focus:bg-white"
              />
            </div>
            <div>
              <label className="block text-[11px] font-bold text-slate-600 uppercase mb-1">Delivery Tolerance (Days)</label>
              <input
                type="number"
                min="0"
                max="14"
                value={deliveryToleranceDays}
                onChange={(e) => setDeliveryToleranceDays(parseInt(e.target.value) || 0)}
                className="w-full px-3 py-2 rounded-xl bg-slate-50 border border-slate-300 text-xs text-slate-900 font-mono font-semibold focus:outline-none focus:border-indigo-600 focus:bg-white"
              />
            </div>
          </div>
        </div>

        <div className="pt-2">
          <label className="block text-xs font-bold text-slate-700 uppercase mb-2">Allowed Buyer Types</label>
          <div className="flex items-center gap-6 text-sm text-slate-800 font-medium">
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={allowIndividual}
                onChange={(e) => setAllowIndividual(e.target.checked)}
                className="w-4 h-4 rounded accent-slate-900"
              />
              Individual Buyers
            </label>
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={allowEnterprise}
                onChange={(e) => setAllowEnterprise(e.target.checked)}
                className="w-4 h-4 rounded accent-slate-900"
              />
              Enterprise Buyers
            </label>
          </div>
        </div>

        <div className="pt-4 border-t border-slate-100 flex items-center justify-between">
          <button
            onClick={handleSave}
            disabled={saving}
            className="px-6 py-3 rounded-xl bg-slate-900 hover:bg-slate-800 text-white font-bold text-sm flex items-center gap-2 shadow-sm transition-all"
          >
            <Save className="w-4 h-4" />
            {saving ? 'Saving Policy...' : 'Save Policy Version'}
          </button>

          {savedSuccess && (
            <span className="text-xs text-emerald-700 bg-emerald-50 px-3 py-1 rounded-md border border-emerald-200 font-bold flex items-center gap-1.5">
              <CheckCircle2 className="w-4 h-4 text-emerald-600" />
              Policy Version Created & Deployed!
            </span>
          )}
        </div>
      </div>

      {/* Circuit Breakers & Policy Thresholds (Read-only) */}
      <div className="p-7 rounded-2xl bg-white border border-slate-200 shadow-sm space-y-4">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <h3 className="font-bold text-slate-900 text-base flex items-center gap-2">
            <Lock className="w-4 h-4 text-slate-600" />
            Deterministic Policy Limits
          </h3>
          <span className="text-xs text-slate-500 font-medium">Enforced Runtime Bounds</span>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
            <div className="text-slate-500 font-medium">Max Agent Steps</div>
            <div className="text-lg font-extrabold font-mono text-indigo-700 mt-1">12 Steps</div>
          </div>
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
            <div className="text-slate-500 font-medium">Max Tool Calls</div>
            <div className="text-lg font-extrabold font-mono text-indigo-700 mt-1">20 Calls</div>
          </div>
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
            <div className="text-slate-500 font-medium">Max Re-Plans</div>
            <div className="text-lg font-extrabold font-mono text-indigo-700 mt-1">3 Replans</div>
          </div>
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
            <div className="text-slate-500 font-medium">Step Timeout SLA</div>
            <div className="text-lg font-extrabold font-mono text-indigo-700 mt-1">15.0s</div>
          </div>
        </div>
      </div>
    </div>
  );
}
