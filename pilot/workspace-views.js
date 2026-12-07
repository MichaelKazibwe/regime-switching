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
