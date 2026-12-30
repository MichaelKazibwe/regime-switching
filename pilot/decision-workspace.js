{
const $ = id => document.getElementById(id);
function text(id, value) { $(id).textContent = value; }
function el(tag, value, className) {
  const node = document.createElement(tag);
  if (value !== undefined) node.textContent = value;
  if (className) node.className = className;
  return node;
}
function human(value) {
  return String(value ?? 'Unavailable').toLowerCase().replaceAll('_', ' ').replace(/\b\w/g, c => c.toUpperCase());
}
let reportingData = null;
let reportingBusy = false;
function renderReporting() {
  const data = reportingData;
  if (!data) return;
  const audience = $('reporting-audience').value;
  $('reporting-calendar').replaceChildren(...data.reports[audience].map(([period, detail]) =>
    el('li', `${period} · ${detail}`)));
  text('reporting-limitation', data.limitations[audience]);
  $('reporting-research').hidden = audience === 'shareholder';
  if (audience === 'shareholder') return;
  const model = data.models[$('reporting-model').value];
  const facts = $('reporting-metrics');
  facts.replaceChildren();
  const fact = (name, value) => {
    const row = el('div');
    row.append(el('dt', name), el('dd', value));
    if (/return|drawdown/i.test(name) && Number.isFinite(parseFloat(value))) {
      const n = parseFloat(value);
      if (n) row.lastChild.className = n < 0 ? 'negative' : 'positive';
    }
    facts.append(row);
  };
  const percent = value => Number.isFinite(value) ? `${(value * 100).toFixed(2)}%` : 'Unavailable';
  if (model) {
    if(!model.reference_session&&[model.day_return,model.since_reference_return,model.drawdown,model.marked_cash].every(v=>v==null)){
      fact('Reference close','Awaiting verified close');
      fact('Next step','Returns and cash marks begin after eligible prices are verified.');
    }else{
    fact('One-session return', percent(model.day_return));
    fact('Return since reference close', percent(model.since_reference_return));
    fact('Drawdown since reference close', percent(model.drawdown));
    fact('Marked cash', percent(model.marked_cash));
    }
    if (audience === 'firm') {
      for (const [name, weight] of Object.entries(model.initial_exposures)) {
        fact(`Target ${human(name)}`, percent(weight));
      }
    }
    if(model.reference_session||[model.day_return,model.since_reference_return,model.drawdown,model.marked_cash].some(v=>v!=null))fact('Reference close', model.reference_session || 'Awaiting verified close');
  }
  const limit = $('reporting-limit').valueAsNumber;
  let alert = '';
  if (Number.isFinite(limit) && $('reporting-limit').validity.valid) {
    if (data.exceptions.length || !Number.isFinite(model?.drawdown)) {
      alert = 'Current threshold check unavailable.';
    } else {
      alert = model.drawdown <= -limit / 100
        ? 'Model drawdown has reached the threshold entered for this view.'
        : 'Model drawdown is within the threshold entered for this view.';
    }
  }
  text('reporting-alert', alert);
}

async function loadReporting() {
  if (reportingBusy) return;
  reportingBusy = true;
  try {
    const response = await fetch('/api/reporting', {signal: AbortSignal.timeout(15000)});
    if (!response.ok) throw Error('Reporting unavailable');
    const data = await response.json();
    const select = $('reporting-model'), previous = select.value;
    select.replaceChildren(...Object.entries(data.models).map(([key, model]) => {
      const option = el('option', model.label);
      option.value = key;
      return option;
    }));
    select.value = Object.hasOwn(data.models, previous) ? previous : Object.keys(data.models)[0] || '';
    select.disabled = !select.options.length;
    reportingData = data;
    text('reporting-status', data.exceptions.length ? data.exceptions.join(' ')
      : data.evidence_kind === 'SYNTHETIC_QA' ? 'Synthetic test evidence' : 'Verified market inputs · research model portfolios');
    const utc=value=>value&&Number.isFinite(Date.parse(value))?new Date(value).toISOString().slice(0,16).replace('T',' ')+' UTC':value||'unavailable';
    text('reporting-dates', `Market close ${data.market_close?utc(data.market_close):data.market_session} · Collected ${utc(data.collection_time)} · Latest published allocation ${data.weekly?.allocation_session || 'unavailable'} · Client review required`);
    renderReporting();
  } catch (_) {
    if (reportingData) {
      reportingData = {...reportingData, exceptions: ['Reporting refresh failed.']};
      renderReporting();
    }
    text('reporting-status', reportingData ? 'Refresh failed. Showing the previous reporting snapshot.' : 'Verified reporting is temporarily unavailable.');
  } finally {
    reportingBusy = false;
  }
}
for (const id of ['reporting-audience', 'reporting-model', 'reporting-limit']) {
  $(id).addEventListener('input', renderReporting);
}
document.addEventListener('regime:view-changed', event => {
  if (event.detail.name === 'decision-home') loadReporting();
});
setInterval(() => {
  if (!document.hidden && location.hash === '#decision-home') loadReporting();
}, 60000);
if (location.hash === '#decision-home') loadReporting();
// Current proposal views consume a single server-owned context. Legacy research
// views retain their separately labelled historical identities.
const decisionWorkspace=(()=>{
  let payload=null,selected='aggregate',fetchedAt=0,pending=false,error=null;
  const pct=(v,n=1)=>Number.isFinite(v)?`${(v*100).toFixed(n)}%`:'Unavailable';
  const active=()=>payload?.portfolios[selected]||null;
  const palette={cash:'var(--cash)',equity:'var(--accent)',government:'var(--teal)',credit:'var(--warning)',real_assets:'var(--critical)',alternative:'var(--info)'};
  function metric(parent,label,value,note){const node=el('div',undefined,'decision-metric');node.append(el('span',label),el('strong',value));if(note)node.append(el('small',note));parent.append(node);}
  function bindContext(){
    const p=active();if(!p)return;const c=p.context;
    const dates=`Research proposal · ${c.currency} · Prices ${c.price_as_of} · Market context ${c.context_as_of} · Prepared ${c.generated_at.slice(0,10)}`;
    text('decision-title',p.title);text('decision-dates',dates);text('decision-analysis-title',p.title);text('decision-analysis-dates',dates);
    for(const node of document.querySelectorAll('.decision-view'))node.dataset.contextId=c.context_id;
    const metrics=$('decision-metrics');metrics.replaceChildren();
    metric(metrics,'Invested assets',String(p.asset_count),'Holding count follows the data');
    metric(metrics,'Uninvested cash',pct(p.cash),'Treasury funds remain invested assets');
    metric(metrics,'Estimated annual price swings',pct(p.estimated_volatility,2),'Model estimate, not a loss boundary');
    renderBrief(p);drawAllocation(p);renderChanges(p);renderAnalysis(p);
    if($('capital-dna').open)renderDNA(p);
    const evidence=$('decision-evidence');evidence.replaceChildren();
    function evidenceField(label,value){
      if(!/^[a-f0-9]{64}$/i.test(value)){
        const line=el('p');line.append(el('strong',label+' · '),document.createTextNode(value));return line;
      }
      const details=el('details'),copy=el('button','Copy identifier','button quiet');
      copy.type='button';
      copy.onclick=async()=>{
        try{await navigator.clipboard.writeText(value);copy.textContent='Copied';}
        catch{copy.textContent='Select the identifier to copy manually';}
      };
      details.append(el('summary',label+' · '+value.slice(0,12)+'…'),el('code',value),copy);
      return details;
    }
    for(const [label,value] of [['Portfolio type',c.kind],['Price cutoff',c.price_as_of],['Market context',c.context_as_of],['Currency',c.currency],['Review state',c.approval_state],['Version',c.revision],['Context identity',c.context_id]]){evidence.append(evidenceField(label,value));}
    for(const [label,value] of [['Model validation',payload.catalogue.model.independent_validation],['Responsible owner',payload.catalogue.model.owner],['Data rights',payload.catalogue.datasets.rights_qualification],['Independent securities reconciliation',payload.catalogue.datasets.independent_securities_reconciliation]]){const line=el('p');line.append(el('strong',label+': '),document.createTextNode(human(value)));evidence.append(line);}
    evidence.append(el('p',`Prepared ${c.generated_at} · Model identity ${c.model_id}`),
      el('p',`Review revision ${p.review_revision}`),el('p',p.methodology));
    const sources = el('ul');
    for (const [name,hash] of Object.entries(payload.catalogue.model.source_hashes || {})) {
      sources.append(el('li',name + ' · ' + hash));
    }
    evidence.append(sources);
    for(const limitation of p.limitations)evidence.append(el('p',limitation,'small muted'));
  }
  // Preserve the published weights and signed variance shares. Never reconstruct
  // a previous portfolio from a thresholded list of changes.
  function renderDNA(p){
    const peer=$('dna-peer'),basis=$('dna-basis').value,root=$('dna-result');
    root.replaceChildren();
    const previous=peer.value;
    peer.replaceChildren(new Option('No comparison',''));
    const matches=Object.entries(payload.portfolios).filter(([key,item])=>
      key!==selected && ['currency','revision','price_as_of','metric_basis','cost_basis'].every(field=>
        item.context[field] && item.context[field]===p.context[field]));
    for(const [key,item] of matches)peer.add(new Option(item.title,key));
    if(matches.some(([key])=>key===previous))peer.value=previous;
    const other=matches.find(([key])=>key===peer.value)?.[1];
    peer.disabled=basis==='changes';
    const note=message=>root.append(el('p',message,'small muted'));
    note(p.title+' · '+p.context.price_as_of+' · '+p.context.currency+' research targets · no account positions');
    if(basis==='changes'){
      const diff=p.comparison;
      if(diff.status==='UNCHANGED_ALLOCATION'){note('No material target changes from '+diff.previous_price_as_of+'.');return;}
      if(diff.status!=='ALLOCATION_CHANGED'){note('No comparable prior publication.');return;}
      note('From '+diff.previous_price_as_of+' · changes of at least 0.0001 percentage points. These are targets, not trades.');
      for(const row of diff.changes){
        const line=el('div',undefined,'decision-change-row');
        line.append(el('strong',row.symbol),el('span',pct(row.previous_weight,4)+' → '+pct(row.proposed_weight,4)),
          el('span',(row.delta>0?'+':'')+(100*row.delta).toFixed(4)+' pp'));
        root.append(line);
      }
      return;
    }
    const field=basis==='risk'?'risk_share':'weight';
    function collect(item){
      const values=new Map(),symbols=new Set();
      let total=0;
      if(basis==='risk'&&!(Number.isFinite(item.estimated_volatility)&&item.estimated_volatility>0))return null;
      for(const row of item.allocations){
        const key=basis==='groups'?row.bucket:row.symbol;
        if(!key||!row.symbol||symbols.has(row.symbol)||!Number.isFinite(row[field])||
           (field==='weight'&&row.weight<0))return null;
        symbols.add(row.symbol);
        values.set(key,(values.get(key)??0)+row[field]);
        total+=row[field];
      }
      return Math.abs(total-1)<=1e-7?values:null;
    }
    const left=collect(p),right=other?collect(other):null;
    if(!left||(other&&!right)){note('Comparison unavailable. Check completeness, weight totals and nonzero variance for risk shares.');return;}
    note(basis==='risk'?'Signed shares of model variance. Negative values offset risk. Both sides use the same scale around zero.':
      'Each bar shows a share of total proposed capital. Residual cash is counted once. Treasury funds remain investments.');
    const keys=Array.from(new Set([...left.keys(),...(right?.keys()??[])]));
    const scale=basis==='risk'?Math.max(1,...Array.from(left.values(),Math.abs),...Array.from(right?.values()??[],Math.abs)):1;
    const table=el('table'),head=el('thead'),body=el('tbody'),titles=el('tr');
    for(const label of [basis==='groups'?'Asset class':'Holding',p.title,...(other?[other.title,'Difference (first − second)']:[])]){
      const cell=el('th',label);cell.scope='col';titles.append(cell);
    }
    head.append(titles);
    table.append(el('caption',basis==='risk'?'Signed variance contribution':'Proposed allocation'),head,body);
    function cell(value){
      const td=el('td'),track=el('div',undefined,'dna-track'),bar=el('span');
      td.dataset.value=String(value);
      track.setAttribute('aria-hidden','true');
      const width=Math.abs(value)/scale*(basis==='risk'?50:100);
      bar.style.width=width+'%';
      if(basis==='risk'){
        track.classList.add('signed');
        bar.style.left=(value<0?50-width:50)+'%';
        if(value<0)bar.classList.add('offset');
      }
      track.append(bar);
      td.append(el('span',pct(value,2)),track);return td;
    }
    for(const key of keys.sort((a,b)=>Math.abs(left.get(b)??0)-Math.abs(left.get(a)??0))){
      const a=left.get(key)??0,b=right?.get(key)??0;
      const row=el('tr'),label=el('th',basis==='groups'?human(key):key);
      label.scope='row';row.dataset.exposure=key;
      row.append(label,cell(a));
      if(other)row.append(cell(b),el('td',(a>b?'+':'')+((a-b)*100).toFixed(2)+' pp'));
      body.append(row);
    }
    const wrap=el('div',undefined,'table-scroll');
    wrap.tabIndex=0;wrap.setAttribute('role','region');wrap.setAttribute('aria-label','Capital DNA comparison');
    wrap.append(table);root.append(wrap);
    note('Instrument categories do not establish underlying issuer, economic currency or sector exposure. Figures are rounded only for display.');
  }
  for(const id of ['dna-basis','dna-peer'])$(id).addEventListener('change',()=>{if(active())renderDNA(active());});
  $('capital-dna').addEventListener('toggle',()=>{if($('capital-dna').open&&active())renderDNA(active());});
  function drawAllocation(p){
    const svg=$('decision-allocation-chart'),legend=$('decision-allocation-legend');svg.replaceChildren();legend.replaceChildren();
    const ns='http://www.w3.org/2000/svg',circumference=2*Math.PI*72;let offset=0;
    const title=document.createElementNS(ns,'title');title.textContent='Proposed capital allocation; no executed account holdings';svg.append(title);
    for(const [group,weight] of Object.entries(p.group_weights)){
      if(weight<=0)continue;const circle=document.createElementNS(ns,'circle');
      for(const [name,value] of Object.entries({cx:110,cy:110,r:72,fill:'none',stroke:palette[group]||'#7b879e','stroke-width':28,'stroke-dasharray':`${weight*circumference} ${circumference}`,'stroke-dashoffset':-offset*circumference,transform:'rotate(-90 110 110)'}))circle.setAttribute(name,String(value));
      svg.append(circle);offset+=weight;
      const row=el('div',undefined,'decision-legend-row'),swatch=el('span',undefined,'decision-swatch');swatch.style.background=palette[group]||'#7b879e';swatch.setAttribute('aria-hidden','true');row.append(swatch,el('span',({cash:'Uninvested cash',equity:'Shares',government:'Government bonds',credit:'Corporate credit',real_assets:'Real assets',alternative:'Alternative strategies'})[group]||human(group)),el('strong',pct(weight)));legend.append(row);
    }
    const label=document.createElementNS(ns,'text');label.setAttribute('x','110');label.setAttribute('y','106');label.setAttribute('text-anchor','middle');label.setAttribute('class','decision-donut-title');label.textContent=String(p.asset_count);svg.append(label);
    const sub=document.createElementNS(ns,'text');sub.setAttribute('x','110');sub.setAttribute('y','130');sub.setAttribute('text-anchor','middle');sub.textContent='invested assets';svg.append(sub);
  }
  function decisionFor(proposal) {
    const id = proposal.context.revision + ':' + proposal.horizon;
    return payload.review_history.find(row =>
      row.recommendation_id === id && row.recommendation_revision === proposal.review_revision);
  }

  function reportLink(context, reportStatus) {
    const report = el('a','Weekly PDF','button quiet');
    report.href = '/api/weekly/pdf/' + encodeURIComponent(context.revision);
    report.download = 'weekly-research-' + context.revision.slice(0,12) + '.pdf';
    report.setAttribute('aria-label', `Download weekly research report for revision ${context.revision.slice(0,12)}`);
    report.addEventListener('click', async event => {
      event.preventDefault();
      reportStatus.textContent = 'Preparing the verified report…';
      try {
        const response = await fetch(report.href, {signal: AbortSignal.timeout(15000)});
        if (!response.ok) throw Error(response.status === 409
          ? 'The weekly publication changed. Refresh the queue before downloading.'
          : 'The report is unavailable. Try again shortly.');
        const url = URL.createObjectURL(await response.blob());
        const downloadLink = el('a');
        downloadLink.href = url;
        downloadLink.download = report.download;
        downloadLink.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        reportStatus.textContent = 'Verified weekly report downloaded.';
      } catch (issue) {
        reportStatus.textContent = issue.message;
      }
    });
    return report;
  }

  function renderSavedDecisions(rows){
    const list=$('decision-saved-reviews');
    list.replaceChildren();
    const seen=new Set();
    for(const row of rows){
      const key=row.recommendation_id;
      if(seen.has(key))continue;
      seen.add(key);
      const label=key.startsWith('resilience:')?'Resilience candidate':human(key.split(':').at(-1))+' portfolio';
      const entry=el('li');
      entry.append(el('strong',label+' · '+human(row.decision)),
        el('p',row.rationale),
        el('p',`Saved ${new Date(row.recorded_at).toLocaleString()} · review ${row.review_id.slice(0,12)}`,'small muted'));
      list.append(entry);
    }
    text('decision-saved-status',seen.size?'Latest saved decision per reviewed portfolio revision.':'No saved portfolio decisions.');
  }

  function renderQueue() {
    const items = $('decision-queue-items');
    const filter = $('decision-queue-filter');
    const canReview = payload?.role === 'tester';
    filter.hidden = !canReview;
    filter.parentElement.hidden = !canReview;
    items.replaceChildren();
    if (!payload) {
      text('decision-queue-status', error ? 'Verified proposals are unavailable. Refresh to retry.' : 'Loading verified proposals…');
      return;
    }
    renderSavedDecisions(payload.review_history);
    const proposals = Object.values(payload.portfolios);
    const pending = proposals.filter(proposal => !decisionFor(proposal)).length;
    const prefix = error || payload.update_error ? 'Update failed · showing the last verified queue. ' : payload.stale ? 'Publication behind · ' : '';
    text('decision-queue-status', prefix + (canReview
      ? `${pending} of ${proposals.length} proposals awaiting your research decision.`
      : `${proposals.length} proposals available for read-only inspection. Research testers can record decisions.`));
    const status = filter.value;
    for (const proposal of proposals) {
      const review = decisionFor(proposal);
      if (canReview && ((status === 'pending' && review) || (status === 'reviewed' && !review))) continue;
      const {context,comparison} = proposal;
      const card = el('article',undefined,'decision-queue-card');
      const heading = el('h3',proposal.title);
      const decision = review ? `Your decision: ${human(review.decision)} · ${review.recorded_at.slice(0,10)}`
        : canReview ? 'Awaiting your review' : 'Read-only access';
      const changed = comparison.status === 'ALLOCATION_CHANGED'
        ? `${comparison.changes.length} target weight changes since ${comparison.previous_price_as_of}.`
        : comparison.status === 'UNCHANGED_ALLOCATION'
          ? (comparison.risk_estimate_changed ? 'Target weights unchanged. Risk estimates changed.' : 'Target weights unchanged.')
          : comparison.status === 'PRIOR_EVIDENCE_UNAVAILABLE' ? 'Prior comparison evidence unavailable.' : 'No comparable prior proposal.';
      const actions = el('div',undefined,'decision-queue-actions');
      const inspect = el('button', 'View proposal', 'button quiet');
      inspect.addEventListener('click', () => {
        selected = proposal.horizon;
        $('decision-portfolio').value = selected;
        bindContext();
        const title = $('decision-title');
        title.tabIndex = -1;
        title.focus();
      });
      const reportStatus = el('p',undefined,'small muted');
      reportStatus.setAttribute('role','status');
      const report = reportLink(context, reportStatus);
      actions.append(inspect, report);
      if (proposal.policy_comparison) {
        const compare = el('button', 'Compare with policy', 'button quiet');
        compare.addEventListener('click', async () => {
          selected = proposal.horizon;
          $('decision-portfolio').value = selected;
          bindContext();
          await pilotView('proposal-analysis');
          const title = $('policy-comparison-title');
          title.tabIndex = -1;
          title.focus();
        });
        actions.append(compare);
      }
      if (canReview && !payload.retained && !error) {
        const action = el('button', review ? 'Update review' : 'Review proposal','button');
        action.addEventListener('click', () => pilotReview(proposal.horizon, context.revision));
        actions.append(action);
      }
      card.append(heading, el('strong',decision), el('p',changed),
        el('p',`Prices ${context.price_as_of} · Market context ${context.context_as_of} · Research prepared ${context.generated_at.slice(0,10)} · Revision ${context.revision.slice(0,12)}`,'small muted'),
        actions,reportStatus);
      items.append(card);
    }
    if (!items.childElementCount) items.append(el('p','No proposals match this status.'));
  }

  const objectives = {
    short: 'Preserve capital for near-term needs.',
    medium: 'Balance downside, liquidity and return over about one year.',
    long: 'Seek growth over multiple years within the model’s risk constraints.',
    aggregate: 'Combine the investment horizons and reserve within one research allocation.',
  };
  const usd = new Intl.NumberFormat(undefined,{style:'currency',currency:'USD',maximumFractionDigits:0});
  const worstShock = p => Object.entries(p.shocks).filter(([,value]) => Number.isFinite(value))
    .sort((a,b) => a[1]-b[1])[0];
  const largestChanges = p => [...p.comparison.changes]
    .sort((a,b) => Math.abs(b.delta)-Math.abs(a.delta)).slice(0,3);

  function renderBrief(p) {
    $('decision-brief').hidden = false;
    $('executive').hidden = false;
    const strip = $('proposal-strip');
    strip.replaceChildren();
    for (const [label,value] of [['Invested assets',String(p.asset_count)],['Cash target',pct(p.cash,2)],
        ['Est. annual volatility',pct(p.estimated_volatility,2)],['Replay drawdown',pct(p.replay.max_drawdown,2)]]) {
      const tile = el('div');
      tile.append(el('span',label),el('strong',value));
      strip.append(tile);
    }
    const stress = $('home-stress');
    stress.replaceChildren();
    for (const [name,value] of Object.entries(p.shocks)) {
      const row = el('div',undefined,'decision-change-row');
      row.append(el('span',name),el('strong',pct(value,2),value<0?'negative':value>0?'positive':''));
      stress.append(row);
    }
    const review = decisionFor(p);
    const canReview = payload.role === 'tester' && !payload.retained && !error;
    const action = $('decision-review');
    action.hidden = !canReview;
    action.textContent = review ? 'Update your review' : 'Review this proposal';
    const pdf = $('decision-brief-pdf');
    if (pdf.dataset.revision !== p.context.revision) {
      text('decision-brief-pdf-status','');
      pdf.replaceChildren(reportLink(p.context,$('decision-brief-pdf-status')));
      pdf.dataset.revision = p.context.revision;
    }
    const changes = largestChanges(p);
    const moved = changes.map(row => {
      const points = (row.delta*100).toFixed(2);
      return row.symbol + ' ' + (row.delta>=0?'+':'') + points + ' pp';
    });
    const diff = p.comparison;
    const changed = moved.length ? moved.join(' · ') + ' since ' + diff.previous_price_as_of
      : diff.status === 'UNCHANGED_ALLOCATION'
        ? 'Target weights unchanged.' + (diff.risk_estimate_changed ? ' Risk estimates changed.' : '')
        : 'Comparable prior target weights unavailable.';
    const allocation = changes.map(row => p.allocations.find(item => item.symbol===row.symbol && item.weight>0 && item.justification))
      .find(Boolean);
    const shock = worstShock(p);
    const benchmark = p.policy_comparison?.policy_weights;
    const brief = $('decision-brief-facts');
    brief.replaceChildren();
    for (const [label,value] of [
      ['Mandate',objectives[p.horizon] + ' Research policy. Client mandate unavailable.'],
      ['Benchmark',benchmark
        ? Object.entries(benchmark).map(([symbol,weight]) => pct(weight,0) + ' ' + symbol).join(' / ') + ' · Illustrative policy reference.'
        : 'Horizon-specific policy benchmark unavailable.'],
      ['Largest target changes',changed],
      ['Allocation rationale',allocation ? allocation.symbol + ' · ' + allocation.justification
        : 'See instrument-level reasons below. The model evidence does not establish a cause for each change.'],
      ['Most adverse declared stress',shock ? shock[0] + ' · ' + pct(shock[1],2) + ' hypothetical portfolio return.' : 'Declared stress unavailable.'],
      ['Research decision',review ? human(review.decision) + ' recorded ' + review.recorded_at.slice(0,10) + '.'
        : canReview ? 'Record a research decision for this revision.' : 'Read-only access. A research tester can record a decision.'],
    ]) {
      const fact = el('div');
      fact.append(el('dt',label),el('dd',value));
      brief.append(fact);
    }
    const attribution = $('decision-attribution');
    attribution.replaceChildren(el('p','Signed contributions to estimated variance show which holdings add or offset model risk. Return and factor attribution are unavailable.'));
    for (const row of p.allocations.filter(row => row.weight>0).sort((a,b) => Math.abs(b.risk_share)-Math.abs(a.risk_share))) {
      const item = el('p');
      item.append(el('strong',row.symbol + ' · ' + pct(row.weight,2) + ' weight · ' + pct(row.risk_share,2) + ' variance share'),
        document.createElement('br'),document.createTextNode(row.justification || 'Verified allocation rationale unavailable.'));
      attribution.append(item);
    }
    renderPerspective(p);
  }

  function renderPerspective(p) {
    if (!p) return;
    const audience = $('decision-audience');
    const coverage = p.exposure_evidence.covered_risky_fraction;
    const coverageText = Number.isFinite(coverage) ? pct(coverage) + ' of risky capital has verified underlying holdings.'
      : 'Verified underlying holdings coverage unavailable.';
    const floor = p.mandate.cash_floor;
    const ceiling = p.mandate.equity_ceiling;
    const equity = p.group_weights.equity ?? 0;
    const lines = {
      analyst: [
        'Historical replay · ' + pct(p.replay.total_return,2) + ' cumulative return and ' + pct(p.replay.max_drawdown,2) + ' maximum weekly-close drawdown.',
        p.policy_comparison?.replay ? p.policy_comparison.replay.weeks + ' matched weeks available in proposal analysis.' : 'Matched policy replay unavailable for this portfolio.',
      ],
      firm: [
        'Uninvested cash ' + pct(p.cash) + ' · Model floor ' + pct(floor) + ' · Equity ' + pct(equity) + ' · Model ceiling ' + pct(ceiling) + '.',
        (Number.isFinite(floor) && p.cash < floor-1e-8 || Number.isFinite(ceiling) && equity > ceiling+1e-8)
          ? 'Model cash or equity limit breached.' : 'See available model limits above. Approved client risk limits and implementation sign-off are unavailable.',
      ],
      government: [
        'Uninvested USD cash ' + pct(p.cash) + '. Funding adequacy requires a spending schedule and liabilities by currency.',
        'Open Sources, assumptions and revision for oversight evidence and the recorded ownership status.',
      ],
      investor: [
        objectives[p.horizon] + ' Actual account costs and taxes are unavailable.',
        'The dollar illustration applies a declared scenario to your example amount. It excludes trading costs and taxes.',
      ],
    };
    text('decision-perspective-title',audience.selectedOptions[0].textContent);
    $('decision-perspective').replaceChildren(...[...lines[audience.value],coverageText].map(line => el('p',line)));
    for (const [view,id] of Object.entries({
      analyst:'audience-analyst',firm:'audience-firm',government:'audience-government',investor:'decision-capital-field',
    })) $(id).hidden = audience.value !== view;
    $('audience-input-note').hidden = audience.value === 'analyst';
    const scenario = $('investor-scenario');
    const selectedScenario = scenario.value;
    const names = Object.keys(p.shocks).filter(name=>Number.isFinite(p.shocks[name]));
    scenario.replaceChildren(new Option('Most adverse declared scenario',''),
      ...names.map(name=>new Option(name,name)));
    scenario.value = names.includes(selectedScenario) ? selectedScenario : '';
    renderAudienceTools(p);
  }

  function enteredNumber(id) {
    const input = $(id);
    const valid = input.validity.valid;
    input.setAttribute('aria-invalid',String(!valid));
    return valid && Number.isFinite(input.valueAsNumber) ? input.valueAsNumber : null;
  }

  function renderAudienceTools(p) {
    if (!p) return;
    if (!$('audience-analyst').hidden) {
      const pair = p.policy_comparison?.replay;
      const output = $('audience-replay');
      if (!pair) {
        output.replaceChildren(el('p','Comparable benchmark data are required for an excess-return assessment.'));
        return;
      }
      const table = el('table');
      table.append(el('caption','Matched historical replay · ' + pair.weeks + ' weeks'));
      const head = table.createTHead().insertRow();
      for (const label of ['Measure','Proposal','Policy','Difference (pp)']) {
        const cell = el('th',label);
        cell.scope = 'col';
        head.append(cell);
      }
      const body = table.createTBody();
      for (const [label,key] of [['Cumulative return','total_return'],['Maximum drawdown','max_drawdown'],['Annualized volatility','annualized_volatility']]) {
        const row = body.insertRow();
        const title = el('th',label);
        title.scope = 'row';
        const proposal = pair.proposal[key], policy = pair.policy[key];
        row.append(title,el('td',pct(proposal,2)),el('td',pct(policy,2)),el('td',((proposal-policy)*100).toFixed(2)));
      }
      const scroll = el('div',undefined,'table-scroll');
      scroll.setAttribute('role','region');
      scroll.setAttribute('aria-label','Matched replay comparison');
      scroll.tabIndex = 0;
      scroll.append(table);
      output.replaceChildren(scroll);
    }
    if (!$('audience-firm').hidden) {
      const output = $('audience-firm-results');
      output.replaceChildren();
      for (const [label,id,actual,direction] of [
        ['Cash minimum','firm-cash-floor',p.cash,1],
        ['Equity maximum','firm-equity-cap',p.group_weights.equity ?? 0,-1],
      ]) {
        const limit = enteredNumber(id);
        const cushion = limit === null ? null : direction*(actual*100-limit);
        const result = cushion === null ? 'Enter a limit between 0 and 100%.'
          : (cushion < -1e-8 ? 'Exception' : 'Within entered limit') + ' · ' + pct(actual,2) + ' proposed vs ' + limit + '% entered.';
        output.append(el('li',label + ' · ' + result));
      }
    }
    if (!$('audience-government').hidden) {
      const capital = enteredNumber('public-portfolio-value');
      const payments = enteredNumber('public-obligations');
      const windowLabel = $('public-window').selectedOptions[0].textContent;
      const available = capital*p.cash;
      const difference = available-payments;
      text('audience-public-result',capital === null || payments === null
        ? 'Enter a portfolio value from USD 1 to 1 billion and payments from USD 0 to 1 billion in whole dollars.'
        : windowLabel + ' · Uninvested cash ' + usd.format(available) + ' · Payments ' + usd.format(payments) + ' · '
          + (difference < 0 ? 'Cash shortfall ' : 'Cash remaining ') + usd.format(Math.abs(difference)) + '.');
    }
    renderDollarStress(p);
  }

  function renderDollarStress(p) {
    if (!p || $('decision-capital-field').hidden) return;
    const capital = enteredNumber('decision-capital');
    const valid = capital !== null;
    const name = $('investor-scenario').value;
    const shock = name ? [name,p.shocks[name]] : worstShock(p);
    const cost = p.policy_comparison?.cost_cases.find(row => row.cost_bps===15)?.entry_cost;
    const friction = Number.isFinite(cost) && valid
      ? ' Illustrative cost to switch from the policy reference at 15 bps turnover cost: ' + usd.format(capital*cost) + '.'
      : '';
    text('decision-dollar-stress',!valid ? 'Enter a whole USD amount from 1 to 1,000,000,000.'
      : shock ? 'Illustrative change ' + usd.format(capital*shock[1]) + ' under ' + shock[0] + '.' + friction
        : 'Dollar stress unavailable.' + friction);
    const cashNeed = enteredNumber('investor-cash-need');
    const budget = enteredNumber('investor-loss-budget');
    const cashGap = cashNeed-capital*p.cash;
    const loss = shock ? Math.max(0,-capital*shock[1]) : null;
    const results = $('audience-investor-results');
    results.replaceChildren(
      el('li',!valid || cashNeed === null ? 'Enter the illustration amount and cash needed to check the reserve.'
        : 'Cash needed · ' + (cashGap > 0 ? 'Uninvested cash falls short by ' + usd.format(cashGap)
          : 'Uninvested cash covers the entered need with ' + usd.format(-cashGap) + ' remaining') + '.'),
      el('li',!valid || budget === null ? 'Enter the illustration amount and loss you can absorb to check the declared stress.'
        : loss === null ? 'Declared stress unavailable.'
          : 'Loss you can absorb · Stress loss of ' + usd.format(loss)
            + (loss > budget ? ' exceeds ' : ' is within ') + 'the entered ' + usd.format(budget) + ' budget.'),
    );
  }

  function renderChanges(p){
    const node=$('decision-changes'),diff=p.comparison;node.replaceChildren();
    text('decision-change-date',diff.previous_price_as_of?'Compared with '+diff.previous_price_as_of:'');
    if(diff.status==='UNCHANGED_ALLOCATION'){node.append(el('p','Target weights are unchanged from the previous comparable proposal.'));if(diff.risk_estimate_changed)node.append(el('p','Risk estimates changed; review the updated model evidence.','small muted'));return;}
    if(diff.status!=='ALLOCATION_CHANGED'){node.append(el('p',diff.status==='PRIOR_EVIDENCE_UNAVAILABLE'?'Prior comparison evidence is unavailable. Current weights remain visible.':'No comparable prior model version is available. A new revision alone is not a rebalance.'));return;}
    for(const row of diff.changes.slice(0,6)){const line=el('div',undefined,'decision-change-row');line.append(el('strong',row.symbol),el('span',pct(row.previous_weight,2)+' → '+pct(row.proposed_weight,2)),el('span',(row.delta>=0?'+':'')+pct(row.delta,2)));node.append(line);}
    if(diff.changes.length>6)node.append(el('p',`${diff.changes.length-6} further changes are available in the full portfolio evidence.`,'small muted'));
  }
  function renderPolicyComparison(proposal) {
    const data = proposal?.policy_comparison;
    const panel = $('policy-comparison');
    panel.hidden = !data;
    if (!data) return;
    text('policy-mandate', data.mandate.objective);
    text('policy-version', `Weekly prices ${data.price_as_of} · Proposal revision ${data.research_id.slice(0,12)}`);
    const replay = $('policy-replay');
    const changes = $('policy-differences');
    replay.replaceChildren();
    changes.replaceChildren();
    if (data.replay) {
      const pair = data.replay;
      replay.append(el('p', `${pair.weeks} matched weeks · research replay`, 'small muted'));
      for (const [label, field] of [['Cumulative return','total_return'],['Maximum drawdown','max_drawdown'],['Annualized volatility','annualized_volatility'],['Risky dollars traded per initial dollar','risky_dollars_traded_per_initial_dollar']]) {
        const format = field.startsWith('risky') ? value => `${value.toFixed(2)}×` : value => pct(value,2);
        replay.append(el('p', `${label}: proposal ${format(pair.proposal[field])} · policy ${format(pair.policy[field])}`));
      }
    } else replay.append(el('p','Comparable historical replay unavailable.'));
    for (const row of data.largest_weight_differences) {
      const line = el('div',undefined,'decision-change-row');
      line.append(el('strong',row.symbol),el('span',`${pct(row.policy,2)} → ${pct(row.proposal,2)}`),
        el('span',`${row.delta>=0?'+':''}${(row.delta*100).toFixed(2)} pp`));
      if (row.proposal_rationale) {
        const rationale = el('details');
        rationale.append(el('summary',`Read ${row.symbol} allocation rationale`),
                         el('p',row.proposal_rationale,'small muted'));
        changes.append(line,rationale);
      } else {
        changes.append(line,el('p',row.proposal === 0 ? 'This instrument has no proposed weight.' : 'Verified allocation rationale unavailable.','small muted'));
      }
    }
    if (!changes.childElementCount) changes.append(el('p','The proposal weights match the policy reference.'));
    const selectedCase = data.cost_cases.find(row => row.cost_bps===Number($('policy-cost').value));
    const principal = $('policy-capital');
    const amount = principal.valueAsNumber;
    const valid = principal.validity.valid && Number.isFinite(amount) && amount >= 1;
    principal.setAttribute('aria-invalid',String(!valid));
    const usd = new Intl.NumberFormat(undefined,{style:'currency',currency:'USD',maximumFractionDigits:0});
    const rows = $('policy-scenarios');
    rows.replaceChildren();
    if (!selectedCase) text('policy-cost-note','Stress comparison unavailable for the verified allocation.');
    else {
      text('policy-cost-note', valid ? `Illustrative entry cost ${usd.format(amount*selectedCase.entry_cost)}.` : 'Enter a whole USD amount between 1 and 1,000,000,000.');
      for (const shock of selectedCase.scenarios) {
        const tr = el('tr');
        for (const value of [shock.name,pct(shock.policy_net,2),pct(shock.proposal_net,2),
                             valid ? usd.format(amount*(shock.proposal_net-shock.policy_net)) : 'Unavailable']) tr.append(el('td',value));
        rows.append(tr);
      }
    }
    const focus = {
      analyst:'Compare the matched replay and turnover first. The strategy experiment provides a retrospective risk-controlled comparator. Factor attribution, independent validation and completed prospective results are unavailable.',
      firm:'The mandate and benchmark are illustrative. An approved risk budget, capacity and trading-cost study are still needed before an implementation review.',
      government:'A liability schedule, spending policy and currency-specific liquidity requirements are needed to judge whether this proposal fits a public mandate.',
      investor:'Use the illustration amount to express the difference in dollars. Check cash needs, loss capacity and fees separately. The shocks have no assigned probability.',
    };
    text('policy-audience-note',focus[$('policy-audience').value]);
  }

  let experiment = null;
  let experimentBusy = false;
  function renderMandate(proposal) {
    const labels = {
      short: 'Short-horizon research. Review capital preservation and the timing of withdrawals.',
      medium: 'One-year research. Review downside, turnover and available liquidity.',
      long: 'Multi-year research. Review the trade-off between growth and drawdown.',
      aggregate: 'Multi-horizon research. Review how the sleeves and cash reserve contribute to the target.',
    };
    const limits = proposal.mandate || {};
    const floor = Number.isFinite(limits.cash_floor) ? ` Minimum model cash ${pct(limits.cash_floor)}.` : '';
    const cap = Number.isFinite(limits.equity_ceiling) ? ` Model equity ceiling ${pct(limits.equity_ceiling)}.` : '';
    text('proposal-mandate-description', (labels[proposal.horizon] || 'Research proposal.') + floor + cap);
    const output = $('proposal-exposure-summary');
    const evidence = proposal.exposure_evidence;
    const known = Number.isFinite(evidence.covered_risky_fraction);
    output.replaceChildren(el('p',known
      ? `Reviewed underlying holdings cover ${pct(evidence.covered_risky_fraction,2)} of risky capital.`
      : 'Reviewed underlying holdings are unavailable. Issuer overlap, economic FX exposure and duration are unknown.'));
    const missing=evidence.unknown_symbols??(known?[]:proposal.allocations
      .filter(row=>row.symbol!=='USD_CASH'&&row.weight>0).map(row=>row.symbol));
    if(missing.length)output.append(el('p','Unverified funds: '+missing.join(', ')+'.','small muted'));
    const detail=el('details'),heading=el('summary','Look-through evidence and coverage');
    detail.id='lookthrough-evidence';
    detail.append(heading,el('p',evidence.evidence_cutoff?'Evidence cutoff '+evidence.evidence_cutoff:
      'No reviewed cutoff supplied. Obtain dated holdings, source checksums, usage rights and independent review.'));
    detail.append(el('p','Each dimension is a separate share of total proposed capital. Missing coverage remains unknown. Listing currency is not economic exposure. No execution approval.'));
    for(const [dimension,values] of Object.entries(evidence.exposures||{})){
      const rows=Object.entries(values).sort((a,b)=>b[1]-a[1]);
      if(!rows.length)continue;
      const total=rows.reduce((sum,[,weight])=>sum+weight,0);
      if(!known||!Number.isFinite(total)||rows.some(([,v])=>!Number.isFinite(v)||v<0)||
          Math.abs(total-evidence.covered_risky_fraction*(1-proposal.cash))>1e-6){
        detail.append(el('p',human(dimension)+' withheld because capital coverage does not reconcile.'));
        continue;
      }
      const table=el('table'),head=el('thead'),titles=el('tr'),body=el('tbody');
      for(const name of [human(dimension),'Capital share']){
        const column=el('th',name);column.scope='col';titles.append(column);
      }
      head.append(titles);
      for(const [label,weight] of rows){
        const tr=el('tr'),key=el('th',label);key.scope='row';tr.append(key,el('td',pct(weight,2)));body.append(tr);
      }
      table.append(el('caption',human(dimension)+' · '+pct(total,2)+' of total capital covered'),head,body);
      const wrap=el('div',undefined,'table-scroll');wrap.tabIndex=0;
      wrap.setAttribute('role','region');wrap.setAttribute('aria-label',human(dimension)+' exposures');
      wrap.append(table);detail.append(wrap);
      output.append(el('p',human(dimension)+': '+rows.slice(0,4).map(([label,w])=>label+' '+pct(w,2)).join(' · '),'small muted'));
    }
    output.append(detail);
    const fx = proposal.fx_illustration;
    if (fx) output.append(el('p', `Standalone FX sensitivity: ${pct(fx.illustrative_return,2)} if non-USD currencies fall 10% against USD and documented exposures are treated as unhedged. Fund hedges may change the result.`,'small muted'));
    for (const breach of evidence.breaches || []) {
      output.append(el('p',`Above research limit: ${human(breach.dimension)} ${breach.exposure} · ${pct(breach.weight,2)} versus ${pct(breach.limit,2)}.`));
    }
  }

  function renderExperiment() {
    const proposal = active();
    const available = experiment && proposal && experiment.research_id === proposal.context.revision;
    $('strategy-experiment-output').hidden = !available;
    if (!available) {
      if (!experimentBusy) text('strategy-experiment-status','Open the dated comparison for this weekly revision.');
      return;
    }
    const run = experiment.runs[Number($('strategy-experiment-run').value)] || experiment.runs[0];
    const c = run.cost_case;
    text('strategy-experiment-status', `${experiment.first_fill} to ${experiment.last_close} · ${experiment.weeks} weeks · Retrospective research`);
    text('strategy-experiment-assumptions',
         `${run.usable_signal_weeks} valid regime weeks · ${run.missing_signal_weeks} neutral fallbacks · ${c.fee_bps} bps fee plus ${c.spread_bps.join(' / ')} bps execution surcharge for SPY / IEF · ${pct(c.cash_yield)} assumed annual cash yield. USD-adjusted prices; taxes and FX conversion excluded.`);
    const labels = {policy:'Fixed 60/40 policy',risk_control:'Risk-controlled policy',regime_overlay:'Risk-controlled regime overlay'};
    const rows = $('strategy-experiment-rows');
    rows.replaceChildren();
    for (const [name, result] of Object.entries(run.strategies)) {
      const row = el('tr');
      for (const value of [labels[name], pct(result.total_return,2), pct(result.max_drawdown,2),
                           pct(result.annualized_volatility,2), result.traded_per_initial_dollar.toFixed(2)+'×',
                           pct(result.cost_per_initial_dollar,2)]) row.append(el('td',value));
      rows.append(row);
    }
    const {policy,risk_control:control,regime_overlay:overlay} = run.strategies;
    const pp = value => (value*100).toFixed(2)+' pp';
    text('strategy-experiment-difference', `Risk control versus policy: ${pp(control.total_return-policy.total_return)}. Regime overlay versus risk control: ${pp(overlay.total_return-control.total_return)}. Worst overlay week: ${pct(overlay.worst_week,2)}. Worst 13-week overlay gap versus risk control: ${pp(run.relative.worst_13w_overlay_minus_control)} ending ${run.relative.worst_13w_end}. Annualized tracking error versus risk control: ${pct(run.relative.overlay_tracking_error_vs_control,2)}. Simulated overlay cash interest per initial dollar: ${pct(overlay.simulated_cash_interest_per_initial_dollar,2)}.`);
    const node = $('strategy-experiment-overlap');
    node.replaceChildren();
    const tracking = experiment.prospective_tracking;
    if (Number.isInteger(tracking?.outstanding) && Number.isInteger(tracking?.scored)) {
      node.append(el('p', `Forward registrations across all issues: ${tracking.outstanding} awaiting scores · ${tracking.scored} scored.`,'small muted'));
    }
    const sensitivity = experiment.mandate_sensitivity[proposal.horizon];
    if (sensitivity) {
      node.append(el('h3','Allocation stability'));
      for (const [window, refit] of Object.entries(sensitivity)) {
        const description = refit.status === 'SENSITIVITY_REFIT'
          ? `${pct(refit.reallocated_capital,2)} of capital differs from the published target · ${pct(refit.estimated_volatility,2)} refit volatility${refit.largest_changes.length ? ' · ' + refit.largest_changes.map(row => row.symbol + ' ' + pp(row.delta)).join(', ') : ''}.`
          : 'No verified feasible refit.';
        node.append(el('p', `${window}-week window: ${description}`,'small muted'));
      }
      node.append(el('p','Same research constraints with shorter trailing samples. This is a target-weight sensitivity test and has no trading effect.','small muted'));
    }
    const holdings = experiment.holdings_diagnostics[proposal.horizon];
    if (!holdings || holdings.status !== 'REVIEWED_INPUTS') {
      node.append(el('p','Fund overlap and duration need the reviewed holdings files associated with this release.','small muted'));
      return;
    }
    const duration = holdings.covered_capital_duration_years;
    node.append(el('p',`Issuer coverage: ${pct(holdings.issuer_coverage,2)} of risky capital. ${Number.isFinite(duration) ? `Modified duration ${duration.toFixed(2)} years on ${pct(holdings.duration_covered_capital,2)} of capital.` : 'Modified duration unavailable.'}`));
    for (const row of holdings.known_overlap) {
      node.append(el('p',`${row.issuer} · ${row.funds.join(', ')} · ${pct(row.combined_weight,2)} total · ${pct(row.shared_weight,2)} beyond the largest fund contribution.`,'small muted'));
    }
  }

  let recessionOutlook = null;
  let outlookRequest = null;

  function renderResilienceOutlook(p) {
    const context = recessionOutlook;
    const research = context?.market_session === p.context.context_as_of ? context.research : null;
    const matching = research?.research_revisions[p.horizon] === p.context.revision;
    const probabilities = context?.status === 'QUALIFIED_POINT_ESTIMATES' && matching
      && payload.publication?.expected_market_session === context.market_session;
    const worst = p.resilience?.scenarios.filter(row=>Number.isFinite(row.current_return))
      .reduce((a,b)=>!a||b.current_return<a.current_return?b:a,null);
    const yearly = probabilities ? context.overlap_probability['12'] : null;
    const recession = Number.isFinite(yearly) ? `12-month U.S. recession overlap ${pct(yearly)}.`
      : 'Calibrated 12-month recession probability unavailable.';
    text('decision-resilience-summary',worst
      ? `Worst named stress · ${worst.name} ${pct(worst.current_return,2)} · ${recession}`
      : 'Named stress unavailable. ' + recession);
    text('resilience-probabilities',probabilities
      ? 'U.S. recession now ' + pct(context.current_probability) + ' · ' + Object.entries(context.overlap_probability)
        .map(([h,v])=> h + '-month overlap ' + pct(v)).join(' · ') + '. Validated uncertainty range unavailable.'
      : 'Live recession probabilities are unavailable. Publication requires independent recession episodes and a model that beats its baselines.');
    const check = matching ? research.forecast.diagnostics['12'] : null;
    text('resilience-calibration',check
      ? `12-month qualification · ${check.mature_months} mature months, ${check.training_episodes} recession episodes in development and ${check.test_episodes} in expanding-window tests. Requires at least 3 development and 2 test episodes, 120 scored months, better Brier and log scores than both baselines and calibration bias of 5 percentage points or less.`
      : 'Forecast qualification evidence unavailable for this revision.');
    const paths = matching ? research.paths[p.horizon] : null;
    const episodes = Object.entries(paths?.historical_episode_average_loss || {})
      .map(([peak,loss])=> peak.slice(0,4) + ' episode ' + pct(-loss,2) + ' average terminal return');
    text('resilience-paths',paths?.observations
      ? `Historical ${paths.weeks}-week paths · ${paths.observations} overlapping windows, ${paths.recession_episodes.length} dated recession episodes. Historical 95% expected shortfall ${pct(paths.historical_expected_shortfall,2)} · Worst interim drawdown ${pct(paths.historical_worst_drawdown,2)}.`
        + (episodes.length ? ' Windows overlapping each episode: ' + episodes.join(' · ') + '.' : '')
      : 'Complete historical paths unavailable for these holdings and this price cutoff.');
    if (!context || context.market_session !== p.context.context_as_of) {
      text('resilience-inputs',outlookRequest ? 'Loading verified market inputs…' : 'Verified market inputs unavailable for this context.');
      return;
    }
    const items = Object.entries(context.series).filter(([,row])=>row.status === 'AVAILABLE');
    const spread = Number.isFinite(context.yield_curve) ? `10-year minus 3-month Treasury spread ${context.yield_curve.toFixed(2)} pp. ` : '';
    const freshness = payload.publication?.expected_market_session !== context.market_session
      ? 'Market context behind the latest completed session. ' : '';
    const inputs = items.map(([name,row])=>`${name} ${row.value} (observed ${row.observation_date}, available ${row.available_at})`);
    text('resilience-inputs',freshness + (inputs.length ? spread + inputs.join(' · ') : 'Verified inputs unavailable.'));
  }

  async function loadResilienceOutlook() {
    const proposal = active();
    if (!proposal || outlookRequest || (recessionOutlook?.market_session === proposal.context.context_as_of
      && recessionOutlook?.research?.research_revisions[proposal.horizon] === proposal.context.revision)) return;
    outlookRequest = (async ()=>{
      try {
        const response = await fetch('/api/resilience-outlook',{signal:AbortSignal.timeout(20000)});
        if (!response.ok) throw Error('Market inputs unavailable');
        recessionOutlook = await response.json();
      } catch (_) {
        recessionOutlook = null;
      } finally {
        outlookRequest = null;
        if (active()) {
          renderResilienceOutlook(active());
          renderResilienceCandidate(active());
        }
      }
    })();
    renderResilienceOutlook(proposal);
  }

  const firmFields = ['equity','position','turnover'];
  let fundingEvidence = null;
  let reviewCandidate = null;

  function renderResilienceAudience(p, candidate, inputs) {
    const audience = $('resilience-audience').value;
    for (const view of ['analyst','firm','government','investor']) $('resilience-'+view).hidden = view !== audience;
    const data = p.resilience;
    const comparable = data.scenarios.filter(row => Number.isFinite(row.current_return));
    const worst = comparable.reduce((a,b)=>!a||b.current_return<a.current_return?b:a,null);
    const research = recessionOutlook?.research;
    const matching = research?.market_session === p.context.context_as_of && research.research_revisions[p.horizon] === p.context.revision;
    const paths = matching ? research.paths[p.horizon] : null;
    const drawdown = enteredNumber('resilience-max-drawdown');
    const capital = inputs.capital;
    const cash = capital === null ? null : capital*data.cash;
    const loss = capital !== null && worst ? Math.max(0,-capital*worst.current_return) : null;

    if (audience === 'analyst') {
      const validation = $('resilience-validation');
      validation.replaceChildren();
      if (matching) {
        for (const [h,row] of Object.entries(research.forecast.diagnostics)) {
          const label = h === '0' ? 'Current month' : h + '-month overlap';
          const scores = row.scores;
          validation.append(el('p',`${label} · ${row.mature_months} mature months · ${row.test_months} test months · ${row.test_episodes} test episodes · ` +
            (scores ? `Brier (model / yield curve / base rate): ${[scores.model_brier,scores.curve_brier,scores.base_rate_brier].map(v=>v.toFixed(4)).join(' / ')}. Calibration bias ${pct(scores.absolute_calibration_bias,2)}.`
              : 'Baseline score comparison unavailable.')));
        }
      } else validation.append(el('p','Point-in-time validation evidence unavailable for this portfolio revision.'));
      const choice = $('resilience-attribution-scenario');
      const prior = choice.value;
      if (choice.options.length !== comparable.length) {
        choice.replaceChildren(...comparable.map(row=>new Option(row.name,row.name)));
        choice.value = comparable.some(row=>row.name === prior) ? prior : worst?.name ?? '';
      }
      const selectedStress = comparable.find(row=>row.name === choice.value);
      $('resilience-attribution').replaceChildren(...Object.entries(selectedStress?.contributions || {})
        .sort((a,b)=>a[1]-b[1]).map(([bucket,contribution])=>el('li',human(bucket) + ' · ' + (contribution*100).toFixed(2) + ' pp')));
    }

    if (audience === 'firm') {
      const checks = [
        ['Current cash',cash,inputs.cash,(a,b)=>a>=b,usd.format],
        ['Current worst named-stress loss',loss,inputs.loss,(a,b)=>a<=b,usd.format],
        ['Current equity',p.group_weights.equity ?? 0,inputs.limits.max_equity ?? null,(a,b)=>a<=b,pct],
        ['Largest current risky position',Math.max(0,...Object.entries(data.current_weights).filter(([s])=>s!=='USD_CASH').map(([,w])=>w)),
          inputs.limits.max_position ?? null,(a,b)=>a<=b,pct],
        ['Candidate turnover',candidate.turnover ?? null,inputs.limits.max_turnover ?? null,(a,b)=>a<=b,pct],
        ['Current historical drawdown',paths?.historical_worst_drawdown ?? null,drawdown === null ? null : drawdown/100,(a,b)=>a<=b,pct],
      ];
      $('resilience-exceptions').replaceChildren(...checks.map(([label,actual,limit,passes,format])=>el('li',
        label + ' · ' + (actual === null ? 'Evidence unavailable' : format(actual))
        + (actual === null || limit === null ? '' : (passes(actual,limit) ? ' · Within limit ' : ' · Exception against ') + format(limit)))));
    }

    if (audience === 'government') renderFunding(p,cash);
    if (audience === 'investor') {
      const date = $('resilience-withdrawal-date');
      date.min = p.context.price_as_of;
      const cashLine = cash === null ? 'Enter a portfolio value.' : 'Current uninvested cash ' + usd.format(cash) + '.';
      const withdrawal = inputs.cash === null ? 'Enter a withdrawal amount to compare it with cash.'
        : !date.value || !date.validity.valid ? 'Enter a withdrawal date on or after the portfolio price date.'
        : cash === null ? '' : (cash >= inputs.cash ? 'Cash covers ' : 'Cash falls short by ' + usd.format(inputs.cash-cash) + ' for ')
          + usd.format(inputs.cash) + ' due ' + date.value + '.';
      const stress = loss === null ? 'Named-stress loss unavailable.' : worst.name + ' · ' + usd.format(loss) + ' hypothetical loss' +
        (inputs.loss === null ? '.' : (loss > inputs.loss ? ' exceeds ' : ' is within ') + 'your entered ' + usd.format(inputs.loss) + ' loss limit.');
      const change = candidate.weights ? 'Candidate cash ' + usd.format(candidate.cash_dollars) + ' · Estimated sale cost ' +
        usd.format(candidate.cost_dollars) + '.' : '';
      text('resilience-investor-summary',[cashLine,withdrawal,stress,change].filter(Boolean).join(' '));
    }
    const signoff = audience === 'firm' && payload.role === 'tester' && candidate.candidate_id;
    $('resilience-signoff').hidden = !signoff;
    reviewCandidate = signoff ? {inputs,candidate} : null;
    const recorded = signoff && payload.review_history.find(row=>row.recommendation_id === 'resilience:'+candidate.candidate_id);
    const status = $('resilience-record-status');
    if (status.dataset.candidate !== candidate.candidate_id && signoff) {
      status.dataset.candidate = candidate.candidate_id;
      status.textContent = recorded ? 'Recorded: ' + human(recorded.decision) : '';
      $('resilience-review-rationale').value = recorded?.rationale || '';
      $('resilience-review-decision').value = recorded?.decision || 'CHANGES_REQUESTED';
    }
  }

  let nextPayment = 0;
  function addPayment(kind = 'payment') {
    if ($('resilience-payments').childElementCount >= 100) return;
    const key = 'payment-' + (++nextPayment);
    const row = el('div',undefined,'audience-fields');
    row.dataset.kind = kind;
    const maturity = kind === 'maturity';
    const opening = kind === 'opening';
    const fields = [['date',maturity ? 'Maturity date' : 'Due date','date'],['currency','Currency','select'],
      ['amount',maturity ? 'Gross proceeds' : 'Payment amount','number']];
    if (opening) {
      fields.shift();
      fields[1][1] = 'Opening cash';
      fields.push(['reserve','Minimum reserve','number']);
    }
    if (maturity) fields.push(['haircut','Liquidity haircut (%)','number']);
    for (const [name,label,type] of fields) {
      const field = el('div',undefined,'field');
      const caption = el('label',label);
      const input = el(type === 'select' ? 'select' : 'input');
      input.id = key + '-' + name;
      caption.htmlFor = input.id;
      input.dataset.payment = name;
      if (type !== 'select') input.type = type;
      if (type === 'number') {input.min='0.01';input.max='1000000000';input.step='0.01';}
      if (opening && type === 'number') {input.min='0';input.value='0';}
      if (name === 'haircut') {input.min='0';input.max='100';input.value='0';}
      if (type === 'select') for (const code of ['USD','EUR','GBP','JPY','CHF','CAD','AUD','UGX']) input.add(new Option(code,code));
      if (opening && name === 'currency') input.value='EUR';
      field.append(caption,input);
      row.append(field);
    }
    const remove = el('button',opening ? 'Remove opening balance' : maturity ? 'Remove maturity' : 'Remove payment','button quiet');
    remove.type = 'button';
    remove.addEventListener('click',()=>{row.remove();$('resilience-add-payment').focus();renderResilienceCandidate(active());});
    row.append(remove);
    $('resilience-payments').append(row);
    row.querySelector('input').focus();
    renderResilienceCandidate(active());
  }

  function fundingSchedule(items, openings) {
    const balances = new Map([...openings].map(([currency,row])=>[currency,row.cash-row.reserve]));
    const minimum = new Map(balances);
    let first = null;
    let unknown = 0;
    const schedule = [...items].sort((a,b)=>a.date.localeCompare(b.date) ||
      Number(a.kind === 'maturity')-Number(b.kind === 'maturity')).map(entry=>{
      const {currency,scale} = entry;
      const units = Math.round(entry.amount*scale);
      const balance = balances.get(currency);
      if (entry.kind === 'maturity') {
        const proceeds = Math.max(0,Math.floor(units*(1-entry.haircut)+1e-8));
        if (balance !== undefined) balances.set(currency,balance+proceeds);
        return {...entry,net_proceeds:proceeds/scale};
      }
      const available = balance === undefined ? null : Math.max(0,balance)/scale;
      const shortfall = available === null ? null : Math.max(0,entry.amount-available);
      if (balance !== undefined) {
        balances.set(currency,balance-units);
        minimum.set(currency,Math.min(minimum.get(currency),balance-units));
      } else unknown++;
      if ((shortfall === null || shortfall > 0) && !first) first = {...entry,shortfall};
      return {...entry,available,shortfall,remaining:balance === undefined ? null : Math.max(0,balance-units)/scale};
    });
    const accounts = Object.fromEntries([...openings].map(([currency,row])=>[currency,{
      opening_cash:row.cash/row.scale,reserve:row.reserve/row.scale,
      minimum_available_cash:minimum.get(currency)/row.scale,
      additional_opening_cash:Math.max(0,-minimum.get(currency))/row.scale
    }]));
    return {first_uncovered_payment:first,payments_without_funding_evidence:unknown,accounts,schedule};
  }

  function renderFunding(p, cash) {
    const items = [];
    let complete = true;
    const openingCash = cash === null ? null : Math.floor(cash*100+1e-8)/100;
    const reserve = enteredNumber('resilience-funding-reserve');
    const delay = enteredNumber('resilience-funding-delay');
    const extra = enteredNumber('resilience-funding-extra');
    const extraDate = $('resilience-funding-extra-date');
    extraDate.min = p.context.price_as_of;
    const openings = new Map();
    const enteredCurrencies = new Set();
    if (openingCash !== null && reserve !== null) openings.set('USD',{cash:Math.round(openingCash*100),reserve:Math.round(reserve*100),scale:100});
    if (delay === null || extra === null || reserve === null || (extra>0 && (!extraDate.value || !extraDate.validity.valid))) complete=false;
    for (const row of $('resilience-payments').children) {
      const field = name=>row.querySelector('[data-payment="'+name+'"]');
      const currency = field('currency').value;
      const scale = ['JPY','UGX'].includes(currency) ? 1 : 100;
      const amount = field('amount');
      amount.min = row.dataset.kind === 'opening' ? '0' : String(1/scale);
      amount.step = String(1/scale);
      const valid = input=>Number.isFinite(input.valueAsNumber) && input.validity.valid;
      if (row.dataset.kind === 'opening') {
        const floor = field('reserve');
        floor.step = amount.step;
        if (enteredCurrencies.has(currency) || !valid(amount) || !valid(floor)) {complete=false;continue;}
        enteredCurrencies.add(currency);
        openings.set(currency,{cash:Math.round(amount.valueAsNumber*scale),reserve:Math.round(floor.valueAsNumber*scale),scale});
        continue;
      }
      const date = field('date');
      const haircut = field('haircut');
      date.min = p.context.price_as_of;
      if (!date.value || !date.validity.valid || !valid(amount) || (haircut && !valid(haircut))) {complete=false;continue;}
      items.push({kind:row.dataset.kind,date:date.value,amount:amount.valueAsNumber,currency,scale,
        haircut:haircut ? haircut.valueAsNumber/100 : null});
    }
    const base = fundingSchedule(items,openings);
    const stressedItems = items.map(entry=>{
      if (entry.kind !== 'maturity' || !delay) return entry;
      const date = new Date(entry.date+'T00:00:00Z');
      date.setUTCDate(date.getUTCDate()+delay);
      return {...entry,date:date.toISOString().slice(0,10)};
    });
    if (complete && extra>0) stressedItems.push({kind:'payment',currency:'USD',scale:100,date:extraDate.value,amount:extra,unexpected:true});
    const stress = fundingSchedule(stressedItems,openings);
    const extraUsd = base.accounts.USD?.additional_opening_cash ?? null;
    const describe = result=>result.first_uncovered_payment === null ? 'No uncovered payment.'
      : (result.first_uncovered_payment.shortfall === null ? 'Funding evidence unavailable for ' : 'First uncovered payment in ') +
        result.first_uncovered_payment.currency + ' on ' + result.first_uncovered_payment.date + '.';
    const money = (currency,amount)=>new Intl.NumberFormat(undefined,{style:'currency',currency}).format(amount);
    text('resilience-funding-status', !complete ? 'Complete entries and use one opening balance per currency.'
      : !items.some(entry=>entry.kind === 'payment') ? 'Add a payment to check coverage.'
      : 'Base. '+describe(base)+' Stress. '+describe(stress)+(extraUsd>0
        ? ' Additional opening USD cash required to preserve the reserve: '+usd.format(extraUsd)+'.' : ''));
    const lines = [];
    if (complete) for (const [label,result] of [['Base',base],['Stress',stress]]) {
      for (const [currency,row] of Object.entries(result.accounts)) lines.push(el('li',label+' · '+currency+
        ' · minimum after reserve '+money(currency,row.minimum_available_cash)+
        ' · extra opening cash '+money(currency,row.additional_opening_cash)));
      for (const row of result.schedule) lines.push(el('li',label+' · '+row.date+' · '+money(row.currency,row.amount)+
        (row.kind === 'maturity' ? ' expected proceeds · '+money(row.currency,row.net_proceeds)+' after haircut'
          : row.shortfall === null ? ' due · funding evidence unavailable'
          : ' due · '+money(row.currency,row.shortfall)+' shortfall')));
    }
    $('resilience-funding').replaceChildren(...lines);
    fundingEvidence = complete && items.some(entry=>entry.kind==='payment') && openings.size
      ? {schema_version:2,proposal_context:p.context,stress_result_id:p.resilience.result_id,
         initial_usd_cash:base.accounts.USD?.opening_cash ?? null,minimum_usd_reserve:base.accounts.USD?.reserve ?? null,additional_opening_usd_cash:extraUsd,
         ...base,settlement_delay_calendar_days:delay,unexpected_usd_withdrawal:extra,stress,
         basis:'Entered same-currency balances and eligible proceeds, net of haircut. No FX conversion. Same-day proceeds follow payments. The stress shifts settlement by calendar days.'}
      : null;
    $('resilience-oversight-export').disabled = !fundingEvidence;
  }

  async function recordResilienceDecision() {
    const review = reviewCandidate;
    if (!review || payload?.retained || error) return;
    const button = $('resilience-record');
    const rationale = $('resilience-review-rationale').value.trim();
    if (rationale.length < 10 || rationale.length > 2000) {
      text('resilience-record-status','Enter a rationale between 10 and 2,000 characters.');
      return;
    }
    button.disabled = true;
    try {
      const body = {...review.inputs,candidate_id:review.candidate.candidate_id,
        decision:$('resilience-review-decision').value,rationale};
      const response = await fetch('/api/resilience-review',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify(body),signal:AbortSignal.timeout(20000)});
      const result = await response.json();
      if (!response.ok) throw Error(result.error);
      payload.review_history = [result,...payload.review_history.filter(row=>row.review_id!==result.review_id)];
      if (reviewCandidate?.candidate.candidate_id === review.candidate.candidate_id)
        text('resilience-record-status','Recorded: ' + human(result.decision));
      load(true);
    } catch (issue) {
      if (reviewCandidate?.candidate.candidate_id === review.candidate.candidate_id)
        text('resilience-record-status',issue.message || 'Review service unavailable.');
    } finally {button.disabled = false;}
  }

  let resilienceCandidate = null;
  let candidateRequest = null;

  function invalidFirmLimits() {
    return $('resilience-audience').value === 'firm' && firmFields.some(name=>!$('resilience-max-'+name).validity.valid);
  }

  function candidateInputs(p) {
    return {
      horizon:p.horizon,result_id:p.resilience.result_id,
      capital:enteredNumber('resilience-capital'),cash:enteredNumber('resilience-cash'),loss:enteredNumber('resilience-loss'),
      cost_bps:Number($('resilience-fee').value),
      limits:Object.fromEntries($('resilience-audience').value === 'firm' ? firmFields.map(name=>[name,enteredNumber('resilience-max-'+name)])
        .filter(([,value])=>value!==null).map(([name,value])=>['max_'+name,value/100]) : []),
    };
  }

  async function calculateResilienceCandidate() {
    const p = active();
    if (!p?.resilience || candidateRequest) return;
    const inputs = candidateInputs(p);
    if ([inputs.capital,inputs.cash,inputs.loss].some(value=>value===null) || invalidFirmLimits()) return;
    const identity = JSON.stringify(inputs);
    candidateRequest = identity;
    renderResilienceCandidate(p);
    try {
      const response = await fetch('/api/resilience-candidate',{
        method:'POST',headers:{'Content-Type':'application/json'},body:identity,signal:AbortSignal.timeout(20000),
      });
      const result = await response.json();
      resilienceCandidate = {identity,result:response.ok ? result : {status:'ERROR',message:result.error}};
    } catch (_) {
      resilienceCandidate = {identity,result:{status:'ERROR',message:'Candidate service unavailable. Try again.'}};
    } finally {
      candidateRequest = null;
      if (active()) renderResilienceCandidate(active());
    }
  }

  function renderResilienceCandidate(p) {
    const data = p?.resilience;
    if (!data) return;
    const inputs = candidateInputs(p);
    const {capital,cash,loss} = inputs;
    const identity = JSON.stringify(inputs);
    const result = !invalidFirmLimits() && resilienceCandidate?.identity === identity ? resilienceCandidate.result : null;
    const candidate = result?.status === 'FEASIBLE' ? result : {};
    const valid = [capital,cash,loss].every(value=>value !== null) && !invalidFirmLimits();
    $('resilience-calculate').disabled = !!candidateRequest || !valid || data.status !== 'DETERMINISTIC_STRESS';
    let message = valid ? 'Calculate to test the entered limits.' : 'Enter a portfolio value, cash requirement and loss limit in whole USD amounts.';
    if (data.status !== 'DETERMINISTIC_STRESS') message = 'Candidate unavailable because stress coverage is incomplete.';
    else if (candidateRequest === identity) message = 'Calculating minimum-turnover allocation…';
    else if (result?.status === 'INFEASIBLE') message = Number.isFinite(result.minimum_loss_dollars)
      ? 'Loss budget is infeasible. Minimum worst named-stress loss ' + usd.format(result.minimum_loss_dollars) + '.'
      : 'The cash requirement and research policy limits are infeasible after sale costs.';
    else if (result?.status === 'ERROR') message = result.message;
    else if (result?.status === 'FEASIBLE') {
      const binding = result.binding.length ? ' · Binding: ' + result.binding.join(', ') : '';
      message = (result.turnover < 1e-8 ? 'Current weights meet both limits' : 'Risky holdings sold ' + pct(result.turnover,2) + ' of starting value')
        + ' · Available cash ' + usd.format(result.cash_dollars) + ' · Estimated cost ' + usd.format(result.cost_dollars) + binding + '.';
    }
    if (invalidFirmLimits()) message = 'Enter percentages between 0 and 100 for mandate limits.';
    text('resilience-decision',message);
    const summary = $('resilience-decision-summary');
    summary.hidden = !candidate.weights;
    summary.replaceChildren();
    if (candidate.weights) {
      const worst = Math.min(...candidate.returns);
      const worstStress = data.scenarios[candidate.returns.indexOf(worst)].name;
      const metrics = [
        ['Starting capital', usd.format(capital)],
        ['Cash required', usd.format(cash)],
        ['Post-cost portfolio value', usd.format(capital - candidate.cost_dollars)],
        ['Post-cost cash', usd.format(candidate.cash_dollars)],
        ['Worst named stress · ' + worstStress, pct(worst,2) + ' · ' + usd.format(capital*worst)],
      ];
      for (const [label,value] of metrics) {
        const row = el('div');
        row.append(el('dt',label),el('dd',value));
        summary.append(row);
      }
    }
    const rows = $('resilience-scenarios');
    rows.replaceChildren();
    for (const [index,scenario] of data.scenarios.entries()) {
      const row = rows.insertRow();
      const heading = el('th',scenario.name);
      heading.scope = 'row';
      row.append(heading,...[scenario.current_return,scenario.benchmark_return,candidate.returns?.[index]].map(value =>
        el('td',pct(value,2) + (capital !== null && Number.isFinite(value) ? ' · ' + usd.format(capital*value) : ''))));
    }
    $('resilience-allocation').hidden = !candidate.weights;
    $('resilience-weights').replaceChildren(...Object.entries(candidate.weights || {}).map(([symbol,weight])=>
      el('li',symbol + ' · ' + pct(data.current_weights[symbol] ?? 0,2) + ' → ' + pct(weight,2))));
    renderResilienceAudience(p,candidate,inputs);
  }

  function renderResilience(p) {
    const data = p.resilience;
    if (!data) return;
    $('resilience').hidden = false;
    text('resilience-version',`Prices ${data.price_as_of} · Proposal ${data.research_id.slice(0,12)} · Stress result ${data.result_id.slice(0,12)}`);
    $('resilience-shocks').replaceChildren(...Object.entries(data.shocks).map(([name,buckets])=>
      el('li',name + ' · ' + Object.entries(buckets).map(([bucket,shock])=>human(bucket) + ' ' + pct(shock,0)).join(' · '))));
    renderResilienceOutlook(p);
    renderResilienceCandidate(p);
    if (location.hash === '#proposal-analysis') loadResilienceOutlook();
  }

  function renderAnalysis(p){
    renderResilience(p);
    renderPolicyComparison(p);
    renderMandate(p);
    renderExperiment();
    const bars=$('decision-risk-bars');bars.replaceChildren();
    const holdings=p.allocations.filter(r=>r.symbol!=='USD_CASH'&&r.weight>0).sort((a,b)=>b.risk_share-a.risk_share);
    const scale=Math.max(.35,...holdings.map(r=>Math.abs(r.risk_share)));
    for(const row of holdings){const line=el('div',undefined,'decision-risk-row'),track=el('div',undefined,'decision-risk-track'),bar=el('span');bar.style.width=Math.min(100,Math.abs(row.risk_share)/scale*100)+'%';bar.className=row.risk_share<0?'hedge':'';track.append(bar);line.append(el('span',row.symbol),track,el('strong',pct(row.risk_share,2)+(row.risk_share<0?' · hedge':'')));bars.append(line);}
    const stress=$('decision-stresses');stress.replaceChildren();for(const [name,value] of Object.entries(p.shocks)){const row=el('div',undefined,'decision-change-row');row.append(el('span',name),el('strong',pct(value,2)));stress.append(row);}
    const e=p.exposure_evidence;text('decision-coverage',e.covered_risky_fraction===null||e.covered_risky_fraction===undefined?'Underlying holdings need dated review for '+p.allocations.filter(row=>row.symbol!=='USD_CASH'&&row.weight>0).map(row=>row.symbol).join(', ')+'. Listing country cannot establish economic exposure.':`${pct(e.covered_risky_fraction)} of risky capital covered · ${human(e.status)}. Coverage is not execution approval.`);
    const projection=p.projections.periods[$('decision-period').value],cards=$('decision-projection');cards.replaceChildren();
    if(projection){metric(cards,'5th / median / 95th scenario return',[projection.p05_return,projection.median_return,projection.p95_return].map(v=>pct(v,2)).join(' / '));metric(cards,'Sampled paths ending below entry',pct(projection.loss_frequency),'Simulation frequency, not a calibrated probability');metric(cards,'95th scenario drawdown',pct(projection.p95_drawdown,2),'Losses can exceed modeled scenarios');}
    text('decision-projection-note',projection?`Selected period: ${projection.weeks} weeks. Four-week historical blocks are resampled and holdings are rebalanced to the current targets each week. Includes modeled entry and rebalance costs. Residual cash yield and tax are set to zero.`:'Projection unavailable for this period.');
    const history=$('decision-history');history.replaceChildren(el('p',`Causal historical replay: ${pct(p.replay.total_return,2)} return; ${pct(p.replay.max_drawdown,2)} maximum weekly-close drawdown. Historical research, not an account track record.`),el('p',p.methodology,'small muted'));
  }
  function renderPublication(publication, stale) {
    if (!publication) return;
    const daily = publication.market_session;
    document.dispatchEvent(new CustomEvent('regime:published',{detail:daily}));
    const weekly = publication.weekly_session || 'unavailable';
    text('decision-publication', `Daily close ${daily} · Weekly prices ${weekly} · ${stale ? 'Publication behind' : (publication.weekly_session ? 'Current' : 'Daily close current')}`);
    const pipeline = publication.pipeline || {status: 'UNAVAILABLE', stages: {}};
    const stages = $('decision-pipeline');
    stages.replaceChildren(
      el('li', `Expected daily close ${publication.expected_market_session}${publication.expected_weekly_session ? ' · Expected weekly prices ' + publication.expected_weekly_session : ''}`),
      el('li', `Pipeline ${human(pipeline.status)}${pipeline.finished_at ? ' · Last finished ' + new Date(pipeline.finished_at).toLocaleString() : ''}`)
    );
    for (const [name, stage] of Object.entries(pipeline.stages)) {
      const elapsed = Number.isFinite(stage.duration_seconds) ? ` · ${stage.duration_seconds.toFixed(2)} s` : '';
      stages.append(el('li', `${human(name)} · ${human(stage.status)}${elapsed}`));
    }
  }
  const workspacePage = new AbortController();
  window.addEventListener('pagehide', () => workspacePage.abort(), {once:true});
  async function load(force=false){
    if(workspacePage.signal.aborted)return;
    if(pending||(!force&&payload&&Date.now()-fetchedAt<60000)){bindContext();return;}
    pending=true;
    try{const response=await fetch('/api/workspace',{signal:AbortSignal.any([workspacePage.signal,AbortSignal.timeout(20000)])});if(response.status===401)return;if(!response.ok)throw Error('Verified proposals unavailable');const next=await response.json();if(next.execution_enabled!==false||next.schema_version!==1)throw Error('Unexpected portfolio context');payload=next;fetchedAt=Date.now();error=null;renderPublication(next.publication,next.stale);
      const options=$('decision-portfolio');options.replaceChildren();for(const [key,p] of Object.entries(payload.portfolios)){const o=el('option',p.title);o.value=key;options.append(o);}if(!payload.portfolios[selected])selected=payload.default_horizon;options.value=selected;bindContext();
    } catch (_) {
      if (workspacePage.signal.aborted) return;
      error = 'Update unavailable';
      if (!payload && ['#decision-home', '#proposal-analysis'].includes(location.hash)) {
        try {
          const saved=await fetch('/api/review',{signal:AbortSignal.any([workspacePage.signal,AbortSignal.timeout(5000)])});
          if(saved.status===401)return;
          if(!saved.ok)throw Error('History unavailable');
          renderSavedDecisions((await saved.json()).reviews);
        }catch(_){
          text('decision-saved-status','Saved decision history is temporarily unavailable.');
        }
        if (workspacePage.signal.aborted) return;
        try {
          const status = await fetch('/api/dashboard-status', {signal: AbortSignal.any([workspacePage.signal,AbortSignal.timeout(5000)])});
          if (status.ok) {
            const publication = await status.json();
            renderPublication(publication, publication.stale);
          }
        } catch (_) {
          text('decision-publication', 'Data publication status unavailable');
        }
      }
    }
    finally{pending=false;if(!workspacePage.signal.aborted){renderQueue();const status=error?(payload?'Update failed · retaining the last verified proposal.':'Verified current proposals are unavailable. Research history remains available in the library.'):(payload.update_error?'Update failed · retaining the last verified market context.':payload.stale?'STALE · a newer completed session or week is awaiting publication.':'Verified research proposal · client review required · no orders');text('decision-status',status);text('decision-analysis-status',status);}}
  }
  $('strategy-experiment-load').addEventListener('click',async ()=>{
    const proposal = active();
    if (!proposal || experimentBusy) return;
    const revision = proposal.context.revision;
    experimentBusy = true;
    $('strategy-experiment-load').disabled = true;
    text('strategy-experiment-status','Running comparisons from the sealed observations…');
    try {
      const response = await fetch('/api/strategy-experiment/'+encodeURIComponent(revision),
                                   {signal: AbortSignal.timeout(20000)});
      const value = await response.json();
      if (!response.ok) throw Error(value.error || 'Strategy comparison unavailable.');
      if (active()?.context.revision !== revision) return;
      experiment = value;
      const picker = $('strategy-experiment-run');
      picker.replaceChildren();
      experiment.runs.forEach((run,i) => {
        picker.add(new Option(`${run.lookback} weeks · ${run.delay}-week delay · ${run.cost_case.name}`,String(i)));
      });
      picker.value = '1';
      renderExperiment();
    } catch (issue) {
      text('strategy-experiment-status',issue.message);
    } finally {
      experimentBusy = false;
      $('strategy-experiment-load').disabled = false;
    }
  });
  $('strategy-experiment-run').addEventListener('change',renderExperiment);
  $('strategy-experiment-export').addEventListener('click',()=>{
    if (!experiment || experiment.research_id !== active()?.context.revision) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(experiment,null,2)],{type:'application/json'}));
    const file = el('a');
    file.href = url;
    file.download = 'strategy-experiment-' + experiment.experiment_id.slice(0,12) + '.json';
    file.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  });
  for (const id of ['policy-cost','policy-capital']) {
    $(id).addEventListener('input',()=>renderPolicyComparison(active()));
  }
  const audienceControls = ['decision-audience','policy-audience','resilience-audience'];
  for (const id of audienceControls) {
    $(id).addEventListener('change',()=>{
      for (const peer of audienceControls) $(peer).value = $(id).value;
      renderPerspective(active());
      renderPolicyComparison(active());
      renderResilienceCandidate(active());
    });
  }
  for (const id of ['firm-cash-floor','firm-equity-cap','public-portfolio-value','public-obligations','public-window',
    'decision-capital','investor-cash-need','investor-loss-budget','investor-scenario']) {
    $(id).addEventListener('input',()=>renderAudienceTools(active()));
  }
  for (const [button,details] of [['audience-risk','decision-attribution'],['audience-oversight','decision-evidence']]) {
    $(button).addEventListener('click',()=>{
      const section = $(details).closest('details');
      section.open = true;
      section.querySelector('summary').focus();
    });
  }
  $('audience-experiment').addEventListener('click',async ()=>{
    await pilotView('proposal-analysis');
    $('strategy-experiment-load').focus();
  });
  $('policy-evidence-export').addEventListener('click',()=>{
    const comparison = active()?.policy_comparison;
    if (!comparison) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(comparison,null,2)],{type:'application/json'}));
    const file = el('a');
    file.href = url;
    file.download = 'policy-comparison-' + comparison.research_id.slice(0,12) + '.json';
    file.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  });
  $('decision-queue-filter').addEventListener('change',renderQueue);
  $('decision-queue-refresh').addEventListener('click',()=>load(true));
  $('decision-portfolio').addEventListener('change',()=>{selected=$('decision-portfolio').value;bindContext();});
  $('decision-period').addEventListener('change',()=>{if(active())renderAnalysis(active());});
  $('decision-analyze').addEventListener('click',()=>pilotView('proposal-analysis'));
  const resilienceShortcut = $('decision-resilience-open');
  resilienceShortcut.addEventListener('click',async ()=>{
    await pilotView('proposal-analysis', false);
    $('resilience-title').focus();
  });
  resilienceShortcut.addEventListener('keydown',event=>{
    if(event.key!=='Enter')return;
    event.preventDefault();
    if(!event.repeat)resilienceShortcut.click();
  });
  $('resilience-record').addEventListener('click',recordResilienceDecision);
  $('resilience-add-payment').addEventListener('click',()=>addPayment());
  $('resilience-add-maturity').addEventListener('click',()=>addPayment('maturity'));
  $('resilience-payments').addEventListener('input',()=>renderResilienceCandidate(active()));
  $('resilience-add-balance').addEventListener('click',()=>addPayment('opening'));
  for (const id of ['resilience-funding-reserve','resilience-funding-delay','resilience-funding-extra','resilience-funding-extra-date']) {
    $(id).addEventListener('input',()=>renderResilienceCandidate(active()));
  }
  $('resilience-oversight-export').addEventListener('click',()=>{
    if (!fundingEvidence) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(fundingEvidence,null,2)],{type:'application/json'}));
    const link = el('a');
    link.href = url;
    link.download = 'funding-evidence-' + fundingEvidence.stress_result_id.slice(0,12) + '.json';
    link.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  });
  for (const id of ['resilience-withdrawal-date','resilience-attribution-scenario','resilience-max-drawdown',...firmFields.map(name=>'resilience-max-'+name)]) {
    $(id).addEventListener('input',()=>renderResilienceCandidate(active()));
  }
  $('resilience-calculate').addEventListener('click',calculateResilienceCandidate);
  for (const id of ['resilience-capital','resilience-cash','resilience-loss','resilience-fee']) {
    $(id).addEventListener('input',()=>renderResilienceCandidate(active()));
  }
  $('decision-analysis-home').addEventListener('click',()=>pilotView('decision-home'));
  $('decision-review').addEventListener('click',()=>{if(active()&&payload.role==='tester')pilotReview(selected,active().context.revision);});
  document.addEventListener('regime:review-recorded',()=>load(true));
  document.addEventListener('regime:view-changed',event=>{if(['decision-home','proposal-analysis'].includes(event.detail.name))load();});
  $('weekly-horizon').addEventListener('change',()=>{if(payload?.portfolios[$('weekly-horizon').value])selected=$('weekly-horizon').value;});
  document.addEventListener('visibilitychange',()=>{if(!document.hidden&&['#decision-home','#proposal-analysis'].includes(location.hash))load();});
  // A response finishes after the interval starts. Applying the navigation
  // cache here would skip the next tick. load still coalesces pending requests.
  setInterval(()=>{if(!document.hidden&&['#decision-home','#proposal-analysis'].includes(location.hash))load(true);},60000);
  if(['#decision-home','#proposal-analysis'].includes(location.hash))load();
  return {refresh:()=>load(true)};
})();
}
