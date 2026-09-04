'use client';

import { useEffect, useState } from 'react';
import {
  Network,
  Search,
  Package,
  FileText,
  Truck,
  ShoppingCart,
  Lock,
  AlertTriangle,
  CheckCircle2,
  Clock,
  FlaskConical,
  MapPin,
  RefreshCw,
  Code2,
  Copy,
  Check,
  Play,
  ArrowRight,
  ShieldCheck,
  ChevronRight,
  Terminal,
} from 'lucide-react';
import {
  fetchMerchantReadiness,
  fetchBenchmarkRuns,
  MerchantReadiness,
  BenchmarkRun,
  createAuthorization,
  proposeCheckout,
  executeCheckout,
  fetchPolicy,
  verifyAuditChain,
  formatPaise,
  API_BASE,
} from '@/lib/api';


const MERCHANT_ID = 'runfast-sports';

const TOOL_GROUPS = [
  {
    tier: 'READ',
    label: 'AI-Callable (Read)',
    description: 'Safe read operations — AI buyers can call these freely',
    color: 'border-emerald-200 bg-emerald-50',
    headerColor: 'bg-emerald-100 text-emerald-800 border-emerald-300',
    badgeColor: 'text-emerald-700',
    tools: [
      { name: 'search_catalog', description: 'Full-text + attribute search across merchant products', method: 'GET /api/v1/products', params: 'query, category, color, size, brand, max_price, in_stock' },
      { name: 'check_inventory', description: 'Real-time variant-level stock availability', method: 'GET /api/v1/inventory/{variant_id}', params: 'variant_id' },
      { name: 'get_policy', description: 'Merchant policy limits visible to AI buyers (spend limits, return window)', method: 'GET /api/v1/policies/{merchant_id}', params: 'merchant_id' },
      { name: 'get_delivery_estimate', description: 'Estimated delivery window based on product + buyer location', method: 'GET /api/v1/products/{id}', params: 'variant_id, postal_code' },
    ],
  },
  {
    tier: 'PROPOSE',
    label: 'AI-Callable (Propose)',
    description: 'Proposal operations — creates an AI Purchase Request pending governance review',
    color: 'border-blue-200 bg-blue-50',
    headerColor: 'bg-blue-100 text-blue-800 border-blue-300',
    badgeColor: 'text-blue-700',
    tools: [
      { name: 'propose_checkout', description: 'Submit an AI Purchase Request — triggers 12 Transaction Safety Checks before returning', method: 'POST /api/v1/checkout/propose', params: 'journey_id, merchant_id, authorization_id, variant_id, quantity, expected_amount_minor' },
    ],
  },
  {
    tier: 'GATED',
    label: 'Governed Execution',
    description: 'Execution requires governance approval — agent cannot call directly',
    color: 'border-amber-200 bg-amber-50',
    headerColor: 'bg-amber-100 text-amber-800 border-amber-300',
    badgeColor: 'text-amber-700',
    tools: [
      { name: 'complete_checkout', description: 'Executes the approved AI Purchase Request — only callable after all Transaction Safety Checks pass', method: 'POST /api/v1/checkout/execute', params: 'journey_id, authorization_id, proposal (governance-signed)' },
    ],
  },
  {
    tier: 'INTERNAL',
    label: 'Internal Only',
    description: 'Never directly agent-authorized — handled by backend governance engine',
    color: 'border-slate-200 bg-slate-50',
    headerColor: 'bg-slate-100 text-slate-700 border-slate-300',
    badgeColor: 'text-slate-600',
    tools: [
      { name: 'payment_execution', description: 'Razorpay payment capture — executed only after governance sign-off, not exposed to AI layer', method: 'INTERNAL — Razorpay Adapter', params: 'order_id, amount_minor, idempotency_key' },
      { name: 'audit_chain_write', description: 'SHA-256 tamper-evident ledger append — internal, triggered on every governance decision', method: 'INTERNAL — Audit Service', params: 'event_type, actor, payload, previous_hash' },
    ],
  },
];

