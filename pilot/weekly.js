function renderModelReview(research,summary){
  const previous=$('weekly-model-lifecycle');
  const panel=el('details',undefined,'weekly-rationale');
  panel.id='weekly-model-lifecycle';
  panel.open=previous?.open===true;
  previous?.remove();
  summary.after(panel);
  const review=research.model_review;
  panel.append(el('summary','Model lifecycle and recalibration'));
  if(!review){
    panel.append(el('p','No verified model review for this weekly revision. Training and promotion remain blocked.'));
    return;
  }
  const models=review.models;
  panel.append(el('h3','Research review · '+review.cutoff),
    el('p',models.length+' versioned studies · '+models.filter(m=>m.state==='INITIAL_VALIDATION').length+' in initial validation · '+human(review.decision)),
    el('p','Historical monitoring only. No account changes. Last check '+review.executed_at.slice(0,16).replace('T',' ')+' UTC.'),
    el('p','Recalibration blocked · '+review.blockers.map(human).join(' · ')));
  function section(title){
    const d=el('details',undefined,'weekly-rationale');
    d.append(el('summary',title));panel.append(d);return d;
  }
  const health=section('Model health and investment impact');
  for(const m of models){
    const p=el('p');
    p.append(el('strong',human(m.model_id)+' · '+m.version.slice(0,10)+' · '+human(m.state)));
    const desc=m.family==='allocation' ? 'Net '+weeklyPct(m.net,2)+' · versus cash '+(10000*m.cash_gap).toFixed(2)+' bp · drawdown '+weeklyPct(m.drawdown,2)+' · costs '+weeklyPct(m.fees,2):
      m.family==='variance'?'QLIKE '+m.qlike.toFixed(5)+' · effective sample '+m.effective_n.toFixed(1):
      'Brier '+m.brier.toFixed(4)+' · baseline '+m.baseline.toFixed(4)+' · refit '+m.training_date;
    p.append(el('span',' · '+m.cutoff+' · '+m.sample+' observations · '+desc));health.append(p);
  }
  const shifts=section('Drift monitor · weekly return distributions');
  shifts.append(el('p','104 reference and 52 recent weeks. PSI above 0.10 warrants investigation. At 0.25, review the model. These exploratory thresholds do not authorise retraining.'));
  for(const [name,v] of Object.entries(review.drift).sort((a,b)=>b[1].psi-a[1].psi)){
    const row=el('p',name+' · PSI '+v.psi.toFixed(3)+' · '+(v.psi>=.25?'Material':v.psi>=.10?'Investigate':'Limited')+' · KS '+v.ks.toFixed(3)+(v.persistent_alert?' · repeated quarterly warning':''));
    const gauge=el('meter');gauge.max=Math.max(1,v.psi);gauge.value=v.psi;gauge.setAttribute('aria-hidden','true');row.append(gauge);shifts.append(row);
  }
  const lab=section('Challenger lab and parameter comparison');
  lab.append(el('p','One-week equal-basket variance, using 104 weeks per fit. Positive loss reduction favours the challenger. Lower bounds adjust for four comparisons. Reused history provides no prospective evidence.'));
  for(const m of models.filter(m=>m.paired)){
    lab.append(el('p',m.half_life+' week half-life versus equal weighting · QLIKE reduction '+m.paired.delta.toFixed(5)+' · lower bound '+m.paired.lower.toFixed(5)+' · adjusted p '+m.paired.p_adjusted.toFixed(3)));
  }
  const calendar=section('Review calendar and approval gates');
  for(const [name,dates] of Object.entries(review.calendar))calendar.append(el('p',human(name)+' · period opened '+dates[0]+' · next review window '+dates[1]));
  calendar.append(el('p','Missing promotion evidence · '+review.gates_missing.map(human).join(' · ')),el('p','No promotion or rollback authorised by this report. Review windows do not trigger trades.'));
}
const weeklyPct=(value,digits=1)=>Number.isFinite(value)?`${(value*100).toFixed(digits)}%`:'Unavailable';
let weeklyResearch=null,weeklyRequest=null,weeklyFetchedAt=0,weeklyRefreshError=null,reviewQueueRevision=null;
const weeklyOriginalIdentity=renderPortfolioIdentity;renderPortfolioIdentity=function(name){if(name!=='weekly'){weeklyOriginalIdentity(name);return;}const node=$('portfolio-identity');node.replaceChildren(el('strong','Weekly portfolio candidates · review required'),el('span','Separate research candidates. No client approval or trading authority.'));};
function weeklyFundingTimeline(account,currency,method){
  if(!account.schedule?.length)return el('p','No dated obligations supplied.','small muted');
  const table=el('table'),caption=el('caption',currency+' '+human(method)+' funding timeline'),
    head=el('thead'),header=el('tr'),body=el('tbody');
  for(const name of ['Payment date','Obligation','Cash before payment','Funding gap']){
    const cell=el('th',name);cell.scope='col';header.append(cell);
  }
  head.append(header);
  const format=new Intl.NumberFormat(undefined,{style:'currency',currency});
  const amount=value=>Number.isFinite(value)?format.format(value):'Unavailable';
  for(const item of account.schedule){
    const row=el('tr'),date=el('th',item.due);
    date.scope='row';row.append(date,el('td',amount(item.amount)),el('td',amount(item.available_before)),
      el('td',amount(item.funding_gap)));body.append(row);
  }
  table.append(caption,head,body);
  const region=el('div',undefined,'table-scroll');
  region.tabIndex=0;
  region.setAttribute('role','region');
  region.setAttribute('aria-label',caption.textContent);
  region.append(table);
  return region;
}
function policyTiltEditor(family){
  const details=el('details',undefined,'weekly-rationale');
  details.id='weekly-policy-tilt';
  const heading=el('summary','Research allocation editor');
  const selector=el('select');
  selector.id='weekly-policy-anchor';
  for(const [key,policy] of Object.entries(family.policies)){
    const option=el('option',policy.label);
    option.value=key;
    selector.append(option);
  }
  const label=el('label','Illustrative policy anchor ');
  label.htmlFor=selector.id;
  const rows=el('div'), status=el('p');
  status.setAttribute('role','status');
  const positions=new Map();
  const reserve=el('input');
  reserve.id='weekly-policy-cash-floor';
  reserve.type='number'; reserve.min='0'; reserve.max='100'; reserve.step='any';
  const reserveLabel=el('label','Illustrative cash and bills floor (%) ');
  reserveLabel.htmlFor=reserve.id;
  const validate=()=>{
    const policy=family.policies[selector.value];
    const floor=reserve.valueAsNumber;
    let total=0;
    for(const [bucket,input] of positions){
      const weight=input.valueAsNumber;
      const [min,max]=policy.approved_bands?.[bucket]||[0,1];
      if(!Number.isFinite(weight)||weight<min*100-1e-8||weight>max*100+1e-8){
        status.textContent=`${human(bucket)} must be between ${weeklyPct(min,2)} and ${weeklyPct(max,2)}.`;
        return;
      }
      total+=weight;
    }
    if(!Number.isFinite(floor)||floor<0||floor>100||positions.get('cash_bills').valueAsNumber<floor-1e-8){
      status.textContent='Enter a floor from 0% to 100% and keep cash and bills at or above that floor.';
    }else if(Math.abs(total-100)>1e-8){
      status.textContent=`Weights total ${total.toFixed(2)}%. Enter weights that total 100%.`;
    }else{
      status.textContent='Illustration meets the entered floor and available policy bands. Research only.';
    }
  };
  const reset=()=>{
    const policy=family.policies[selector.value];
    reserve.value=String(Number((policy.weights.cash_bills*100).toFixed(8)));
    for(const [bucket,input] of positions){
      const [min,max]=policy.approved_bands?.[bucket]||[0,1];
      input.min=String(min*100); input.max=String(max*100);
      input.value=String(Number((policy.weights[bucket]*100).toFixed(8)));
    }
    validate();
  };
  for(const bucket of family.bucket_order){
    const wrapper=el('div'), input=el('input');
    input.type='number'; input.step='any'; input.id='weekly-tilt-'+bucket;
    const field=el('label',human(bucket)+' (%) ');
    field.htmlFor=input.id;
    input.addEventListener('input',validate);
    wrapper.append(field,input); rows.append(wrapper);
    positions.set(bucket,input);
  }
  selector.addEventListener('change',reset);
  reserve.addEventListener('input',validate);
  const resetButton=el('button','Reset to anchor','button quiet');
  resetButton.type='button';
  resetButton.addEventListener('click',reset);
  reset();
  details.append(heading,el('p','Explore a hypothetical mix in this tab. Cash and bills are a combined policy bucket. An entered floor does not establish cash available for a dated payment.'),
    label,selector,el('p','Illustrative anchors have no approved tactical bands. The editor uses 0% to 100% where a band is unavailable.'),
    rows,reserveLabel,reserve,resetButton,status);
  return details;
}
let weeklyReviews=[],weeklyReviewContext=null,weeklyReviewDirty=false,weeklyReviewBusy=false,weeklyReviewHistoryAvailable=false;
function renderWeeklyReview(){
  if(!weeklyResearch)return;
  const horizon=$('weekly-horizon').value;
  const revision=weeklyResearch.review_revisions?.[horizon];
  if(revision!==weeklyReviewContext){
    weeklyReviewContext=revision;
    weeklyReviewDirty=false;
  }
  if(weeklyReviewDirty||weeklyReviewBusy)return;
  const saved=weeklyReviews.find(row=>row.recommendation_id===weeklyResearch.research_id+':'+horizon
    &&row.recommendation_revision===revision);
  $('weekly-review-decision').value=saved?.decision||'CHANGES_REQUESTED';
  $('weekly-review-rationale').value=saved?.rationale||'';
  text('weekly-review-status',saved
    ?`Recorded ${human(saved.decision)} · review ${saved.review_id.slice(0,12)} · execution disabled`
    :weeklyReviewHistoryAvailable?'No saved research decision for this revision.':'Saved decision history is unavailable. Reopen this view to retry.');
}
async function renderWeeklyResearch(force=false){
  if (force === true || !weeklyResearch || Date.now()-weeklyFetchedAt > 60000) {
    $('weekly-review-submit').disabled = true;
    $('weekly-pdf').disabled = true;
    weeklyRequest ??= (async () => {
      try {
        const response = await fetch('/api/weekly', {signal: AbortSignal.timeout(15000)});
        if (response.status===429)throw Error('Weekly request limit reached. Wait one minute and reopen this view.');
        if (!response.ok) throw Error('Weekly evidence unavailable');
        weeklyResearch = await response.json();
        weeklyFetchedAt = Date.now();
        weeklyRefreshError = weeklyResearch.retained ? 'Refresh failed · retained published snapshot' : null;
        try{
          const saved=await fetch('/api/review',{signal:AbortSignal.timeout(5000)});
          if(saved.ok){
            weeklyReviews=(await saved.json()).reviews;
            weeklyReviewHistoryAvailable=true;
          }
        }catch(_){/* Weekly research remains available if review history is unreachable. */}
      } catch (error) {
        weeklyRefreshError = 'Refresh failed · retained published snapshot';
        text('weekly-status', error.message?.startsWith('Weekly request limit')?error.message:
          'Verified weekly research is unavailable. Reopen this view to retry. If the problem persists, contact the operator.');
      } finally {
        weeklyRequest = null;
      }
    })();
    await weeklyRequest;
  }
  if(!weeklyResearch)return;
  const mismatchedReview=reviewQueueRevision && weeklyResearch.research_id!==reviewQueueRevision;
  $('weekly-review-submit').disabled=pilotSession.role!=='tester'||weeklyReviewBusy||Boolean(weeklyRefreshError)||Boolean(mismatchedReview);
  renderWeeklyReview();
  $('weekly-pdf').disabled=Boolean(mismatchedReview);
  if(mismatchedReview)text('weekly-review-status','The proposal could not be matched to the review queue. Return to Home and refresh.');
  const research=weeklyResearch,candidate=research.candidates[$('weekly-horizon').value],amount=Number($('weekly-capital').value);
  if(!Number.isFinite(amount)||amount<100||amount>100000000){text('weekly-status','Enter an illustration amount between USD 100 and 100,000,000.');return;}
  text('weekly-status',`${weeklyRefreshError?weeklyRefreshError+' · ':''}${research.stale?'STALE · ':''}Week closed ${research.market_session} · ${research.weekly_observations} weekly observations · Review required · No orders`);
  const summary=$('weekly-summary');summary.replaceChildren();
  try{renderModelReview(research,summary);}catch{ $('weekly-model-lifecycle')?.remove();summary.append(el('p','Model review unavailable. Recalibration blocked.')); }
  renderMatchedTable(research);
  for(const [label,value] of [['Model volatility',weeklyPct(candidate.estimated_volatility,2)],['Holdings',String(candidate.asset_count??candidate.allocations.filter(r=>r.symbol!=='USD_CASH'&&r.weight>0).length)],['Effective holdings',candidate.effective_holdings.toFixed(1)],['Cash',weeklyPct(candidate.group_weights.cash||0,1)],['Holding period',candidate.policy.label]]){const card=el('div',undefined,'reference-metric');card.append(el('span',label),el('strong',value));summary.append(card);}
  const strategy=$('weekly-strategy-mix');strategy.replaceChildren();if(candidate.strategy_mix){for(const [name,weight] of Object.entries(candidate.strategy_mix)){const card=el('div',undefined,'reference-metric');card.append(el('span',human(name)),el('strong',weeklyPct(weight,2)));strategy.append(card);}strategy.append(el('p',candidate.strategy_note,'small muted'));}
  const bars=$('weekly-bars');bars.replaceChildren();for(const [group,weight] of Object.entries(candidate.group_weights)){const row=el('div',undefined,'weekly-bar-row'),meter=el('progress');meter.max=1;meter.value=weight;meter.setAttribute('aria-label',`${human(group)} ${weeklyPct(weight,1)}`);row.append(el('span',human(group)),meter,el('strong',weeklyPct(weight,1)));bars.append(row);}
  const holdings=$('weekly-holdings');holdings.replaceChildren();for(const row of candidate.allocations){const tr=el('tr');for(const value of [row.symbol,weeklyPct(row.weight,2),`$${(amount*row.weight).toLocaleString(undefined,{maximumFractionDigits:0})}`,weeklyPct(row.risk_share,2),row.region])tr.append(el('td',value));const rationale=el('td'),details=el('details',undefined,'weekly-rationale');details.append(el('summary','Why this asset'),el('p',row.justification));rationale.append(details);tr.append(rationale);holdings.append(tr);}
  const projections=$('weekly-projections');projections.replaceChildren();for(const [key,label] of [['4','Month · 4 weeks'],['13','Quarter · 13 weeks'],['52','Year · 52 weeks'],['156','3 years · 156 weeks']]){const p=candidate.projections[key],tr=el('tr');for(const value of [label,weeklyPct(p.p05_return,2),weeklyPct(p.median_return,2),weeklyPct(p.p95_return,2),`$${(amount*(1+p.median_return)).toLocaleString(undefined,{maximumFractionDigits:0})}`,weeklyPct(p.loss_frequency,1),weeklyPct(p.p95_drawdown,2)])tr.append(el('td',value));projections.append(tr);}
  const evidence=$('weekly-evidence'),r=candidate.replay,previousEditor=$('weekly-policy-tilt');
  const samePolicyEditor=previousEditor?.dataset.configuration===research.investment_foundations?.strategic_family.configuration_id;
  const committeeWasOpen=$('weekly-investment-foundations')?.open===true;
  evidence.replaceChildren();evidence.append(el('p',`Causal replay · zero-yield cash sensitivity · ${r.weeks} weeks · return ${weeklyPct(r.total_return,2)} · volatility ${weeklyPct(r.annualized_volatility,2)} · weekly-close drawdown ${weeklyPct(r.max_drawdown,2)}.`),el('p',`${r.timing}. ${r.note}.`,'small muted'),el('p',`Worst observed fixed-weight quarter: ${weeklyPct(candidate.historical_static_stress.return_13w,2)} ending ${candidate.historical_static_stress.end}. Before fees; in-sample diagnostic.`));evidence.append(el('p',`Same-period 60% SPY / 40% IEF: return ${weeklyPct(candidate.baseline_60_40.total_return,2)} · drawdown ${weeklyPct(candidate.baseline_60_40.max_drawdown,2)} · same costs and execution timing · zero cash yield.`));for(const [label,value] of Object.entries(candidate.declared_shocks))evidence.append(el('p',`${label}: ${weeklyPct(value,2)} · hypothetical group shocks, before fees.`));
  if(candidate.mandate_benchmarks){
    const benchmarks=candidate.mandate_benchmarks;
    const details=el('details',undefined,'weekly-rationale');
    details.append(el('summary','Dated cash and mandate benchmarks'),el('p',benchmarks.method),
      ...benchmarks.display_lines.map(line=>el('p',line)));
    const matchedReturn=label=>benchmarks.rows?.find(row=>
      row.label===label&&row.status==='HISTORICAL_DIAGNOSTIC')?.result?.total_return;
    const candidateReturn=matchedReturn('Candidate');
    const cashReturn=matchedReturn('USD cash proxy');
    if(Number.isFinite(candidateReturn)&&Number.isFinite(cashReturn)){
      const spread=(candidateReturn-cashReturn)*10000;
      details.append(el('p',`Candidate minus cash proxy · ${spread.toFixed(2)} bps from the archived returns before display rounding.`));
    }
    const ledger=benchmarks.rows?.find(row=>row.label==='Candidate'&&row.status==='HISTORICAL_DIAGNOSTIC')?.result;
    const terms=[ledger?.invested_pnl,ledger?.cash_interest,ledger?.trading_costs];
    if([candidateReturn,cashReturn,...terms].every(Number.isFinite)&&terms[2]>=0&&
       Math.abs(terms[0]+terms[1]-terms[2]-candidateReturn)<1e-8){
      const panel=el('section',undefined,'weekly-rationale');
      panel.append(el('h4','Net return with dated cash · historical research'),
        el('p',weeklyPct(candidateReturn,2)+' net · '+((candidateReturn-cashReturn)*10000).toFixed(2)+' bp versus USD cash proxy'));
      for(const row of benchmarks.rows.slice(2)){
        if(row.status==='HISTORICAL_DIAGNOSTIC'&&Number.isFinite(row.result?.total_return)){
          panel.append(el('p',((candidateReturn-row.result.total_return)*10000).toFixed(2)+' bp versus '+row.label));
        }
      }
      const scale=Math.max(...terms.map(Math.abs),1e-12);
      ['Invested assets','Cash interest','Trading costs'].forEach((label,i)=>{
        const value=i===2?-terms[i]:terms[i];
        const line=el('p',label+' '+(value>0?'+':'')+(100*value).toFixed(3)+' pp ');
        const bar=el('meter');
        bar.min=0;bar.max=scale;bar.value=Math.abs(value);
        bar.setAttribute('aria-hidden','true');
        line.append(bar);panel.append(line);
      });
      panel.append(el('p','Bars show contribution size relative to the largest component. Signed percentage points sum to net return before rounding. Cash uses a historical proxy, not an account quote.','small muted'));
      evidence.prepend(panel);
    }else{
      evidence.prepend(el('p','Dated cash comparison unavailable. Check the underlying return and cost ledger.'));
    }
    evidence.append(details);
  }
  if(candidate.mandate_checks){
    const checks=el('details',undefined,'weekly-rationale');
    checks.append(el('summary','Portfolio mandate checks'),
      ...candidate.mandate_checks.display_lines.map(line=>el('p',line)));
    evidence.append(checks);
  }
  const globalPolicies=research.global_research_policies;
  if(globalPolicies){
    const details=el('details',undefined,'weekly-rationale');
    details.append(el('summary','Global mandate research'));
    if(globalPolicies.status==='RESEARCH_ONLY'){
      details.append(el('p',globalPolicies.funding_rule),
        el('p','Illustrative allocations. Independent institutional approval is required.'));
      for(const [name,policy] of Object.entries(globalPolicies.policies)){
        details.append(el('h4',human(name)));
        const allocation=Object.entries(policy).filter(([,weight])=>Number(weight)>0)
          .map(([asset,weight])=>(asset==='cash_bills'?'Cash and bills':human(asset))+' '+weeklyPct(Number(weight),0));
        details.append(el('p',allocation.join(' · ')));
      }
      details.append(el('h4','Growth equity regional weights'),
        el('p',Object.entries(globalPolicies.growth_equity_regions)
          .map(([region,weight])=>(region==='europe_including_uk'?'Europe including UK':human(region))+' '+weeklyPct(Number(weight),0)).join(' · ')),
        el('p','Weights shown as shares of total capital. Reviewed holdings and mandate evidence are pending.'));
      details.append(el('h4','Private multi-goal alternative'),
        el('p','Apply these targets only to surplus after funding. Choose this mix separately from private growth.'));
      for(const [name,band] of Object.entries(globalPolicies.private_multi_goal)){
        details.append(el('p',human(name)+' · target '+weeklyPct(Number(band.target),0)+
          ' · range '+weeklyPct(Number(band.min),0)+'–'+weeklyPct(Number(band.max),0)));
      }
      details.append(el('p','General public institutions and pension funds require separate mandate terms.'));
    }else{
      details.append(el('p','The global research policy configuration is unavailable.'));
    }
    evidence.append(details);
  }
  if(research.strategy_controls){
    const details=el('details',undefined,'weekly-rationale');
    details.id='weekly-strategy-controls';
    details.append(el('summary','Strategy controls and research evidence'));
    for(const [name,row] of Object.entries(research.strategy_controls)){
      details.append(el('h4',human(name)),el('p',row.role),
        el('p','Primary control: '+human(row.primary_control)+'. '+row.rule));
      if(row.secondary_control)details.append(el('p','Secondary control: '+human(row.secondary_control)+'.'));
      if(row.details.length)for(const line of row.details)details.append(el('p',line));
      else details.append(el('p','Source-matched challenge evidence is unavailable for this weekly snapshot.'));
    }
    evidence.append(details);
  }
  if(research.investment_foundations){
    const foundations=research.investment_foundations;
    const committee=el('details',undefined,'weekly-rationale');
    committee.id='weekly-investment-foundations';
    committee.open=committeeWasOpen;
    committee.append(el('summary','Strategic policy and funding research'),
      el('p','Illustrative strategic anchors. Client policy, independent review and execution approval are separate.'),
      el('p','Mandate · '+human(foundations.mandate.status)+'. Approval · '+human(foundations.governance.status)+'.'));
    const gates=el('ul');
    gates.setAttribute('aria-label','Committee evidence gates');
    for(const [gate,status] of Object.entries(foundations.governance.gates)){
      gates.append(el('li',human(gate)+' · '+human(status)));
    }
    committee.append(gates,el('p',`Research revision ${research.research_id} · weekly close ${research.market_session}.`,'small muted'));
    for(const blocker of foundations.mandate.blockers||[]){
      committee.append(el('p',human(blocker)+'.','small muted'));
    }
    const table=el('table'),head=el('thead'),header=el('tr'),body=el('tbody');
    table.setAttribute('aria-label','Illustrative strategic allocation by asset class');
    for(const label of ['Policy',...foundations.strategic_family.bucket_order.map(human)]){
      const cell=el('th',label);cell.scope='col';header.append(cell);
    }
    head.append(header);
    for(const row of Object.values(foundations.strategic_family.policies)){
      const tr=el('tr'),label=el('th',row.label);label.scope='row';tr.append(label);
      for(const bucket of foundations.strategic_family.bucket_order)tr.append(el('td',weeklyPct(row.weights[bucket],0)));
      body.append(tr);
    }
    table.append(head,body);const tableWrap=el('div',undefined,'table-scroll');
    tableWrap.tabIndex=0;
    tableWrap.setAttribute('role','region');
    tableWrap.setAttribute('aria-label','Strategic allocation table scroll area');
    tableWrap.append(table);committee.append(tableWrap);
    const editor=samePolicyEditor?previousEditor:policyTiltEditor(foundations.strategic_family);
    editor.dataset.configuration=foundations.strategic_family.configuration_id;
    committee.append(editor);
    const horizon=$('weekly-horizon').value;
    const diagnosis=foundations.convergence[horizon];
    if(diagnosis){
      const incumbent=diagnosis.legacy;
      committee.append(el('p','Incumbent estimated cash '+weeklyPct(incumbent.cash,2)+
        ' · equity '+weeklyPct(incumbent.equity,2)+' · annual model volatility '+weeklyPct(incumbent.annual_volatility,2)+'.'));
      for(const key of ['unshrunk','dated_cash_opportunity']){
        const arm=diagnosis[key];
        committee.append(el('p',human(key)+' · '+(arm.feasible ?
          'cash '+weeklyPct(arm.cash,2)+' · equity '+weeklyPct(arm.equity,2)+' · annual model volatility '+weeklyPct(arm.annual_volatility,2):
          human(arm.status))+'.'));
      }
    }
    if(foundations.sourced_funding){
      for(const [method,result] of Object.entries(foundations.sourced_funding)){
        committee.append(el('p',human(method)+' · '+human(result.status)+'.'));
        for(const [currency,account] of Object.entries(result.accounts)){
          const opening=account.additional_opening_cash===null?'Unavailable':currency+' '+account.additional_opening_cash.toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});
          committee.append(el('p',currency+' · additional opening cash '+opening+
            ' · first unfunded payment '+(account.first_unfunded_payment||'none recorded')+'.'),
            weeklyFundingTimeline(account,currency,method));
        }
      }
    }else committee.append(el('p','Sourced funding unavailable. Supply a complete mandate and dated account evidence.'));
    const surplus=foundations.surplus_candidate;
    if(surplus){
      committee.append(el('p','Discretionary sleeve · '+human(surplus.status)+
        (surplus.reason?' · '+human(surplus.reason):' · '+human(surplus.objective))+'.'));
      if(surplus.weights)for(const [instrument,weight] of Object.entries(surplus.weights)){
        committee.append(el('p',instrument+' · '+weeklyPct(weight,2)));
      }
    }
    const institutional=foundations.institutional_review;
    if(institutional){
      committee.append(el('p','Institutional capacity and risk budgets · '+human(institutional.status)+'.'));
      if(institutional.capacity)committee.append(el('p','Capacity · '+human(institutional.capacity.status)+
        ' · '+institutional.capacity.currency+' · risk budgets · '+human(institutional.risk_budget.status)+'.'));
    }
    const sensitivity=foundations.medium_cash_sensitivity;
    if(horizon==='medium'&&sensitivity.cases){
      committee.append(el('p','Dated cash carry sensitivity. Hypothetical paths at 40 bps with a one-week entry delay.'));
      for(const [name,row] of Object.entries(sensitivity.cases)){
        committee.append(el('p',human(name)+' · simulated shortfall frequency '+weeklyPct(row.frequency,2)+
          ' · median funding ratio '+weeklyPct(row.terminal_funding_ratios.p50,2)+'.'));
      }
    }
    evidence.append(committee);
  }
  if(research.growth_policy_research&&$('weekly-horizon').value==='long'){
    const growth=research.growth_policy_research;
    const details=el('details',undefined,'weekly-rationale');
    details.id='weekly-growth-policy-research';
    details.append(el('summary','Growth & Resilience reconstruction'));
    if(growth.comparisons){
      details.append(el('p',growth.method),
        el('p',`Common history ${growth.start} to ${growth.end} · ${growth.sessions} sessions.`));
      for(const [cashBasis,costs] of Object.entries(growth.comparisons)){
        for(const [bps,rows] of Object.entries(costs)){
          details.append(el('h4',human(cashBasis)+' · '+bps+' bps'));
          for(const [label,row] of Object.entries(rows)){
            details.append(el('p',`${label} · CAGR ${weeklyPct(row.cagr,2)} · volatility ${weeklyPct(row.volatility,2)} · max drawdown ${weeklyPct(row.max_drawdown,2)}`));
            for(const [control,paired] of Object.entries(row.paired_uncertainty||{})){
              const intervals=Object.entries(paired.block_intervals).map(([block,band])=>
                band.lower==null ? `${block} sessions · insufficient history` :
                  `${block} sessions · ${weeklyPct(band.lower,2)} to ${weeklyPct(band.upper,2)}`);
              details.append(el('p',`Versus ${control} · annualized net difference ${weeklyPct(paired.observed_annualized_difference,2)} · 95% historical intervals by block length · ${intervals.join(' | ')}.`));
              details.append(el('p',paired.method,'small muted'));
            }
          }
        }
      }
      details.append(el('p','Carry, risky profit and loss, and modeled trading costs below use starting capital as their denominator.'));
      for(const [basis, costs] of Object.entries(growth.comparisons)){
        for(const [bps,rows] of Object.entries(costs)){
          const row=rows['Reconstructed Growth & Resilience'];
          if(!row)continue;
          details.append(el('p',`${human(basis)} · ${bps} bps · cash carry ${weeklyPct(row.cash_carry_as_initial_capital,2)} · risky profit and loss ${weeklyPct(row.risky_pnl_as_initial_capital,2)} · modeled trading costs ${weeklyPct(row.cost_pct_initial_capital,2)}.`));
        }
      }
      details.append(el('p','Reviewed factor and currency attribution are unavailable for this report.','small muted'));
      for(const warning of growth.limitations)details.append(el('p',warning,'small muted'));
    }else details.append(el('p',human(growth.status)+'.'));
    evidence.append(details);
  }
  const method=$('weekly-method');method.replaceChildren(el('p',research.methodology));for(const warning of research.limitations)method.append(el('p',warning,'small muted'));method.append(el('p',`Research ID ${research.research_id}`,'small muted'));
}
$('weekly-horizon').addEventListener('change',renderWeeklyResearch);$('weekly-capital').addEventListener('input',renderWeeklyResearch);
$('weekly-pdf').addEventListener('click',async()=>{if(!weeklyResearch)return;try{const response=await fetch('/api/weekly/pdf/'+weeklyResearch.research_id);if(!response.ok)throw Error();const url=URL.createObjectURL(await response.blob()),a=el('a');a.href=url;a.download='weekly-portfolio-research.pdf';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}catch(_){text('weekly-status','Verified PDF unavailable. Retry after the weekly job completes.');}});
$('weekly-json').addEventListener('click',()=>{if(!weeklyResearch)return;const url=URL.createObjectURL(new Blob([JSON.stringify(weeklyResearch,null,2)],{type:'application/json'})),a=el('a');a.href=url;a.download='weekly-portfolio-research.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});

for(const id of ['weekly-review-rationale','weekly-review-decision']){
  $(id).addEventListener('input',()=>{weeklyReviewDirty=true;});
}
$('weekly-review-submit').addEventListener('click',async()=>{
  if(weeklyReviewBusy||!weeklyResearch||weeklyRefreshError||pilotSession.role!=='tester'
      ||(reviewQueueRevision&&weeklyResearch.research_id!==reviewQueueRevision))return;
  const horizon=$('weekly-horizon').value,rationale=$('weekly-review-rationale').value.trim();
  const revision=weeklyResearch.review_revisions[horizon];
  if(rationale.length<10||rationale.length>2000){
    text('weekly-review-status','Enter a rationale between 10 and 2,000 characters.');
    return;
  }
  weeklyReviewBusy=true;
  $('weekly-review-submit').disabled=true;
  try{
    const response=await fetch('/api/review',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({research_id:weeklyResearch.research_id,horizon,decision:$('weekly-review-decision').value,
        rationale,expected_revision:revision}),signal:AbortSignal.timeout(20000)});
    const result=await response.json();
    if(!response.ok)throw Error(result.error||'Review unavailable');
    weeklyReviews=[result,...weeklyReviews.filter(row=>row.review_id!==result.review_id)];
    if(weeklyReviewContext===revision)weeklyReviewDirty=false;
    document.dispatchEvent(new CustomEvent('regime:review-recorded'));
  }catch(error){
    if(weeklyReviewContext===revision){
      weeklyReviewDirty=true;
      text('weekly-review-status',error.message||'Review unavailable; retry after verifying the current revision.');
    }
  }finally{
    weeklyReviewBusy=false;
    renderWeeklyResearch();
  }
});
if(typeof pilotSession!=='undefined'&&pilotSession.role!=='tester'){$('weekly-review-submit').disabled=true;$('weekly-review-rationale').disabled=true;$('weekly-review-decision').disabled=true;}

setInterval(()=>{if(!document.hidden&&location.hash==='#weekly')renderWeeklyResearch();},60000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&location.hash==='#weekly')renderWeeklyResearch();});

