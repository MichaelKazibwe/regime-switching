function mergeWorkspacePanel(from,to,label){const source=document.querySelector(`[data-panel="${from}"]`),destination=document.querySelector(`[data-panel="${to}"]`),details=el('details',undefined,'merged-research'),summary=el('summary',label);details.dataset.merged=from;details.append(summary);const content=el('div',undefined,'merged-content');while(source.firstChild)content.append(source.firstChild);details.append(content);destination.append(details);source.remove();document.querySelector(`[data-view="${from}"]`)?.remove();document.querySelector(`#section-jump option[value="${from}"]`)?.remove();}
mergeWorkspacePanel('scenarios','overview','Saved-plan scenario comparisons');
mergeWorkspacePanel('training','engines','Model training, validation & evaluation');
mergeWorkspacePanel('assumptions','risk','Plan assumptions & saved identifiers');
Object.assign(titles,workspaceLabels);
const workspaceOriginalView = view;
view = function(requested) {
  const name = workspaceAliases[requested] || requested;
  workspaceOriginalView(name);
  updateWorkspaceNav(name);
  if (workspaceAliases[requested]) document.querySelector(`[data-merged="${requested}"]`).open = true;
  if (name === 'benchmark') renderPilotBenchmark();
  if (name === 'macro') renderMacroMonitor();
  if (name === 'weekly') {
    reviewQueueRevision = null;
    renderWeeklyResearch();
  }
  if (name === 'observations') refreshObservations();
  if (name === 'news') refreshNews();
  if (['decision-home', 'proposal-analysis', 'weekly', 'macro', 'benchmark'].includes(name)) {
    document.querySelector('[aria-label="Plan data status"]').hidden = true;
    document.querySelector('.controls').hidden = true;
    $('portfolio-identity').hidden = name === 'decision-home' || name === 'proposal-analysis';
    $('download-plan').hidden = true;
    $('download-pdf').hidden = true;
  } else {
    $('portfolio-identity').hidden = false;
  }
};
const paletteDialog=el('dialog',undefined,'command-palette');paletteDialog.setAttribute('aria-label','Search workspace');const paletteHeading=el('h2','Jump to a view or instrument'),paletteInput=el('input'),paletteResults=el('div',undefined,'command-results'),paletteClose=el('button','Close','button quiet');paletteInput.id='workspace-search-input';paletteInput.type='search';paletteInput.placeholder='Try “cycle”, “risk” or “SPY”';paletteInput.setAttribute('aria-label','Search views and assets');paletteClose.addEventListener('click',()=>paletteDialog.close());paletteDialog.append(paletteHeading,paletteInput,paletteResults,paletteClose);document.body.append(paletteDialog);
function renderWorkspaceSearch(){const query=paletteInput.value.trim().toLowerCase();paletteResults.replaceChildren();const items=[...Object.entries(workspaceLabels).map(([id,label])=>({id,label,kind:'View'})),...data.catalogue.map(a=>({id:a.symbol,label:`${a.symbol} · ${names[a.symbol]||a.symbol}`,kind:'Instrument'}))].filter(i=>`${i.id} ${i.label}`.toLowerCase().includes(query)).slice(0,9);for(const item of items){const button=el('button',undefined,'command-result');button.append(el('span',item.label),el('small',item.kind));button.addEventListener('click',()=>{paletteDialog.close();if(item.kind==='View')view(item.id);else{view('portfolio');$('asset-search').value=item.id;renderAssets();assetDetail(item.id);}});paletteResults.append(button);}if(!items.length)paletteResults.append(el('p','No views or instruments match.','small muted'));}
function openWorkspaceSearch(){if(paletteDialog.open){paletteDialog.close();return;}paletteInput.value='';renderWorkspaceSearch();paletteDialog.showModal();paletteInput.focus();}paletteInput.addEventListener('input',renderWorkspaceSearch);paletteInput.addEventListener('keydown',event=>{if(event.key==='Enter'){event.preventDefault();paletteResults.querySelector('button')?.click();}});
const ribbonCaption = renderMarketRibbon(homeSubnav, data.latest_market, symbol => {
  view('portfolio');
  $('asset-search').value = symbol;
  renderAssets();
  assetDetail(symbol);
});
const evidenceIdentity=el('details',undefined,'workspace-evidence'),evidenceSummary=el('summary',`Research evidence · market close ${data.training.market_session} · execution disabled`);evidenceIdentity.id='workspace-evidence';evidenceIdentity.append(evidenceSummary,el('p','Weekly candidates, saved plans and hypothetical scenarios have separate dates and revisions. Review the date and assumptions within each view before comparing results. Macro monitoring does not activate portfolio weights.','small'));ribbonCaption.after(evidenceIdentity);
$('download-pdf').textContent='Saved plan PDF ↗';$('download-pdf').title='Original saved plan and amount. Illustration scaling does not change the saved PDF.';
document.querySelector('.workspace-label').textContent='SOVEREIGN INTELLIGENCE';document.querySelector('.sidebar-note p').textContent='Scenario research. No orders or account access.';
function updateMarketVisibility(name) {
  const hide = name !== 'news';
  ribbonCaption.hidden = hide || !ribbonCaption.textContent;
  ribbonCaption.previousElementSibling.hidden = ribbonCaption.hidden;
  evidenceIdentity.hidden = name === 'decision-home' || name === 'proposal-analysis';
}
document.addEventListener('regime:view-changed', event => updateMarketVisibility(event.detail.name));
view(initialWorkspaceView);

