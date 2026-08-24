interface StatusBadgeProps {
  status: string;
  type?: 'journey' | 'governance' | 'payment' | 'result';
}

export function StatusBadge({ status, type = 'journey' }: StatusBadgeProps) {
  const s = status.toUpperCase();

  let color = 'bg-slate-800 text-slate-300 border-slate-700';

  if (['COMPLETED', 'PASS', 'ALLOW', 'SUCCESS', 'PROMOTED', 'CAPTURED'].includes(s)) {
    color = 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30';
  } else if (['FAILED', 'FAIL', 'DENY', 'FAILURE', 'REJECTED_REGRESSION', 'REJECTED'].includes(s)) {
    color = 'bg-rose-500/10 text-rose-400 border-rose-500/30';
  } else if (['PAYMENT_PENDING', 'AWAITING_GOVERNANCE', 'PENDING', 'VALIDATING'].includes(s)) {
    color = 'bg-amber-500/10 text-amber-400 border-amber-500/30';
  } else if (['SEARCHING', 'SEARCHING_CATALOG', 'FILTERING_CONSTRAINTS', 'SCORING_CANDIDATES', 'PROPOSING_ORDER'].includes(s)) {
    color = 'bg-indigo-500/10 text-indigo-400 border-indigo-500/30';
  } else if (['IDEMPOTENT_RETURN', 'DUPLICATE_OPERATION'].includes(s)) {
    color = 'bg-sky-500/10 text-sky-400 border-sky-500/30';
  }

  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${color}`}>
      {status}
    </span>
  );
}
