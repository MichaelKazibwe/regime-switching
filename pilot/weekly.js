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
      } catch (_) {
        weeklyRefreshError = 'Refresh failed · retained published snapshot';
        text('weekly-status', 'Verified weekly research is unavailable. The operator must complete the weekly data job.');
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
  for(const [label,value] of [['Model volatility',weeklyPct(candidate.estimated_volatility,2)],['Holdings',String(candidate.asset_count??candidate.allocations.filter(r=>r.symbol!=='USD_CASH'&&r.weight>0).length)],['Effective holdings',candidate.effective_holdings.toFixed(1)],['Cash',weeklyPct(candidate.group_weights.cash||0,1)],['Holding period',candidate.policy.label]]){const card=el('div',undefined,'reference-metric');card.append(el('span',label),el('strong',value));summary.append(card);}
  const strategy=$('weekly-strategy-mix');strategy.replaceChildren();if(candidate.strategy_mix){for(const [name,weight] of Object.entries(candidate.strategy_mix)){const card=el('div',undefined,'reference-metric');card.append(el('span',human(name)),el('strong',weeklyPct(weight,2)));strategy.append(card);}strategy.append(el('p',candidate.strategy_note,'small muted'));}
  const comparison=$('weekly-comparison');comparison.replaceChildren();for(const c of Object.values(research.candidates)){const row=el('tr');for(const value of [c.policy.label,String(c.asset_count??c.allocations.filter(r=>r.symbol!=='USD_CASH'&&r.weight>0).length),weeklyPct(c.estimated_volatility,2),weeklyPct(c.replay.total_return,2),weeklyPct(c.replay.max_drawdown,2),weeklyPct(c.group_weights.cash||0,2)])row.append(el('td',value));comparison.append(row);}
  const bars=$('weekly-bars');bars.replaceChildren();for(const [group,weight] of Object.entries(candidate.group_weights)){const row=el('div',undefined,'weekly-bar-row'),meter=el('progress');meter.max=1;meter.value=weight;meter.setAttribute('aria-label',`${human(group)} ${weeklyPct(weight,1)}`);row.append(el('span',human(group)),meter,el('strong',weeklyPct(weight,1)));bars.append(row);}
  const holdings=$('weekly-holdings');holdings.replaceChildren();for(const row of candidate.allocations){const tr=el('tr');for(const value of [row.symbol,weeklyPct(row.weight,2),`$${(amount*row.weight).toLocaleString(undefined,{maximumFractionDigits:0})}`,weeklyPct(row.risk_share,2),row.region])tr.append(el('td',value));const rationale=el('td'),details=el('details',undefined,'weekly-rationale');details.append(el('summary','Why this asset'),el('p',row.justification));rationale.append(details);tr.append(rationale);holdings.append(tr);}
  const projections=$('weekly-projections');projections.replaceChildren();for(const [key,label] of [['4','Month · 4 weeks'],['13','Quarter · 13 weeks'],['52','Year · 52 weeks'],['156','3 years · 156 weeks']]){const p=candidate.projections[key],tr=el('tr');for(const value of [label,weeklyPct(p.p05_return,2),weeklyPct(p.median_return,2),weeklyPct(p.p95_return,2),`$${(amount*(1+p.median_return)).toLocaleString(undefined,{maximumFractionDigits:0})}`,weeklyPct(p.loss_frequency,1),weeklyPct(p.p95_drawdown,2)])tr.append(el('td',value));projections.append(tr);}
  const evidence=$('weekly-evidence'),r=candidate.replay,previousEditor=$('weekly-policy-tilt');
  const samePolicyEditor=previousEditor?.dataset.configuration===research.investment_foundations?.strategic_family.configuration_id;
  const committeeWasOpen=$('weekly-investment-foundations')?.open===true;
  evidence.replaceChildren();evidence.append(el('p',`Causal replay · ${r.weeks} weeks · return ${weeklyPct(r.total_return,2)} · volatility ${weeklyPct(r.annualized_volatility,2)} · weekly-close drawdown ${weeklyPct(r.max_drawdown,2)}.`),el('p',`${r.timing}. ${r.note}.`,'small muted'),el('p',`Worst observed fixed-weight quarter: ${weeklyPct(candidate.historical_static_stress.return_13w,2)} ending ${candidate.historical_static_stress.end}. Before fees; in-sample diagnostic.`));evidence.append(el('p',`Same-period 60% SPY / 40% IEF: return ${weeklyPct(candidate.baseline_60_40.total_return,2)} · drawdown ${weeklyPct(candidate.baseline_60_40.max_drawdown,2)} · same costs and execution timing · zero cash yield.`));for(const [label,value] of Object.entries(candidate.declared_shocks))evidence.append(el('p',`${label}: ${weeklyPct(value,2)} · hypothetical group shocks, before fees.`));
  if(candidate.mandate_benchmarks){
    const benchmarks=candidate.mandate_benchmarks;
    const details=el('details',undefined,'weekly-rationale');
    details.append(el('summary','Dated cash and mandate benchmarks'),el('p',benchmarks.method),
      ...benchmarks.display_lines.map(line=>el('p',line)));
    evidence.append(details);
  }
  if(candidate.mandate_checks){
    const checks=el('details',undefined,'weekly-rationale');
    checks.append(el('summary','Portfolio mandate checks'),
      ...candidate.mandate_checks.display_lines.map(line=>el('p',line)));
    evidence.append(checks);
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