if(typeof pilotSession!=='undefined' && pilotSession.role==='tester' && $('funding-panel')){
  $('funding-panel').hidden=false;
  const field=name=>$('funding-'+name);
  let snapshot=null;
  let bufferDays=0;
  let reference=null;
  // Saved receipts sort object keys. Preserve schedule order, ignore object insertion order.
  function sameInput(x,y){
    if(x===y)return true;
    if(!x||!y||typeof x!=='object'||typeof y!=='object'||Array.isArray(x)!==Array.isArray(y))return false;
    const keys=Object.keys(x);
    return keys.length===Object.keys(y).length&&keys.every(key=>Object.hasOwn(y,key)&&sameInput(x[key],y[key]));
  }
  function comparePlans(){
    const box=field('comparison');
    box.replaceChildren();
    field('unpin').hidden=!reference;
    if(!reference)return;
    const label=item=>(item.inputs.name||human(item.inputs.mandate))+' · '+item.inputs.as_of.slice(0,10)+' · '+item.revision.slice(0,8);
    box.append(el('p','Reference · '+label(reference)));
    if(!snapshot||snapshot.revision===reference.revision)return;
    box.append(el('p','Current · '+label(snapshot)));
    const a=reference.plan,b=snapshot.plan;
    if(a.status!=='ILLUSTRATIVE_SURPLUS_ONLY'||b.status!=='ILLUSTRATIVE_SURPLUS_ONLY'){
      box.append(el('p','Comparison requires two funded plans with allocation policies.'));
      return;
    }
    const sameBasis=['mandate','multi_goal','as_of','profile','cash_accounts','obligations','settlement_buffer_days']
      .every(key=>sameInput(reference.inputs[key],snapshot.inputs[key]));
    if(!sameBasis)box.append(el('p','Rebalancing unavailable. Keep the mandate, profile, balances, dates and commitments unchanged.'));
    else{
      box.append(el('h4','Illustrative rebalancing review'),
        el('p','From the pinned allocation to the current target. These are hypothetical sleeve changes before fees and taxes. Confirm holdings, prices, costs and account eligibility before any decision. No orders.'));
      for(const [code,x] of Object.entries(a.allocations)){
        const y=b.allocations[code],scale=code==='UGX'?1:100;
        const amount=units=>code+' '+(units/scale).toFixed(scale===1?0:2);
        const changes=Object.keys(x).map(key=>[key,Math.round(Number(y?.[key])*scale)-Math.round(Number(x[key])*scale)]);
        if(!y||Object.keys(x).length!==Object.keys(y).length||changes.some(([,n])=>!Number.isSafeInteger(n))||
          changes.reduce((sum,[,n])=>sum+n,0)!==0){
          box.append(el('p',code+' · Incompatible allocations. Review both plans.'));continue;
        }
        const moved=changes.reduce((sum,[,n])=>sum+Math.max(n,0),0);
        box.append(el('p',moved?'Capital shifted once · '+amount(moved):code+' · No allocation change.'));
        for(const [key,n] of changes)if(n)box.append(el('p',(n>0?'Increase ':'Reduce ')+human(key)+' · '+amount(Math.abs(n))));
      }
    }
    const table=el('table'),head=el('thead'),row=el('tr'),body=el('tbody');
    for(const title of ['Currency and sleeve','Reference','Current','Change']){
      const th=el('th',title);th.scope='col';row.append(th);
    }
    head.append(row);
    table.append(el('caption','Discretionary amounts by currency. Change includes differences in capital and commitments.'),head,body);
    for(const code of new Set([...Object.keys(a.allocations),...Object.keys(b.allocations)])){
      const x=a.allocations[code]||{},y=b.allocations[code]||{};
      for(const key of new Set([...Object.keys(x),...Object.keys(y)])){
        const tr=el('tr'),th=el('th',code+' · '+human(key));th.scope='row';
        const scale=code==='UGX'?1:100;
        const change=key in x&&key in y?((Math.round(Number(y[key])*scale)-Math.round(Number(x[key])*scale))/scale).toFixed(scale===1?0:2):'—';
        tr.append(th,el('td',x[key]??'—'),el('td',y[key]??'—'),el('td',change));body.append(tr);
      }
    }
    const wrap=el('div');wrap.className='table-scroll';wrap.tabIndex=0;
    wrap.append(table);box.append(wrap);
  }
  field('pin').onclick=()=>{reference=snapshot;comparePlans();};
  field('unpin').onclick=()=>{reference=null;comparePlans();};
  function renderEditor(saved){
    const box=field('editor'),method=field('method').value;
    box.replaceChildren();
    if(method==='policy')return;
    const config=weeklyResearch?.global_research_policies,mandate=field('mandate').value;
    const multi=mandate==='multi';
    const base=multi?config?.private_multi_goal:config?.policies?.[config?.mandates?.[mandate]];
    if(!base){box.append(el('p','A configured research policy is required.'));return;}
    box.append(el('p','Percent of surplus. Set both limits to zero to exclude a sleeve. The closest mix minimizes squared distance to policy in 0.01% steps. No return forecast is used.'));
    for(const [key,value] of Object.entries(base)){
      const group=el('fieldset');group.dataset.sleeve=key;
      const weight=Math.round(Number(multi?value.target:value)*10000);
      group.append(el('legend',human(key)+' · policy '+weight/100+'%'));
      const defaults={min:multi?Math.round(Number(value.min)*10000):0,max:multi?Math.round(Number(value.max)*10000):(weight?10000:0)};
      if(method==='manual')defaults.weight=weight;
      for(const [kind,bps] of Object.entries(defaults)){
        const input=el('input');input.type='number';input.required=true;
        input.min='0';input.max='100';input.step='0.01';input.dataset.kind=kind;
        input.id='funding-'+key+'-'+kind;input.value=String((saved?.rows[key]?.[kind]??bps)/100);
        const label=el('label',human(kind)+' %');label.htmlFor=input.id;
        label.append(input);group.append(label);
      }
      box.append(group);
    }
  }
  for(const name of ['method','mandate'])field(name).onchange=()=>{clearFunding();renderEditor();};
  function editorInputs(){
    const method=field('method').value;
    if(method==='policy')return {};
    const rows={};
    for(const group of field('editor').querySelectorAll('fieldset')){
      const row={};
      for(const input of group.querySelectorAll('input')){
        if(!/^\d+(?:\.\d{1,2})?$/.test(input.value))throw Error('Use percentages with at most two decimal places.');
        row[input.dataset.kind]=Math.round(Number(input.value)*100);
      }
      rows[group.dataset.sleeve]=row;
    }
    return {editor:{method,rows}};
  }
  let sequence=0;
  function clearFunding(){
    sequence++;
    snapshot=null;
    comparePlans();
    field('pin').disabled=field('copy').disabled=field('save').disabled=field('export').disabled=true;
    field('results').replaceChildren();
    field('status').textContent='';
  }
  function lines(name){
    return field(name).value.split(/\r?\n/).filter(line=>line.trim()).map(line=>{
      const cells=line.split(',').map(cell=>cell.trim());
      if(cells.length!==3||cells.some(cell=>!cell))throw Error('Use three comma-separated values per line.');
      return cells;
    });
  }
  function cashAmount(code,text){
    const pattern=code==='UGX'?/^\d+$/:/^\d+(?:\.\d{1,2})?$/;
    if(!pattern.test(text)||Number(text)>1e12)throw Error('Use plain amounts up to one trillion, whole UGX or at most two decimal places for USD, EUR and GBP.');
    return Number(text);
  }
  function showProfile(){
    const enabled=Boolean(field('objective').value);
    field('profile').hidden=!enabled;
    for(const key of ['months','loss','base'])field(key).disabled=!enabled;
    for(const key of ['months','loss','name'])field(key).required=enabled;
  }
  field('objective').onchange=()=>{showProfile();clearFunding();};
  showProfile();
  function fundingInputs(){
    const accounts={};
    for(const [code,balance,reserve] of lines('cash')){
      if(!/^[A-Z]{3}$/.test(code)||Object.hasOwn(accounts,code))throw Error('Use one row per currency, with a three-letter uppercase code.');
      accounts[code]={opening_cash:cashAmount(code,balance),reserve:cashAmount(code,reserve)};
    }
    const selected=field('mandate').value;
    const name=field('name').value.trim();
    const tags=field('tags').value.split(',').map(tag=>tag.trim()).filter(Boolean);
    const objective=field('objective').value;
    const profile={objective,base_currency:field('base').value,horizon_months:field('months').valueAsNumber,
      loss_limit_bps:Math.round(field('loss').valueAsNumber*100)};
    if(objective&&(!name||!Number.isSafeInteger(profile.horizon_months)||!/^\d+(?:\.\d{1,2})?$/.test(field('loss').value)))
      throw Error('Name the profile and use whole months and a loss percentage to two decimal places.');
    return {...(objective?{profile}:{}),...editorInputs(),...(tags.length?{tags}:{}),...(name?{name}:{}),mandate:selected==='multi'?'private_investor':selected,multi_goal:selected==='multi',
      as_of:field('date').value+'T00:00:00+00:00',cash_accounts:accounts,settlement_buffer_days:bufferDays,
      obligations:lines('due').map(([currency,due,value])=>({currency,due,amount:cashAmount(currency,value)}))};
  }
  async function fundingAction(action){
    const previous=snapshot;
    clearFunding();
    const ticket=sequence;
    try{
      const payload={action};
      if(action==='preview')payload.inputs=fundingInputs();
      if(action==='save')Object.assign(payload,{inputs:previous.inputs,revision:previous.revision});
      if(action==='open')payload.revision=field('id').value.trim();
      const response=await fetch('/api/funding',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify(payload),signal:AbortSignal.timeout(15000)});
      const result=await response.json();
      if(sequence!==ticket)return;
      if(!response.ok)throw Error(result.error||'Funding request failed.');
      const {inputs,plan}=result;
      if(action==='open'){
        bufferDays=inputs.settlement_buffer_days;
        field('name').value=inputs.name||'';
        field('objective').value=inputs.profile?.objective||'';
        field('base').value=inputs.profile?.base_currency||'USD';
        field('months').value=inputs.profile?.horizon_months??'';
        field('loss').value=inputs.profile?inputs.profile.loss_limit_bps/100:'';
        showProfile();
        field('mandate').value=inputs.multi_goal?'multi':inputs.mandate;
        field('tags').value=(inputs.tags||[]).join(', ');
        field('method').value=inputs.editor?.method||'policy';
        renderEditor(inputs.editor);
        field('date').value=inputs.as_of.slice(0,10);
        field('cash').value=Object.entries(inputs.cash_accounts).map(([code,row])=>[code,row.opening_cash,row.reserve].join(', ')).join('\n');
        field('due').value=inputs.obligations.map(row=>[row.currency,row.due,row.amount].join(', ')).join('\n');
      }
      field('status').textContent=(result.saved_at?'Saved '+result.saved_at+' · ':'Preview · ')+human(plan.status);
      if(result.saved_at)field('id').value=result.revision;
      for(const [code,row] of Object.entries(plan.funding.accounts)){
        const box=field('results');
        box.append(el('h4',code+' · '+human(row.status)),
          el('p','Reserve '+(inputs.cash_accounts[code]?.reserve??'unknown')+' · cash after commitments '+(row.discretionary_cash??'unknown')+
          ' · coverage '+(row.funded_ratio==null?'unavailable':weeklyPct(row.funded_ratio,2))));
        for(const due of row.schedule)box.append(el('p',due.due+' · due '+due.amount+' · available '+(due.available_before??'unknown')+' · gap '+(due.funding_gap??'unknown')));
        for(const [name,value] of Object.entries(plan.allocations[code]||{})){
          const target=plan.research_weights?.[name];
          const weight=target==null?'':' · target '+weeklyPct(Number(target),2);
          box.append(el('p',human(name)+' · '+code+' '+value+weight));
        }
      }
      snapshot=result;
      field('pin').disabled=false;
      comparePlans();
      field('save').disabled=Boolean(result.saved_at);
      field('copy').disabled=field('export').disabled=false;
    }catch(error){if(ticket===sequence)field('status').textContent=error.message;}
  }
  field('form').addEventListener('input',clearFunding);
  field('form').addEventListener('submit',event=>{event.preventDefault();fundingAction('preview');});
  field('save').onclick=()=>fundingAction('save');
  field('copy').onclick=()=>{
    if(!snapshot)return;
    clearFunding();
    field('id').value=field('history').value='';
    field('name').value=('Copy of '+(field('name').value||'research plan')).slice(0,80);
    field('name').focus();
    field('status').textContent='New draft. Review inputs and preview before saving. Existing versions are unchanged.';
  };
  field('open').onclick=()=>fundingAction('open');
  field('history').onchange=()=>{field('id').value=field('history').value;};
  field('list').onclick=async()=>{
    field('list').disabled=true;
    try{
      const response=await fetch('/api/funding',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({action:'list'}),signal:AbortSignal.timeout(15000)});
      if(!response.ok)throw Error('Saved plans unavailable. Check your session and retry.');
      const {records,unavailable}=await response.json();
      field('history').replaceChildren(new Option('Select a saved plan',''));
      for(const row of records){
        field('history').add(new Option(row.name+(row.tags?.length?' ['+row.tags.join(', ')+']':'')+' · '+row.saved_at.slice(0,16)+' UTC · '+row.revision.slice(0,8),row.revision));
      }
      field('status').textContent=records.length+' saved versions · '+unavailable+' unavailable. Select a version and choose Reopen revision.';
    }catch(error){field('status').textContent=error.message;}
    finally{field('list').disabled=false;}
  };
  field('export').onclick=()=>{
    if(!snapshot)return;
    const link=el('a');
    link.href=URL.createObjectURL(new Blob([JSON.stringify(snapshot,null,2)],{type:'application/json'}));
    link.download='funding-'+snapshot.revision+'.json';
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),1000);
  };
}

