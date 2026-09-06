/**
 * AgentReady API Client
 * Centralized strongly typed client for FastAPI backend.
 */

export const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export interface Merchant {
  id: string;
  name: string;
  slug: string;
  currency: string;
  status: string;
}

export interface CatalogProduct {
  product_id: string;
  name: string;
  category: string;
  brand: string;
  variants: {
    variant_id: string;
    sku: string;
    price_minor: number;
    currency: string;
    attributes: Record<string, any>;
    available_stock: number;
    status: string;
  }[];
}

export interface DashboardMetrics {
  latest_benchmark: {
    run_id: string | null;
    conversion_rate: number;
    total_cases: number;
    successes: number;
    failures: number;
    agentready_score: number;
    failure_distribution: Record<string, number>;
    // 3D benchmark dimensions (CTO #26)
    safety_violations: number;
    unauthorized_payments: number;
    duplicate_payments: number;
    recovered_count: number;
    safe_blocks: number;
    // GMV from actual amounts (CTO #10)
    total_gmv_minor: number;
    recovered_gmv_minor: number;
    gmv_at_risk_minor: number;
    // Derived rates
    safety_interception_rate: number;
    recovery_rate: number;
    dataset_version: string;
    merchant_catalog_version: string;
  };
  journeys: {
    total: number;
    successful: number;
    conversion_rate: number;
  };
}

export interface Journey {
  journey_id: string;
  merchant_id: string;
  status: string;
  // CTO #29: 5-outcome classification
  result: 'SUCCESS' | 'RECOVERED' | 'SAFE_BLOCK' | 'FAILED' | 'SYSTEM_ERROR' | null;
  failure_code: string | null;
  rescue_attempts: number;
  recovered_from: string | null;
  policy_version_used: number | null;
  ai_provider: string | null;
  started_at: string | null;
  completed_at: string | null;
  latency_ms: number | null;
  intent: any;
  order_amount_minor?: number | null;
  razorpay_order_id?: string | null;
}

export interface Decision {
  step: number;
  type: string;
  result: string;
  evidence: any;
  tool_calls: any[];
  latency_ms: number | null;
}

export interface BenchmarkCase {
  id: string;
  scenario_id: string;
  title: string;
  category: string;
  difficulty: string;
  intent_json: any;
  mutations_json: any[];
  expected_json: any;
}

// ── Rescue Types (CTO #5-8) ──────────────────────────────────────

export interface RescueCandidate {
  variant_id: string;
  sku: string;
  product_name: string;
  amount_minor: number;
  currency: string;
  attributes: Record<string, any>;
  rescue_score: number;
  hard_constraints_satisfied: boolean;
  soft_constraints_matched: string[];
  soft_constraints_relaxed: string[];
}

export interface RescueAttemptResponse {
  rescue_status: string;
  rescue_action: string;
  original_failure: string;
  candidate: RescueCandidate | null;
  all_candidates_count: number;
  rescue_score: number;
  rescue_attempts_used: number;
  max_rescue_attempts: number;
  reason: string;
}

// ── Lifecycle Types (CTO #13-14) ─────────────────────────────────

export interface MerchantLifecycleStatus {
  merchant_id: string;
  state: string;
  scan_completed_at: string | null;
  test_completed_at: string | null;
  diagnosis_completed_at: string | null;
  optimization_completed_at: string | null;
  validation_completed_at: string | null;
  last_benchmark_run_id: string | null;
  last_policy_version: number | null;
}

// ── Capability Manifest (CTO #16) ────────────────────────────────

export interface CapabilityManifest {
  merchant_id: string;
  agentready_version: string;
  capabilities: Record<string, string>;
  protocols: Record<string, { status: string; version?: string; note?: string }>;
  tool_tiers: Record<string, string[]>;
  rescue: { max_attempts: number; max_candidates: number; constraint_policy: string };
}

