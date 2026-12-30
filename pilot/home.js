const homeViews = new Set(['decision-home', 'proposal-analysis']);
const homeSidebar = document.querySelector('.sidebar nav');
const homeNavigation = homeSidebar;
homeNavigation.replaceChildren();
homeNavigation.setAttribute('aria-label', 'Workspace groups');
const homeSubnav = document.createElement('nav');
homeSubnav.className = 'workspace-subnav';
homeSubnav.setAttribute('aria-label', 'Workspace views');
const workspaceMain = document.getElementById('workspace');
for (const table of workspaceMain.querySelectorAll('table')) {
  const wrapper = table.parentElement;
  const heading = table.closest('article, section')?.querySelector('h2, h3');
  const name = table.getAttribute('aria-label') || wrapper.getAttribute('aria-label') ||
    heading?.textContent.trim();
  if (name && !table.caption && !table.hasAttribute('aria-labelledby')) {
    table.setAttribute('aria-label', name);
  }
  for (const header of table.querySelectorAll('thead th')) {
    if (!header.hasAttribute('scope')) header.scope = header.colSpan > 1 ? 'colgroup' : 'col';
  }
  if (name && wrapper.matches('.table-scroll, .table-wrap')) {
    wrapper.setAttribute('role', 'region');
    wrapper.setAttribute('aria-label', name);
    wrapper.tabIndex = 0;
  }
}
document.querySelector('.topbar').after(homeSubnav);
workspaceMain.append(workspaceMain.querySelector('footer'));
const homeHealth = document.createElement('p');
homeHealth.className = 'workspace-health';
homeHealth.setAttribute('role', 'status');
homeHealth.hidden = true;
homeSubnav.after(homeHealth);
const homeJump = document.getElementById('section-jump');
const homeBrand = document.querySelector('.brand');
homeBrand.href = '#decision-home';
const breadcrumb = document.querySelector('.topbar .eyebrow');
breadcrumb.className = 'workspace-breadcrumb';
breadcrumb.id = 'workspace-breadcrumb';
const pageTitle = document.getElementById('page-title');
pageTitle.tabIndex = -1;
let research, loadingResearch, requestedView, inFlight;
function dashboardEvidence(){
  if(!inFlight) inFlight=fetch('/api/dashboard',{signal:AbortSignal.timeout(20000)})
    .then(r=>{if(!r.ok)throw Error('Research unavailable');return r.json();})
    .finally(()=>{inFlight=null;});
  return inFlight;
}

function updateWorkspaceNav(name) {
  const group = workspaceGroups.find(group => group.views.includes(name));
  if (!group) return;
  document.body.dataset.currentView = name;
  if(location.hash!=='#'+name){
    if(document.body.dataset.hasRoute) history.pushState(null,'','#'+name);
    else history.replaceState(null,'','#'+name);
  }
  document.body.dataset.hasRoute='yes';
  homeJump.value = name;
  if(name==='decision-home')pageTitle.textContent='Investment overview';
  breadcrumb.textContent = group.id === 'home' ? group.label : group.label + ' / ' + workspaceLabels[name];
  document.querySelector('.subtitle').textContent = {
    home:'Your current proposal and the decisions that need attention.',
    portfolios:'Compare allocations and review the evidence behind each proposal.',
    analysis:'Explore portfolio risk and changing economic conditions.',
    intelligence:'Dated market context from disclosed sources.',
    research:'Inspect historical plans, model evidence and operational health.',
  }[group.id];
  for (const button of homeNavigation.children) {
    const active = button.dataset.hub === group.id;
    button.setAttribute('aria-pressed', String(active));
    button.classList.toggle('active', active);
  }
  for (const button of homeSubnav.children) {
    const active = name === button.dataset.view;
    if(!button.dataset.view)continue;
    button.hidden = !group.views.includes(button.dataset.view);
    button.classList.toggle('active', active);
    if (active) button.setAttribute('aria-current', 'page');
    else button.removeAttribute('aria-current');
  }
  document.dispatchEvent(new CustomEvent('regime:view-changed', {detail: {name}}));
}
function showHomeView(name) {
  window.scrollTo(0,0);
  document.querySelectorAll('[data-panel]').forEach(panel => {
    panel.hidden = panel.dataset.panel !== name;
  });
  pageTitle.textContent = workspaceLabels[name];
  document.getElementById('announcement').textContent = workspaceLabels[name];
  updateWorkspaceNav(name);
}

async function pilotView(name, focus = true) {
  requestedView = name;
  if (research) {
    research.view(name);
    if (focus) pageTitle.focus({preventScroll:true});
    return;
  }
  if (homeViews.has(name)) {
    showHomeView(name);
    if (focus) pageTitle.focus({preventScroll:true});
    return;
  }
  if (!loadingResearch) {
    homeHealth.hidden = false;
    homeHealth.textContent = 'Loading research views…';
    loadingResearch = (async () => {
      const payload = await dashboardEvidence();
      research = initializeResearch(payload, requestedView);
      document.body.removeAttribute('data-home-shell');
      homeHealth.hidden = true;
      if (focus) pageTitle.focus({preventScroll:true});
    })().catch(error => {
      homeHealth.textContent = 'Research views are unavailable. Select a view to retry.';
      console.error(error);
    }).finally(() => { loadingResearch = null; });
  }
  await loadingResearch;
}

