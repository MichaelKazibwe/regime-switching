// Existing authenticated tools retain their own write permissions and version checks.
const tools = {
  'decision-home':'Decisions, reviews and UGX/USD', 'proposal-analysis':'Scenario laboratory',
  weekly:'Funding and weekly portfolios', overview:'Archived plans and scenarios',
  portfolio:'Archived holdings', dynamic:'Dynamic strategy', growth:'Growth and Resilience',
  engines:'Strategies and models', benchmark:'Cycle benchmark', macro:'Macro outlook',
  performance:'Historical analysis', news:'Market intelligence', risk:'Risk and evidence',
  observations:'Operations and observations'
};
function toolDirectory(){
  return card(12,title('Investment workspaces')+'<div class="tiles">'+
    Object.entries(tools).map(([k,v])=>'<a class="tile" href="/classic#'+k+'"><strong>'+v+'</strong></a>').join('')+'</div>');
}

let dashboardSnapshot,workspaceSnapshot,reportSnapshot,operationsSnapshot,fxSnapshot;
function holdingsDetail(symbol) {
  const match=workspaceSnapshot?.portfolios?.aggregate?.allocations?.find(r=>r.symbol===symbol);
  const asset=dashboardSnapshot?.catalogue?.find(r=>r.symbol===symbol);
  return (asset?line('Instrument',clean(asset.name))+line('Listing currency',clean(asset.listing_currency||'Unavailable')):'')+
    (match?.justification?note(esc(match.justification)):note('No matching investment rationale published.'));
}
function priceDirectory(){
  const market=dashboardSnapshot?.latest_market;
  if(!validDate(market?.session)||market.session!==session||
    market.kind!=='HISTORICAL_ADJUSTED_CLOSE_NOT_EXECUTABLE_QUOTES')return card(12,title('Daily prices')+note('No matching daily snapshot.'));
  const rows=(dashboardSnapshot.catalogue||[]).map(asset=>{
    const row=market.instruments?.[asset.symbol];
    const end=row?.history?.at(-1);
    const ok=finite(row?.close)&&row.close>0&&end?.[0]===market.session&&end[1]===row.close;
    return [clean(asset.symbol),esc(asset.name),clean(asset.venue),clean(asset.quote_unit||'Unavailable'),ok?row.close.toFixed(4):'Unavailable'];
  });
  const missing=rows.filter(r=>r[4]==='Unavailable').map(r=>r[0]);
  return card(12,title('Market close',tag(market.session))+
    (missing.length?note('Missing verified close: '+missing.join(', ')+'. No price carried forward.'):'')+note('Adjusted historical closes. These are not executable quotes.')+
    table(['Symbol','Instrument','Venue','Unit','Close'],rows));
}
function mandateDirectory(){
  const portfolios=workspaceSnapshot?.portfolios;
  if(!portfolios)return card(12,title('Mandate holdings')+note('No matching workspace revision.'));
  return ['short','medium','long','aggregate'].map(key=>{
    const item=portfolios[key];
    if(item?.context?.revision!==w.research_id||item.context.price_as_of!==week||
       !unitSum(item.allocations?.map(r=>r.weight)||[])||item.allocations.some(r=>r.weight<0)||
       new Set(item.allocations.map(r=>r.symbol)).size!==item.allocations.length)
      return card(6,title(human(key))+note('Holdings reconciliation required.'));
    return card(6,title(esc(item.title))+note('Proposal · '+week)+
      table(['Symbol','Weight','Variance share'],item.allocations.map(r=>[clean(r.symbol),pp(r.weight),
       item.estimated_volatility>0&&unitSum(item.allocations.map(a=>a.risk_share))?pp(r.risk_share):'Unavailable']))+
       line('Replay drawdown',pp(item.replay?.max_drawdown))+line('Estimated volatility',pp(item.estimated_volatility)));
  }).join('');
}
function reportingDirectory(){
  const rows=reportSnapshot?.reports;
  if(!rows)return card(12,title('Audience reporting')+note('No aligned daily reporting snapshot.'));
  return Object.entries(rows).map(([audience,items])=>card(4,title(clean(human(audience)),tag(reportSnapshot.market_session))+
    items.map(([period,description])=>line(clean(period),esc(description))).join(''))).join('');
}
function serviceStatus(){
  const op=operationsSnapshot;
  const reviews=workspaceSnapshot?.review_history;
  return (reviews?.length?card(12,title('Saved reviews')+
    table(['Recorded','Decision','Rationale'],reviews.map(r=>[clean(r.recorded_at),clean(r.decision),esc(r.rationale||'Unavailable')]))):'')+
    card(6,title('Operations and monitoring')+
    line('Scheduler',clean(op?.scheduler?.status||'Unavailable'))+
    line('Heartbeat check',clean(op?.scheduler?.checked_at||'Unavailable'))+
    line('Publication pipeline',clean(op?.pipeline?.status||'Unavailable'))+
    line('Prospective sessions',op?.prospective?.observed_decision_sessions??'Unavailable')+
    legacy('observations','Inspect operations'))+
    card(6,title('Research workspace')+line('Access',clean(workspaceSnapshot?.role||'Unavailable'))+
    line('Review records',workspaceSnapshot?.review_history?.length??'Unavailable')+
    line('UGX/USD feed',clean(fxSnapshot?.status||'Unavailable'))+
    legacy('decision-home','Review decisions and convert currency'));
}
function connectedPanels(){
  switch(page){
    case 'workspace':return toolDirectory();
    case 'operations':return serviceStatus()+toolDirectory();
    case 'portfolio':return mandateDirectory()+archivedPlans();
    case 'reports':return publicationStudio()+reportingDirectory();
    case 'markets':return priceDirectory();
    default:return '';
  }
}

