"use strict";
// Same-origin, read-only adapters. No fixture fallback. Fractional returns are
// converted once to chart percentage points. Preserve missing observations.
/** @typedef {[string,number,number,string,number|null]} Holding */
/** @typedef {[string,number,number,number,number]} Strategy */
/** @typedef {[string,number,number,string]} Regime */
const finite=Number.isFinite;
const percentPoints=n=>finite(n)?100*n:null;
const validDate=d=>typeof d==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&finite(Date.parse(d))&&new Date(d).toISOString().slice(0,10)===d;
const human=s=>String(s).replaceAll("_"," ").replace(/^./,x=>x.toUpperCase());
const clean=s=>String(s??"").replace(/[<>&"']/g,"").slice(0,120);
const validHash=s=>typeof s==="string"&&/^[a-f0-9]{64}$/.test(s);
const unitSum=a=>a.length>0&&a.every(finite)&&Math.abs(a.reduce((s,n)=>s+n,0)-1)<1e-7;
/** @returns {Holding[]} */
function allocationRows(p){
  const a=p?.allocations;
  if(!Array.isArray(a)||!a.every(r=>typeof r?.symbol==="string")||new Set(a.map(r=>r.symbol)).size!==a.length||
    !a.every(r=>/^[A-Z0-9._-]{1,32}$/.test(r.symbol)&&r.weight>=0)||
    !unitSum(a.map(r=>r.weight)))return [];
  const risk=finite(p.estimated_volatility)&&p.estimated_volatility>0&&unitSum(a.map(r=>r.risk_share));
  return a.map(r=>[r.symbol==="USD_CASH"?"USD cash":r.symbol,100*r.weight,
    risk?100*r.risk_share:null,clean(human(r.bucket)),percentPoints(r.momentum_26w)]);
}
/** @returns {Regime[]} */
function forecastRows(f){
  const p=f?.prediction;
  const keys=["inflationary_growth","disinflationary_growth","deflationary_slowdown","stagflation"];
  if(!p||f.synthetic_fixture||f.portfolio_activation_enabled!==false||f.execution_enabled!==false||
    !validDate(f.market_session)||!Array.isArray(f.regimes)||f.regimes.length!==4||!keys.every(k=>f.regimes.includes(k))||
    ![p.probabilities,p.baseline].every(a=>Array.isArray(a)&&a.length===4&&unitSum(a)&&a.every(n=>n>=0)))return [];
  return keys.map((k,i)=>{
    const j=f.regimes.indexOf(k);
    return [human(k),100*p.probabilities[j],100*p.baseline[j],["#d9b474","#4dc9bd","#77a9db","#e48288"][i]];
  });
}
/** @returns {Strategy[]} */
function strategyRows(t){
  if(t?.artifact_integrity_verified!==true||!t.evaluation||!Array.isArray(t.strategies))return [];
  const dates=t.strategies[0]?.history?.map(p=>p[0])||[];
  if(!dates.length||dates.length!==t.evaluation.sessions||dates[0]!==t.evaluation.start||
    dates.at(-1)!==t.evaluation.end||!dates.every((d,i)=>validDate(d)&&(!i||d>dates[i-1])))return [];
  return [...t.strategies,...(t.benchmarks||[])].filter(r=>r.history?.length===dates.length&&
    r.history.every((pt,i)=>pt[0]===dates[i])&&["cagr","volatility","max_drawdown","total_return"].every(k=>finite(r.metrics?.[k])))
    .map(r=>[clean(human(r.name)),...["cagr","volatility","max_drawdown","total_return"].map(k=>percentPoints(r.metrics[k]))]);
}
function matched(p){
  const rows=p?.mandate_benchmarks?.rows;
  if(!rows||rows[0]?.label!=="Candidate"||rows[1]?.label!=="USD cash proxy"||!rows[2]||
     !rows[0].result?.weeks||!rows.slice(0,3).every(r=>r.status==="HISTORICAL_DIAGNOSTIC"&&
       r.result?.weeks===rows[0].result.weeks&&finite(r.result.total_return)))return null;
  return rows;
}
async function readResearch(key){
  try{
    const response=await fetch("/api/"+key,{credentials:"same-origin",cache:"no-store",redirect:"error",signal:AbortSignal.timeout(30000)});
    if(response.status===401){location.replace("/login#sovereign");return null;}
    return response.ok?await response.json():null;
  }catch{return null;}
}
async function sources(){
  const [weekly,monitor]=await Promise.all([readResearch("weekly"),readResearch("macro-monitor")]);
  const dashboard=await readResearch("dashboard");
  const alpha=monitor?.macro_alpha||await readResearch("macro-alpha");
  const w=weekly?.execution_enabled===false&&weekly.promotion_enabled===false&&validHash(weekly.research_id)&&
    validDate(weekly.market_session)&&weekly.candidates?.aggregate?weekly:null;
  const t=dashboard?.training?.artifact_integrity_verified?dashboard.training:null;
  const f=alpha?.forecast;
  const session=monitor?.market_session||t?.market_session||f?.market_session;
  const forecast=f?.market_session===session&&forecastRows(f).length?f:null;
  return {w,t,forecast,monitor,session,alpha,dashboardSnapshot:dashboard};
}
