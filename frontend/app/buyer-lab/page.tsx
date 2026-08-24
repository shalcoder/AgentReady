'use client';

import { useState } from 'react';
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
} from 'lucide-react';
import { StatusBadge } from '@/components/StatusBadge';
import {
  createAuthorization,
  createJourney,
  runJourney,
  proposeCheckout,
  executeCheckout,
  formatPaise,
} from '@/lib/api';

const PRESETS = [
  {
    label: 'Standard Running Shoe (Happy Path)',
    goal: 'buy_running_shoes',
    category: 'running_shoes',
    size: '9',
    color: 'black',
    budgetRupees: 6000,
    qty: 1,
  },
  {
    label: 'Women\'s Pink Shoe Size 6',
    goal: 'buy_running_shoes',
    category: 'running_shoes',
    size: '6',
    color: 'pink',
    budgetRupees: 5500,
    qty: 1,
  },
  {
    label: 'GPS Running Watch under ₹30,000',
    goal: 'buy_sports_watch',
    category: 'accessories',
    size: '',
    color: 'black',
    budgetRupees: 30000,
    qty: 1,
  },
  {
    label: 'Zero Stock Trapped Query',
    goal: 'buy_running_shoes',
    category: 'running_shoes',
    size: '12',
    color: 'neon_green',
    budgetRupees: 7000,
    qty: 1,
  },
];

