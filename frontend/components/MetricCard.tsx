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
  const iconColors = {
    emerald: 'bg-emerald-50 text-emerald-600 border-emerald-200',
    indigo: 'bg-indigo-50 text-indigo-600 border-indigo-200',
    amber: 'bg-amber-50 text-amber-600 border-amber-200',
    rose: 'bg-rose-50 text-rose-600 border-rose-200',
    slate: 'bg-slate-100 text-slate-700 border-slate-200',
  };

  const topAccents = {
    emerald: 'bg-emerald-500',
    indigo: 'bg-indigo-500',
    amber: 'bg-amber-500',
    rose: 'bg-rose-500',
    slate: 'bg-slate-400',
  };

  return (
    <div className="p-6 rounded-2xl bg-white border border-slate-200 shadow-card relative overflow-hidden transition-all duration-200 hover:shadow-card-elevated hover:border-slate-300">
      <div className={`absolute top-0 left-0 right-0 h-1 ${topAccents[variant]}`} />
      <div className="flex items-center justify-between mb-3">
        <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">{title}</span>
        <div className={`p-2 rounded-xl border ${iconColors[variant]} shadow-2xs`}>
          <Icon className="w-4 h-4" />
        </div>
      </div>
      <div className="text-3xl font-extrabold text-slate-900 tracking-tight mb-1 tabular-nums">{value}</div>
      {subtitle && <p className="text-xs text-slate-500 leading-snug">{subtitle}</p>}
      {change && (
        <div className="mt-3 flex items-center gap-1.5 text-xs font-semibold tabular-nums">
          <span className={`px-1.5 py-0.5 rounded ${isPositive ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-rose-50 text-rose-700 border border-rose-200'}`}>
            {isPositive ? '↑' : '↓'} {change}
          </span>
          <span className="text-slate-400 font-normal">vs baseline</span>
        </div>
      )}
    </div>
  );
}
