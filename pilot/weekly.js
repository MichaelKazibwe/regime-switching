const weeklyPct=(value,digits=1)=>Number.isFinite(value)?`${(value*100).toFixed(digits)}%`:'Unavailable';
let weeklyResearch=null,weeklyRequest=null,weeklyFetchedAt=0,weeklyRefreshError=null,reviewQueueRevision=null;
const weeklyOriginalIdentity=renderPortfolioIdentity;renderPortfolioIdentity=function(name){if(name!=='weekly'){weeklyOriginalIdentity(name);return;}const node=$('portfolio-identity');node.replaceChildren(el('strong','Weekly portfolio candidates · review required'),el('span','Separate research candidates. No client approval or trading authority.'));};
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
        weeklyRefreshError = null;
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
  const mismatchedReview=reviewQueueRevision && (weeklyRefreshError || weeklyResearch.research_id!==reviewQueueRevision);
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
  const evidence=$('weekly-evidence'),r=candidate.replay;evidence.replaceChildren();evidence.append(el('p',`Causal replay · ${r.weeks} weeks · return ${weeklyPct(r.total_return,2)} · volatility ${weeklyPct(r.annualized_volatility,2)} · weekly-close drawdown ${weeklyPct(r.max_drawdown,2)}.`),el('p',`${r.timing}. ${r.note}.`,'small muted'),el('p',`Worst observed fixed-weight quarter: ${weeklyPct(candidate.historical_static_stress.return_13w,2)} ending ${candidate.historical_static_stress.end}. Before fees; in-sample diagnostic.`));evidence.append(el('p',`Same-period 60% SPY / 40% IEF: return ${weeklyPct(candidate.baseline_60_40.total_return,2)} · drawdown ${weeklyPct(candidate.baseline_60_40.max_drawdown,2)} · same costs and execution timing · zero cash yield.`));for(const [label,value] of Object.entries(candidate.declared_shocks))evidence.append(el('p',`${label}: ${weeklyPct(value,2)} · hypothetical group shocks, before fees.`));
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
