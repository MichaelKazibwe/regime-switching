'use strict';
const data=typeof pilotResearchPayload==='undefined'
  ? JSON.parse(document.getElementById('investor-data').textContent)
  : pilotResearchPayload;
const $=id=>document.getElementById(id);
const state={index:0,capital:0,window:0,sort:'weight',descending:true,asset:null,hover:0};
const labState={strategy:'economic_balance',preset:'latest_model',result:null,request:0,timer:null,downloadPending:false};
const tone=key=>getComputedStyle(document.body).getPropertyValue('--'+key).trim();
const palette=['accent','benchmark','teal','warning','alternative','critical','info','muted'].map(key=>'var(--'+key+')');
const paint=color=>color?.startsWith('var(')?tone(color.slice(6,-1)):color||tone('muted');
const groups={equity:'Equities',government:'Government bonds',inflation:'Inflation-linked bonds',credit:'Corporate credit',real_assets:'Real assets',alternative:'Managed futures',composite:'Composite benchmark',cash:'Uninvested cash'};
const titles={observations:'Live observation monitor',dynamic:'Dynamic portfolio',engines:'Institutional-method return engines',growth:'Growth & Resilience',news:'Market & policy news',overview:'Portfolio overview',portfolio:'Your investment universe',scenarios:'Scenario explorer',risk:'Risk & readiness',assumptions:'Plan details',macro:'Macro intelligence',performance:'Performance & macro',training:'Trained strategies'};
const names={SPY:'US large-cap equities',VEA:'Developed international equities',VWO:'Emerging-market equities',QQQ:'Nasdaq-100 equities',IWM:'US small-cap equities',EWJ:'Japan equities',XLF:'Financials',XLP:'Consumer staples',XLE:'Energy',XLU:'Utilities',XLI:'Industrials',KIE:'Insurance',ITB:'Home construction',XLY:'Consumer discretionary',VNQ:'US real estate',TLT:'Long-term US Treasuries',IEF:'Intermediate US Treasuries',SHY:'Short-term US Treasuries',IGOV:'International government bonds',TIP:'Inflation-protected US Treasuries',SGOV:'US Treasury bills',LQD:'Investment-grade corporate bonds',HYG:'High-yield corporate bonds',GLD:'Gold',SLV:'Silver',DBC:'Broad commodities',DBMF:'Managed futures',ALLW:'All Weather composite benchmark'};
for(const instrument of data.catalogue)if(!names[instrument.symbol])names[instrument.symbol]=instrument.name||instrument.symbol;
function instrumentPrice(symbol,value){const item=data.catalogue.find(i=>i.symbol===symbol);return Number.isFinite(value)?new Intl.NumberFormat(undefined,{style:'currency',currency:market()[symbol]?.currency||item?.listing_currency||'USD'}).format(value):'Not included';}
function plan(){return data.plans[state.index];}
function pct(v,digits=1){return Number.isFinite(v)?new Intl.NumberFormat(undefined,{style:'percent',maximumFractionDigits:digits}).format(v):'Unavailable';}
function cash(v,compact=false){if(!Number.isFinite(v))return 'Unavailable';return new Intl.NumberFormat(undefined,{style:'currency',currency:plan().mandate.base_currency,maximumFractionDigits:compact?1:0,notation:compact?'compact':'standard'}).format(v);}
function text(id,value){$(id).textContent=value;}
function el(tag,value,className){const node=document.createElement(tag);if(value!==undefined)node.textContent=value;if(className)node.className=className;return node;}
function human(value){return String(value??'Unavailable').toLowerCase().replaceAll('_',' ').replace(/\b\w/g,c=>c.toUpperCase());}
function weights(){return plan().allocation.weights||{};}
function bucket(item){return item.symbol==='TIP'?'inflation':item.bucket;}
function held(){return data.catalogue.filter(i=>(weights()[i.symbol]||0)>1e-8);}
function market(){return data.latest_market?.instruments||data.market[plan().price_session]?.instruments||{};}
function view(name){window.scrollTo(0,0);renderPortfolioIdentity(name);const referenceView=['growth','news','engines','dynamic','observations'].includes(name);document.querySelector('.controls').hidden=referenceView;document.querySelector('[aria-label="Plan data status"]').hidden=referenceView;$('download-plan').hidden=referenceView;$('download-pdf').hidden=referenceView||!data.pdf_links?.[plan().id];document.querySelector('.kpi-grid').hidden=!['overview','scenarios'].includes(name);document.querySelectorAll('[data-panel]').forEach(n=>n.hidden=n.dataset.panel!==name);document.querySelectorAll('[data-view]').forEach(n=>{n.classList.toggle('active',n.dataset.view===name);if(n.dataset.view===name)n.setAttribute('aria-current','page');else n.removeAttribute('aria-current');});if($('section-jump'))$('section-jump').value=name;text('page-title',titles[name]);text('announcement',titles[name]);if(name==='portfolio'&&state.asset)assetDetail(state.asset);}
function pair(parent,label,value){const row=el('div');row.append(el('span',label),el('strong',value));parent.append(row);}
function insight(title,description,index){const row=el('div',undefined,'insight');const copy=el('div');copy.append(el('strong',title),el('p',description));row.append(el('span',String(index).padStart(2,'0'),'insight-number'),copy);$('insights').append(row);}
function render(){const p=plan(),m=p.mandate,s=p.simulations,a=p.allocation,summary=s?.summary.proposed;
 text('currency',m.base_currency);text('snapshot-date',p.price_session);text('horizon-label',`${m.horizon_years}-year planning horizon`);
 text('profile-note',m.target_total_return!=null?'Archived investor illustration; former targets are superseded by the Growth & Resilience policy.':'A separate illustrative client profile, not a suitability recommendation.');
 text('source-title',p.historical_preview?'Historical planning preview · not live market data':'Saved planning snapshot · not a live account');
 text('source-description',`Price session ${p.price_session}. ${human(p.qualification.status)}. ${p.qualification.public_recommendations_enabled?'Saved release status requires operator verification.':'Public recommendations remain disabled.'}`);
 text('value-label',`Scenario median value · ${s?.years??m.horizon_years} years`);
 text('median-value',summary?cash(state.capital*(1+summary.median_total_return)):'Unavailable');text('median-return',summary?`${pct(summary.median_total_return)} total return`:'No saved simulation');
 text('downside-value',summary?cash(state.capital*(1+summary.p05_total_return)):'Unavailable');text('downside-return',summary?`${pct(summary.p05_total_return)} over ${s.years} years`:'No saved simulation');
 text('drawdown-value',summary?pct(summary.p95_drawdown_magnitude):'Unavailable');text('risk-preference',`Archived illustration · full ${m.horizon_years}-year horizon`);
 text('holdings-value',`${held().length} held · ${data.core_symbols?.length||0} research eligible`);text('cash-value',`${pct(weights().USD_CASH||0)} uninvested cash`);text('donut-count',held().length);
 $('empty-state').hidden=Boolean(a.weights);text('empty-reason',`${human(a.status)}. This saved plan has no allocation; review its constraints before any recommendation.`);
 text('projection-subtitle',`Conditional wealth paths over ${s?.years??m.horizon_years} years, after modeled costs.`);text('path-count',s?`${s.paths.toLocaleString()} simulated paths`:'No simulation');
 const windows=$('chart-windows');windows.replaceChildren();if(s){const years=[...new Set([1,3,5,s.years].filter(y=>y<=s.years))].sort((a,b)=>a-b);years.forEach(y=>{const b=el('button',`${y}Y`);b.classList.toggle('active',y===state.window);b.setAttribute('aria-pressed',String(y===state.window));b.addEventListener('click',()=>{state.window=y;state.hover=0;$('fan-tooltip').hidden=true;text('chart-readout','');render();});windows.append(b);});}
 text('chart-caption',s?`Showing ${state.window} of ${s.years} modeled years. Cards always use the full ${s.years}-year horizon. The band is pointwise uncertainty, not a loss boundary. Amount changes scale the saved paths; they do not rerun suitability, taxes, fees or allocation.`:'No saved scenario distribution is available for this allocation.');
 drawFan();drawDonut();renderAssets();renderScenarios();renderRisk();renderFacts();renderIntelligence();renderTraining();renderAllocationLab();
 $('insights').replaceChildren();insight('Diversification needs a risk lens',`${held().length} instruments across ${Object.keys(groupWeights()).length} capital groups. Correlations can rise during market stress.`,1);
 if(summary)insight('Look beyond the median',`The modeled frequency of an ending loss is ${pct(summary.terminal_loss_frequency)}. The 95th-percentile drawdown is ${pct(summary.p95_drawdown_magnitude)} across ${s.years} years. These are conditional estimates.`,2);
 insight(m.target_total_return!=null?'Keep the original goal visible':'Match the plan to the investor',m.target_total_return!=null?`The ${pct(m.target_total_return)} total-return target and ${pct(m.drawdown_preference)} loss preference are aspirations, not promised outcomes. See risk & readiness for suitability limits.`:'Profile changes show separate saved examples. A different risk profile requires a fresh suitability assessment.',3);
 text('market-context',Object.keys(market()).length?`Adjusted closing observations as of ${data.latest_market?.session||p.price_session}; not live or executable quotes. Each quote retains its displayed listing or valuation currency; illustration currency is separate.`:'No price history was included in this saved viewer. No live prices are being requested.');
 $('market-watch').replaceChildren();(held().length?held().slice(0,4):data.catalogue.slice(0,4)).forEach(i=>{const row=el('div',undefined,'watch-row'),button=el('button',i.symbol,'text-button');button.addEventListener('click',()=>{view('portfolio');assetDetail(i.symbol);});row.append(button,el('span',names[i.symbol]),el('strong',Number.isFinite(market()[i.symbol]?.close)?instrumentPrice(i.symbol,market()[i.symbol].close):'Not included'));$('market-watch').append(row);});
 if(state.asset)assetDetail(state.asset);
}
function groupWeights(){const result={};data.catalogue.forEach(i=>{const w=weights()[i.symbol]||0;if(w>1e-8)result[bucket(i)]=(result[bucket(i)]||0)+w;});if(weights().USD_CASH>1e-8)result.cash=weights().USD_CASH;return result;}
function drawDonut(){const c=$('allocation-donut'),ctx=c.getContext('2d'),parts=Object.entries(groupWeights());ctx.clearRect(0,0,c.width,c.height);let start=-Math.PI/2;const total=parts.reduce((sum,p)=>sum+p[1],0);$('allocation-legend').replaceChildren();if(!total){ctx.strokeStyle=tone('chart-grid');ctx.lineWidth=32;ctx.beginPath();ctx.arc(170,140,95,0,Math.PI*2);ctx.stroke();return;}parts.forEach(([key,w],i)=>{const end=start+w/total*Math.PI*2;ctx.strokeStyle=paint(palette[i]);ctx.lineWidth=32;ctx.beginPath();ctx.arc(170,140,95,start+.012,end-.012);ctx.stroke();start=end;const row=el('div'),label=el('span'),dot=el('i');dot.style.backgroundColor=palette[i];label.append(dot,document.createTextNode(groups[key]));row.append(label,el('strong',pct(w)));$('allocation-legend').append(row);});c.setAttribute('aria-label',parts.map(([g,w])=>`${groups[g]} ${pct(w)}`).join(', '));}
let chartGeometry=null;
function drawFan(){const c=$('fan'),ctx=c.getContext('2d'),s=plan().simulations,W=c.width,H=c.height,L=85,R=30,T=25,B=45;ctx.clearRect(0,0,W,H);chartGeometry=null;if(!s){ctx.fillStyle=tone('chart-ink');ctx.font='16px sans-serif';ctx.fillText('No saved simulation available',L,H/2);return;}
 const end=Math.min(state.window*252,s.fan.proposed[0].length),series=s.fan.proposed.map(a=>[1,...a.slice(0,end)]),ref=[1,...s.fan.strategic_reference[1].slice(0,end)],show=$('show-reference').checked;
 let lo=1,hi=1;series.forEach(line=>line.forEach(v=>{lo=Math.min(lo,v);hi=Math.max(hi,v);}));if(show)ref.forEach(v=>{lo=Math.min(lo,v);hi=Math.max(hi,v);});const goal=plan().mandate.target_total_return;const goalEnd=goal!=null?Math.pow(1+goal,state.window/s.years):null;if(goalEnd!=null)hi=Math.max(hi,goalEnd);const span=Math.max(hi-lo,.1);lo=Math.max(0,lo-span*.1);hi+=span*.1;
 const x=i=>L+i/end*(W-L-R),y=v=>H-B-(v-lo)/(hi-lo)*(H-T-B);ctx.font='12px sans-serif';ctx.lineWidth=1;
 for(let j=0;j<5;j++){const v=lo+(hi-lo)*j/4,Y=y(v);ctx.strokeStyle=tone('chart-grid');ctx.beginPath();ctx.moveTo(L,Y);ctx.lineTo(W-R,Y);ctx.stroke();ctx.fillStyle=tone('chart-ink');ctx.fillText(cash(v*state.capital,true),2,Y+4);}
 for(let j=0;j<=4;j++){ctx.fillStyle=tone('chart-ink');ctx.fillText(`${(state.window*j/4).toFixed(state.window<4?1:0)}y`,x(end*j/4)-8,H-14);}
 ctx.fillStyle=tone('band');ctx.beginPath();series[0].forEach((v,i)=>i?ctx.lineTo(x(i),y(v)):ctx.moveTo(x(i),y(v)));for(let i=end;i>=0;i--)ctx.lineTo(x(i),y(series[2][i]));ctx.closePath();ctx.fill();
 const line=(points,color,dash=[])=>{ctx.strokeStyle=paint(color);ctx.lineWidth=2.6;ctx.setLineDash(dash);ctx.beginPath();points.forEach((v,i)=>i?ctx.lineTo(x(i),y(v)):ctx.moveTo(x(i),y(v)));ctx.stroke();ctx.setLineDash([]);};line(series[1],tone('accent'));if(show)line(ref,tone('benchmark'),[6,4]);
 if(goalEnd!=null){line(Array.from({length:end+1},(_,i)=>Math.pow(1+goal,i/(252*s.years))),tone('alternative'),[3,5]);ctx.fillStyle=tone('chart-ink');ctx.fillText('Target trajectory · not a forecast',L+10,T+10);}
 chartGeometry={x,y,end,series,ref,L,R,W};
 if(state.hover>0&&state.hover<=end){const i=state.hover;ctx.strokeStyle=tone('chart-grid');ctx.lineWidth=1;ctx.setLineDash([3,4]);ctx.beginPath();ctx.moveTo(x(i),T);ctx.lineTo(x(i),H-B);ctx.stroke();ctx.setLineDash([]);ctx.fillStyle=tone('accent');ctx.beginPath();ctx.arc(x(i),y(series[1][i]),4,0,Math.PI*2);ctx.fill();}
}
function inspect(index){if(!chartGeometry)return;state.hover=Math.max(0,Math.min(chartGeometry.end,index));drawFan();const g=chartGeometry,i=state.hover;const value=`Year ${(i/252).toFixed(2)} · Median ${cash(g.series[1][i]*state.capital)} · P05 ${cash(g.series[0][i]*state.capital)} · P95 ${cash(g.series[2][i]*state.capital)}`;text('fan-tooltip',value);$('fan-tooltip').hidden=false;text('chart-readout',value);}
function renderAssets(){
 for (const key of ['symbol','weight']) {
   const th=$('sort-'+key).closest('th');
   th.setAttribute('aria-sort',state.sort===key?(state.descending?'descending':'ascending'):'none');
 }
 const query=$('asset-search').value.trim().toLowerCase(),only=$('held-only').checked;const list=data.catalogue.filter(i=>(!$('core-only').checked||(data.core_symbols||[]).includes(i.symbol))&&(!only||(weights()[i.symbol]||0)>1e-8)&&`${i.symbol} ${names[i.symbol]} ${groups[bucket(i)]} ${i.region||""} ${i.venue||""} ${i.listing_currency||""} ${i.asset_type||""}`.toLowerCase().includes(query));list.sort((a,b)=>{const comparison=state.sort==='weight'?(weights()[a.symbol]||0)-(weights()[b.symbol]||0):a.symbol.localeCompare(b.symbol);return (state.descending?-1:1)*comparison;});$('asset-rows').replaceChildren();list.forEach(i=>{const w=weights()[i.symbol]||0,row=el('tr'),symbol=el('td'),button=el('button',i.symbol,'text-button');button.setAttribute('aria-label',`View ${i.symbol} historical detail`);button.addEventListener('click',()=>assetDetail(i.symbol));symbol.append(button,el('div',`${names[i.symbol]} · ${i.asset_type||'instrument'} · ${i.region||'region unavailable'} · ${i.listing_currency||'currency unavailable'}`,'small muted'));const weight=el('td',pct(w,2)),bar=el('span',undefined,'weight-bar');bar.style.width=`${Math.min(80,w*160)}px`;weight.append(bar);const price=market()[i.symbol]?.close;row.append(symbol,el('td',groups[bucket(i)]),weight,el('td',pct(plan().allocation.variance_contributions?.[i.symbol],2)),el('td',cash(w*state.capital)),el('td',Number.isFinite(price)?instrumentPrice(i.symbol,price):'Not included'),el('td',i.benchmark_only?'Benchmark only':w>1e-8?'In saved allocation':!i.research_enabled?'Additional data/FX qualification required':plan().excluded_instruments[i.symbol]?human(plan().excluded_instruments[i.symbol]):'Not allocated'),el('td',data.allocation_lab?.roles?.[i.symbol]||names[i.symbol]));$('asset-rows').append(row);});if(!list.length){const row=el('tr'),cell=el('td','No instruments match this search.');cell.colSpan=8;row.append(cell);$('asset-rows').append(row);}text('asset-count',`${list.length} of ${data.catalogue.length} instruments`);}