async function pilotReview(horizon, revision) {
  await pilotView('weekly');
  if (research) await research.review(horizon, revision);
}

for (const group of workspaceGroups) {
  const button = document.createElement('button');
  button.className = 'hub-button';
  button.dataset.hub = group.id;
  const icon = document.createElement('span');
  icon.className = 'hub-icon';
  const paths = {
    home:'M3 10 12 3 21 10V21H14V14H10V21H3Z',
    portfolios:'M3 7H21V20H3Z M8 7V4H16V7 M3 12H21 M11 12V14H13V12',
    analysis:'M4 3V20H21 M8 16V10 M13 16V5 M18 16V8',
    intelligence:'M2 12H7L10 4L14 20L17 12H22',
    research:'M4 4V20 M9 4V20 M14 5L20 19'
  };
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
  svg.setAttribute('viewBox','0 0 24 24');
  const path=document.createElementNS(svg.namespaceURI,'path');
  path.setAttribute('d',paths[group.id]);
  svg.append(path);
  icon.append(svg);
  button.title=group.label;
  button.setAttribute('aria-label',group.label);
  icon.setAttribute('aria-hidden', 'true');
  const caption=document.createElement('span');caption.textContent=group.label;button.append(icon,caption);
  button.addEventListener('click', () => pilotView(group.views[0]));
  homeNavigation.append(button);
}
for (const [name, label] of Object.entries(workspaceLabels)) {
  homeJump.add(new Option(label, name));
  const button = document.createElement('button');
  button.className = 'nav';
  button.dataset.view = name;
  button.textContent = name === 'decision-home' ? 'Weekly proposal' : label;
  button.addEventListener('click', () => pilotView(name));
  homeSubnav.append(button);
}
homeJump.addEventListener('change', () => pilotView(homeJump.value));
homeBrand.addEventListener('click', event => {
  event.preventDefault();
  pilotView('decision-home');
});
const homeSearch = document.createElement('button');
homeSearch.id = 'workspace-search';
homeSearch.className = 'workspace-search';
homeSearch.textContent = 'Search views or assets';
homeSearch.addEventListener('click', async () => {
  if (!research) await pilotView('overview', false);
  research?.search();
});
const currencyShortcut = document.createElement('button');
currencyShortcut.type = 'button';
currencyShortcut.className = 'button quiet';
currencyShortcut.id = 'workspace-currency';
currencyShortcut.textContent = 'UGX / USD';
currencyShortcut.setAttribute('aria-label', 'Open UGX / USD converter');
currencyShortcut.addEventListener('click', async () => {
  await pilotView('decision-home', false);
  const panel = document.getElementById('uganda-fx-panel');
  panel.open = true;
  panel.querySelector('summary').focus();
  panel.scrollIntoView({block:'start'});
});
document.querySelector('.top-actions').prepend(currencyShortcut, homeSearch);
document.addEventListener('keydown', event => {
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
    event.preventDefault();
    homeSearch.click();
  }
});
document.getElementById('theme-toggle').addEventListener('click', () => {
  const dark = !document.body.classList.contains('night');
  setMode(dark);
  remember('theme',dark?'dark':'light');
  document.dispatchEvent(new Event('regime:palette'));
});
const collapse = document.createElement('button');
collapse.className = 'rail-toggle';
collapse.type = 'button';
collapse.setAttribute('aria-label','Collapse navigation');
homeNavigation.after(collapse);
function rail(compact){
  document.body.classList.toggle('rail',compact);
  collapse.setAttribute('aria-expanded',String(!compact));
  collapse.setAttribute('aria-label',compact?'Expand navigation':'Collapse navigation');
  collapse.textContent = compact?'›':'‹  Collapse';
}
rail(preference('rail','wide')==='compact');
collapse.onclick=()=>{
  const compact = !document.body.classList.contains('rail');
  rail(compact);
  remember('rail',compact?'compact':'wide');
};
document.body.dataset.homeShell = '';
window.addEventListener('popstate',()=>{
  const route=location.hash.slice(1);
  if(Object.hasOwn(workspaceLabels,route))pilotView(route);
});
const initialView = location.hash.slice(1);
showHomeView(homeViews.has(initialView) ? initialView : 'decision-home');
if (Object.hasOwn(workspaceLabels, initialView) || Object.hasOwn(workspaceAliases, initialView)) {
  if (!homeViews.has(initialView)) {
    history.replaceState(null, '', '#' + initialView);
    pilotView(initialView, false);
  }
}

