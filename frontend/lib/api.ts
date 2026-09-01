/**
 * AgentReady API Client
 * Centralized strongly typed client for FastAPI backend.
 */

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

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
  result: string | null;
  failure_code: string | null;
  ai_provider: string | null;
  started_at: string | null;
  completed_at: string | null;
  latency_ms: number | null;
  intent: any;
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
}): Promise<{ authorization_id: string; expires_at: string }> {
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

export async function verifyAuditChain(): Promise<{ valid: boolean; error: string | null }> {
  const res = await fetch(`${API_BASE}/api/v1/audit/verify`, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to verify audit chain');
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

export interface MerchantReadiness {
  merchant_id: string;
  merchant_name: string;
  readiness_score: number;
  total_score: number;
  max_score: number;
  checks: ReadinessCheck[];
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