function assetDetail(symbol){state.asset=symbol;$('asset-detail').hidden=false;text('asset-title',`${symbol} · ${names[symbol]||symbol}`);text('asset-description',`${pct(weights()[symbol]||0,2)} of saved capital allocation. Historical adjusted closing prices in ${market()[symbol]?.currency||data.catalogue.find(i=>i.symbol===symbol)?.listing_currency||'USD'}.`);const points=market()[symbol]?.history||[],c=$('asset-chart'),ctx=c.getContext('2d');ctx.clearRect(0,0,c.width,c.height);ctx.font='13px sans-serif';ctx.fillStyle=tone('chart-ink');if(points.length<2){ctx.fillText('No usable historical series included for this instrument.',60,140);text('asset-history-note','No prices have been manufactured or forward-filled.');return;}let lo=Infinity,hi=-Infinity;points.forEach(p=>{lo=Math.min(lo,p[1]);hi=Math.max(hi,p[1]);});const span=Math.max(hi-lo,.01),first=Date.parse(points[0][0]),last=Date.parse(points.at(-1)[0]);const x=d=>70+(Date.parse(d)-first)/(last-first)*(c.width-100),y=v=>c.height-40-(v-lo+span*.1)/(span*1.2)*(c.height-65);for(let j=0;j<4;j++){const v=lo+span*j/3,Y=y(v);ctx.strokeStyle=tone('chart-grid');ctx.beginPath();ctx.moveTo(70,Y);ctx.lineTo(c.width-30,Y);ctx.stroke();ctx.fillText(instrumentPrice(symbol,v),2,Y+4);}ctx.strokeStyle=tone('accent');ctx.lineWidth=2.4;ctx.beginPath();points.forEach((p,i)=>i?ctx.lineTo(x(p[0]),y(p[1])):ctx.moveTo(x(p[0]),y(p[1])));ctx.stroke();ctx.fillText(points[0][0],70,c.height-10);ctx.fillText(points.at(-1)[0],c.width-110,c.height-10);text('asset-history-note',`${points.length} actual observations · ${points[0][0]} to ${points.at(-1)[0]} · Gaps are not filled; this is not a total-return performance backtest or a live quote.`);}
function renderScenarios(){const s=plan().simulations;$('scenario-rows').replaceChildren();text('scenario-context',s?`Full ${s.years}-year horizon · ${s.paths.toLocaleString()} paths · conditional on the saved model and inputs.`:'No saved simulation available.');const metrics=[['Median total return','median_total_return'],['5th-percentile total return','p05_total_return'],['95th-percentile total return','p95_total_return'],['Ending loss frequency','terminal_loss_frequency'],['95th-percentile maximum drawdown','p95_drawdown_magnitude'],['Archived 50% / 5% diagnostic (superseded target)','joint_50pct_return_5pct_drawdown_frequency']];metrics.forEach(([label,key])=>{const row=el('tr');row.append(el('td',label),el('td',pct(s?.summary.proposed[key])),el('td',pct(s?.summary.strategic_reference[key])));$('scenario-rows').append(row);});$('profile-rows').replaceChildren();data.plans.forEach((p,index)=>{const row=el('tr'),cell=el('td'),button=el('button',p.title,'text-button');button.addEventListener('click',()=>selectPlan(index));cell.append(button);row.append(cell,el('td',`${p.mandate.horizon_years} years`),el('td',pct(p.simulations?.summary.proposed.median_total_return)),el('td',pct(p.simulations?.summary.proposed.p95_drawdown_magnitude)),el('td',pct(p.mandate.drawdown_preference)));$('profile-rows').append(row);});}
function renderRisk(){const p=plan(),a=p.allocation;$('risk-metrics').replaceChildren();const metrics=[['Archived loss preference (not active policy)',pct(p.mandate.drawdown_preference)],['Financial loss capacity',pct(p.mandate.financial_loss_capacity)],['Planning annual volatility',pct(a.planning_annual_volatility)],['Historical daily expected shortfall · 95%',pct(a.historical_daily_es95)],['Estimated rebalance cost',pct(a.estimated_rebalance_cost_fraction,3)],['Uninvested cash floor',pct(a.cash_floor)],['Risk exposure multiplier',Number.isFinite(p.risk.exposure_multiplier)?`${p.risk.exposure_multiplier.toFixed(2)}×`:'Unavailable'],['Risk review required',p.risk.review_required?'Yes':'No saved review flag']];metrics.forEach(([k,v])=>pair($('risk-metrics'),k,v));Object.entries(a.hypothetical_stress_losses_including_costs||{}).forEach(([k,v])=>pair($('risk-metrics'),`Hypothetical stress · ${['Growth shock','Inflation shock','Liquidity shock'][Number(k)]||human(k)}`,pct(v)));
 $('readiness').replaceChildren();Object.entries(p.qualification.checks||{}).forEach(([k,v])=>pair($('readiness'),human(k),human(v)));pair($('readiness'),'Saved release status',human(p.qualification.status));pair($('readiness'),'Public recommendations',p.qualification.public_recommendations_enabled?'Saved flag enabled; review required':'Disabled');}
