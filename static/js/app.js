const API_BASE = "";  // Same origin - Flask serves everything
const LEAGUES = [
  {key:"all",name:"Todos",live:true},{key:"nba",name:"NBA",live:true},{key:"nfl",name:"NFL",live:true},
  {key:"nhl",name:"NHL",live:true},{key:"laliga",name:"La Liga"},{key:"premier",name:"Premier League"},
  {key:"seriea",name:"Serie A"},{key:"ligamx",name:"Liga MX"},{key:"champions",name:"Champions"},
];

let activeLeague = "all";
let allData = {live:[],upcoming:[],picks:[],ticket:null};

// ESPN Logos
const ESPN = {nba:"https://a.espncdn.com/i/teamlogos/nba/500/",nfl:"https://a.espncdn.com/i/teamlogos/nfl/500/",nhl:"https://a.espncdn.com/i/teamlogos/nhl/500/"};
const LM = {
  nba:{PHI:"phi",MEM:"mem",MIA:"mia",ATL:"atl",CHI:"chi",NYK:"ny",HOU:"hou",TOR:"tor",PHX:"phx",LAC:"lac",CLE:"cle",IND:"ind",BOS:"bos",CHA:"cha",DAL:"dal",ORL:"orl",GSW:"gs",UTA:"utah",POR:"por",MIN:"min",DEN:"den",OKC:"okc",LAL:"lal",SAS:"sa",MIL:"mil",BKN:"bkn",DET:"det",WAS:"wsh",NOP:"no",SAC:"sac"},
  nfl:{LA:"lar",KC:"kc",DEN:"den",MIA:"mia",TEN:"ten",WAS:"wsh",TB:"tb",LAC:"lac",BUF:"buf",NE:"ne",MIN:"min",CAR:"car",SF:"sf",CHI:"chi",DET:"det",GB:"gb",SEA:"sea",DAL:"dal",PHI:"phi",NYG:"nyg",ARI:"ari",PIT:"pit",HOU:"hou",CLE:"cle",CIN:"cin",BAL:"bal",JAC:"jax",IND:"ind",ATL:"atl",NO:"no",NYJ:"nyj",LV:"lv"},
  nhl:{WSH:"wsh",VAN:"van",DET:"det",CGY:"cgy",NYI:"nyi",FLA:"fla",NJ:"njd",SJ:"sj",EDM:"edm",BUF:"buf",BOS:"bos",COL:"col",SEA:"sea",DAL:"dal",ANA:"ana",MIN:"min",LA:"la",CHI:"chi",STL:"stl",PIT:"pit",TOR:"tor",NYR:"nyr",CAR:"car",CBJ:"cbj",WPG:"wpg",NSH:"nsh",TB:"tbl",OTT:"ott",MTL:"mtl",PHI:"phi",VGK:"vgk"},
  laliga:{BAR:"83",RMA:"86",ATM:"1068",RSO:"89",ATH:"93",VIL:"102",SEV:"243",RBB:"244",RVC:"2922",OSA:"97",VCF:"94",GET:"9812",ESP:"88",DEP:"380",RCC:"85"},
  premier:{LFC:"364",ARS:"359",MCI:"382",CFC:"363",TOT:"367",NEW:"361",BRI:"331",BRE:"337",BOU:"349",EVE:"368",AVL:"362",NFO:"393",FUL:"370",MUN:"360",CRY:"384",IPS:"373",SUN:"366",LEE:"357"},
  seriea:{NAP:"114",INT:"110",JUV:"111",ACM:"103",LAZ:"105",ATA:"109",ROM:"104",FIO:"106",BFC:"107",TOR:"113"},
  champions:{ARS:"359",LFC:"364",RMA:"86",ATM:"1068",BAR:"83",MCI:"382",BAY:"132",PSG:"160",JUV:"111",INT:"110",ACM:"103",BVB:"138",BEN:"294",POR:"37",PSV:"148",FEY:"143",CEL:"2672",SPO:"179",LEV:"131",LIL:"79",MON:"174",BRE:"337",VIL:"102",BOD:"175",LEN:"1082",DIN:"355",SHA:"660",SLO:"269",STU:"130",GIR:"2920",CLU:"280",RED:"5704",SAL:"13100",YB:"427",AST:"362",BOL:"107"},
};

