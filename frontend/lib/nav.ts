export type NavItem = {
  href: string;
  label: string;
  shortLabel?: string;
  description: string;
  next?: { href: string; label: string };
};

export const PAGE_META: Record<string, NavItem> = {
  '/dashboard': {
    href: '/dashboard',
    label: 'Overview',
    description: 'Score, conversion, and what to do next',
    next: { href: '/onboarding', label: 'Scan store readiness' },
  },
  '/onboarding': {
    href: '/onboarding',
    label: 'Store readiness',
    description: 'Connect catalog, inventory, policy, and checkout',
    next: { href: '/buyer-lab', label: 'Test an AI buyer' },
  },
  '/buyer-lab': {
    href: '/buyer-lab',
    label: 'AI Buyer Lab',
    description: 'Simulate one purchase in natural language',
    next: { href: '/benchmark', label: 'Run the 100-scenario suite' },
  },
  '/journeys': {
    href: '/journeys',
    label: 'Journey history',
    description: 'Replay past buyer sessions and decisions',
    next: { href: '/failures', label: 'Inspect failures' },
  },
  '/benchmark': {
    href: '/benchmark',
    label: 'Benchmark',
    description: 'Measure conversion across 100 isolated scenarios',
    next: { href: '/failures', label: 'Analyze blocked journeys' },
  },
  '/failures': {
    href: '/failures',
    label: 'Failure analysis',
    description: 'Root-cause clusters and recommended fixes',
    next: { href: '/rescue', label: 'Attempt commerce rescue' },
  },
  '/rescue': {
    href: '/rescue',
    label: 'Commerce Rescue',
    description: 'Recover failed transactions within policy bounds',
    next: { href: '/optimization', label: 'Review optimizations' },
  },
  '/optimization': {
    href: '/optimization',
    label: 'Optimization',
    description: 'Promote catalog changes only if safety stays perfect',
    next: { href: '/gateway', label: 'Review the commerce gateway' },
  },
  '/gateway': {
    href: '/gateway',
    label: 'Commerce gateway',
    description: 'Tools AI buyers can call, protocol status, and capability manifest',
    next: { href: '/audit', label: 'Open the audit trail' },
  },
  '/audit': {
    href: '/audit',
    label: 'Audit trail',
    description: 'Append-only hash chain of governance events',
    next: { href: '/settings', label: 'Edit merchant policy' },
  },
  '/settings': {
    href: '/settings',
    label: 'Merchant policy',
    description: 'Spend limits, rescue controls, and allowed buyer types',
  },
};

export const NAV_GROUPS = [
  {
    label: 'Start',
    items: ['/dashboard', '/onboarding'] as const,
  },
  {
    label: 'Test',
    items: ['/buyer-lab', '/journeys', '/benchmark'] as const,
  },
  {
    label: 'Improve',
    items: ['/failures', '/rescue', '/optimization'] as const,
  },
  {
    label: 'Connect',
    items: ['/gateway'] as const,
  },
  {
    label: 'Govern',
    items: ['/settings', '/audit'] as const,
  },
];

export function getPageMeta(pathname: string): NavItem {
  return PAGE_META[pathname] ?? {
    href: pathname,
    label: 'AgentReady',
    description: 'AI commerce reliability platform',
  };
}