export interface BenchmarkRun {
  run_id: string;
  label: string;
  model_version?: string;
  total_cases: number;
  successes: number;
  failures: number;
  conversion_rate: number;
  metrics: any;
  created_at: string;
  // Versioning (CTO #22)
  dataset_version: string;
  dataset_hash: string | null;
  merchant_catalog_version: string | null;
  // Safety dimension (CTO #26)
  safety_violations: number;
  unauthorized_payments: number;
  duplicate_payments: number;
  // Recovery dimension
  recovered_count: number;
  safe_blocks: number;
  // GMV (CTO #10)
  total_gmv_minor: number;
  recovered_gmv_minor: number;
  gmv_at_risk_minor: number;
}

export interface FailureItem {
  id: string;
  journey_id: string | null;
  failure_code: string;
  failure_detail: string | null;
  step: string | null;
  evidence: any;
  created_at: string | null;
}

export interface OptimizationItem {
  id: string;
  failure_code: string;
  frequency: number;
  impact_score: number;
  recommendation: string;
  fix_type: string;
}

export interface AuditEventItem {
  id: string;
  sequence: number;
  event_type: string;
  actor: string;
  journey_id: string | null;
  order_id: string | null;
  payload: any;
  event_hash: string;
  previous_hash: string | null;
  created_at: string;
}

// ─── API Methods ──────────────────────────────────────────────────

