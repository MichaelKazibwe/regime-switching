const macroMonitorPanel=document.querySelector('[data-panel="macro"]'),macroMonitorArchive=el('details',undefined,'panel macro-monitor-archive');macroMonitorArchive.append(el('summary','Archived plan-date macro context & conditional quarterly scenarios'));for(const child of [...macroMonitorPanel.children])if(child.id!=='allocation-lab')macroMonitorArchive.append(child);macroMonitorPanel.prepend(macroMonitorArchive);macroMonitorPanel.prepend($('macro-monitor-template').content.cloneNode(true));
let macroMonitorData=null,macroMonitorLoading=false,macroMonitorFetched=0;
const monitorNumber=value=>Number.isFinite(value)?value.toFixed(2):'Unavailable',monitorPercent=value=>Number.isFinite(value)?`${(value*100).toFixed(2)}%`:'Unavailable';
const macroMonitorOriginalIdentity=renderPortfolioIdentity;renderPortfolioIdentity=function(name){if(name!=='macro'){macroMonitorOriginalIdentity(name);return;}$('portfolio-identity').replaceChildren(el('strong','Daily macro monitoring · observed conditions'),el('span',macroMonitorData?`Verified market session ${macroMonitorData.market_session}. Quarter aggregates summarize available daily observations, not forecasts.`:'Loading source-bound daily observations. Archived plan-date scenarios are separate.'));};
function selectedMacroRows(){return macroMonitorData?.rows.filter(row=>row.quarter===$('macro-monitor-quarter').value)||[];}
// Browse individual vintages without changing the quarter summary or forecast.
const timeMachine=el('section',undefined,'panel');
timeMachine.id='economic-time-machine';
timeMachine.setAttribute('aria-labelledby','time-machine-title');
const machineTitle=el('h2','Economic time machine');
machineTitle.id='time-machine-title';
const machineControls=el('div',undefined,'range-tools');
const machineSession=el('select'),machineSeries=el('select'),machineFilter=el('select');
const machineReadout=el('div'),machineNotice=el('p',undefined,'small muted');
machineReadout.id='macro-vintage';
machineReadout.setAttribute('aria-live','polite');
machineReadout.setAttribute('aria-atomic','true');
for(const [control,id,label] of [[machineSeries,'macro-indicator','Indicator'],[machineFilter,'macro-filter','Sessions'],[machineSession,'macro-vintage-date','As known on']]){
  control.id=id;
  const field=el('label',label);field.append(control);machineControls.append(field);
}
machineFilter.add(new Option('All observed sessions','all'));
machineFilter.add(new Option('New or revised releases','release'));
timeMachine.append(machineTitle,el('p','Explore what was known at each session in the selected quarter. Carried monthly data are not new observations.','small muted'),machineControls,machineNotice,machineReadout);
$('macro-monitor-cards').closest('article').after(timeMachine);
function renderVintage(){
  machineReadout.replaceChildren();
  const rows=selectedMacroRows(),i=rows.findIndex(row=>row.date===machineSession.value);
  const key=machineSeries.value,meta=macroMonitorData?.series[key];
  if(i<0||!meta){machineReadout.append(el('p','No matching sessions in this quarter.'));return;}
  const row=rows[i],item=row.series[key];
  const known=(sample,entry)=>entry?.status==='AVAILABLE'&&Number.isFinite(entry.value)&&
    Date.parse(entry.available_at)<=Date.parse(sample.as_of)&&entry.observation_date<=sample.date;
  if(!known(row,item)){
    machineReadout.append(el('p',row.date+' · No eligible value at this cutoff. '+(item?.status||'Missing evidence')));
    return;
  }
  const earlier=rows.slice(0,i).reverse().find(sample=>{
    const past=sample.series[key];
    return known(sample,past)&&past.available_at!==item.available_at;
  });
  const title=el('h3',meta.label+' · '+monitorNumber(item.value)+' '+meta.unit);
  const provenance=el('p',row.date+' · '+human(item.update)+' · observation '+item.observation_date+
    ' · available '+item.available_at+' · session cutoff '+row.as_of);
  machineReadout.append(title,provenance);
  if(earlier){
    const past=earlier.series[key],change=item.value-past.value;
    const units=meta.unit==='%'?' percentage points':' index points';
    machineReadout.append(el('p',(change>0?'+':'')+monitorNumber(change)+units+
      ' versus the previous distinct release visible this quarter ('+past.available_at+').'));
  }else machineReadout.append(el('p','No earlier distinct release in this quarter.'));
  machineReadout.append(el('p','Same session · SPY '+monitorPercent(row.spy_return)+' · 10-year less 3-month yield '+
    (Number.isFinite(row.yield_curve)?monitorNumber(row.yield_curve)+' pp':'unavailable')+
    ' · descriptive regime '+(row.macro_valid?human(row.regime):'unavailable')+'. Co-occurrence does not establish cause.'));
}
function updateVintage(){
  const previous=machineSession.value,key=machineSeries.value;
  machineSeries.replaceChildren();
  for(const [id,meta] of Object.entries(macroMonitorData.series))machineSeries.add(new Option(meta.label,id));
  if(Object.hasOwn(macroMonitorData.series,key))machineSeries.value=key;
  const dates=selectedMacroRows().filter(row=>{
    const item=row.series[machineSeries.value];
    return machineFilter.value==='all'||(item?.update==='NEW_OR_REVISED'&&item.status==='AVAILABLE'&&
      Date.parse(item.available_at)<=Date.parse(row.as_of)&&item.observation_date<=row.date);
  });
  machineSession.replaceChildren();
  for(const row of dates)machineSession.add(new Option(row.date,row.date));
  machineSession.disabled=!dates.length;
  if(dates.length)machineSession.value=dates.some(row=>row.date===previous)?previous:dates.at(-1).date;
  machineNotice.textContent=$('macro-monitor-quarter').value+' · '+dates.length+' matching sessions · '+(macroMonitorData.stale?'stale snapshot':'historical observations');
  timeMachine.dataset.revision=macroMonitorData.monitor_id;
  renderVintage();
}
machineSeries.onchange=machineFilter.onchange=updateVintage;
machineSession.onchange=renderVintage;
function renderMacroMonitorTables(){if(!macroMonitorData)return;renderSharedMacroAlpha(macroMonitorData.macro_alpha);const data=macroMonitorData,rows=selectedMacroRows(),last=rows.at(-1),quarter=data.quarters.find(q=>q.quarter===$('macro-monitor-quarter').value);updateVintage();if(!last||!quarter)return;
  text('macro-monitor-status',`${data.stale?'STALE · ':''}Market session ${data.market_session} · captured ${data.captured_at} · selected ${quarter.quarter}${data.update_error?' · Daily update failed; verified snapshot retained':''}`);
  text('macro-monitor-quality',last.macro_valid?`Selected session ${last.date}: combined descriptive macro state ${human(last.regime)}. This is an observation, not a calibrated forecast.`:`Selected session ${last.date}: combined macro signal unavailable — ${last.reason||'required inputs missing'}. Available raw indicators remain visible; no replacement signal is invented.`);
  const cards=$('macro-monitor-cards');cards.replaceChildren();for(const [key,info] of Object.entries(data.series)){const item=last.series[key],card=el('article',undefined,'indicator-card');card.append(el('span',info.label,'small muted'),el('strong',`${monitorNumber(item.value)} ${info.unit}`),el('p',`Observation ${item.observation_date||'unavailable'} · available ${item.available_at||'unavailable'}`,'small muted'),el('small',`${human(item.update)} · ${item.status} · selected session ${last.date}`));cards.append(card);}
  const summary=$('macro-monitor-summary');summary.replaceChildren();for(const [label,value] of [['Observed / expected sessions',`${quarter.observed_sessions} / ${quarter.expected_sessions}`],['Combined macro coverage',monitorPercent(quarter.macro_coverage)],['Observed SPY quarter return',monitorPercent(quarter.spy_compounded_return)],['Missing sessions',String(quarter.missing_sessions.length)]]){const card=el('div',undefined,'reference-metric');card.append(el('span',label),el('strong',value));summary.append(card);}
  const daily=$('macro-monitor-daily');daily.replaceChildren();for(const row of [...rows].reverse()){const tr=el('tr');tr.dataset.session=row.date;const changes=Object.entries(row.series).filter(([,v])=>v.update==='NEW_OR_REVISED').map(([key])=>key);const values=[row.date,monitorPercent(row.spy_return),...['UNRATE','CPIAUCSL','INDPRO','DGS10','DGS3MO'].map(key=>monitorNumber(row.series[key].value)),monitorNumber(row.yield_curve),row.macro_valid?human(row.regime):'Unavailable',changes.join(', ')||'No new release'];values.forEach((value,index)=>{const td=el('td',value);if(index>=2&&index<=6){const item=row.series[['UNRATE','CPIAUCSL','INDPRO','DGS10','DGS3MO'][index-2]];td.append(el('small',`${item.observation_date||'No observation'} · ${human(item.update)}`,'holding-name'));td.title=`Available ${item.available_at||'unavailable'}; ${item.status}`;}if(index===8){td.title=row.reason||'Descriptive state, not a calibrated forecast';if(!row.macro_valid)td.append(el('small',row.reason||'Required macro inputs unavailable','holding-name'));}tr.append(td);});daily.append(tr);}
  const quarterly=$('macro-monitor-quarterly');quarterly.replaceChildren();for(const q of data.quarters){const tr=el('tr'),cell=el('td'),button=el('button',q.quarter,'text-button');button.setAttribute('aria-pressed',String(q.quarter===quarter.quarter));button.addEventListener('click',()=>{$('macro-monitor-quarter').value=q.quarter;renderMacroMonitorTables();});cell.append(button);tr.append(cell);for(const value of [`${q.observed_sessions} / ${q.expected_sessions}`,`${q.valid_macro_sessions} / ${q.expected_sessions}`,monitorPercent(q.spy_compounded_return),monitorNumber(q.daily_context_means.UNRATE),monitorNumber(q.daily_context_means.CPIAUCSL),monitorNumber(q.daily_context_means.INDPRO),monitorNumber(q.mean_yield_curve),human(q.period_status)+(q.complete?'':' · incomplete')])tr.append(el('td',value));quarterly.append(tr);}
  text('macro-monitor-method',data.method);text('macro-monitor-id',`Monitor ${data.monitor_id} · capture SHA-256 ${data.provenance.capture_sha256}`);
  if(!macroMonitorPanel.hidden)renderPortfolioIdentity('macro');
}
async function renderMacroMonitor(force=false){if(macroMonitorLoading)return;if(macroMonitorData&&!force&&Date.now()-macroMonitorFetched<60000){renderMacroMonitorTables();return;}macroMonitorLoading=true;try{const response=await fetch('/api/macro-monitor',{signal:AbortSignal.timeout(30000)});if(!response.ok)throw Error();const updated=await response.json(),selected=$('macro-monitor-quarter').value;macroMonitorData=updated;macroMonitorFetched=Date.now();$('macro-monitor-quarter').replaceChildren();for(const q of updated.quarters){const option=el('option',q.quarter);option.value=q.quarter;$('macro-monitor-quarter').append(option);}if(updated.quarters.some(q=>q.quarter===selected))$('macro-monitor-quarter').value=selected;renderMacroMonitorTables();}catch(_){text('macro-monitor-status','Daily monitoring evidence unavailable. Last verified rows, if loaded, are retained; archived quarterly scenarios are not current observations.');}finally{macroMonitorLoading=false;}}
$('macro-monitor-quarter').addEventListener('change',renderMacroMonitorTables);$('macro-monitor-refresh').addEventListener('click',()=>renderMacroMonitor(true));
$('macro-monitor-csv').addEventListener('click',()=>{const rows=[['Session','As known at','Quarter','SPY return',...Object.keys(macroMonitorData?.series||{}),'10y minus 3m percentage points','Macro valid','Regime'],...selectedMacroRows().map(row=>[row.date,row.as_of,row.quarter,row.spy_return,...Object.keys(macroMonitorData.series).map(k=>row.series[k].value),row.yield_curve,row.macro_valid,row.regime])];download('daily-macro-monitor.csv',rows.map(row=>row.map(value=>typeof value==='number'?String(value):csvCell(value??'')).join(',')).join('\n'),'text/csv');});
$('macro-monitor-json').addEventListener('click',()=>{if(macroMonitorData)download('macro-monitor-evidence.json',JSON.stringify(macroMonitorData,null,2),'application/json');});
setInterval(()=>{if(!document.hidden&&!macroMonitorPanel.hidden)renderMacroMonitor(true);},60000);document.addEventListener('visibilitychange',()=>{if(!document.hidden&&!macroMonitorPanel.hidden)renderMacroMonitor(true);});