// Name-to-logo lookup for analysis cards (full team names)
const TEAM_LOGOS = {
  "Arsenal":"359","Real Madrid":"86","Atletico Madrid":"1068","Atlético Madrid":"1068","Barcelona":"83","Liverpool":"364",
  "Manchester City":"382","Bayern Munich":"132","Bayern München":"132","Paris Saint-Germain":"160","PSG":"160",
  "Juventus":"111","Inter Milan":"110","AC Milan":"103","Borussia Dortmund":"138","Benfica":"294","Porto":"37",
  "FC Porto":"37","PSV Eindhoven":"148","PSV":"148","Feyenoord":"143","Celtic":"2672","Sporting CP":"179",
  "Bayer Leverkusen":"131","Lille":"79","Monaco":"174","Brest":"337","Villarreal":"102","Bode/Glimt":"175",
  "RC Lens":"1082","Dinamo Zagreb":"355","Shakhtar Donetsk":"660","Slovan Bratislava":"269","Stuttgart":"130",
  "Girona":"2920","Club Brugge":"280","Red Bull Salzburg":"13100","Young Boys":"427","Aston Villa":"362","Bologna":"107",
  "Tottenham":"367","Chelsea":"363","Manchester United":"360","Newcastle":"361","Napoli":"114","Lazio":"105",
  "Roma":"104","Fiorentina":"106","Atalanta":"109","Sevilla":"243","Real Betis":"244","Real Sociedad":"89",
  "Athletic Bilbao":"93","Nottingham Forest":"393","Brighton":"331","Bournemouth":"349","Everton":"368",
  "Fulham":"370","Crystal Palace":"384","West Ham":"2818","Wolves":"3891"
};
function teamLogoUrl(name) {
  const id = TEAM_LOGOS[name];
  return id ? `https://a.espncdn.com/i/teamlogos/soccer/500/${id}.png` : null;
}

function logoUrl(sport, abbr) {
  if (sport==="nba"||sport==="nfl"||sport==="nhl") {
    const id = (LM[sport]||{})[abbr];
    return id ? `${ESPN[sport]}${id}.png` : null;
  }
  if (["laliga","premier","seriea","champions","ligamx","bundesliga"].includes(sport)) {
    const id = (LM[sport]||{})[abbr];
    return id ? `https://a.espncdn.com/i/teamlogos/soccer/500/${id}.png` : null;
  }
  return null;
}

function logoHtml(sport, abbr, apiLogo, fullName) {
  if (apiLogo) return `<div class="team-logo"><img src="${apiLogo}" alt="${abbr}" onerror="this.parentElement.textContent='${abbr}'"></div>`;
  const url = logoUrl(sport, abbr);
  if (url) return `<div class="team-logo"><img src="${url}" alt="${abbr}" onerror="this.parentElement.textContent='${abbr}'"></div>`;
  // Try full name lookup for soccer teams
  if (fullName) { const fnUrl = teamLogoUrl(fullName); if (fnUrl) return `<div class="team-logo"><img src="${fnUrl}" alt="${abbr}" onerror="this.parentElement.textContent='${abbr}'"></div>`; }
  return `<div class="team-logo">${abbr}</div>`;
}

// API
async function api(endpoint) {
  try {
    const r = await fetch(`${API_BASE}${endpoint}`, {signal: AbortSignal.timeout(20000)});
    if (!r.ok) throw new Error(`${r.status}`);
    return await r.json();
  } catch(e) { console.warn(`API ${endpoint}: ${e.message}`); return null; }
}

// Tabs
function renderTabs() {
  document.getElementById("league-tabs").innerHTML = LEAGUES.map(l =>
    `<div class="league-tab ${l.key===activeLeague?'active':''}" onclick="switchLeague('${l.key}')">${l.name}${l.live?'<span class="tab-live"></span>':''}</div>`
  ).join("");
}
function switchLeague(k) { activeLeague=k; renderTabs(); renderAll(); generateTicket(); }