function renderFacts(){const p=plan(),s=p.simulations;$('plan-facts').replaceChildren();[['Profile',p.title],['Planning horizon',`${p.mandate.horizon_years} years`],['Illustration currency',p.mandate.base_currency],['Original account value',cash(p.mandate.account_value)],['Price session',p.price_session],['Decision timestamp',p.as_of],['Allocation status',human(p.allocation.status)],['Archived plan macro alpha',p.allocation.macro_alpha_enabled?'Enabled in saved plan':'Disabled in saved plan'],['Assumptions',human(p.allocation.assumptions_status)]].forEach(([k,v])=>{const n=el('div',undefined,'fact');n.append(el('span',k),el('strong',v));$('plan-facts').append(n);});$('limitations').replaceChildren();[...new Set([...p.limitations,...(s?.assumptions||[]),'Changing the illustrative amount scales saved paths and capital weights. It does not recalculate investor eligibility, minimum trades, nonlinear taxes or costs.','The registry is an investment menu. Availability, data qualification and mandate access are evaluated separately.','A saved release status remains attached to its original release. Viewing this dashboard does not reapprove the recommendation.'])].forEach(v=>$('limitations').append(el('li',v)));text('identifiers',`Recommendation: ${p.id}\nRelease: ${p.release_id}\nReview status: ${p.qualification.status}\nViewer version: ${data.viewer_version}`);$('identifiers').style.whiteSpace='pre-wrap';}
function selectPlan(index){state.index=index;const p=plan();state.capital=p.mandate.account_value;state.window=p.simulations?.years||p.mandate.horizon_years;state.hover=0;state.asset=null;$('asset-detail').hidden=true;$('fan-tooltip').hidden=true;$('profile').value=String(index);$('capital').value=state.capital;render();renderPortfolioIdentity(document.querySelector('[data-view].active')?.dataset.view||'overview');text('announcement',`${p.title} saved plan selected.`);}
function download(name,body,type){const blob=new Blob([body],{type}),url=URL.createObjectURL(blob),a=el('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}
function csvCell(value){let v=String(value);if(/^[=+\-@\t\r]/.test(v))v="'"+v;return '"'+v.replaceAll('"','""')+'"';}
$('download-plan').addEventListener('click',()=>download(`regime-${plan().profile}-visible-plan.json`,JSON.stringify({kind:'SAVED_PLAN_VIEWER_EXPORT_NOT_EXECUTABLE',illustrative_amount:state.capital,amount_changes_do_not_recalculate_advice:true,plan:plan()},null,2),'application/json'));
$('download-csv').addEventListener('click',()=>{const rows=[['Instrument','Capital weight','Illustrative value','Currency','Price session','Status'],...Object.entries(weights()).map(([s,w])=>[s,w,w*state.capital,plan().mandate.base_currency,plan().price_session,plan().qualification.status])];download('regime-illustrative-allocation.csv',rows.map(r=>r.map(csvCell).join(',')).join('\r\n'),'text/csv;charset=utf-8');});
data.plans.forEach((p,i)=>{const option=el('option',`${p.title} · ${p.mandate.horizon_years} years`);option.value=String(i);$('profile').append(option);});
$('profile').addEventListener('change',()=>selectPlan(Number($('profile').value)));
$('capital').addEventListener('input',()=>{const value=Number($('capital').value),valid=Number.isFinite(value)&&value>=1&&value<=1e12;$('capital').setAttribute('aria-invalid',String(!valid));text('amount-note',valid?'Scales saved scenarios; does not recalculate advice.':'Enter an amount between 1 and 1,000,000,000,000.');if(valid){state.capital=value;render();}});
$('asset-search').addEventListener('input',renderAssets);$('held-only').addEventListener('change',renderAssets);$('core-only').addEventListener('change',renderAssets);['symbol','weight'].forEach(key=>$(`sort-${key}`).addEventListener('click',()=>{state.descending=state.sort===key?!state.descending:key==='weight';state.sort=key;renderAssets();}));
$('show-reference').addEventListener('change',drawFan);$('close-asset').addEventListener('click',()=>{state.asset=null;$('asset-detail').hidden=true;});
if(typeof pilotResearchPayload==='undefined')document.querySelectorAll('[data-view]').forEach(n=>n.addEventListener('click',()=>view(n.dataset.view)));document.querySelectorAll('[data-go]').forEach(n=>n.addEventListener('click',()=>view(n.dataset.go)));
$('fan').addEventListener('pointermove',event=>{if(!chartGeometry)return;const rect=$('fan').getBoundingClientRect(),x=(event.clientX-rect.left)/rect.width*chartGeometry.W;inspect(Math.round((x-chartGeometry.L)/(chartGeometry.W-chartGeometry.L-chartGeometry.R)*chartGeometry.end));});$('fan').addEventListener('pointerleave',()=>{$('fan-tooltip').hidden=true;state.hover=0;drawFan();});$('fan').addEventListener('keydown',event=>{if(event.key==='ArrowRight'||event.key==='ArrowLeft'){event.preventDefault();inspect(state.hover+(event.key==='ArrowRight'?21:-21));}});


// Dated macro context and diagnostics are presentation inputs, never portfolio commands.
function analysis(){return data.context?.plans?.[plan().id]||{};}
function macro(){return $('macro-time-frame').value==='latest'&&analysis().latest_macro?analysis().latest_macro:analysis().macro||{};}
function diagnostic(){return analysis().diagnostics||{};}
function cleanLabel(value){return human(value).replace('Disinflationary Growth','Disinflationary growth').replace('Inflationary Growth','Inflationary growth').replace('Deflationary Slowdown','Deflationary slowdown');}
function score(v){return Number.isFinite(v)?v.toFixed(4):'Unavailable';}
function number(v){return Number.isFinite(v)?v.toFixed(2):'Unavailable';}
function clearChartInspector(c){
 c.onpointermove=null;c.onkeydown=null;c.removeAttribute('tabindex');c.removeAttribute('aria-describedby');
 if(c.nextElementSibling?.classList.contains('series-readout'))c.nextElementSibling.remove();
}
function blankChart(id,message){
 chartRedraws.set(id,()=>blankChart(id,message));
 const c=$(id),ctx=c.getContext('2d');
 clearChartInspector(c);
 c.setAttribute('aria-label',message);
 ctx.clearRect(0,0,c.width,c.height);ctx.fillStyle=tone('chart-ink');ctx.font='15px sans-serif';ctx.fillText(message,35,c.height/2);
}
const chartRedraws=new Map();
function seriesChart(id,values,labels,color='var(--accent)',formatter=pct,band=null){
 chartRedraws.set(id,()=>seriesChart(id,values,labels,color,formatter,band));const c=$(id),ctx=c.getContext('2d');c.dataset.chartLabel ||= c.getAttribute('aria-label') || 'Dated observations';ctx.clearRect(0,0,c.width,c.height);if(values.length<2||values.some(v=>!Number.isFinite(v))){blankChart(id,'No sufficient dated observations available.');return;}installChartInspector(c,values,labels,formatter);const W=c.width,H=c.height,L=86,R=30,T=25,B=40;let lo=Math.min(...values),hi=Math.max(...values);if(band){lo=Math.min(lo,...band[0]);hi=Math.max(hi,...band[1]);}const spread=Math.max(hi-lo,.001);lo-=spread*.12;hi+=spread*.12;const x=i=>L+i/(values.length-1)*(W-L-R),y=v=>H-B-(v-lo)/(hi-lo)*(H-B-T);ctx.font='12px sans-serif';ctx.lineWidth=1;for(let j=0;j<5;j++){const v=lo+(hi-lo)*j/4;ctx.strokeStyle=tone('chart-grid');ctx.beginPath();ctx.moveTo(L,y(v));ctx.lineTo(W-R,y(v));ctx.stroke();ctx.fillStyle=tone('chart-ink');ctx.fillText(formatter(v),3,y(v)+4);}if(band){ctx.fillStyle=tone('band');ctx.beginPath();band[0].forEach((v,i)=>i?ctx.lineTo(x(i),y(v)):ctx.moveTo(x(i),y(v)));for(let i=values.length-1;i>=0;i--)ctx.lineTo(x(i),y(band[1][i]));ctx.closePath();ctx.fill();}ctx.strokeStyle=paint(color);ctx.lineWidth=2.8;ctx.beginPath();values.forEach((v,i)=>i?ctx.lineTo(x(i),y(v)):ctx.moveTo(x(i),y(v)));ctx.stroke();const indices=values.length<=5?values.map((_,i)=>i):[0,Math.floor((values.length-1)/2),values.length-1];indices.forEach(i=>{ctx.fillStyle=tone('chart-ink');ctx.fillText(labels[i],Math.max(L,Math.min(W-100,x(i)-20)),H-12);});c.setAttribute('aria-label',`${c.dataset.chartLabel || 'Dated observations'}. ${labels[0]} ${formatter(values[0])}; ${labels.at(-1)} ${formatter(values.at(-1))}.`);}
function barsChart(id,entries,formatter=pct){const c=$(id),ctx=c.getContext('2d');clearChartInspector(c);ctx.clearRect(0,0,c.width,c.height);const available=entries.filter(e=>Number.isFinite(e[1]));if(!available.length){blankChart(id,'No sufficient observations for this diagnostic.');return;}const W=c.width,H=c.height,L=275,R=120,T=25,B=25,min=Math.min(0,...available.map(e=>e[1])),max=Math.max(0,...available.map(e=>e[1])),span=Math.max(max-min,.001),x=v=>L+(v-min)/span*(W-L-R),row=(H-T-B)/available.length;ctx.font='15px sans-serif';ctx.strokeStyle=tone('chart-grid');ctx.beginPath();ctx.moveTo(x(0),T);ctx.lineTo(x(0),H-B);ctx.stroke();available.forEach(([label,v],i)=>{const y=T+i*row;ctx.fillStyle=tone('chart-ink');ctx.fillText(label,4,y+row*.57);ctx.fillStyle=v>=0?tone('positive'):tone('negative');ctx.fillRect(Math.min(x(0),x(v)),y+row*.23,Math.max(2,Math.abs(x(v)-x(0))),row*.46);ctx.fillStyle=tone('chart-ink');ctx.fillText(formatter(v),W-R+16,y+row*.57);});c.setAttribute('aria-label',available.map(e=>`${e[0]} ${formatter(e[1])}`).join('; '));}
function renderUniverse(){const core=data.core_symbols||[],research=data.context?.research_allocation,useResearch=$('allocation-source').value==='research';$('allocation-source').options[1].disabled=!research;const w=useResearch&&research?research.weights:weights();$('universe-map').replaceChildren();core.filter(symbol=>$('full-universe').checked||w[symbol]>1e-8).sort((a,b)=>(w[b]||0)-(w[a]||0)).forEach(symbol=>{const tile=el('button',undefined,'asset-tile'),weight=w[symbol]||0;tile.classList.toggle('allocated',weight>1e-8);const item=data.catalogue.find(i=>i.symbol===symbol);tile.append(el('span',symbol,'tile-symbol'),el('small',names[symbol]),el('strong',pct(weight,2)),el('span',groups[bucket(item)],'tile-bucket'));tile.style.setProperty('--weight',`${Math.min(100,weight*400)}%`);tile.setAttribute('aria-label',`${symbol}, ${pct(weight,2)} ${useResearch?'archived research':'selected plan'} weight`);tile.addEventListener('click',()=>{$('asset-search').value=symbol;$('held-only').checked=false;renderAssets();view('portfolio');assetDetail(symbol);});$('universe-map').append(tile);});text('universe-context',useResearch&&research?`Archived research target · ${research.date} · not the selected investor plan or a new recommendation.`:`The ${core.length}-instrument eligible research set for the selected ${plan().title} plan,  · use Show full universe for zero weights. Other registry entries can require additional data or access qualification.`);const sum=core.reduce((v,s)=>v+(w[s]||0),0),invested=core.filter(s=>(w[s]||0)>1e-8).length;text('universe-summary',`${invested} / ${core.length} research instruments allocated · ${pct(sum)} research capital · ${pct(useResearch&&research?research.cash:weights().USD_CASH||0)} uninvested cash. Zero weight means not allocated, not missing data.`);}
function renderIntelligence(){renderUniverse();$('macro-time-frame').options[0].disabled=!analysis().latest_macro;if(!analysis().latest_macro)$('macro-time-frame').value='plan';const m=macro(),d=diagnostic(),q=m.quarterly||[];text('overview-regime',m.current_regime?cleanLabel(m.current_regime):'Macro context unavailable');text('overview-strategy',m.strategy||'Supply dated macro inputs');text('overview-macro-note',m.feature_date?`Observed macro snapshot ${m.feature_date} · ${m.status==='LATEST_AVAILABLE_FRED_CONTEXT'?'latest FRED overlay':'historical research context'} · portfolio dated ${plan().price_session} unchanged.`:'No economic indicators or forecasts have been invented.');text('macro-source',m.as_of?`Available-at snapshot: ${m.as_of}. ${m.status==='LATEST_AVAILABLE_FRED_CONTEXT'?'Latest informational FRED overlay; revised training history. Portfolio remains dated '+plan().price_session+'.':'Historical context aligned to the saved plan.'}`:m.reason||'No macro feature archive supplied.');text('macro-status',m.status==='UNAVAILABLE'?'Inputs unavailable':m.status==='STALE_HISTORICAL_CONTEXT'?'Stale snapshot · no forecast':m.status==='LATEST_AVAILABLE_FRED_CONTEXT'?'Latest FRED · conditional':'Historical · conditional');$('macro-indicators').replaceChildren();(m.indicators||[]).forEach(i=>{const card=el('article',undefined,'indicator-card');card.append(el('span',i.label,'small muted'),el('strong',number(i.value)),el('small',i.unit),el('p',`${i.source} · ${i.observation_dates.join(' / ')||'Observation date unavailable'}`,'small muted'));const spark=el('canvas');spark.width=360;spark.height=60;spark.setAttribute('role','img');spark.setAttribute('aria-label',`${i.label}, observed trailing history`);card.append(spark);$('macro-indicators').append(card);const ctx=spark.getContext('2d'),v=i.history.map(p=>p[1]),lo=Math.min(...v),span=Math.max(...v)-lo||1;ctx.strokeStyle=tone('accent');ctx.lineWidth=2;ctx.beginPath();v.forEach((n,k)=>k?ctx.lineTo(k/(v.length-1)*360,55-(n-lo)/span*48):ctx.moveTo(0,55-(n-lo)/span*48));ctx.stroke();});
 const select=$('forecast-variable'),previous=select.value;select.replaceChildren();(m.indicators||[]).forEach(i=>{const option=el('option',i.label);option.value=i.key;select.append(option);});if([...select.options].some(o=>o.value===previous))select.value=previous;drawMacro();text('forecast-method',q.length?m.method:'At least 36 consecutive monthly snapshots are required; a forecast is unavailable.');
 $('regime-outlook').replaceChildren();q.forEach(row=>{const block=el('div',undefined,'outlook-row'),heading=el('div',undefined,'outlook-heading');heading.append(el('strong',row.quarter),el('span',cleanLabel(row.dominant_regime)));block.append(heading);const stack=el('div',undefined,'regime-stack');Object.entries(row.regime_frequencies).forEach(([r,v],i)=>{const cell=el('span');cell.style.width=`${v*100}%`;cell.style.backgroundColor=palette[i];cell.title=`${cleanLabel(r)} ${pct(v)}`;cell.setAttribute('aria-label',cell.title);stack.append(cell);});block.append(stack);$('regime-outlook').append(block);});$('regime-key').replaceChildren();Object.keys(m.current_scores||{}).forEach((r,i)=>{const label=el('span'),dot=el('i');dot.style.backgroundColor=palette[i];label.append(dot,document.createTextNode(cleanLabel(r)));$('regime-key').append(label);});if(!q.length)$('regime-outlook').append(el('p',m.reason||'No quarterly forecast available.','small muted'));
 $('strategy-guidance').replaceChildren();q.forEach(row=>{const card=el('article',undefined,'guidance-card');card.append(el('span',`${row.quarter} · ${cleanLabel(row.dominant_regime)}`,'eyebrow'),el('h3',row.strategy),el('p',row.guidance),el('small','Review guidance only · risk limits retained'));$('strategy-guidance').append(card);});const classifier=m.archived_classifier;text('classifier-note',classifier?`${classifier.description} Issued ${classifier.issued_at}; model gate ${classifier.model_enabled?'on':'off; frequency baseline in use'}. Quarterly variable scenarios above are a separate model.`:'No archived 63-session classifier supplied. Quarterly scenarios are unvalidated conditional estimates.');
 renderHistoricalAnalysis(m,d);
 const link=data.pdf_links?.[plan().id];$('download-pdf').hidden=!link;if(link){$('download-pdf').href=link;$('download-pdf').setAttribute('download','');}
}
function renderHistoricalAnalysis(m, d) {
 const history = d.history || [];
 text('performance-basis', d.label
  ? `${plan().title} · ${d.start} to ${d.end} · ${d.label}. Chart shows ${history.length.toLocaleString()} dated sessions.`
  : d.reason || 'Observed price history was not supplied.');
 text('performance-assumptions', d.assumptions || 'Historical account returns are unavailable.');
 $('performance-metrics').replaceChildren();
 for (const [label, key] of [['Diagnostic total return','total_return'], ['Annualized volatility','annualized_volatility'],
  ['Maximum drawdown','max_drawdown'], ['Daily expected shortfall · 95%','historical_daily_es95']]) {
  const card = el('div', undefined, 'indicator-card');
  card.append(el('span', label, 'small muted'), el('strong', pct(d.metrics?.[key], 2)));
  $('performance-metrics').append(card);
 }
 seriesChart('performance-chart', history.map(p=>p[1]), history.map(p=>p[0]), 'var(--accent)', v=>`${v.toFixed(2)}×`);
 seriesChart('drawdown-chart', history.map(p=>p[2]), history.map(p=>p[0]), 'var(--negative)');
 drawRisk();
 const regimes = d.regimes || [];
 barsChart('regime-performance', regimes.map(r=>[cleanLabel(r.regime), r.mean_quarter_return]));
 $('regime-performance-table').replaceChildren();
 for (const row of regimes) {
  pair($('regime-performance-table'), cleanLabel(row.regime), `${row.quarters} quarters · mean ${pct(row.mean_quarter_return, 2)}`);
 }
 const correlations = Object.entries(d.correlations || {}).map(([k,v])=>[(m.indicators || []).find(i=>i.key===k)?.label || human(k), v]);
 barsChart('correlation-chart', correlations, number);
 $('correlation-values').replaceChildren();
 for (const [label, value] of correlations) pair($('correlation-values'), label, number(value));
 renderRegimeScenarios();
}

function renderRegimeScenarios() {
 const planEvidence = analysis();
 const selector = $('scenario-macro-context');
 selector.options[0].disabled = !planEvidence.latest_macro;
 if (selector.options[0].disabled) selector.value = 'plan';
 const latest = selector.value === 'latest';
 const source = latest ? planEvidence.latest_macro : planEvidence.macro;
 const quarters = source?.quarterly || [];
 const supported = quarters.filter(q=>Number.isFinite(q.portfolio_scenario?.mean_quarter_return)).length;
 const title = latest ? 'Latest macro snapshot' : 'Saved portfolio decision snapshot';
 text('scenario-evidence-status', `${title} · ${source?.feature_date || 'date unavailable'} · ${supported} of ${quarters.length} quarters have a reported mean. Minimum coverage is 80%, with at least four historical quarters per included regime.`);
 const observed=planEvidence.diagnostics?.quarterly||[];
 const valid=observed.length>=4&&observed.every(r=>Number.isFinite(r.return));
 text('observed-quarters',valid?'All-regime historical average · '+pct(observed.reduce((sum,r)=>sum+r.return,0)/observed.length,2)+' per quarter across '+observed.length+' complete quarters. This descriptive average ignores forecast weights.':'');
 const missing=quarters.filter(q=>q.portfolio_scenario?.mean_quarter_return==null&&Number.isFinite(q.portfolio_scenario?.supported_contribution));
 const tool=$('scenario-gap-tool'),assumption=$('scenario-gap-return'),output=$('scenario-gap-results');
 tool.hidden=!missing.length;
 assumption.value='';
 output.replaceChildren();
 assumption.oninput=()=>{
  output.replaceChildren();
  const value=assumption.valueAsNumber;
  if(!assumption.value&&!assumption.validity.badInput)return;
  if(!Number.isFinite(value)||value < -100){output.textContent='Enter a finite return of at least −100%.';return;}
  for(const q of missing){
   const s=q.portfolio_scenario;
   const gap=Object.values(s.excluded_weights).reduce((a,b)=>a+b,0);
   const blended=s.supported_contribution+gap*(value/100);
   output.append(el('p',q.quarter+' · Hypothetical return '+pct(blended,2)+' · '+pct(gap,2)+' of scenario weight uses your assumption.'));
  }
 };
 const target = $('macro-portfolio-rows');
 target.replaceChildren();
 for (const row of quarters) {
  const scenario = row.portfolio_scenario;
  const gaps = Object.entries(scenario?.excluded_weights || {}).map(([key, weight])=>
   `${cleanLabel(key)}: ${scenario.sample_counts[key]} historical quarters, ${pct(weight, 2)} weight`);
  const status = gaps.join('; ') || scenario?.reason || (scenario ? 'None recorded' : 'Scenario evidence unavailable');
  const tr = el('tr');
  tr.append(el('td', row.quarter), el('td', cleanLabel(row.dominant_regime)),
   el('td', pct(scenario?.mean_quarter_return, 2)), el('td', pct(scenario?.coverage, 2)), el('td', status));
  target.append(tr);
 }
 if (!quarters.length) {
  const row = el('tr');
  const cell = el('td', source?.reason || 'No dated scenario inputs for this snapshot.');
  cell.colSpan = 5;
  row.append(cell);
  target.append(row);
 }
}
$('scenario-macro-context').addEventListener('change', renderRegimeScenarios);
function drawMacro(){const m=macro(),key=$('forecast-variable').value,indicator=(m.indicators||[]).find(i=>i.key===key),quarters=m.quarterly||[];if(!indicator||!quarters.length){blankChart('macro-chart','No dated quarterly forecast available.');return;}const median=[indicator.value,...quarters.map(q=>q.variables[key].median)],low=[indicator.value,...quarters.map(q=>q.variables[key].p05)],high=[indicator.value,...quarters.map(q=>q.variables[key].p95)];seriesChart('macro-chart',median,['Observed',...quarters.map(q=>q.quarter)],'var(--accent)',number,[low,high]);}
function drawRisk(){const d=diagnostic(),history=(d.history||[]).filter(p=>Number.isFinite(p[3]));if($('risk-chart-mode').value==='contributions'){const entries=Object.entries(plan().allocation.variance_contributions||{}).filter(([,v])=>Math.abs(v)>1e-6).sort((a,b)=>Math.abs(b[1])-Math.abs(a[1])).slice(0,12);barsChart('rolling-risk-chart',entries);}else seriesChart('rolling-risk-chart',history.map(p=>p[3]),history.map(p=>p[0]));}
$('allocation-source').addEventListener('change',renderUniverse);$('forecast-variable').addEventListener('change',drawMacro);$('risk-chart-mode').addEventListener('change',drawRisk);$('core-only').addEventListener('change',renderAssets);



$('macro-time-frame').addEventListener('change',renderIntelligence);

function renderTraining(){const t=data.training;$('training-rows').replaceChildren();$('training-facts').replaceChildren();$('training-limitations').replaceChildren();if(!t){text('training-source','No completed current-data training bundle attached.');text('training-alert','Existing plans and macro contexts remain available; no training results have been invented.');blankChart('training-equity','No training bundle supplied.');blankChart('training-drawdown','No training bundle supplied.');return;}
 text('training-source',`Market session ${t.market_session} · ${t.price_sessions.toLocaleString()} observed sessions · captured ${t.captured_at}. End-of-day data, not streaming quotes.`);text('training-status','Completed · shadow evaluation only');
 const facts=[['Evaluation period',`${t.evaluation.start} to ${t.evaluation.end}`],['Model freeze',t.evaluation.freeze_date],['Latest model refit',t.classifier.latest_refit_date],['Latest matured label',t.classifier.latest_training_last_label_date],['Evaluation data-quarantine sessions',String(t.evaluation_quarantined_sessions)],['Training artifact integrity',t.artifact_integrity_verified?'Verified':'Unverified']];facts.forEach(([k,v])=>{const n=el('div',undefined,'fact');n.append(el('span',k),el('strong',v));$('training-facts').append(n);});
 const gate=t.classifier.latest_gate;text('training-alert',gate.enabled?'The latest model passed its historical predictive gate; it remains unapproved for investor promotion.':'The classifier was trained, but did not beat the frequency baseline at its gate. Portfolio alpha activation remains gated; baseline forecasts are retained. The separate macro alpha research monitor is shown in Macro outlook.');text('training-classifier',`Latest gate Brier: model ${score(gate.brier_model)}, baseline ${score(gate.brier_baseline)}. Later evaluation Brier: model ${score(t.classifier.evaluation_brier.model)}, baseline ${score(t.classifier.evaluation_brier.baseline)}. Lower is better; ${t.classifier.evaluation_mature_forecasts} matured, overlapping outcomes. Numerical source match: ${t.current_numerical_source_match?'yes':'archived source version'}.`);
 text('training-evaluation',`${t.evaluation.sessions} later sessions, frozen model, ${t.evaluation.cost_bps} bps costs and zero cash yield. No tuning on this evaluation period; no pristine prospective claim. Data-quarantine decisions reduce to cash.`);
 [...t.strategies,...t.benchmarks].forEach(r=>{const tr=el('tr');tr.append(el('td',human(r.name)),el('td',pct(r.metrics.total_return)),el('td',pct(r.metrics.volatility)),el('td',pct(r.metrics.max_drawdown)),el('td',pct(r.metrics.mean_cash)),el('td',r.rejections??'Reference'));$('training-rows').append(tr);});const select=$('trained-strategy'),previous=select.value;select.replaceChildren();t.strategies.forEach(r=>{const o=el('option',human(r.name));o.value=r.name;select.append(o);});if([...select.options].some(o=>o.value===previous))select.value=previous;drawTraining();t.limitations.forEach(note=>$('training-limitations').append(el('li',note)));}
function drawTraining(){const r=data.training?.strategies.find(s=>s.name===$('trained-strategy').value);if(!r)return;seriesChart('training-equity',r.history.map(p=>p[1]),r.history.map(p=>p[0]),'var(--accent)',v=>`${v.toFixed(3)}×`);seriesChart('training-drawdown',r.history.map(p=>p[2]),r.history.map(p=>p[0]),'var(--negative)');text('training-candidate',`Latest target status: ${human(r.candidate.status)}. Carried evaluation-account drawdown ${pct(r.candidate.drawdown)}; cash lock ${r.candidate.cash_locked?'active':'inactive'}. Latest refit is a different model from the frozen evaluation model.`);}
function labToken(){return document.querySelector('meta[name="strategy-api-token"]')?.content;}
function renderAllocationLab(){labState.request++;clearTimeout(labState.timer);$('lab-retry').hidden=true;const lab=data.allocation_lab;if(!lab){text('lab-source','No current strategy allocation bundle attached.');text('lab-status','Supply a completed training/capture bundle to calculate allocations.');$('lab-pdf').disabled=true;return;}text('lab-source',`Observed markets through ${lab.market_session}. Hypothetical evaluation accounts; current client portfolio and mandates are unchanged. Forecast tilts retain the configured 20% cap.`);const strategy=$('lab-strategy'),preset=$('lab-preset');strategy.replaceChildren();preset.replaceChildren();Object.keys(lab.results).forEach(name=>{const o=el('option',human(name));o.value=name;strategy.append(o);});lab.presets.forEach(p=>{const o=el('option',p.label);o.value=p.id;preset.append(o);});strategy.value=labState.strategy;preset.value=labState.preset;if(!strategy.value)strategy.value=Object.keys(lab.results)[0];if(!preset.value)preset.value=lab.presets[0].id;labState.strategy=strategy.value;labState.preset=preset.value;const p=lab.presets.find(p=>p.id===labState.preset);$('lab-probabilities').replaceChildren();lab.regimes.forEach((r,i)=>{const field=el('div',undefined,'field'),label=el('label',cleanLabel(r));label.htmlFor=`lab-prob-${i}`;const input=el('input');input.id=`lab-prob-${i}`;input.type='number';input.min='0';input.max='100';input.step='.1';input.value=(p.weights[r]*100).toFixed(2);input.disabled=!labToken();input.addEventListener('input',queueLabCalculation);field.append(label,input,el('small','Scenario weight · normalized to 100%'));$('lab-probabilities').append(field);});$('lab-quarters').disabled=!labToken();text('lab-service-note',labToken()?'Local computation service connected. Supplied weights automatically recalculate constrained candidate weights and scenarios; no order or client-state updates.':'Snapshot mode: supplied forecast presets automatically switch to their computed allocations and simulations. Custom forecast inputs require the local strategy service.');labState.result=lab.results[labState.strategy][labState.preset];drawLabResult();}
function drawLabResult(){if(document.querySelector('[data-view].active')?.dataset.view==='macro')renderPortfolioIdentity('macro');const r=labState.result;$('lab-risk-summary').replaceChildren();$('lab-weights').replaceChildren();$('lab-risk-budgets').replaceChildren();$('lab-simulation-metrics').replaceChildren();$('lab-assumptions').replaceChildren();if(!r||!r.weights){text('lab-status',r?.reason||'Allocation is unavailable or blocked.');$('lab-pdf').disabled=true;blankChart('lab-risk-chart','No feasible allocation.');blankChart('lab-scenario-chart','No scenario distribution.');return;}$('lab-pdf').disabled=false;text('lab-status',`${human(r.strategy)} · ${r.mode==='latest_model'?'Validation-gated forecast':'Hypothetical supplied macro scenario'} · reconciled capital and risk · no investor promotion.`);[['Forecast annual volatility',pct(r.forecast_annual_volatility)],['Uninvested cash',pct(r.cash)],['Current account drawdown',pct(r.account.drawdown)],['Risk-budget residual',Number(r.risk_budget_error).toExponential(2)]].forEach(([label,value])=>{const card=el('div',undefined,'indicator-card');card.append(el('span',label,'small muted'),el('strong',value));$('lab-risk-summary').append(card);});
 [...data.catalogue.map(i=>i.symbol),'USD_CASH'].forEach(symbol=>{const w=symbol==='USD_CASH'?r.cash:r.weights[symbol]||0,tr=el('tr'),role=r.roles[symbol]||'No role supplied',status=symbol==='USD_CASH'?'Liquidity':w>1e-8?'Allocated in this candidate':symbol==='ALLW'?'Benchmark only':'Not allocated in this fixed strategy';tr.append(el('td',symbol),el('td',`${role} ${status}.`),el('td',pct(w,2)),el('td',pct(r.risk_contributions[symbol],2)));$('lab-weights').append(tr);});
 barsChart('lab-risk-chart',Object.entries(r.risk_contributions).filter(([,v])=>Number.isFinite(v)&&Math.abs(v)>1e-6).sort((a,b)=>Math.abs(b[1])-Math.abs(a[1])).slice(0,12));['Equities','Nominal bonds','Inflation-linked bonds','Gold','Commodities'].forEach((name,i)=>pair($('lab-risk-budgets'),`${name} · requested / feasible sleeve risk`,`${pct(r.requested_risk_budgets?.[i])} / ${pct(r.feasible_risk_budgets?.[i])}`));
 const s=r.simulation;if(s?.status==='CONDITIONAL_RESEARCH_SCENARIOS'){[['Median horizon return',s.median_return],['5th-percentile return',s.p05_return],['95th-percentile drawdown',s.p95_max_drawdown],['Terminal loss frequency',s.terminal_loss_frequency],['Median annualized volatility',s.median_annualized_volatility],['Horizon expected shortfall · 95%',s.horizon_es95_loss],['Paths ending in loss',Number.isInteger(s.terminal_loss_path_count)?`${s.terminal_loss_path_count} of ${s.paths}`:'Unavailable'],['Average loss among losing paths',s.terminal_loss_path_count===0?'No losing paths':s.mean_loss_when_negative]].forEach(([label,v])=>{const card=el('div',undefined,'indicator-card');card.append(el('span',label,'small muted'),el('strong',typeof v==='string'?v:pct(v)));$('lab-simulation-metrics').append(card);});const median=[1,...s.fan[1]],lo=[1,...s.fan[0]],hi=[1,...s.fan[2]],labels=median.map((_,i)=>`${(i/63).toFixed(1)}q`);seriesChart('lab-scenario-chart',median,labels,'var(--accent)',v=>`${v.toFixed(2)}×`,[lo,hi]);text('lab-simulation-note',`${s.paths} conditional paths · ${s.quarters} quarters · horizon VaR 95% ${pct(s.horizon_var95_loss)} · scenario frequency of >5% drawdown ${pct(s.five_percent_drawdown_exceedance)}. VaR and expected shortfall are floored at zero and can read zero with losing paths. These are conditional research estimates, not calibrated probabilities.`);s.assumptions.forEach(note=>$('lab-assumptions').append(el('li',note)));}else{blankChart('lab-scenario-chart','Insufficient regime-specific history.');text('lab-simulation-note',`Simulation blocked: ${human(s?.status)}. No source distribution has been invented.`);}
 $('lab-assumptions').append(el('li','Capital weights and signed Euler variance shares have different meanings. Cash has no stochastic variance under the explicit zero-yield assumption. No future-price or return guarantee.'));
 const offline=data.allocation_lab.pdf_links?.[`${labState.strategy}:${labState.preset}`];$('lab-pdf').textContent=labToken()||offline?'Download selected strategy PDF':'Print selected scenario / save as PDF';}
function queueLabCalculation(){if(!labToken())return;++labState.request;$('lab-retry').hidden=true;$('lab-pdf').disabled=true;clearTimeout(labState.timer);text('lab-status','Recalculating constrained weights and conditional scenarios…');labState.timer=setTimeout(calculateLab,700);}
function parseScenarioPercentages(values){if(values.some(v=>String(v).trim()===''||!Number.isFinite(Number(v))||Number(v)<0||Number(v)>100))throw new Error('Enter each forecast weight between 0 and 100; blank values are not zero.');const total=values.reduce((sum,v)=>sum+Number(v),0);if(total<=0)throw new Error('Forecast weights need a positive total.');return values.map(v=>Number(v)/total);}
async function calculateLab(){
 $('lab-retry').hidden=true;
 $('lab-pdf').disabled=true;
 let normalized;
 try{normalized=parseScenarioPercentages(data.allocation_lab.regimes.map((_,i)=>$(`lab-prob-${i}`).value));}
 catch(error){text('lab-status',error.message+' Previous result remains a dated snapshot.');return;}
 const forecast_weights=Object.fromEntries(data.allocation_lab.regimes.map((r,i)=>[r,normalized[i]]));
 const request=++labState.request;
 text('lab-status','Recalculating constrained weights and conditional scenarios…');
 try{
  const response=await fetch('/api/reallocate',{method:'POST',headers:{'Content-Type':'application/json','Authorization':`Bearer ${labToken()}`},body:JSON.stringify({strategy:labState.strategy,forecast_weights,quarters:Number($('lab-quarters').value),mode:'user_scenario'}),signal:AbortSignal.timeout(30000)});
  if(request!==labState.request)return;
  if(response.status===409||response.status===503){
   text('lab-status','The calculation service is busy. Retry with your current inputs. The previous result remains a dated snapshot.');
   $('lab-retry').hidden=false;
   return;
  }
  const result=await response.json();
  if(request!==labState.request)return;
  if(!response.ok)throw new Error(result.error||'Calculation unavailable');
  labState.result=result;
  const select=$('lab-preset');
  let custom=[...select.options].find(o=>o.value==='custom');
  if(!custom){custom=el('option','Custom supplied forecast');custom.value='custom';custom.disabled=true;select.append(custom);}
  select.value='custom';
  drawLabResult();
 }catch(error){
  if(request!==labState.request)return;
  text('lab-status',`Calculation unavailable. ${error.message}. The previous result remains a dated snapshot.`);
 }
}
async function downloadLabPdf(){
 const token=labToken(),r=labState.result;
 if(!r||$('lab-pdf').disabled||labState.downloadPending)return;
 if(token){
  const revision=labState.request;
  labState.downloadPending=true;
  $('lab-pdf').disabled=true;
  try{
   const response=await fetch('/api/scenario-pdf',{method:'POST',headers:{'Content-Type':'application/json','Authorization':`Bearer ${token}`},body:JSON.stringify({result_id:r.result_id}),signal:AbortSignal.timeout(30000)});
   if(revision!==labState.request)return;
   if(response.status===409||response.status===503){text('lab-status','The report service is busy. Select Download again to retry this scenario.');return;}
   if(!response.ok)throw new Error(response.status===400?'This scenario report is unavailable. Recalculate to create a current report.':'Could not download the report. Try again.');
   const blob=await response.blob();
   if(revision!==labState.request)return;
   const url=URL.createObjectURL(blob),a=el('a');
   a.href=url;
   a.download='macro-driven-strategy-report.pdf';
   a.click();
   setTimeout(()=>URL.revokeObjectURL(url),1000);
  }catch(error){if(revision===labState.request)text('lab-status',error.message);}
  finally{
   labState.downloadPending=false;
   if(revision===labState.request)$('lab-pdf').disabled=false;
  }
  return;
 }
 const link=data.allocation_lab.pdf_links?.[`${labState.strategy}:${labState.preset}`];
 if(link){const a=el('a');a.href=link;a.download='macro-driven-strategy-report.pdf';a.click();}
 else window.print();
}
$('lab-retry').addEventListener('click',calculateLab);
$('trained-strategy').addEventListener('change',()=>{drawTraining();renderPortfolioIdentity('training');});$('lab-strategy').addEventListener('change',()=>{labState.strategy=$('lab-strategy').value;renderPortfolioIdentity('macro');renderAllocationLab();});$('lab-preset').addEventListener('change',()=>{labState.preset=$('lab-preset').value;renderAllocationLab();});$('lab-quarters').addEventListener('change',queueLabCalculation);$('lab-pdf').addEventListener('click',downloadLabPdf);



$('download-pdf').addEventListener('click',async event=>{if(!labToken())return;event.preventDefault();try{const response=await fetch('/api/portfolio-pdf',{method:'POST',headers:{'Content-Type':'application/json','Authorization':`Bearer ${labToken()}`},body:JSON.stringify({profile_id:plan().id})});if(!response.ok)throw new Error('Saved portfolio PDF unavailable');const blob=await response.blob(),url=URL.createObjectURL(blob),a=el('a');a.href=url;a.download='saved-investor-portfolio.pdf';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}catch(error){text('announcement',error.message);}});
selectPlan(0);

// Strategic reference: independent of archived investor plans.
let newsData=data.news||{headlines:[],sources:[],status:'UNAVAILABLE'};
const growthVisible=new Set(Object.keys(data.growth_resilience?.chart.series||{}));
function renderGrowth(){const g=data.growth_resilience;if(!g){text('growth-period','Benchmark requires a verified market capture.');return;}const m=g.metrics[g.name];$('growth-stats').replaceChildren();[['Common-history CAGR',pct(m.cagr),'Retrospective, after modeled costs'],['Observed max drawdown',pct(m.maximum_drawdown),'Measured outcome; no fixed ceiling'],['Annualized volatility',pct(m.annual_volatility),'Common observed daily history'],['Growth / diversifiers','60% / 40%','20 positions · unlevered']].forEach(([label,value,note])=>{const card=el('div',undefined,'growth-stat');card.append(el('span',label),el('strong',value),el('small',note));$('growth-stats').append(card);});text('growth-period',`${g.start} — ${g.end} · ${g.sessions.toLocaleString()} shared observed sessions · monthly close rebalancing · no pre-inception filling`);$('growth-comparison').replaceChildren();Object.entries(g.metrics).forEach(([name,x])=>{const tr=el('tr');[name,pct(x.cagr),pct(x.annual_volatility),pct(x.maximum_drawdown),pct(x.daily_expected_shortfall95,2)].forEach(v=>tr.append(el('td',v)));$('growth-comparison').append(tr);});$('growth-chart-legend').replaceChildren();Object.keys(g.chart.series).forEach((name,i)=>{const b=el('button',name);b.classList.add('growth-series-toggle');b.style.setProperty('--series-color',palette[i]);b.setAttribute('aria-pressed',String(growthVisible.has(name)));b.addEventListener('click',()=>{if(growthVisible.has(name))growthVisible.delete(name);else growthVisible.add(name);b.setAttribute('aria-pressed',String(growthVisible.has(name)));drawGrowthChart();});$('growth-chart-legend').append(b);});$('growth-geography').replaceChildren();[['US equity sleeves','40%','Broad earnings plus technology, industrials, healthcare, defensive sectors, energy and insurance.'],['Developed ex-US equity','10%','VEA spans developed markets; underlying country weights vary.'],['Emerging markets','8%','VWO adds emerging country exposure with political and currency risks.'],['Japan tilt','2%','EWJ overlaps Japan exposure already present in VEA.'],['Economic diversifiers','35%','Bonds, inflation-linked debt, gold, commodities, managed futures and invested reserves.'],['Uninvested cash','5%','USD liquidity; no unverified cash return assumed.']].forEach(([name,w,detail])=>{const row=el('div',undefined,'growth-geography-row');row.append(el('strong',`${name} · ${w}`),el('span',detail));$('growth-geography').append(row);});const sim=g.simulation;const s=$('growth-simulation');s.replaceChildren();pair(s,'Median total return',pct(sim.terminal_return_quantiles.median));pair(s,'5th / 95th percentile',`${pct(sim.terminal_return_quantiles.p05)} / ${pct(sim.terminal_return_quantiles.p95)}`);pair(s,'Ending-loss frequency',pct(sim.terminal_loss_frequency));pair(s,'95th-percentile drawdown',pct(sim.p95_drawdown_magnitude));pair(s,'Sampled paths',sim.paths.toLocaleString());$('growth-limits').replaceChildren();g.limitations.forEach(v=>$('growth-limits').append(el('li',v)));renderGrowthAssets();drawGrowthChart();}
function renderGrowthAssets(){const g=data.growth_resilience;if(!g)return;const query=$('growth-search').value.toLowerCase();$('growth-assets').replaceChildren();g.assets.filter(a=>`${a.symbol} ${a.role} ${a.geography} ${a.purpose}`.toLowerCase().includes(query)).forEach(a=>{const tr=el('tr'),label=el('td');label.append(el('strong',a.symbol),el('small',a.role),el('small',a.purpose));tr.append(label,el('td',pct(a.weight)),el('td',pct(a.variance_share)));$('growth-assets').append(tr);});}
let growthGeometry=null;
function drawGrowthChart(){const g=data.growth_resilience;if(!g)return;const c=$('growth-chart'),ctx=c.getContext('2d'),W=c.width,H=c.height,L=66,R=20,T=20,B=38,dd=$('growth-chart-mode').value==='drawdown';ctx.clearRect(0,0,W,H);const series=Object.entries(g.chart.series).filter(([n])=>growthVisible.has(n)).map(([n,a])=>{let peak=1;return[n,a.map(v=>{peak=Math.max(peak,v);return dd?v/peak-1:v*10000;})];});let lo=dd?0:10000,hi=dd?0:10000;series.forEach(([,a])=>a.forEach(v=>{lo=Math.min(lo,v);hi=Math.max(hi,v);}));const pad=Math.max(hi-lo,dd?.05:1000)*.12;lo-=pad;hi+=pad;const count=g.chart.dates.length,x=i=>L+i/(count-1)*(W-L-R),y=v=>H-B-(v-lo)/(hi-lo)*(H-T-B);ctx.font='12px sans-serif';for(let i=0;i<5;i++){const v=lo+(hi-lo)*i/4,Y=y(v);ctx.strokeStyle=tone('chart-grid');ctx.beginPath();ctx.moveTo(L,Y);ctx.lineTo(W-R,Y);ctx.stroke();ctx.fillStyle=tone('chart-ink');ctx.fillText(dd?pct(v):Math.round(v).toLocaleString(),4,Y+4);}series.forEach(([name,a])=>{ctx.strokeStyle=paint(palette[Object.keys(g.chart.series).indexOf(name)]);ctx.lineWidth=2.5;ctx.beginPath();a.forEach((v,i)=>i?ctx.lineTo(x(i),y(v)):ctx.moveTo(x(i),y(v)));ctx.stroke();});for(let i=0;i<=4;i++){const index=Math.round((count-1)*i/4);ctx.fillStyle=tone('chart-ink');ctx.fillText(g.chart.dates[index].slice(0,7),Math.min(W-65,Math.max(L,x(index)-25)),H-10);}growthGeometry={L,R,W,count,series,dd};text('growth-chart-readout',dd?'Chart uses sampled closes; table max drawdowns use every daily observation.':'Hover across the chart for dated reference values. Select a legend to compare portfolios.');}
$('growth-chart').addEventListener('mousemove',event=>{if(!growthGeometry)return;const g=growthGeometry,b=event.currentTarget.getBoundingClientRect(),x=(event.clientX-b.left)/b.width*g.W,i=Math.max(0,Math.min(g.count-1,Math.round((x-g.L)/(g.W-g.L-g.R)*(g.count-1))));text('growth-chart-readout',`${data.growth_resilience.chart.dates[i]} · ${g.series.map(([n,a])=>`${n}: ${g.dd?pct(a[i]):'$'+Math.round(a[i]).toLocaleString()}`).join(' · ')}`);});
function renderNews(){const q=$('news-search').value.toLowerCase(),topic=$('news-topic').value;const rows=(newsData.headlines||[]).filter(h=>(topic==='all'||h.topic===topic)&&`${h.title} ${h.source}`.toLowerCase().includes(q));text('news-status',`${human(newsData.status)} · retrieved ${newsData.fetched_at?new Date(newsData.fetched_at).toLocaleString():'not available'}${newsData.original_fetched_at?' · preserved headlines from '+new Date(newsData.original_fetched_at).toLocaleString():''}. ${labToken()?'Service checks public feeds every five minutes while this viewer is open.':'Saved snapshot: start the authenticated local service for live refresh.'}`);$('news-sources').replaceChildren();(newsData.sources||[]).forEach(s=>$('news-sources').append(el('span',`${s.source}: ${human(s.status)}${s.scope?' · '+s.scope:''}`)));$('news-items').replaceChildren();rows.slice(0,40).forEach(h=>{const card=el('article',undefined,'news-item'),link=el('a',h.title);try{const u=new URL(h.url);if(u.protocol!=='https:')return;link.href=u.href;}catch{return;}link.target='_blank';link.rel='noopener noreferrer';card.append(el('span',h.topic,'news-topic'),link,el('small',`${h.source} · ${new Date(h.published_at).toLocaleString()}${h.aged?' · older headline':''}${h.retained?' · retained from a previous fetch':''}`));$('news-items').append(card);});if(!rows.length)$('news-items').append(el('p','No matching headlines. Source failures and filtered results are not evidence of a quiet market.'));}
async function refreshNews(){if(!labToken()){renderNews();return;}const button=$('news-refresh');button.disabled=true;try{const r=await fetch('/api/news',{headers:{Authorization:`Bearer ${labToken()}`}});if(!r.ok)throw Error('News service unavailable');newsData=await r.json();renderNews();}catch(error){renderNews();text('news-status',`${error.message}. Showing a dated snapshot from ${newsData.fetched_at||'unknown time'}.`);}finally{button.disabled=false;}}
$('growth-search').addEventListener('input',renderGrowthAssets);$('growth-chart-mode').addEventListener('change',drawGrowthChart);$('news-search').addEventListener('input',renderNews);$('news-topic').addEventListener('change',renderNews);$('news-refresh').addEventListener('click',refreshNews);
renderGrowth();renderNews();if(labToken()){if(typeof pilotResearchPayload==='undefined')refreshNews();setInterval(()=>{if(!document.hidden&&!document.querySelector('[data-panel="news"]').hidden)refreshNews();},300000);}if(data.growth_resilience&&typeof pilotResearchPayload==='undefined')view('growth');

function renderPortfolioIdentity(viewName){const node=$('portfolio-identity');if(!node)return;node.replaceChildren();if(viewName==='observations'){node.append(el('strong','Forward observation evidence · read-only'),el('span','Local scheduler status and separately registered shadow accounts. This panel does not display a broker account or change saved allocations.'));return;}if(viewName==='dynamic'){const d=data.dynamic_portfolio?.snapshot;node.append(el('strong','Separate unapproved dynamic portfolio'),el('span',d?`Valuation ${d.decision_session} · contract ${d.contract.contract_id}`:'No verified dynamic snapshot'));return;}if(viewName==='engines'){node.append(el('strong','Separate unapproved challenger evidence'),el('span',`Market session ${data.return_engines?.assessment?.market_session||'unavailable'} · incumbents and registered client allocations unchanged.`));return;}const key=viewName==='growth'?'Growth_Resilience_reference':viewName==='training'?$('trained-strategy').value:viewName==='macro'?labState.strategy:null;const c=data.portfolio_contracts?.[key];const scenario=viewName==='macro'?labState.result:null;if(scenario&&scenario.result_id!==data.allocation_lab?.results?.[labState.strategy]?.latest_model?.result_id){node.append(el('strong',`${human(scenario.strategy)} · selected scenario`),el('span',`Valuation ${scenario.market_session} · scenario ${scenario.result_id}`),el('small','This calculation identity is also printed in its PDF. Scenario weights differ from the registered current-allocation contract.'));return;}if(c){node.append(el('strong',`${human(c.portfolio_key)} · ${c.policy_version}`),el('span',`Valuation ${c.valuation_session} · model ${c.model_run_id} · contract ${c.contract_id.slice(0,16)}`),el('small',`${human(c.performance_basis)}. Costs: 15 bps on actual risky-asset dollars traded; zero unverified cash yield.`));}else{node.append(el('strong','Archived investor illustration'),el('span',`Saved portfolio ${plan().id} · valuation ${plan().price_session}. Separate from the current strategic benchmark and macro strategy accounts.`));}}

function renderReturnEngines(){const block=data.return_engines,selector=$('engine-selector');if(!selector)return;if(!block){text('engine-basis','No reconciled return-engine assessment attached.');return;}if(!selector.options.length)block.assessment.strategies.forEach(row=>{const o=el('option',human(row.name));o.value=row.name;selector.append(o);});const r=block.assessment.strategies.find(row=>row.name===selector.value),check=block.robustness.strategies.find(row=>row.name===r.name),m=r.metrics; text('engine-basis',`${block.assessment.protocol.evaluation.start} — ${block.assessment.market_session} · frozen retrospective design · 15 bps modeled costs on actual asset dollars traded. Includes current/reused evaluation periods; no untouched historical validation is claimed.`);$('engine-metrics').replaceChildren();[['Annualized return',pct(m.cagr)],['Annual volatility',pct(m.annual_volatility)],['Maximum drawdown',pct(m.maximum_drawdown)],['Latest reset year',pct(r.latest_year_reset.total_return)]].forEach(([label,value])=>{const card=el('div',undefined,'growth-stat');card.append(el('span',label),el('strong',value));$('engine-metrics').append(card);});$('engine-windows').replaceChildren();Object.entries(r.windows).forEach(([window,v])=>{const tr=el('tr');[window,pct(v.total_return),pct(v.cagr),pct(v.annual_volatility),pct(v.maximum_drawdown)].forEach(x=>tr.append(el('td',x)));$('engine-windows').append(tr);});text('engine-costs',`Latest-year reset returns at 0 / 15 / 30 bps modeled cost: ${['0.0','0.0015','0.003'].map(k=>pct(r.cost_sensitivity_latest_year[k]?.total_return)).join(' / ')}. Adaptive cost reruns keep the declared model fixed.`);text('engine-comparison',`Incumbent latest year: ${pct(r.incumbent_latest_year.total_return)}. Risk-matched 60/40 historical CAGR: ${pct(check.risk_matched_60_40.cagr)}. Robust positive lower confidence bound versus the matched reference: ${check.robust_positive_lower_bound?'Yes':'No'}. Independent trade replay: ${check.trade_replay_reconciled?'reconciled':'blocked'}.`);$('engine-weights').replaceChildren();[...data.catalogue.map(i=>i.symbol),'USD_CASH'].forEach(symbol=>{const tr=el('tr');[symbol,pct(symbol==='USD_CASH'?r.candidate.cash:r.candidate.weights[symbol]||0),symbol==='USD_CASH'?'0%':pct(r.candidate.risk_shares?.[symbol])].forEach(x=>tr.append(el('td',x)));$('engine-weights').append(tr);});$('engine-episodes').replaceChildren();Object.entries(check.episodes).forEach(([name,v])=>pair($('engine-episodes'),human(name),`${pct(v.total_return)} return · ${pct(v.maximum_drawdown)} max decline`));$('engine-limitations').replaceChildren();block.assessment.limitations.forEach(note=>$('engine-limitations').append(el('li',note)));}
$('engine-selector').addEventListener('change',renderReturnEngines);renderReturnEngines();

function renderDynamic(){const b=data.dynamic_portfolio;if(!b){text('dynamic-status','No verified dynamic snapshot attached.');return;}const d=b.snapshot,m=b.assessment.metrics['15bps'];text('dynamic-status',`Valuation ${d.decision_session} · ${human(d.regime)} · contract ${d.contract.contract_id}. ${d.mix_note||'Current market-weighted candidate.'} Replayed ${b.assessment.start} through ${b.assessment.end}; not a live account.`);$('dynamic-summary').replaceChildren();[['Current forecast volatility',pct(d.forecast_volatility)],['Current cash',pct(d.cash)],['Historical CAGR · 15 bps',pct(m.cagr)],['Historical max drawdown',pct(m.maximum_drawdown)]].forEach(([k,v])=>{const n=el('div',undefined,'growth-stat');n.append(el('span',k),el('strong',v));$('dynamic-summary').append(n);});$('dynamic-mix').replaceChildren();Object.entries(d.engine_mix).forEach(([k,v])=>pair($('dynamic-mix'),human(k),pct(v)));const q=$('dynamic-search').value.trim().toLowerCase();$('dynamic-weights').replaceChildren();[...data.catalogue.map(i=>i.symbol),'USD_CASH'].filter(s=>`${s} ${b.roles?.[s]||''}`.toLowerCase().includes(q)).forEach(s=>{const r=el('tr');[s,b.roles?.[s]||names[s]||'Liquidity',pct(s==='USD_CASH'?d.cash:d.weights[s]||0,2),pct(s==='USD_CASH'?0:d.risk_shares[s]||0,2)].forEach(v=>r.append(el('td',v)));$('dynamic-weights').append(r);});$('dynamic-costs').replaceChildren();Object.entries(b.assessment.metrics).forEach(([k,v])=>pair($('dynamic-costs'),`${k} modeled trading cost`,`${pct(v.cagr)} CAGR · ${pct(v.maximum_drawdown)} maximum drawdown`));const h=b.history||[],metric=$('dynamic-chart-metric').value;seriesChart('dynamic-chart',h.map(r=>r[metric]),h.map(r=>r.date),'var(--accent)',metric==='equity'?v=>`${v.toFixed(2)}×`:v=>pct(v));$('dynamic-pdf').disabled=false;}
$('dynamic-search').addEventListener('input',renderDynamic);$('dynamic-chart-metric').addEventListener('change',renderDynamic);$('dynamic-pdf').addEventListener('click',async()=>{const b=data.dynamic_portfolio;if(!b)return;const token=labToken();if(!token){const a=el('a');a.href=b.pdf;a.download=b.pdf;a.click();return;}try{const response=await fetch('/api/portfolio-pdf',{method:'POST',headers:{'Content-Type':'application/json','Authorization':`Bearer ${token}`},body:JSON.stringify({profile_id:b.snapshot.contract.contract_id})});if(!response.ok)throw Error('Verified report unavailable');const blob=await response.blob();download(b.pdf,blob,'application/pdf');}catch(e){text('dynamic-status',e.message);}});renderDynamic();

// Local diagnostics never replace the sealed financial payload.
if(typeof pilotResearchPayload==='undefined'){
Object.entries(titles).forEach(([key,label])=>{const o=el('option',label);o.value=key;$('section-jump').append(o);});
$('section-jump').value=document.querySelector('.nav.active')?.dataset.view||'overview';
$('section-jump').addEventListener('change',event=>view(event.target.value));
}
text('terminal-session',`MARKET DATA / ${data.training?.market_session||plan().price_session} · DAILY CLOSE`);
function clock(){const n=new Date();text('workspace-clock',new Intl.DateTimeFormat(undefined,{hour:'2-digit',minute:'2-digit',second:'2-digit',timeZoneName:'short'}).format(n));}clock();setInterval(clock,1000);
if(typeof pilotResearchPayload==='undefined'){
  const applyMode=dark=>{
    document.body.classList.toggle('night',dark);
    $('theme-toggle').setAttribute('aria-pressed',String(dark));
    text('theme-toggle',dark?'Day mode':'Night mode');
  };
  let mode='dark';
  try{mode=localStorage.getItem('regime.theme')||mode;}catch{}
  applyMode(mode!=='light');
  $('theme-toggle').addEventListener('click',()=>{
    const dark=!document.body.classList.contains('night');
    applyMode(dark);
    try{localStorage.setItem('regime.theme',dark?'dark':'light');}catch{}
    document.dispatchEvent(new Event('regime:palette'));
  });
}
function renderOperationsPipeline(pipeline, target) {
 if(!target)return;
 target.replaceChildren();
 const summary=el('p',`Pipeline ${human(pipeline?.status)}${pipeline?.stage ? ' · ' + human(pipeline.stage) : ''}`);
 const last=el('p',pipeline?.finished_at ? `Last finished ${new Date(pipeline.finished_at).toLocaleString()}` : 'No completed run recorded.','small muted');
 target.append(summary,last);
 for(const [name,stage] of Object.entries(pipeline?.stages||{})){
  const elapsed=Number.isFinite(stage.duration_seconds) ? ` · ${stage.duration_seconds.toFixed(2)} s` : '';
  pair(target,human(name),human(stage.status)+elapsed);
 }
}
let observationsBusy=false;
async function refreshObservations(){
 if(observationsBusy)return;
 if(!labToken()){text('observations-status','Saved file view: runtime monitoring requires the authenticated local service. No live status is available in this file.');$('observations-refresh').disabled=true;return;}
 observationsBusy=true;$('observations-refresh').disabled=true;
 try{const response=await fetch('/api/observations',{headers:{Authorization:`Bearer ${labToken()}`},signal:AbortSignal.timeout(10000)});if(!response.ok)throw Error('Observation service unavailable');const r=await response.json(),p=r.prospective||{},f=p.forecast_outcomes||{};
 $('observations-summary').replaceChildren();[['Scheduler heartbeat',r.scheduler?.heartbeat_recent?(r.scheduler.healthy?'Recent check':'Recent · '+human(r.scheduler.status)):'Missing / delayed'],['Current eligible session',r.current_expected_session||r.expected_session],['Decision observations',p.observed_decision_sessions??'Unavailable'],['Forward return sessions',p.return_sessions??'Unavailable']].forEach(([label,value])=>{const n=el('div',undefined,'macro-card');n.append(el('span',label),el('strong',String(value)));$('observations-summary').append(n);});
 const timestamp = value => value && Number.isFinite(Date.parse(value)) ? new Date(value).toLocaleString() : 'unavailable';
 const source = r.evidence_source === 'SEALED_SNAPSHOT' ? 'Saved evidence' : 'Runtime evidence';
 text('observations-status',`${source} as of ${timestamp(r.checked_at)} · scheduler ${human(r.scheduler?.status||'unavailable')} · checked ${timestamp(r.scheduler?.checked_at)} · observation session ${p.last_session||'unavailable'}.`);
 $('observations-rows').replaceChildren();const cohorts = [['Prospective', p.metrics], ['Institutional', r.cohorts?.institutional?.metrics], ['Dynamic', r.cohorts?.dynamic?.metrics]];
 for (const [label, metrics] of cohorts) {
  for (const [name, m] of Object.entries(metrics || {})) {
   if (!m || typeof m !== 'object') continue;
   const tr=el('tr');
   [`${human(name)} · ${label}`,m.return_sessions?pct(m.total_return):'Not yet observed',m.return_sessions?pct(m.maximum_drawdown):'Not yet observed',m.return_sessions??'Unavailable',pct(m.cost_as_initial_capital,3)].forEach(v=>tr.append(el('td',String(v))));
   $('observations-rows').append(tr);
  }
 }
 if (!$('observations-rows').children.length) {
  const row=el('tr'), cell=el('td','No verified forward observations available.');
  cell.colSpan=5;row.append(cell);$('observations-rows').append(row);
 }
 renderOperationsPipeline(r.pipeline,$('operations-pipeline'));
 const outcomes=$('observations-forecast');
 outcomes.replaceChildren();
 const classifier=data.training?.classifier, gate=classifier?.latest_gate;
 const paired=(count,model,baseline)=>Number.isInteger(count)&&count>0&&[model,baseline].every(x=>Number.isFinite(x)&&x>=0&&x<=2);
 const historical=paired(gate?.mature_predictions,gate?.brier_model,gate?.brier_baseline);
 const observed=paired(f.matured,f.model_brier,f.baseline_brier);
 const alpha=classifier?.latest_forecast;
 const active=historical&&gate.enabled===true&&gate.brier_model<gate.brier_baseline&&alpha?.enabled===true&&alpha.input_valid===true;
 pair(outcomes,'Predictive alpha',active?'Historical gate passed · research only':alpha?.trained&&alpha.input_valid?'Shadow only · baseline retained':'Forecast unavailable');
 if(historical){
  pair(outcomes,'Historical gate · '+data.training.market_session,gate.mature_predictions+' matured predictions');
  pair(outcomes,'Historical model Brier',score(gate.brier_model));
  pair(outcomes,'Historical baseline Brier',score(gate.brier_baseline));
 }
 pair(outcomes,'Registered forecasts',String(f.registered??'Unavailable'));
 pair(outcomes,'Matured forecasts',String(f.matured??'Unavailable'));
 if(f.unavailable)pair(outcomes,'Missing outcome inputs',String(f.unavailable));
 const pending=f.registered>0&&f.matured===0&&f.registered>(f.unavailable??0)?'Awaiting maturity':'Unavailable';
 pair(outcomes,'Prospective model Brier',observed?score(f.model_brier):pending);
 pair(outcomes,'Prospective baseline Brier',observed?score(f.baseline_brier):pending);
 pair(outcomes,'Scoring rule','Lower is better · compare within each period');
 }catch(error){text('observations-status',`${error.message}. Any retained values are from the previous read; they have not been refreshed.`);}finally{observationsBusy=false;$('observations-refresh').disabled=false;}
}
$('observations-refresh').addEventListener('click',refreshObservations);if(typeof pilotResearchPayload==='undefined')refreshObservations();setInterval(()=>{if(!document.hidden&&!document.querySelector('[data-panel="observations"]').hidden)refreshObservations();},60000);

let dashboardBusy=false;
async function refreshDashboard(){
 if(!labToken()||dashboardBusy||document.hidden)return;
 dashboardBusy=true;
 try{
  const response=await fetch('/api/dashboard-status',{headers:{Authorization:`Bearer ${labToken()}`},signal:AbortSignal.timeout(15000)});
  if(!response.ok)throw Error('Dashboard refresh unavailable');
  const status=await response.json();
  if(status.version!==data.training?.run_id){location.reload();return;}
  text('terminal-session',`MARKET DATA / ${status.market_session} · DAILY CLOSE${status.stale?' · STALE':''}${status.error?' · UPDATE FAILED':''}`);
 }catch(error){text('terminal-session',`MARKET DATA / ${data.training?.market_session||'unavailable'} · CONNECTION LOST · RETAINED SNAPSHOT`);}
 finally{dashboardBusy=false;}
}
refreshDashboard();setInterval(refreshDashboard,60000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden){refreshDashboard();if(!document.querySelector('[data-panel="observations"]').hidden)refreshObservations();if(!document.querySelector('[data-panel="news"]').hidden)refreshNews();}});