if(typeof pilotSession!=='undefined' && pilotSession.role==='tester' && $('paper-history')){
  const panel=$('paper-history'),status=$('paper-history-status'),box=$('paper-history-results');
  const refresh=$('paper-history-refresh'),download=$('paper-history-export');
  let current=null;
  panel.hidden=false;
  async function loadHistory(){
    if(refresh.disabled)return;
    current=null;
    refresh.disabled=download.disabled=true;
    box.replaceChildren();
    status.textContent='Checking recorded closes…';
    try{
      const response=await fetch('/api/paper-history',{cache:'no-store',signal:AbortSignal.timeout(15000)});
      if(!response.ok)throw Error('Paper history could not be verified. Retry or contact the operator.');
      const raw=await response.text();
      const report=JSON.parse(raw);
      if(report.status!=='OBSERVED_PAPER_HISTORY'){
        const messages={
          NO_ASSIGNED_PAPER_HISTORY:'No paper account is assigned to this profile.',
          INSUFFICIENT_OBSERVED_CLOSES:'Paper account assigned · '+report.base_currency+' · '+report.observations+' recorded closes. At least two recorded closes are required. No return has been calculated.',
          MISSING_FLOW_DATE_VALUATION:'A cash flow has no matching closing valuation.',
          UNCLASSIFIED_JOURNAL_MOVEMENT:'A journal movement needs classification before returns can be calculated.'
        };
        status.textContent=messages[report.status]||'Performance unavailable · '+human(report.status);
        return;
      }
      const percent=value=>value==null?'Unavailable':weeklyPct(Number(value),2);
      status.textContent=report.start+' to '+report.end+' · '+report.observations+' closes · '+report.base_currency+' · Paper only';
      for(const [label,key] of [['Net time-weighted return','time_weighted_return'],['Before recorded costs and withholding','return_before_recorded_costs_and_withholding'],
        ['Annualised time-weighted return','annualized_time_weighted_return'],['Annual money-weighted return','annual_money_weighted_return'],
        ['Maximum observed drawdown','observed_max_drawdown'],['Current observed drawdown','observed_current_drawdown'],
        ['Benchmark return','benchmark_return'],['Active return','active_return'],['Inflation-adjusted return','real_return']]){
        box.append(el('p',label+' · '+percent(report[key])));
      }
      if(report.irr_status!=='SOLVED')box.append(el('p','Money-weighted return unavailable · '+human(report.irr_status)));
      for(const [kind,title] of [['benchmark','Benchmark'],['inflation','Inflation index']]){
        const reference=report.references[kind];
        if(!reference){
          box.append(el('p',title+' unavailable · matching dated observations are required.'));
          continue;
        }
        const start=reference.observations[report.start],end=reference.observations[report.end];
        box.append(el('p',title+' · '+reference.index_id+' · '+reference.source+' · '+reference.currency+
          ' · '+start.level+' to '+end.level+' · published '+start.published_at+' and '+end.published_at));
      }
      const table=el('table'),head=el('thead'),row=el('tr'),body=el('tbody');
      for(const label of ['Close','External cash','Local result including income and costs','FX effect','Net gain','Net return']){
        const th=el('th',label);th.scope='col';row.append(th);
      }
      head.append(row);
      table.append(el('caption','Recorded periods · '+report.base_currency),head,body);
      for(const period of report.periods){
        const tr=el('tr'),th=el('th',period.end);th.scope='row';tr.append(th);
        for(const key of ['external_flow','local_result_at_closing_fx','opening_balance_fx_effect','net_gain'])tr.append(el('td',period[key]));
        tr.append(el('td',percent(period.net_return)));body.append(tr);
      }
      const wrap=el('div');wrap.className='table-scroll';wrap.tabIndex=0;
      wrap.append(table);box.append(wrap);
      current={raw,sha:report.report_sha256};download.disabled=false;
    }catch(error){status.textContent=error.message;}
    finally{refresh.disabled=false;}
  }
  panel.ontoggle=()=>{if(panel.open)loadHistory();};
  refresh.onclick=loadHistory;
  download.onclick=()=>{
    if(!current)return;
    const link=el('a');
    link.href=URL.createObjectURL(new Blob([current.raw],{type:'application/json'}));
    link.download='paper-performance-'+current.sha+'.json';
    link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
  };
}

