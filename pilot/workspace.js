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
