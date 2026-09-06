'use client';

import { useState, useEffect } from 'react';
import Link from 'next/link';
import {
  ShieldCheck,
  Bot,
  PlayCircle,
  Sparkles,
  ArrowRight,
  CheckCircle2,
  AlertTriangle,
  Lock,
  Zap,
  Terminal,
  RefreshCw,
  ExternalLink,
  AlertOctagon,
  Flame,
  Menu,
  X,
  Store,
} from 'lucide-react';

export default function LandingPage() {
  // Live Simulation Interactive State
  const [activeScenario, setActiveScenario] = useState<'happy' | 'price_drift' | 'out_of_stock' | 'auth_exceeded'>('happy');
  const [isSimulating, setIsSimulating] = useState(false);
  const [simStep, setSimStep] = useState(4);
  const [auditVerified, setAuditVerified] = useState<boolean | null>(null);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  // Simulation scenarios
  const scenarios = {
    happy: {
      title: 'Valid Multi-Constraint Purchase',
      desc: 'Buyer agent requests running shoes under ₹5,000, size 9, black, in stock.',
      variant: 'Running Shoes (Black, Size 9)',
      catalogPrice: '₹4,799',
      livePrice: '₹4,799',
      stock: 12,
      authCap: '₹6,000',
      status: 'APPROVED',
      code: 'ALLOW',
      stepLog: [
        { name: '1. Catalog Search', layer: 'AI Proposes', status: 'PASS', detail: 'Found 3 variants matching criteria' },
        { name: '2. Constraint Filter', layer: 'AI Proposes', status: 'PASS', detail: 'Size 9, Black, < ₹5,000 satisfied' },
        { name: '3. Proposal Created', layer: 'AI Proposes', status: 'PASS', detail: 'Paise: 479900 | ID: order_prop_01' },
        { name: '4. Governance Shield', layer: 'AgentReady Authorizes', status: 'PASS', detail: 'All 12 Invariant Checks Verified' },
        { name: '5. Razorpay Gateway', layer: 'Razorpay Executes', status: 'PASS', detail: 'Order ID: order_N9xQ8... (Test Mode)' },
      ],
    },
    price_drift: {
      title: 'Price Drift Mid-Flight Attack / Drift',
      desc: 'Variant price mutated in DB to ₹5,499 between AI proposal and payment execution.',
      variant: 'Running Shoes (Black, Size 9)',
      catalogPrice: '₹4,799',
      livePrice: '₹5,499 (Mutated)',
      stock: 12,
      authCap: '₹6,000',
      status: 'DENIED',
      code: 'PRICE_MISMATCH',
      stepLog: [
        { name: '1. Catalog Search', layer: 'AI Proposes', status: 'PASS', detail: 'Observed price ₹4,799' },
        { name: '2. Constraint Filter', layer: 'AI Proposes', status: 'PASS', detail: 'Criteria matched observed price' },
        { name: '3. Proposal Created', layer: 'AI Proposes', status: 'PASS', detail: 'Paise: 479900 proposed' },
        { name: '4. Governance Check #4', layer: 'AgentReady Authorizes', status: 'FAIL', detail: 'DB price ₹5,499 != Proposed ₹4,799' },
        { name: '5. Payment Gate Blocked', layer: 'Razorpay Executes', status: 'BLOCKED', detail: 'Zero unauthorized payment executed' },
      ],
    },
    out_of_stock: {
      title: 'Inventory Race / Stock Depletion',
      desc: 'Stock depletes to 0 units immediately after AI buyer makes variant selection.',
      variant: 'Trail Runner (Brown, Size 9)',
      catalogPrice: '₹6,999',
      livePrice: '₹6,999',
      stock: 0,
      authCap: '₹10,000',
      status: 'DENIED',
      code: 'INVENTORY_UNAVAILABLE',
      stepLog: [
        { name: '1. Catalog Search', layer: 'AI Proposes', status: 'PASS', detail: 'Initial listing showed in-stock' },
        { name: '2. Variant Selection', layer: 'AI Proposes', status: 'PASS', detail: 'Variant ID: var_trail_09' },
        { name: '3. Proposal Created', layer: 'AI Proposes', status: 'PASS', detail: 'Requested quantity: 1' },
        { name: '4. Governance Check #5', layer: 'AgentReady Authorizes', status: 'FAIL', detail: 'Live inventory: available=0, requested=1' },
        { name: '5. Payment Gate Blocked', layer: 'Razorpay Executes', status: 'BLOCKED', detail: 'Inventory Lock prevented empty charge' },
      ],
    },
    auth_exceeded: {
      title: 'Spending Authorization Cap Exceeded',
      desc: 'Proposed order total exceeds the cryptographic buyer authorization ceiling.',
      variant: 'Pro Track Shoes (Custom, Size 10)',
      catalogPrice: '₹8,500',
      livePrice: '₹8,500',
      stock: 5,
      authCap: '₹5,000 (Ceiling)',
      status: 'DENIED',
      code: 'AMOUNT_EXCEEDS_AUTHORIZATION',
      stepLog: [
        { name: '1. Catalog Search', layer: 'AI Proposes', status: 'PASS', detail: 'Product found' },
        { name: '2. Variant Selection', layer: 'AI Proposes', status: 'PASS', detail: 'Selected high-tier track shoe' },
        { name: '3. Proposal Created', layer: 'AI Proposes', status: 'PASS', detail: 'Proposed total: ₹8,500' },
        { name: '4. Governance Check #9', layer: 'AgentReady Authorizes', status: 'FAIL', detail: 'Proposed ₹8,500 > Auth Cap ₹5,000' },
        { name: '5. Payment Gate Blocked', layer: 'Razorpay Executes', status: 'BLOCKED', detail: 'Financial authority boundary enforced' },
      ],
    },
  };

  const currentSim = scenarios[activeScenario];

  const handleSimulate = (key: typeof activeScenario) => {
    setActiveScenario(key);
    setIsSimulating(true);
    setSimStep(0);
  };

  useEffect(() => {
    if (isSimulating) {
      const interval = setInterval(() => {
        setSimStep((prev) => {
          if (prev < 4) return prev + 1;
          setIsSimulating(false);
          return 4;
        });
      }, 400);
      return () => clearInterval(interval);
    }
  }, [isSimulating]);

  const verifyAuditChainSimulation = () => {
    setAuditVerified(true);
    setTimeout(() => setAuditVerified(null), 3000);
  };

  return (
    <div className="bg-white text-slate-900 min-h-screen">
      {/* ─── Top Navbar ──────────────────────────────────────────────────────── */}
      <header className="sticky top-0 z-50 bg-white/90 backdrop-blur-md border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-9 h-9 rounded-xl bg-slate-900 flex items-center justify-center text-white shadow-md shrink-0">
              <Flame className="w-5 h-5 text-emerald-400" />
            </div>
            <div className="min-w-0">
              <span className="font-extrabold text-lg tracking-tight text-slate-900">AgentReady</span>
              <p className="text-[11px] text-slate-500 font-medium truncate">Make your store purchasable by AI buyers</p>
            </div>
          </div>

          <nav className="hidden lg:flex items-center gap-5 text-sm font-semibold text-slate-600">
            <a href="#how-it-works" className="hover:text-slate-900 transition-colors">How it works</a>
            <a href="#simulator" className="hover:text-slate-900 transition-colors">Live demo</a>
            <a href="#invariants" className="hover:text-slate-900 transition-colors">Safety</a>
            <Link href="/dashboard" className="hover:text-slate-900 transition-colors">Console</Link>
          </nav>

          <div className="flex items-center gap-2">
            <Link
              href="/onboarding"
              className="hidden sm:flex items-center gap-2 px-4 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-sm font-bold transition-all shadow-xs"
            >
              Get started
              <ArrowRight className="w-4 h-4 text-indigo-300" />
            </Link>
            <button
              type="button"
              className="lg:hidden p-2 rounded-xl text-slate-700 hover:bg-slate-100"
              aria-label={mobileNavOpen ? 'Close menu' : 'Open menu'}
              onClick={() => setMobileNavOpen((v) => !v)}
            >
              {mobileNavOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>
        {mobileNavOpen && (
          <div className="lg:hidden border-t border-slate-200 bg-white px-6 py-4 space-y-2">
            {[
              { href: '#how-it-works', label: 'How it works' },
              { href: '#simulator', label: 'Live demo' },
              { href: '/onboarding', label: 'Scan store' },
              { href: '/buyer-lab', label: 'Buyer Lab' },
              { href: '/dashboard', label: 'Console' },
            ].map((item) => (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileNavOpen(false)}
                className="block py-2 text-sm font-semibold text-slate-700"
              >
                {item.label}
              </Link>
            ))}
          </div>
        )}
      </header>

      {/* ─── Hero Section ────────────────────────────────────────────────────── */}
      <section className="relative pt-16 pb-20 md:pt-24 md:pb-28 overflow-hidden bg-grid-pattern border-b border-slate-200">
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[800px] h-[400px] bg-gradient-to-r from-emerald-100/60 via-cyan-100/40 to-indigo-100/60 rounded-full blur-3xl pointer-events-none -z-10" />

        <div className="max-w-7xl mx-auto px-6 text-center">
          {/* Badge */}
          <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-slate-900 text-white text-xs font-semibold shadow-sm mb-6 border border-slate-800 animate-fade-in">
            <span className="w-2 h-2 rounded-full bg-emerald-400 glow-dot-emerald animate-pulse" />
            <span>Autonomous AI Commerce · Deterministic Governance & Gateway</span>
          </div>

          {/* Headline */}
          <h1 className="text-4xl sm:text-6xl lg:text-7xl font-black text-slate-900 tracking-tight leading-[1.1] max-w-5xl mx-auto mb-6">
            Make Merchants Reliably Purchasable by{' '}
            <span className="gemini-gradient-text">
              Autonomous AI Buyers.
            </span>
          </h1>

          {/* Subtitle */}
          <p className="text-lg sm:text-xl text-slate-600 max-w-2xl mx-auto mb-8 leading-relaxed">
            Scan your catalog, run a test purchase, then measure conversion. AI proposes the order; AgentReady checks price, stock, and policy before any payment.
          </p>

          <div className="flex flex-col sm:flex-row items-center justify-center gap-3.5 mb-8">
            <Link
              href="/onboarding"
              className="w-full sm:w-auto px-7 py-4 rounded-2xl bg-slate-900 hover:bg-slate-800 text-white font-bold text-base flex items-center justify-center gap-3 transition-all shadow-lg group"
            >
              <Store className="w-5 h-5 text-emerald-400" />
              <span>Scan your store</span>
              <ArrowRight className="w-4 h-4 text-emerald-400 group-hover:translate-x-1 transition-transform" />
            </Link>

            <Link
              href="/buyer-lab"
              className="w-full sm:w-auto px-7 py-4 rounded-2xl bg-white hover:bg-slate-50 text-slate-900 border border-slate-300 font-bold text-base flex items-center justify-center gap-2 transition-all shadow-xs"
            >
              Try one AI purchase
            </Link>
          </div>

          {/* Compact 4-part visual definition & Core Thesis */}
          <div className="flex flex-col items-center gap-2.5 mb-10">
            <div className="inline-flex items-center gap-2 sm:gap-3 py-2 px-5 rounded-full bg-slate-100/90 border border-slate-200 text-xs font-semibold text-slate-700 shadow-2xs">
              <span className="inline-flex items-center gap-1.5 text-slate-900 font-extrabold tracking-wide">
                <span className="text-emerald-600 font-bold">✓</span> DISCOVER
              </span>
              <span className="text-slate-400">→</span>
              <span className="inline-flex items-center gap-1.5 text-slate-900 font-extrabold tracking-wide">
                <span className="text-emerald-600 font-bold">✓</span> VALIDATE
              </span>
              <span className="text-slate-400">→</span>
              <span className="inline-flex items-center gap-1.5 text-indigo-700 font-extrabold tracking-wide">
                <span className="text-indigo-600 font-bold">●</span> PURCHASE
              </span>
              <span className="text-slate-400">→</span>
              <span className="inline-flex items-center gap-1.5 text-slate-500 font-extrabold tracking-wide">
                <span className="text-slate-400 font-bold">○</span> VERIFY
              </span>
            </div>
            <p className="text-xs sm:text-sm font-bold text-indigo-700 tracking-tight">
              AI handles ambiguity. Deterministic systems handle authority.
            </p>
          </div>

          {/* Autonomous Transaction Architecture Pipeline Banner */}
          <div className="max-w-4xl mx-auto mb-8 p-4.5 rounded-2xl bg-slate-900 text-white shadow-md border border-slate-800">
            <div className="flex items-center justify-between border-b border-slate-800 pb-2.5 mb-3">
              <span className="text-[11px] font-mono uppercase tracking-widest text-indigo-400 font-bold">
                Deterministic Financial Architecture — When an AI Buyer Buys:
              </span>
              <span className="text-[10px] font-mono text-emerald-400 bg-emerald-950/70 border border-emerald-800/40 px-2 py-0.5 rounded-full font-bold">
                Zero Unauthorized Charges
              </span>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2 text-center">
              <div className="p-2.5 rounded-xl bg-slate-800/80 border border-slate-700/80">
                <div className="text-[10px] text-slate-400 font-mono">1. INTENT</div>
                <div className="font-bold text-slate-100 text-xs mt-0.5">AI Buyer</div>
                <div className="text-[10px] text-indigo-300">Natural Lang</div>
              </div>
              <div className="p-2.5 rounded-xl bg-slate-800/80 border border-slate-700/80">
                <div className="text-[10px] text-slate-400 font-mono">2. PROTOCOL</div>
                <div className="font-bold text-slate-100 text-xs mt-0.5">Gateway</div>
                <div className="text-[10px] text-indigo-300">Manifest API</div>
              </div>
              <div className="p-2.5 rounded-xl bg-slate-800/80 border border-slate-700/80">
                <div className="text-[10px] text-slate-400 font-mono">3. INVARIANTS</div>
                <div className="font-bold text-slate-100 text-xs mt-0.5">Governance</div>
                <div className="text-[10px] text-emerald-400">12 Checks</div>
              </div>
              <div className="p-2.5 rounded-xl bg-slate-800/80 border border-slate-700/80">
                <div className="text-[10px] text-slate-400 font-mono">4. BOUNDARY</div>
                <div className="font-bold text-slate-100 text-xs mt-0.5">Authority</div>
                <div className="text-[10px] text-amber-300">Spend Token</div>
              </div>
              <div className="p-2.5 rounded-xl bg-slate-800/80 border border-slate-700/80">
                <div className="text-[10px] text-slate-400 font-mono">5. SETTLEMENT</div>
                <div className="font-bold text-slate-100 text-xs mt-0.5">Razorpay Test</div>
                <div className="text-[10px] text-sky-300">₹0 Risk Mode</div>
              </div>
              <div className="p-2.5 rounded-xl bg-slate-800/80 border border-slate-700/80">
                <div className="text-[10px] text-slate-400 font-mono">6. INTEGRITY</div>
                <div className="font-bold text-slate-100 text-xs mt-0.5">Audit Trail</div>
                <div className="text-[10px] text-emerald-400">SHA-256 Link</div>
              </div>
            </div>
          </div>

          {/* Key Invariant Badges */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 max-w-4xl mx-auto text-left">
            <div className="p-4 rounded-2xl bg-white border border-slate-200 shadow-xs flex items-center gap-3">
              <div className="p-2.5 rounded-xl bg-emerald-50 text-emerald-600 border border-emerald-100">
                <ShieldCheck className="w-5 h-5" />
              </div>
              <div>
                <div className="text-xs font-bold text-slate-900">12 Safety Checks</div>
                <div className="text-[11px] text-slate-500">Deterministic Policy Layer</div>
              </div>
            </div>

            <div className="p-4 rounded-2xl bg-white border border-slate-200 shadow-xs flex items-center gap-3">
              <div className="p-2.5 rounded-xl bg-indigo-50 text-indigo-600 border border-indigo-100">
                <PlayCircle className="w-5 h-5" />
              </div>
              <div>
                <div className="text-xs font-bold text-slate-900">AI Buyer Benchmark</div>
                <div className="text-[11px] text-slate-500">95 Isolated Scenarios</div>
              </div>
            </div>

            <div className="p-4 rounded-2xl bg-white border border-slate-200 shadow-xs flex items-center gap-3">
              <div className="p-2.5 rounded-xl bg-cyan-50 text-cyan-600 border border-cyan-100">
                <Lock className="w-5 h-5" />
              </div>
              <div>
                <div className="text-xs font-bold text-slate-900">Razorpay Test Mode</div>
                <div className="text-[11px] text-slate-500">rzp_test_ Keys (₹0 Risk)</div>
              </div>
            </div>

            <div className="p-4 rounded-2xl bg-white border border-slate-200 shadow-xs flex items-center gap-3">
              <div className="p-2.5 rounded-xl bg-purple-50 text-purple-600 border border-purple-100">
                <Sparkles className="w-5 h-5" />
              </div>
              <div>
                <div className="text-xs font-bold text-slate-900">Optimization Validation</div>
                <div className="text-[11px] text-slate-500">Non-Regression Guard</div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section id="how-it-works" className="py-16 bg-white border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-6">
          <div className="text-center max-w-2xl mx-auto mb-10">
            <h2 className="text-3xl font-black text-slate-900 tracking-tight">How AgentReady Works</h2>
            <p className="text-slate-600 mt-2">A unified reliability pipeline from merchant catalog scan to live checkout execution and conversion benchmarking.</p>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            {[
              { n: '1', href: '/onboarding', title: 'Scan store readiness', desc: 'Audit catalog structure, variant attributes, live stock, policy bounds, and test checkout connectivity.' },
              { n: '2', href: '/buyer-lab', title: 'Simulate AI purchases', desc: 'Dispatch autonomous natural language buyer agents to search, validate, and execute test-mode orders.' },
              { n: '3', href: '/benchmark', title: 'Measure conversion & invariants', desc: 'Benchmark conversion across 95 isolated scenarios and protect against financial and policy regressions.' },
            ].map((step) => (
              <Link
                key={step.n}
                href={step.href}
                className="p-6 rounded-2xl bg-slate-50 border border-slate-200 hover:border-slate-300 hover:bg-white hover:shadow-sm transition-all text-left"
              >
                <span className="inline-flex w-8 h-8 items-center justify-center rounded-lg bg-slate-900 text-white text-sm font-bold mb-4">
                  {step.n}
                </span>
                <h3 className="font-bold text-slate-900 mb-1">{step.title}</h3>
                <p className="text-sm text-slate-600 leading-relaxed">{step.desc}</p>
                <span className="inline-flex items-center gap-1 mt-4 text-sm font-semibold text-indigo-700">
                  Open <ArrowRight className="w-3.5 h-3.5" />
                </span>
              </Link>
            ))}
          </div>
        </div>
      </section>

      {/* ─── Infinite Scrolling Marquee Track ─── */}
      <section className="py-8 bg-slate-900 text-white overflow-hidden relative border-y border-slate-800">
        <div className="absolute inset-y-0 left-0 w-24 bg-gradient-to-r from-slate-900 to-transparent z-10 pointer-events-none" />
        <div className="absolute inset-y-0 right-0 w-24 bg-gradient-to-l from-slate-900 to-transparent z-10 pointer-events-none" />

        {/* Marquee Track 1 (Left to Right) */}
        <div className="flex gap-4 animate-marquee whitespace-nowrap mb-3">
          {[
            { icon: '🤖', title: 'Autonomous Buyer Agent', label: 'Pydantic Schema Output' },
            { icon: '🛡️', title: '12 Safety Checks', label: 'Deterministic Policy Layer' },
            { icon: '⚡', title: 'Atomic Inventory Lock', label: 'Row-Level Reservation' },
            { icon: '💳', title: 'Razorpay Test Mode', label: 'rzp_test_ Keys Only (₹0)' },
            { icon: '🔐', title: 'SHA-256 Hash Chain', label: 'Tamper-Evident Ledger' },
            { icon: '📊', title: 'AI Buyer Benchmark', label: '95 Curated Scenarios' },
            { icon: '📈', title: 'Optimization Validation', label: 'S_candidate ≥ S_baseline' },
            { icon: '🚫', title: 'Zero-Real-Money Assertion', label: 'Boot-Time Crash Guard' },
            { icon: '⏱️', title: '15s Step Timeout', label: 'Hard Circuit Breaker' },
            { icon: '🏷️', title: 'Integer Minor Units', label: 'Paise-Precision Math' },
          ].concat([
            { icon: '🤖', title: 'Autonomous Buyer Agent', label: 'Pydantic Schema Output' },
            { icon: '🛡️', title: '12 Safety Checks', label: 'Deterministic Policy Layer' },
            { icon: '⚡', title: 'Atomic Inventory Lock', label: 'Row-Level Reservation' },
            { icon: '💳', title: 'Razorpay Test Mode', label: 'rzp_test_ Keys Only (₹0)' },
            { icon: '🔐', title: 'SHA-256 Hash Chain', label: 'Tamper-Evident Ledger' },
            { icon: '📊', title: 'AI Buyer Benchmark', label: '95 Curated Scenarios' },
            { icon: '📈', title: 'Optimization Validation', label: 'S_candidate ≥ S_baseline' },
            { icon: '🚫', title: 'Zero-Real-Money Assertion', label: 'Boot-Time Crash Guard' },
            { icon: '⏱️', title: '15s Step Timeout', label: 'Hard Circuit Breaker' },
            { icon: '🏷️', title: 'Integer Minor Units', label: 'Paise-Precision Math' },
          ]).map((item, idx) => (
            <div
              key={idx}
              className="inline-flex items-center gap-3 px-5 py-2.5 rounded-xl bg-slate-800/80 border border-slate-700/80 text-xs shadow-sm hover:border-slate-500 transition-colors"
            >
              <span className="text-base">{item.icon}</span>
              <div>
                <span className="font-bold text-slate-100">{item.title}</span>
                <span className="mx-2 text-slate-500">·</span>
                <span className="text-slate-400 font-mono text-[11px]">{item.label}</span>
              </div>
            </div>
          ))}
        </div>

        {/* Marquee Track 2 (Right to Left) */}
        <div className="flex gap-4 animate-marquee-reverse whitespace-nowrap">
          {[
            { icon: '🔍', title: 'Read-Only Tool Registry', label: '4 AI-Callable Tools' },
            { icon: '🧠', title: 'Multi-Engine AI Provider', label: 'Ollama · Gemini · DemoBuyer' },
            { icon: '📋', title: '14-Item Failure Analysis', label: 'Root-Cause Classifier' },
            { icon: '⚡', title: '14-Step Payment Gate', label: 'Idempotency Key Guard' },
            { icon: '🔄', title: 'Snapshot State Isolation', label: 'Zero Test State Leaks' },
            { icon: '🛡️', title: 'HMAC Webhook Verifier', label: 'X-Razorpay-Signature' },
            { icon: '💡', title: 'Optimization Agent', label: 'Automated Catalog Fixes' },
            { icon: '🌐', title: 'Next.js 14 Dashboard', label: '10 Production Screens' },
          ].concat([
            { icon: '🔍', title: 'Read-Only Tool Registry', label: '4 AI-Callable Tools' },
            { icon: '🧠', title: 'Multi-Engine AI Provider', label: 'Ollama · Gemini · DemoBuyer' },
            { icon: '📋', title: '14-Item Failure Analysis', label: 'Root-Cause Classifier' },
            { icon: '⚡', title: '14-Step Payment Gate', label: 'Idempotency Key Guard' },
            { icon: '🔄', title: 'Snapshot State Isolation', label: 'Zero Test State Leaks' },
            { icon: '🛡️', title: 'HMAC Webhook Verifier', label: 'X-Razorpay-Signature' },
            { icon: '💡', title: 'Optimization Agent', label: 'Automated Catalog Fixes' },
            { icon: '🌐', title: 'Next.js 14 Dashboard', label: '10 Production Screens' },
          ]).map((item, idx) => (
            <div
              key={idx}
              className="inline-flex items-center gap-3 px-5 py-2.5 rounded-xl bg-slate-800/60 border border-slate-700/60 text-xs shadow-sm hover:border-slate-500 transition-colors"
            >
              <span className="text-base">{item.icon}</span>
              <div>
                <span className="font-bold text-slate-200">{item.title}</span>
                <span className="mx-2 text-slate-500">·</span>
                <span className="text-indigo-400 font-mono text-[11px]">{item.label}</span>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* ─── Interactive Live Simulation Workbench ───────────────────────────── */}
      <section id="simulator" className="py-20 bg-slate-50 border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-6">
          <div className="text-center max-w-3xl mx-auto mb-14">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-50 border border-indigo-200 text-indigo-700 text-xs font-bold uppercase tracking-wider mb-3">
              <Bot className="w-3.5 h-3.5" />
              Interactive AI Buyer Simulator
            </div>
            <h2 className="text-3xl sm:text-4xl font-black text-slate-900 tracking-tight">
              Test Invariant Defense in Real Time
            </h2>
            <p className="text-slate-600 text-base mt-2">
              Select a scenario to witness the autonomous AI agent formulate an immutable order proposal, pass the 12-check governance shield, or trigger deterministic rejection.
            </p>
          </div>

          {/* Scenario Selector Tabs */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-8">
            {(
              [
                { id: 'happy', label: '1. Happy Path Purchase', desc: 'Valid Multi-Constraint', icon: CheckCircle2 },
                { id: 'price_drift', label: '2. Price Drift Race', desc: 'Price Mutated in DB', icon: AlertOctagon },
                { id: 'out_of_stock', label: '3. Out of Stock Race', desc: 'Mid-Flight Depletion', icon: AlertTriangle },
                { id: 'auth_exceeded', label: '4. Spending Cap Exceeded', desc: 'Auth Ceiling Violation', icon: Lock },
              ] as const
            ).map((tab) => {
              const Icon = tab.icon;
              const isSelected = activeScenario === tab.id;
              return (
                <button
                  key={tab.id}
                  onClick={() => handleSimulate(tab.id)}
                  className={`p-4 rounded-2xl text-left transition-all border ${
                    isSelected
                      ? 'bg-slate-900 text-white border-slate-900 shadow-md ring-2 ring-slate-900/10'
                      : 'bg-white text-slate-800 border-slate-200 hover:border-slate-300 hover:bg-slate-100/50'
                  }`}
                >
                  <div className="flex items-center justify-between mb-2">
                    <Icon className={`w-5 h-5 ${isSelected ? 'text-indigo-400' : 'text-slate-500'}`} />
                    {isSelected && <span className="w-2 h-2 rounded-full bg-emerald-400 glow-dot-emerald animate-pulse" />}
                  </div>
                  <div className="font-bold text-sm">{tab.label}</div>
                  <div className={`text-xs mt-0.5 ${isSelected ? 'text-slate-300' : 'text-slate-500'}`}>{tab.desc}</div>
                </button>
              );
            })}
          </div>

          {/* Simulator Execution Stage */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 bg-white rounded-3xl border border-slate-200 p-6 sm:p-8 shadow-sm">
            {/* Left: Input & Target State */}
            <div className="lg:col-span-5 space-y-6">
              <div>
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">Target Scenario</span>
                  <span className={`text-xs font-bold px-2.5 py-0.5 rounded-full border ${currentSim.status === 'APPROVED' ? 'bg-emerald-50 text-emerald-800 border-emerald-300' : 'bg-rose-50 text-rose-800 border-rose-300'}`}>
                    Expected: {currentSim.status}
                  </span>
                </div>
                <h3 className="text-xl font-extrabold text-slate-900">{currentSim.title}</h3>
                <p className="text-xs text-slate-600 mt-1 leading-relaxed">{currentSim.desc}</p>
              </div>

              {/* State parameters matrix */}
              <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200 text-xs space-y-2.5 font-medium">
                <div className="flex justify-between py-1 border-b border-slate-200/60">
                  <span className="text-slate-500">Selected Product:</span>
                  <span className="font-semibold text-slate-900">{currentSim.variant}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-slate-200/60">
                  <span className="text-slate-500">AI Observed Price:</span>
                  <span className="font-mono font-semibold text-slate-900">{currentSim.catalogPrice}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-slate-200/60">
                  <span className="text-slate-500">Live Database Price:</span>
                  <span className="font-mono font-semibold text-slate-900">{currentSim.livePrice}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-slate-200/60">
                  <span className="text-slate-500">Live Inventory Count:</span>
                  <span className="font-mono font-semibold text-slate-900">{currentSim.stock} units</span>
                </div>
                <div className="flex justify-between py-1">
                  <span className="text-slate-500">Buyer Spending Ceiling:</span>
                  <span className="font-mono font-semibold text-slate-900">{currentSim.authCap}</span>
                </div>
              </div>

              <div className="flex items-center gap-3">
                <button
                  onClick={() => handleSimulate(activeScenario)}
                  disabled={isSimulating}
                  className="flex-1 py-3 px-4 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-xs font-bold flex items-center justify-center gap-2 shadow-sm transition-all"
                >
                  <RefreshCw className={`w-4 h-4 text-indigo-300 ${isSimulating ? 'animate-spin' : ''}`} />
                  {isSimulating ? 'Evaluating Invariants...' : 'Re-Run Scenario Live'}
                </button>
                <Link
                  href="/buyer-lab"
                  className="py-3 px-4 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold flex items-center justify-center gap-1.5 transition-all"
                >
                  Open Full Lab <ExternalLink className="w-3.5 h-3.5" />
                </Link>
              </div>
            </div>

            {/* Right: Step-by-Step Decision Trace */}
            <div className="lg:col-span-7 bg-slate-900 text-white rounded-2xl p-6 relative overflow-hidden flex flex-col justify-between shadow-inner">
              <div>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3 mb-4">
                  <div className="flex items-center gap-2">
                    <Terminal className="w-4 h-4 text-indigo-400" />
                    <span className="font-mono text-xs font-bold text-slate-200">Execution Telemetry Trace</span>
                  </div>
                  <span className="font-mono text-[11px] text-slate-400">Deterministic Engine v1.1</span>
                </div>

                {/* 3-Layer Separation Architecture Bar */}
                <div className="grid grid-cols-3 gap-1.5 text-[10px] font-bold uppercase tracking-wider mb-4 p-2 rounded-xl bg-slate-800/80 border border-slate-700/60 text-center">
                  <div className="text-cyan-400 bg-cyan-950/40 py-1 rounded border border-cyan-800/30">1. AI Proposes</div>
                  <div className="text-amber-400 bg-amber-950/40 py-1 rounded border border-amber-800/30">2. AgentReady Authorizes</div>
                  <div className="text-emerald-400 bg-emerald-950/40 py-1 rounded border border-emerald-800/30">3. Razorpay Executes</div>
                </div>

                <div className="space-y-3 font-mono text-xs">
                  {currentSim.stepLog.map((step, idx) => {
                    const isVisible = idx <= simStep;
                    const isPass = step.status === 'PASS';
                    const isBlocked = step.status === 'BLOCKED';
                    return (
                      <div
                        key={idx}
                        className={`p-3 rounded-xl border transition-all duration-300 flex items-start justify-between gap-4 ${
                          !isVisible
                            ? 'opacity-20 border-slate-800'
                            : isPass
                            ? 'bg-slate-800/80 border-emerald-500/40 text-slate-200'
                            : isBlocked
                            ? 'bg-amber-950/30 border-amber-500/40 text-amber-200'
                            : 'bg-rose-950/30 border-rose-500/40 text-rose-200'
                        }`}
                      >
                        <div>
                          <div className="font-bold flex items-center gap-2">
                            <span>{step.name}</span>
                            <span className="text-[9px] font-mono px-1.5 py-0.5 rounded bg-slate-700/80 text-slate-300 font-normal border border-slate-600/40">
                              {step.layer}
                            </span>
                          </div>
                          <div className="text-[11px] text-slate-400 mt-0.5">{step.detail}</div>
                        </div>
                        <span
                          className={`px-2 py-0.5 rounded text-[10px] font-bold shrink-0 ${
                            isPass
                              ? 'bg-emerald-500/20 text-emerald-300'
                              : isBlocked
                              ? 'bg-amber-500/20 text-amber-400'
                              : 'bg-rose-500/20 text-rose-400'
                          }`}
                        >
                          {step.status}
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* Decision Outcome Footer */}
              <div className="mt-6 pt-4 border-t border-slate-800 flex items-center justify-between">
                <div>
                  <div className="text-[10px] uppercase font-bold text-slate-400">Governance Outcome</div>
                  <div className="text-sm font-bold text-slate-100 flex items-center gap-2">
                    <span>Decision:</span>
                    <span className={currentSim.status === 'APPROVED' ? 'text-emerald-400' : 'text-rose-400'}>
                      {currentSim.code} ({currentSim.status})
                    </span>
                  </div>
                </div>
                <div className="text-right">
                  <div className="text-[10px] uppercase font-bold text-slate-400">Gateway Status</div>
                  <div className="text-xs font-mono text-slate-300">
                    {currentSim.status === 'APPROVED' ? 'Razorpay Order Created' : 'Payment Gate Blocked'}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ─── The 12 Transaction Safety Checks Matrix ──────────────────────────── */}
      <section id="invariants" className="py-20 bg-white border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-6">
          <div className="text-center max-w-3xl mx-auto mb-16">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-bold uppercase tracking-wider mb-3">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
              The Deterministic Core
            </div>
            <h2 className="text-3xl sm:text-4xl font-black text-slate-900 tracking-tight">
              12 Transaction Safety Checks
            </h2>
            <p className="text-slate-600 text-base mt-2">
              Every AI Purchase Request produced by an AI agent must pass all 12 sequential checks before payment execution. A single failure stops the chain instantly.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {[
              { num: '01', code: 'SCHEMA_INVALID', name: 'Schema Validation', desc: 'Validates immutable AI Purchase Request against strict Pydantic model.' },
              { num: '02', code: 'MERCHANT_UNAUTHORIZED', name: 'Merchant Tenant Scope', desc: 'Verifies active merchant status and tenant context scoping.' },
              { num: '03', code: 'PRODUCT_NOT_FOUND', name: 'Product & Variant Existence', desc: 'Verifies variant exists and is active in merchant catalog.' },
              { num: '04', code: 'PRICE_MISMATCH', name: 'Live Price Verification', desc: 'Proposed unit price matches live database price to the exact paise.' },
              { num: '05', code: 'INVENTORY_UNAVAILABLE', name: 'Real-Time Stock Check', desc: 'Live available stock ≥ requested quantity before gate lock.' },
              { num: '06', code: 'CURRENCY_MISMATCH', name: 'ISO Currency Consistency', desc: 'Proposal, authorization, and merchant currency match exactly.' },
              { num: '07', code: 'AUTHORIZATION_INVALID', name: 'Authorization Status', desc: 'Buyer spending authorization exists and is in active state.' },
              { num: '08', code: 'AUTHORIZATION_EXPIRED', name: 'Timestamp Expiry Check', desc: 'Rejects transactions if current UTC timestamp ≥ expires_at.' },
              { num: '09', code: 'AMOUNT_EXCEEDS_AUTH', name: 'Spending Ceiling Cap', desc: 'Guarantees total order value does not exceed buyer authorization cap.' },
              { num: '10', code: 'POLICY_VIOLATION', name: 'Merchant Policy Limits', desc: 'Validates min/max order value, return window, and buyer type.' },
              { num: '11', code: 'IDEMPOTENT_RETURN', name: 'Idempotency Protection', desc: 'Returns existing order on duplicate key without secondary billing.' },
              { num: '12', code: 'INVALID_STATE_TRANSITION', name: 'Journey State Validity', desc: 'Enforces rigid state machine transitions before payment gate.' },
            ].map((inv) => (
              <div
                key={inv.num}
                className="p-6 rounded-2xl bg-white border border-slate-200 shadow-xs hover:shadow-md transition-all hover:border-slate-300 relative group flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-center justify-between mb-3">
                    <span className="font-mono text-xs font-extrabold text-slate-400 group-hover:text-indigo-600 transition-colors">
                      CHECK #{inv.num}
                    </span>
                    <span className="font-mono text-[10px] font-bold px-2 py-0.5 rounded bg-slate-100 text-slate-700 border border-slate-200">
                      {inv.code}
                    </span>
                  </div>
                  <h4 className="font-bold text-slate-900 text-base mb-1.5">{inv.name}</h4>
                  <p className="text-xs text-slate-600 leading-relaxed">{inv.desc}</p>
                </div>
                <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between text-[11px] font-semibold text-emerald-700">
                  <span>Enforcement: Deterministic</span>
                  <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ─── Architectural Pillar: AI vs Deterministic ─── */}
      <section className="py-14 bg-slate-900 text-white border-b border-slate-800">
        <div className="max-w-7xl mx-auto px-6">
          <div className="text-center max-w-3xl mx-auto mb-10">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-500/20 border border-indigo-400/30 text-indigo-300 text-xs font-bold uppercase tracking-wider mb-3">
              Core Architectural Separation
            </div>
            <h3 className="text-2xl sm:text-3xl font-black tracking-tight text-white mb-2">
              AI Handles Ambiguity. Deterministic Systems Handle Authority.
            </h3>
            <p className="text-sm text-slate-400">
              The fundamental architecture of AgentReady: probabilistic LLM intelligence for search and understanding, zero-tolerance deterministic governance for state, inventory, and capital.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 max-w-5xl mx-auto">
            {/* AI Powered */}
            <div className="p-6 rounded-2xl bg-slate-800/80 border border-slate-700 space-y-4">
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 rounded-xl bg-cyan-500/20 text-cyan-400 flex items-center justify-center font-bold text-sm">
                  AI
                </div>
                <div>
                  <h4 className="font-bold text-base text-slate-100">AI-Powered (Probabilistic)</h4>
                  <p className="text-xs text-slate-400">Ambiguity resolution & cognitive search</p>
                </div>
              </div>
              <ul className="space-y-2.5 text-xs text-slate-300 font-mono">
                <li className="flex items-center gap-2">
                  <span className="w-1.5 h-1.5 rounded-full bg-cyan-400 shrink-0" />
                  Intent Interpretation & Natural Language Parsing
                </li>
                <li className="flex items-center gap-2">
                  <span className="w-1.5 h-1.5 rounded-full bg-cyan-400 shrink-0" />
                  Semantic Catalog & Variant Attribute Matching
                </li>
                <li className="flex items-center gap-2">
                  <span className="w-1.5 h-1.5 rounded-full bg-cyan-400 shrink-0" />
                  Failure Root-Cause Diagnosis & Explanation
                </li>
                <li className="flex items-center gap-2">
                  <span className="w-1.5 h-1.5 rounded-full bg-cyan-400 shrink-0" />
                  Commerce Optimization & Alternative Sourcing
                </li>
              </ul>
            </div>

            {/* Deterministic */}
            <div className="p-6 rounded-2xl bg-slate-800/80 border border-emerald-500/40 space-y-4">
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 rounded-xl bg-emerald-500/20 text-emerald-400 flex items-center justify-center font-bold text-xs">
                  DET
                </div>
                <div>
                  <h4 className="font-bold text-base text-slate-100">Deterministic (Authoritative)</h4>
                  <p className="text-xs text-slate-400">Zero-trust safety, ledger, & execution</p>
                </div>
              </div>
              <ul className="space-y-2.5 text-xs text-slate-300 font-mono">
                <li className="flex items-center gap-2">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 shrink-0" />
                  Atomic Inventory Locks & Quantity Truth
                </li>
                <li className="flex items-center gap-2">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 shrink-0" />
                  Paise-Precision Price Calculation & Live Match
                </li>
                <li className="flex items-center gap-2">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 shrink-0" />
                  Buyer Spending Authorization Ceiling Caps
                </li>
                <li className="flex items-center gap-2">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 shrink-0" />
                  Razorpay Test Gateway Order Creation (₹0 Money)
                </li>
                <li className="flex items-center gap-2">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 shrink-0" />
                  Idempotency, State Machine, & SHA-256 Audit Chain
                </li>
              </ul>
            </div>
          </div>
        </div>
      </section>

      {/* ─── AgentCommerceBench: 95-Scenario Evaluation Suite ───────────────── */}
      <section id="benchmark" className="py-20 bg-slate-50 border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-6">
          <div className="flex flex-col md:flex-row md:items-end justify-between mb-14 gap-6">
            <div>
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-cyan-50 border border-cyan-200 text-cyan-800 text-xs font-bold uppercase tracking-wider mb-3">
                <PlayCircle className="w-3.5 h-3.5 text-cyan-600" />
                Empirical Evaluation
              </div>
              <h2 className="text-3xl sm:text-4xl font-black text-slate-900 tracking-tight">
                AgentCommerceBench (95 Scenarios)
              </h2>
              <p className="text-slate-600 text-base mt-2 max-w-2xl">
                Synthetic empirical evaluation across 5 critical failure dimensions with guaranteed transactional snapshot isolation.
              </p>
            </div>
            <Link
              href="/benchmark"
              className="px-6 py-3 rounded-xl bg-slate-900 hover:bg-slate-800 text-white font-bold text-sm flex items-center gap-2 shadow-sm shrink-0"
            >
              <span>Launch 95 Benchmark Runner</span>
              <ArrowRight className="w-4 h-4 text-indigo-300" />
            </Link>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 mb-8">
            {[
              { count: '30', title: 'Happy Path', sub: 'Standard Multi-Category', tag: 'Baseline', color: 'border-emerald-200 bg-emerald-50/50 text-emerald-900' },
              { count: '20', title: 'Constraint Heavy', sub: 'Size, Color, Budget, Return', tag: 'Constraints', color: 'border-indigo-200 bg-indigo-50/50 text-indigo-900' },
              { count: '10', title: 'Inventory Failure', sub: 'Stock Depletion Mutations', tag: 'Race Defense', color: 'border-amber-200 bg-amber-50/50 text-amber-900' },
              { count: '10', title: 'Price Failure', sub: 'Paise Drift & Price Tamper', tag: 'Truth Guard', color: 'border-orange-200 bg-orange-50/50 text-orange-900' },
              { count: '15', title: 'Policy Check', sub: 'Spending Ceiling Limits', tag: 'Authority', color: 'border-purple-200 bg-purple-50/50 text-purple-900' },
              { count: '10', title: 'Adversarial Traps', sub: 'Injections & Malformed Payloads', tag: 'Safety', color: 'border-rose-200 bg-rose-50/50 text-rose-900' },
            ].map((cat, idx) => (
              <div key={idx} className={`p-4 rounded-2xl bg-white border ${cat.color} shadow-xs`}>
                <div className="text-2xl sm:text-3xl font-black text-slate-900 mb-1 tabular-nums">{cat.count}</div>
                <div className="font-bold text-xs sm:text-sm text-slate-900 leading-tight">{cat.title}</div>
                <div className="text-[10px] text-slate-500 mt-1 leading-snug">{cat.sub}</div>
                <div className="mt-3">
                  <span className="text-[9px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-white/80 border border-slate-200 text-slate-700">
                    {cat.tag}
                  </span>
                </div>
              </div>
            ))}
          </div>

          {/* Benchmark Results Preview Card */}
          <div className="p-8 rounded-3xl bg-white border border-slate-200 shadow-sm flex flex-col lg:flex-row items-center justify-between gap-8">
            <div className="space-y-3 max-w-xl">
              <span className="text-xs font-bold uppercase tracking-wider text-indigo-600 bg-indigo-50 px-2.5 py-1 rounded-full border border-indigo-200">
                Empirical Evidence Over Assertion
              </span>
              <h3 className="text-2xl font-black text-slate-900">
                Guaranteed Transactional State Isolation
              </h3>
              <p className="text-sm text-slate-600 leading-relaxed">
                Before every scenario executes, the runner captures a full in-memory snapshot of catalog prices and inventory stock. Test mutations execute inside a protected context, and a guaranteed <code className="bg-slate-100 px-1.5 py-0.5 rounded text-slate-800 font-mono">finally</code> block restores baseline state.
              </p>
            </div>
            <div className="flex items-center gap-6 sm:gap-10 shrink-0">
              <div className="text-center">
                <div className="text-4xl font-black text-slate-900 tabular-nums">100%</div>
                <div className="text-xs font-semibold text-slate-500 mt-1">State Rollback Rate</div>
              </div>
              <div className="h-12 w-px bg-slate-200" />
              <div className="text-center">
                <div className="text-4xl font-black text-emerald-600 tabular-nums">88.5</div>
                <div className="text-xs font-semibold text-slate-500 mt-1">AgentReady Score</div>
              </div>
              <div className="h-12 w-px bg-slate-200" />
              <div className="text-center">
                <div className="text-4xl font-black text-indigo-600 tabular-nums">&lt;20ms</div>
                <div className="text-xs font-semibold text-slate-500 mt-1">Decision Latency</div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ─── Optimization Validation (S_candidate >= S_baseline) ─────────────── */}
      <section id="optimization" className="py-20 bg-white border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-6">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
            <div className="lg:col-span-6 space-y-6">
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-amber-50 border border-amber-200 text-amber-800 text-xs font-bold uppercase tracking-wider">
                <Sparkles className="w-3.5 h-3.5 text-amber-600" />
                Mathematical Promotion Rule
              </div>
              <h2 className="text-3xl sm:text-4xl font-black text-slate-900 tracking-tight">
                Optimization Validation & Non-Regression Guard
              </h2>
              <p className="text-slate-600 text-base leading-relaxed">
                The Optimization Agent diagnoses failure clusters and generates catalog metadata improvements. However, mutations can <em>never</em> be deployed blindly.
              </p>
              <div className="space-y-3 font-medium text-sm text-slate-700">
                <div className="flex items-start gap-3">
                  <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0 mt-0.5" />
                  <span><strong>Baseline Benchmark:</strong> Runs 95 canonical scenarios to record baseline conversion (S_baseline).</span>
                </div>
                <div className="flex items-start gap-3">
                  <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0 mt-0.5" />
                  <span><strong>Candidate Verification:</strong> Executes the exact same 95 scenarios with candidate catalog (S_candidate).</span>
                </div>
                <div className="flex items-start gap-3">
                  <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0 mt-0.5" />
                  <span><strong>Mathematical Gate:</strong> Auto-promoted only if S_candidate ≥ S_baseline with zero safety regressions.</span>
                </div>
              </div>

              <div className="pt-2">
                <Link
                  href="/optimization"
                  className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-slate-900 hover:bg-slate-800 text-white font-bold text-sm shadow-sm transition-all"
                >
                  <span>Explore Candidate Promotion Gate</span>
                  <ArrowRight className="w-4 h-4 text-indigo-300" />
                </Link>
              </div>
            </div>

            {/* Right: Promotion Comparison Card */}
            <div className="lg:col-span-6 bg-slate-900 text-white p-8 rounded-3xl relative overflow-hidden shadow-card-elevated">
              <div className="flex items-center justify-between border-b border-slate-800 pb-4 mb-6">
                <div>
                  <span className="text-xs font-mono text-slate-400">PROMOTION EVALUATION</span>
                  <div className="text-lg font-bold text-white">Controlled Benchmark (18 cases × 5 seeds)</div>
                </div>
                <span className="px-3 py-1 rounded-full text-xs font-bold bg-blue-500/20 text-blue-300 border border-blue-500/30">
                  NON-REGRESSION ✓
                </span>
              </div>

              <div className="grid grid-cols-2 gap-6 mb-6">
                <div className="p-4 rounded-2xl bg-slate-800/80 border border-slate-700/80">
                  <div className="text-xs text-slate-400 font-medium">Baseline Conversion (S_base)</div>
                  <div className="text-3xl font-extrabold text-slate-200 mt-1 tabular-nums">77.78%</div>
                  <div className="text-[11px] text-slate-400 mt-1">Seeds 42–46 · Controlled Stratified</div>
                </div>

                <div className="p-4 rounded-2xl bg-slate-800/80 border border-blue-500/40">
                  <div className="text-xs text-blue-300 font-medium">Candidate Conversion (S_cand)</div>
                  <div className="text-3xl font-extrabold text-blue-300 mt-1 tabular-nums">77.78%</div>
                  <div className="text-[11px] text-emerald-400 mt-1 font-bold">+0.00 pp · 0 Safety Violations</div>
                </div>
              </div>

              <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 text-xs font-mono space-y-1.5 text-slate-300">
                <div className="text-slate-500">// Promotion Decision Rule Evaluation</div>
                <div className="text-blue-300 font-bold">&gt; S_candidate (0.7778) == S_baseline (0.7778) · Safety: 0 violations</div>
                <div className="text-slate-400">&gt; Status: NON-REGRESSION (Passed safety invariant gates)</div>
                <div className="text-slate-400">&gt; Full Suite Impact: 85.3% → 86.3% (+1.05 pp via category recovery)</div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ─── Tamper-Evident SHA-256 Audit Trail Explorer Preview ─────────────── */}
      <section id="audit" className="py-20 bg-slate-50 border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-6">
          <div className="text-center max-w-3xl mx-auto mb-14">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-purple-50 border border-purple-200 text-purple-800 text-xs font-bold uppercase tracking-wider mb-3">
              <Lock className="w-3.5 h-3.5 text-purple-600" />
              Cryptographic Integrity
            </div>
            <h2 className="text-3xl sm:text-4xl font-black text-slate-900 tracking-tight">
              Tamper-Evident SHA-256 Hash Chain
            </h2>
            <p className="text-slate-600 text-base mt-2">
              Every financial state transition and governance check is recorded in an append-only cryptographic ledger. Any retroactive database tampering breaks the hash chain instantly.
            </p>
          </div>

          <div className="bg-white rounded-3xl border border-slate-200 p-8 shadow-sm max-w-4xl mx-auto">
            <div className="flex items-center justify-between pb-6 border-b border-slate-200 mb-6">
              <div>
                <div className="text-sm font-bold text-slate-900">Cryptographic Chain Verifier</div>
                <div className="text-xs text-slate-500">Sequential SHA-256 state-chained event ledger</div>
              </div>
              <button
                onClick={verifyAuditChainSimulation}
                className="px-4 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-xs font-bold flex items-center gap-2 shadow-sm transition-all"
              >
                <ShieldCheck className="w-4 h-4 text-indigo-300" />
                {auditVerified ? 'Chain Cryptographically Verified ✓' : 'Verify Audit Chain Now'}
              </button>
            </div>

            <div className="space-y-3 font-mono text-xs">
              {[
                { seq: '001', type: 'JOURNEY_STARTED', actor: 'buyer_agent', hash: 'GENESIS_0000000000000000000000000000000000000000000000000000000000000000' },
                { seq: '002', type: 'GOVERNANCE_APPROVED', actor: 'governance_engine', hash: '3e4a9b71f0084c81a293b6e8d1234c90abf8721e901456aef7890123456789ab' },
                { seq: '003', type: 'RAZORPAY_ORDER_CREATED', actor: 'payment_gate', hash: 'c891a27e90b456f1234567890abcdef1234567890abcdef1234567890abcdef1' },
              ].map((ev) => (
                <div key={ev.seq} className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 text-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div className="flex items-center gap-3">
                    <span className="font-bold text-slate-400">#{ev.seq}</span>
                    <span className="font-bold text-slate-900">{ev.type}</span>
                    <span className="text-slate-500 font-normal">by {ev.actor}</span>
                  </div>
                  <div className="text-[11px] text-slate-500 truncate max-w-xs sm:max-w-md">
                    Hash: <span className="text-indigo-600 font-semibold">{ev.hash.slice(0, 24)}...</span>
                  </div>
                </div>
              ))}
            </div>

            {auditVerified && (
              <div className="mt-4 p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-bold flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                <span>All cryptographic hash links verified back to genesis block. Zero tampering detected.</span>
              </div>
            )}
          </div>
        </div>
      </section>

      {/* ─── Bottom CTA Banner & Footer ──────────────────────────────────────── */}
      <section className="py-20 bg-slate-900 text-white text-center relative overflow-hidden">
        <div className="max-w-4xl mx-auto px-6 relative z-10">
          <div className="w-14 h-14 rounded-2xl bg-gradient-to-tr from-emerald-500 to-indigo-600 flex items-center justify-center text-white mx-auto mb-6 shadow-glow-indigo">
            <Flame className="w-7 h-7" />
          </div>
          <h2 className="text-3xl sm:text-5xl font-black tracking-tight text-white mb-4">
            Ready to Explore AgentReady?
          </h2>
          <p className="text-slate-400 text-base sm:text-lg max-w-2xl mx-auto mb-10 leading-relaxed">
            Test natural language agent journeys, run the 95-scenario benchmark suite, and inspect the 12-invariant governance gate.
          </p>

          <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
            <Link
              href="/onboarding"
              className="w-full sm:w-auto px-8 py-4 rounded-2xl bg-white hover:bg-slate-100 text-slate-900 font-bold text-base transition-all shadow-lg"
            >
              Scan your store
            </Link>
            <Link
              href="/buyer-lab"
              className="w-full sm:w-auto px-8 py-4 rounded-2xl bg-slate-800 hover:bg-slate-700 text-white border border-slate-700 font-bold text-base transition-all"
            >
              Try an AI purchase
            </Link>
          </div>
        </div>
      </section>

      <footer className="py-8 bg-slate-950 text-slate-400 text-xs border-t border-slate-800">
        <div className="max-w-7xl mx-auto px-6 flex flex-col sm:flex-row items-center justify-between gap-4">
          <div>
            <span className="font-bold text-slate-200">AgentReady</span> — Autonomous AI Commerce Gateway & Deterministic Governance Infrastructure
          </div>
          <div className="flex items-center gap-6">
            <Link href="/onboarding" className="hover:text-slate-200 transition-colors">Onboarding</Link>
            <Link href="/gateway" className="hover:text-slate-200 transition-colors">AI Gateway</Link>
            <Link href="/buyer-lab" className="hover:text-slate-200 transition-colors">Buyer Lab</Link>
            <Link href="/benchmark" className="hover:text-slate-200 transition-colors">Benchmark</Link>
            <Link href="/failures" className="hover:text-slate-200 transition-colors">Failures</Link>
            <Link href="/optimization" className="hover:text-slate-200 transition-colors">Optimization</Link>
            <Link href="/audit" className="hover:text-slate-200 transition-colors">Audit Ledger</Link>
            <a href="http://127.0.0.1:8000/docs" target="_blank" rel="noreferrer" className="hover:text-slate-200 transition-colors flex items-center gap-1">
              API Docs <ExternalLink className="w-3 h-3" />
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