// The historical reference is independent of the selected weekly proposal.
{
  const byId=id=>document.getElementById(id);
  const plot=byId('ref-chart'), range=byId('ref-range'), begin=byId('ref-start'), end=byId('ref-end');
  const mode=byId('ref-mode'), readout=byId('ref-readout'), save=byId('ref-export');
  const loadButton=byId('load-reference');
  const lookback=byId('ref-window'),imageExport=byId('ref-image');
  const metricName=()=>({loss:'drawdown',return:'return',rolling:'rolling-return-'+lookback.value,volatility:'annual-volatility-'+lookback.value})[mode.value];
  imageExport.onclick=()=>{
    if(points.length<2)return;
    draw();
    const canvas=document.createElement('canvas'),ratio=plot.width/plot.clientWidth;
    canvas.width=plot.width;canvas.height=plot.height+Math.round(84*ratio);
    const ctx=canvas.getContext('2d'),style=getComputedStyle(document.body);
    ctx.fillStyle=style.getPropertyValue('--surface');ctx.fillRect(0,0,canvas.width,canvas.height);
    ctx.drawImage(plot,0,Math.round(56*ratio));ctx.scale(ratio,ratio);
    ctx.fillStyle=style.getPropertyValue('--ink');ctx.font='bold 14px system-ui';
    ctx.fillText('REGIME   /   '+metricName(),8,20);
    ctx.font='12px system-ui';ctx.fillText('Growth & Resilience vs 60/40 US (dashed)',8,42,plot.clientWidth-16);
    ctx.fillText('Historical USD research · '+points.length+' observations',8,plot.clientHeight+76,plot.clientWidth-16);
    const a=document.createElement('a');a.href=canvas.toDataURL();a.download='REGIME-'+metricName()+'.png';a.click();
  };
  for(const [label,target] of [['Daily marks','reporting-heading'],['Review queue','decision-queue-heading'],['Allocation','decision-allocation-chart']]){
    const jump=document.createElement('button');
    jump.className='nav'; jump.textContent=label;
    jump.onclick=()=>{
      const section=byId(target).closest('section,article');
      section.tabIndex=-1;
      section.focus({preventScroll:true});
      section.scrollIntoView({block:'start'});
    };
    jump.hidden=document.body.dataset.currentView!=='decision-home';
    document.addEventListener('regime:view-changed',e=>{jump.hidden=e.detail.name!=='decision-home';});
    homeSubnav.append(jump);
  }
  byId('home-risk').onclick=()=>pilotView('proposal-analysis');
  byId('open-monitor').onclick=()=>pilotView('macro');
  let rows=[],points=[],cursor=0,frame;
  const percent=v=>(v*100).toFixed(2)+'%';
  function draw(){
    const width=plot.clientWidth,height=plot.clientHeight;
    if(!width)return;
    const pixel=Math.min(devicePixelRatio,2);
    plot.width=width*pixel;plot.height=height*pixel;
    if(points.length<2)return;
    const ctx=plot.getContext('2d'), style=getComputedStyle(document.body);
    const color=key=>style.getPropertyValue('--'+key).trim();
    ctx.scale(pixel,pixel);
    const values=points.flatMap(r=>r.slice(1));
    const low=Math.min(0,...values),high=Math.max(0,...values);
    const x=i=>66+i*(width-76)/(points.length-1);
    const y=v=>height-28-(v-low)*(height-46)/(high-low||1);
    ctx.font='12px system-ui';ctx.fillStyle=color('chart-ink');ctx.strokeStyle=color('chart-grid');
    for(let i=0;i<=(high===low?0:4);i++){
      const v=low+(high-low)*i/4;
      ctx.fillText((v*100).toFixed(1)+'%',0,y(v)+4);
      ctx.beginPath();ctx.moveTo(66,y(v));ctx.lineTo(width-10,y(v));ctx.stroke();
    }
    ctx.fillText(points[0][0],66,height-6);
    ctx.fillText(points.at(-1)[0],width-83,height-6);
    for(const j of [1,2]){
      ctx.strokeStyle=color(j===1?'accent':'benchmark');ctx.lineWidth=2;
      ctx.setLineDash(j===1?[]:[6,5]);ctx.beginPath();
      points.forEach((row,i)=>ctx.lineTo(x(i),y(row[j])));
      ctx.stroke();
    }
    ctx.strokeStyle=color('teal');ctx.lineWidth=1;ctx.beginPath();
    ctx.moveTo(x(cursor),10);ctx.lineTo(x(cursor),height-28);ctx.stroke();
    const [day,a,b]=points[cursor];
    readout.textContent=day+' · Solid — Growth & Resilience '+percent(a)+' · Dashed — 60/40 US '+percent(b);
  }
  function refreshPlot(){
    cancelAnimationFrame(frame);frame=requestAnimationFrame(draw);
  }
  function calculate(){
    const selected=rows.filter(r=>r[0]>=begin.value&&r[0]<=end.value);
    const n=Number(lookback.value),rolling=['rolling','volatility'].includes(mode.value);
    lookback.disabled=!rolling;
    const peak=[0,0,0];
    points=selected.slice(rolling?n:0).map((row,i)=>[row[0],...[1,2].map(j=>{
      if(mode.value==='rolling')return row[j]/selected[i][j]-1;
      if(mode.value==='volatility'){
        const returns=selected.slice(i+1,i+n+1).map((r,k)=>r[j]/selected[i+k][j]-1);
        const mean=returns.reduce((a,b)=>a+b,0)/n;
        return Math.sqrt(252*returns.reduce((a,b)=>a+(b-mean)**2,0)/(n-1));
      }
      peak[j]=Math.max(peak[j],row[j]);
      return row[j]/(mode.value==='loss'?peak[j]:selected[0][j])-1;
    })]);
    cursor=Math.max(0,points.length-1);
    save.disabled=imageExport.disabled=points.length<2;
    byId('ref-method').textContent=points.length+' plotted observations · '+(mode.value==='volatility'?
      n+' daily returns per point · sample standard deviation annualised using 252 sessions.':
      mode.value==='rolling'?n+' sessions per point · compounded return.':'First visible close is the reference.');
    if(save.disabled)readout.textContent='Select at least '+(rolling?n+2:2)+' observed closes.';
    refreshPlot();
  }
  plot.onpointermove=e=>{
    cursor=Math.max(0,Math.min(points.length-1,Math.round((e.offsetX-66)/(plot.clientWidth-76)*(points.length-1))));
    refreshPlot();
  };
  plot.onkeydown=e=>{
    if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;
    e.preventDefault();
    cursor=Math.max(0,Math.min(points.length-1,e.key==='Home'?0:e.key==='End'?points.length-1:cursor+(e.key==='ArrowRight'?1:-1)));
    refreshPlot();
  };
  save.onclick=()=>{
    if(points.length<2)return;
    const name=metricName();
    const csv=['date,Growth & Resilience '+name+' decimal,60/40 US '+name+' decimal',...points.map(row=>row.join(','))];
    const a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob([csv.join('\n')],{type:'text/csv'}));
    a.download='REGIME-historical-'+name+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  };
  const presets=new Map();
  range.onchange=()=>{
    if(range.value!=='Custom'){begin.value=presets.get(range.value);end.value=rows.at(-1)[0];calculate();}
  };
  begin.onchange=end.onchange=()=>{range.value='Custom';calculate();};
  mode.onchange=lookback.onchange=calculate;
  document.addEventListener('regime:palette',refreshPlot);
  new ResizeObserver(refreshPlot).observe(plot);
  const compass=document.createElement('details');
  compass.id='regime-compass';
  const label=document.createElement('summary'),distribution=document.createElement('div');
  label.textContent='Regime compass · inspect shadow probabilities';
  compass.append(label,distribution);
  byId('executive-regime').closest('.macro-strip').after(compass);
  compass.hidden=true;
  let macroSession, macroPending=false, latestSession;
  async function loadSignal(session){
    latestSession=session;
    if(macroPending||!session||session===macroSession)return;
    macroSession=null;
    compass.hidden=true;
    distribution.replaceChildren();
    const hint=byId('executive-regime');
    hint.textContent='Checking dated macro evidence…';
    macroPending=true;
    try{
      const response=await fetch('/api/macro-alpha',{signal:AbortSignal.timeout(10000)});
      if(!response.ok)throw Error();
      const evidence=await response.json(), f=evidence.forecast;
      const probs=f?.prediction?.probabilities;
      if(f?.market_session!==session||!Array.isArray(probs)||!probs.length||
          !probs.every(v=>Number.isFinite(v)&&v>=0&&v<=1)||Math.abs(probs.reduce((a,b)=>a+b,0)-1)>1e-6||
          !Array.isArray(f.regimes)||new Set(f.regimes).size!==probs.length||
          !f.regimes.every(name=>typeof name==='string'&&name.trim())||f.regimes.length!==probs.length||f.portfolio_activation_enabled!==false)throw Error();
      if(session!==latestSession)return;
      for(const [index,name] of f.regimes.entries()){
        const row=document.createElement('label'),bar=document.createElement('meter');
        bar.min=0;bar.max=1;bar.value=probs[index];
        row.append(name.replaceAll('_',' '),bar,percent(probs[index]));
        distribution.append(row);
      }
      const note=document.createElement('p');
      note.textContent='Model probabilities for the same forecast horizon. Display rounding can affect the total. These are not recession probabilities or portfolio allocations.';
      distribution.append(note);
      compass.hidden=false;
      const best=probs.indexOf(Math.max(...probs));
      hint.textContent=(evidence.stale?'Stale · ':'')+'Shadow forecast · '+session+' · '+f.prediction.settings.horizon_sessions+
        ' sessions · '+f.regimes[best].replaceAll('_',' ')+' '+percent(probs[best])+
        (f.strict_full_input_available?'':' · partial inputs')+' · no allocation override';
      macroSession=evidence.stale?null:session;
    }catch{hint.textContent='No matching verified regime forecast · proposal figures remain separate.';}
    finally{macroPending=false;if(latestSession!==session)loadSignal(latestSession);}
  }
  document.addEventListener('regime:published',e=>loadSignal(e.detail));
  function reference(payload){
    const g=payload.growth_resilience,c=g?.chart;
    if(g?.name!=='Growth & Resilience'||!c||!c.series[g.name]||!c.series['60/40 US'])throw Error('Missing series');
    rows=c.dates.map((day,i)=>[day,c.series[g.name][i],c.series['60/40 US'][i]]);
    if(rows.length<2||rows.some(([day,a,b],i)=>!/^\d{4}-\d{2}-\d{2}$/.test(day)||(i&&day<=rows[i-1][0])||
       ![a,b].every(v=>Number.isFinite(v)&&v>0)))throw Error('Unsupported observations');
    const first=rows[0][0],last=rows.at(-1)[0];
    begin.min=end.min=first;begin.max=end.max=last;
    range.replaceChildren();
    for(const label of ['1D','1W','1M','3M','6M','YTD','1Y','3Y','5Y','ALL','Custom']){
      const date=new Date(last+'T00:00:00Z'),n=parseInt(label,10);
      if(label==='ALL'||label==='Custom')date.setTime(Date.parse(first));
      else if(label==='YTD')date.setUTCMonth(0,0);
      else if(label.endsWith('D'))date.setUTCDate(date.getUTCDate()-1);
      else if(label.endsWith('W'))date.setUTCDate(date.getUTCDate()-7);
      else {
        const d=date.getUTCDate();
        date.setUTCMonth(date.getUTCMonth()-n*(label.endsWith('Y')?12:1),1);
        date.setUTCDate(Math.min(d,new Date(Date.UTC(date.getUTCFullYear(),date.getUTCMonth()+1,0)).getUTCDate()));
      }
      const target=date.toISOString().slice(0,10);
      const start=rows.findLast(r=>r[0]<=target)?.[0];
      const option=new Option(label,label);
      option.disabled=!start||(label==='1D'&&start!==target);
      presets.set(label,start);range.add(option);
    }
    range.value='ALL';byId('reference-panel').hidden=false;loadButton.hidden=true;
    byId('history-note').textContent='Historical research · Growth & Resilience versus 60/40 US. Separate from your proposal and account. Returns and drawdown peaks start at the first displayed close.';
    range.onchange();
  }
  loadButton.onclick=async()=>{
    loadButton.disabled=true;
    try{reference(await dashboardEvidence());}
    catch{
      byId('history-note').textContent='Historical reference unavailable. Verified matching dates and both series are required. The weekly proposal remains separate.';
      loadButton.textContent='Retry historical comparison';
    }
    finally{loadButton.disabled=false;}
  };
}