// Keep operational failures visible even when the compact terminal is hidden.
const workspaceHealth=el('p',undefined,'workspace-health');workspaceHealth.id='workspace-health';workspaceHealth.setAttribute('role','status');workspaceHealth.setAttribute('aria-live','polite');homeSubnav.after(workspaceHealth);
function updateWorkspaceHealth(){const value=$('terminal-session').textContent;workspaceHealth.hidden=!/STALE|FAILED|CONNECTION LOST/.test(value);workspaceHealth.textContent=workspaceHealth.hidden?'':value;}
new MutationObserver(updateWorkspaceHealth).observe($('terminal-session'),{childList:true,characterData:true,subtree:true});updateWorkspaceHealth();

// Compare only the frozen report's aligned histories. The latest candidate is
// deliberately excluded, including its capital, drawdown and gate status.
function mountStrategyArena(report){
  const arena=el('article',undefined,'panel');
  arena.id='strategy-arena';
  arena.append(el('h2','Strategy arena'));
  document.querySelector('[data-panel="engines"]').prepend(arena);
  const scope=report?.evaluation;
  if(!report?.artifact_integrity_verified||!scope||!report.strategies?.length||!report.benchmarks?.length){
    arena.append(el('p','Verified frozen comparison evidence unavailable.'));return;
  }
  const entries=[...report.strategies,...report.benchmarks];
  const dates=entries[0].history?.map(row=>row[0])||[];
  if(!dates.length||dates.length!==scope.sessions||dates[0]!==scope.start||dates.at(-1)!==scope.end||
      dates.some((date,i)=>i>0&&date<=dates[i-1])||
      entries.some(entry=>entry.history?.length!==dates.length||entry.history.some(([d,v,dd],i)=>
        dates[i]!==d||!Number.isFinite(v)||v<=0||!Number.isFinite(dd)||dd>1e-8||dd<=-1))){
    arena.append(el('p','Comparison withheld. The evaluation paths do not reconcile.'));return;
  }
  arena.append(el('p',dates[0]+' – '+dates.at(-1)+' · '+dates.length+' matched sessions · '+scope.cost_bps+
    ' bp trading cost assumption · zero cash yield · historical shadow evaluation only.','small muted'));
  const controls=el('div',undefined,'range-tools'),first=el('select'),second=el('select');
  for(const [select,label,id] of [[first,'Strategy','arena-first'],[second,'Compare with','arena-second']]){
    const field=el('label',label);
    select.id=id;
    entries.forEach((entry,index)=>{
      if(select===first&&index>=report.strategies.length)return;
      select.add(new Option(human(entry.name),String(index)));
    });
    field.append(select);controls.append(field);
  }
  second.value=String(report.strategies.length);
  const wrap=el('div',undefined,'table-scroll'),table=el('table');
  wrap.tabIndex=0;wrap.setAttribute('role','region');wrap.setAttribute('aria-label','Strategy metrics');
  wrap.append(table);
  const date=el('input'),label=el('label','Inspect a historical close'),output=el('output');
  date.type='range';date.min='0';date.max=String(dates.length-1);date.value=date.max;
  date.id='arena-date';label.append(date);
  output.id='arena-point';output.setAttribute('for',date.id);
  const timeline=el('div',undefined,'arena-timeline');
  timeline.append(label,output);
  const asPercent=value=>Number.isFinite(value)?(value*100).toFixed(2)+'%':'Unavailable';
  function inspect(){
    const i=Number(date.value);
    date.setAttribute('aria-valuetext',dates[i]);
    output.replaceChildren(el('strong',dates[i]));
    for(const select of [first,second]){
      const row=entries[Number(select.value)],point=row.history[i];
      output.append(el('span',human(row.name)+' · '+point[1].toFixed(4)+'× starting capital · drawdown '+asPercent(point[2])));
    }
  }
  function compare(){
    for(const option of second.options)option.disabled=option.value===first.value;
    if(!second.value||second.value===first.value)second.value=String(report.strategies.length);
    const pair=[entries[Number(first.value)],entries[Number(second.value)]];
    const head=el('thead'),titles=el('tr'),body=el('tbody');
    for(const name of ['Full evaluation',...pair.map(entry=>human(entry.name))]){
      const column=el('th',name);column.scope='col';titles.append(column);
    }
    head.append(titles);
    for(const [name,key] of [['Cumulative return','total_return'],['Annualised return','cagr'],
      ['Annual volatility','volatility'],['Sharpe over zero cash','sharpe_over_zero_cash'],
      ['Maximum drawdown','max_drawdown'],['Mean cash','mean_cash'],
      ['Annual traded notional','annual_traded_notional'],['Costs / initial capital','cost_pct_initial_capital'],
      ['Return at double costs','doubled']]){
      const line=el('tr'),title=el('th',name);
      title.scope='row';line.dataset.metric=key;line.append(title);
      for(const row of pair){
        const value=key==='doubled'?row.double_cost_metrics?.total_return:row.metrics?.[key];
        line.append(el('td',key==='sharpe_over_zero_cash'&&Number.isFinite(value)?value.toFixed(3):asPercent(value)));
      }
      body.append(line);
    }
    table.replaceChildren(head,body);inspect();
  }
  first.onchange=second.onchange=compare;
  date.oninput=inspect;
  arena.append(controls,timeline,wrap,el('p','The slider moves the historical readout only. Statistics below it use the entire frozen window. Annualisation uses 252 sessions. Double-cost results require a separate replay. The latest refit is excluded.','small muted'));
  compare();
  researchBookmarks(arena,'arena',()=>report.run_id,()=>{
    const values=[entries[Number(first.value)].name,entries[Number(second.value)].name,dates[Number(date.value)]];
    return {values,label:values.map((v,i)=>i<2?human(v):v).join(' · ')};
  },values=>{
    const a=report.strategies.findIndex(row=>row.name===values[0]);
    const b=entries.findIndex(row=>row.name===values[1]),i=dates.indexOf(values[2]);
    if(values.length!==3||a<0||b<0||a===b||i<0)return false;
    first.value=String(a);second.value=String(b);date.value=String(i);compare();return true;
  });
}
mountStrategyArena(data.training);
