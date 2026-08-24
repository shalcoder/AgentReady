import { LucideIcon } from 'lucide-react';

interface MetricCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  change?: string;
  isPositive?: boolean;
  icon: LucideIcon;
  variant?: 'emerald' | 'indigo' | 'amber' | 'rose' | 'slate';
}

export function MetricCard({
  title,
  value,
  subtitle,
  change,
  isPositive = true,
  icon: Icon,
  variant = 'emerald',
}: MetricCardProps) {
  const variantStyles = {
    emerald: 'from-emerald-500/10 to-transparent border-emerald-500/20 text-emerald-400',
    indigo: 'from-indigo-500/10 to-transparent border-indigo-500/20 text-indigo-400',
    amber: 'from-amber-500/10 to-transparent border-amber-500/20 text-amber-400',
    rose: 'from-rose-500/10 to-transparent border-rose-500/20 text-rose-400',
    slate: 'from-slate-500/10 to-transparent border-slate-700/50 text-slate-400',
  };

  return (
    <div className={`p-6 rounded-2xl bg-[#131B2E] border bg-gradient-to-br ${variantStyles[variant]} relative overflow-hidden transition-all hover:border-slate-700`}>
      <div className="flex items-center justify-between mb-3">
        <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider">{title}</span>
        <div className="p-2.5 rounded-xl bg-[#1E293B]/80 text-slate-200">
          <Icon className="w-5 h-5" />
        </div>
      </div>
      <div className="text-3xl font-bold text-white tracking-tight mb-1">{value}</div>
      {subtitle && <p className="text-xs text-slate-400">{subtitle}</p>}
      {change && (
        <div className="mt-3 flex items-center gap-1.5 text-xs font-medium">
          <span className={isPositive ? 'text-emerald-400' : 'text-rose-400'}>
            {isPositive ? '↑' : '↓'} {change}
          </span>
          <span className="text-slate-500">vs baseline</span>
        </div>
      )}
    </div>
  );
}
