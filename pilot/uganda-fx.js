{
const control = id => document.getElementById('uganda-fx-' + id);
const form = control('form');
let quote = null;
let result = null;
let request = 0;
const fields = {
  manual: ['currency', 'amount', 'rate'],
  latest: ['currency', 'amount'],
  historical: ['currency', 'amount', 'date'],
  stress: ['portfolio_return', 'benchmark_return', 'fx_change', 'liability', 'rate'],
  historical_returns: ['portfolio_return', 'benchmark_return', 'start_date', 'end_date'],
};

function clearCurrencyResult() {
  request++;
  result = null;
  control('result').replaceChildren();
  control('status').textContent = '';
  control('download').disabled = true;
  control('submit').disabled = control('mode').value === 'latest' && !quote;
}

function updateCurrencyMode() {
  const mode = control('mode').value;
  for (const group of form.querySelectorAll('[data-fx-modes]')) {
    const visible = group.dataset.fxModes.split(' ').includes(mode);
    group.hidden = !visible;
    group.querySelector('input, select').disabled = !visible;
  }
  clearCurrencyResult();
}

async function refreshCurrencyQuote() {
  control('refresh').disabled = true;
  quote = null;
  if (control('mode').value === 'latest') clearCurrencyResult();
  try {
    const response = await fetch('/api/uganda-fx', {signal: AbortSignal.timeout(10000)});
    if (!response.ok) throw Error();
    const status = await response.json();
    if (status.status === 'CURRENT') quote = status.quote;
    control('source').textContent = status.quote
      ? `${status.quote.source} · ${status.quote.rate} UGX per USD · observed ${status.quote.observed_at} · ${quote ? 'indicative rate' : 'stale rate, conversion disabled'}`
      : 'Approved indicative rates are unavailable. You can enter an illustrative rate.';
  } catch (_) {
    control('source').textContent = 'Approved rate refresh failed. You can enter an illustrative rate.';
  } finally {
    control('refresh').disabled = false;
    if (control('mode').value === 'latest') control('submit').disabled = !quote;
  }
}

function currencyFact(label, value) {
  const block = document.createElement('div');
  const term = document.createElement('dt');
  const definition = document.createElement('dd');
  term.textContent = label;
  definition.textContent = value;
  block.append(term, definition);
  control('result').append(block);
}

function showCurrencyQuote(label, item) {
  currencyFact(label, `${item.rate} UGX per USD · ${item.source} · ${item.observed_at || 'entered assumption'}`);
}

function renderCurrencyResult(data) {
  if (data.estimated_amount !== undefined) {
    currencyFact('Original amount', `${data.original_currency} ${data.original_amount}`);
    currencyFact('Estimated equivalent before fees', `${data.estimated_currency} ${data.estimated_amount}`);
    showCurrencyQuote('Rate used', data.quote);
  } else {
    currencyFact('USD portfolio return entered', data.portfolio_usd_return_pct + '%');
    currencyFact('USD benchmark return entered', data.benchmark_usd_return_pct + '%');
    currencyFact('Portfolio return in UGX', data.portfolio_ugx_return_pct + '%');
    currencyFact('Benchmark return in UGX', data.benchmark_ugx_return_pct + '%');
    currencyFact('Change in UGX per USD', data.fx_change_pct + '%');
    if (data.liability_ugx !== undefined) {
      currencyFact('Liability payable', 'UGX ' + data.liability_ugx);
      currencyFact('USD needed at opening rate', 'USD ' + data.liability_usd_at_start);
      currencyFact('USD needed under stress', 'USD ' + data.liability_usd_under_stress);
      currencyFact('Assumed exchange rates', data.opening_rate + ' → ' + data.ending_rate + ' UGX per USD');
    } else {
      showCurrencyQuote('Opening observation', data.opening_quote);
      showCurrencyQuote('Ending observation', data.ending_quote);
    }
  }
  control('status').textContent = 'Research illustration · excludes currency conversion fees';
  control('download').disabled = false;
}

form.addEventListener('input', event => {
  if (event.target === control('mode')) updateCurrencyMode();
  else clearCurrencyResult();
});
form.addEventListener('submit', async event => {
  event.preventDefault();
  clearCurrencyResult();
  const mode = control('mode').value;
  if (mode === 'latest' && !quote) return;
  const current = request;
  const body = {mode};
  for (const key of fields[mode]) body[key] = control(key.replaceAll('_', '-')).value.trim();
  if (mode === 'latest') body.quote_id = quote.quote_id;
  control('submit').disabled = true;
  control('status').textContent = 'Calculating…';
  try {
    const response = await fetch('/api/uganda-fx', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body),
      signal: AbortSignal.timeout(10000),
    });
    const data = await response.json();
    if (current !== request) return;
    if (!response.ok) {
      control('status').textContent = data.error || 'Currency calculation unavailable.';
      return;
    }
    result = data;
    renderCurrencyResult(data);
  } catch (_) {
    if (current === request) control('status').textContent = 'Currency calculation unavailable.';
  } finally {
    if (current === request) control('submit').disabled = mode === 'latest' && !quote;
  }
});
control('download').addEventListener('click', () => {
  if (!result) return;
  const url = URL.createObjectURL(new Blob([JSON.stringify(result, null, 2)], {type: 'application/json'}));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'regime-uganda-currency-report.json';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
control('refresh').addEventListener('click', refreshCurrencyQuote);
control('panel').addEventListener('toggle', () => {
  if (control('panel').open && !control('refresh').disabled) refreshCurrencyQuote();
});
updateCurrencyMode();
if (control('panel').open) refreshCurrencyQuote();
}