// Live
function renderLive() {
  const s = document.getElementById("section-live"), g = document.getElementById("live-games"), c = document.getElementById("live-count");
  const f = activeLeague==="all" ? allData.live : allData.live.filter(x=>x.sport===activeLeague);
  if (!f.length) { s.classList.add("hidden"); return; }
  s.classList.remove("hidden"); c.textContent = f.length;
  g.innerHTML = f.map(x => {
    const ht = x.period==="HT"||x.period==="INT";
    const st = ht ? (x.period==="HT"?"MEDIO TIEMPO":"INTERMEDIO") : `${x.period} ${x.clock}`;
    const sc = ht ? "st-ht" : "st-live";
    return `<div class="card live"><div class="card-meta"><span class="card-league">${x.sport.toUpperCase()}${x.league?' - '+x.league:''}</span><span class="card-status ${sc}">${!ht?'<span class="live-dot"></span> ':''}${st}</span></div><div class="matchup"><div class="team">${logoHtml(x.sport,x.home,x.homeLogo)}<div class="team-name">${x.homeFull||x.home}</div></div><div class="score"><span class="score-num">${x.homeScore}</span><span class="score-sep">-</span><span class="score-num">${x.awayScore}</span></div><div class="team">${logoHtml(x.sport,x.away,x.awayLogo)}<div class="team-name">${x.awayFull||x.away}</div></div></div></div>`;
  }).join("");
}

// Upcoming
function renderUpcoming() {
  const s = document.getElementById("section-upcoming"), el = document.getElementById("upcoming-games"), c = document.getElementById("upcoming-count");
  const f = activeLeague==="all" ? allData.upcoming : allData.upcoming.filter(x=>x.sport===activeLeague);
  if (!f.length) { s.classList.add("hidden"); return; }
  s.classList.remove("hidden"); c.textContent = f.length+" partidos";
  el.innerHTML = f.map(g => {
    const ho = g.odds?.home, ao = g.odds?.away, dr = g.odds?.draw;
    let prob = "", odds = "";
    if (ho && ao) {
      const hp = Math.round((1/Math.abs(ho>0?(ho/100+1):(100/Math.abs(ho)+1)))*100);
      const hpx = ho>0?ho:Math.round(10000/Math.abs(ho));
      prob = `<div class="prob-wrap"><div class="prob-labels"><span style="color:var(--blue)">${hp}%</span>${dr?`<span style="color:var(--t3)">E</span>`:''}<span style="color:var(--purple)">${100-hp-(dr?10:0)}%</span></div><div class="prob-bar"><div class="pb-h" style="width:${hp}%"></div>${dr?'<div class="pb-d" style="width:10%"></div>':''}<div class="pb-a" style="width:${100-hp-(dr?10:0)}%"></div></div></div>`;
      const hc = ho>0?"pos":"neg", ac = ao>0?"pos":"neg";
      odds = `<div class="odds-row"><div class="odds-chip"><div class="odds-label">Local</div><div class="odds-val ${hc}">${ho>0?'+':''}${ho}</div></div>${dr?`<div class="odds-chip"><div class="odds-label">Empate</div><div class="odds-val">${dr>0?'+':''}${dr}</div></div>`:''}<div class="odds-chip"><div class="odds-label">Visita</div><div class="odds-val ${ac}">${ao>0?'+':''}${ao}</div></div></div>`;
    }
    const time = g.start_time ? new Date(g.start_time).toLocaleDateString('es-MX',{weekday:'short',hour:'2-digit',minute:'2-digit',timeZone:'America/Mexico_City'}) : '';
    const clickAttr = g.id ? `onclick="showMatchDetail('${g.sport}','${g.id}')" style="cursor:pointer"` : '';
    return `<div class="card" ${clickAttr}><div class="card-meta"><span class="card-league">${g.sport?.toUpperCase()||''}</span><span class="card-status st-up">${time}</span></div><div class="matchup"><div class="team">${logoHtml(g.sport||'',g.home?.substring(0,3).toUpperCase()||'',null,g.home)}<div class="team-name">${g.home||''}</div></div><span class="vs">vs</span><div class="team">${logoHtml(g.sport||'',g.away?.substring(0,3).toUpperCase()||'',null,g.away)}<div class="team-name">${g.away||''}</div></div></div>${prob}${odds}${g.id?'<div style="text-align:center;font-size:11px;color:var(--blue);margin-top:8px">Click para ver detalle completo</div>':''}</div>`;
  }).join("");
}

