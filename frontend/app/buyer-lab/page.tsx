'use client';

import { useState, useRef } from 'react';
import {
  Bot,
  Play,
  CheckCircle2,
  AlertCircle,
  Clock,
  ShieldCheck,
  CreditCard,
  Sparkles,
  ArrowRight,
  Code2,
  MessageSquare,
  Lightbulb,
  RefreshCw,
  Search,
  AlertTriangle,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { StatusBadge } from '@/components/StatusBadge';
import {
  createAuthorization,
  createJourney,
  runJourney,
  proposeCheckout,
  executeCheckout,
  formatPaise,
  parseIntent,
  ParseIntentResponse,
  attemptRescue,
  RescueAttemptResponse,
} from '@/lib/api';

const EXAMPLE_QUERIES = [
  'Find black running shoes, size 9, under ₹6,000, buy 1 pair',
  'Women\'s pink running shoes size 6, budget ₹5,500',
  'GPS sports watch in black under ₹30,000',
  'Running shoes size 12 neon green under ₹7,000',
];

const RESCUE_ACTIONS = [
  { code: 'SEARCH_ALTERNATIVE', label: '🔍 Search alternatives', desc: 'Find a substitute that matches constraints' },
  { code: 'REFRESH_INVENTORY', label: '🔄 Re-check inventory', desc: 'Re-query live stock before declaring OOS' },
  { code: 'REFRESH_PRICE', label: '💰 Refresh pricing', desc: 'Re-fetch live price from checkout engine' },
  { code: 'ESCALATE', label: '📞 Escalate', desc: 'Hand off to merchant support' },
  { code: 'STOP', label: '⛔ Stop journey', desc: 'Abort and log for Failure Analysis' },
];

function IntentPanel({ parsed }: { parsed: ParseIntentResponse }) {
  const c = parsed.intent?.constraints;
  const fields = [
    { label: 'Goal', value: parsed.intent?.goal?.replace('_', ' ') || null },
    { label: 'Category', value: c?.category?.replace('_', ' ') || null },
    { label: 'Color', value: c?.color || null },
    { label: 'Size', value: c?.size || null },
    { label: 'Budget', value: c?.budget_max ? formatPaise(c.budget_max) : null },
    { label: 'Quantity', value: c?.quantity ? String(c.quantity) : null },
  ];

  const confidence = parsed.confidence;
  const confColor = confidence >= 0.75 ? 'text-emerald-700 bg-emerald-50 border-emerald-200' :
    confidence >= 0.5 ? 'text-amber-700 bg-amber-50 border-amber-200' :
    'text-red-700 bg-red-50 border-red-200';

  return (
    <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-xs">
      <div className="flex items-center gap-2 mb-4">
        <Code2 className="w-4 h-4 text-slate-500" />
        <h3 className="font-bold text-slate-900 text-sm">Parsed Intent</h3>
        <span className={`ml-auto text-[10px] font-extrabold uppercase px-2 py-0.5 rounded-full border ${confColor}`}>
          {Math.round(confidence * 100)}% confidence
        </span>
      </div>

      {parsed.clarifications_needed.length > 0 && (
        <div className="mb-4 p-3.5 rounded-xl bg-amber-50 border border-amber-200">
          <div className="flex items-center gap-2 mb-2">
            <MessageSquare className="w-4 h-4 text-amber-600" />
            <span className="text-sm font-bold text-amber-800">Clarification Required</span>
          </div>
          <p className="text-xs text-amber-700 mb-2">Missing information needed before the AI buyer can proceed:</p>
          <ul className="space-y-1">
            {parsed.clarifications_needed.map((q, i) => (
              <li key={i} className="flex items-start gap-2 text-xs text-amber-800">
                <span className="w-4 h-4 rounded-full bg-amber-200 text-amber-800 flex items-center justify-center flex-shrink-0 text-[10px] font-bold mt-0.5">{i + 1}</span>
                {q}
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="grid grid-cols-2 gap-2">
        {fields.map(f => (
          <div key={f.label} className={`rounded-xl p-3 ${f.value ? 'bg-slate-50 border border-slate-200' : 'bg-slate-50/50 border border-dashed border-slate-200'}`}>
            <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">{f.label}</p>
            <p className={`text-sm font-semibold mt-0.5 ${f.value ? 'text-slate-900' : 'text-slate-400 italic'}`}>
              {f.value || 'Not specified'}
            </p>
          </div>
        ))}
      </div>

      {parsed.intent && (
        <div className="mt-4 pt-3 border-t border-slate-100">
          <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400 mb-1.5">Structured Intent (backend-validated)</p>
          <pre className="text-[10px] font-mono text-slate-600 bg-slate-50 rounded-xl p-3 overflow-x-auto">
            {JSON.stringify(parsed.intent, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
}

export default function BuyerLabPage() {
  // NL input state
  const [nlText, setNlText] = useState('');
  const [parsed, setParsed] = useState<ParseIntentResponse | null>(null);
  const [parsing, setParsing] = useState(false);
  const [parseError, setParseError] = useState<string | null>(null);

  // Execution state
  const [running, setRunning] = useState(false);
  const [stepLogs, setStepLogs] = useState<any[]>([]);
  const [proposal, setProposal] = useState<any | null>(null);
  const [governanceResult, setGovernanceResult] = useState<any | null>(null);
  const [finalResult, setFinalResult] = useState<any | null>(null);
  const [rescueMode, setRescueMode] = useState(false);
  const [rescuing, setRescuing] = useState(false);
  const [rescueResult, setRescueResult] = useState<RescueAttemptResponse | null>(null);
  const [activeJourneyId, setActiveJourneyId] = useState<string | null>(null);
  const [showPresetsOpen, setShowPresetsOpen] = useState(true);

  const logsRef = useRef<HTMLDivElement>(null);

  function log(step: string, status: 'running' | 'success' | 'error' | 'info' | 'rescue', detail?: string) {
    const entry = { step, status, detail, ts: new Date().toISOString() };
    setStepLogs(prev => [...prev, entry]);
    setTimeout(() => logsRef.current?.scrollIntoView({ behavior: 'smooth' }), 100);
  }

  async function handleAttemptRescue() {
    if (!activeJourneyId) return;
    setRescuing(true);
    log('Commerce Rescue initiated…', 'rescue', 'Evaluating bounded constraint relaxation');
    try {
      const constraints = parsed?.intent?.constraints || {};
      const res = await attemptRescue({
        journey_id: activeJourneyId,
        failure_code: finalResult?.failure_code || 'INVENTORY_FAILURE',
        original_constraints: constraints,
      });
      setRescueResult(res);
      if (res.candidate) {
        log(`Rescue Candidate Found: ${res.candidate.sku}`, 'success',
          `Score: ${res.candidate.rescue_score} · Price: ${formatPaise(res.candidate.amount_minor)} · Matched: ${res.candidate.soft_constraints_matched.join(', ') || 'none'}`);
      } else {
        log(`Rescue result: ${res.rescue_status}`, 'error', res.reason);
      }
    } catch (err: any) {
      log('Rescue failed', 'error', err?.message || 'Rescue endpoint error');
    } finally {
      setRescuing(false);
    }
  }

  async function handleParse(text?: string) {
    const input = (text || nlText).trim();
    if (!input) return;
    if (text) setNlText(text);
    setParsing(true);
    setParsed(null);
    setParseError(null);
    try {
      const result = await parseIntent(input);
      setParsed(result);
    } catch (err) {
      setParseError('Failed to parse intent. Check backend connection.');
    } finally {
      setParsing(false);
    }
  }

  async function handleRun() {
    if (!parsed?.intent) return;
    const intent = parsed.intent;
    const c = intent.constraints;

    setRunning(true);
    setStepLogs([]);
    setProposal(null);
    setGovernanceResult(null);
    setFinalResult(null);
    setRescueMode(false);

    try {
      // Step 1: Create authorization
      log('Creating buyer authorization', 'running');
      const auth = await createAuthorization({
        merchant_id: 'm-test-1',
        max_amount_minor: c.budget_max || 1000000,
        currency: 'INR',
        purpose: intent.goal,
        expires_in_minutes: 30,
      });
      log('Buyer authorization created', 'success', `Auth ID: ${auth.authorization_id}`);

      // Step 2: Create journey
      log('Creating AI buyer journey', 'running');
      const journey = await createJourney({
        merchant_id: 'm-test-1',
        authorization_id: auth.authorization_id,
        intent: { goal: intent.goal, constraints: c },
        buyer_type: 'individual',
      });
      setActiveJourneyId(journey.journey_id);
      log('Journey initialized', 'success', `Journey ID: ${journey.journey_id}`);

      // Step 3: Run buyer agent
      log('AI buyer agent searching catalog…', 'running',
        `Searching: category=${c.category}, color=${c.color || 'any'}, size=${c.size || 'any'}`);
      const runResult = await runJourney(journey.journey_id);
      log(`Agent search: ${runResult.status}`, runResult.status === 'COMPLETED' ? 'success' : 'error',
        runResult.failure_code ? `Failure: ${runResult.failure_code}` : undefined);

      if (runResult.status !== 'COMPLETED' || !runResult.proposal) {
        if (runResult.failure_code?.includes('INVENTORY') || runResult.failure_code?.includes('CONSTRAINT')) {
          setRescueMode(true);
          log('Safe Commerce Rescue triggered', 'rescue',
            `Failure: ${runResult.failure_code}. Available rescue actions shown below.`);
        }
        setFinalResult({ ...runResult, journey_id: journey.journey_id });
        return;
      }

      // Step 4: Propose checkout
      log('Proposing AI Purchase Request…', 'running');
      const proposal = runResult.proposal;
      setProposal(proposal);

      const checkoutProposal = await proposeCheckout({
        journey_id: journey.journey_id,
        merchant_id: 'm-test-1',
        authorization_id: auth.authorization_id,
        variant_id: proposal.variant_id,
        quantity: c.quantity || 1,
        expected_amount_minor: proposal.amount_minor || (c.budget_max || 100000),
        currency: 'INR',
        buyer_type: 'individual',
      });

      log('Transaction Safety Checks', checkoutProposal.status === 'APPROVED' ? 'success' : 'error',
        checkoutProposal.status === 'APPROVED'
          ? `12/12 checks passed — AI Purchase Request approved`
          : `Blocked: ${checkoutProposal.reason}`);

      setGovernanceResult(checkoutProposal);

      if (checkoutProposal.status !== 'APPROVED') {
        if (checkoutProposal.reason?.includes('price') || checkoutProposal.reason?.includes('inventory')) {
          setRescueMode(true);
          log('Safe Commerce Rescue triggered', 'rescue', 'Attempting price/inventory refresh…');
        }
        setFinalResult({ status: 'BLOCKED', reason: checkoutProposal.reason, journey_id: journey.journey_id });
        return;
      }

      // Step 5: Execute checkout (governance-gated)
      log('Executing checkout (governance-gated)…', 'running');
      const execution = await executeCheckout({
        journey_id: journey.journey_id,
        authorization_id: auth.authorization_id,
        proposal: checkoutProposal,
      });

      log(`Payment: ${execution.status}`, execution.status === 'SUCCESS' ? 'success' : 'error',
        execution.razorpay_order_id ? `Razorpay Order: ${execution.razorpay_order_id}` : undefined);

      setFinalResult({ ...execution, journey_id: journey.journey_id });

    } catch (err: any) {
      log('System error', 'error', err?.message || 'Unknown error');
      setFinalResult({ status: 'ERROR', error: err?.message });
    } finally {
      setRunning(false);
    }
  }

  function reset() {
    setNlText('');
    setParsed(null);
    setParseError(null);
    setStepLogs([]);
    setProposal(null);
    setGovernanceResult(null);
    setFinalResult(null);
    setRescueMode(false);
    setRescueResult(null);
    setActiveJourneyId(null);
  }

  const canRun = parsed?.intent && parsed.clarifications_needed.length === 0 && !running;

  return (
    <div className="space-y-8">
      <div>
        <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">Step 2 · Test</p>
        <h1 className="text-3xl font-extrabold text-slate-900 tracking-tight">Try one AI purchase</h1>
        <p className="text-sm text-slate-600 mt-1 max-w-2xl">
          Pick an example or type a request. Parse first so you can see what the agent understood, then run the journey. Nothing charges real money.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left: NL Input + Intent Panel */}
        <div className="space-y-5">
          {/* Primary NL Input */}
          <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-xs">
            <div className="flex items-center gap-2 mb-3">
              <MessageSquare className="w-4 h-4 text-slate-500" />
              <h3 className="font-bold text-slate-900 text-sm">Describe what you want</h3>
              <span className="ml-auto text-[10px] text-slate-400">Backend-parsed — not regex</span>
            </div>
            <textarea
              value={nlText}
              onChange={e => { setNlText(e.target.value); setParsed(null); }}
              onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleParse(); }}}
              placeholder="e.g. Find black running shoes, size 9, under ₹6,000, buy 1 pair"
              rows={3}
              aria-label="What the AI buyer should purchase"
              className="w-full px-4 py-3 rounded-xl border border-slate-200 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-slate-900 focus:border-transparent resize-none bg-slate-50"
            />
            <div className="flex items-center gap-2 mt-3">
              <button
                onClick={() => handleParse()}
                disabled={!nlText.trim() || parsing}
                className="flex items-center gap-2 px-4 py-2 rounded-xl bg-slate-900 text-white text-sm font-semibold hover:bg-slate-800 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
              >
                {parsing ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
                {parsing ? 'Parsing…' : 'Parse Intent'}
              </button>
              {parsed?.intent && parsed.clarifications_needed.length === 0 && (
                <button
                  onClick={handleRun}
                  disabled={!canRun}
                  className="flex items-center gap-2 px-4 py-2 rounded-xl bg-emerald-700 text-white text-sm font-semibold hover:bg-emerald-600 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
                >
                  {running ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
                  {running ? 'Running…' : 'Run AI Journey'}
                </button>
              )}
              {(parsed || stepLogs.length > 0) && (
                <button onClick={reset} className="px-3 py-2 rounded-xl text-slate-600 hover:bg-slate-100 text-sm transition-all">
                  Reset
                </button>
              )}
            </div>
            {parseError && (
              <p className="text-xs text-red-600 mt-2 flex items-center gap-1.5">
                <AlertCircle className="w-3.5 h-3.5" />{parseError}
              </p>
            )}
          </div>

          {/* Example queries */}
          <div className="bg-white border border-slate-200 rounded-2xl p-4 shadow-xs">
            <button
              className="flex items-center gap-2 w-full text-left"
              onClick={() => setShowPresetsOpen(!showPresetsOpen)}
            >
              <Lightbulb className="w-4 h-4 text-amber-500" />
              <span className="text-sm font-semibold text-slate-700">Start with an example</span>
              {showPresetsOpen ? <ChevronUp className="w-4 h-4 text-slate-400 ml-auto" /> : <ChevronDown className="w-4 h-4 text-slate-400 ml-auto" />}
            </button>
            {showPresetsOpen && (
              <div className="mt-3 space-y-2">
                {EXAMPLE_QUERIES.map((q, i) => (
                  <button
                    key={i}
                    onClick={() => handleParse(q)}
                    className="w-full text-left px-3 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-700 hover:bg-indigo-50 hover:border-indigo-200 hover:text-indigo-900 transition-all font-medium"
                  >
                    "{q}"
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Parsed intent panel */}
          {parsed && <IntentPanel parsed={parsed} />}

          {/* Rescue mode panel */}
          {rescueMode && (
            <div className="bg-amber-50 border border-amber-200 rounded-2xl p-5">
              <div className="flex items-center gap-2 mb-3">
                <AlertTriangle className="w-4 h-4 text-amber-600" />
                <h3 className="font-bold text-amber-900 text-sm">Safe Commerce Rescue</h3>
              </div>
              <p className="text-xs text-amber-700 mb-4">
                The AI buyer hit a failure. These are the bounded rescue actions the merchant allows. The agent will not negotiate outside these options.
              </p>
              <div className="space-y-2 mb-4">
                {RESCUE_ACTIONS.map(action => (
                  <div key={action.code} className="flex items-center gap-3 p-3 bg-white border border-amber-200 rounded-xl">
                    <div className="flex-1">
                      <p className="text-sm font-semibold text-slate-900">{action.label}</p>
                      <p className="text-xs text-slate-500">{action.desc}</p>
                    </div>
                    <code className="text-[10px] font-mono text-amber-800 bg-amber-100 px-1.5 py-0.5 rounded border border-amber-200">
                      {action.code}
                    </code>
                  </div>
                ))}
              </div>

              {/* Interactive Rescue Trigger */}
              {activeJourneyId && !rescueResult && (
                <button
                  onClick={handleAttemptRescue}
                  disabled={rescuing}
                  className="w-full py-2.5 px-4 rounded-xl bg-amber-600 hover:bg-amber-700 text-white font-bold text-xs flex items-center justify-center gap-2 shadow-xs transition-all disabled:opacity-50"
                >
                  {rescuing ? (
                    <>
                      <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                      Evaluating candidates…
                    </>
                  ) : (
                    <>
                      <Sparkles className="w-3.5 h-3.5" />
                      Execute Commerce Rescue (Bounded)
                    </>
                  )}
                </button>
              )}

              {/* Rescue Result Display */}
              {rescueResult && (
                <div className="mt-3 p-4 rounded-xl bg-white border border-amber-300 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-slate-900">Rescue Status:</span>
                    <span className={`text-[11px] font-bold px-2 py-0.5 rounded-full ${
                      rescueResult.candidate ? 'bg-emerald-100 text-emerald-800' : 'bg-rose-100 text-rose-800'
                    }`}>
                      {rescueResult.rescue_status}
                    </span>
                  </div>
                  {rescueResult.candidate && (
                    <div className="text-xs text-slate-700 space-y-1 pt-2 border-t border-slate-100">
                      <p><strong>Candidate:</strong> {rescueResult.candidate.product_name} ({rescueResult.candidate.sku})</p>
                      <p><strong>Price:</strong> {formatPaise(rescueResult.candidate.amount_minor)}</p>
                      <p><strong>Rescue Score:</strong> {rescueResult.candidate.rescue_score} / 1.0</p>
                      <p className="text-emerald-700"><strong>Matched Constraints:</strong> {rescueResult.candidate.soft_constraints_matched.join(', ') || 'All satisfied'}</p>
                      {rescueResult.candidate.soft_constraints_relaxed.length > 0 && (
                        <p className="text-amber-700"><strong>Relaxed (Soft):</strong> {rescueResult.candidate.soft_constraints_relaxed.join(', ')}</p>
                      )}
                    </div>
                  )}
                  {rescueResult.reason && (
                    <p className="text-[11px] text-slate-500 pt-1">{rescueResult.reason}</p>
                  )}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Right: Execution trace */}
        <div className="space-y-5">
          {/* Step logs */}
          <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-xs min-h-[200px]">
            <div className="flex items-center gap-2 mb-4">
              <Code2 className="w-4 h-4 text-slate-500" />
              <h3 className="font-bold text-slate-900 text-sm">Execution Trace</h3>
              {running && (
                <span className="ml-auto text-xs text-slate-500 flex items-center gap-1.5">
                  <RefreshCw className="w-3 h-3 animate-spin" />Running…
                </span>
              )}
            </div>

            {stepLogs.length === 0 ? (
              <div className="text-center py-10 text-slate-400">
                <Bot className="w-8 h-8 mx-auto mb-2 opacity-40" />
                <p className="text-sm">Parse your intent and run a journey to see the step-by-step trace.</p>
              </div>
            ) : (
              <div className="space-y-2">
                {stepLogs.map((log, i) => (
                  <div key={i} className={`flex items-start gap-3 p-3 rounded-xl text-xs ${
                    log.status === 'success' ? 'bg-emerald-50 border border-emerald-200' :
                    log.status === 'error' ? 'bg-red-50 border border-red-200' :
                    log.status === 'rescue' ? 'bg-amber-50 border border-amber-200' :
                    log.status === 'info' ? 'bg-blue-50 border border-blue-200' :
                    'bg-slate-50 border border-slate-200'
                  }`}>
                    <div className="flex-shrink-0 mt-0.5">
                      {log.status === 'success' && <CheckCircle2 className="w-4 h-4 text-emerald-600" />}
                      {log.status === 'error' && <AlertCircle className="w-4 h-4 text-red-500" />}
                      {log.status === 'running' && <RefreshCw className="w-4 h-4 text-slate-400 animate-spin" />}
                      {log.status === 'rescue' && <AlertTriangle className="w-4 h-4 text-amber-500" />}
                      {log.status === 'info' && <Clock className="w-4 h-4 text-blue-500" />}
                    </div>
                    <div>
                      <p className="font-semibold text-slate-900">{log.step}</p>
                      {log.detail && <p className="text-slate-600 mt-0.5">{log.detail}</p>}
                    </div>
                    <span className="ml-auto text-slate-400 font-mono text-[10px] flex-shrink-0">
                      {new Date(log.ts).toLocaleTimeString()}
                    </span>
                  </div>
                ))}
                <div ref={logsRef} />
              </div>
            )}
          </div>

          {/* Governance / Transaction Safety result */}
          {governanceResult && (
            <div className={`rounded-2xl p-5 border ${governanceResult.status === 'APPROVED' ? 'bg-emerald-50 border-emerald-200' : 'bg-red-50 border-red-200'}`}>
              <div className="flex items-center gap-2 mb-3">
                <ShieldCheck className={`w-5 h-5 ${governanceResult.status === 'APPROVED' ? 'text-emerald-600' : 'text-red-500'}`} />
                <h3 className="font-bold text-slate-900 text-sm">Transaction Safety Checks</h3>
                <span className={`ml-auto text-[11px] font-bold px-2 py-0.5 rounded-full border ${governanceResult.status === 'APPROVED' ? 'bg-emerald-100 text-emerald-800 border-emerald-300' : 'bg-red-100 text-red-800 border-red-300'}`}>
                  {governanceResult.status === 'APPROVED' ? '12/12 Passed' : 'Blocked'}
                </span>
              </div>
              {proposal && (
                <div className="text-xs text-slate-700 space-y-1">
                  <p><strong>Variant:</strong> {proposal.variant_id}</p>
                  <p><strong>Amount:</strong> {formatPaise(proposal.amount_minor || 0)}</p>
                  <p><strong>Status:</strong> {governanceResult.status}</p>
                  {governanceResult.reason && <p><strong>Reason:</strong> {governanceResult.reason}</p>}
                </div>
              )}
            </div>
          )}

          {/* Final result */}
          {finalResult && (
            <div className={`rounded-2xl p-5 border ${
              finalResult.status === 'SUCCESS' ? 'bg-emerald-50 border-emerald-200' :
              finalResult.status === 'BLOCKED' ? 'bg-amber-50 border-amber-200' :
              'bg-red-50 border-red-200'
            }`}>
              <div className="flex items-center gap-2 mb-3">
                <CreditCard className={`w-5 h-5 ${finalResult.status === 'SUCCESS' ? 'text-emerald-600' : 'text-red-500'}`} />
                <h3 className="font-bold text-slate-900 text-sm">Journey Result</h3>
                <StatusBadge status={finalResult.status} />
              </div>
              <div className="text-xs text-slate-700 space-y-1">
                {finalResult.razorpay_order_id && <p><strong>Razorpay Order:</strong> {finalResult.razorpay_order_id}</p>}
                {finalResult.journey_id && <p><strong>Journey ID:</strong> {finalResult.journey_id}</p>}
                {finalResult.reason && <p><strong>Block reason:</strong> {finalResult.reason}</p>}
                {finalResult.failure_code && <p><strong>Failure code:</strong> {finalResult.failure_code}</p>}
                {finalResult.error && <p><strong>Error:</strong> {finalResult.error}</p>}
              </div>
              {(finalResult.status === 'BLOCKED' || finalResult.status === 'COMPLETED' && !finalResult.razorpay_order_id) && (
                <div className="mt-3 pt-3 border-t border-slate-200 text-xs text-slate-600">
                  This failure has been logged to <strong>Failure Analysis</strong> for classification and fix recommendation.
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
