'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import {
  LayoutDashboard,
  Bot,
  Compass,
  PlayCircle,
  AlertTriangle,
  Sparkles,
  ShieldCheck,
  Settings,
  Flame,
  Store,
  Network,
  X,
  Ambulance,
  CheckCircle2,
  Circle,
  ArrowRight,
  XCircle,
  ChevronLeft,
  ChevronRight,
  PanelLeftClose,
  PanelLeftOpen,
} from 'lucide-react';
import { NAV_GROUPS, PAGE_META } from '@/lib/nav';

const ICONS: Record<string, typeof LayoutDashboard> = {
  '/dashboard': LayoutDashboard,
  '/onboarding': Store,
  '/buyer-lab': Bot,
  '/journeys': Compass,
  '/benchmark': PlayCircle,
  '/failures': AlertTriangle,
  '/rescue': Ambulance,
  '/optimization': Sparkles,
  '/gateway': Network,
  '/audit': ShieldCheck,
  '/settings': Settings,
};

// ── Lifecycle Stepper (CTO #13, #14) ─────────────────────────────
// Renders from backend state, not from counts.

const LIFECYCLE_STEPS = [
  { key: 'SCAN', label: 'Scan', states: ['SCAN_COMPLETE', 'TESTING', 'TEST_COMPLETE', 'DIAGNOSING', 'DIAGNOSIS_COMPLETE', 'OPTIMIZING', 'OPTIMIZATION_AVAILABLE', 'OPTIMIZATION_VALIDATED', 'VALIDATING', 'AI_READY'] },
  { key: 'TEST', label: 'Test', states: ['TEST_COMPLETE', 'DIAGNOSING', 'DIAGNOSIS_COMPLETE', 'OPTIMIZING', 'OPTIMIZATION_AVAILABLE', 'OPTIMIZATION_VALIDATED', 'VALIDATING', 'AI_READY'] },
  { key: 'DIAGNOSE', label: 'Diagnose', states: ['DIAGNOSIS_COMPLETE', 'OPTIMIZING', 'OPTIMIZATION_AVAILABLE', 'OPTIMIZATION_VALIDATED', 'VALIDATING', 'AI_READY'] },
  { key: 'OPTIMIZE', label: 'Optimize', states: ['OPTIMIZATION_AVAILABLE', 'OPTIMIZATION_VALIDATED', 'VALIDATING', 'AI_READY'] },
  { key: 'VERIFY', label: 'Verify', states: ['OPTIMIZATION_VALIDATED', 'VALIDATING', 'AI_READY'] },
  { key: 'GO_LIVE', label: 'Go Live', states: ['AI_READY'] },
];

const FAILED_STATES = ['SCAN_FAILED', 'BENCHMARK_FAILED', 'OPTIMIZATION_REJECTED'];