// Analysis
function renderAnalysis() {
  const s = document.getElementById("section-analysis"), el = document.getElementById("analysis-cards");
  const f = activeLeague==="all" ? allData.picks : allData.picks.filter(x=>x.sport===activeLeague);
  if (!f.length) { s.classList.add("hidden"); return; }
  s.classList.remove("hidden");
  el.innerHTML = f.map(p => {
    // Find matching upcoming game to get its ID for detail modal
    const matchGame = allData.upcoming.find(u => u.home === p.home && u.away === p.away);
    const detailBtn = matchGame?.id ? `<button class="btn-detail" onclick="event.stopPropagation();showMatchDetail('${p.sport}','${matchGame.id}')">Ver todos los momios</button>` : '';
    const time = p.start_time ? new Date(p.start_time).toLocaleDateString('es-MX',{weekday:'short',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',timeZone:'America/Mexico_City'}) : '';
    // Logos by full team name
    const hLogo = teamLogoUrl(p.home);
    const aLogo = teamLogoUrl(p.away);
    const hImg = hLogo ? `<img src="${hLogo}" alt="${p.home}" style="width:36px;height:36px;object-fit:contain" onerror="this.style.display='none'">` : `<div class="team-logo">${p.home?.substring(0,3).toUpperCase()||''}</div>`;
    const aImg = aLogo ? `<img src="${aLogo}" alt="${p.away}" style="width:36px;height:36px;object-fit:contain" onerror="this.style.display='none'">` : `<div class="team-logo">${p.away?.substring(0,3).toUpperCase()||''}</div>`;
    return `
    <div class="analysis-card">
      <div class="analysis-top"><div><div class="analysis-match">${p.match}</div><div class="analysis-sport">${p.sport.toUpperCase()}${time?' · '+time:''}</div></div><span class="conf conf-${p.confidence}">${p.confidence_score}%</span></div>
      <div class="analysis-probs"><div class="an-prob">${hImg}<span class="an-prob-val" style="color:var(--blue)">${p.home_prob}%</span><span class="an-prob-lbl">${p.home?.split(' ').slice(-1)[0]||'Local'}</span></div>${p.draw_prob?`<div class="an-prob"><span class="an-prob-val" style="color:var(--t3)">${p.draw_prob}%</span><span class="an-prob-lbl">Empate</span></div>`:`<div class="an-prob"><span class="an-prob-val" style="color:var(--t3)">vs</span></div>`}<div class="an-prob">${aImg}<span class="an-prob-val" style="color:var(--purple)">${p.away_prob}%</span><span class="an-prob-lbl">${p.away?.split(' ').slice(-1)[0]||'Visita'}</span></div></div>
      <div class="pick-row"><span class="pick-badge">PICK</span><span class="pick-val">${p.pick}</span><span class="pick-odds">@ ${p.odds_decimal}</span></div>
      <div class="analysis-details"><div><span class="detail-label">Probabilidad: </span><span class="detail-val">${p.probability}%</span></div><div><span class="detail-label">Momio: </span><span class="detail-val">${p.odds_decimal}</span></div><div><span class="detail-label">Confianza: </span><span class="detail-val" style="color:var(${p.confidence==='alta'?'--green':p.confidence==='media'?'--yellow':'--red'})">${p.confidence.toUpperCase()}</span></div></div>
      ${detailBtn}
    </div>
  `;}).join("");
}

// Ticket
async function generateTicket() {
  const legs = document.getElementById("ticket-legs").value;
  const sportParam = activeLeague === "all" ? "all" : activeLeague;
  const data = await api(`/api/ticket/generate?legs=${legs}&sport=${sportParam}`);
  const s = document.getElementById("section-ticket"), items = document.getElementById("ticket-items"), sum = document.getElementById("ticket-summary");
  if (!data?.ticket?.picks?.length) { s.classList.add("hidden"); return; }
  s.classList.remove("hidden");
  const t = data.ticket;
  currentTicketData = t; // Save for tracking
  // Update ticket title with league name
  const leagueNames = {all:"Todas las Ligas",nba:"NBA",nfl:"NFL",nhl:"NHL",laliga:"La Liga",premier:"Premier League",seriea:"Serie A",ligamx:"Liga MX",champions:"Champions League",bundesliga:"Bundesliga"};
  document.querySelector(".ticket-title").textContent = `Ticket ${leagueNames[activeLeague]||activeLeague.toUpperCase()}`;
  items.innerHTML = t.picks.map(p => `<div class="ticket-item"><div><div class="ticket-match">${p.match}</div><div style="font-size:11px;color:var(--t3)">${p.sport.toUpperCase()} · ${p.probability}%</div></div><span class="ticket-pick">${p.pick.split(' ').slice(0,3).join(' ')}</span></div>`).join("");
  sum.innerHTML = `<div class="ticket-summary"><div><div class="ticket-summary-label">Odds combinadas</div><div style="font-size:14px;font-weight:700">${t.combined_odds}</div></div><div style="text-align:right"><div class="ticket-summary-label">Retorno x $100</div><div class="ticket-summary-val">$${t.potential_return_per_100}</div></div></div>`;
}

function renderAll() { renderLive(); renderUpcoming(); renderAnalysis(); }

// Clock
function updateClock() {
  const el = document.getElementById("clock");
  if (el) el.textContent = new Date().toLocaleTimeString('es-MX',{hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:true,timeZone:'America/Mexico_City'}) + ' CST';
}

// Refresh
async function refreshAll() {
  const ld = document.getElementById("loading");
  ld.classList.remove("hidden");
  const [live, upcoming, picks] = await Promise.all([api("/api/live/all"), api("/api/odds/all"), api("/api/analysis/all")]);
  allData.live = live?.games || [];
  allData.upcoming = upcoming?.games || [];
  allData.picks = picks?.picks || [];
  ld.classList.add("hidden");
  renderAll();
  generateTicket();
}

// =============================================================
// MATCH DETAIL MODAL
// =============================================================
async function showMatchDetail(sport, matchId) {
  // Create modal if not exists
  let modal = document.getElementById("match-modal");
  if (!modal) {
    modal = document.createElement("div");
    modal.id = "match-modal";
    modal.innerHTML = `<div class="modal-overlay" onclick="closeModal()"></div><div class="modal-content" id="modal-body"></div>`;
    document.body.appendChild(modal);
  }
  modal.style.display = "flex";
  const body = document.getElementById("modal-body");
  body.innerHTML = '<div class="loading"><div class="spinner"></div><p>Cargando mercados...</p></div>';

  const data = await api(`/api/match/${sport}/${matchId}`);
  if (!data || data.error) {
    body.innerHTML = `<div style="padding:30px;text-align:center"><p>No se pudo cargar el detalle</p><button class="btn-refresh" onclick="closeModal()">Cerrar</button></div>`;
    return;
  }

  const d = data;
  const fmtOdds = (v) => v > 0 ? `<span class="pos">+${v}</span>` : `<span class="neg">${v}</span>`;

  // H2H table
  let h2hHtml = d.h2h.map(h => `<tr><td>${h.bookmaker}</td><td>${h.home?fmtOdds(h.home):'-'}</td><td>${h.draw?fmtOdds(h.draw):'-'}</td><td>${h.away?fmtOdds(h.away):'-'}</td></tr>`).join("");

  // Totals
  let totalsHtml = "";
  const totalsGrouped = {};
  d.totals.forEach(t => {
    const k = `${t.line}`;
    if (!totalsGrouped[k]) totalsGrouped[k] = {};
    totalsGrouped[k][t.type] = totalsGrouped[k][t.type] || [];
    totalsGrouped[k][t.type].push({bk: t.bookmaker, price: t.price});
  });
  Object.keys(totalsGrouped).sort((a,b)=>parseFloat(a)-parseFloat(b)).forEach(line => {
    const g = totalsGrouped[line];
    const overBest = g.Over ? g.Over.reduce((best,o) => o.price > best.price ? o : best, g.Over[0]) : null;
    const underBest = g.Under ? g.Under.reduce((best,o) => o.price > best.price ? o : best, g.Under[0]) : null;
    totalsHtml += `<div class="market-row"><span class="market-line">Goles ${line}</span><div class="market-opts"><div class="market-opt">Over ${overBest?fmtOdds(overBest.price):'-'}<div class="market-bk">${overBest?overBest.bk:''}</div></div><div class="market-opt">Under ${underBest?fmtOdds(underBest.price):'-'}<div class="market-bk">${underBest?underBest.bk:''}</div></div></div></div>`;
  });

  // Spreads
  let spreadsHtml = "";
  const spreadsGrouped = {};
  d.spreads.forEach(s => {
    const k = Math.abs(s.line);
    if (!spreadsGrouped[k]) spreadsGrouped[k] = [];
    spreadsGrouped[k].push(s);
  });
  Object.keys(spreadsGrouped).forEach(line => {
    const g = spreadsGrouped[line];
    const home = g.filter(x=>x.team==="home");
    const away = g.filter(x=>x.team==="away");
    const hBest = home.length ? home.reduce((b,o)=>o.price>b.price?o:b, home[0]) : null;
    const aBest = away.length ? away.reduce((b,o)=>o.price>b.price?o:b, away[0]) : null;
    spreadsHtml += `<div class="market-row"><span class="market-line">Handicap ±${line}</span><div class="market-opts"><div class="market-opt">${hBest?hBest.team_name:d.home} ${hBest?fmtOdds(hBest.price):'-'}<div class="market-bk">${hBest?hBest.bookmaker:''}</div></div><div class="market-opt">${aBest?aBest.team_name:d.away} ${aBest?fmtOdds(aBest.price):'-'}<div class="market-bk">${aBest?aBest.bookmaker:''}</div></div></div></div>`;
  });

  body.innerHTML = `
    <button class="modal-close" onclick="closeModal()">✕</button>
    <div class="modal-header">
      <div class="modal-sport">${sport.toUpperCase()}</div>
      <div class="modal-teams">${d.home} vs ${d.away}</div>
      <div class="modal-time">${d.start_time ? new Date(d.start_time).toLocaleDateString('es-MX',{weekday:'long',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',timeZone:'America/Mexico_City'}) : ''}</div>
    </div>

    <div class="modal-pick">
      <span class="pick-badge">PICK RECOMENDADO</span>
      <span class="pick-val">${d.pick.team} (${d.pick.probability}%)</span>
    </div>

    <div class="modal-probs">
      <div class="modal-prob-item"><div class="modal-prob-val" style="color:var(--blue)">${d.probabilities.home}%</div><div class="modal-prob-label">${d.home}</div></div>
      <div class="modal-prob-item"><div class="modal-prob-val" style="color:var(--t3)">${d.probabilities.draw}%</div><div class="modal-prob-label">Empate</div></div>
      <div class="modal-prob-item"><div class="modal-prob-val" style="color:var(--purple)">${d.probabilities.away}%</div><div class="modal-prob-label">${d.away}</div></div>
    </div>

    <div class="modal-section">
      <h3>Momios 1X2 (${d.bookmakers_count} casas)</h3>
      <table class="modal-table"><thead><tr><th>Casa</th><th>${d.home}</th><th>Empate</th><th>${d.away}</th></tr></thead><tbody>${h2hHtml}</tbody></table>
      <div class="best-odds">Mejor: ${d.home} ${fmtOdds(d.best_odds.home)} · Empate ${fmtOdds(d.best_odds.draw)} · ${d.away} ${fmtOdds(d.best_odds.away)}</div>
    </div>

    ${totalsHtml ? `<div class="modal-section"><h3>Over/Under (Goles Totales)</h3>${totalsHtml}</div>` : ''}
    ${spreadsHtml ? `<div class="modal-section"><h3>Handicap (Spreads)</h3>${spreadsHtml}</div>` : ''}

    <div class="modal-section" id="team-stats-section">
      <h3>Estadisticas de Equipos</h3>
      <div class="loading"><div class="spinner"></div><p>Cargando estadisticas...</p></div>
    </div>
  `;

  // Load team stats asynchronously
  loadTeamStats(d.home, d.away);
}

async function loadTeamStats(home, away) {
  const section = document.getElementById("team-stats-section");
  const data = await api(`/api/match/stats/${encodeURIComponent(home)}/${encodeURIComponent(away)}`);
  if (!data || data.error) {
    section.innerHTML = `<h3>Estadisticas de Equipos</h3><p style="color:var(--t3);text-align:center;padding:10px">No disponible para este deporte</p>`;
    return;
  }
  const h = data.home, a = data.away;
  const formHtml = (form) => form.map(f => `<span class="form-${f.toLowerCase()}">${f}</span>`).join("");

  // Stats comparison bars
  const statRow = (label, hv, av, unit='') => {
    const max = Math.max(hv, av, 1);
    const hp = (hv/max)*100, ap = (av/max)*100;
    return `<div class="stat-compare"><div class="sc-val sc-left">${hv}${unit}</div><div class="sc-bars"><div class="sc-bar-h" style="width:${hp}%"></div><div class="sc-bar-a" style="width:${ap}%"></div></div><div class="sc-label">${label}</div><div class="sc-val sc-right">${av}${unit}</div></div>`;
  };

  // H2H section
  let h2hHtml = '';
  if (data.h2h.matches.length) {
    h2hHtml = `<div class="h2h-summary"><span class="h2h-w">${h.name}: ${data.h2h.home_wins}</span><span class="h2h-d">Empates: ${data.h2h.draws}</span><span class="h2h-w">${a.name}: ${data.h2h.away_wins}</span></div>`;
    h2hHtml += data.h2h.matches.map(m => `<div class="h2h-match"><span class="h2h-date">${m.date}</span><span>${m.home} ${m.score} ${m.away}</span></div>`).join("");
  }

  section.innerHTML = `
    <h3>Estadisticas (ultimos 3 partidos)</h3>
    <div class="teams-form">
      <div class="tf-team"><div class="tf-name">${h.name}</div><div class="tf-form">${formHtml(h.form)}</div></div>
      <div class="tf-team"><div class="tf-name">${a.name}</div><div class="tf-form">${formHtml(a.form)}</div></div>
    </div>
    <div class="stats-compare-wrap">
      ${statRow('Goles/partido', h.avg.goals, a.avg.goals)}
      ${statRow('Tiros totales', h.avg.shots, a.avg.shots)}
      ${statRow('Tiros a gol', h.avg.shots_on, a.avg.shots_on)}
      ${statRow('Corners', h.avg.corners, a.avg.corners)}
      ${statRow('Faltas', h.avg.fouls, a.avg.fouls)}
      ${statRow('Tarjetas', h.avg.yellow, a.avg.yellow)}
      ${statRow('Posesion', h.avg.possession, a.avg.possession, '%')}
      ${statRow('Fuera de juego', h.avg.offsides, a.avg.offsides)}
    </div>
    ${h2hHtml ? `<div class="modal-section"><h3>Enfrentamientos Directos</h3>${h2hHtml}</div>` : ''}
  `;
}

function closeModal() {
  const m = document.getElementById("match-modal");
  if (m) m.style.display = "none";
}

// =============================================================
// TICKET TRACKING
// =============================================================
let currentTicketData = null;

async function saveCurrentTicket() {
  if (!currentTicketData?.picks?.length) { alert("No hay ticket para guardar"); return; }
  const amount = prompt("Monto a apostar (MXN):", "100");
  if (!amount) return;
  const ticket = {
    picks: currentTicketData.picks.map(p => ({match: p.match, pick: p.pick, sport: p.sport, probability: p.probability, odds: p.odds_decimal})),
    combined_odds: currentTicketData.combined_odds,
    amount: parseFloat(amount),
    potential_return: round2(parseFloat(amount) * currentTicketData.combined_odds),
    legs: currentTicketData.picks.length
  };
  const res = await api("/api/tickets/save", "POST", ticket);
  if (res?.success) {
    alert(`Ticket #${res.ticket_id} guardado. Apuesta: $${amount}`);
    loadTicketHistory();
  }
}

function round2(n) { return Math.round(n * 100) / 100; }

async function loadTicketHistory() {
  const data = await api("/api/tickets");
  if (!data) return;
  const el = document.getElementById("ticket-history");
  const st = document.getElementById("ticket-stats");
  const ct = document.getElementById("history-count");
  ct.textContent = data.tickets.length;

  // Stats
  const s = data.stats;
  const profitColor = s.profit >= 0 ? "var(--green)" : "var(--red)";
  st.innerHTML = `
    <div class="stats-grid">
      <div class="stat-card"><div class="stat-val">$${data.budget}</div><div class="stat-lbl">Presupuesto</div></div>
      <div class="stat-card"><div class="stat-val" style="color:${profitColor}">${s.profit>=0?'+':''}$${s.profit}</div><div class="stat-lbl">Ganancia</div></div>
      <div class="stat-card"><div class="stat-val">${s.win_rate}%</div><div class="stat-lbl">Win Rate</div></div>
      <div class="stat-card"><div class="stat-val">${s.wins}/${s.wins+s.losses}</div><div class="stat-lbl">Ganados</div></div>
      <div class="stat-card"><div class="stat-val" style="color:${s.roi>=0?'var(--green)':'var(--red)'}">${s.roi}%</div><div class="stat-lbl">ROI</div></div>
      <div class="stat-card"><div class="stat-val">${s.pending}</div><div class="stat-lbl">Pendientes</div></div>
    </div>`;

  // Ticket list
  if (!data.tickets.length) { el.innerHTML = '<p style="color:var(--t3);text-align:center;padding:20px">No hay tickets guardados. Genera uno y dale "Guardar Ticket".</p>'; return; }
  el.innerHTML = data.tickets.slice().reverse().map(t => {
    const statusCls = t.status === "won" ? "tk-won" : t.status === "lost" ? "tk-lost" : "tk-pending";
    const statusTxt = t.status === "won" ? "GANADO" : t.status === "lost" ? "PERDIDO" : "PENDIENTE";
    const date = new Date(t.created_at).toLocaleDateString('es-MX',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',timeZone:'America/Mexico_City'});
    const picks = (t.picks||[]).map(p => `<div class="tk-pick"><span>${p.match}</span><span class="tk-pick-val">${p.pick}</span></div>`).join("");
    const buttons = t.status === "pending" ? `<div class="tk-actions"><button class="tk-btn tk-btn-won" onclick="markTicket(${t.id},'won')">Gane</button><button class="tk-btn tk-btn-lost" onclick="markTicket(${t.id},'lost')">Perdi</button><button class="tk-btn tk-btn-del" onclick="deleteTicket(${t.id})">Borrar</button></div>` : '';
    return `<div class="tk-card ${statusCls}"><div class="tk-header"><span class="tk-id">#${t.id}</span><span class="tk-date">${date}</span><span class="tk-status">${statusTxt}</span></div>${picks}<div class="tk-footer"><span>Apuesta: $${t.amount}</span><span>Odds: ${t.combined_odds}</span><span>${t.status==='won'?'Ganancia: $'+t.payout:'Retorno: $'+t.potential_return}</span></div>${buttons}</div>`;
  }).join("");
}

async function markTicket(id, status) {
  const res = await apiPost(`/api/tickets/${id}/result`, {status});
  if (res?.success) loadTicketHistory();
}

async function deleteTicket(id) {
  if (!confirm("Borrar este ticket?")) return;
  const res = await apiPost(`/api/tickets/${id}/delete`, {});
  if (res?.success) loadTicketHistory();
}

async function apiPost(endpoint, body) {
  try {
    const r = await fetch(`${API_BASE}${endpoint}`, {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
    return await r.json();
  } catch(e) { console.warn(e); return null; }
}

// Override api to support POST
async function api(endpoint, method, body) {
  try {
    const opts = {signal: AbortSignal.timeout(20000)};
    if (method === "POST") { opts.method = "POST"; opts.headers = {"Content-Type":"application/json"}; opts.body = JSON.stringify(body); }
    const r = await fetch(`${API_BASE}${endpoint}`, opts);
    if (!r.ok) throw new Error(`${r.status}`);
    return await r.json();
  } catch(e) { console.warn(`API ${endpoint}: ${e.message}`); return null; }
}

// Auto-refresh every 30s
setInterval(async () => {
  const live = await api("/api/live/all");
  if (live?.games) { allData.live = live.games; renderLive(); }
}, 30000);

// Init
document.addEventListener("DOMContentLoaded", () => {
  renderTabs(); updateClock(); setInterval(updateClock, 1000); refreshAll(); loadTicketHistory();
});