function installChartInspector(canvas,values,labels,formatter){
 let readout=canvas.nextElementSibling;if(!readout?.classList.contains('series-readout')){readout=el('p','Hover or use arrow keys to inspect dated values.','series-readout small muted');readout.setAttribute('aria-live','polite');canvas.after(readout);}
 canvas.tabIndex=0;canvas.setAttribute('aria-describedby',canvas.id+'-readout');readout.id=canvas.id+'-readout';let selected=values.length-1;
 const inspect=i=>{selected=Math.max(0,Math.min(values.length-1,i));readout.textContent=`${labels[selected]} · ${formatter(values[selected])}`;};
 inspect(selected);
 canvas.onpointermove=event=>{const rect=canvas.getBoundingClientRect(),x=(event.clientX-rect.left)/rect.width*canvas.width;inspect(Math.round((x-86)/(canvas.width-116)*(values.length-1)));};
 canvas.onkeydown=event=>{if(['ArrowLeft','ArrowRight','Home','End'].includes(event.key)){event.preventDefault();inspect(event.key==='Home'?0:event.key==='End'?values.length-1:selected+(event.key==='ArrowLeft'?-1:1));}};
}

if($("catalogue-count"))text("catalogue-count",String(data.catalogue.length));

$('full-universe').addEventListener('change',renderUniverse);
document.addEventListener('regime:palette',()=>{
  for(const redraw of [...chartRedraws.values()])redraw();
  drawRisk();
  drawDonut();
  if(plan().simulations)drawFan();
  if(data.growth_resilience)drawGrowthChart();
});