function renderMatchedTable(research){
  const panel=$('matched-comparison'),bodyNode=$('weekly-comparison');
  panel.replaceChildren();
  panel.append(el('summary','Compare weekly portfolios · net of trading costs'));
  const wrap=el('div',undefined,'table-scroll');
  wrap.tabIndex=0;wrap.setAttribute('role','region');wrap.setAttribute('aria-label','Matched historical results');
  const table=el('table'),thead=el('thead'),headers=el('tr'),body=bodyNode;
  body.replaceChildren();
  const labels=['Portfolio','Assets','Model volatility','Zero-yield return','Zero-yield drawdown','Net return','vs cash (bp)','vs policy (bp)','Annual volatility','Drawdown','Weekly ES','Trading costs','Target cash','Reference'];
  for(const name of labels){const cell=el('th',name);cell.scope='col';headers.append(cell);}
  thead.append(headers);
  table.append(el('caption','Historical USD replay through '+research.market_session+' · matched weeks only'),thead,body);
  const csv=[labels];
  const fmt=n=>Number.isFinite(n)?weeklyPct(n,2):'Missing evidence';
  let weeks=null;
  for(const key of ['short','medium','long','aggregate']){
    const c=research.candidates[key];
    const rows=c?.mandate_benchmarks?.rows;
    if(!rows||rows.length<3||rows[0].label!=='Candidate'||rows[1].label!=='USD cash proxy')continue;
    const r=rows[0].result;
    if(!Number.isInteger(r?.weeks)||r.weeks<=0||!rows.slice(0,3).every(row=>row.status==='HISTORICAL_DIAGNOSTIC'&&row.result?.weeks===r.weeks&&Number.isFinite(row.result.total_return)))continue;
    if(weeks!==null&&weeks!==r.weeks)continue;
    weeks=r.weeks;
    const excess=i=>((r.total_return-rows[i].result.total_return)*10000).toFixed(2);
    const line=[c.policy.label,String(c.asset_count??c.allocations.filter(a=>a.symbol!=='USD_CASH'&&a.weight>0).length),fmt(c.estimated_volatility),fmt(c.replay.total_return),fmt(c.replay.max_drawdown),fmt(r.total_return),excess(1),excess(2),fmt(r.annualized_volatility),fmt(r.max_drawdown),fmt(r.weekly_expected_shortfall),fmt(r.trading_costs),fmt(c.group_weights?.cash),rows[2].label];
    const tr=el('tr');tr.setAttribute('aria-current',String(key===$('weekly-horizon').value));
    const first=el('th',line[0]);first.scope='row';tr.append(first);
    for(const value of line.slice(1))tr.append(el('td',value));
    body.append(tr);csv.push(line);
  }
  wrap.append(table);
  panel.append(wrap);
  if(body.children.length<4)panel.append(el('p','Unmatched or incomplete benchmark evidence excluded.'));
  if(!weeks)return;
  panel.append(el('p',weeks+' weeks · ES is weekly expected shortfall. Costs are a share of starting capital. Target cash is the latest proposal. Growth & Resilience uses a different evaluation window and is shown separately.','small muted'));
  const download=el('button','Export comparison CSV','button quiet');
  download.type='button';
  download.onclick=()=>{
    const quote=value=>'"'+String(value).replace(/^([=+@]|-(?!\d))/,"'$1").replaceAll('"','""')+'"';
    const url=URL.createObjectURL(new Blob([csv.map(line=>line.map(quote).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}));
    const a=el('a');a.href=url;a.download='REGIME-weekly-'+research.market_session+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
  };
  panel.append(download);
}
