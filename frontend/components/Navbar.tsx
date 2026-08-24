'use client';

import { Activity, ShieldCheck, Zap } from 'lucide-react';

export function Navbar() {
  return (
    <header className="h-16 border-b border-[#1E293B] bg-[#0F172A]/70 backdrop-blur-md px-8 flex items-center justify-between sticky top-0 z-30">
      <div className="flex items-center gap-3">
        <span className="text-sm font-medium text-slate-400">Active Merchant:</span>
        <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-[#1E293B] border border-slate-700/50 text-sm text-slate-200">
          <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span>
          RunFast Sports (Demo)
        </div>
      </div>

      <div className="flex items-center gap-4">
        <div className="flex items-center gap-2 text-xs text-slate-400 bg-[#1E293B]/60 px-3 py-1.5 rounded-lg border border-slate-800">
          <Zap className="w-3.5 h-3.5 text-indigo-400" />
          <span>AI Engine: <strong className="text-slate-200">Ollama / Demo Fallback</strong></span>
        </div>

        <div className="flex items-center gap-2 text-xs text-emerald-400 bg-emerald-950/40 px-3 py-1.5 rounded-lg border border-emerald-800/40">
          <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
          <span>Governance: <strong>12 Invariants Active</strong></span>
        </div>
      </div>
    </header>
  );
}