// The development preview can display provider marks independently of model approval.
if (openedUiRevision) {
  const closePanel=document.createElement('section');
  closePanel.className='close-monitor';
  closePanel.setAttribute('aria-label','Reference market close');
  const label=document.createElement('strong'),marks=document.createElement('span');
  const note=document.createElement('small');
  label.textContent='Checking the latest completed market session…';
  closePanel.append(label,marks,note);
  document.getElementById('decision-status').after(closePanel);
  const usd=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
  let active=false;
  async function refreshReference(){
    if(active||document.hidden||document.body.dataset.currentView!=='decision-home')return;
    active=true;
    try{
      const response=await fetch('/api/reference-close',{cache:'no-store',signal:AbortSignal.timeout(25000)});
      if(!response.ok)throw Error();
      const {status,observation,expected}=await response.json();
      if(!observation||!['CURRENT','RETAINED'].includes(status))throw Error();
      const current=status==='CURRENT'&&expected===observation.session;
      label.textContent=(current?'Market close · ':'Refresh failed · retained close · ')+observation.session;
      closePanel.classList.toggle('delayed',!current);
      marks.textContent=Object.entries(observation.quotes).map(([ticker,value])=>ticker+' '+usd.format(value)).join('   ·   ');
      note.textContent=(observation.source==='VERIFIED_SNAPSHOT'?'Verified daily snapshot · adjusted USD closes · captured ':'Yahoo Finance · adjusted USD closes · checked ')+new Date(observation.fetched_at).toLocaleString()+
        ' · Reference only. Model and proposal dates are separate.';
    }catch{
      closePanel.classList.add('delayed');
      label.textContent='Reference close unavailable';
      marks.textContent='';
      note.textContent='The provider did not return a complete price set. The dated research snapshot remains visible.';
    }finally{active=false;}
  }
  refreshReference();
  document.addEventListener('visibilitychange',refreshReference);
  document.addEventListener('regime:view-changed',refreshReference);
  setInterval(refreshReference,60000);
}