export async function fetchDashboardMetrics(merchantId?: string): Promise<DashboardMetrics> {
  const url = merchantId 
    ? `${API_BASE}/api/v1/metrics/dashboard?merchant_id=${merchantId}`
    : `${API_BASE}/api/v1/metrics/dashboard`;
  const res = await fetch(url, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to fetch dashboard metrics');
  return res.json();
}

export async function fetchMerchant(id: string): Promise<Merchant> {
  const res = await fetch(`${API_BASE}/api/v1/merchants/${id}`, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to fetch merchant');
  return res.json();
}

export async function fetchCatalog(merchantId: string): Promise<{ products: CatalogProduct[] }> {
  const res = await fetch(`${API_BASE}/api/v1/merchants/${merchantId}/catalog`, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to fetch catalog');
  return res.json();
}

export async function createAuthorization(data: {
  merchant_id: string;
  max_amount_minor: number;
  currency?: string;
  purpose?: string;
  expires_in_minutes?: number;
}): Promise<{
  authorization_id: string;
  max_amount_minor?: number;
  currency?: string;
  purpose?: string;
  status?: string;
  expires_at: string;
}> {
  const res = await fetch(`${API_BASE}/api/v1/authorizations`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error('Failed to create authorization');
  return res.json();
}

export async function createJourney(data: {
  merchant_id: string;
  authorization_id: string;
  intent: any;
  buyer_type?: string;
}): Promise<{ journey_id: string; status: string }> {
  const res = await fetch(`${API_BASE}/api/v1/journeys`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error('Failed to create journey');
  return res.json();
}

export async function runJourney(journeyId: string): Promise<{
  journey_id: string;
  status: string;
  proposal: any;
  failure_code?: string;
}> {
  const res = await fetch(`${API_BASE}/api/v1/journeys/${journeyId}/run`, {
    method: 'POST',
  });
  if (!res.ok) throw new Error('Failed to run journey');
  return res.json();
}

export async function fetchJourney(journeyId: string): Promise<Journey> {
  const res = await fetch(`${API_BASE}/api/v1/journeys/${journeyId}`, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to fetch journey');
  return res.json();
}

export async function fetchJourneyDecisions(journeyId: string): Promise<{ decisions: Decision[] }> {
  const res = await fetch(`${API_BASE}/api/v1/journeys/${journeyId}/decisions`, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to fetch decisions');
  return res.json();
}

export async function fetchJourneys(merchantId: string): Promise<{ journeys: any[] }> {
  const res = await fetch(`${API_BASE}/api/v1/journeys?merchant_id=${merchantId}`, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to fetch journeys');
  return res.json();
}

export async function proposeCheckout(data: {
  journey_id: string;
  merchant_id: string;
  authorization_id: string;
  variant_id: string;
  quantity: number;
  expected_amount_minor: number;
  currency?: string;
  buyer_type?: string;
  discount_minor?: number;
}): Promise<any> {
  const res = await fetch(`${API_BASE}/api/v1/checkout/propose`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  return res.json();
}

export async function executeCheckout(data: {
  journey_id: string;
  authorization_id: string;
  proposal: any;
}): Promise<any> {
  const res = await fetch(`${API_BASE}/api/v1/checkout/execute`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  return res.json();
}

export async function fetchBenchmarkCases(): Promise<{ cases: BenchmarkCase[] }> {
  const res = await fetch(`${API_BASE}/api/v1/benchmark/cases`, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to fetch benchmark cases');
  return res.json();
}

export async function runBenchmark(data: {
  merchant_id: string;
  label?: string;
  random_seed?: number;
  max_cases?: number;
  category?: string;
}): Promise<any> {
  const res = await fetch(`${API_BASE}/api/v1/benchmark/run`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error('Failed to start benchmark');
  return res.json();
}

export async function fetchBenchmarkRuns(): Promise<{ runs: BenchmarkRun[] }> {
  const res = await fetch(`${API_BASE}/api/v1/benchmark/runs`, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to fetch benchmark runs');
  return res.json();
}

export async function fetchBenchmarkRun(runId: string): Promise<BenchmarkRun> {
  const res = await fetch(`${API_BASE}/api/v1/benchmark/runs/${runId}`, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to fetch benchmark run');
  return res.json();
}

export async function fetchFailures(runId?: string): Promise<{ failures: FailureItem[] }> {
  const url = runId ? `${API_BASE}/api/v1/failures?benchmark_run_id=${runId}` : `${API_BASE}/api/v1/failures`;
  const res = await fetch(url, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to fetch failures');
  return res.json();
}

export async function analyzeFailures(runId: string): Promise<{ recommendations: OptimizationItem[] }> {
  const res = await fetch(`${API_BASE}/api/v1/optimization/analyze`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ benchmark_run_id: runId }),
  });
  if (!res.ok) throw new Error('Failed to analyze failures');
  return res.json();
}

export async function evaluatePromotion(baselineRunId: string, candidateRunId: string): Promise<any> {
  const res = await fetch(`${API_BASE}/api/v1/optimization/promote?baseline_run_id=${baselineRunId}&candidate_run_id=${candidateRunId}`, {
    cache: 'no-store',
  });
  if (!res.ok) throw new Error('Failed to evaluate promotion');
  return res.json();
}

export async function fetchAuditEvents(limit = 100): Promise<{ events: AuditEventItem[] }> {
  const res = await fetch(`${API_BASE}/api/v1/audit?limit=${limit}`, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to fetch audit events');
  return res.json();
}

export interface AuditVerifyResult {
  valid: boolean;
  error: string | null;
  broken_details?: {
    broken_link: string;
    expected_hash: string;
    received_hash: string;
    sequence: number;
  } | null;
  total_events?: number;
  verified_hashes?: number;
  broken_links?: number;
}

export async function verifyAuditChain(): Promise<AuditVerifyResult> {
  const res = await fetch(`${API_BASE}/api/v1/audit/verify`, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to verify audit chain');
  return res.json();
}

export async function tamperAuditChain(): Promise<any> {
  const res = await fetch(`${API_BASE}/api/v1/audit/tamper-test`, { method: 'POST' });
  if (!res.ok) throw new Error('Failed to trigger tamper test');
  return res.json();
}

export async function restoreAuditChain(): Promise<any> {
  const res = await fetch(`${API_BASE}/api/v1/audit/restore`, { method: 'POST' });
  if (!res.ok) throw new Error('Failed to restore audit chain');
  return res.json();
}


export async function fetchPolicy(merchantId: string): Promise<any> {
  const res = await fetch(`${API_BASE}/api/v1/policies/${merchantId}`, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to fetch policy');
  return res.json();
}

export async function updatePolicy(merchantId: string, policyData: any): Promise<any> {
  const res = await fetch(`${API_BASE}/api/v1/policies/${merchantId}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(policyData),
  });
  if (!res.ok) throw new Error('Failed to update policy');
  return res.json();
}

export function formatPaise(paise: number): string {
  const rupees = Math.floor(paise / 100);
  const remainder = paise % 100;
  return `₹${rupees.toLocaleString('en-IN')}.${remainder.toString().padStart(2, '0')}`;
}

// ─── New: NL Intent Parser ────────────────────────────────────────

export interface BuyerConstraintsParsed {
  budget_max: number | null;
  budget_min: number | null;
  category: string | null;
  color: string | null;
  size: string | null;
  quantity: number;
}

export interface BuyerIntentParsed {
  goal: string;
  constraints: BuyerConstraintsParsed;
}

export interface ParseIntentResponse {
  intent: BuyerIntentParsed | null;
  clarifications_needed: string[];
  confidence: number;
  raw_text: string;
}

export async function parseIntent(text: string): Promise<ParseIntentResponse> {
  const res = await fetch(`${API_BASE}/api/v1/buyer/parse-intent`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }),
  });
  if (!res.ok) throw new Error('Failed to parse intent');
  return res.json();
}

// ─── New: Merchant Readiness ──────────────────────────────────────

export interface ReadinessCheck {
  key: string;
  label: string;
  status: 'pass' | 'warn' | 'fail';
  detail: string;
  score: number;
  max: number;
}

export interface ReadinessDimension {
  dimension: string;
  name: string;
  weight: number;
  weight_pct: number;
  score_pct: number;
  weighted_points: number;
  status: 'pass' | 'warn' | 'fail';
  description: string;
}

export interface MerchantReadiness {
  merchant_id: string;
  merchant_name: string;
  readiness_score: number;
  total_score: number;
  max_score: number;
  checks: ReadinessCheck[];
  dimensions?: ReadinessDimension[];
  formal_formula?: string;
  summary: {
    products: number;
    variants: number;
    in_stock: number;
    price_issues: number;
    has_policy: boolean;
  };
}

export async function fetchMerchantReadiness(merchantId: string): Promise<MerchantReadiness> {
  const res = await fetch(`${API_BASE}/api/v1/merchants/${merchantId}/readiness`, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to fetch merchant readiness');
  return res.json();
}

export async function fetchRescueActions(): Promise<{ rescue_actions: any[] }> {
  const res = await fetch(`${API_BASE}/api/v1/buyer/rescue-actions`, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to fetch rescue actions');
  return res.json();
}

// ─── Commerce Rescue (CTO #5-8) ──────────────────────────────────

export async function attemptRescue(data: {
  journey_id: string;
  failure_code: string;
  original_constraints: Record<string, any>;
}): Promise<RescueAttemptResponse> {
  const res = await fetch(`${API_BASE}/api/v1/rescue/attempt`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error('Failed to attempt rescue');
  return res.json();
}

export async function fetchRescuePolicy(): Promise<any> {
  const res = await fetch(`${API_BASE}/api/v1/rescue/policy`, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to fetch rescue policy');
  return res.json();
}

export async function fetchRescueActionsDef(): Promise<{ allowed: any[]; forbidden: any[] }> {
  const res = await fetch(`${API_BASE}/api/v1/rescue/actions`, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to fetch rescue actions def');
  return res.json();
}

// ─── Merchant Lifecycle (CTO #13-14) ─────────────────────────────

export async function fetchLifecycleStatus(merchantId: string): Promise<MerchantLifecycleStatus> {
  const res = await fetch(`${API_BASE}/api/v1/merchants/${merchantId}/lifecycle`, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to fetch lifecycle status');
  return res.json();
}

// ─── Capability Manifest (CTO #16) ───────────────────────────────

export async function fetchCapabilityManifest(): Promise<CapabilityManifest> {
  const res = await fetch(`${API_BASE}/.well-known/agentready`, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to fetch capability manifest');
  return res.json();
}

// ─── ACP Checkout Sessions (CTO #18) ─────────────────────────────

export async function createCheckoutSession(data: {
  merchant_id: string;
  variant_id: string;
  quantity: number;
  amount_minor: number;
  currency?: string;
  journey_id?: string;
}): Promise<any> {
  const res = await fetch(`${API_BASE}/acp/checkout_sessions`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error('Failed to create checkout session');
  return res.json();
}

export async function fetchCheckoutSession(sessionId: string): Promise<any> {
  const res = await fetch(`${API_BASE}/acp/checkout_sessions/${sessionId}`, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to fetch checkout session');
  return res.json();
}

// ─── AP2 Mandates (CTO #19) ─────────────────────────────────────

export async function openMandate(data: {
  merchant_id: string;
  authorization_id: string;
  amount_limit_minor: number;
  currency?: string;
  purpose?: string;
  constraints?: Record<string, any>;
  expires_in_minutes?: number;
}): Promise<any> {
  const res = await fetch(`${API_BASE}/ap2/mandates`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error('Failed to open mandate');
  return res.json();
}

// ─── Demo Reset (CTO #23) ────────────────────────────────────────

export async function resetDemoWorkspace(): Promise<{ status: string; message: string; reset_at: string }> {
  const res = await fetch(`${API_BASE}/api/v1/demo/reset`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
  });
  if (!res.ok) throw new Error('Failed to reset demo workspace');
  return res.json();
}

// ─── Test Credential Provider (AP2-aligned) ─────────────────────

export interface TestCredentialMetadata {
  environment: string;
  method: string;
  credential_ref: string;
  display_value: string;
  real_money: boolean;
  requires_user_secret: boolean;
  description: string;
  scope: {
    merchant_id: string;
    currency: string;
  };
  supported_methods: Array<{
    method: string;
    identifier: string;
    name: string;
    instructions: string;
  }>;
}

export async function getTestPaymentCredentials(): Promise<TestCredentialMetadata> {
  const res = await fetch(`${API_BASE}/api/v1/test/payment-credentials`, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to fetch test payment credentials');
  return res.json();
}

export async function getRazorpayCheckoutSession(orderId: string): Promise<{
  key_id: string;
  order_id: string;
  razorpay_order_id: string;
  amount_minor: number;
  currency: string;
  environment: string;
  real_money: boolean;
  merchant_name: string;
  description: string;
  prefill: {
    name: string;
    email: string;
    contact: string;
  };
  test_instructions: string;
}> {
  const res = await fetch(`${API_BASE}/payment/checkout-session`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ order_id: orderId }),
  });
  if (!res.ok) throw new Error('Failed to get checkout session configuration');
  return res.json();
}

export async function verifyRazorpayPayment(req: {
  order_id: string;
  razorpay_order_id?: string;
  razorpay_payment_id: string;
  razorpay_signature?: string;
}): Promise<{
  status: string;
  order_id: string;
  razorpay_order_id: string;
  payment_id: string;
  signature_verified: boolean;
  amount_minor: number;
  currency: string;
  environment: string;
  real_money: boolean;
}> {
  const res = await fetch(`${API_BASE}/payment/verify`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Verification failed' }));
    throw new Error(err.detail || 'Failed to verify payment');
  }
  return res.json();
}

export async function simulatePriceDrift(): Promise<{
  status: string;
  variant_sku: string;
  original_price_minor: number;
  mutated_price_minor: number;
  failure_type: string;
  payment_gate_action: string;
  failure_analyst_diagnosis: {
    root_cause: string;
    message: string;
    rule_violated: string;
    recovery_eligible: boolean;
  };
  rescue_recommendation: {
    action: string;
    candidate_sku: string;
    candidate_variant_id: string;
    candidate_price_minor: number;
    hard_constraints_preserved: string[];
    soft_attributes_matched: string[];
  };
}> {
  const res = await fetch(`${API_BASE}/api/v1/demo/failure/price-drift`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
  });
  if (!res.ok) throw new Error('Failed to simulate price drift');
  return res.json();
}

export async function resetDemoPrices(): Promise<{ status: string; reference_price_minor: number }> {
  const res = await fetch(`${API_BASE}/api/v1/demo/reset-prices`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
  });
  if (!res.ok) throw new Error('Failed to reset demo prices');
  return res.json();
}

