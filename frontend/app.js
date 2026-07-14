const API_BASE = window.API_BASE || 'http://localhost:8000/api';

const FIELDS = [
  'purchase_price', 'size_sqm', 'cold_rent_per_sqm', 'acquisition_cost_pct',
  'equity', 'interest_pct', 'tilgung_pct',
  'non_recoverable_costs', 'maintenance_monthly', 'vacancy_pct',
  'building_share_pct', 'afa_rate_pct', 'marginal_tax_rate_pct',
];

function readInputs() {
  const inputs = {};
  for (const field of FIELDS) {
    inputs[field] = parseFloat(document.getElementById(field).value);
  }
  return inputs;
}

// Mirrors backend/packages worth of logic, but computed client-side so
// results update live while dragging sliders (no round trip needed).
function compute(p) {
  const acquisitionCosts = p.purchase_price * p.acquisition_cost_pct / 100;
  const totalCost = p.purchase_price + acquisitionCosts;
  const loanAmount = Math.max(totalCost - p.equity, 0);
  const monthlyPayment = loanAmount * (p.interest_pct + p.tilgung_pct) / 100 / 12;

  const coldRentMonthly = p.size_sqm * p.cold_rent_per_sqm;
  const netAnnualRent = (coldRentMonthly - p.non_recoverable_costs - p.maintenance_monthly)
    * 12 * (1 - p.vacancy_pct / 100);

  const grossYieldPct = p.purchase_price > 0 ? coldRentMonthly * 12 / p.purchase_price * 100 : 0;
  const netYieldPct = totalCost > 0 ? netAnnualRent / totalCost * 100 : 0;

  const interestYear1 = loanAmount * p.interest_pct / 100;
  const principalYear1 = loanAmount * p.tilgung_pct / 100;

  const buildingValue = totalCost * p.building_share_pct / 100;
  const afaAnnual = buildingValue * p.afa_rate_pct / 100;

  const taxableResult = netAnnualRent - interestYear1 - afaAnnual;
  const taxEffectAnnual = -taxableResult * p.marginal_tax_rate_pct / 100;

  const cashFlowBeforeTaxMonthly = netAnnualRent / 12 - monthlyPayment;
  const cashFlowAfterTaxMonthly = cashFlowBeforeTaxMonthly + taxEffectAnnual / 12;

  const returnOnEquityPct = p.equity > 0
    ? (cashFlowAfterTaxMonthly * 12 + principalYear1) / p.equity * 100 : 0;

  return {
    acquisition_costs: acquisitionCosts,
    total_cost: totalCost,
    loan_amount: loanAmount,
    monthly_payment: monthlyPayment,
    price_per_sqm: p.size_sqm > 0 ? p.purchase_price / p.size_sqm : 0,
    cold_rent_monthly: coldRentMonthly,
    gross_yield_pct: grossYieldPct,
    net_yield_pct: netYieldPct,
    cash_flow_before_tax_monthly: cashFlowBeforeTaxMonthly,
    tax_effect_annual: taxEffectAnnual,
    cash_flow_after_tax_monthly: cashFlowAfterTaxMonthly,
    return_on_equity_pct: returnOnEquityPct,
    principal_year1: principalYear1,
    equity_debt_curve: equityDebtCurve(totalCost, loanAmount, p.interest_pct, p.tilgung_pct),
  };
}

function equityDebtCurve(totalCost, loanAmount, interestPct, tilgungPct) {
  const monthlyRate = interestPct / 100 / 12;
  const payment = loanAmount * (interestPct + tilgungPct) / 100 / 12;
  let debt = loanAmount;
  const series = [{ year: 0, equity: totalCost - debt, debt }];

  for (let year = 1; year <= 15; year++) {
    for (let m = 0; m < 12; m++) {
      const interest = debt * monthlyRate;
      debt = Math.max(debt - (payment - interest), 0);
    }
    series.push({ year, equity: totalCost - debt, debt });
  }
  return series;
}