export default function BuyerLabPage() {
  // Form state
  const [goal, setGoal] = useState('buy_running_shoes');
  const [category, setCategory] = useState('running_shoes');
  const [size, setSize] = useState('9');
  const [color, setColor] = useState('black');
  const [budgetRupees, setBudgetRupees] = useState(6000);
  const [quantity, setQuantity] = useState(1);

  // Execution state
  const [running, setRunning] = useState(false);
  const [stepLogs, setStepLogs] = useState<any[]>([]);
  const [proposal, setProposal] = useState<any | null>(null);
  const [governanceResult, setGovernanceResult] = useState<any | null>(null);
  const [paymentResult, setPaymentResult] = useState<any | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Merchant ID default for demo
  const merchantId = 'runfast-sports';

  function applyPreset(p: typeof PRESETS[0]) {
    setGoal(p.goal);
    setCategory(p.category);
    setSize(p.size);
    setColor(p.color);
    setBudgetRupees(p.budgetRupees);
    setQuantity(p.qty);
  }

  async function handleSimulate() {
    setRunning(true);
    setStepLogs([]);
    setProposal(null);
    setGovernanceResult(null);
    setPaymentResult(null);
    setErrorMsg(null);

    const budgetPaise = budgetRupees * 100;

    try {
      // Step 1: Create Authorization
      addLog('AUTH', 'Authorizing buyer spending cap...', { max_amount: formatPaise(budgetPaise), purpose: 'purchase' });
      const auth = await createAuthorization({
        merchant_id: 'm-test-1', // Default demo merchant ID
        max_amount_minor: budgetPaise,
      });
      addLog('AUTH_GRANTED', `Proof of Authority generated: ${auth.authorization_id.slice(0, 8)}...`, auth);

      // Step 2: Initialize Journey
      addLog('JOURNEY', 'Initializing autonomous buyer session...', { goal, constraints: { category, size, color, budgetPaise } });
      const journey = await createJourney({
        merchant_id: 'm-test-1',
        authorization_id: auth.authorization_id,
        intent: {
          goal,
          constraints: {
            category: category || undefined,
            size: size || undefined,
            color: color || undefined,
            budget_max: budgetPaise,
            quantity: quantity,
          },
        },
      });

      // Step 3: Run Buyer Agent
      addLog('AGENT', 'Agent searching catalog and filtering constraints...', { journey_id: journey.journey_id });
      const runResult = await runJourney(journey.journey_id);

      if (!runResult.proposal) {
        setErrorMsg(`Journey failed with code: ${runResult.failure_code || 'SEARCH_FAILURE'}`);
        addLog('FAIL', `Buyer Agent could not find satisfying candidate: ${runResult.failure_code}`, runResult);
        setRunning(false);
        return;
      }

      setProposal(runResult.proposal);
      addLog('PROPOSAL', 'AI Agent generated structured OrderProposal (Pydantic validated)', runResult.proposal);

      // Step 4: Propose Checkout to Governance Engine
      addLog('GOVERNANCE', 'Submitting OrderProposal to 12-check Governance Engine...', {});
      const govDecision = await proposeCheckout({
        journey_id: journey.journey_id,
        merchant_id: 'm-test-1',
        authorization_id: auth.authorization_id,
        variant_id: runResult.proposal.variant_id,
        quantity: runResult.proposal.quantity,
        expected_amount_minor: runResult.proposal.total_amount_minor,
        currency: runResult.proposal.currency,
        buyer_type: runResult.proposal.buyer_type,
        discount_minor: runResult.proposal.discount_minor,
      });

      setGovernanceResult(govDecision);

      if (govDecision.decision !== 'ALLOW') {
        setErrorMsg(`Governance DENY: ${govDecision.reason}`);
        addLog('GOV_DENY', `Governance check failed: ${govDecision.reason}`, govDecision.checks);
        setRunning(false);
        return;
      }

      addLog('GOV_ALLOW', 'All 12 Invariant Checks PASSED! Decision: ALLOW', govDecision.checks);

      // Step 5: Payment Gate Execution
      addLog('PAYMENT', 'Executing 14-step Payment Gate (Atomic inventory lock & Razorpay test order)...', {});
      const payExec = await executeCheckout({
        journey_id: journey.journey_id,
        authorization_id: auth.authorization_id,
        proposal: runResult.proposal,
      });

      setPaymentResult(payExec);
      addLog('PAY_SUCCESS', `Razorpay Order Created: ${payExec.razorpay_order_id}`, payExec);

    } catch (err: any) {
      console.error(err);
      setErrorMsg(err.message || 'Simulation error');
      addLog('ERROR', err.message || 'Unexpected exception', {});
    } finally {
      setRunning(false);
    }
  }

  function addLog(stage: string, message: string, data: any) {
    setStepLogs((prev) => [...prev, { stage, message, data, timestamp: new Date().toLocaleTimeString() }]);
  }

  return (
    <div className="space-y-8">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-white tracking-tight flex items-center gap-2.5">
          <Bot className="w-7 h-7 text-indigo-400" />
          Interactive Buyer Lab
        </h1>
        <p className="text-sm text-slate-400 mt-1">
          Configure buyer parameters, observe agent tool calls, inspect structured schemas, and verify governance invariants live.
        </p>
      </div>

      {/* Preset Pills */}
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs font-semibold text-slate-400 mr-1">Presets:</span>
        {PRESETS.map((p, idx) => (
          <button
            key={idx}
            onClick={() => applyPreset(p)}
            className="px-3 py-1.5 rounded-lg bg-[#1E293B] hover:bg-[#334155] border border-slate-700 text-xs text-slate-200 transition-all"
          >
            {p.label}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
        {/* Left Config Column */}
        <div className="lg:col-span-5 space-y-6">
          <div className="p-6 rounded-2xl bg-[#131B2E] border border-[#1E293B] space-y-5">
            <h3 className="font-semibold text-white border-b border-[#1E293B] pb-3">Buyer Intent & Constraints</h3>

            <div>
              <label className="block text-xs font-semibold text-slate-300 uppercase mb-2">Natural Language Goal</label>
              <input
                type="text"
                value={goal}
                onChange={(e) => setGoal(e.target.value)}
                placeholder="e.g. buy_running_shoes"
                className="w-full px-3.5 py-2.5 rounded-xl bg-[#0B0F19] border border-slate-700 text-sm text-white focus:outline-none focus:border-indigo-500"
              />
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-300 uppercase mb-2">Category</label>
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-[#0B0F19] border border-slate-700 text-sm text-white focus:outline-none focus:border-indigo-500"
                >
                  <option value="running_shoes">Running Shoes</option>
                  <option value="trail_shoes">Trail Shoes</option>
                  <option value="training_shoes">Training Shoes</option>
                  <option value="racing_shoes">Racing Shoes</option>
                  <option value="accessories">Accessories</option>
                  <option value="apparel">Apparel</option>
                  <option value="recovery">Recovery</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 uppercase mb-2">Quantity</label>
                <input
                  type="number"
                  min="1"
                  max="10"
                  value={quantity}
                  onChange={(e) => setQuantity(parseInt(e.target.value) || 1)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-[#0B0F19] border border-slate-700 text-sm text-white focus:outline-none focus:border-indigo-500"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-300 uppercase mb-2">Size</label>
                <input
                  type="text"
                  value={size}
                  onChange={(e) => setSize(e.target.value)}
                  placeholder="e.g. 9, 8, M, S"
                  className="w-full px-3.5 py-2.5 rounded-xl bg-[#0B0F19] border border-slate-700 text-sm text-white focus:outline-none focus:border-indigo-500"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 uppercase mb-2">Color</label>
                <input
                  type="text"
                  value={color}
                  onChange={(e) => setColor(e.target.value)}
                  placeholder="e.g. black, pink"
                  className="w-full px-3.5 py-2.5 rounded-xl bg-[#0B0F19] border border-slate-700 text-sm text-white focus:outline-none focus:border-indigo-500"
                />
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="text-xs font-semibold text-slate-300 uppercase">Budget Cap</label>
                <span className="text-xs font-mono font-bold text-emerald-400">₹{budgetRupees.toLocaleString('en-IN')}</span>
              </div>
              <input
                type="range"
                min="500"
                max="35000"
                step="500"
                value={budgetRupees}
                onChange={(e) => setBudgetRupees(parseInt(e.target.value))}
                className="w-full accent-indigo-500"
              />
            </div>

            <button
              onClick={handleSimulate}
              disabled={running}
              className="w-full py-3 rounded-xl bg-gradient-to-r from-indigo-600 to-emerald-600 hover:from-indigo-500 hover:to-emerald-500 text-white font-semibold text-sm flex items-center justify-center gap-2 shadow-lg shadow-indigo-900/20 transition-all disabled:opacity-50"
            >
              {running ? (
                <>
                  <div className="w-4 h-4 border-2 border-white/20 border-t-white rounded-full animate-spin" />
                  Simulating Journey...
                </>
              ) : (
                <>
                  <Play className="w-4 h-4 fill-white" />
                  Run Autonomous Simulation
                </>
              )}
            </button>
          </div>

          {/* Governance Verification Panel */}
          {governanceResult && (
            <div className="p-6 rounded-2xl bg-[#131B2E] border border-[#1E293B] space-y-3">
              <div className="flex items-center justify-between">
                <h4 className="font-semibold text-white text-sm flex items-center gap-2">
                  <ShieldCheck className="w-4 h-4 text-emerald-400" />
                  12 Governance Checks
                </h4>
                <StatusBadge status={governanceResult.decision} />
              </div>
              <div className="grid grid-cols-2 gap-1.5 text-[11px]">
                {Object.entries(governanceResult.checks || {}).map(([name, res]: [string, any]) => (
                  <div key={name} className="flex items-center justify-between p-1.5 rounded bg-[#0B0F19] border border-slate-800">
                    <span className="text-slate-400 truncate">{name}</span>
                    <span className={res === 'PASS' ? 'text-emerald-400 font-bold' : 'text-rose-400 font-bold'}>
                      {res}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Right Live Simulation Trace */}
        <div className="lg:col-span-7 space-y-6">
          <div className="p-6 rounded-2xl bg-[#131B2E] border border-[#1E293B] flex flex-col h-full min-h-[500px]">
            <div className="flex items-center justify-between border-b border-[#1E293B] pb-4 mb-4">
              <h3 className="font-semibold text-white flex items-center gap-2">
                <Bot className="w-5 h-5 text-indigo-400" />
                Live Reasoning Trace & Telemetry
              </h3>
              {paymentResult && (
                <span className="text-xs text-emerald-400 font-mono flex items-center gap-1.5">
                  <CreditCard className="w-3.5 h-3.5" />
                  {paymentResult.razorpay_order_id}
                </span>
              )}
            </div>

            {stepLogs.length === 0 && !running && (
              <div className="flex-1 flex flex-col items-center justify-center text-center p-8 text-slate-500">
                <Sparkles className="w-12 h-12 mb-3 text-slate-600" />
                <p className="text-sm font-medium text-slate-400">Ready to execute autonomous buyer simulation</p>
                <p className="text-xs mt-1 max-w-sm">Click "Run Autonomous Simulation" to trigger intent parsing, catalog search, constraint satisfaction, and the 12-check governance engine.</p>
              </div>
            )}

            {/* Log Sequence */}
            <div className="flex-1 space-y-3 overflow-y-auto max-h-[500px] pr-2 font-mono text-xs">
              {stepLogs.map((log, i) => (
                <div
                  key={i}
                  className="p-3 rounded-xl bg-[#0B0F19] border border-slate-800/80 space-y-1.5 transition-all"
                >
                  <div className="flex items-center justify-between text-[11px]">
                    <span className="px-2 py-0.5 rounded bg-indigo-950/60 text-indigo-400 border border-indigo-800/40 font-bold">
                      {log.stage}
                    </span>
                    <span className="text-slate-500">{log.timestamp}</span>
                  </div>
                  <p className="text-slate-200 font-sans text-xs">{log.message}</p>
                  {log.data && Object.keys(log.data).length > 0 && (
                    <pre className="p-2 rounded bg-[#070A11] border border-slate-900 text-[10px] text-emerald-400/90 overflow-x-auto">
                      {JSON.stringify(log.data, null, 2)}
                    </pre>
                  )}
                </div>
              ))}
            </div>

            {/* Error banner */}
            {errorMsg && (
              <div className="mt-4 p-3 rounded-xl bg-rose-950/40 border border-rose-800/50 flex items-center gap-2.5 text-xs text-rose-300">
                <AlertCircle className="w-4 h-4 shrink-0 text-rose-400" />
                <span>{errorMsg}</span>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