// Keyboard-accessible directory. All destinations reuse the existing permissioned views.
{
  document.body.dataset.institutional='';
  const get=id=>document.getElementById(id);
  const make=(tag,label,style)=>{
    const node=document.createElement(tag);
    if(label)node.textContent=label;
    if(style)node.className=style;
    return node;
  };
  const compass=document.createElementNS('http://www.w3.org/2000/svg','svg');
  compass.setAttribute('viewBox','0 0 40 40');
  const orbit=document.createElementNS(compass.namespaceURI,'path');
  orbit.setAttribute('d','M20 3a17 17 0 1 0 0 34a17 17 0 1 0 0-34 M3 20h34 M20 3C8 12 8 28 20 37C32 28 32 12 20 3Z M6 30L34 10');
  orbit.setAttribute('fill','none');
  orbit.setAttribute('stroke','currentColor');
  orbit.setAttribute('stroke-width','1.7');
  compass.append(orbit);
  document.querySelector('.brand-mark').replaceChildren(compass);
  document.querySelector('.workspace-label').textContent='SOVEREIGN INTELLIGENCE';
  homeBrand.setAttribute('aria-label','REGIME · Investment Intelligence · Overview');
  const dialog=make('dialog');dialog.id='workspace-directory';
  dialog.setAttribute('aria-labelledby','directory-title');
  const launch=make('button','Workspace','button quiet');
  launch.id='open-directory';launch.setAttribute('aria-haspopup','dialog');
  const head=make('div',null,'directory-head'),title=make('h2','Investment Intelligence');
  title.id='directory-title';
  const close=make('button','Close','button quiet');
  close.onclick=()=>dialog.close();head.append(title,close);
  const directory=make('div',null,'regime-directory');
  const notice=make('p');notice.setAttribute('role','status');
  dialog.append(head,notice,directory);
  document.body.append(dialog);
  homeSearch.before(launch);
  launch.onclick=()=>{
    notice.textContent=get('decision-queue-status')?.textContent||'Review status is loading.';
    dialog.showModal();
  };
  async function jump(view,id){
    dialog.close();
    await pilotView(view);
    if(!id)return;
    const seek=()=>{
      const dest=get(id);
      if(!dest||dest.hidden||dest.closest('[hidden]'))return false;
      if(dest.tagName==='DETAILS')dest.open=true;
      const focus=dest.querySelector('summary')||dest;
      if(!focus.matches('button,input,select,summary'))focus.tabIndex=-1;
      focus.focus({preventScroll:true});dest.scrollIntoView({block:'start'});return true;
    };
    if(seek())return;
    const observer=new MutationObserver(()=>{if(document.body.dataset.currentView!==view||seek())observer.disconnect();});
    observer.observe(workspaceMain,{childList:true,subtree:true,attributes:true,attributeFilter:['hidden']});
    setTimeout(()=>{observer.disconnect();},15000);
  }
  for(const [group,items] of [
    ['Investment workspace',[['Overview','decision-home'],['Portfolios','weekly'],['Performance','performance'],['Capital and funding','weekly','funding-panel'],['Capital DNA','decision-home','capital-dna']]],
    ['Research terminal',[['Macro intelligence','macro'],['Economic time machine','macro','economic-time-machine'],['Market intelligence','news'],['Strategy laboratory','engines'],['Strategy arena','engines','strategy-arena'],['Backtesting','benchmark']]],
    ['Risk and governance',[['Risk intelligence','proposal-analysis'],['Model lifecycle','weekly','weekly-model-lifecycle'],['Review and approvals','decision-home','decision-queue-heading']]],
    ['Operations',[['Daily reports','decision-home','reporting-heading'],['Weekly reports','weekly','weekly-pdf'],['Data centre','observations'],['Currency converter','decision-home','uganda-fx-panel']]]
  ]){
    const section=make('section');section.append(make('h3',group));
    for(const [label,view,id] of items){
      const button=make('button',label,'button quiet');
      button.onclick=()=>jump(view,id);section.append(button);
    }
    directory.append(section);
  }
  const density=make('button',null,'button quiet');
  density.id='density-choice';
  function setDensity(value){
    const compact=value==='compact';
    document.body.dataset.density=compact?'compact':'comfortable';
    density.textContent='Compact tables';density.setAttribute('aria-pressed',String(compact));
  }
  setDensity(preference('density','comfortable'));
  density.onclick=()=>{setDensity(document.body.dataset.density==='compact'?'comfortable':'compact');remember('density',document.body.dataset.density);};
  directory.lastChild.append(density);
  // Only display preferences and public route identifiers enter browser storage.
  const spaces = {
    Macro:['The world today.','atlas',['macro','news','benchmark','observations']],
    Wealth:['Your financial future.','ivory',['decision-home','weekly','proposal-analysis','growth']],
    Research:['Discover opportunities.','atlas',['engines','portfolio','dynamic','growth','benchmark']],
    Institutional:['Capital in perspective.','midnight',['weekly','proposal-analysis','performance','observations']],
    Quant:['Investigate the evidence.','carbon',['benchmark','engines','performance','risk']]
  };
  const palettes={auto:'Mode default',system:'System appearance',atlas:'Atlas Ocean',carbon:'Obsidian Carbon',
    midnight:'Sovereign Midnight',ivory:'Meridian Ivory',platinum:'Arctic Platinum'};
  const levels={Explorer:'Explorer',Professional:'Professional',Expert:'Expert'};
  const saved=(key,choices,fallback)=>{
    const value=preference(key,fallback);
    return Object.hasOwn(choices,value)?value:fallback;
  };
  let space=saved('space',spaces,'Macro');
  const bar=make('section',null,'sovereign'),modes=make('div',null,'mode-list');
  bar.setAttribute('aria-label','Sovereign Intelligence');
  modes.setAttribute('role','group');modes.setAttribute('aria-label','Interface mode');
  const heading=make('strong'),links=make('div',null,'mode-links');
  const inspect=make('button','Inspect view','button quiet');
  inspect.id='inspect-view';inspect.setAttribute('aria-haspopup','dialog');
  bar.append(modes,heading,links,inspect);
  homeSubnav.before(bar);
  const controls=make('div',null,'appearance');
  head.after(controls);
  function choice(key,label,options,initial){
    const wrapper=make('label',label),select=make('select');
    select.id='si-'+key;
    for(const [id,name] of Object.entries(options))select.add(new Option(name,id));
    select.value=saved(key,options,initial);
    wrapper.append(select);controls.append(wrapper);
    return select;
  }
  const theme=choice('atmosphere','Appearance',palettes,preference('theme','')==='light'?'platinum':'auto');
  const defaults=Object.fromEntries(Object.entries(palettes).slice(2));
  const preferred=choice('default','Mode default',defaults,spaces[space][1]);
  const level=choice('expertise','Analytical depth',levels,'Professional');
  const system=matchMedia('(prefers-color-scheme: dark)');
  function applyTheme(){
    const id=theme.value==='auto'?preferred.value:theme.value==='system'?(system.matches?'atlas':'platinum'):theme.value;
    document.body.dataset.atmosphere=id;
    setMode(!['ivory','platinum'].includes(id));
    document.dispatchEvent(new Event('regime:palette'));
  }
  theme.onchange=()=>{remember('atmosphere',theme.value);applyTheme();};
  preferred.onchange=()=>{remember('palette-'+space,preferred.value);applyTheme();};
  level.onchange=()=>{remember('expertise',level.value);document.body.dataset.expertise=level.value;};
  document.body.dataset.expertise=level.value;
  system.addEventListener('change',()=>{if(theme.value==='system')applyTheme();});
  get('theme-toggle').addEventListener('click',()=>{
    theme.value=document.body.classList.contains('night')?'atlas':'platinum';
    theme.onchange();
  });
  const desk=make('section',null,'si-desk');
  desk.setAttribute('aria-label','Mode briefing');
  get('executive').after(desk);
  const briefs={
    Macro:[['Regime outlook','executive-regime','macro'],['Reporting basis','reporting-dates','observations']],
    Wealth:[['Proposed allocation','decision-allocation-legend','decision-home','decision-allocation-chart'],['Hypothetical shocks','home-stress','proposal-analysis']],
    Research:[['Proposal evidence','decision-dates','weekly'],['Reference methodology','history-note','decision-home','executive-history']],
    Institutional:[['Review status','decision-queue-status','decision-home','decision-queue-heading'],['Funding review','decision-dates','weekly','funding-panel']],
    Quant:[['Shadow signal','executive-regime','macro'],['Stress inputs','home-stress','proposal-analysis']]
  };
  const briefObserver=new MutationObserver(renderBriefing);
  function renderBriefing(){
    desk.replaceChildren();
    briefObserver.disconnect();
    for(const [title,id,route,target] of briefs[space]){
      const source=get(id);
      briefObserver.observe(source,{subtree:true,childList:true,characterData:true});
      const card=make('article'),action=make('button',title+' →','section-link');
      action.onclick=()=>jump(route,target);
      card.append(action);
      if(source.children.length && ['home-stress','decision-allocation-legend'].includes(id)){
        for(const row of source.children)card.append(make('p',Array.from(row.children,c=>c.textContent.trim()).filter(Boolean).join(' · ')));
      }else card.append(make('p',source.textContent.trim()||'Evidence unavailable'));
      desk.append(card);
    }
    desk.hidden=get('executive').hidden;
    briefObserver.observe(get('executive'),{attributes:true,attributeFilter:['hidden']});
  }
  function enter(name){
    space=name;
    renderBriefing();
    const [line,defaultTheme,routes]=spaces[name];
    preferred.value=saved('palette-'+name,defaults,defaultTheme);
    preferred.parentElement.firstChild.textContent=name+' default';
    heading.textContent=line;
    for(const button of modes.children)button.setAttribute('aria-pressed',String(button.textContent===name));
    links.replaceChildren();
    for(const route of routes){
      const button=make('button',workspaceLabels[route]);
      button.onclick=()=>pilotView(route);
      links.append(button);
    }
    setDensity(preference('density',['Quant','Institutional'].includes(name)?'compact':'comfortable'));
    applyTheme();
  }
  for(const name of Object.keys(spaces)){
    const button=make('button',name);
    button.onclick=()=>{remember('space',name);enter(name);};
    modes.append(button);
  }
  enter(space);
  const inspector=make('dialog',null,'si-inspector'),exit=make('button','Close','button quiet');
  const context=make('div');
  inspector.setAttribute('aria-label','Research context');
  exit.onclick=()=>inspector.close();
  inspector.append(context,exit);document.body.append(inspector);
  const guidance={
    'decision-home':['Review the proposal before comparing it with past results.','Proposal weights and fixed-unit model marks use separate dates.','Historical comparison uses the Growth & Resilience reference regardless of proposal.'],
    'proposal-analysis':['A shock shows what could happen under a chosen assumption.','Inspect the portfolio loss alongside cash and binding limits.','Scenario loss is conditional. It does not estimate the probability of recession.'],
    macro:['Check when each economic figure became available.','Compare the observation period with the release date.','Only matured predictions can contribute to forecast scores.'],
    benchmark:['Compare the strategy with a simpler alternative.','Check the evaluation window and trading costs.','Separate the frozen evaluation from the latest refit.'],
    weekly:['Check cash and upcoming commitments first.','Review net returns against the matching mandate.','Check cost and carry conventions and the publication identifier before attribution.'],
    performance:['A drawdown is a decline from an earlier peak.','Compare both paths over a shared period.','Drawdown equals current value divided by the running maximum minus one.']
  };
  const savedLinks=make('div',null,'mode-links');
  controls.after(savedLinks);
  const recent=make('div',null,'mode-links');
  const recentTitle=make('h3','Recent views');
  savedLinks.after(recentTitle,recent);
  const visited=new Set();
  function track(route){
    if(!Object.hasOwn(workspaceLabels,route))return;
    visited.delete(route);visited.add(route);
    recent.replaceChildren();
    for(const id of Array.from(visited).reverse().slice(0,5)){
      const button=make('button',workspaceLabels[id]);
      button.onclick=()=>jump(id);
      recent.append(button);
    }
  }
  track(document.body.dataset.currentView);
  document.addEventListener('regime:view-changed',event=>track(event.detail.name));
  const paths=make('details',null,'si-paths'),steps=make('div',null,'mode-links');
  paths.append(make('summary','Follow a decision from evidence to review'),steps);
  savedLinks.after(paths);
  for(const [label,route,id] of [
    ['1 · Market observations','news'],['2 · Regime evidence','macro','macro-monitor-summary'],
    ['3 · Strategy research','engines'],['4 · Proposed allocation','decision-home','decision-allocation-chart'],
    ['5 · Stress and limits','proposal-analysis'],['6 · Funding','weekly','funding-panel'],
    ['7 · Model review','weekly','weekly-model-lifecycle'],['8 · Decision queue','decision-home','decision-queue-heading']
  ]){
    const step=make('button',label);
    step.onclick=()=>jump(route,id);
    steps.append(step);
  }
  function destinations(){
    savedLinks.replaceChildren();
    for(const [route,title] of Object.entries(workspaceLabels)){
      if(preference('pin-'+route,'')!=='yes')continue;
      const button=make('button','★ '+title);
      button.onclick=()=>jump(route);savedLinks.append(button);
    }
  }
  destinations();
  inspect.onclick=()=>{
    const route=document.body.dataset.currentView;
    if(!Object.hasOwn(workspaceLabels,route))return;
    const panel=document.querySelector('[data-panel="'+route+'"]');
    context.replaceChildren(make('small',space+' · '+level.value+' · Research only'),make('h2',workspaceLabels[route]));
    const lines=guidance[route]||['Check the date and source of this view.','Separate historical observations from hypothetical results.','Verify the evidence revision and coverage before comparing models.'];
    for(const line of lines.slice(0,Object.keys(levels).indexOf(level.value)+1))context.append(make('p',line));
    const pin=make('button',null,'button quiet'),key='pin-'+route;
    function refreshPin(){pin.textContent=preference(key,'')==='yes'?'Unpin view':'Pin to Workspace';}
    pin.onclick=()=>{remember(key,preference(key,'')==='yes'?'no':'yes');refreshPin();destinations();};
    refreshPin();context.append(pin);
    for(const item of panel.querySelectorAll('h2,h3,summary')){
      if(!item.getClientRects().length||!item.textContent.trim())continue;
      const link=make('button',item.textContent.trim(),'section-link');
      link.onclick=()=>{inspector.close();item.tabIndex=-1;item.focus();item.scrollIntoView({block:'center'});};
      context.append(link);
    }
    inspector.showModal();
  };
}
