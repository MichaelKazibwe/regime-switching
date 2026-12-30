const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const themes={
"Atlas Ocean":["#06131c","#081b25","#102630","#173743","#12303e","#294450","#e0eef2","#a2bbc5","#7a99a7","#4dc9bd","#c9aa72","#0a1c25","#07131a","#45c3a6","#e48288","#77a9db"],
"Obsidian Carbon":["#080a0d","#0b0d10","#191e25","#222b36","#161b22","#303744","#e6e9ee","#a8b2c2","#8590a0","#6eb9ff","#c9aa72","#10141a","#08090b","#47d7be","#f08087","#8caaff"],
"Sovereign Midnight":["#060b14","#080f1c","#142238","#1e3049","#142238","#2c3c54","#e8edf4","#aab8ca","#8495ad","#c9aa72","#c9aa72","#0d1728","#070c16","#36b9a0","#e48288","#77a9db"],
"Meridian Ivory":["#eae8df","#f5f3ed","#fcfbf7","#e6e8df","#e5e5dc","#d4d8cf","#20312b","#56685e","#64766a","#203d35","#92713c","#efeee6","#e4e6dc","#187452","#a73546","#426b9b"],
"Arctic Platinum":["#dfe5ec","#edf1f5","#ffffff","#e2e8f0","#e6ecf3","#ccd6e1","#203043","#526578","#63778b","#426b9b","#92713c","#e7edf3","#dfe6ee","#087b63","#b13d4c","#426b9b"]};
const pages={
home:["Global Command Centre","◎","The world today.","Discover the connections between economic conditions, markets and investment strategy."],
markets:["Market Pulse","⌁","Markets in perspective.","Explore cross-asset momentum and the relationships between markets."],
atlas:["Economic Atlas","◈","Explore the world economy.","A geographical lens on growth, inflation and monetary policy."],
compass:["Regime Compass","◉","The economic compass.","Explore the saved regime probabilities, their baseline and uncertainty."],
portfolio:["Capital Cockpit","▣","Capital in perspective.","Portfolio positioning, historical evidence and comparative investment performance."],
allocation:["Capital Architecture","◫","Where capital meets risk.","Follow capital, variance contributions and exposures through your portfolio."],
strategies:["Strategy Arena","◇","Compare investment profiles.","Evaluate historical strategy references using comparable evidence."],
asset:["Asset Dossier","◧","Asset intelligence.","Investigate holdings, portfolio relevance and historical momentum."],
forecast:["Intelligence Studio","✧","Look beyond the point estimate.","Explore model evidence, uncertainty and contextual explanations."],
risk:["Risk Observatory","⬡","Beyond volatility.","Understand downside sensitivity, concentration and the difference between routine variability and stress."],
scenario:["Economic Time Machine","◷","Reimagine the economy.","Explore past, present and illustrative future scenario sensitivities."],
quant:["Quant Terminal","∿","Investigate the evidence.","A compact research environment for econometrics, optimisation and model diagnostics."],
performance:["Performance Theatre","▥","Performance through time.","Compare historical references, drawdowns and evidence windows."],
wealth:["Wealth Architecture","◒","Your financial future.","Explore financial goals, funding requirements and the power of compounding."],
reports:["Intelligence Publications","▤","The REGIME journal.","Research briefings and investment evidence in an editorial reading experience."],
operations:["Operations Centre","≡","Decisions, with evidence.","Track research review, governance and model evolution without implying trading authority."],
workspace:["My REGIME","◉","Your research environment.","Save investigations and personalise the workspace."],
universe:["Intelligence Universe","⊛","Everything is connected.","Explore an illustrative map of economic and investment relationships."],
models:["Model Evolution","⟳","Intelligence that evolves.","Inspect monitoring, challenger evaluation and model lifecycle safeguards."]};
const modes={
Macro:{icon:"◎",theme:"Atlas Ocean",home:"home",groups:[["Discover",["home","markets","atlas","compass","universe"]],["Explore",["scenario","forecast","reports"]],["Capital",["portfolio","strategies","risk"]]]},
Wealth:{icon:"◒",theme:"Meridian Ivory",home:"wealth",groups:[["My wealth",["wealth","portfolio","allocation","performance"]],["Planning",["risk","scenario","reports"]]]},
Research:{icon:"◇",theme:"Atlas Ocean",home:"strategies",groups:[["Research",["strategies","asset","forecast","markets","compass"]],["Analysis",["performance","scenario","universe","reports"]]]},
Institutional:{icon:"▣",theme:"Sovereign Midnight",home:"portfolio",groups:[["Capital",["portfolio","allocation","risk","performance","wealth"]],["Governance",["operations","models","strategies","reports"]]]},
Quant:{icon:"∿",theme:"Obsidian Carbon",home:"quant",groups:[["Laboratory",["quant","forecast","performance","scenario"]],["Model operations",["models","strategies","operations","reports"]]]}
};
const prefs=(()=>{try{return JSON.parse(localStorage.getItem("regime-sovereign-v1")||"{}")??{}}catch{return {}}})();
let mode=Object.hasOwn(modes,prefs.mode)?prefs.mode:"Macro",page=Object.hasOwn(pages,location.hash.slice(1))?location.hash.slice(1):modes[mode].home,theme=Object.hasOwn(themes,prefs.theme)?prefs.theme:modes[mode].theme,depth=["Explorer","Professional","Expert"].includes(prefs.depth)?prefs.depth:"Professional",saved=Array.isArray(prefs.saved)?prefs.saved.filter(k=>typeof k==="string"&&Object.hasOwn(pages,k)):[],view={},selectedAsset="",selectedRegion="United States",scenario={growth:0,inflation:0,rates:0},plan={capital:100000,monthly:500,rate:6,years:10},sort="CAGR",focused=false;
const colors=["#9bafbc","#4dc9bd","#438f88","#d9b474","#77a9db","#b7a1d8"];
const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function persist(){try{localStorage.setItem("regime-sovereign-v1",JSON.stringify({mode,theme,depth,saved}))}catch{}}
function applyTheme(){let keys=["bg","canvas","surface","elev","panel","line","fg","muted","faint","accent","gold","sidebar","rail","good","bad","blue"];themes[theme].forEach((v,i)=>document.documentElement.style.setProperty("--"+keys[i],v));document.documentElement.classList.toggle("light-palette",["Meridian Ivory","Arctic Platinum"].includes(theme));document.documentElement.style.colorScheme=["Meridian Ivory","Arctic Platinum"].includes(theme)?"light":"dark";$("#theme").value=theme}
function go(p){if(!Object.hasOwn(pages,p))return;page=p;if(location.hash!=="#"+p)history.pushState(null,"","#"+p);$("#sidebar").classList.remove("mobile-show");render();window.scrollTo(0,0)}
function changeMode(m){mode=m;theme=modes[m].theme;persist();go(modes[m].home)}
function button(p,t){return '<button class="btn" data-page="'+p+'">'+t+'</button>'}
function title(t,side=""){return '<div class="cardhead"><h2>'+t+'</h2>'+side+'</div>'}
function card(span,content,cl=""){return '<section class="card pad span'+span+' '+cl+'">'+content+'</section>'}
function tag(t){return '<span class="tag">'+t+'</span>'}
function kpi(t,v,n="",c=""){return '<div class="card kpi span3"><button data-object="'+esc(t)+'"><span>'+t+'</span><strong class="'+c+'">'+v+'</strong><small>'+n+'</small></button></div>'}
function line(t,v,c=""){return '<div class="metricline"><span>'+t+'</span><strong class="'+c+'">'+v+'</strong></div>'}
const pct=n=>finite(n)?n.toFixed(2)+"%":"Unavailable",sign=n=>finite(n)?(n>0?"+":"")+n.toFixed(2)+"%":"Unavailable";
function bar(t,v,max=100,c="var(--accent)",label=sign(v)){return '<div class="barrow"><div class="metricline"><span>'+t+'</span><strong>'+label+'</strong></div><div class="bar"><span style="width:'+Math.min(100,Math.abs(v)/max*100)+'%;background:'+c+'"></span></div></div>'}
function note(t){return '<p class="subnote">'+t+'</p>'}
function canvas(kind,cl="",label="Analytical visualisation"){return '<canvas class="canvas '+cl+'" data-chart="'+kind+'" role="img" aria-label="'+label+'"></canvas>'}
function tabs(id,opts,def){let v=view[id]||def||opts[0];return '<div class="tabs">'+opts.map(o=>'<button class="'+(v===o?'active':'')+'" data-tab="'+id+'" data-value="'+esc(o)+'">'+esc(o)+'</button>').join("")+'</div>'}
function table(headers,rows){return '<div class="tablewrap"><table><thead><tr>'+headers.map((h,i)=>'<th class="'+(i?"num":"")+'">'+h+'</th>').join("")+'</tr></thead><tbody>'+rows.map(r=>'<tr tabindex="0" data-object="'+esc(r[0].replace(/<[^>]+>/g,''))+'">'+r.map((v,i)=>'<td class="'+(i?"num":"")+'">'+v+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>'}
function tiles(items){return '<div class="tiles">'+items.map(([p,t,d])=>'<button class="tile" data-page="'+p+'"><strong>'+t+'</strong><small>'+d+'</small></button>').join("")+'</div>'}
function mapCard(){return '<section class="card mapcard span8">'+title("Economic atlas",tag("Geographical explorer"))+'<canvas class="mapcanvas" data-chart="map" role="img" aria-label="Natural Earth country boundaries. Choose a country in Atlas."></canvas><div class="map-bottom"><div class="mapinfo"><strong>'+esc(selectedRegion)+'</strong><span>Natural Earth · select a country</span></div>'+(page==='atlas'?'<button class="btn" id="atlas-zoom">'+(enlargeCountry?'World view':'Zoom in')+'</button>':button("atlas","Open atlas"))+'</div></section>'}
function marketTable(){return table(["Instrument","Exposure","26-week return"],holdings.filter(x=>x[4]!=null).sort((a,b)=>b[4]-a[4]).map(x=>[x[0],x[3],'<span class="'+(x[4]>=0?'positive':'negative')+'">'+sign(x[4])+'</span>']))}
let w,t,forecast,monitor,session,alpha,proposal,bench,horizon,week,windowLabel,cash;
let regime=[],holdings=[],stats=[],candidates=[],shocks=[],ready=false,pending=false,lastInput=0;
const legacy=(hash,text)=>'<a class="btn" href="/classic#'+hash+'">'+text+'</a>';
const pp=n=>pct(percentPoints(n));
const unavailable=what=>card(12,title('Unavailable')+note('No matching verified '+what+'. Check publication status, then refresh.')+'<button class="btn" data-refresh>Retry</button>');
const chart=(kind,desc)=>canvas(kind,'tall',desc);
const grid=(...children)=>'<div class="grid">'+children.join('')+'</div>';
function provenance(){
 return 'Weekly prices '+week+' · market session '+clean(session||'unavailable')+' · frozen evaluation '+windowLabel+
   '. Proposals, simulations and shadow forecasts are separate research records. No account performance or execution authority.';
}
function content(){
 if(!ready&&!['workspace','wealth','universe'].includes(page))return card(12,title('Loading research…'));
 if(['portfolio','allocation','asset','risk','markets','quant','reports'].includes(page)&&!holdings.length)
   return unavailable('weekly proposal')+(['markets','reports'].includes(page)?grid(connectedPanels()):'');
 if(['strategies','performance'].includes(page)&&!stats.length)return unavailable('frozen strategy evaluation');
 if(page==='compass'&&!regime.length)return unavailable('shadow forecast');
 const more=connectedPanels();
 return renderPage()+(more?grid(more):'')+(depth==='Expert'?'<div class="evidence">'+provenance()+'</div>':'');
}
function compassCard(){
 return title('Regime compass',tag('Shadow forecast'))+(regime.length?
 canvas('compass','compass',regime.map(r=>r[0]+' '+pct(r[1])).join(', '))+note(horizon+' model · '+forecast.market_session):
 note('Dated forecast unavailable. Check Macro outlook.'))+button('compass','Explore regimes');
}
function brief(){
 const best=[...regime].sort((a,b)=>b[1]-a[1])[0];
 return [['compass','The regime signal',best?best[0]+' leads at '+pct(best[1])+'.':'Forecast unavailable.'],
 ['portfolio','Capital positioning',finite(cash)?'The aggregate proposal holds '+pct(cash)+' in cash.':'Proposal unavailable.'],
 ['strategies','Look beyond absolute return','Compare net return, volatility and historical drawdown together.']]
 .map((r,i)=>'<div class="brief"><div class="num">0'+(i+1)+'</div><button data-page="'+r[0]+'"><strong>'+r[1]+'</strong><p>'+r[2]+'</p></button></div>').join('');
}
function atlasProfile(){
 const row=monitor?.rows?.at(-1);
 if(selectedRegion!=='United States')return '';
 if(!row)return note('US observation feed unavailable.');
 return Object.entries(monitor.series).map(([k,v])=>{
  const item=row.series[k];
  return line(clean(v.label),item?.status==='AVAILABLE'&&finite(item.value)?item.value.toFixed(2)+' '+clean(v.unit):'Unavailable');
 }).join('')+note('US observations as known on '+clean(row.date)+'. Index levels are not growth rates.')+legacy('macro','Release dates');
}
function refreshBlocked(){
 return document.hidden||$('#dialog').open||Date.now()-lastInput<15000||
   document.activeElement?.matches('input,textarea,select,[contenteditable]');
}
async function refreshResearch(background=false){
 if(pending||(background&&refreshBlocked()))return;
 pending=true;
 try{
  const verified=await sources();
  if(background&&refreshBlocked())return;
  // A refresh that returns no verified source must not blank a page the reader is
  // already using. Retain the last verified snapshot and label the header instead.
  if(ready&&!verified.w&&!verified.t&&!verified.forecast&&!verified.monitor&&!verified.alpha){
   $('.date').innerHTML='<span class="dot"></span> '+clean(session||'Unavailable')+' <span class="muted">/ NOT REFRESHED · source unavailable</span>';
   return;
  }
  // Stage background updates so slow requests cannot tear down an active form.
  const extras=Promise.all(['workspace','reporting','observations','uganda-fx'].map(readResearch));
  const initial=!ready;
  const staged=initial?null:await extras;
  if(background&&refreshBlocked())return;
  ({w,t,forecast,monitor,session,alpha,dashboardSnapshot}=verified);
  workspaceSnapshot=reportSnapshot=operationsSnapshot=fxSnapshot=null;
  proposal=w?.candidates.aggregate;bench=matched(proposal);
  holdings=allocationRows(proposal);cash=holdings.find(h=>h[0]==='USD cash')?.[1];
  week=w?.market_session||'unavailable';
  stats=strategyRows(t);
  windowLabel=stats.length?clean(t.evaluation.start)+' – '+clean(t.evaluation.end):'unavailable';
  regime=forecast?forecastRows(forecast):[];
  horizon=forecast?Number(forecast.prediction.settings.horizon_sessions)+' sessions':'Unavailable';
  candidates=['short','medium','long','aggregate'].flatMap(key=>{
    const p=w?.candidates[key],rows=matched(p);
    if(!bench||!rows||rows[0].result.weeks!==bench[0].result.weeks)return [];
    return [[clean(p.policy.label.split(' · ')[0]),percentPoints(rows[0].result.total_return),percentPoints(p.estimated_volatility),percentPoints(p.group_weights.cash)]];
  });
  shocks=Object.entries(proposal?.declared_shocks||{}).filter(([,v])=>finite(v)).map(([k,v])=>[clean(k),100*v]);
  const stale=w?.retained||w?.stale||monitor?.stale||alpha?.stale;
  $('.date').innerHTML='<span class="dot"></span> '+clean(session||'Unavailable')+' <span class="muted">/ '+(stale?'STALE · ':'')+'WEEKLY '+week+'</span>';
  ready=true;
  if(initial)render();
  const [ws,report,operations,fx]=staged||await extras;
  workspaceSnapshot=ws?.execution_enabled===false&&w&&ws.revision===w.research_id&&
    ws.publication?.weekly_session===week&&ws.publication.market_session===session?ws:null;
  reportSnapshot=report?.execution_enabled===false&&report.market_session===session?report:null;
  operationsSnapshot=operations;
  fxSnapshot=fx;
  if(!initial||(['portfolio','reports','operations','asset'].includes(page)&&!refreshBlocked())){
    render();
  }
 }catch{
  if(ready)toast('Research refresh failed. Retry.');
  else $('#main').innerHTML=unavailable('research response');
 }finally{pending=false;}
}
function historicalStates(){
 if(!monitor?.rows?.length)return note('No as-known history. Check the publication feed.');
 return table(['Session','Observed regime','SPY'],monitor.rows.slice(-12).reverse().map(r=>[clean(r.date),r.macro_valid?clean(human(r.regime)):'Unavailable',pp(r.spy_return)]))+legacy('macro','Full point-in-time archive');
}
function projection(){
 const rows=Object.values(proposal?.projections||{}).filter(r=>[r.weeks,r.p05_return,r.median_return,r.p95_return].every(finite));
 return rows.length?chart('intervals','Conditional simulation percentiles')+table(['Weeks','5th','Median','95th'],rows.map(r=>[String(r.weeks),pp(r.p05_return),pp(r.median_return),pp(r.p95_return)]))+
 note('Aggregate proposal · '+week+' · conditional return simulations. No calibrated forecast or interpolated path.'):note('Simulation evidence unavailable. Review weekly publication status.');
}

function renderPage(){
switch(page){
case "home":return '<div class="grid">'+mapCard()+card(4,compassCard())+card(8,title("Market Pulse",tag("26-week adjusted returns"))+marketTable()+note("Weekly holdings · "+week+" · not live quotes."))+card(4,title("Intelligence brief")+brief())+card(12,title("Continue your investigation")+tiles([["portfolio","Capital Cockpit","Portfolio and benchmark"],["universe","Intelligence Universe","Explore relationships"],["scenario","Economic Time Machine","Scenario exploration"],["models","Model Evolution","Validation and recalibration"]]))+'</div>';
case "markets":return '<div class="grid">'+card(8,title("Cross-asset momentum",tabs("market",["Chart","Table"],"Chart"))+((view.market||"Chart")==="Chart"?canvas("momentum","tall","26-week adjusted return comparison")+note("Weekly proposal · "+week+""):marketTable()))+card(4,title("Market universe")+canvas("map","short","Natural Earth · country boundaries")+tiles([["atlas","Economic geography","Explore regions"],["asset","Asset dossier","Inspect a holding"]]))+card(12,title("Research watchlist")+marketTable())+'</div>';
case "atlas":return '<div class="grid">'+mapCard()+card(4,title("Country profile",tag("Dated evidence"))+'<div class="field"><label for="region">Explore country</label><select id="region">'+countryOptions()+'</select></div>'+annualEvidence()+atlasProfile()+button("compass","Explore regimes"))+card(12,title("Macro observatory")+tiles([["compass","Regime intelligence","Probability and evidence"],["markets","Cross-asset markets","Momentum and exposure"],["reports","Economic journal","Read the weekly briefing"],["scenario","Scenario laboratory","Explore shocks"]]))+'</div>';
case "compass":{
 const chartName=view.regime||'Compass';
 return grid(card(7,title('Economic regime',tabs('regime',['Compass','Distribution','Timeline']))+
 (chartName==='Timeline'?historicalStates():chart(chartName==='Compass'?'compass':'regime','Shadow probability by regime'))+
 note(horizon+' · '+forecast.market_session)),card(5,title('Probability versus baseline')+
 regime.map(r=>bar(r[0],r[1],100,r[3],pct(r[1])+' / '+pct(r[2]))).join('')+
 note('Model / unconditional frequency. Research only. No allocation override.')+button('forecast','Inspect model evidence')));
}
case "portfolio":{
 if(!bench)return unavailable('matched benchmark');
 return grid(kpi('Dated-cash replay',pp(bench[0].result.total_return),bench[0].result.weeks+'-week research return','accent'),
 kpi('Cash proxy',pp(bench[1].result.total_return),'Matched period'),kpi('Model volatility',pp(proposal.estimated_volatility),'Annual estimate'),
 kpi('Uninvested cash',pct(cash),'Research proposal'),
 card(8,title('Portfolio versus reference',tag('Historical replay'))+chart('candidate','Net returns by proposal and reference')+
 note('USD · '+week+' · policy reference: '+clean(bench[2].label)+'. No funded account performance.')),
 card(4,title('Capital composition')+canvas('donut','','Target weights including cash')+holdings.slice(0,3).map(h=>line(h[0],pct(h[1]))).join('')+button('allocation','Explore capital')),
 card(12,title('Horizon comparison')+table(['Candidate','Net return','Model volatility','Cash'],candidates.map(x=>[x[0],pct(x[1]),pct(x[2]),pct(x[3])]))+legacy('weekly','Review proposals and policy comparisons')));
}
case "allocation":{
 const v=view.alloc||'Capital',top=[...holdings].filter(h=>finite(h[2])).sort((a,b)=>b[2]-a[2])[0];
 const display=v==='DNA'?Object.entries(proposal.group_weights).map(([k,n])=>bar(clean(human(k)),100*n,100,'var(--accent)',pp(n))).join(''):
 v==='Risk'&&!top?note('Signed attribution unavailable.'):chart(({Capital:'treemap',Risk:'riskshare',Flow:'flow'})[v],v+' by holding');
 return grid(card(8,title('Capital architecture',tabs('alloc',['Capital','Risk','Flow','DNA']))+display+
 note(v==='DNA'?'Asset-class capital shares. Verified factor look-through unavailable.':'Proposed weights · '+week)),
 card(4,title('Concentration insight')+(top?'<div class="hero-metric gold">'+pct(top[2])+'</div><p class="muted">'+top[0]+' share of estimated portfolio variance</p>'+line(top[0]+' capital weight',pct(top[1])):'Unavailable')+
 line('Risk measure','Signed variance share')+note('Capital weight and risk contribution are not interchangeable.')),
 card(12,title('Holdings and signed risk contributions')+table(['Holding','Capital','Variance share','Bucket'],holdings.map(h=>[h[0],pct(h[1]),pct(h[2]),h[3]]))+legacy('proposal-analysis','Review underlying exposures')));
}

case "strategies":return '<div class="grid">'+card(8,title("Risk–return arena",tag("Retrospective"))+canvas("scatter","tall","CAGR versus annual volatility for historical references")+note("Horizontal: annual volatility · Vertical: CAGR · Numbers match the table · "+windowLabel+""))+card(4,title("Compare by",'<select id="sort" aria-label="Sort strategies">'+(stats.every(r=>r[3]!==0)?["CAGR","Volatility","Drawdown","Calmar"]:["CAGR","Volatility","Drawdown"]).map(s=>'<option '+(s===sort?"selected":"")+'>'+s+'</option>').join("")+'</select>')+[...stats].sort((a,b)=>sort==="CAGR"?b[1]-a[1]:sort==="Volatility"?a[2]-b[2]:sort==="Drawdown"?b[3]-a[3]:b[1]/Math.abs(b[3])-a[1]/Math.abs(a[3])).map(r=>{let v=sort==="CAGR"?r[1]:sort==="Volatility"?r[2]:sort==="Drawdown"?r[3]:r[1]/Math.abs(r[3]);return bar(r[0],v,Math.max(1,...stats.map(s=>sort==="Calmar"?Math.abs(s[1]/s[3])||0:Math.max(...s.slice(1,4).map(Math.abs)))),"var(--accent)",sort==="Calmar"?v.toFixed(2):pct(v))}).join("")+note("Select a criterion, not a universal winner."))+card(12,title("Strategy evidence")+table(["Reference","CAGR","Volatility","Drawdown","Total return"],stats.map((r,i)=>[(i+1)+". "+r[0],pct(r[1]),pct(r[2]),pct(r[3]),pct(r[4])])))+'</div>';
case "asset":{let a=holdings.find(h=>h[0]===selectedAsset)||holdings[0];if(!a)return unavailable("weekly holdings");return '<div class="grid">'+card(8,title(a[0]+" · "+a[3],'<select id="asset-select" aria-label="Select holding">'+holdings.map(h=>'<option '+(h[0]===a[0]?"selected":"")+'>'+h[0]+'</option>').join("")+'</select>')+'<div class="hero-metric">'+(a[4]===null?"—":sign(a[4]))+'</div>'+note("26-week adjusted return · weekly proposal · "+week+"")+'<div class="divider"></div>'+line("Portfolio weight",pct(a[1]))+line("Signed variance share",pct(a[2]))+line("Mandate",a[3])+holdingsDetail(a[0]==='USD cash'?'USD_CASH':a[0]))+card(4,title("Portfolio relevance")+bar("Capital weight",a[1],100,"var(--blue)",pct(a[1]))+bar("Risk share",a[2],100,"var(--gold)",pct(a[2]))+button("allocation","View allocation"))+card(12,title("Explore related holdings")+marketTable())+'</div>';}
case "forecast":return grid(card(8,title('Forecast laboratory',tag('Conditional simulation'))+projection()),
 card(4,title('Evidence inspector')+line('Model state',forecast?'Shadow evaluation':'Unavailable')+line('Horizon',horizon)+
 line('Matured forecasts',Number.isInteger(alpha?.monitoring?.matured)?alpha.monitoring.matured:'Unavailable')+
 line('Input coverage',forecast?(forecast.strict_full_input_available?'Full':'Partial'):'Unavailable')+
 line('Forecast advantage',alpha?.monitoring?.alpha_established?'Review evidence':'Not established')+button('models','Model evolution')),
 card(12,title('Regime monitor')+(regime.length?table(['Regime','Probability','Baseline'],regime.map(r=>[r[0],pct(r[1]),pct(r[2])])):note('No matching forecast available.'))));
case "risk":{
 const worst=shocks.length?Math.min(...shocks.map(r=>r[1])):null;
 return grid(kpi('Estimated volatility',pp(proposal.estimated_volatility),'Annual model estimate'),
 kpi('Replay volatility',pp(proposal.replay.annualized_volatility),'Zero-yield replay'),kpi('Replay drawdown',pp(proposal.replay.max_drawdown),'Historical','negative'),
 kpi('Worst declared shock',pct(worst),'Hypothetical scenario',worst<0?'negative':''),
 card(7,title('Declared stress scenarios',tag('Hypothetical'))+(shocks.length?chart('stress','Declared scenarios, percent of capital'):note('No declared stresses.'))+
 note('Stress results are not predictions or maximum possible losses.')+legacy('proposal-analysis','Stress and risk budgets')),
 card(5,title('Risk anatomy')+(holdings.every(h=>finite(h[2]))?chart('riskshare','Signed variance contributions'):note('Signed variance unavailable.'))+button('allocation','Inspect holdings')));
}
case "scenario":{
 const v=view.scenario||'Present';
 return grid(card(12,title('Economic Time Machine',tabs('scenario',['Past','Present','Future'],'Present'))+
 (v==='Past'?historicalStates():v==='Future'?projection():
 '<div class="grid"><div class="span5">'+['Growth shock','Inflation shock','Interest rate shock'].map(k=>'<div class="detailrow"><label>'+k+'</label><input type="range" aria-label="'+k+'" disabled></div>').join('')+
 '<button class="btn" disabled>Reset scenario</button>'+note('Independent shock sliders unavailable. No approved continuous response model. Choose a published scenario or open the full laboratory.')+legacy('proposal-analysis','Scenario laboratory')+
 '</div><div class="span7">'+(shocks.length?shocks.map(r=>bar(r[0],r[1],Math.max(1,...shocks.map(x=>Math.abs(x[1]))),r[1]<0?'var(--bad)':'var(--accent)')).join('')+note('Hypothetical aggregate returns · '+week):'No declared shocks available.')+'</div></div>')));
}
case "quant":return grid(kpi('Observations',Number(w.weekly_observations),'Weekly returns'),
 kpi('Effective holdings',proposal.effective_holdings.toFixed(2),'Including cash'),kpi('Replay window',Number(proposal.replay.weeks),'Weeks'),
 kpi('Weekly ES',pp(proposal.replay.weekly_expected_shortfall),'Historical expected shortfall'),
 card(7,title('Optimisation laboratory',tag('Observed allocations'))+chart('treemap','Constrained allocation weights')+
 note('No verified efficient frontier supplied. Showing proposed capital weights.')+legacy('engines','Research diagnostics')),
 card(5,title('Model diagnostics')+line('Equity ceiling',pp(proposal.policy.equity))+line('Cash floor',pp(proposal.policy.cash))+
 line('Risk aversion',Number(proposal.policy.aversion))+line('Holdout','Independent review required')+button('models','Review validation')),
 card(12,title('Research workbench')+tiles([['performance','Performance Theatre','Historical evidence'],['scenario','Scenario laboratory','Shocks and assumptions'],['forecast','Forecast laboratory','Uncertainty and evidence'],['models','Model evolution','Recalibration and governance']])));
case "performance":{
 const a=stats[0];
 return grid(card(8,title('Historical performance',tabs('perf',['Total return','CAGR','Drawdown']))+
 chart(view.perf==='CAGR'?'cagr':view.perf==='Drawdown'?'drawdown':'total','Frozen evaluation comparisons')+note('Historical shadow evaluation · '+windowLabel)),
 card(4,title(a[0])+'<div class="hero-metric gold">'+pct(a[1])+'</div>'+note('Annualised retrospective return')+
 line('Total return',pct(a[4]))+line('Annual volatility',pct(a[2]))+line('Maximum drawdown',pct(a[3]))+line('Window',windowLabel)+button('strategies','Compare references')),
 card(12,title('Evidence table')+table(['Reference','CAGR','Volatility','Drawdown','Total'],stats.map(r=>[r[0],...r.slice(1).map(pct)]))+legacy('performance','Historical analysis')));
}

case "wealth":return '<div class="grid">'+card(8,title("Financial planning",tag("Illustrative"))+'<div class="hero-metric" id="wealth-total">—</div>'+note("Illustrative future capital based on constant annual return and end-of-month contributions.")+canvas("wealth","tall","Illustrative wealth projection")+line("Total contributions",'<span id="contributions">—</span>')+line("Illustrative growth",'<span id="growth-total">—</span>'))+card(4,title("Build your plan")+["capital","monthly","rate","years"].map(k=>'<div class="field"><label for="plan-'+k+'">'+({capital:"Opening capital (USD)",monthly:"Monthly contribution (USD)",rate:"Assumed annual return (%)",years:"Years"})[k]+'</label><input type="number" id="plan-'+k+'" min="'+(k==="rate"?-99:k==="years"?1:0)+'" step="any" '+(k==="rate"?'max="15"':k==="years"?'max="40"':"")+' value="'+plan[k]+'"></div>').join("")+note("Excludes fees, taxes, inflation and uncertainty. Not a forecast."))+card(12,title("Funding architecture")+ '<div class="flow"><div><b>Reserve</b>Immediate liquidity</div><div><b>Obligations</b>Liability-matched capital</div><div><b>Surplus</b>Discretionary investment</div></div>'+note("USD illustration only. Open the full dashboard for mandate funding."))+'</div>';
case "reports":return grid(card(8,'<article class="article"><p class="eyebrow">EXECUTIVE BRIEFING · '+week+'</p><h2>Capital, cash and the search for investment value.</h2><p class="lead">Review the proposed allocation against the matched cash proxy and policy.</p><p>'+
 (bench?'The adaptive aggregate recorded '+pp(bench[0].result.total_return)+' versus '+pp(bench[1].result.total_return)+' for cash over '+bench[0].result.weeks+' weeks.':'Matched cash comparison unavailable.')+
 ' This is historical research, not a funded account.</p><a class="btn primary" href="/api/weekly/pdf/'+w.research_id+'" download>Weekly research PDF</a> '+button('portfolio','Review portfolio')+'</article>'),
 card(4,title('Research library')+tiles([['portfolio','Weekly portfolio review',week],['models','Model governance','Shadow evidence'],['risk','Risk briefing','Declared scenarios'],['performance','Historical references',windowLabel]])));
case "operations":return grid(card(8,title('Investment decision lifecycle')+'<div class="flow">'+['Research','Validation','Review','Authorisation','Shadow','Monitoring'].map((x,i)=>'<div><b>'+x+'</b>'+['Proposal','Evidence check','Decision','Independent sign-off','Research only','Ongoing review'][i]+'</div>').join('')+'</div>'+
 note('Workflow stages, not completed decisions. Role checks and write actions remain in the authenticated review queue.')+legacy('decision-home','Review queue')+' '+legacy('observations','Operations and audit')),
 card(4,title('Governance')+line('Environment','Research only')+line('Execution','Disabled')+line('Proposal',clean(w?.status||'Unavailable'))+button('models','Model evolution')),
 card(12,title('Evidence and controls')+table(['Record','Status'],[['Weekly research',week],['Macro inputs',forecast?(forecast.strict_full_input_available?'Complete':'Partial'):'Unavailable'],['Look-through',clean(workspaceSnapshot?.portfolios?.aggregate?.exposure_evidence?.status||'Not supplied')],['Publication',w?(w.stale||w.retained?'Retained or stale':'Current'):'Unavailable']])+legacy('weekly','Funding and mandate controls')));
case "models":{
 const review=w?.model_review,ev=t?.classifier?.evaluation_brier;
 return grid(card(8,title('Model evolution',tag('Research only'))+'<div class="flow">'+['Incumbent','Monitoring','Recalibration','Challenger','Shadow','Review'].map(x=>'<div><b>'+x+'</b>Evidence gate</div>').join('')+'</div><div class="divider"></div>'+
 (review?.models?table(['Model','Sample','Review state'],review.models.map(r=>[clean(r.model_id),Number(r.sample),clean(r.state||'Unavailable')])):note('No matched review supplied.'))+
 note('Training freeze '+clean(t?.evaluation.freeze_date||'unavailable')+' · evaluation '+windowLabel+' · refit '+clean(t?.classifier.latest_refit_date||'unavailable'))+legacy('weekly','Lifecycle diagnostics')),
 card(4,title('Challenger review')+line('Decision',clean(review?.decision||'Unavailable'))+line('Historical model Brier',ev?.model?.toFixed(4)??'Unavailable')+
 line('Historical baseline Brier',ev?.baseline?.toFixed(4)??'Unavailable')+line('Drift records',review?.drift?Object.keys(review.drift).length:'Unavailable')+
 line('Promotion','Independent approval required')+line('Execution','Disabled')+button('forecast','Inspect forecast')));
}

case "universe":return '<div class="grid">'+card(8,title("Economic relationships",tag("Conceptual map"))+canvas("network","tall","Conceptual relationship map between economy and portfolio")+note("Connections illustrate analytical navigation, not measured causality."))+card(4,title("Related investigations")+tiles([["atlas","Growth & inflation","Economic data"],["compass","Economic regime","Model states"],["markets","Asset markets","Cross-asset research"],["portfolio","Portfolio","Capital exposures"]]))+'</div>';
case "workspace":return '<div class="grid">'+card(8,title("Saved investigations",'<button class="btn" data-act="settings">Appearance</button>')+(saved.length?saved.map(p=>'<div class="metricline"><button class="linklike" data-page="'+p+'">'+pages[p][0]+'</button><button class="smallbtn" data-remove="'+p+'">Remove</button></div>').join(""):note("Save any page using the bookmark button in its header."))+note("Preferences and saved pages are stored locally in this browser."))+card(4,title("Workspace settings")+line("Theme",theme)+line("Mode",mode)+line("Analytical depth",depth)+ '<button class="btn primary" data-act="settings">Customise</button>')+card(12,title("All analytical environments")+tiles(Object.entries(pages).filter(([k])=>k!=="workspace").map(([k,p])=>[k,p[0],p[3]])))+'</div>';
}}
function render(){applyTheme();
$('#currency').hidden=!['wealth','portfolio','operations'].includes(page);
$("#modes").innerHTML=Object.entries(modes).map(([m,v])=>'<button class="railbtn '+(m===mode?"active":"")+'" data-mode="'+m+'" title="'+m+' mode" aria-label="'+m+' mode" aria-pressed="'+(mode===m)+'">'+v.icon+'</button>').join("");$("#mode-label").textContent=mode+" workspace";let groups=[...modes[mode].groups,["Personal",["workspace"]]];if(!groups.some(g=>g[1].includes(page)))groups.push(["Current view",[page]]);$("#nav").innerHTML=groups.map(([g,ps])=>'<div class="navgroup">'+g+'</div>'+ps.map(p=>'<button class="navitem '+(p===page?"active":"")+'" data-page="'+p+'" '+(p===page?'aria-current="page"':'')+'><span>'+pages[p][1]+'</span><span>'+pages[p][0]+'</span></button>').join("")).join("");$("#crumb").innerHTML=mode+' <span class="faint">/</span> <strong>'+pages[page][0]+'</strong>';let p=pages[page];$("#main").innerHTML='<div class="pagehead"><div><p class="eyebrow">'+p[0]+'</p><h1>'+p[2]+'</h1><p>'+p[3]+'</p></div><div class="page-actions"><button class="smallbtn" data-act="save">'+(saved.includes(page)?"✓ Saved":"☆ Save")+'</button><button class="smallbtn" data-act="inspect">◧ Evidence</button></div></div>'+content();$("#depth").value=depth;if(page==="wealth")updateWealth();requestAnimationFrame(drawAll)}
function css(k){return getComputedStyle(document.documentElement).getPropertyValue("--"+k).trim()}
function setup(c){let b=c.getBoundingClientRect(),d=Math.min(devicePixelRatio||1,2),w=Math.max(b.width,1),h=Math.max(b.height,1);c.width=w*d;c.height=h*d;let g=c.getContext("2d");g.scale(d,d);g.font="12px system-ui";g.textBaseline="middle";return {g,w,h}}
function txt(g,s,x,y,color=css("muted"),font="11px system-ui",align="left"){g.fillStyle=color;g.font=font;g.textAlign=align;g.fillText(s,x,y)}
function path(g,points,stroke,width=1,fill=null){g.beginPath();points.forEach(([x,y],i)=>i?g.lineTo(x,y):g.moveTo(x,y));if(fill){g.closePath();g.fillStyle=fill;g.fill()}if(stroke){g.strokeStyle=stroke;g.lineWidth=width;g.stroke()}}
function barChart(g,w,h,rows,max=null){let labelWidth=Math.min(145,w*.40),r=w-labelWidth-58,origin=rows.some(x=>x[1]<0)?labelWidth+r*.48:labelWidth,scale=(rows.some(x=>x[1]<0)?r*.48:r)/Math.max(max||0,...rows.map(x=>Math.abs(x[1])),1),rh=(h-24)/rows.length;g.strokeStyle=css("line");g.beginPath();g.moveTo(origin,10);g.lineTo(origin,h-10);g.stroke();rows.forEach((a,i)=>{let y=12+i*rh+rh/2,sz=Math.abs(a[1])*scale;txt(g,a[0],4,y,css("muted"),w<350?"10px system-ui":"12px system-ui");g.fillStyle=a[2]||(a[1]<0?css("bad"):css("accent"));g.fillRect(a[1]<0?origin-sz:origin,y-8,sz,16);txt(g,sign(a[1]),w-3,y,css("fg"),"12px system-ui","right")})}
function drawAll(){ $$("canvas[data-chart]").forEach(c=>draw(c)) }
function draw(c){let {g,w,h}=setup(c),kind=c.dataset.chart,fg=css("fg"),muted=css("muted"),accent=css("accent"),gold=css("gold"),lineColor=css("line"),blue=css("blue");c._points=[];if(kind==="map"){c._points=map(g,w,h);return}
if(kind==="compass"&&regime.length===4){let x=w/2,y=h/2,r=Math.min(w*.33,h*.36),q=[regime[0],regime[1],regime[2],regime[3]];q.forEach((a,i)=>{let start=-Math.PI/2+i*Math.PI/2;g.beginPath();g.moveTo(x,y);g.arc(x,y,r,start,start+Math.PI/2);g.closePath();g.globalAlpha=.18;g.fillStyle=a[3];g.fill();g.globalAlpha=1;g.strokeStyle=a[3];g.lineWidth=.7;g.stroke();let theta=start+Math.PI/4,px=x+Math.cos(theta)*r*.60,py=y+Math.sin(theta)*r*.60;txt(g,pct(a[1]),px,py,a[3],"600 "+Math.max(11,Math.min(17,r*.18))+"px system-ui","center");c._points.push({x:px,y:py,name:a[0]})});[.33,.66,1].forEach(a=>{g.beginPath();g.arc(x,y,r*a,0,Math.PI*2);g.strokeStyle=lineColor;g.stroke()});txt(g,"SHADOW FORECAST",x,y-r-15,muted,"10px system-ui","center");txt(g,"FOUR STATES",x,y+r+15,muted,"10px system-ui","center");g.beginPath();g.arc(x,y,4,0,Math.PI*2);g.fillStyle=gold;g.fill();return}
const sets={momentum:holdings.filter(x=>x[4]!=null).map(x=>[x[0],x[4]]),regime:regime.map(x=>[x[0],x[1],x[3]]),
 candidate:bench?[...candidates.map(x=>[x[0],x[1]]),['Cash proxy',100*bench[1].result.total_return,blue],['Policy reference',100*bench[2].result.total_return,blue]]:[],
 riskshare:holdings.map((x,i)=>[x[0],x[2],colors[i%colors.length]]),stress:shocks,total:stats.map(x=>[x[0],x[4]]),cagr:stats.map(x=>[x[0],x[1]]),drawdown:stats.map(x=>[x[0],x[3]])};
if(sets[kind]){
 const rows=sets[kind].filter(r=>finite(r[1]));
 if(!rows.length){txt(g,'Unavailable',12,h/2);return;}
 barChart(g,w,h,rows);
 c.setAttribute('aria-label',rows.map(r=>r[0]+' '+pct(r[1])).join(', '));return;
}

if(kind==="donut"){let x=w/2,y=h/2,r=Math.min(w,h)*.36,t=-Math.PI/2;holdings.forEach((a,i)=>{g.beginPath();g.arc(x,y,r,t,t+a[1]/100*2*Math.PI);g.lineWidth=Math.min(25,r*.35);g.strokeStyle=colors[i%colors.length];g.stroke();t+=a[1]/100*2*Math.PI});txt(g,pct(cash),x,y-5,fg,"500 28px system-ui","center");txt(g,"Uninvested cash",x,y+20,muted,"11px system-ui","center");return}
if(kind==="treemap"){let x=0;holdings.forEach((a,i)=>{let bw=(w-4)*a[1]/100;g.fillStyle=colors[i%colors.length];g.globalAlpha=.88;g.fillRect(x+1,8,Math.max(0,bw-2),h-16);g.globalAlpha=1;if(bw>48){txt(g,a[0],x+bw/2,h/2-12,"#081b25","600 11px system-ui","center");txt(g,pct(a[1]),x+bw/2,h/2+12,"#081b25","600 13px system-ui","center")}c._points.push({x:x+bw/2,y:h/2,name:a[0]});x+=bw});return}
if(kind==="flow"){let x=w*.18,y=h/2;txt(g,"Adaptive aggregate",x,y-24,fg,"12px system-ui","center");g.fillStyle=gold;g.fillRect(x-9,y-75,18,150);holdings.forEach((a,i)=>{let yy=22+i*(h-44)/Math.max(1,holdings.length-1);path(g,[[x+12,y],[w*.48,y],[w*.75,yy]],colors[i%colors.length],Math.max(1,a[1]/4));txt(g,a[0]+" "+pct(a[1]),w*.76,yy,fg,"11px system-ui")});return}
let l=37,b=h-30,r=w-15,t=12,xx=v=>l+v*(r-l),yy=v=>b-v*(b-t);for(let i=0;i<5;i++){path(g,[[l,yy(i/4)],[r,yy(i/4)]],lineColor,.7)}path(g,[[l,t],[l,b],[r,b]],muted,.7);
if(kind==='scatter'){
 const xmax=Math.max(1,...stats.map(s=>s[2]))*1.1;
 const ymin=Math.min(0,...stats.map(s=>s[1]))-1,ymax=Math.max(0,...stats.map(s=>s[1]))+1;
 stats.forEach((a,i)=>{
   const x=xx(a[2]/xmax),y=yy((a[1]-ymin)/(ymax-ymin));
   g.beginPath();g.arc(x,y,6,0,Math.PI*2);g.fillStyle=i===0?gold:blue;g.fill();
   txt(g,String(i+1),x,y-13,fg,'11px system-ui','center');c._points.push({x,y,name:a[0]});
 });
 for(let i=0;i<5;i++){
   txt(g,(xmax*i/4).toFixed(1)+'%',xx(i/4),b+15,muted,'10px system-ui','center');
   txt(g,(ymin+(ymax-ymin)*i/4).toFixed(1)+'%',l-5,yy(i/4),muted,'10px system-ui','right');
 }
 return;
}
if(kind==='intervals'){
 const rows=Object.values(proposal.projections).filter(r=>[r.weeks,r.p05_return,r.median_return,r.p95_return].every(finite));
 const hi=Math.max(0,...rows.map(r=>r.p95_return)),lo=Math.min(0,...rows.map(r=>r.p05_return));
 const y=v=>yy((v-lo)/(hi-lo||1));
 rows.forEach((a,i)=>{
   const x=xx((i+.5)/rows.length);
   path(g,[[x,y(a.p05_return)],[x,y(a.p95_return)]],accent,6);
   g.fillStyle=gold;g.fillRect(x-9,y(a.median_return)-2,18,4);
   txt(g,a.weeks+'w',x,b+13,fg,'11px system-ui','center');
 });
 for(let i=0;i<5;i++)txt(g,((lo+(hi-lo)*i/4)*100).toFixed(1)+'%',l-3,yy(i/4),muted,'10px system-ui','right');
 return;
}

if(kind==="network"){let ns=[["Growth",.15,.85],["Inflation",.83,.85],["Economic regime",.5,.55],["Bonds",.15,.3],["Equities",.83,.3],["Portfolio",.5,.08]];[[0,2],[1,2],[0,4],[1,3],[2,3],[2,4],[3,5],[4,5]].forEach(a=>path(g,a.map(i=>[xx(ns[i][1]),yy(ns[i][2])]),gold,.9));ns.forEach(a=>{let x=xx(a[1]),y=yy(a[2]);g.beginPath();g.arc(x,y,11,0,Math.PI*2);g.fillStyle=css("elev");g.fill();g.strokeStyle=accent;g.stroke();txt(g,a[0],x,y+22,fg,"11px system-ui","center");c._points.push({x,y,name:a[0]})});return}
if(kind==='wealth'){
 const series=wealthPath(plan);
 if(!series){txt(g,'Check plan inputs',l,b/2);return;}
 const max=Math.max(1,...series),pts=series.map((v,i)=>[xx(i/(series.length-1)),yy(v/max*.94)]);
 path(g,[...pts,[r,b],[l,b]],null,1,css('elev'));path(g,pts,accent,2);
 txt(g,'Today',l,b+15,muted);txt(g,plan.years+' years',r,b+15,muted,'11px system-ui','right');
}
}
function wealthPath({capital,monthly,years,rate}){
 if(![capital,monthly,years,rate].every(finite)||!Number.isInteger(years)||years<1||years>40||
    rate< -99||rate>15||capital<0||monthly<0||Math.max(capital,monthly)>1e9)return null;
 const multiplier=Math.exp(Math.log1p(rate/100)/12),series=[capital];
 for(let i=0;i<years*12;i++)series.push(series.at(-1)*multiplier+monthly);
 return series;
}
function updateWealth(){
 const series=wealthPath(plan),paid=plan.capital+plan.monthly*plan.years*12;
 const money=n=>n.toLocaleString('en-US',{style:'currency',currency:'USD',maximumFractionDigits:0});
 $('#wealth-total').textContent=series?money(series.at(-1)):'Check inputs';
 $('#contributions').textContent=series?money(paid):'—';
 $('#growth-total').textContent=series?money(series.at(-1)-paid):'—';
 draw($('canvas[data-chart="wealth"]'));
}

function toast(t){$("#toast").textContent=t;$("#toast").classList.add("show");clearTimeout(window._tt);window._tt=setTimeout(()=>$("#toast").classList.remove("show"),2200)}
function inspector(name){let h=holdings.find(x=>x[0]===name),r=regime.find(x=>x[0]===name),st=stats.find(x=>x[0]===name),detail=h?line("Capital weight",pct(h[1]))+line("Signed variance share",pct(h[2]))+line("Exposure",h[3]):r?line("Saved probability",pct(r[1]))+line("Frequency baseline",pct(r[2]))+line("Horizon",horizon):st?line("CAGR",pct(st[1]))+line("Annual volatility",pct(st[2]))+line("Drawdown",pct(st[3])):line("Evidence type","Research only")+line("Data connection","Session snapshots");$("#inspector").innerHTML='<button class="iconbtn dialog-close" data-act="close-inspector" aria-label="Close inspector">×</button><p class="eyebrow">Contextual inspector</p><h2>'+esc(name)+'</h2><p class="lead">Explore the available evidence without leaving your current workspace.</p><div class="card pad">'+detail+'</div><div class="card pad">'+title("Provenance")+note(provenance())+'</div><div class="card pad">'+title("Related analysis")+tiles([["portfolio","Capital Cockpit","Portfolio evidence"],["models","Model Evolution","Governance"],["risk","Risk Observatory","Stress and concentration"]])+'</div>';$("#inspector").hidden=false;$("#inspector button").focus()}
function dialog(content){$("#dialog-content").innerHTML='<button data-act="close-dialog" class="iconbtn dialog-close" aria-label="Close dialog">×</button>'+content;$("#dialog").showModal()}
function search(){dialog('<h2>Search REGIME</h2><input id="query" type="search" aria-label="Search pages and holdings" placeholder="Find a page, strategy or asset" autocomplete="off"><div class="search-results" id="results"></div>');updateSearch("");$("#query").focus()}
function updateSearch(q){$("#results").innerHTML=Object.entries(pages).filter(([k,p])=>(p[0]+" "+p[3]).toLowerCase().includes(q.toLowerCase())).map(([k,p])=>'<button data-page="'+k+'">'+p[1]+' &nbsp; '+p[0]+'</button>').join("")+holdings.filter(h=>h[0].toLowerCase().includes(q.toLowerCase())&&q).map(h=>'<button data-object="'+h[0]+'">'+h[0]+' · Asset evidence</button>').join("")}
function settings(){dialog('<h2>Workspace appearance</h2>'+Object.entries(themes).map(([k,v])=>'<button class="choice '+(k===theme?"active":"")+'" data-theme="'+k+'"><span>'+k+'</span><span class="themechip">'+[v[1],v[2],v[9],v[10]].map(c=>'<i style="background:'+c+'"></i>').join("")+'</span></button>').join("")+'<div class="divider"></div><label class="muted">Interface mode</label><div class="search-results">'+Object.keys(modes).map(m=>'<button data-mode="'+m+'">'+m+(m===mode?" · Selected":"")+'</button>').join("")+'</div>')}
$("#theme").innerHTML=Object.keys(themes).map(t=>'<option>'+t+'</option>').join("");
document.addEventListener("click",e=>{let el=e.target.closest("[data-page],[data-mode],[data-act],[data-object],[data-tab],[data-theme],[data-remove]");if(el){if(el.dataset.page){if($("#dialog").open)$("#dialog").close();$("#inspector").hidden=true;go(el.dataset.page)}else if(el.dataset.mode){if($("#dialog").open)$("#dialog").close();changeMode(el.dataset.mode)}else if(el.dataset.theme){theme=el.dataset.theme;persist();$("#dialog").close();render()}else if(el.dataset.tab){view[el.dataset.tab]=el.dataset.value;render()}else if(el.dataset.object){if($("#dialog").open)$("#dialog").close();inspector(el.dataset.object)}else if(el.dataset.remove){saved=saved.filter(p=>p!==el.dataset.remove);persist();render()}else switch(el.dataset.act){case "search":search();break;case "settings":settings();break;case "close-dialog":$("#dialog").close();break;case "close-inspector":$("#inspector").hidden=true;break;case "inspect":inspector(pages[page][0]);break;case "save":saved=saved.includes(page)?saved.filter(p=>p!==page):[...saved,page];persist();render();toast(saved.includes(page)?"Investigation saved":"Removed from saved investigations");break;case "collapse":if(innerWidth<=900)$("#sidebar").classList.toggle("mobile-show");else $("#app").classList.toggle("collapsed");setTimeout(drawAll,50);break;case "focus":focused=!focused;$("#app").classList.toggle("focused",focused);setTimeout(drawAll,50);break;case "alerts":dialog('<h2>Research notifications</h2>'+line("Macro forecast","Shadow only")+line("Portfolio proposal","Review required")+line("Live account","Not connected")+note("Research snapshots only. No order routing."));break;case "reset-scenario":scenario={growth:0,inflation:0,rates:0};render();break}return}let c=e.target.closest("canvas");if(c&&c._points?.length){let b=c.getBoundingClientRect(),x=e.clientX-b.left,y=e.clientY-b.top,p=[...c._points].sort((a,b)=>Math.hypot(a.x-x,a.y-y)-Math.hypot(b.x-x,b.y-y))[0];if(p&&Math.hypot(p.x-x,p.y-y)<45){if(c.dataset.chart==="map"){selectedRegion=p.name;render()}else inspector(p.name)}}});
document.addEventListener("change",e=>{let id=e.target.id,v=e.target.value;if(id==="theme"){theme=v;persist();render()}if(id==="depth"){depth=v;persist();render()}if(id==="region"){selectedRegion=v;render()}if(id==="asset-select"){selectedAsset=v;render()}if(id==="sort"){sort=v;render()}});
document.addEventListener('input',e=>{
 lastInput=Date.now();
 const id=e.target.id;
 if(id==='query')updateSearch(e.target.value);
 if(id.startsWith('plan-')){
   plan[id.slice(5)]=e.target.valueAsNumber;
   e.target.setAttribute('aria-invalid',String(!e.target.validity.valid||!finite(e.target.valueAsNumber)));
   updateWealth();
 }
});
document.addEventListener('click',e=>{if(e.target.closest('[data-refresh]'))refreshResearch();});
$('#logout').onclick=async()=>{
 const session=await readResearch('session');
 if(!session?.csrf){toast('Cannot confirm session. Retry sign out.');return;}
 const response=await fetch('/api/logout',{method:'POST',headers:{'X-CSRF-Token':session.csrf,'Content-Type':'application/json'},body:'{}'});
 if(response.ok)location.replace('/login');else toast('Sign out failed. Retry.');
};
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()});
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&ready)refreshResearch(true)});
// The other research views poll their source once a minute while visible. The
// dashboard does the same, but never rebuilds a page while a dialog is open or a
// field was edited in the previous 15 seconds, so a refresh cannot interrupt an edit.
setInterval(()=>{if(!document.hidden&&ready)refreshResearch(true);},60000);
// Live preview only: the server stamps the revision of the document it served, and
// the classic shell reloads on the same contract. Inert when the meta is absent.
const openedUiRevision=document.querySelector('meta[name="pilot-ui-revision"]')?.content;
if(openedUiRevision){
 let checkingUi=false;
 const checkUiRevision=async()=>{
  if(checkingUi||document.hidden)return;
  checkingUi=true;
  try{
   const response=await fetch('/api/ui-revision',{signal:AbortSignal.timeout(2500),cache:'no-store'});
   if(response.ok){const {sovereign}=await response.json();if(validHash(sovereign)&&sovereign!==openedUiRevision)location.reload();}
  }catch{/* The local preview may be restarting. Try again on the next poll. */}
  finally{checkingUi=false;}
 };
 setInterval(checkUiRevision,3000);
 document.addEventListener('visibilitychange',checkUiRevision);
}

document.addEventListener("keydown",e=>{if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==="k"){e.preventDefault();if(!$("#dialog").open)search()}if(e.key==="Escape"){$("#inspector").hidden=true;if(focused){focused=false;$("#app").classList.remove("focused");drawAll()}}if(e.key==="Enter"&&document.activeElement?.matches("tr[data-object]"))inspector(document.activeElement.dataset.object)});
let ro=new ResizeObserver(()=>requestAnimationFrame(drawAll));ro.observe($("#main"));window.addEventListener("resize",drawAll);window.addEventListener("hashchange",()=>{let p=location.hash.slice(1);if(Object.hasOwn(pages,p))go(p)});if(!Object.hasOwn(pages,location.hash.slice(1))&&Object.hasOwn(tools,location.hash.slice(1))){
 location.replace('/classic'+location.hash);
}else{render();refreshResearch();}