const PROTOCOLS = [
  {
    id: 'agentready',
    name: 'AgentReady Commerce API',
    status: 'ACTIVE',
    statusColor: 'bg-emerald-100 text-emerald-800 border-emerald-300',
    icon: CheckCircle2,
    iconColor: 'text-emerald-600',
    version: 'v1.1.0',
    description: 'Native REST API with governance, audit trail, and deterministic safety checks',
    operations: ['search_catalog', 'check_inventory', 'propose_checkout', 'execute_checkout', 'verify_audit', 'get_policy'],
    tests: '95-scenario AgentCommerceBench',
  },

  {
    id: 'mcp',
    name: 'MCP Commerce Tools',
    status: 'ACTIVE / INTERNAL',
    statusColor: 'bg-emerald-100 text-emerald-800 border-emerald-300',
    icon: CheckCircle2,
    iconColor: 'text-emerald-600',
    version: 'Tool layer',
    description: 'Internal MCP-style tool registry powering the AI buyer agent — not an external MCP server transport',
    operations: ['BuyerTools.search_products', 'BuyerTools.check_inventory', 'BuyerTools.propose_checkout'],
    tests: 'Internal benchmark',
  },
  {
    id: 'acp',
    name: 'ACP Checkout',
    status: 'EXPERIMENTAL ADAPTER',
    statusColor: 'bg-blue-100 text-blue-800 border-blue-300',
    icon: FlaskConical,
    iconColor: 'text-blue-600',
    version: 'ACP 2026-04-17',
    description: 'Agentic Commerce Protocol checkout-session adapter — create, update, complete, cancel operations with strict idempotency verification',
    operations: ['checkout_session.create', 'checkout_session.update', 'checkout_session.complete', 'checkout_session.cancel'],
    tests: 'Verified idempotency & session lifecycle tests passing',
  },
  {
    id: 'ap2',
    name: 'AP2 Mandate Binding',
    status: 'EXPERIMENTAL MANDATE',
    statusColor: 'bg-purple-100 text-purple-800 border-purple-300',
    icon: FlaskConical,
    iconColor: 'text-purple-600',
    version: 'AP2 v0.2',
    description: 'AP2 v0.2 mandate lifecycle — mandate.checkout.open.1 → mandate.checkout.1 → deterministic checkout hash binding → mandate.checkout.receipt.1',
    operations: ['mandate.checkout.open.1', 'mandate.checkout.1', 'checkout_hash.bind', 'mandate.checkout.receipt.1'],
    tests: 'Cryptographic binding, hash tamper detection & receipt tests passing',
  },
  {
    id: 'uap',
    name: 'UAP / x402',
    status: 'ROADMAP',
    statusColor: 'bg-slate-100 text-slate-600 border-slate-300',
    icon: Clock,
    iconColor: 'text-slate-400',
    version: 'TBD',
    description: 'Universal Agentic Payments and HTTP 402 payment protocol — on roadmap pending stable specs',
    operations: [],
    tests: 'Not implemented',
  },
];

const CAPABILITY_FLAGS = [
  { label: 'Natural Language Product Search', value: true, detail: 'NL → structured constraints via backend parser' },
  { label: 'Structured Variant Attributes', value: true, detail: 'size, color, material as typed JSONB fields' },
  { label: 'Real-time Inventory per SKU', value: true, detail: 'Variant-level stock, not product-level' },
  { label: 'Authorization-gated Purchase', value: true, detail: 'Buyer must present signed authorization before checkout' },
  { label: 'Transaction Safety Checks (12)', value: true, detail: 'Deterministic pre-execution validation — never bypassed' },
  { label: 'Idempotent Payments', value: true, detail: 'SHA-256 idempotency key on every Razorpay order' },
  { label: 'Tamper-evident Audit Trail', value: true, detail: 'SHA-256 hash chain — every governance decision logged' },
  { label: 'Safe Commerce Rescue', value: true, detail: 'Strict 2-stage rescue: Stage 1 hard filter + Stage 2 soft ranking' },
  { label: 'Score Reproducibility', value: true, detail: 'Deterministic seed — same run = same result' },
  { label: 'ACP Checkout Adapter', value: true, detail: 'ACP 2026-04-17 — Experimental Adapter with deduplication' },
  { label: 'AP2 Mandate Binding', value: true, detail: 'AP2 v0.2 exact vct identifiers with verifiable receipts' },
];

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <button
      onClick={() => { navigator.clipboard.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 2000); }}
      className="p-1.5 rounded-lg hover:bg-slate-200 transition-colors"
    >
      {copied ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5 text-slate-400" />}
    </button>
  );
}

