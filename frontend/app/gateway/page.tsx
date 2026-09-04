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
} from 'lucide-react';
import { fetchMerchantReadiness, fetchBenchmarkRuns, BenchmarkRun } from '@/lib/api';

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
    tests: '100-case AgentCommerceBench',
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
  const [readiness, setReadiness] = useState<any>(null);
  const [latestRun, setLatestRun] = useState<BenchmarkRun | null>(null);
  const [loading, setLoading] = useState(true);
  const [showManifest, setShowManifest] = useState(false);

  useEffect(() => {
    async function load() {
      try {
        const [r, runs] = await Promise.all([
          fetchMerchantReadiness(MERCHANT_ID),
          fetchBenchmarkRuns(),
        ]);
        setReadiness(r);
        if (runs.runs?.length) setLatestRun(runs.runs[0]);
      } catch (e) {
        console.error(e);
      } finally {
        setLoading(false);
      }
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

  return (
    <div className="space-y-8 max-w-6xl">
      {/* Header */}
      <div className="border-b border-slate-200 pb-6">
        <div className="flex items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 mb-2">
              <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold tracking-wide uppercase bg-slate-900 text-white flex items-center gap-1.5">
                <span className="w-1.5 h-1.5 rounded-full bg-neon-emerald animate-ping" />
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
      <div className="bg-slate-900 rounded-2xl p-6">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <Code2 className="w-5 h-5 text-neon-cyan" />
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
          <pre className="text-xs text-neon-emerald font-mono overflow-x-auto leading-relaxed">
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
