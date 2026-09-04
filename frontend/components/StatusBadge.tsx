interface StatusBadgeProps {
  status: string;
  type?: 'journey' | 'governance' | 'payment' | 'result';
}

export function StatusBadge({ status }: StatusBadgeProps) {
  const s = status ? status.toUpperCase() : 'UNKNOWN';

  let color = 'bg-slate-50 text-slate-700 border-slate-200';
  let dotColor = 'bg-slate-400';

  if (['COMPLETED', 'PASS', 'ALLOW', 'SUCCESS', 'PROMOTED', 'CAPTURED', 'ACTIVE'].includes(s)) {
    color = 'bg-emerald-50 text-emerald-800 border-emerald-200';
    dotColor = 'bg-emerald-500 glow-dot-emerald';
  } else if (['FAILED', 'FAIL', 'DENY', 'FAILURE', 'REJECTED_REGRESSION', 'REJECTED'].includes(s)) {
    color = 'bg-rose-50 text-rose-800 border-rose-200';
    dotColor = 'bg-rose-500 glow-dot-rose';
  } else if (['PAYMENT_PENDING', 'AWAITING_GOVERNANCE', 'PENDING', 'VALIDATING'].includes(s)) {
    color = 'bg-amber-50 text-amber-800 border-amber-200';
    dotColor = 'bg-amber-500 glow-dot-amber';
  } else if (['SEARCHING', 'SEARCHING_CATALOG', 'FILTERING_CONSTRAINTS', 'SCORING_CANDIDATES', 'PROPOSING_ORDER'].includes(s)) {
    color = 'bg-indigo-50 text-indigo-800 border-indigo-200';
    dotColor = 'bg-indigo-500 glow-dot-indigo';
  } else if (['IDEMPOTENT_RETURN', 'DUPLICATE_OPERATION'].includes(s)) {
    color = 'bg-sky-50 text-sky-800 border-sky-200';
    dotColor = 'bg-sky-500 glow-dot-cyan';
  }

  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-bold border ${color} shadow-2xs font-mono tracking-tight`}>
      <span className={`w-1.5 h-1.5 rounded-full ${dotColor} animate-pulse`} />
      {status}
    </span>
  );
}
