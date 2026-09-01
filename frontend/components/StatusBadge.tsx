interface StatusBadgeProps {
  status: string;
  type?: 'journey' | 'governance' | 'payment' | 'result';
}

export function StatusBadge({ status }: StatusBadgeProps) {
  const s = status ? status.toUpperCase() : 'UNKNOWN';

  let color = 'bg-slate-100 text-slate-800 border-slate-300';
  let dotColor = 'bg-slate-500';

  if (['COMPLETED', 'PASS', 'ALLOW', 'SUCCESS', 'PROMOTED', 'CAPTURED', 'ACTIVE'].includes(s)) {
    color = 'bg-emerald-50 text-emerald-800 border-emerald-300';
    dotColor = 'bg-neon-emerald';
  } else if (['FAILED', 'FAIL', 'DENY', 'FAILURE', 'REJECTED_REGRESSION', 'REJECTED'].includes(s)) {
    color = 'bg-rose-50 text-rose-800 border-rose-300';
    dotColor = 'bg-rose-500';
  } else if (['PAYMENT_PENDING', 'AWAITING_GOVERNANCE', 'PENDING', 'VALIDATING'].includes(s)) {
    color = 'bg-amber-50 text-amber-800 border-amber-300';
    dotColor = 'bg-amber-500';
  } else if (['SEARCHING', 'SEARCHING_CATALOG', 'FILTERING_CONSTRAINTS', 'SCORING_CANDIDATES', 'PROPOSING_ORDER'].includes(s)) {
    color = 'bg-indigo-50 text-indigo-800 border-indigo-300';
    dotColor = 'bg-indigo-500';
  } else if (['IDEMPOTENT_RETURN', 'DUPLICATE_OPERATION'].includes(s)) {
    color = 'bg-sky-50 text-sky-800 border-sky-300';
    dotColor = 'bg-sky-500';
  }

  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-bold border ${color} shadow-2xs`}>
      <span className={`w-1.5 h-1.5 rounded-full ${dotColor} animate-pulse`} />
      {status}
    </span>
  );
}