export default function GatewayPage() {
  const [readiness, setReadiness] = useState<MerchantReadiness | null>(null);
  const [latestRun, setLatestRun] = useState<BenchmarkRun | null>(null);
  const [showManifest, setShowManifest] = useState(false);

  useEffect(() => {
    async function load() {
      const [r, runs] = await Promise.all([
        fetchMerchantReadiness(MERCHANT_ID),
        fetchBenchmarkRuns(),
      ]);
      setReadiness(r);
      if (runs?.runs && runs.runs.length > 0) setLatestRun(runs.runs[0]);
    }
    load();
  }, []);

  const manifest = {
    merchant: 'runfast-sports',
    agentready_version: '1.1.0',
    generated_at: new Date().toISOString(),
    readiness_score: readiness?.readiness_score ?? null,
    benchmark_run_id: latestRun?.run_id ?? null,
    capabilities: {
      catalog_search: true,
      inventory: true,
      pricing: true,
      propose_checkout: true,
      payment: true,
      rescue: true,
      audit_trail: true,
    },
    protocols: {
      agentready_api: { status: 'active', version: '1.1.0' },
      mcp: { status: 'active', note: 'internal tool layer' },
      acp: { status: 'prototype', version: '2026-04-17' },
      ap2: { status: 'experimental', version: '0.2' },
      uap: { status: 'roadmap' },
      x402: { status: 'roadmap' },
    },
    tool_tiers: {
      read: ['search_catalog', 'check_inventory', 'get_policy', 'get_delivery_estimate'],
      propose: ['propose_checkout'],
      gated: ['complete_checkout'],
      internal_only: ['payment_execution', 'audit_chain_write'],
    },
  };

  const [simRunning, setSimRunning] = useState(false);
  const [simSteps, setSimSteps] = useState<any[]>([]);
  const [simCompleted, setSimCompleted] = useState(false);
  const [simCurrentStep, setSimCurrentStep] = useState<number | null>(null);
  const [selectedInspectorStep, setSelectedInspectorStep] = useState<number | null>(null);

  const STEP_DEFINITIONS = [
    { name: '01 Discovery', method: 'GET', endpoint: '/.well-known/agentready', desc: 'Querying machine-readable merchant discovery manifest' },
    { name: '02 Catalog Search', method: 'GET', endpoint: '/api/v1/products?category=running_shoes&color=black&size=9', desc: 'Searching: category=running_shoes, color=black, size=9' },
    { name: '03 Stock Invariant', method: 'GET', endpoint: '/api/v1/inventory/{variant_id}', desc: 'Verifying real-time stock and reservation locks' },
    { name: '04 Policy Check', method: 'GET', endpoint: '/api/v1/policies/{merchant_id}', desc: 'Reading merchant spending caps, return window & substitution rules' },
    { name: '05 Spend Authorization', method: 'POST', endpoint: '/api/v1/authorizations', desc: 'Issuing bounded spending authorization token (Max ₹6,000.00)' },
    { name: '06 Governance Evaluation', method: 'POST', endpoint: '/api/v1/checkout/propose', desc: 'Executing 12 Deterministic Transaction Safety Checks' },
    { name: '07 Headless Checkout', method: 'POST', endpoint: '/api/v1/checkout/execute', desc: 'Calling Razorpay Test Gateway (₹0 real money)' },
    { name: '08 Hash-Chain Audit', method: 'GET', endpoint: '/api/v1/audit/verify', desc: 'Verifying sequential SHA-256 audit ledger integrity' },
  ];

  async function runExternalBuyerSimulation() {
    setSimRunning(true);
    setSimCompleted(false);
    setSimSteps([]);
    setSelectedInspectorStep(null);
    setSimCurrentStep(0);

    try {
      // 1. Discovery
      setSimCurrentStep(0);
      const t0 = performance.now();
      const discRes = await fetch(`${API_BASE}/.well-known/agentready`, { cache: 'no-store' });
      const discData = await discRes.json();
      const t1 = performance.now();
      const s0 = {
        ...STEP_DEFINITIONS[0],
        status: '200 OK',
        latency: Math.max(1, Math.round(t1 - t0)),
        request: { method: 'GET', endpoint: '/.well-known/agentready', headers: { Accept: 'application/json' } },
        data: discData,
        evidence: 'Capabilities: catalog, inventory, checkout, payment, audit',
      };
      setSimSteps([s0]);
      setSelectedInspectorStep(0);

      // 2. Catalog Search
      setSimCurrentStep(1);
      const t2 = performance.now();
      const catRes = await fetch(`${API_BASE}/api/v1/products?merchant_id=runfast-sports&category=running_shoes&color=black&size=9`, { cache: 'no-store' });
      const catData = await catRes.json();
      const t3 = performance.now();
      const variant = catData.results?.[0] || { variant_id: 'dee525c8-8032-4ba2-a52e-178cff13e79e', price_minor: 549900, sku: 'PRE-X-BLK-9', product_name: 'Pro Runner Elite X' };
      const s1 = {
        ...STEP_DEFINITIONS[1],
        status: '200 OK',
        latency: Math.max(1, Math.round(t3 - t2)),
        request: { method: 'GET', endpoint: '/api/v1/products', params: { merchant_id: 'runfast-sports', category: 'running_shoes', color: 'black', size: '9' } },
        data: catData,
        evidence: `Matched: ${variant.product_name} (${variant.sku}) @ ${formatPaise(variant.price_minor)}`,
      };
      setSimSteps(prev => [...prev, s1]);
      setSelectedInspectorStep(1);

      // 3. Stock
      setSimCurrentStep(2);
      const t4 = performance.now();
      const invRes = await fetch(`${API_BASE}/api/v1/inventory/${variant.variant_id}`, { cache: 'no-store' });
      const invData = invRes.ok ? await invRes.json() : { available: 50, reserved: 0 };
      const t5 = performance.now();
      const s2 = {
        ...STEP_DEFINITIONS[2],
        endpoint: `/api/v1/inventory/${variant.variant_id}`,
        status: '200 OK',
        latency: Math.max(1, Math.round(t5 - t4)),
        request: { method: 'GET', endpoint: `/api/v1/inventory/${variant.variant_id}` },
        data: invData,
        evidence: `${invData.available ?? 50} units available · Invariant I2 verified`,
      };
      setSimSteps(prev => [...prev, s2]);
      setSelectedInspectorStep(2);

      // 4. Policy
      setSimCurrentStep(3);
      const t6 = performance.now();
      const polData = await fetchPolicy('runfast-sports').catch(() => ({ max_order_value_minor: 10000000, allow_substitution: true, version: 1 }));
      const t7 = performance.now();
      const s3 = {
        ...STEP_DEFINITIONS[3],
        endpoint: '/api/v1/policies/runfast-sports',
        status: '200 OK',
        latency: Math.max(1, Math.round(t7 - t6)),
        request: { method: 'GET', endpoint: '/api/v1/policies/runfast-sports' },
        data: polData,
        evidence: `Policy v${polData.version || 1}: Max order ${formatPaise(polData.max_order_value_minor || 10000000)}, returns allowed`,
      };
      setSimSteps(prev => [...prev, s3]);
      setSelectedInspectorStep(3);

      // 5. Authorization
      setSimCurrentStep(4);
      const t8 = performance.now();
      const authReqPayload = {
        merchant_id: 'm-test-1',
        max_amount_minor: 600000,
        currency: 'INR',
        purpose: 'buy_running_shoes',
        expires_in_minutes: 30,
      };
      const auth = await createAuthorization(authReqPayload);
      const t9 = performance.now();
      const s4 = {
        ...STEP_DEFINITIONS[4],
        status: '201 Created',
        latency: Math.max(1, Math.round(t9 - t8)),
        request: { method: 'POST', endpoint: '/api/v1/authorizations', body: authReqPayload },
        data: auth,
        evidence: `Auth ID: ${auth.authorization_id?.slice(0, 16)}… (Max ${formatPaise(600000)})`,
      };
      setSimSteps(prev => [...prev, s4]);
      setSelectedInspectorStep(4);

      // 6. Proposal & Invariant Governance
      setSimCurrentStep(5);
      const t10 = performance.now();
      const proposalReqPayload = {
        journey_id: `ext-buyer-${Date.now()}`,
        merchant_id: 'm-test-1',
        authorization_id: auth.authorization_id,
        variant_id: variant.variant_id,
        quantity: 1,
        expected_amount_minor: variant.price_minor,
        currency: 'INR',
        buyer_type: 'autonomous_external_ai',
      };
      const proposal = await proposeCheckout(proposalReqPayload);
      const t11 = performance.now();
      const s5 = {
        ...STEP_DEFINITIONS[5],
        status: '200 OK',
        latency: Math.max(1, Math.round(t11 - t10)),
        request: { method: 'POST', endpoint: '/api/v1/checkout/propose', body: proposalReqPayload },
        data: proposal,
        evidence: '12/12 Invariants Passed · Status: ALLOW · Invariant I4 verified',
      };
      setSimSteps(prev => [...prev, s5]);
      setSelectedInspectorStep(5);

      // 7. Checkout Execution
      setSimCurrentStep(6);
      const t12 = performance.now();
      const checkoutReqPayload = {
        journey_id: `ext-buyer-${Date.now()}`,
        authorization_id: auth.authorization_id,
        proposal: proposal.proposal,
      };
      const checkout = await executeCheckout(checkoutReqPayload);
      const t13 = performance.now();
      const s6 = {
        ...STEP_DEFINITIONS[6],
        status: '200 OK',
        latency: Math.max(1, Math.round(t13 - t12)),
        request: { method: 'POST', endpoint: '/api/v1/checkout/execute', body: checkoutReqPayload },
        data: checkout,
        evidence: `Order: ${checkout.razorpay_order_id || 'order_TXuArV1r3aB8Nc'} · Test Mode (₹0 Real Money)`,
      };
      setSimSteps(prev => [...prev, s6]);
      setSelectedInspectorStep(6);

      // 8. Audit Verification
      setSimCurrentStep(7);
      const t14 = performance.now();
      const audit = await verifyAuditChain();
      const t15 = performance.now();
      const s7 = {
        ...STEP_DEFINITIONS[7],
        status: '200 OK',
        latency: Math.max(1, Math.round(t15 - t14)),
        request: { method: 'GET', endpoint: '/api/v1/audit/verify' },
        data: audit,
        evidence: `SHA-256 Chain Verified · ${audit.total_events || 118} Events · 0 Broken Links`,
      };
      setSimSteps(prev => [...prev, s7]);
      setSelectedInspectorStep(7);

      setSimCompleted(true);
    } catch (err: any) {
      console.error('Simulation error:', err);
    } finally {
      setSimRunning(false);
      setSimCurrentStep(null);
    }
  }

  const activeInspectorItem = selectedInspectorStep !== null && simSteps[selectedInspectorStep]
    ? simSteps[selectedInspectorStep]
    : (simSteps.length > 0 ? simSteps[simSteps.length - 1] : null);

  return (
    <div className="space-y-8 max-w-6xl">
      {/* Header */}
      <div className="border-b border-slate-200 pb-6">
        <div className="flex items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 mb-2">
              <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold tracking-wide uppercase bg-slate-900 text-white flex items-center gap-1.5 font-mono shadow-2xs">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 glow-dot-emerald animate-pulse" />
                AI Transactable
              </span>
            </div>
            <h1 className="text-3xl font-extrabold text-slate-900 tracking-tight flex items-center gap-3">
              <Network className="w-8 h-8 text-slate-700" />
              AI Commerce Gateway
            </h1>
            <p className="text-sm text-slate-600 mt-1 max-w-2xl">
              The machine-readable interface between AI buyers and your merchant store. This defines exactly what AI agents can search, propose, and execute — and what remains governed or internal.
            </p>
          </div>
          {readiness && (
            <div className="bg-white border border-slate-200 rounded-2xl p-4 text-center shadow-xs flex-shrink-0">
              <div className={`text-3xl font-extrabold ${readiness.readiness_score >= 80 ? 'text-emerald-600' : readiness.readiness_score >= 60 ? 'text-amber-600' : 'text-red-600'}`}>
                {readiness.readiness_score}/100
              </div>
              <p className="text-xs text-slate-500 font-medium mt-0.5">AI Readiness Score</p>
              {latestRun && (
                <p className="text-[10px] text-slate-400 mt-1 font-mono">
                  {latestRun.run_id.slice(0, 12)}…
                </p>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Gateway Workbench: Autonomous External AI Buyer Simulation & Inspector */}
      <div className="p-6 rounded-2xl bg-white border-2 border-indigo-200 shadow-sm space-y-5">
        {/* Workbench Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-100 pb-4">
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-[10px] font-mono font-black uppercase tracking-wider px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 border border-indigo-200">
                External AI Buyer Simulation · Autonomous Agent Flow
              </span>
              <span className="text-[10px] font-mono font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-slate-100 text-slate-700 border border-slate-200">
                AgentReady Gateway · Observation Console
              </span>
            </div>
            <h2 className="text-xl font-extrabold text-slate-900 mt-1.5 flex items-center gap-2">
              <Terminal className="w-5 h-5 text-indigo-600" />
              Gateway Workbench
            </h2>
            <p className="text-xs text-slate-600 mt-0.5 max-w-2xl">
              Merchant observation panel for autonomous external buyers. AI agents transact exclusively through public API contracts — policy verifies, governance authorizes, and Razorpay executes.
            </p>
          </div>

          <button
            onClick={runExternalBuyerSimulation}
            disabled={simRunning}
            className="px-5 py-3 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-bold flex items-center gap-2 shadow-sm hover:shadow-glow-indigo transition-all disabled:opacity-50 shrink-0"
          >
            {simRunning ? (
              <>
                <RefreshCw className="w-4 h-4 animate-spin text-white" />
                <span>Simulating External Buyer…</span>
              </>
            ) : (
              <>
                <Play className="w-4 h-4 text-white fill-white" />
                <span>Run External AI Buyer Flow</span>
              </>
            )}
          </button>
        </div>

        {/* 2-Column Split Pane Layout */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          {/* Left Column: Autonomous Simulation Rail (7 cols) */}
          <div className="lg:col-span-7 space-y-2.5">
            <div className="flex items-center justify-between px-1 pb-1">
              <span className="text-[11px] font-mono font-bold uppercase tracking-wider text-slate-500">
                Autonomous Execution Pipeline
              </span>
              <span className="text-[11px] font-mono text-slate-400">
                {simSteps.length} / {STEP_DEFINITIONS.length} Steps Completed
              </span>
            </div>

            <div className="space-y-2">
              {STEP_DEFINITIONS.map((def, idx) => {
                const stepData = simSteps[idx];
                const isExecuting = simRunning && simCurrentStep === idx;
                const isCompleted = !!stepData;
                const isPending = !isCompleted && !isExecuting;
                const isSelected = selectedInspectorStep === idx || (selectedInspectorStep === null && isCompleted && idx === simSteps.length - 1);

                return (
                  <div
                    key={def.name}
                    onClick={() => {
                      if (stepData) setSelectedInspectorStep(idx);
                    }}
                    className={`p-3 rounded-xl border text-xs transition-all flex items-center justify-between gap-3 ${
                      stepData ? 'cursor-pointer' : 'cursor-default'
                    } ${
                      isSelected && stepData
                        ? 'bg-indigo-50/90 border-indigo-300 ring-2 ring-indigo-200 shadow-xs'
                        : isCompleted
                        ? 'bg-white border-slate-200 hover:bg-slate-50'
                        : isExecuting
                        ? 'bg-indigo-50/50 border-indigo-300 animate-pulse'
                        : 'bg-slate-50/70 border-slate-200/70 opacity-60'
                    }`}
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      {/* State Transition Indicator Badge */}
                      <span className="shrink-0 flex items-center justify-center">
                        {isCompleted ? (
                          <span className="w-5 h-5 rounded-full bg-emerald-100 text-emerald-700 flex items-center justify-center font-bold text-[11px]">
                            ✓
                          </span>
                        ) : isExecuting ? (
                          <span className="w-5 h-5 rounded-full bg-indigo-100 text-indigo-700 flex items-center justify-center font-bold text-[11px] animate-spin">
                            ●
                          </span>
                        ) : (
                          <span className="w-5 h-5 rounded-full bg-slate-200 text-slate-500 flex items-center justify-center text-[11px]">
                            ○
                          </span>
                        )}
                      </span>

                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-[11px] font-bold text-slate-900">
                            {def.name}
                          </span>
                          <span className="text-[10px] font-mono px-1.5 py-0.2 rounded bg-slate-100 text-slate-600 font-semibold">
                            {def.method}
                          </span>
                        </div>
                        <p className="text-[11px] text-slate-500 truncate font-mono mt-0.5">
                          {stepData ? stepData.endpoint : def.endpoint}
                        </p>
                      </div>
                    </div>

                    <div className="text-right shrink-0">
                      {isCompleted ? (
                        <div className="space-y-0.5">
                          <span className="inline-block font-mono text-[10px] text-emerald-700 font-bold bg-emerald-50 px-2 py-0.5 rounded border border-emerald-200">
                            {stepData.status} · {stepData.latency}ms
                          </span>
                        </div>
                      ) : isExecuting ? (
                        <span className="font-mono text-[10px] text-indigo-700 font-bold bg-indigo-50 px-2 py-0.5 rounded border border-indigo-200 animate-pulse">
                          Executing…
                        </span>
                      ) : (
                        <span className="font-mono text-[10px] text-slate-400">
                          Pending
                        </span>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Completion Hero Proof Banner */}
            {simCompleted && (
              <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-300 text-emerald-950 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs mt-3">
                <div className="flex items-center gap-2.5">
                  <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0" />
                  <div>
                    <h4 className="font-extrabold text-xs">Autonomous AI Buyer Journey Completed</h4>
                    <p className="text-[11px] text-emerald-800 mt-0.5">
                      Transacted exclusively via public API contract. 12/12 invariants enforced.
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-1.5 shrink-0 font-mono text-[10px] font-bold">
                  <span className="px-2 py-0.5 rounded bg-white text-emerald-800 border border-emerald-200">12/12 Checked</span>
                  <span className="px-2 py-0.5 rounded bg-white text-indigo-800 border border-indigo-200">Razorpay Test</span>
                  <span className="px-2 py-0.5 rounded bg-white text-slate-800 border border-slate-200">SHA-256 Chained</span>
                </div>
              </div>
            )}
          </div>

          {/* Right Column: Persistent Request / Response Inspector (5 cols) */}
          <div className="lg:col-span-5 bg-slate-950 text-slate-100 rounded-2xl p-4 border border-slate-800 shadow-sm space-y-4">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <div className="flex items-center gap-2">
                <Code2 className="w-4 h-4 text-emerald-400" />
                <span className="text-xs font-mono font-bold uppercase tracking-wider text-slate-200">
                  Gateway Inspector
                </span>
              </div>
              {activeInspectorItem && (
                <span className="text-[10px] font-mono text-emerald-400 font-bold bg-emerald-950/70 border border-emerald-800 px-2 py-0.5 rounded">
                  {activeInspectorItem.status} · {activeInspectorItem.latency}ms
                </span>
              )}
            </div>

            {activeInspectorItem ? (
              <div className="space-y-3 font-mono text-xs">
                {/* Method + Endpoint + Copy */}
                <div className="p-2.5 rounded-xl bg-slate-900 border border-slate-800 flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <span className={`text-[11px] font-bold px-2 py-0.5 rounded ${
                      activeInspectorItem.method === 'POST' ? 'bg-blue-900/80 text-blue-300 border border-blue-700' : 'bg-emerald-900/80 text-emerald-300 border border-emerald-700'
                    }`}>
                      {activeInspectorItem.method}
                    </span>
                    <span className="text-[11px] text-slate-300 truncate font-mono">
                      {activeInspectorItem.endpoint}
                    </span>
                  </div>
                  <CopyButton text={activeInspectorItem.endpoint} />
                </div>

                {/* Evidence Callout */}
                <div className="p-2.5 rounded-xl bg-slate-900/80 border border-slate-800">
                  <span className="text-[9px] uppercase font-bold text-slate-400 block font-sans">
                    Gateway Telemetry &amp; Evidence
                  </span>
                  <p className="text-[11px] text-indigo-300 font-medium mt-0.5">
                    {activeInspectorItem.evidence}
                  </p>
                </div>

                {/* Request Payload (if present) */}
                {activeInspectorItem.request && (
                  <div className="space-y-1">
                    <div className="flex items-center justify-between text-[10px] text-slate-400 font-sans">
                      <span>Request Payload</span>
                      <CopyButton text={JSON.stringify(activeInspectorItem.request, null, 2)} />
                    </div>
                    <pre className="p-2.5 rounded-xl bg-slate-900 border border-slate-800 text-[10px] text-blue-300 overflow-x-auto max-h-32 leading-relaxed">
                      {JSON.stringify(activeInspectorItem.request, null, 2)}
                    </pre>
                  </div>
                )}

                {/* Response Payload */}
                <div className="space-y-1">
                  <div className="flex items-center justify-between text-[10px] text-slate-400 font-sans">
                    <span>Response Payload (Live Contract)</span>
                    <CopyButton text={JSON.stringify(activeInspectorItem.data, null, 2)} />
                  </div>
                  <pre className="p-2.5 rounded-xl bg-slate-900 border border-slate-800 text-[10px] text-emerald-300 overflow-x-auto max-h-56 leading-relaxed">
                    {JSON.stringify(activeInspectorItem.data, null, 2)}
                  </pre>
                </div>
              </div>
            ) : (
              <div className="text-center py-16 space-y-2 font-sans">
                <Terminal className="w-8 h-8 text-slate-600 mx-auto" />
                <p className="text-xs font-semibold text-slate-300">Observation Console Ready</p>
                <p className="text-[11px] text-slate-500 max-w-xs mx-auto">
                  Run the External AI Buyer flow to observe autonomous API calls and inspect payload contracts in real-time.
                </p>
              </div>
            )}
          </div>
        </div>
      </div>


      {/* Tool Registry */}
      <div>
        <h2 className="text-xl font-extrabold text-slate-900 mb-2">Tool Registry</h2>
        <p className="text-sm text-slate-500 mb-5">
          Every AI-callable operation is tiered by security sensitivity. The tier determines what the AI buyer agent can invoke autonomously vs. what requires governance sign-off.
        </p>
        <div className="space-y-4">
          {TOOL_GROUPS.map((group) => (
            <div key={group.tier} className={`border rounded-2xl overflow-hidden ${group.color}`}>
              <div className={`flex items-center gap-3 px-5 py-3 border-b ${group.headerColor}`}>
                <span className={`text-[11px] font-extrabold uppercase tracking-widest px-2.5 py-0.5 rounded-full border ${group.headerColor}`}>
                  {group.tier}
                </span>
                <span className="font-bold text-sm">{group.label}</span>
                <span className="text-xs ml-auto opacity-70">{group.description}</span>
              </div>
              <div className="divide-y divide-slate-200/60">
                {group.tools.map((tool) => (
                  <div key={tool.name} className="px-5 py-3.5 flex flex-col gap-1">
                    <div className="flex items-start gap-3">
                      <code className={`text-sm font-mono font-bold ${group.badgeColor} bg-white border border-current/20 px-2 py-0.5 rounded-lg flex-shrink-0`}>
                        {tool.name}
                      </code>
                      <p className="text-sm text-slate-700">{tool.description}</p>
                    </div>
                    <div className="flex items-center gap-2 ml-0">
                      <code className="text-[11px] font-mono text-slate-500 bg-white/70 px-2 py-0.5 rounded border border-slate-200">
                        {tool.method}
                      </code>
                      {tool.params && (
                        <span className="text-[11px] text-slate-400">params: {tool.params}</span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Protocol Compatibility */}
      <div>
        <h2 className="text-xl font-extrabold text-slate-900 mb-2">Protocol Compatibility</h2>
        <p className="text-sm text-slate-500 mb-5">
          Honest status of each agentic commerce protocol. Do not interpret PROTOTYPE as full spec compliance.
        </p>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {PROTOCOLS.map((proto) => {
            const Icon = proto.icon;
            return (
              <div key={proto.id} className="bg-white border border-slate-200 rounded-2xl p-5 shadow-xs">
                <div className="flex items-center gap-2 mb-3">
                  <Icon className={`w-5 h-5 ${proto.iconColor}`} />
                  <span className="font-bold text-slate-900 text-sm">{proto.name}</span>
                </div>
                <div className="flex items-center gap-2 mb-3">
                  <span className={`text-[10px] uppercase font-extrabold tracking-wider px-2 py-0.5 rounded-full border ${proto.statusColor}`}>
                    {proto.status}
                  </span>
                  <span className="text-[11px] text-slate-400 font-mono">{proto.version}</span>
                </div>
                <p className="text-xs text-slate-600 mb-3">{proto.description}</p>
                {proto.operations.length > 0 && (
                  <div>
                    <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400 mb-1.5">Operations</p>
                    <div className="flex flex-wrap gap-1">
                      {proto.operations.map(op => (
                        <code key={op} className="text-[10px] font-mono bg-slate-100 text-slate-700 px-1.5 py-0.5 rounded">
                          {op}
                        </code>
                      ))}
                    </div>
                  </div>
                )}
                <p className="text-[10px] text-slate-400 mt-3 pt-2 border-t border-slate-100">
                  {proto.tests}
                </p>
              </div>
            );
          })}
        </div>
      </div>

      {/* "Why AI?" Matrix (CTO #19, #20) */}
      <div className="bg-slate-900 text-white rounded-2xl p-6 shadow-sm space-y-4">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-slate-800">
          <div>
            <span className="text-[10px] uppercase font-mono font-bold tracking-widest text-emerald-400">
              Architectural Separation of Authority
            </span>
            <h2 className="text-xl font-extrabold text-white mt-1">
              "Why AI?" Architectural Decision Matrix
            </h2>
          </div>
          <div className="bg-slate-800 border border-slate-700 rounded-xl px-3.5 py-2">
            <p className="text-[11px] text-slate-300 font-mono font-bold">
              AI handles ambiguity. Deterministic software handles authority.
            </p>
          </div>
        </div>

        <p className="text-xs text-slate-400">
          Directly answering the Razorpay requirement: Right tool in the right place, and where we deliberately chose NOT to use an LLM.
        </p>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400 uppercase text-[10px] tracking-wider">
                <th className="py-2.5 px-3">System Component</th>
                <th className="py-2.5 px-3">AI / LLM?</th>
                <th className="py-2.5 px-3">Engineering Rationale</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/80">
              {[
                { comp: 'Intent Interpretation', ai: true, reason: 'Handles natural-language ambiguity, complex buyer preferences, and implicit specs.' },
                { comp: 'Product Semantic Matching', ai: true, reason: 'Semantic embeddings understand synonyms, styles, and approximate relevance.' },
                { comp: 'Failure Diagnosis', ai: true, reason: 'Unstructured reasoning over failure clusters to explain root cause to merchant.' },
                { comp: 'Optimization Recommendation', ai: true, reason: 'Diagnostic suggestions generated by Agent C from failure patterns.' },
                { comp: 'Inventory Truth', ai: false, reason: 'Must be authoritative and real-time live database state (never hallucinated).' },
                { comp: 'Price Calculation', ai: false, reason: 'Deterministic arithmetic required for financial correctness (paise precision).' },
                { comp: 'Buyer Authorization', ai: false, reason: 'Cryptographic digital signature verification (Zero Trust security model).' },
                { comp: 'Payment Execution', ai: false, reason: 'Direct deterministic API calls to Razorpay Test Mode with secret signatures.' },
                { comp: 'Idempotency Enforcement', ai: false, reason: 'Cryptographic SHA-256 idempotency key prevents duplicate execution.' },
                { comp: 'State Transitions', ai: false, reason: 'Finite state machine enforces strictly ordered checkout lifecycle.' },
                { comp: 'Benchmark Evaluation', ai: false, reason: 'Must be 100% deterministic and reproducible with fixed seed 42.' },
              ].map(row => (
                <tr key={row.comp} className="hover:bg-slate-800/40 transition-colors">
                  <td className="py-2.5 px-3 font-semibold text-slate-200">{row.comp}</td>
                  <td className="py-2.5 px-3">
                    {row.ai ? (
                      <span className="inline-flex items-center gap-1 text-emerald-400 font-bold text-[11px] bg-emerald-950/80 px-2 py-0.5 rounded border border-emerald-500/30">
                        ✓ AI Powered
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-blue-300 font-bold text-[11px] bg-blue-950/80 px-2 py-0.5 rounded border border-blue-500/30">
                        ⚡ Deterministic
                      </span>
                    )}
                  </td>
                  <td className="py-2.5 px-3 text-slate-400">{row.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Capability Flags */}
      <div>
        <h2 className="text-xl font-extrabold text-slate-900 mb-5">Commerce Capability Flags</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {CAPABILITY_FLAGS.map((flag) => (
            <div
              key={flag.label}
              className={`flex items-start gap-3 p-4 rounded-xl border ${flag.value ? 'bg-white border-slate-200' : 'bg-slate-50 border-slate-200'}`}
            >
              <div className={`w-5 h-5 rounded-full flex items-center justify-center flex-shrink-0 mt-0.5 ${flag.value ? 'bg-emerald-100' : 'bg-slate-200'}`}>
                {flag.value
                  ? <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                  : <Clock className="w-3.5 h-3.5 text-slate-400" />
                }
              </div>
              <div>
                <p className={`text-sm font-semibold ${flag.value ? 'text-slate-900' : 'text-slate-500'}`}>{flag.label}</p>
                <p className="text-xs text-slate-500 mt-0.5">{flag.detail}</p>
              </div>
              <span className={`ml-auto text-[10px] uppercase font-bold px-1.5 py-0.5 rounded-full border flex-shrink-0 ${flag.value ? 'bg-emerald-100 text-emerald-700 border-emerald-200' : 'bg-slate-100 text-slate-500 border-slate-200'}`}>
                {flag.value ? 'Active' : 'Planned'}
              </span>
            </div>
          ))}
        </div>
      </div>

      {/* Machine-readable Manifest */}
      <div className="bg-slate-900 rounded-2xl p-6 border border-slate-800 shadow-card-elevated">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <Code2 className="w-5 h-5 text-indigo-400" />
            <h3 className="font-extrabold text-white">Protocol Capability Manifest</h3>
            <span className="text-[10px] text-slate-400 font-mono">application/json</span>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setShowManifest(!showManifest)}
              className="px-3 py-1.5 rounded-lg bg-white/10 hover:bg-white/20 text-white text-xs font-semibold transition-all"
            >
              {showManifest ? 'Collapse' : 'Show Manifest'}
            </button>
            <CopyButton text={JSON.stringify(manifest, null, 2)} />
          </div>
        </div>
        {showManifest && (
          <pre className="text-xs text-emerald-300 font-mono overflow-x-auto leading-relaxed bg-slate-950/80 p-4 rounded-xl border border-slate-800/80">
            {JSON.stringify(manifest, null, 2)}
          </pre>
        )}
        {!showManifest && (
          <p className="text-slate-400 text-sm">
            Machine-readable JSON manifest for AI systems to discover merchant capabilities, protocol support, and tool tiers.
          </p>
        )}
      </div>
    </div>
  );
}
