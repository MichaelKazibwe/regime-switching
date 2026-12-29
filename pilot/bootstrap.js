(async()=>{try{
function preference(key, fallback) {
  try { return localStorage.getItem('regime.' + key) || fallback; } catch { return fallback; }
}
function remember(key, value) {
  try { localStorage.setItem('regime.' + key, value); } catch { /* Session-only when storage is disabled. */ }
}
function setMode(night) {
  document.body.classList.toggle('night', night);
  const control = document.getElementById('theme-toggle');
  control.setAttribute('aria-pressed',String(night));
  control.textContent = night ? 'Day mode' : 'Night mode';
}
setMode(preference('theme','dark') !== 'light');

const pilotSessionResponse=await fetch('/api/session');if(!pilotSessionResponse.ok){location.assign('/login');return;}
window.addEventListener('pageshow',event=>{if(event.persisted)location.reload();});
const pilotSession=await pilotSessionResponse.json();if(pilotSession.must_change){location.assign('/password');return;}
const pilotNativeFetch=window.fetch.bind(window);window.fetch=async(input,options={})=>{const url=new URL(typeof input==='string'?input:input.url,location.href),updated={...options};if(url.origin===location.origin&&url.pathname.startsWith('/api/')){updated.headers=new Headers(options.headers||{});if((options.method||'GET').toUpperCase()!=='GET')updated.headers.set('X-CSRF-Token',pilotSession.csrf);}const response=await pilotNativeFetch(input,updated);if(response.status===401)location.assign('/login');return response;};
const pilotMeta=document.createElement('meta');pilotMeta.name='strategy-api-token';pilotMeta.content='cookie-session';document.head.append(pilotMeta);document.getElementById('pilot-account').textContent=pilotSession.username+' · '+pilotSession.role;document.getElementById('pilot-logout').addEventListener('click',async()=>{await fetch('/api/logout',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});location.assign('/login');});
const openedUiRevision = document.querySelector('meta[name="pilot-ui-revision"]')?.content;
if (openedUiRevision) {
  let checkingUi = false;
  async function checkUiRevision() {
    if (checkingUi || document.hidden) return;
    checkingUi = true;
    try {
      const response = await fetch('/api/ui-revision', {signal:AbortSignal.timeout(2500),cache:'no-store'});
      if (!response.ok) return;
      const {revision} = await response.json();
      if (/^[a-f0-9]{64}$/.test(revision) && revision !== openedUiRevision) location.reload();
    } catch (_) {
      // The local preview may be restarting. Try again on the next poll.
    } finally { checkingUi = false; }
  }
  setInterval(checkUiRevision, 3000);
  document.addEventListener('visibilitychange',checkUiRevision);
}
