'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useState } from 'react';
import { ShieldCheck, Menu, ArrowRight, RotateCcw } from 'lucide-react';
import { getPageMeta } from '@/lib/nav';
import { resetDemoWorkspace } from '@/lib/api';

export function Navbar({ onMenuClick }: { onMenuClick?: () => void }) {
  const pathname = usePathname();
  const page = getPageMeta(pathname);
  const [resetting, setResetting] = useState(false);

  async function handleResetDemo() {
    if (!confirm('Reset demo workspace to pristine baseline state? This resets inventory, test runs, and test journeys.')) {
      return;
    }
    setResetting(true);
    try {
      await resetDemoWorkspace();
      window.location.reload();
    } catch (err) {
      console.error('Failed to reset demo workspace', err);
      alert('Failed to reset demo workspace');
    } finally {
      setResetting(false);
    }
  }

  return (
    <header className="h-16 border-b border-slate-200 bg-white/90 backdrop-blur-md px-4 md:px-8 flex items-center justify-between sticky top-0 z-30 gap-3">
      <div className="flex items-center gap-3 min-w-0">
        <button
          type="button"
          onClick={onMenuClick}
          className="lg:hidden p-2 -ml-1 rounded-xl text-slate-700 hover:bg-slate-100"
          aria-label="Open navigation"
        >
          <Menu className="w-5 h-5" />
        </button>
        <div className="min-w-0">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 truncate">
            RunFast Sports
          </p>
          <h2 className="text-sm font-bold text-slate-900 truncate">{page.label}</h2>
        </div>
      </div>

      <div className="flex items-center gap-2 sm:gap-3 shrink-0">
        {/* Demo Mode Badge (CTO #24) */}
        <div className="hidden xl:flex items-center gap-1.5 text-[11px] font-semibold text-amber-800 bg-amber-50 px-2.5 py-1.5 rounded-lg border border-amber-200 shadow-2xs font-mono">
          <span className="w-2 h-2 rounded-full bg-amber-500 glow-dot-amber animate-pulse" />
          <span>Demo Workspace · Test Mode</span>
        </div>

        {/* 12 safety checks */}
        <div className="hidden md:flex items-center gap-2 text-xs font-semibold text-emerald-800 bg-emerald-50 px-3 py-1.5 rounded-lg border border-emerald-200 shadow-2xs">
          <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
          <span>12 safety checks on</span>
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 glow-dot-emerald animate-pulse" />
        </div>

        {/* Reset Demo Workspace Button (CTO #23) */}
        <button
          onClick={handleResetDemo}
          disabled={resetting}
          title="Reset demo workspace to pristine reference state (CTO #23)"
          className="flex items-center gap-1.5 text-xs font-semibold text-slate-700 hover:text-slate-900 bg-white hover:bg-slate-100 px-2.5 py-1.5 rounded-lg border border-slate-200 hover:border-slate-300 transition-all shadow-2xs"
        >
          <RotateCcw className={`w-3.5 h-3.5 text-slate-600 ${resetting ? 'animate-spin' : ''}`} />
          <span className="hidden sm:inline">{resetting ? 'Resetting...' : 'Reset Demo'}</span>
        </button>

        {page.next && (
          <Link
            href={page.next.href}
            className="flex items-center gap-1.5 text-xs font-semibold text-white bg-slate-900 hover:bg-slate-800 px-3 py-2 rounded-xl transition-all shadow-xs hover:shadow-sm"
          >
            <span className="hidden sm:inline">{page.next.label}</span>
            <span className="sm:hidden">Next</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        )}
      </div>
    </header>
  );
}
