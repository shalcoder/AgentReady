'use client';

import { useEffect, useState } from 'react';
import {
  Settings as SettingsIcon,
  ShieldCheck,
  Zap,
  Save,
  CheckCircle2,
  Lock,
} from 'lucide-react';
import { fetchPolicy, updatePolicy } from '@/lib/api';

export default function SettingsPage() {
  const [maxOrderRupees, setMaxOrderRupees] = useState(100000);
  const [minOrderRupees, setMinOrderRupees] = useState(1);
  const [maxDiscountPercent, setMaxDiscountPercent] = useState(10);
  const [returnWindowDays, setReturnWindowDays] = useState(30);
  const [allowIndividual, setAllowIndividual] = useState(true);
  const [allowEnterprise, setAllowEnterprise] = useState(true);
  const [savedSuccess, setSavedSuccess] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    async function load() {
      try {
        const p = await fetchPolicy('m-test-1');
        if (p) {
          setMaxOrderRupees(Math.floor((p.max_order_value_minor || 10000000) / 100));
          setMinOrderRupees(Math.floor((p.min_order_value_minor || 100) / 100));
          setReturnWindowDays(p.return_policy_json?.return_window_days || 30);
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

      await updatePolicy('m-test-1', {
        max_order_value_minor: maxOrderRupees * 100,
        min_order_value_minor: minOrderRupees * 100,
        max_discount_percent: maxDiscountPercent,
        allowed_buyer_types: allowed,
        return_policy_json: {
          return_allowed: true,
          return_window_days: returnWindowDays,
          conditions: ['unopened'],
        },
      });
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
      <div>
        <h1 className="text-2xl font-bold text-white tracking-tight flex items-center gap-2.5">
          <SettingsIcon className="w-7 h-7 text-indigo-400" />
          Settings & Merchant Policy Manager
        </h1>
        <p className="text-sm text-slate-400 mt-1">
          Calibrate deterministic governance policies, verify Razorpay test credentials, and configure AI runtime engines.
        </p>
      </div>

      {/* Razorpay Invariant Badge */}
      <div className="p-5 rounded-2xl bg-emerald-950/30 border border-emerald-500/30 space-y-2">
        <div className="flex items-center gap-2.5 text-emerald-400 font-bold text-sm">
          <ShieldCheck className="w-5 h-5" />
          <span>Zero-Real-Money Safety Invariant Active</span>
        </div>
        <p className="text-xs text-slate-300">
          The backend enforces at boot time that <code className="font-mono text-emerald-400">RAZORPAY_KEY_ID</code> starts with <code className="font-mono text-emerald-400">rzp_test_</code>. Any non-test key crashes the process immediately. No real currency can ever move through this platform.
        </p>
      </div>

      {/* Merchant Policy Controls */}
      <div className="p-6 rounded-2xl bg-[#131B2E] border border-[#1E293B] space-y-5">
        <div className="flex items-center justify-between border-b border-[#1E293B] pb-3">
          <h3 className="font-semibold text-white">Merchant Commercial Policies</h3>
          <span className="text-xs text-slate-400">Enforced by Governance Check 10</span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-300 uppercase mb-2">Max Order Value (₹)</label>
            <input
              type="number"
              value={maxOrderRupees}
              onChange={(e) => setMaxOrderRupees(parseInt(e.target.value) || 100000)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#0B0F19] border border-slate-700 text-sm text-white focus:outline-none focus:border-indigo-500 font-mono"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-300 uppercase mb-2">Min Order Value (₹)</label>
            <input
              type="number"
              value={minOrderRupees}
              onChange={(e) => setMinOrderRupees(parseInt(e.target.value) || 1)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#0B0F19] border border-slate-700 text-sm text-white focus:outline-none focus:border-indigo-500 font-mono"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-300 uppercase mb-2">Max Policy Discount (%)</label>
            <input
              type="number"
              min="0"
              max="100"
              value={maxDiscountPercent}
              onChange={(e) => setMaxDiscountPercent(parseInt(e.target.value) || 0)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#0B0F19] border border-slate-700 text-sm text-white focus:outline-none focus:border-indigo-500 font-mono"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-300 uppercase mb-2">Return Window (Days)</label>
            <input
              type="number"
              min="0"
              value={returnWindowDays}
              onChange={(e) => setReturnWindowDays(parseInt(e.target.value) || 7)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#0B0F19] border border-slate-700 text-sm text-white focus:outline-none focus:border-indigo-500 font-mono"
            />
          </div>
        </div>

        <div className="pt-2">
          <label className="block text-xs font-semibold text-slate-300 uppercase mb-2">Allowed Buyer Types</label>
          <div className="flex items-center gap-6 text-sm text-slate-300">
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={allowIndividual}
                onChange={(e) => setAllowIndividual(e.target.checked)}
                className="w-4 h-4 rounded accent-indigo-500"
              />
              Individual Buyers
            </label>
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={allowEnterprise}
                onChange={(e) => setAllowEnterprise(e.target.checked)}
                className="w-4 h-4 rounded accent-indigo-500"
              />
              Enterprise Buyers
            </label>
          </div>
        </div>

        <div className="pt-4 border-t border-[#1E293B] flex items-center justify-between">
          <button
            onClick={handleSave}
            disabled={saving}
            className="px-6 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-sm flex items-center gap-2 transition-all"
          >
            <Save className="w-4 h-4" />
            {saving ? 'Saving Policy...' : 'Save Policy Version'}
          </button>

          {savedSuccess && (
            <span className="text-xs text-emerald-400 font-medium flex items-center gap-1.5 animate-fade-in">
              <CheckCircle2 className="w-4 h-4" />
              Policy Version Created & Deployed!
            </span>
          )}
        </div>
      </div>

      {/* Circuit Breakers & Invariant Thresholds (Read-only) */}
      <div className="p-6 rounded-2xl bg-[#131B2E] border border-[#1E293B] space-y-4">
        <div className="flex items-center justify-between border-b border-[#1E293B] pb-3">
          <h3 className="font-semibold text-white flex items-center gap-2">
            <Lock className="w-4 h-4 text-slate-400" />
            Immutable Circuit Breaker Limits
          </h3>
          <span className="text-xs text-slate-500 font-mono">Hardcoded Invariants</span>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
          <div className="p-3 rounded-xl bg-[#0B0F19] border border-slate-800">
            <div className="text-slate-400">MAX_AGENT_STEPS</div>
            <div className="text-base font-bold font-mono text-indigo-400 mt-1">12 Steps</div>
          </div>
          <div className="p-3 rounded-xl bg-[#0B0F19] border border-slate-800">
            <div className="text-slate-400">MAX_TOOL_CALLS</div>
            <div className="text-base font-bold font-mono text-indigo-400 mt-1">20 Calls</div>
          </div>
          <div className="p-3 rounded-xl bg-[#0B0F19] border border-slate-800">
            <div className="text-slate-400">MAX_REPLANS</div>
            <div className="text-base font-bold font-mono text-indigo-400 mt-1">3 Replans</div>
          </div>
          <div className="p-3 rounded-xl bg-[#0B0F19] border border-slate-800">
            <div className="text-slate-400">STEP_TIMEOUT</div>
            <div className="text-base font-bold font-mono text-indigo-400 mt-1">15.0s</div>
          </div>
        </div>
      </div>
    </div>
  );
}
