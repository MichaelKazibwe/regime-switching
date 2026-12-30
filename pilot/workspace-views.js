// Group related research without changing sealed numerical inputs or identities.
const workspaceAliases={scenarios:'overview',training:'engines',assumptions:'risk'};
const workspaceGroups=[
 {id:'home',label:'Home',icon:'◫',views:['decision-home']},
 {id:'portfolios',label:'Portfolios',icon:'◈',views:['weekly','dynamic','growth']},
 {id:'analysis',label:'Analysis',icon:'◎',views:['proposal-analysis','benchmark','macro']},
 {id:'intelligence',label:'Intelligence',icon:'↗',views:['news']},
 {id:'research',label:'Research library',icon:'◇',views:['overview','portfolio','engines','performance','risk','observations']}
];
const workspaceLabels={'decision-home':'Home','proposal-analysis':'Proposal analysis',weekly:'Weekly portfolios',overview:'Archived plan & scenarios',portfolio:'Archived plan holdings',dynamic:'Dynamic strategy',growth:'Growth & Resilience',engines:'Strategies & models',benchmark:'Cycle lab',macro:'Macro outlook',performance:'Historical analysis',news:'Market intelligence',risk:'Risk & evidence',observations:'Operations & observations'};

function renderMarketRibbon(anchor, market, selectSymbol) {
  const ribbon = document.createElement('section');
  ribbon.className = 'market-ribbon';
  ribbon.setAttribute('aria-label', 'Latest observed market closes');
  for (const symbol of ['SPY', 'QQQ', 'TLT', 'GLD']) {
    const instrument = market?.instruments?.[symbol];
    if (!instrument?.history?.length) continue;
    const points = instrument.history.slice(-28);
    const previous = points.at(-2);
    const change = previous ? points.at(-1)[1] / previous[1] - 1 : null;
    const button = document.createElement('button');
    button.className = 'market-tile';
    button.dataset.market = symbol;
    for (const [tag, value, className] of [
      ['span', symbol, 'market-symbol'],
      ['strong', '$' + instrument.close.toFixed(2), ''],
      ['span', change === null ? 'Unavailable' : new Intl.NumberFormat(undefined, {
        style: 'percent', maximumFractionDigits: 2, signDisplay: 'exceptZero',
      }).format(change), change < 0 ? 'market-negative' : 'market-positive'],
    ]) {
      const field = document.createElement(tag);
      field.className = className;
      field.textContent = value;
      button.append(field);
    }
    const ns = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', '0 0 130 34');
    svg.setAttribute('aria-hidden', 'true');
    const values = points.map(point => point[1]);
    const low = Math.min(...values);
    const span = Math.max(...values) - low || 1;
    const path = document.createElementNS(ns, 'path');
    path.setAttribute('d', values.map((value, index) =>
      `${index ? 'L' : 'M'}${index / Math.max(1, values.length - 1) * 128 + 1},${31 - (value - low) / span * 28}`).join(' '));
    svg.append(path);
    button.append(svg);
    button.title = `Adjusted close ${market.session}. Observed change ${previous?.[0] || ''} to ${points.at(-1)[0]}.`;
    button.addEventListener('click', () => selectSymbol(symbol));
    ribbon.append(button);
  }
  const caption = document.createElement('p');
  caption.className = 'market-ribbon-caption';
  if (ribbon.childElementCount) {
    caption.textContent = `Adjusted closes · ${market.session} · changes between the last two included observations · not live quotes`;
  } else {
    ribbon.hidden = caption.hidden = true;
  }
  anchor.after(ribbon, caption);
  return caption;
}

// Browser-local, non-account research filters only. Revalidate every restore
// against the current authenticated data. Never retain portfolio amounts or tokens.
function researchBookmarks(container,kind,revision,snapshot,restore){
  const key='regime.research.v1.'+kind;
  const make=(tag,label)=>{const n=document.createElement(tag);if(label)n.textContent=label;return n;};
  const box=make('details'),options=make('select'),field=make('label','Saved investigations');
  box.className='research-bookmarks';
  field.append(options);
  const status=make('p');status.setAttribute('role','status');
  const save=make('button','Save investigation'),resume=make('button','Restore'),remove=make('button','Remove');
  for(const button of [save,resume,remove]){button.type='button';button.className='button quiet';}
  const actions=make('div');actions.className='range-tools';actions.append(field,save,resume,remove);
  box.append(make('summary','Research bookmarks'),make('p','Only public research filters are stored on this browser. Anyone using this profile can see them. Up to eight per tool.'),actions,status);
  container.append(box);
  let entries=[];
  function render(){
    options.replaceChildren();
    entries.forEach((item,index)=>options.add(new Option(item.label,String(index))));
    resume.disabled=remove.disabled=options.disabled=!entries.length;
    save.disabled=entries.length>=8;
  }
  function load(){
    try{
      const data=JSON.parse(localStorage.getItem(key)||'[]');
      if(!Array.isArray(data)||data.length>8||!data.every(item=>typeof item?.label==='string'&&
        item.label.length<=240&&typeof item.revision==='string'&&Array.isArray(item.values)))throw Error();
      entries=data;render();
    }catch{save.disabled=options.disabled=resume.disabled=remove.disabled=true;status.textContent='Saved filters unavailable in this browser.';}
  }
  function write(updated){
    try{localStorage.setItem(key,JSON.stringify(updated));entries=updated;render();return true;}
    catch{status.textContent='Browser storage unavailable. Nothing was saved.';return false;}
  }
  save.onclick=()=>{
    const item=snapshot(),id=revision();
    if(!item||!id){status.textContent='Verified evidence and a selected date are required.';return;}
    if(entries.some(old=>old.revision===id&&JSON.stringify(old.values)===JSON.stringify(item.values))){
      status.textContent='This investigation is already saved.';return;
    }
    if(write([{...item,revision:id},...entries]))status.textContent='Saved on this browser.';
  };
  resume.onclick=()=>{
    const entry=entries[options.selectedIndex];
    if(!entry||!revision()||entry.revision!==revision()||!restore(entry.values)){
      status.textContent='Evidence or choices changed. No filters restored.';return;
    }
    status.textContent='Restored against the matching evidence revision.';
  };
  remove.onclick=()=>{
    if(write(entries.filter((_,index)=>index!==options.selectedIndex)))status.textContent='Bookmark removed.';
  };
  load();
  window.addEventListener('storage',event=>{if(event.key===key||event.key===null)load();});
}
