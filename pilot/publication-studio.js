/* Ephemeral editorial state. Only the authenticated service stores editions. */
function publicationStudio(){
  queueMicrotask(studio.mount);
  return card(12,'<div id="publication-studio"><h2>Publication Studio</h2>Reading private catalogue…</div>');
}
const studio=(()=>{
  let catalogue,config,proof,url,busy=false,message='',archive=false,selected='',other='',loading=false;
  const root=()=>document.getElementById('publication-studio');
  const btn=(id,label,disabled=false)=>'<button type="button" class="btn" data-pub="'+esc(id)+'" '+(disabled?'disabled':'')+'>'+esc(label)+'</button>';
  const choices=(key,label,options,value)=>'<label>'+esc(label)+'<select data-config="'+key+'">'+options.map(([k,v])=>'<option value="'+esc(k)+'" '+(value===k?'selected':'')+'>'+esc(v)+'</option>').join('')+'</select></label>';
  const field=(k,label,len)=>'<label>'+label+'<input maxlength="'+len+'" data-config="'+k+'" value="'+esc(config[k])+'"></label>';
  function reset(){
    if(url)URL.revokeObjectURL(url);
    proof=url=null;
  }
  function defaults(kind,edition,appearance,portfolio){
    const row=catalogue.registry[kind];
    config={kind,edition,appearance,portfolio,title:row.title,subtitle:'Investment research and decision evidence',version:'1',sections:[...row.required,...(edition==='Executive'?[]:row.optional)]};
    reset();
  }
  async function mount(){
    if(!root()||loading)return;
    if(!catalogue){
      loading=true;
      catalogue=await readResearch('publications');
      loading=false;
      if(catalogue&&!config)defaults('weekly','Professional',catalogue.looks[0],'aggregate');
    }
    draw();
  }
  function archiveView(){
    const items=catalogue.archive,entry=items.find(a=>a.id===selected);
    const opts=items.map(a=>[a.id,a.created.slice(0,16)+' · '+a.type+' · '+a.config.title+' v'+a.config.version+' · '+a.config.kind+' · '+a.config.edition+' · '+a.config.portfolio+' · '+a.validation]);
    return '<h3>Private archive</h3><label>Filter by title, date, edition, portfolio, type or status<input id="pub-search" type="search"></label>'+choices('archive','Edition or template',[['','Choose a record'],...opts],selected)+
      (entry?btn('load','Use settings')+(entry.type==='pdf'?btn('download','Download PDF')+btn('csv','Summary CSV')+btn('regenerate','Verify regeneration')+
      choices('other','Compare with',[['','Select a PDF'],...opts.filter(([id])=>items.some(a=>a.id===id&&id!==selected&&a.type==='pdf'))],other)+btn('compare','Compare versions',!other):''):'')+
      note(items.length+' saved · '+catalogue.errors+' unreadable. Regeneration requires the recorded renderer and identical bytes.');
  }
  function draw(){
    const host=root();if(!host)return;
    if(!catalogue){host.innerHTML=btn('retry','Retry catalogue');return;}
    const c=config,r=catalogue.registry[c.kind],sel=(k,label,options)=>choices(k,label,options.map(v=>[v,v]),c[k]);
    const sections=[...c.sections,...r.optional.filter(v=>!c.sections.includes(v))].map((v,i)=>{
      const fixed=r.required.includes(v),on=c.sections.includes(v),name=catalogue.names[v];
      return '<div class="pub-section"><label><input type="checkbox" data-section="'+v+'" '+(fixed?'disabled ':'')+(on?'checked':'')+'> '+esc(name)+(fixed?' *':'')+'</label>'+
        (on?btn('up:'+i,'↑',!i)+btn('down:'+i,'↓',i===c.sections.length-1):'')+'</div>';
    }).join('');
    const preview=url?'<div class="pub-actions">'+btn('less','− Zoom')+btn('more','+ Zoom')+btn('fit','Fit page')+'<span id="pub-count">1 / '+proof.images.length+'</span></div>'+
      '<div class="pub-sheet"><img alt="Preliminary page 1" src="data:image/svg+xml;base64,'+proof.images[0]+'"></div><div class="pub-strip">'+proof.images.map((image,i)=>'<button data-pub="page:'+i+'" aria-label="Page '+(i+1)+'"><img alt="" src="data:image/svg+xml;base64,'+image+'">'+(i+1)+'</button>').join('')+'</div><a target="_blank" rel="noopener" href="'+url+'">Open original PDF for print or download</a>'+note('Vector layout preview. Browser fonts may differ from the embedded PDF fonts.'):'<div class="pub-empty">Choose the edition and select Preview to inspect the publication.</div>';
    const inspector=proof?'<h3>'+ (proof.pages.length+3)+' pages · reconciled</h3>'+note('Weekly '+proof.weekly+' · Daily '+proof.daily+' · '+esc(proof.model))+
      proof.warnings.map(x=>note(esc(x))).join('')+note('Snapshot '+esc(proof.snapshot.slice(0,16)))+
      (url?choices('jump','Jump to page',[[1,'1 · Cover'],[2,'2 · Contents'],...proof.pages.map(([k],i)=>[i+3,(i+3)+' · '+catalogue.names[k]]),[proof.pages.length+3,'Closing']],1):''):note('Awaiting validation. No verified issuer, factor or personal funding charts.');
    host.innerHTML='<div class="eyebrow">SOVEREIGN PUBLICATIONS · '+esc(catalogue.version)+'</div><h2>Publication Studio</h2>'+
      '<div role="status" aria-live="polite">'+esc(message||'Private research · Preliminary edition')+'</div><fieldset '+(busy?'disabled':'')+'><div class="pub-grid"><div>'+
      choices('kind','Publication',Object.entries(catalogue.registry).map(([k,v])=>[k,v.title]),c.kind)+
      field('title','Title',96)+field('subtitle','Subtitle',86)+sel('portfolio','Portfolio',catalogue.portfolios)+sel('edition','Edition and appendix',catalogue.editions)+sel('appearance','Appearance',catalogue.looks)+field('version','Version',12)+
      note('Locked to sealed dates, matched USD cash proxy, global universe, frozen daily strategies and weekly candidate. Private REGIME PDF only.')+
      '</div><div><div class="pub-actions">'+btn('preview','Preview')+btn('validate','Validate')+btn('generate','Generate PDF',!url||!catalogue.write)+btn('template','Save template',!catalogue.write)+btn('archive',archive?'Close archive':'Open archive')+'</div>'+
      (!catalogue.write?note('Viewer access. Only editors may save templates or editions.'):'')+(archive?archiveView():'')+preview+
      '</div><div><h3>Structure</h3>'+note('Briefing and evidence always included. * Required. Technical editions include methods and conventions.')+sections+'<h3>Evidence inspector</h3><div id="pub-inspector">'+inspector+'</div>'+'</div></div></fieldset>';
    host.querySelectorAll('.pub-section button').forEach(b=>b.setAttribute('aria-label',(b.textContent==='↑'?'Move up ':'Move down ')+b.parentNode.querySelector('label').textContent));
  }
  async function action(id){
    if(busy)return;
    if(id.startsWith('page:')){
      const i=Number(id.split(':')[1]),img=root().querySelector('.pub-sheet img');
      img.src='data:image/svg+xml;base64,'+proof.images[i];
      img.alt='Preliminary page '+(i+1);
      img.parentElement.scrollTo(0,0);
      root().querySelector('#pub-count').textContent=(i+1)+' / '+proof.images.length;
      root().querySelector('[data-config=jump]').value=String(i+1);
      return;
    }
    if(['less','more','fit'].includes(id)){
      const img=root().querySelector('.pub-sheet img');
      img.style.width=(id==='fit'?100:Math.max(50,Math.min(300,(parseInt(img.style.width)||100)+(id==='more'?25:-25))))+'%';return;
    }
    if(id==='retry'){mount();return;}
    if(id==='archive'){archive=!archive;draw();return;}
    if(id.includes(':')){
      const [dir,index]=id.split(':'),i=Number(index),j=i+(dir==='up'?-1:1);
      const s=config.sections;[s[i],s[j]]=[s[j],s[i]];reset();message='Order updated. Preview again.';draw();return;
    }
    const a=catalogue.archive.find(x=>x.id===selected);
    if(id==='csv'){
      const rows=['snapshot,weekly_session,metric,value,unit',...Object.entries(a.summary).map(([k,v])=>[a.snapshot,a.weekly,k,v,k==='weeks'?'weeks':'decimal'].join(','))];
      const link=document.createElement('a');link.href=URL.createObjectURL(new Blob([rows.join('\n')],{type:'text/csv'}));link.download='REGIME-'+a.publication.slice(0,12)+'.csv';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),30000);return;
    }
    if(id==='load'){reset();config=structuredClone(a.config);message='Saved settings loaded. Preview uses the latest evidence.';draw();return;}
    if(id==='compare'){
      const b=catalogue.archive.find(x=>x.id===other);
      message=['kind','portfolio'].every(k=>a.config[k]===b.config[k])&&a.version===b.version&&a.summary.weeks===b.summary.weeks?
        (a.weekly===b.weekly?'Matched weekly returns ':'Different end dates. Rolling windows may overlap. ')+a.weekly+' '+pp(a.summary.net)+' versus '+b.weekly+' '+pp(b.summary.net)+' · drawdowns '+pp(a.summary.drawdown)+' versus '+pp(b.summary.drawdown)+' · '+(a.snapshot===b.snapshot?'same evidence':'different snapshots'):'Incompatible portfolios, templates or windows.';
      draw();return;
    }
    busy=true;message='Checking source integrity and rendering…';draw();
    try{
      const account=await readResearch('session');
      if(!account?.csrf)throw Error('Sign in again.');
      const payload=['download','regenerate'].includes(id)?{id:selected}:{config};
      if(id==='generate')payload.expected=proof.publication;
      const response=await fetch('/api/publications',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':account.csrf},body:JSON.stringify({action:id,...payload}),redirect:'error',signal:AbortSignal.timeout(60000)});
      const m=await response.json();if(!response.ok)throw Error(m.error||'Unable to verify evidence.');
      const blob=()=>URL.createObjectURL(new Blob([Uint8Array.from(atob(m.pdf),c=>c.charCodeAt(0))],{type:'application/pdf'}));
      if(id==='download'||id==='regenerate'){
        const link=document.createElement('a');link.href=blob();link.download='REGIME-'+m.config.kind+'-'+m.publication.slice(0,12)+'.pdf';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),30000);
        message=id==='regenerate'?'Regenerated PDF matches the archived digest.':'Verified archive download.';
      }else if(m.id){
        selected=m.id;other='';archive=true;catalogue=await readResearch('publications');
        message='Saved privately. '+(id==='generate'?'Select Download PDF.':'Template available in your archive.');
      }else{
        reset();proof=m;if(m.pdf)url=blob();
        message=url?'Preliminary PDF · verify warnings before saving.':'Validation passed. Review limitations and preview before saving.';
      }
    }catch(error){reset();message=error.message;}
    finally{busy=false;draw();}
  }
  document.addEventListener('click',e=>{const b=e.target.closest('#publication-studio [data-pub]');if(b)action(b.dataset.pub);});
  document.addEventListener('input',e=>{
    if(e.target.id!=='pub-search')return;
    const words=e.target.value.toLowerCase().trim().split(/\s+/);
    root().querySelectorAll('[data-config=archive] option').forEach(o=>o.hidden=!!o.value&&!words.every(w=>o.textContent.toLowerCase().includes(w)));
  });
  document.addEventListener('change',e=>{
    if(!root()?.contains(e.target)||busy)return;
    const {config:key,section}=e.target.dataset,v=e.target.value;
    if(key==='jump'){action('page:'+(Number(v)-1));return;}
    if(key==='archive'||key==='other'){if(key==='archive'){selected=v;other='';}else other=v;draw();return;}
    if(e.target.tagName==='INPUT'&&key){
      config[key]=v;reset();message='Settings changed. Preview again.';
      root().querySelector('[role=status]').textContent=message;
      root().querySelector('[data-pub=generate]').disabled=true;
      root().querySelector('#pub-inspector').textContent='Awaiting validation.';
      root().querySelectorAll('.pub-sheet,.pub-strip,.pub-grid a,[data-config=jump],#pub-count,[data-pub=less],[data-pub=more],[data-pub=fit]').forEach(x=>x.remove());return;
    }
    if(section){config.sections=e.target.checked?[...config.sections,section]:config.sections.filter(x=>x!==section);}
    else if(key==='kind')defaults(v,config.edition,config.appearance,config.portfolio);
    else if(key==='edition'){
      const r=catalogue.registry[config.kind];
      if(v==='Executive')config.sections=[...r.required];
      else if(config.edition==='Executive')config.sections=[...r.required,...r.optional];
      config.edition=v;
    }else if(key)config[key]=v;else return;
    reset();message='Settings changed. Preview again.';draw();
  });
  return {mount};
})();