// Equirectangular projection. Hit detection uses the exact same polygon paths as drawing.
let enlargeCountry=false;
document.addEventListener('click',e=>{
  if(e.target.closest('#atlas-zoom')){
    enlargeCountry=!enlargeCountry;
    render();
    $('#atlas-zoom').focus({preventScroll:true});
  }
});
function map(g,w,h){
  let scale=Math.min((w-4)/360,(h-4)/180),cx=0,cy=0;
  if(page==='atlas'&&enlargeCountry){
    const c=atlasData.countries.find(r=>r.name===selectedRegion);
    // Focus on the largest polygon, avoiding distant islands in the viewport fit.
    const area=ring=>Math.abs(ring.slice(1).reduce((a,[x,y],i)=>a+ring[i][0]*y-ring[i][1]*x,0));
    const ring=c.rings.reduce((a,b)=>area(a)>=area(b)?a:b);
    const xs=ring.map(p=>p[0]),ys=ring.map(p=>p[1]);
    const left=Math.min(...xs),right=Math.max(...xs),top=Math.max(...ys),bottom=Math.min(...ys);
    cx=(left+right)/2;cy=(top+bottom)/2;
    scale=Math.min(w/(right-left),h/(top-bottom))*.72;
  }
  const x=lon=>w/2+(lon-cx)*scale,y=lat=>h/2-(lat-cy)*scale;
  const border=css('line'),land=css('elev'),active=css('accent');
  g.strokeStyle=border;
  g.lineWidth=.5;
  g.globalAlpha=.5;
  for(let i=-180;i<=180;i+=30){
    g.beginPath();g.moveTo(x(i),y(-90));g.lineTo(x(i),y(90));g.stroke();
    if(Math.abs(i)<=90){g.beginPath();g.moveTo(x(-180),y(i));g.lineTo(x(180),y(i));g.stroke();}
  }
  g.globalAlpha=1;
  g.canvas._countries=atlasData.countries.map(country=>{
    const shape=new Path2D();
    for(const ring of country.rings){
      ring.forEach(([lon,lat],i)=>i?shape.lineTo(x(lon),y(lat)):shape.moveTo(x(lon),y(lat)));
      shape.closePath();
    }
    const selected=country.name===selectedRegion;
    g.fillStyle=selected?active:land;
    g.fill(shape,'evenodd');g.strokeStyle=selected?active:border;g.stroke(shape);
    return {shape,name:country.name};
  });
  return [];
}
document.addEventListener('click',event=>{
  const c=event.target.closest('canvas[data-chart="map"]');
  if(!c?._countries)return;
  const bounds=c.getBoundingClientRect(),ctx=c.getContext('2d');
  const x=(event.clientX-bounds.left)*c.width/bounds.width;
  const y=(event.clientY-bounds.top)*c.height/bounds.height;
  const hit=c._countries.find(r=>ctx.isPointInPath(r.shape,x,y,'evenodd'));
  if(hit){selectedRegion=hit.name;render();}
});
function countryOptions(){
  return atlasData.countries.map(c=>'<option '+(selectedRegion===c.name?'selected':'')+'>'+esc(c.name)+'</option>').join('');
}
function annualEvidence(){
  const country=atlasData.countries.find(c=>c.name===selectedRegion);
  const labels=['Real GDP growth','Consumer price inflation'];
  return line('Continent',esc(country.region))+country.annual.map((v,i)=>
    line(labels[i]+(v?' · '+v[0]:''),v?pct(v[1]):'Unavailable')).join('')+
    note('World Bank WDI · latest available annual change, 2022–2025. Revised data for context only. Not a historical trading signal.');
}

async function currencyRequest(url,options={}){
  if(url!=='/api/uganda-fx')throw Error('Unsupported request');
  const headers=new Headers(options.headers);
  if(options.method==='POST'){
    const account=await readResearch('session');
    if(!account?.csrf)throw Error('Session required');
    headers.set('X-CSRF-Token',account.csrf);
  }
  return fetch(url,{...options,headers,cache:'no-store',credentials:'same-origin',redirect:'error'});
}
function archivedPlans(){
  const plans=dashboardSnapshot?.plans;
  if(!Array.isArray(plans)||!plans.length)return '';
  return card(12,title('Archived planning portfolios')+
    note('Historical planning assumptions only. Separate from current weekly proposals and actual performance.')+
    table(['Plan','Price session','Expected annual return','Annual volatility','Estimated rebalance cost'],
      plans.map(plan=>{
        const a=plan.allocation;
        if(!a||a.executable!==false||!validDate(plan.price_session)||!unitSum(Object.values(a.weights||{})))
          return [esc(plan.title),'Unverified','—','—','—'];
        return [esc(plan.title),plan.price_session,pp(a.planning_expected_annual_return),
          pp(a.planning_annual_volatility),pp(a.estimated_rebalance_cost_fraction)];
      }))+legacy('portfolio','Archived positions and assumptions'));
}