const eur = (n) => n.toLocaleString('de-DE', { maximumFractionDigits: 0 }) + ' €';
const pct = (n) => n.toLocaleString('de-DE', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + ' %';
const dec = (n, unit) => n.toLocaleString('de-DE', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + ' ' + unit;

// how each slider's live value is displayed next to it
const FIELD_DISPLAY = {
  purchase_price: (v) => eur(v),
  size_sqm: (v) => dec(v, 'm²'),
  cold_rent_per_sqm: (v) => dec(v, '€/m²'),
  acquisition_cost_pct: (v) => pct(v),
  equity: (v) => eur(v),
  interest_pct: (v) => pct(v),
  tilgung_pct: (v) => pct(v),
  non_recoverable_costs: (v) => eur(v),
  maintenance_monthly: (v) => eur(v),
  vacancy_pct: (v) => pct(v),
  building_share_pct: (v) => pct(v),
  afa_rate_pct: (v) => pct(v),
  marginal_tax_rate_pct: (v) => pct(v),
};

function renderResults(inputs, r) {
  document.getElementById('results').innerHTML = `
    <div class="tile"><span>Total acquisition cost</span><strong>${eur(r.total_cost)}</strong></div>
    <div class="tile"><span>Loan amount</span><strong>${eur(r.loan_amount)}</strong></div>
    <div class="tile"><span>Monthly payment</span><strong>${eur(r.monthly_payment)}/mo</strong></div>
    <div class="tile"><span>Price per m²</span><strong>${eur(r.price_per_sqm)}</strong></div>
    <div class="tile"><span>Gross yield</span><strong>${pct(r.gross_yield_pct)}</strong></div>
    <div class="tile"><span>Net yield</span><strong>${pct(r.net_yield_pct)}</strong></div>
    <div class="tile"><span>Cash flow before tax</span><strong class="${r.cash_flow_before_tax_monthly < 0 ? 'neg' : 'pos'}">${eur(r.cash_flow_before_tax_monthly)}/mo</strong></div>
    <div class="tile"><span>Cash flow after tax</span><strong class="${r.cash_flow_after_tax_monthly < 0 ? 'neg' : 'pos'}">${eur(r.cash_flow_after_tax_monthly)}/mo</strong></div>
    <div class="tile"><span>Return on equity</span><strong class="pos">${pct(r.return_on_equity_pct)}</strong></div>
  `;
  drawChart(r.equity_debt_curve);
}

function drawChart(series) {
  const canvas = document.getElementById('chart');
  const ctx = canvas.getContext('2d');
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  canvas.width = width;
  canvas.height = height;
  ctx.clearRect(0, 0, width, height);

  const padLeft = 50, padRight = 12, padTop = 12, padBottom = 26;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;

  const maxVal = Math.max(...series.map((s) => Math.max(s.equity, s.debt)), 1);
  const step = Math.pow(10, Math.floor(Math.log10(maxVal))) / 2 || 1;
  const niceMax = Math.ceil(maxVal / step) * step;

  const x = (i) => padLeft + (i / (series.length - 1)) * plotW;
  const y = (v) => padTop + plotH - (v / niceMax) * plotH;

  // gridlines + y-axis labels
  ctx.font = '11px system-ui, sans-serif';
  ctx.fillStyle = '#888';
  ctx.strokeStyle = '#2a2a2a';
  ctx.lineWidth = 1;
  const gridLines = 5;
  for (let i = 0; i <= gridLines; i++) {
    const v = (niceMax / gridLines) * i;
    const yy = y(v);
    ctx.beginPath();
    ctx.moveTo(padLeft, yy);
    ctx.lineTo(width - padRight, yy);
    ctx.stroke();
    ctx.textAlign = 'right';
    ctx.textBaseline = 'middle';
    ctx.fillText(Math.round(v / 1000) + 'k', padLeft - 8, yy);
  }

  // x-axis year labels
  ctx.textAlign = 'center';
  ctx.textBaseline = 'top';
  series.forEach((s, i) => {
    if (s.year % 1 === 0) ctx.fillText('Y' + s.year, x(i), height - padBottom + 8);
  });

  const plot = (key, color, dash) => {
    ctx.beginPath();
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.setLineDash(dash);
    series.forEach((s, i) => i === 0 ? ctx.moveTo(x(i), y(s[key])) : ctx.lineTo(x(i), y(s[key])));
    ctx.stroke();
  };
  plot('debt', '#999', [4, 4]);
  plot('equity', '#2fae66', []);
  ctx.setLineDash([]);
}

function resetToDefaults() {
  document.getElementById('state_select').value = '';
  document.getElementById('acquisition_cost_pct').disabled = false;
  document.querySelectorAll('input[type=range]').forEach((input) => {
    input.value = input.defaultValue;
    input.dispatchEvent(new Event('input'));
  });
}
document.getElementById('resetBtn').addEventListener('click', resetToDefaults);

function recalc() {
  const inputs = readInputs();
  const results = compute(inputs);
  window.currentCase = { inputs, results };
  renderResults(inputs, results);
}

document.querySelectorAll('input[type=range]').forEach((input) => {
  const out = document.getElementById('out_' + input.id);
  const format = FIELD_DISPLAY[input.id] || ((v) => v);
  const sync = () => { out.textContent = format(parseFloat(input.value)); recalc(); };
  input.addEventListener('input', sync);
  sync();
});
window.addEventListener('resize', () => recalc());

// notary + land registry + broker, on top of the state's property transfer tax
const NOTARY_BROKER_PCT = 5.5;

const stateSelect = document.getElementById('state_select');
const acquisitionInput = document.getElementById('acquisition_cost_pct');

stateSelect.addEventListener('change', () => {
  const taxRate = parseFloat(stateSelect.value);
  if (Number.isNaN(taxRate)) {
    acquisitionInput.disabled = false;
    return;
  }
  acquisitionInput.value = (taxRate + NOTARY_BROKER_PCT).toFixed(1);
  acquisitionInput.disabled = true;
  acquisitionInput.dispatchEvent(new Event('input'));
});

// --- assistant bubble ---
const bubble = document.getElementById('bubble');
const panel = document.getElementById('assistantPanel');
const output = document.getElementById('assistantOutput');

bubble.addEventListener('click', () => panel.classList.toggle('hidden'));
document.getElementById('closeAssistant').addEventListener('click', () => panel.classList.add('hidden'));

async function askAssistant(path, button) {
  const original = button.textContent;
  button.disabled = true;
  button.textContent = 'Thinking…';
  output.textContent = '';
  try {
    const res = await fetch(`${API_BASE}/assistant/${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(window.currentCase),
    });
    const data = await res.json();
    output.textContent = res.ok ? data.text : `Error: ${data.error || res.statusText}`;
  } catch (e) {
    output.textContent = `Error: ${e.message}`;
  } finally {
    button.disabled = false;
    button.textContent = original;
  }
}

document.getElementById('btnInterpret').addEventListener('click', (e) => askAssistant('interpret', e.target));
document.getElementById('btnDueDiligence').addEventListener('click', (e) => askAssistant('due-diligence', e.target));
