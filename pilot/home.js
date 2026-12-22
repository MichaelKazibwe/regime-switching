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
let research, loadingResearch, requestedView;

function updateWorkspaceNav(name) {
  const group = workspaceGroups.find(group => group.views.includes(name));
  if (!group) return;
  document.body.dataset.currentView = name;
  history.replaceState(null, '', '#' + name);
  homeJump.value = name;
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
      const response = await fetch('/api/dashboard', {signal: AbortSignal.timeout(20000)});
      if (!response.ok) throw Error('Research views unavailable');
      const payload = await response.json();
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
  icon.textContent = group.icon;
  icon.setAttribute('aria-hidden', 'true');
  button.append(icon, document.createTextNode(group.label));
  button.addEventListener('click', () => pilotView(group.views[0]));
  homeNavigation.append(button);
}
for (const [name, label] of Object.entries(workspaceLabels)) {
  homeJump.add(new Option(label, name));
  const button = document.createElement('button');
  button.className = 'nav';
  button.dataset.view = name;
  button.textContent = label;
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
document.getElementById('theme-toggle').addEventListener('click', event => {
  if (research) return;
  const dark = document.body.classList.toggle('night');
  event.target.setAttribute('aria-pressed', String(dark));
  event.target.textContent = dark ? 'Day mode' : 'Night mode';
});
document.body.dataset.homeShell = '';
const initialView = location.hash.slice(1);
showHomeView(homeViews.has(initialView) ? initialView : 'decision-home');
if (Object.hasOwn(workspaceLabels, initialView) || Object.hasOwn(workspaceAliases, initialView)) {
  if (!homeViews.has(initialView)) {
    history.replaceState(null, '', '#' + initialView);
    pilotView(initialView, false);
  }
}