function LifecycleStepper({ state }: { state: string }) {
  const isFailed = FAILED_STATES.includes(state);

  return (
    <div className="px-4 py-3 border-b border-slate-200 bg-slate-50/80">
      <div className="text-[10px] font-bold uppercase tracking-widest text-slate-400 mb-2">
        Lifecycle
      </div>
      <div className="flex items-center gap-0.5 overflow-x-auto">
        {LIFECYCLE_STEPS.map((step, i) => {
          const isComplete = step.states.includes(state);
          const isActive = !isComplete && (i === 0 || LIFECYCLE_STEPS[i - 1].states.includes(state));
          const isFailedStep = isFailed && isActive;

          return (
            <div key={step.key} className="flex items-center">
              <div className="flex flex-col items-center" title={step.label}>
                {isComplete ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                ) : isFailedStep ? (
                  <XCircle className="w-4 h-4 text-red-500" />
                ) : isActive ? (
                  <div className="w-4 h-4 rounded-full border-2 border-blue-500 bg-blue-50 flex items-center justify-center">
                    <div className="w-1.5 h-1.5 rounded-full bg-blue-500 animate-pulse" />
                  </div>
                ) : (
                  <Circle className="w-4 h-4 text-slate-300" />
                )}
                <span className={`text-[9px] mt-0.5 font-semibold leading-none ${
                  isComplete ? 'text-emerald-600' :
                  isFailedStep ? 'text-red-500' :
                  isActive ? 'text-blue-600' : 'text-slate-400'
                }`}>
                  {step.label}
                </span>
              </div>
              {i < LIFECYCLE_STEPS.length - 1 && (
                <ArrowRight className={`w-3 h-3 mx-0.5 shrink-0 ${
                  isComplete ? 'text-emerald-400' : 'text-slate-300'
                }`} />
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function Sidebar({
  mobileOpen = false,
  onClose,
}: {
  mobileOpen?: boolean;
  onClose?: () => void;
}) {
  const pathname = usePathname();
  const [lifecycleState, setLifecycleState] = useState('NOT_STARTED');
  const [collapsed, setCollapsed] = useState(false);

  // Load persistence preference if available
  useEffect(() => {
    try {
      const saved = localStorage.getItem('agentready_sidebar_collapsed');
      if (saved !== null) {
        setCollapsed(saved === 'true');
      }
    } catch {}
  }, []);

  const toggleCollapsed = () => {
    setCollapsed(prev => {
      const next = !prev;
      try {
        localStorage.setItem('agentready_sidebar_collapsed', String(next));
      } catch {}
      return next;
    });
  };

  useEffect(() => {
    // Fetch lifecycle from backend
    const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
    fetch(`${API_BASE}/api/v1/merchants/default/lifecycle`, { cache: 'no-store' })
      .then(res => res.ok ? res.json() : null)
      .then(data => { if (data?.state) setLifecycleState(data.state); })
      .catch(() => {}); // silently fail — sidebar still works
  }, []);

  const renderNav = (isCompact: boolean) => (
    <>
      <div className={`p-4 border-b border-slate-200 flex items-center ${isCompact ? 'justify-center' : 'justify-between'}`}>
        <Link href="/" className="flex items-center gap-3 group" onClick={onClose} title={isCompact ? 'AgentReady' : undefined}>
          <div className="w-9 h-9 rounded-xl bg-slate-900 flex items-center justify-center shadow-md text-white group-hover:scale-105 transition-transform shrink-0">
            <Flame className="w-4 h-4 text-emerald-400" />
          </div>
          {!isCompact && (
            <div className="min-w-0">
              <h1 className="font-extrabold text-base text-slate-900 tracking-tight truncate">
                AgentReady
              </h1>
              <p className="text-[11px] text-slate-500 font-medium truncate">AI commerce for merchants</p>
            </div>
          )}
        </Link>
        {!isCompact && (
          <button
            type="button"
            onClick={toggleCollapsed}
            className="hidden lg:flex p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 transition-colors"
            title="Collapse sidebar"
            aria-label="Collapse sidebar"
          >
            <PanelLeftClose className="w-4 h-4" />
          </button>
        )}
      </div>

      {!isCompact && <LifecycleStepper state={lifecycleState} />}

      <nav className={`flex-1 ${isCompact ? 'px-2' : 'px-3'} py-4 space-y-4 overflow-y-auto`} aria-label="Product">
        {NAV_GROUPS.map((group) => (
          <div key={group.label}>
            {!isCompact && (
              <div className="px-2.5 pb-1.5 text-[10px] font-bold uppercase tracking-widest text-slate-400">
                {group.label}
              </div>
            )}
            <div className="space-y-1">
              {group.items.map((href) => {
                const item = PAGE_META[href];
                const Icon = ICONS[href];
                const isActive = pathname === href;
                return (
                  <Link
                    key={href}
                    href={href}
                    aria-current={isActive ? 'page' : undefined}
                    onClick={onClose}
                    title={isCompact ? item?.label ?? href : undefined}
                    className={`flex items-center ${isCompact ? 'justify-center p-2.5' : 'gap-3 px-3 py-2.5'} rounded-xl text-sm font-semibold transition-all group relative ${
                      isActive
                        ? 'bg-slate-900 text-white shadow-xs'
                        : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100/80'
                    }`}
                  >
                    {Icon && <Icon className={`w-4 h-4 shrink-0 ${isActive ? 'text-indigo-300' : 'text-slate-400 group-hover:text-slate-600'}`} />}
                    {!isCompact && (
                      <>
                        <span className="flex-1 leading-snug truncate">{item?.label ?? href}</span>
                        {isActive && (
                          <span className="w-1.5 h-1.5 rounded-full bg-indigo-400 glow-dot-indigo shrink-0" aria-hidden />
                        )}
                      </>
                    )}
                    {/* Tooltip on compact mode hover */}
                    {isCompact && (
                      <span className="absolute left-full ml-2 px-2 py-1 bg-slate-900 text-white text-xs rounded-md shadow-lg opacity-0 pointer-events-none group-hover:opacity-100 transition-opacity z-50 whitespace-nowrap font-normal">
                        {item?.label ?? href}
                      </span>
                    )}
                  </Link>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      {/* Footer toggle & test status */}
      <div className={`p-3 border-t border-slate-200 bg-slate-50 flex flex-col gap-2`}>
        {isCompact ? (
          <div className="flex flex-col items-center gap-2">
            <button
              type="button"
              onClick={toggleCollapsed}
              className="p-2 rounded-lg text-slate-500 hover:text-slate-900 hover:bg-slate-200/60 transition-colors"
              title="Expand sidebar"
              aria-label="Expand sidebar"
            >
              <PanelLeftOpen className="w-4 h-4" />
            </button>
            <div className="w-2.5 h-2.5 rounded-full bg-emerald-500" title="Test payments only: Razorpay test keys" />
          </div>
        ) : (
          <div className="p-3 rounded-xl bg-white border border-slate-200">
            <div className="flex items-center gap-2 mb-1">
              <span className="w-2 h-2 rounded-full bg-emerald-500 shrink-0" aria-hidden />
              <span className="text-xs font-bold text-slate-900 truncate">Test payments only</span>
            </div>
            <p className="text-[11px] text-slate-500 leading-snug">
              Razorpay test keys. No real money charged.
            </p>
          </div>
        )}
      </div>
    </>
  );

  return (
    <>
      <aside className={`hidden lg:flex flex-col h-screen sticky top-0 z-40 bg-white border-r border-slate-200 transition-all duration-200 ease-in-out ${
        collapsed ? 'w-16' : 'w-64'
      }`}>
        {renderNav(collapsed)}
      </aside>

      {mobileOpen && (
        <div className="lg:hidden fixed inset-0 z-50">
          <button
            type="button"
            className="absolute inset-0 bg-slate-900/40"
            aria-label="Close navigation"
            onClick={onClose}
          />
          <aside className="relative w-[min(20rem,86vw)] h-full bg-white border-r border-slate-200 flex flex-col shadow-xl">
            <button
              type="button"
              onClick={onClose}
              className="absolute top-4 right-4 p-2 rounded-lg text-slate-500 hover:bg-slate-100"
              aria-label="Close menu"
            >
              <X className="w-4 h-4" />
            </button>
            {renderNav(false)}
          </aside>
        </div>
      )}
    </>
  );
}