const macroAlphaBanner=el('button','Macro alpha · loading monitor','button quiet research-alpha-banner');macroAlphaBanner.id='macro-alpha-global';macroAlphaBanner.addEventListener('click',()=>{view('macro');renderMacroMonitor();});document.querySelector('.topbar').after(macroAlphaBanner);
function renderSharedMacroAlpha(data){
 const f=data?.forecast,m=data?.monitoring;
 if(!f){macroAlphaBanner.textContent='Macro alpha · monitor unavailable';text('macro-alpha-status','Research monitoring enabled; verified signal unavailable.');return;}
 macroAlphaBanner.textContent=`Macro alpha · ${data.stale?'stale snapshot':f.status==='MONITORING_PARTIAL_INPUTS'?'testing · partial inputs':'testing · '+human(f.status)} · ${f.market_session}`;
 text('macro-alpha-status',`${human(f.status)} · market session ${f.market_session} · research monitoring enabled`);
 text('macro-alpha-basis',`Shared across portfolios, benchmarks and strategies. ${f.prediction.settings.horizon_sessions}-session regime forecast; no allocation override. ${f.strict_full_input_available?'Full-input incumbent inputs available.':'Full-input incumbent remains gated: '+(f.strict_input_reason||'missing required inputs')}`);
 const rows=$('macro-alpha-probabilities');rows.replaceChildren();f.regimes.forEach((name,i)=>{const tr=el('tr');[human(name),monitorPercent(f.prediction.probabilities?.[i]),monitorPercent(f.prediction.baseline[i])].forEach(v=>tr.append(el('td',v)));rows.append(tr);});
 const inputs=$('macro-alpha-inputs');inputs.replaceChildren();for(const name of ['ip_growth','unemployment_change','inflation_change','yield_curve']){const tr=el('tr');[human(name),monitorNumber(f.components[name]),f.missing_components[name]||'Available as of '+f.as_of].forEach(v=>tr.append(el('td',v)));inputs.append(tr);}
 text('macro-alpha-outcomes',m?`${m.observed_forecasts} genuine issued forecasts · ${m.pending} pending · ${m.matured} scored · ${m.matured_unscorable||0} matured without valid outcome inputs. ${m.matured?'Outcome scores are in the exported evidence.':'Awaiting matured outcomes; no predictive alpha claim.'}`:'Prospective receipt unavailable; this snapshot does not count as an issued observation.');
 text('macro-alpha-training',`${f.prediction.training_examples} training examples · latest matured training label ${f.prediction.last_training_label_date||'unavailable'} · ${f.prediction.feature_names.join(', ')} · 25% model / 75% frequency shrinkage · protocol ${f.protocol_id.slice(0,12)}`);
}
renderSharedMacroAlpha(data.macro_alpha);

researchBookmarks(timeMachine,'macro',()=>macroMonitorData?.monitor_id,()=>{
  const values=[$('macro-monitor-quarter').value,machineSeries.value,machineFilter.value,machineSession.value];
  return machineSession.value?{values,label:values.join(' · ')}:null;
},values=>{
  const [quarter,key,filter,date]=values;
  const row=macroMonitorData.rows.find(r=>r.date===date&&r.quarter===quarter);
  if(values.length!==4||!row||!Object.hasOwn(macroMonitorData.series,key)||
    !macroMonitorData.quarters.some(q=>q.quarter===quarter)||!['all','release'].includes(filter))return false;
  const item=row.series[key];
  if(filter==='release'&&!(item?.update==='NEW_OR_REVISED'&&item.status==='AVAILABLE'&&
    Date.parse(item.available_at)<=Date.parse(row.as_of)&&item.observation_date<=row.date))return false;
  $('macro-monitor-quarter').value=quarter;
  machineSeries.value=key;machineFilter.value=filter;
  renderMacroMonitorTables();machineSession.value=date;renderVintage();return true;
});
