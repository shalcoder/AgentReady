'use client';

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
} from 'lucide-react';

const NAV_ITEMS = [
  { href: '/', label: 'Dashboard', icon: LayoutDashboard },
  { href: '/buyer-lab', label: 'Buyer Lab', icon: Bot },
  { href: '/journeys', label: 'Journeys', icon: Compass },
  { href: '/benchmark', label: 'Benchmark', icon: PlayCircle },
  { href: '/failures', label: 'Failures', icon: AlertTriangle },
  { href: '/optimization', label: 'Optimization', icon: Sparkles },
  { href: '/audit', label: 'Audit Trail', icon: ShieldCheck },
  { href: '/settings', label: 'Settings', icon: Settings },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="w-64 bg-[#0F172A] border-r border-[#1E293B] flex flex-col h-screen sticky top-0">
      {/* Brand Header */}
      <div className="p-6 border-b border-[#1E293B]">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-emerald-600 to-indigo-600 flex items-center justify-center shadow-lg shadow-emerald-900/20">
            <Flame className="w-6 h-6 text-white" />
          </div>
          <div>
            <h1 className="font-bold text-lg text-white tracking-wide flex items-center gap-1.5">
              AgentReady
              <span className="text-[10px] uppercase font-semibold px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                v1.1
              </span>
            </h1>
            <p className="text-xs text-slate-400">AI-Commerce Gateway</p>
          </div>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 px-4 py-6 space-y-1.5 overflow-y-auto">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-all ${
                isActive
                  ? 'bg-gradient-to-r from-emerald-500/10 to-indigo-500/10 text-emerald-400 border border-emerald-500/20 shadow-sm'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-[#1E293B]/50'
              }`}
            >
              <Icon className={`w-5 h-5 ${isActive ? 'text-emerald-400' : 'text-slate-400'}`} />
              {item.label}
            </Link>
          );
        })}
      </nav>

      {/* Safety Badge */}
      <div className="p-4 border-t border-[#1E293B] bg-[#0B0F19]/50">
        <div className="flex items-center gap-2.5 px-3 py-2 rounded-lg bg-emerald-950/40 border border-emerald-800/30 text-xs text-emerald-400">
          <ShieldCheck className="w-4 h-4 shrink-0 text-emerald-400" />
          <div>
            <div className="font-medium">Razorpay Test Mode</div>
            <div className="text-[10px] text-emerald-500/80">₹0 Real Money Movement</div>
          </div>
        </div>
      </div>
    </aside>
  );
}
