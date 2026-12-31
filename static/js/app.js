const API_BASE = "";
const LEAGUES = [
  {key:"all",name:"Todos",live:true},{key:"nba",name:"NBA",live:true},{key:"nfl",name:"NFL",live:true},
  {key:"nhl",name:"NHL",live:true},{key:"laliga",name:"La Liga"},{key:"premier",name:"Premier League"},
  {key:"seriea",name:"Serie A"},{key:"ligamx",name:"Liga MX"},{key:"champions",name:"Champions"},
  {key:"copadelrey",name:"Copa del Rey"},{key:"copaitalia",name:"Coppa Italia"},{key:"championship",name:"Championship"},{key:"portugal",name:"Liga Portugal"},{key:"saudi",name:"Saudi Pro League"},
];

let activeView = "home";
var leagueTicketMode = false;
let activeLeague = "all";
let allData = {live:[],upcoming:[],picks:[],ticket:null};
let calendarData = null;
let selectedDate = new Date().toISOString().split("T")[0];
let modelStats = null;

// ESPN Logos
const ESPN = {nba:"https://a.espncdn.com/i/teamlogos/nba/500/",nfl:"https://a.espncdn.com/i/teamlogos/nfl/500/",nhl:"https://a.espncdn.com/i/teamlogos/nhl/500/"};
const LM = {
  nba:{PHI:"phi",MEM:"mem",MIA:"mia",ATL:"atl",CHI:"chi",NYK:"ny",HOU:"hou",TOR:"tor",PHX:"phx",LAC:"lac",CLE:"cle",IND:"ind",BOS:"bos",CHA:"cha",DAL:"dal",ORL:"orl",GSW:"gs",UTA:"utah",POR:"por",MIN:"min",DEN:"den",OKC:"okc",LAL:"lal",SAS:"sa",MIL:"mil",BKN:"bkn",DET:"det",WAS:"wsh",NOP:"no",SAC:"sac"},
  nfl:{LA:"lar",KC:"kc",DEN:"den",MIA:"mia",TEN:"ten",WAS:"wsh",TB:"tb",LAC:"lac",BUF:"buf",NE:"ne",MIN:"min",CAR:"car",SF:"sf",CHI:"chi",DET:"det",GB:"gb",SEA:"sea",DAL:"dal",PHI:"phi",NYG:"nyg",ARI:"ari",PIT:"pit",HOU:"hou",CLE:"cle",CIN:"cin",BAL:"bal",JAC:"jax",IND:"ind",ATL:"atl",NO:"no",NYJ:"nyj",LV:"lv"},
  nhl:{WSH:"wsh",VAN:"van",DET:"det",CGY:"cgy",NYI:"nyi",FLA:"fla",NJ:"njd",SJ:"sj",EDM:"edm",BUF:"buf",BOS:"bos",COL:"col",SEA:"sea",DAL:"dal",ANA:"ana",MIN:"min",LA:"la",CHI:"chi",STL:"stl",PIT:"pit",TOR:"tor",NYR:"nyr",CAR:"car",CBJ:"cbj",WPG:"wpg",NSH:"nsh",TB:"tbl",OTT:"ott",MTL:"mtl",PHI:"phi",VGK:"vgk"},
};
const TEAM_LOGOS = {
  "Arsenal":"359","Real Madrid":"86","Atletico Madrid":"1068","Atlético Madrid":"1068","Barcelona":"83","Liverpool":"364",
  "Manchester City":"382","Bayern Munich":"132","Bayern München":"132","Paris Saint-Germain":"160","PSG":"160",
  "Juventus":"111","Inter Milan":"110","AC Milan":"103","Borussia Dortmund":"138","Benfica":"294","Porto":"37",
  "FC Porto":"37","PSV Eindhoven":"148","PSV":"148","Feyenoord":"143","Celtic":"2672","Sporting CP":"179",
  "Bayer Leverkusen":"131","Lille":"79","Monaco":"174","Brest":"337","Villarreal":"102",
  "Tottenham":"367","Chelsea":"363","Manchester United":"360","Newcastle":"361","Napoli":"114","Lazio":"105",
  "Roma":"104","Fiorentina":"106","Atalanta":"109","Sevilla":"243","Real Betis":"244","Real Sociedad":"89",
  "Athletic Bilbao":"93","Nottingham Forest":"393","Brighton":"331","Bournemouth":"349","Everton":"368",
  "Fulham":"370","Crystal Palace":"384","West Ham":"2818","Wolves":"3891","Aston Villa":"362"
};
function teamLogoUrl(name){const id=TEAM_LOGOS[name];return id?`https://a.espncdn.com/i/teamlogos/soccer/500/${id}.png`:null;}
function logoUrl(sport,abbr){
  if(["nba","nfl","nhl"].includes(sport)){const id=(LM[sport]||{})[abbr];return id?`${ESPN[sport]}${id}.png`:null;}
  return null;
}
function logoHtml(sport,abbr,apiLogo,fullName){
  if(apiLogo)return`<div class="team-logo"><img src="${apiLogo}" alt="${abbr}" onerror="this.parentElement.textContent='${abbr}'"></div>`;
  const url=logoUrl(sport,abbr);
  if(url)return`<div class="team-logo"><img src="${url}" alt="${abbr}" onerror="this.parentElement.textContent='${abbr}'"></div>`;
  if(fullName){const fnUrl=teamLogoUrl(fullName);if(fnUrl)return`<div class="team-logo"><img src="${fnUrl}" alt="${abbr}" onerror="this.parentElement.textContent='${abbr}'"></div>`;}
  return`<div class="team-logo">${abbr}</div>`;
}

// API helper
async function api(endpoint){
  try{const r=await fetch(`${API_BASE}${endpoint}`,{signal:AbortSignal.timeout(20000)});if(!r.ok)throw new Error(`${r.status}`);return await r.json();}
  catch(e){console.warn(`API ${endpoint}: ${e.message}`);return null;}
}

// ============ SIDEBAR + VIEW SWITCHING ============
function switchView(view){
  activeView=view;
  document.querySelectorAll(".view").forEach(v=>v.classList.remove("active"));
  document.querySelectorAll(".sidebar-link").forEach(l=>l.classList.remove("active"));
  const el=document.getElementById("view-"+view);
  if(el)el.classList.add("active");
  const link=document.querySelector(`.sidebar-link[data-view="${view}"]`);
  if(link)link.classList.add("active");
  // Load view data
  if(view==="home")loadCalendar();
  else if(view==="picks")loadPicks();
  else if(view==="model")loadModelStats();
  else if(view==="ticket"){ if(!leagueTicketMode) generateTicket(); }
  else if(view==="history")loadHistory();
  else if(view==="nba")loadSportView("nba");
  else if(view==="nba-rankings")loadNbaRankings();
  else if(view==="nfl")loadSportView("nfl");
  else if(view==="futbol-partidos")loadCalendar("futbol");
  else if(view==="futbol-senales")loadSenales();
  else if(view==="futbol-value")loadValueBets();
  else if(view==="standings")loadStandings();
  else if(view==="line-movement")loadLineMovements();
  else if(view==="tracker")loadTracker();
  else if(view==="bot")loadBot();
  else if(view==="team-form"){/* search ready */}
  else if(view==="player-props")loadPropsEvents("nba");
  else if(view==="full-ticket"){/* search ready */}
  else if(view==="usage")loadUsage();
  else if(view==="dream-tickets"){loadDreamTickets();}
  // Close mobile sidebar
  document.getElementById("sidebar").classList.remove("open");
  document.getElementById("sidebarOverlay").classList.remove("open");
  window.scrollTo(0,0);
}
function toggleSidebar(){
  document.getElementById("sidebar").classList.toggle("open");
  document.getElementById("sidebarOverlay").classList.toggle("open");
}

// ============ CLOCK ============
function updateClock(){
  const el=document.getElementById("clock");
  if(el)el.textContent=new Date().toLocaleTimeString("es-MX",{hour:"2-digit",minute:"2-digit",second:"2-digit"})+" CST";
}

// ============ HOME DASHBOARD + ALERTS ============
async function loadHomeDashboard(){
  const el=document.getElementById("homeDashboard");
  if(!el)return;
  const data=await api("/api/tickets");
  if(!data)return;
  const tickets=data.tickets||[];
  const won=tickets.filter(t=>t.status==="won").length;
  const lost=tickets.filter(t=>t.status==="lost").length;
  const pending=tickets.filter(t=>t.status==="pending").length;
  const total=won+lost;
  const wr=total?Math.round(won/total*100):0;
  const totalBet=tickets.filter(t=>t.status!=="pending").reduce((s,t)=>s+(t.amount||100),0);
  const totalPayout=tickets.filter(t=>t.status==="won").reduce((s,t)=>s+(t.payout||0),0);
  const profit=Math.round((totalPayout-totalBet)*100)/100;
  const roi=totalBet?Math.round((totalPayout-totalBet)/totalBet*10000)/100:0;
  // Last 10 results for streak
  const resolved=tickets.filter(t=>t.status==="won"||t.status==="lost").sort((a,b)=>(b.id||0)-(a.id||0)).slice(0,10);
  const streakHtml=resolved.map(t=>'<span class="'+(t.status==="won"?"w":"l")+'"></span>').join("");
  // Current streak
  let streak=0,streakType="";
  for(const t of resolved){
    if(!streakType)streakType=t.status;
    if(t.status===streakType)streak++;else break;
  }
  const streakText=streak?((streakType==="won"?"🔥":"❌")+" "+streak+(streakType==="won"?"W":"L")):"—";

  el.innerHTML=
    '<div class="dash-card"><div class="dash-value '+(wr>=50?"positive":wr>0?"negative":"neutral")+'">'+wr+'%</div><div class="dash-label">Win Rate</div></div>'+
    '<div class="dash-card"><div class="dash-value '+(profit>=0?"positive":"negative")+'">'+(profit>=0?"+$":"-$")+Math.abs(profit)+'</div><div class="dash-label">Profit</div></div>'+
    '<div class="dash-card"><div class="dash-value '+(roi>=0?"positive":"negative")+'">'+(roi>=0?"+":"")+roi+'%</div><div class="dash-label">ROI</div></div>'+
    '<div class="dash-card"><div class="dash-value neutral">'+streakText+'</div><div class="dash-label">Racha</div><div class="dash-streak">'+streakHtml+'</div></div>'+
    '<div class="dash-card"><div class="dash-value" style="color:var(--accent)">'+won+'</div><div class="dash-label">Ganados</div></div>'+
    '<div class="dash-card"><div class="dash-value" style="color:var(--danger)">'+lost+'</div><div class="dash-label">Perdidos</div></div>';

  // Check for pending tickets notification
  if(pending>0){
    const alertEl=document.getElementById("homeTicketAlert");
    if(alertEl){
      alertEl.style.display="flex";
      alertEl.innerHTML='<div class="alert-icon">🎫</div><div class="alert-text"><div class="alert-title">'+pending+' ticket'+(pending>1?"s":"")+' pendiente'+(pending>1?"s":"")+'</div><div class="alert-desc">Esperando resultados de partidos</div></div><button class="alert-btn" onclick="switchView(\'history\')">Ver</button>';
    }
  }

  // Also check for auto-generate opportunity
  checkTicketOpportunity();
}

async function checkTicketOpportunity(){
  // Quick check: if no tickets today, show "generate" alert
  const data=await api("/api/tickets");
  if(!data)return;
  const today=new Date().toISOString().split("T")[0];
  const todayTickets=(data.tickets||[]).filter(t=>(t.created_at||"").startsWith(today));
  if(todayTickets.length===0){
    const alertEl=document.getElementById("homeTicketAlert");
    if(alertEl){
      alertEl.style.display="flex";
      alertEl.innerHTML='<div class="alert-icon">🤖</div><div class="alert-text"><div class="alert-title">No tienes tickets de hoy</div><div class="alert-desc">El modelo puede generar picks Over 2.5 automáticamente</div></div><button class="alert-btn" onclick="quickGenerateTickets()">Generar</button>';
    }
  }
  // Update sidebar badge
  updateSidebarBadge();
}

async function quickGenerateTickets(){
  const alertEl=document.getElementById("homeTicketAlert");
  if(alertEl)alertEl.innerHTML='<div class="alert-icon" style="animation:none;">⏳</div><div class="alert-text"><div class="alert-title">Generando tickets...</div><div class="alert-desc">Escaneando 25 ligas para Over 2.5</div></div>';
  const resp=await fetch("/api/tickets/auto-generate",{method:"POST"}).then(r=>r.json()).catch(()=>null);
  if(resp&&resp.generated>0){
    if(alertEl){
      alertEl.innerHTML='<div class="alert-icon" style="animation:none;">✅</div><div class="alert-text"><div class="alert-title">'+resp.generated+' ticket'+(resp.generated>1?"s":"")+' generado'+(resp.generated>1?"s":"")+'</div><div class="alert-desc">'+(resp.tickets||[]).map(t=>t.strategy).join(" + ")+'</div></div><button class="alert-btn" onclick="switchView(\'history\')">Ver Tickets</button>';
    }
    loadHomeDashboard();
  } else {
    if(alertEl){
      alertEl.innerHTML='<div class="alert-icon" style="animation:none;">📭</div><div class="alert-text"><div class="alert-title">Sin picks para hoy</div><div class="alert-desc">No hay partidos con Over 2.5 de alta probabilidad</div></div>';
    }
  }
}

function updateSidebarBadge(){
  // Remove old badge
  const oldBadge=document.querySelector(".sidebar-badge");
  if(oldBadge)oldBadge.remove();
  // Add badge to BetIQ Bot link if there are opportunities
  const botLink=document.querySelector('[data-view="bot"]');
  if(botLink){
    api("/api/tickets").then(data=>{
      if(!data)return;
      const today=new Date().toISOString().split("T")[0];
      const todayTickets=(data.tickets||[]).filter(t=>(t.created_at||"").startsWith(today));
      if(todayTickets.length===0 && botLink){
        const badge=document.createElement("span");
        badge.className="sidebar-badge";
        badge.textContent="NEW";
        botLink.appendChild(badge);
      }
    });
  }
}

// ============ CALENDAR (HOME) ============
function getDateRange(){
  const dates=[],days=["DOM","LUN","MAR","MIÉ","JUE","VIE","SÁB"];
  for(let i=0;i<10;i++){const d=new Date();d.setDate(d.getDate()+i);dates.push({date:d.toISOString().split("T")[0],day:d.getDate(),month:d.toLocaleDateString("es-MX",{month:"short"}),weekday:i===0?"HOY":i===1?"MAÑANA":days[d.getDay()]});}
  return dates;
}
function renderCalendarStrip(targetId){
  const el=document.getElementById(targetId);
  if(!el)return;
  el.innerHTML=getDateRange().map(d=>`<div class="cal-day ${d.date===selectedDate?'active':''}" onclick="selectDate('${d.date}')"><span class="cal-weekday">${d.weekday}</span><span class="cal-num">${d.day}</span><span class="cal-month">${d.month}</span></div>`).join("");
}
async function selectDate(date){
  selectedDate=date;
  loadCalendar(activeView==="futbol-partidos"?"futbol":null);
}
async function loadCalendar(mode){
  const isFutbol=mode==="futbol";
  const stripId=isFutbol?"calendarStripFutbol":"calendarStrip";
  const leaguesId=isFutbol?"futbolLeagues":"calendarLeagues";
  const dateId=isFutbol?"bannerDateFutbol":"bannerDate";
  const countId=isFutbol?"bannerCountFutbol":"bannerCount";
  renderCalendarStrip(stripId);
  const dateEl=document.getElementById(dateId);
  const countEl=document.getElementById(countId);
  const leaguesEl=document.getElementById(leaguesId);
  if(dateEl)dateEl.textContent=new Date(selectedDate+"T12:00:00").toLocaleDateString("es-MX",{weekday:"long",day:"numeric",month:"long"});
  if(leaguesEl)leaguesEl.innerHTML='<div class="loading"><div class="spinner"></div></div>';
  // Load dashboard on home
  if(!isFutbol)loadHomeDashboard();
  const data=await api(`/api/calendar/${selectedDate}`);
  calendarData=data;
  if(countEl)countEl.textContent=(data?data.total_games:0)+" partidos programados";
  if(!data||!data.leagues||!data.leagues.length){
    if(leaguesEl)leaguesEl.innerHTML='<p style="color:var(--text2);text-align:center;padding:40px;">Sin partidos para esta fecha</p>';
    return;
  }
  // Render leagues first, then fetch odds
  function renderLeagues(oddsData) {
    var rendered=data.leagues.map(league=>{
      var lo = oddsData[league.id] || {};
      var games=league.games.map(g=>{
        var time=new Date(g.time).toLocaleTimeString("es-MX",{hour:"2-digit",minute:"2-digit"});
        var isLive=["1H","2H","HT","ET","BT","P","LIVE"].includes(g.status);
        var isFin=["FT","AET","PEN"].includes(g.status);
        var sc;
        if(isLive)sc='<span class="cal-score live">'+(g.home_goals||0)+' - '+(g.away_goals||0)+'</span>';
        else if(isFin)sc='<span class="cal-score finished">'+(g.home_goals||0)+' - '+(g.away_goals||0)+'</span>';
        else sc='<span class="cal-time-badge">'+time+'</span>';

        // Find odds for this game
        var odds = null;
        if(lo) {
          var hk = g.home.toLowerCase();
          var ak = g.away.toLowerCase();
          // Try exact match or partial
          for(var ok in lo) {
            if(ok === hk || ok === ak || ok.indexOf(hk.split(' ')[0].toLowerCase())>=0 || ok.indexOf(ak.split(' ')[0].toLowerCase())>=0) {
              odds = lo[ok];
              break;
            }
          }
        }

        var oddsHtml = '';
        if(odds && odds.home) {
          var hName = g.home.replace(/'/g,"\\'");
          var aName = g.away.replace(/'/g,"\\'");
          var gTime = g.time || '';
          oddsHtml = '<div class="cal-odds">' +
            '<button class="odds-btn" onclick="event.stopPropagation();addToTicketBuilder(\'Gana '+hName+'\',\''+hName+'\',\''+aName+'\','+odds.home+',\''+gTime+'\')" title="Casa"><span class="odds-label">1</span><span class="odds-val">'+(odds.home||'-')+'</span></button>' +
            '<button class="odds-btn" onclick="event.stopPropagation();addToTicketBuilder(\'Empate\',\''+hName+'\',\''+aName+'\','+(odds.draw||0)+',\''+gTime+'\')" title="Empate"><span class="odds-label">X</span><span class="odds-val">'+(odds.draw||'-')+'</span></button>' +
            '<button class="odds-btn" onclick="event.stopPropagation();addToTicketBuilder(\'Gana '+aName+'\',\''+hName+'\',\''+aName+'\','+odds.away+',\''+gTime+'\')" title="Visita"><span class="odds-label">2</span><span class="odds-val">'+(odds.away||'-')+'</span></button>';
          if(odds.over) {
            // Calculate implied Over 2.5 probability from odds
            var overProb = odds.over > 0 ? Math.round(1/odds.over*100) : 0;
            var overClass = overProb >= 60 ? "high" : overProb >= 45 ? "medium" : "low";
            var overBadge = overProb > 0 ? '<span class="cal-over-badge '+overClass+'">⚽ '+overProb+'%</span>' : '';
            oddsHtml += '<button class="odds-btn odds-ou" onclick="event.stopPropagation();addToTicketBuilder(\'Over 2.5\',\''+hName+'\',\''+aName+'\','+odds.over+',\''+gTime+'\')" title="Over 2.5 ('+overProb+'% prob)"><span class="odds-label">O2.5</span><span class="odds-val">'+odds.over+'</span></button>' +
            '<button class="odds-btn odds-ou" onclick="event.stopPropagation();addToTicketBuilder(\'Under 2.5\',\''+hName+'\',\''+aName+'\','+odds.under+',\''+gTime+'\')" title="Under 2.5"><span class="odds-label">U2.5</span><span class="odds-val">'+odds.under+'</span></button>' + overBadge;
          }
          oddsHtml += '</div>';
        }

        return '<div class="cal-game" style="cursor:pointer" onclick="openMatchDetail(\''+g.home.replace(/'/g,"\\'")+'\',\''+g.away.replace(/'/g,"\\'")+'\',\''+(g.home_logo||'')+'\',\''+(g.away_logo||'')+'\',\''+g.time+'\',\''+g.status+'\','+(g.home_goals)+','+(g.away_goals)+',\''+league.name.replace(/'/g,"\\'")+'\',\''+league.country+'\')">' +
          '<div class="cal-team-home">'+(g.home_logo?'<img src="'+g.home_logo+'" class="cal-logo" onerror="this.style.display=\'none\'">':'')+' <span>'+g.home+'</span></div>'+sc+
          '<div class="cal-team-away"><span>'+g.away+'</span>'+(g.away_logo?'<img src="'+g.away_logo+'" class="cal-logo" onerror="this.style.display=\'none\'">':'')+'</div>'+oddsHtml+'</div>';
      }).join("");
      var upcomingCount = league.games.filter(function(gg){return ["NS","TBD",""].indexOf(gg.status)>=0;}).length;
      var ticketBtn = upcomingCount >= 2 ? '<button class="cal-ticket-btn" onclick="event.stopPropagation();calLeagueTicket('+league.id+',\''+league.name.replace(/'/g,"\\'")+'\')" title="Generar ticket IA para '+league.name+'">\uD83C\uDFAB Ticket IA</button>' : '';
      var isPriority = league.priority !== false;
      return '<div class="cal-league'+(isPriority?'':' collapsed')+'"><div class="cal-league-header" onclick="this.parentElement.classList.toggle(\'collapsed\')">'+(league.flag?'<img src="'+league.flag+'" class="cal-flag" onerror="this.style.display=\'none\'">':'')+(league.logo?'<img src="'+league.logo+'" class="cal-league-logo" onerror="this.style.display=\'none\'">':'')+' <span class="cal-league-name">'+league.name+'</span><span class="cal-league-country">'+league.country+'</span><span class="cal-league-count">'+league.games.length+'</span>'+ticketBtn+'<span class="cal-chevron">\u25BC</span></div><div class="cal-games">'+games+'</div></div>';
    });

    // Separate priority and other leagues
    var priorityHtml = rendered.filter(function(_,i){return data.leagues[i].priority !== false;}).join("");
    var otherLeagues = data.leagues.filter(function(l){return l.priority === false;});
    var otherHtml = rendered.filter(function(_,i){return data.leagues[i].priority === false;}).join("");

    if(otherLeagues.length > 0) {
      leaguesEl.innerHTML = priorityHtml +
        '<div style="padding:12px 16px;"><button onclick="document.getElementById(\'otherLeaguesSection\').style.display=document.getElementById(\'otherLeaguesSection\').style.display===\'none\'?\'block\':\'none\';this.textContent=this.textContent.indexOf(\'Ver\')>=0?\'▲ Ocultar otras ligas (\'+'+otherLeagues.length+'+\')\':\'▼ Ver otras ligas (\'+'+otherLeagues.length+'+\')\';" style="width:100%;padding:10px;background:var(--surface);border:1px solid var(--border);border-radius:8px;color:var(--text2);font-size:13px;font-weight:600;cursor:pointer;">▼ Ver otras ligas ('+otherLeagues.length+')</button></div>' +
        '<div id="otherLeaguesSection" style="display:none;">'+otherHtml+'</div>';
    } else {
      leaguesEl.innerHTML = priorityHtml;
    }
  }

  // First render without odds
  renderLeagues({});

  // Then fetch odds for priority leagues in background
  var priorityLeagues = [140,39,135,78,61,262,2,143,48,137,529,66,3,848];
  var oddsCache = {};
  for(var i=0;i<data.leagues.length;i++) {
    var lid = data.leagues[i].id;
    if(priorityLeagues.indexOf(lid) >= 0) {
      (function(leagueId){
        api("/api/odds/by-league/"+leagueId).then(function(d){
          if(d && d.odds) {
            oddsCache[leagueId] = d.odds;
            renderLeagues(oddsCache);
          }
        });
      })(lid);
    }
  }
}

// Ticket builder from odds clicks
var ticketBuilderPicks = [];
function addToTicketBuilder(pick, home, away, odds, time, sport) {
  sport = sport || "futbol";
  var exists = ticketBuilderPicks.find(function(p){return p.pick===pick && p.home===home});
  if(exists) return;
  ticketBuilderPicks.push({pick:pick, match:home+" vs "+away, home:home, away:away, sport:sport, odds_decimal:odds, confidence_score:70, start_time:time});
  showTicketBuilder();
}

function showTicketBuilder() {
  var el = document.getElementById("ticketBuilderFloat");
  if(!el) {
    el = document.createElement("div");
    el.id = "ticketBuilderFloat";
    el.style.cssText = "position:fixed;bottom:20px;right:20px;background:var(--surface);border:2px solid var(--accent);border-radius:16px;padding:16px;width:320px;max-height:400px;overflow-y:auto;z-index:9999;box-shadow:0 8px 32px rgba(0,0,0,0.5);";
    document.body.appendChild(el);
  }
  var combined = 1;
  ticketBuilderPicks.forEach(function(p){combined *= p.odds_decimal});
  combined = Math.round(combined*100)/100;
  var h = '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;"><strong style="color:var(--accent);">\ud83c\udfab Ticket ('+ticketBuilderPicks.length+' picks)</strong><button onclick="document.getElementById(\'ticketBuilderFloat\').remove();ticketBuilderPicks=[]" style="background:none;border:none;color:var(--text2);cursor:pointer;font-size:18px;">\u2715</button></div>';
  ticketBuilderPicks.forEach(function(p,i){
    h += '<div style="display:flex;justify-content:space-between;padding:4px 0;border-bottom:1px solid var(--border);font-size:12px;"><div><strong>'+p.pick+'</strong><div style="color:var(--text2);font-size:11px;">'+p.match+'</div></div><div style="display:flex;align-items:center;gap:6px;"><span style="font-family:var(--mono);color:var(--accent);">@'+p.odds_decimal+'</span><button onclick="ticketBuilderPicks.splice('+i+',1);showTicketBuilder()" style="background:none;border:none;color:var(--danger);cursor:pointer;font-size:14px;">\u2715</button></div></div>';
  });
  h += '<div style="margin-top:10px;display:flex;justify-content:space-between;font-size:13px;"><span>Momio: <strong style="color:var(--accent);">@'+combined+'</strong></span><span>Retorno: <strong style="color:var(--accent);">$'+Math.round(100*combined)+'</strong></span></div>';
  h += '<button onclick="saveBuilderTicket()" style="width:100%;margin-top:10px;padding:12px;background:var(--accent);color:var(--bg);border:none;border-radius:8px;font-weight:700;cursor:pointer;">Guardar Ticket</button>';
  el.innerHTML = h;
}

async function saveBuilderTicket() {
  if(!ticketBuilderPicks.length) return;
  var resp = await fetch("/api/tickets/save",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({picks:ticketBuilderPicks,amount:100})}).then(function(r){return r.json()}).catch(function(){return null});
  if(resp && !resp.error) {
    ticketBuilderPicks = [];
    var el = document.getElementById("ticketBuilderFloat");
    if(el) el.remove();
    switchView("history");
  }
}

// ============ PICKS ============
async function loadPicks(){
  const el=document.getElementById("picksContent");
  const filterEl=document.getElementById("picksFilter");
  if(!el)return;
  el.innerHTML='<div class="loading"><div class="spinner"></div></div>';
  filterEl.innerHTML=LEAGUES.map(l=>`<button class="filter-btn ${l.key===activeLeague?'active':''}" onclick="activeLeague='${l.key}';loadPicks()">${l.name}</button>`).join("");
  const sport=activeLeague==="all"?"all":activeLeague;
  const data=await api(`/api/analysis/${sport}`);
  if(!data||!data.picks||!data.picks.length){el.innerHTML='<p style="color:var(--text2);text-align:center;padding:40px;">No hay picks disponibles</p>';return;}
  el.innerHTML=data.picks.map(p=>{
    const confClass=p.confidence==="alta"?"conf-alta":p.confidence==="media"?"conf-media":"conf-baja";
    const hlogo=teamLogoUrl(p.home);
    const alogo=teamLogoUrl(p.away);
    const maxProb=Math.max(p.home_prob,p.away_prob,p.draw_prob);
    return`<div class="analysis-card" style="cursor:pointer" onclick="openPickDetail(this)" data-home="${p.home}" data-away="${p.away}" data-time="${p.start_time}" data-sport="${p.sport}" data-pick="${p.pick}" data-odds="${p.odds_decimal}" data-prob="${p.probability}" data-conf="${p.confidence}"><div class="analysis-header"><div class="analysis-match">${hlogo?`<div class="team-logo"><img src="${hlogo}" onerror="this.parentElement.textContent='${p.home.substring(0,3).toUpperCase()}'"></div>`:""}${p.match}${alogo?`<div class="team-logo"><img src="${alogo}" onerror="this.parentElement.textContent='${p.away.substring(0,3).toUpperCase()}'"></div>`:""}</div><span class="conf-badge ${confClass}">${p.confidence}</span></div><div class="analysis-probs"><span class="prob-chip ${p.home_prob===maxProb?'highlight':''}">${p.home_prob}% ${p.home.split(' ').pop()}</span>${p.draw_prob?`<span class="prob-chip ${p.draw_prob===maxProb?'highlight':''}">E${p.draw_prob}%</span>`:""}<span class="prob-chip ${p.away_prob===maxProb?'highlight':''}">${p.away_prob}% ${p.away.split(' ').pop()}</span></div><div class="prob-bar-mini"><div class="prob-bar-fill" style="width:${p.home_prob}%;background:var(--accent)"></div>${p.draw_prob?`<div class="prob-bar-fill" style="width:${p.draw_prob}%;background:var(--text3)"></div>`:""}<div class="prob-bar-fill" style="width:${p.away_prob}%;background:var(--danger)"></div></div><div class="analysis-pick">PICK: ${p.pick} @ ${p.odds_decimal}</div><div class="analysis-odds">${p.sport.toUpperCase()} · ${new Date(p.start_time).toLocaleDateString("es-MX",{weekday:"short",day:"numeric",month:"short"})} ${new Date(p.start_time).toLocaleTimeString("es-MX",{hour:"2-digit",minute:"2-digit"})} · Prob: ${p.probability}%</div></div>`;
  }).join("");
}

// ============ MODEL DASHBOARD ============
let modelPeriod = "today";
let modelSportFilter = "all";

async function loadModelStats() {
  const el = document.getElementById("modelContent");
  if (!el) return;
  el.innerHTML = '<div class="loading"><div class="spinner"></div></div>';
  const data = await api("/api/model/stats/v2?period=" + modelPeriod);
  modelStats = data;
  if (!data) { el.innerHTML = '<p style="color:var(--text2);text-align:center;padding:40px;">Sin datos del modelo</p>'; return; }
  const o = data.overview || {};
  const cats = data.by_category || [];
  const recent = data.recent || [];
  const pc = o.profit_units >= 0 ? "var(--accent)" : "var(--danger)";
  const rc = o.roi >= 0 ? "var(--accent)" : "var(--danger)";
  const wc = o.win_rate >= 50 ? "var(--accent)" : o.win_rate > 0 ? "var(--danger)" : "var(--text2)";
  const periodLabel = modelPeriod === "today" ? "D\u00eda" : modelPeriod === "month" ? "Mes" : "Hist\u00f3rico";

  // Period tabs
  var periodTabs = '<div style="display:flex;justify-content:center;gap:4px;margin-bottom:20px;">';
  [{k:"all",l:"Hist\u00f3rico",i:"\uD83D\uDCCA"},{k:"today",l:"Hoy",i:"\u2600"},{k:"month",l:"Mes",i:"\uD83D\uDCC5"}].forEach(function(t) {
    periodTabs += '<button class="filter-btn ' + (t.k===modelPeriod?'active':'') + '" onclick="modelPeriod=\x27' + t.k + '\x27;loadModelStats()">' + t.i + ' ' + t.l + '</button>';
  });
  periodTabs += '</div>';

  // Date
  var dateStr = new Date().toLocaleDateString("es-MX",{weekday:"long",day:"numeric",month:"long",year:"numeric"});

  // Overview tiles
  var overviewHtml = '<div class="model-overview">' +
    '<div class="model-stat-big"><span class="model-stat-label">Profit del Modelo (' + periodLabel + ')</span><span class="model-stat-value" style="color:' + pc + '">' + (o.profit_units>0?'+':'') + (o.profit_units||0) + 'u</span></div>' +
    '<div class="model-stat-big"><span class="model-stat-label">ROI del Modelo (' + periodLabel + ')</span><span class="model-stat-value" style="color:' + rc + '">' + (o.roi>0?'+':'') + (o.roi||0) + '%</span></div>' +
    '<div class="model-stat-big"><span class="model-stat-label">Acierto del Modelo (' + periodLabel + ')</span><span class="model-stat-value" style="color:' + wc + '">' + (o.win_rate||0) + '%</span><span class="model-stat-sub">' + (o.won||0) + '/' + (o.resolved||0) + ' picks resueltos</span></div>' +
    '</div>';

  // Category tabs
  var catNames = {futbol:"F\u00fatbol",btts:"BTTS",corners:"C\u00f3rners",tarjetas:"Tarjetas",ganador:"Ganador",nba:"NBA",nfl:"NFL",nhl:"NHL",mlb:"MLB",otros:"Otros"};
  var catIcons = {futbol:"\u26BD",btts:"\uD83D\uDD04",corners:"\uD83D\uDEA9",tarjetas:"\uD83D\uDFE8",ganador:"\uD83C\uDFC6",nba:"\uD83C\uDFC0",nfl:"\uD83C\uDFC8",nhl:"\uD83C\uDFD2",mlb:"\u26BE",otros:"\uD83C\uDFAF"};

  // Category summary tabs (like FutIQ: Resumen, Goles, Ganador, Corners, Tarjetas, Parlays)
  var catTabsHtml = '<div style="display:flex;gap:2px;justify-content:center;margin-bottom:20px;overflow-x:auto;scrollbar-width:none;">';
  catTabsHtml += '<button class="filter-btn active">\u21BB Resumen</button>';
  cats.forEach(function(c) {
    catTabsHtml += '<button class="filter-btn">' + (catIcons[c.category]||"") + ' ' + (catNames[c.category]||c.category) + ' (' + c.total + ')</button>';
  });
  catTabsHtml += '</div>';

  // Category cards (Rendimiento del Dia/Mes/Historico)
  var catCardsHtml = '';
  if (cats.length) {
    catCardsHtml = '<h3 class="model-section-title">Rendimiento del ' + periodLabel + '</h3><div class="model-cats">';
    cats.forEach(function(c) {
      var icon = catIcons[c.category] || "\uD83C\uDFAF";
      var name = catNames[c.category] || c.category;
      var wrColor = c.win_rate >= 50 ? "var(--accent)" : "var(--danger)";
      var profitColor = c.profit >= 0 ? "var(--accent)" : "var(--danger)";
      catCardsHtml += '<div class="model-cat-card">' +
        '<div class="model-cat-header"><span class="model-cat-emoji">' + icon + '</span><span class="model-cat-name">' + name + '</span><span class="model-cat-rate" style="color:' + wrColor + '">' + c.win_rate + '%</span></div>' +
        '<div class="model-cat-detail"><span style="color:var(--accent)">\u2713 ' + c.won + '</span><span style="color:var(--danger)">\u2717 ' + c.lost + '</span><span>de ' + c.total + '</span></div>' +
        '<div class="model-cat-bottom">' +
          '<span>Cuota Prom. <strong>' + c.avg_odds + '</strong></span>' +
          '<span>ROI <strong style="color:' + (c.roi>=0?'var(--accent)':'var(--danger)') + '">' + (c.roi>0?'+':'') + c.roi + '%</strong></span>' +
          '<span>P&L <strong style="color:' + profitColor + '">' + (c.profit>0?'+':'') + c.profit + 'u</strong></span>' +
        '</div></div>';
    });
    catCardsHtml += '</div>';
  }

  // Sport filter tabs for picks table
  var sportFilters = [{k:"all",l:"Todos",i:"\uD83C\uDFAF"},{k:"futbol",l:"F\u00fatbol",i:"\u26BD"},{k:"nba",l:"NBA",i:"\uD83C\uDFC0"},{k:"nfl",l:"NFL",i:"\uD83C\uDFC8"},{k:"nhl",l:"NHL",i:"\uD83C\uDFD2"}];
  var sportFilterHtml = '<div style="display:flex;gap:4px;padding:0 24px 12px;overflow-x:auto;scrollbar-width:none;">';
  sportFilters.forEach(function(sf) {
    sportFilterHtml += '<button class="filter-btn ' + (sf.k===modelSportFilter?'active':'') + '" onclick="modelSportFilter=\x27' + sf.k + '\x27;loadModelStats()">' + sf.i + ' ' + sf.l + '</button>';
  });
  sportFilterHtml += '</div>';
  var filteredRecent = modelSportFilter === "all" ? recent : recent.filter(function(p) { return p.category === modelSportFilter; });

  // Recent picks table
  var recentHtml = sportFilterHtml;
  if (filteredRecent.length) {
    recentHtml += '<h3 class="model-section-title">\u00DAltimos ' + Math.min(filteredRecent.length,25) + ' picks' + (modelSportFilter!=="all"?' de '+modelSportFilter.toUpperCase():'') + '</h3>' +
    '<div style="overflow-x:auto;"><table style="width:100%;border-collapse:collapse;font-size:13px;"><thead><tr style="color:var(--text2);font-size:11px;text-transform:uppercase;"><th style="text-align:left;padding:8px;">Fecha</th><th style="text-align:left;padding:8px;">Partido</th><th style="text-align:left;padding:8px;">Pick</th><th style="text-align:center;padding:8px;">Score</th><th style="text-align:center;padding:8px;">Momio</th><th style="text-align:center;padding:8px;">Conf</th><th style="text-align:center;padding:8px;">Estado</th></tr></thead><tbody>';
    filteredRecent.slice(0,25).forEach(function(p) {
      var statusClass = p.status==="won"?"status-won":p.status==="lost"?"status-lost":"status-pending";
      var statusText = p.status==="won"?"\u2713 Ganado":p.status==="lost"?"\u2717 Perdido":"\u23F3 Pendiente";
      var dateStr2 = p.tracked_at ? new Date(p.tracked_at).toLocaleDateString("es-MX",{day:"numeric",month:"short"}) + " " + new Date(p.tracked_at).toLocaleTimeString("es-MX",{hour:"2-digit",minute:"2-digit"}) : "";
      recentHtml += '<tr style="border-bottom:1px solid var(--border);">' +
        '<td style="padding:8px;color:var(--text2);font-family:var(--mono);font-size:11px;">' + dateStr2 + '</td>' +
        '<td style="padding:8px;font-weight:600;">' + (p.match || (p.home + ' vs ' + p.away)) + '</td>' +
        '<td style="padding:8px;"><span style="background:var(--surface2);padding:2px 6px;border-radius:4px;font-size:11px;font-weight:600;">' + (p.category||'').toUpperCase() + '</span> ' + p.pick + '</td>' +
        '<td style="text-align:center;padding:8px;font-family:var(--mono);">' + (p.result||'-') + '</td>' +
        '<td style="text-align:center;padding:8px;font-family:var(--mono);color:var(--accent);">' + (p.odds_decimal||'-') + '</td>' +
        '<td style="text-align:center;padding:8px;font-family:var(--mono);">' + (p.probability||p.confidence||'-') + '</td>' +
        '<td style="text-align:center;padding:8px;"><span class="' + statusClass + '" style="font-size:11px;font-weight:700;padding:2px 8px;border-radius:5px;">' + statusText + '</span></td>' +
      '</tr>';
    });
    recentHtml += '</tbody></table></div>';
  }

  el.innerHTML = periodTabs +
    '<p style="text-align:center;color:var(--text2);font-size:13px;margin-bottom:16px;">' + dateStr + '</p>' +
    catTabsHtml +
    overviewHtml +
    catCardsHtml +
    recentHtml;
}

async function autoTrackPicks(){
  await api("/api/model/auto-track");
  await api("/api/model/resolve");
  await loadModelStats();
}

// ============ TICKET ============
async function autoGenerateTickets() {
  const el = document.getElementById("ticketContent");
  if (el) el.innerHTML = '<div class="loading"><div class="spinner"></div><p>Generando tickets por estrategia...</p></div>';
  const data = await fetch("/api/tickets/auto-generate", {method:"POST"}).then(r=>r.json()).catch(()=>null);
  if (!data || data.error) { if(el) el.innerHTML = '<p style="color:var(--text2);text-align:center;padding:40px;">' + (data?.error||data?.message||'Error') + '</p>'; return; }
  if (data.message) { if(el) el.innerHTML = '<p style="color:var(--text2);text-align:center;padding:20px;">' + data.message + '</p>'; loadHistory(); return; }
  var stratColors = {SEGURO:"var(--accent)",MODERADO:"var(--warning)",MIX:"var(--blue)",VALUE:"var(--danger)",GOLES:"#ff9f43",BTTS:"#a29bfe"};
  var html = '<div style="padding:0 24px;">';
  (data.tickets||[]).forEach(function(t) {
    var color = stratColors[t.strategy] || "var(--accent)";
    html += '<div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:18px;margin-bottom:12px;border-left:3px solid ' + color + ';">' +
      '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">' +
        '<div><span style="background:' + color + ';color:var(--bg);padding:3px 10px;border-radius:6px;font-weight:800;font-size:12px;">' + t.strategy + '</span>' +
        '<span style="margin-left:8px;font-size:12px;color:var(--text2);">' + t.strategy_desc + '</span></div>' +
        '<span style="font-family:var(--mono);font-weight:800;font-size:16px;color:' + color + ';">@ ' + t.combined_odds + '</span>' +
      '</div>';
    t.picks.forEach(function(p) {
      html += '<div style="display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid var(--border);font-size:13px;">' +
        '<div><strong>' + p.pick + '</strong><div style="font-size:11px;color:var(--text2);">' + p.match + ' \u00B7 ' + p.sport.toUpperCase() + '</div></div>' +
        '<span style="font-family:var(--mono);color:var(--accent);">@ ' + p.odds_decimal + '</span></div>';
    });
    html += '<div style="display:flex;justify-content:space-between;margin-top:10px;font-size:12px;color:var(--text2);">' +
      '<span>Apuesta: $' + t.amount + '</span>' +
      '<span style="color:var(--accent);font-weight:700;">Retorno: $' + Math.round(t.amount * t.combined_odds) + '</span></div></div>';
  });
  html += '</div>';
  if (el) el.innerHTML = html;
  loadHistory();
}

async function autoGenerateLeagueTickets(leagueId, leagueName, maxLegs) {
  leagueTicketMode=true;
  if(!maxLegs) maxLegs=4;
  var el = document.getElementById("ticketContent");
  if (el) el.innerHTML = '<div class="loading"><div class="spinner"></div><p>Generando tickets de ' + leagueName + '...</p></div>';
  var data = await fetch("/api/tickets/auto-generate-league", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({league_id: leagueId, league_name: leagueName, max_legs: maxLegs})
  }).then(function(r){return r.json()}).catch(function(){return null});
  if (!data || data.error) { if(el) el.innerHTML = '<p style="color:var(--text2);text-align:center;padding:40px;">' + (data&&data.error?data.error:'Error generando tickets') + '</p>'; return; }
  var html = '<div style="padding:0 24px;"><h3 style="color:var(--accent);margin-bottom:16px;">\ud83c\udfab Tickets ' + leagueName + ' (' + data.generated + ' generados)</h3>';
  var stratColors = {GANADOR:"var(--accent)",GOLES:"#ff9f43",BTTS:"#a29bfe",MIX:"var(--blue)"};
  (data.tickets||[]).forEach(function(t) {
    var stratBase = t.strategy.split(" ")[0];
    var color = stratColors[stratBase] || "var(--accent)";
    html += '<div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:18px;margin-bottom:12px;border-left:3px solid ' + color + ';">' +
      '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">' +
        '<div><span style="background:' + color + ';color:var(--bg);padding:3px 10px;border-radius:6px;font-weight:800;font-size:12px;">' + t.strategy + '</span>' +
        '<span style="margin-left:8px;font-size:12px;color:var(--text2);">' + t.strategy_desc + '</span></div>' +
        '<span style="font-family:var(--mono);font-weight:800;font-size:16px;color:' + color + ';">@ ' + t.combined_odds + '</span>' +
      '</div>';
    t.picks.forEach(function(p) {
      html += '<div style="display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid var(--border);font-size:13px;">' +
        '<div><strong>' + p.pick + '</strong><div style="font-size:11px;color:var(--text2);">' + p.match + '</div></div>' +
        '<span style="font-family:var(--mono);color:var(--accent);">@ ' + p.odds_decimal + '</span></div>';
    });
    html += '<div style="display:flex;justify-content:space-between;margin-top:10px;font-size:12px;color:var(--text2);">' +
      '<span>Apuesta: $' + t.amount + '</span>' +
      '<span style="color:var(--accent);font-weight:700;">Retorno: $' + Math.round(t.amount * t.combined_odds) + '</span></div></div>';
  });
  html += '</div>';
  if (el) el.innerHTML = html;
  loadHistory();
}

function showLeagueTicketOptions() {
  leagueTicketMode=true;
  var el = document.getElementById("ticketContent");
  var leagues = [
    {id: 143, name: "Copa del Rey", flag: "\ud83c\uddea\ud83c\uddf8"},
    {id: 140, name: "La Liga", flag: "\ud83c\uddea\ud83c\uddf8"},
    {id: 39, name: "Premier League", flag: "\ud83c\udff4"},
    {id: 135, name: "Serie A", flag: "\ud83c\uddee\ud83c\uddf9"},
    {id: 78, name: "Bundesliga", flag: "\ud83c\udde9\ud83c\uddea"},
    {id: 61, name: "Ligue 1", flag: "\ud83c\uddeb\ud83c\uddf7"},
    {id: 262, name: "Liga MX", flag: "\ud83c\uddf2\ud83c\uddfd"},
    {id: 2, name: "Champions League", flag: "\ud83c\udfc6"},
    {id: 48, name: "League Cup", flag: "\ud83c\udff4"},
    {id: 137, name: "Coppa Italia", flag: "\ud83c\uddee\ud83c\uddf9"},
    {id: 529, name: "DFB Pokal", flag: "\ud83c\udde9\ud83c\uddea"},
  ];
  var html = '<div style="padding:16px 24px;"><h3 style="color:var(--accent);margin-bottom:16px;">\u26bd Generar Tickets por Liga</h3>';
  html += '<p style="color:var(--text2);font-size:13px;margin-bottom:16px;">Selecciona una liga para generar tickets solo con los partidos de hoy de esa competicion:</p>';
  html += '<div style="margin-bottom:16px;"><label style="color:var(--text2);font-size:13px;margin-right:8px;">Patas del ticket:</label>';
  html += '<select id="league-legs" style="background:var(--surface);color:var(--text);border:1px solid var(--border);border-radius:6px;padding:6px 12px;font-size:14px;">';
  html += '<option value="2">2 patas</option><option value="3">3 patas</option><option value="4" selected>4 patas</option><option value="5">5 patas</option><option value="6">6 patas</option>';
  html += '</select></div>';
  html += '<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:10px;">';
  leagues.forEach(function(l) {
    html += '<button onclick="var legs=document.getElementById(\x27league-legs\x27)?document.getElementById(\x27league-legs\x27).value:4;switchView(\x27ticket\x27);autoGenerateLeagueTickets(' + l.id + ',\x27' + l.name + '\x27,legs)" ' +
      'style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:14px;cursor:pointer;text-align:left;transition:all .2s;" ' +
      'onmouseover="this.style.borderColor=\x27var(--accent)\x27" onmouseout="this.style.borderColor=\x27var(--border)\x27">' +
      '<span style="font-size:20px;">' + l.flag + '</span> ' +
      '<span style="color:var(--text);font-weight:600;font-size:14px;">' + l.name + '</span></button>';
  });
  html += '</div></div>';
  if (el) el.innerHTML = html;
}

async function generateTicket(){
  leagueTicketMode=false;
  const el=document.getElementById("ticketContent");
  if(!el)return;
  el.innerHTML='<div class="loading"><div class="spinner"></div></div>';
  const legs=document.getElementById("ticket-legs")?.value||3;
  const sport=document.getElementById("ticket-sport-filter")?.value||"all";
  const data=await api(`/api/ticket/generate?legs=${legs}&sport=${sport}`);
  allData.ticket=data;
  if(!data||!data.ticket||!data.ticket.picks.length){el.innerHTML='<p style="color:var(--text2);text-align:center;padding:40px;">No hay picks suficientes para generar ticket</p>';return;}
  const t=data.ticket;
  el.innerHTML=`<div class="ticket-box"><div class="ticket-head"><span class="ticket-title">Parlay ${t.legs} patas</span></div>${t.picks.map(p=>`<div class="ticket-item"><div><div class="ticket-pick-name">${p.pick}</div><div class="ticket-pick-match">${p.match} · ${p.sport.toUpperCase()}</div></div><span class="ticket-pick-odds">@ ${p.odds_decimal}</span></div>`).join("")}<div class="ticket-summary"><div><span class="ticket-label">Momio combinado</span></div><span class="ticket-combined">@ ${t.combined_odds}</span></div><div class="ticket-summary"><div><span class="ticket-label">Retorno por $100</span></div><span class="ticket-combined">$${t.potential_return_per_100}</span></div></div><p class="disclaimer">Basado en análisis estadístico. Apuesta responsablemente.</p>`;
}
async function saveCurrentTicket(){
  if(!allData.ticket?.ticket)return;
  const t=allData.ticket.ticket;
  const r=await fetch(`${API_BASE}/api/tickets/save`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({picks:t.picks,combined_odds:t.combined_odds,legs:t.legs,amount:100})});
  const d=await r.json();
  if(d.success)alert(d.message);
}

// ============ HISTORY ============
async function loadHistory(){
  const data=await api("/api/tickets");
  if(!data)return;
  const statsEl=document.getElementById("ticket-stats");
  const histEl=document.getElementById("ticket-history");
  const countEl=document.getElementById("history-count");
  const s=data.stats||{};
  if(countEl)countEl.textContent=data.tickets?.length||0;
  if(statsEl)statsEl.innerHTML=`<div class="stats-grid"><div class="stat-tile"><div class="stat-tile-val">$${data.budget||100}</div><div class="stat-tile-label">Presupuesto</div></div><div class="stat-tile"><div class="stat-tile-val ${s.profit>=0?'':'negative'}">${s.profit>=0?'+':''}$${s.profit||0}</div><div class="stat-tile-label">Ganancia</div></div><div class="stat-tile"><div class="stat-tile-val">${s.win_rate||0}%</div><div class="stat-tile-label">Win Rate</div></div><div class="stat-tile"><div class="stat-tile-val" style="color:var(--accent)">${s.wins||0}</div><div class="stat-tile-label">Ganados ✓</div></div><div class="stat-tile"><div class="stat-tile-val" style="color:var(--danger)">${s.losses||0}</div><div class="stat-tile-label">Perdidos ✗</div></div><div class="stat-tile"><div class="stat-tile-val ${s.roi>=0?'':'negative'}">${s.roi||0}%</div><div class="stat-tile-label">ROI</div></div><div class="stat-tile"><div class="stat-tile-val">${s.pending||0}</div><div class="stat-tile-label">Pendientes</div></div></div>`;
  if(histEl){
    if(!data.tickets?.length){histEl.innerHTML='<p style="color:var(--text2);text-align:center;padding:20px;">No hay tickets guardados.</p>';return;}
    histEl.innerHTML=data.tickets.slice().reverse().map(t=>{
      const sc=t.status==="won"?"status-won":t.status==="lost"?"status-lost":"status-pending";
      const stratBadge=t.strategy?'<span style="background:var(--accent-dim);color:var(--accent);padding:2px 6px;border-radius:4px;font-size:10px;margin-left:6px;">'+t.strategy+'</span>':'';
      const picksDetail=(t.picks||[]).map(p=>{
        const hasResult=!!p.result;
        const pickWon=p.won===true;
        const pickLost=p.won===false&&hasResult;
        const bgColor=pickWon?'rgba(0,212,170,0.08)':pickLost?'rgba(255,107,107,0.08)':'transparent';
        const borderL=pickWon?'3px solid var(--accent)':pickLost?'3px solid var(--danger)':'3px solid transparent';
        const statusIcon=pickWon?'<span style="color:var(--accent);font-weight:800;">✓</span>':pickLost?'<span style="color:var(--danger);font-weight:800;">✗</span>':'<span style="color:var(--text3);">⏳</span>';
        const resultHtml=hasResult?'<div style="font-size:11px;font-weight:700;color:'+(pickWon?'var(--accent)':'var(--danger)')+';margin-top:2px;">'+statusIcon+' Marcador: '+p.result+'</div>':'';
        return '<div style="display:flex;justify-content:space-between;padding:8px;font-size:12px;border-bottom:1px solid var(--border);background:'+bgColor+';border-left:'+borderL+';border-radius:4px;margin-bottom:2px;"><div><strong>'+(p.pick||"")+'</strong><div style="font-size:11px;color:var(--text2);">'+(p.match||(p.home+" vs "+p.away))+' · '+(p.sport||"").toUpperCase()+'</div>'+resultHtml+'</div><span style="font-family:var(--mono);color:'+(pickWon?'var(--accent)':pickLost?'var(--danger)':'var(--accent)')+';">@ '+(p.odds_decimal||"-")+'</span></div>';
      }).join("");
      return`<div class="history-card"><div class="history-header" style="cursor:pointer" onclick="toggleTicketDetail(${t.id})"><span class="history-id">Ticket #${t.id}${stratBadge}</span><span class="history-status ${sc}">${t.status.toUpperCase()}</span></div><div class="history-picks">${(t.picks||[]).map(p=>{const icon=p.won===true?'<span style="color:var(--accent);">✓</span>':p.won===false&&p.result?'<span style="color:var(--danger);">✗</span>':'';return icon+(p.pick||p.match)}).join(" · ")}</div><div id="ticket-detail-${t.id}" style="display:none;margin-top:10px;padding-top:10px;border-top:1px solid var(--border);">${picksDetail}<div style="margin-top:8px;display:flex;justify-content:space-between;font-size:13px;"><span style="color:var(--text2);">Momio combinado</span><span style="font-family:var(--mono);font-weight:800;color:var(--accent);">@ ${t.combined_odds||"-"}</span></div><div style="display:flex;justify-content:space-between;font-size:13px;"><span style="color:var(--text2);">Retorno potencial</span><span style="font-family:var(--mono);font-weight:800;color:var(--accent);">$${t.combined_odds?Math.round(t.amount*t.combined_odds):0}</span></div></div><div class="history-bottom"><span>$${t.amount} apostado · Momio @ ${t.combined_odds||'-'}</span><span style="font-family:var(--mono);font-weight:700;color:${t.payout?'var(--accent)':'var(--text2)'}">$${t.payout||0}</span></div>${t.status==="pending"?`<div class="history-actions" style="margin-top:8px"><button class="btn-sm" onclick="event.stopPropagation();resolveTicket(${t.id},'won')">✓ Ganó</button><button class="btn-sm" onclick="event.stopPropagation();resolveTicket(${t.id},'lost')">✗ Perdió</button><button class="btn-sm" onclick="event.stopPropagation();deleteTicket(${t.id})">🗑️</button></div>`:""}</div>`;
    }).join("");
  }
}
async function resolveTicket(id,status){
  await fetch(`${API_BASE}/api/tickets/${id}/result`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({status})});
  loadHistory();
}
async function deleteTicket(id){
  await fetch(`${API_BASE}/api/tickets/${id}/delete`,{method:"POST"});
  loadHistory();
}

// ============ SPORT VIEWS (NBA, NFL) ============
async function loadSportView(sport){
  const liveEl=document.getElementById(sport+"Live");
  const upEl=document.getElementById(sport+"Upcoming");
  if(liveEl){
    liveEl.innerHTML='<div class="loading"><div class="spinner"></div></div>';
    const live=await api("/api/live/all");
    const games=(live?.games||[]).filter(g=>g.sport===sport);
    if(games.length){
      liveEl.innerHTML=games.map(x=>{
        const ht=x.period==="HT";
        const st=ht?"MEDIO TIEMPO":`${x.period} ${x.clock}`;
        const sc=ht?"st-ht":"st-live";
        return`<div class="card live"><div class="card-meta"><span class="card-league">${x.sport.toUpperCase()}${x.league?' - '+x.league:''}</span><span class="card-status ${sc}">${!ht?'<span class="live-dot"></span> ':''}${st}</span></div><div class="matchup"><div class="team">${logoHtml(x.sport,x.home,x.homeLogo)}<div class="team-name">${x.homeFull||x.home}</div></div><div class="score"><span class="score-num">${x.homeScore}</span><span class="score-sep">-</span><span class="score-num">${x.awayScore}</span></div><div class="team">${logoHtml(x.sport,x.away,x.awayLogo)}<div class="team-name">${x.awayFull||x.away}</div></div></div></div>`;
      }).join("");
    }else{liveEl.innerHTML='<p style="color:var(--text2);text-align:center;padding:20px;">No hay partidos en vivo</p>';}
  }
  if(upEl){
    upEl.innerHTML='<div class="loading"><div class="spinner"></div></div>';
    const odds=await api(`/api/odds/${sport}`);
    if(odds?.games?.length){
      upEl.innerHTML=odds.games.map(g=>{
        const time=new Date(g.start_time).toLocaleDateString("es-MX",{weekday:"short",day:"numeric",month:"short"})+" "+new Date(g.start_time).toLocaleTimeString("es-MX",{hour:"2-digit",minute:"2-digit"});
        const hName=g.home.replace(/'/g,"\\'");
        const aName=g.away.replace(/'/g,"\\'");
        let oddsHtml="";
        if(g.bookmakers?.length){
          const bk=g.bookmakers[0];
          // H2H moneyline
          const h2h=bk.markets?.h2h?.outcomes||[];
          // Totals (over/under)
          const totals=bk.markets?.totals?.outcomes||[];
          // Spreads (handicap)
          const spreads=bk.markets?.spreads?.outcomes||[];
          // Convert American odds to decimal for ticket builder
          function amToDec(am){
            if(!am||am===0)return 0;
            return am>0?Math.round((am/100+1)*100)/100:Math.round((100/Math.abs(am)+1)*100)/100;
          }
          // Find home/away from h2h
          let homeOdds=null,awayOdds=null;
          h2h.forEach(function(o){
            if(o.name===g.home)homeOdds=o;
            else if(o.name===g.away)awayOdds=o;
          });
          // Build clickable odds buttons
          oddsHtml='<div class="cal-odds sport-odds">';
          if(homeOdds){
            oddsHtml+='<button class="odds-btn" onclick="event.stopPropagation();addToTicketBuilder(\'Gana '+hName+'\',\''+hName+'\',\''+aName+'\','+amToDec(homeOdds.price)+',\''+g.start_time+'\',\''+sport+'\')" title="'+g.home+'"><span class="odds-label">'+g.home.split(" ").pop().substring(0,8)+'</span><span class="odds-val">'+(homeOdds.price>0?'+':'')+homeOdds.price+'</span></button>';
          }
          if(awayOdds){
            oddsHtml+='<button class="odds-btn" onclick="event.stopPropagation();addToTicketBuilder(\'Gana '+aName+'\',\''+hName+'\',\''+aName+'\','+amToDec(awayOdds.price)+',\''+g.start_time+'\',\''+sport+'\')" title="'+g.away+'"><span class="odds-label">'+g.away.split(" ").pop().substring(0,8)+'</span><span class="odds-val">'+(awayOdds.price>0?'+':'')+awayOdds.price+'</span></button>';
          }
          // Spreads
          spreads.forEach(function(s){
            if(s.name===g.home&&s.point!=null){
              oddsHtml+='<button class="odds-btn odds-sp" onclick="event.stopPropagation();addToTicketBuilder(\''+hName+' '+(s.point>0?'+':'')+s.point+'\',\''+hName+'\',\''+aName+'\','+amToDec(s.price)+',\''+g.start_time+'\',\''+sport+'\')" title="Spread '+g.home+'"><span class="odds-label">'+(s.point>0?'+':'')+s.point+'</span><span class="odds-val">'+(s.price>0?'+':'')+s.price+'</span></button>';
            }
            if(s.name===g.away&&s.point!=null){
              oddsHtml+='<button class="odds-btn odds-sp" onclick="event.stopPropagation();addToTicketBuilder(\''+aName+' '+(s.point>0?'+':'')+s.point+'\',\''+hName+'\',\''+aName+'\','+amToDec(s.price)+',\''+g.start_time+'\',\''+sport+'\')" title="Spread '+g.away+'"><span class="odds-label">'+(s.point>0?'+':'')+s.point+'</span><span class="odds-val">'+(s.price>0?'+':'')+s.price+'</span></button>';
            }
          });
          // Totals
          totals.forEach(function(t){
            if(t.name==="Over"&&t.point!=null){
              oddsHtml+='<button class="odds-btn odds-ou" onclick="event.stopPropagation();addToTicketBuilder(\'Over '+t.point+'\',\''+hName+'\',\''+aName+'\','+amToDec(t.price)+',\''+g.start_time+'\',\''+sport+'\')" title="Over '+t.point+'"><span class="odds-label">O'+t.point+'</span><span class="odds-val">'+(t.price>0?'+':'')+t.price+'</span></button>';
            }
            if(t.name==="Under"&&t.point!=null){
              oddsHtml+='<button class="odds-btn odds-ou" onclick="event.stopPropagation();addToTicketBuilder(\'Under '+t.point+'\',\''+hName+'\',\''+aName+'\','+amToDec(t.price)+',\''+g.start_time+'\',\''+sport+'\')" title="Under '+t.point+'"><span class="odds-label">U'+t.point+'</span><span class="odds-val">'+(t.price>0?'+':'')+t.price+'</span></button>';
            }
          });
          oddsHtml+='</div>';
        }
        return`<div class="upcoming-card" style="cursor:pointer" onclick="openSportMatchDetail('${g.id}','${hName}','${aName}','${g.start_time}','${sport}')"><div class="upcoming-top"><span class="upcoming-time">${time}</span><span class="upcoming-sport">${sport.toUpperCase()}</span></div><div class="upcoming-teams"><span class="upcoming-team">${logoHtml(sport,g.home.substring(0,3).toUpperCase(),null,g.home)}${g.home}</span><span class="upcoming-vs">VS</span><span class="upcoming-team">${g.away}${logoHtml(sport,g.away.substring(0,3).toUpperCase(),null,g.away)}</span></div>${oddsHtml}</div>`;
      }).join("");
    }else{upEl.innerHTML='<p style="color:var(--text2);text-align:center;padding:20px;">No hay partidos próximos</p>';}
  }
}

// ============ SENALES & VALUE BETS ============
let smartPicksTab = "goles";

async function loadSenales() {
  const el = document.getElementById("senalesContent");
  if (!el) return;
  el.innerHTML = '<div class="loading"><div class="spinner"></div><p>Analizando partidos de hoy...</p></div>';
  const data = await api("/api/picks/smart");
  if (!data || !data.picks) {
    el.innerHTML = '<p style="color:var(--text2);text-align:center;padding:40px;">No hay señales disponibles</p>';
    return;
  }
  window._smartPicks = data;
  renderSmartPicks();
}

function renderSmartPicks() {
  const el = document.getElementById("senalesContent");
  const data = window._smartPicks;
  if (!el || !data) return;
  const s = data.summary || {};
  const cats = [
    {key:"goles",label:"Goles",icon:"\u26BD",count:s.goles||0},
    {key:"btts",label:"BTTS",icon:"\uD83D\uDD04",count:s.btts||0},
    {key:"corners",label:"C\u00F3rners",icon:"\uD83D\uDEA9",count:s.corners||0},
    {key:"tarjetas",label:"Tarjetas",icon:"\uD83D\uDFE8",count:s.tarjetas||0},
    {key:"ganador",label:"Ganador",icon:"\uD83C\uDFC6",count:s.ganador||0},
  ];
  const tabsHtml = cats.map(function(c) {
    return '<button class="filter-btn ' + (c.key===smartPicksTab?'active':'') + '" onclick="smartPicksTab=\x27' + c.key + '\x27;renderSmartPicks()">' + c.icon + ' ' + c.label + ' (' + c.count + ')</button>';
  }).join("");

  const picks = (data.picks[smartPicksTab]) || [];
  var cardsHtml = "";
  if (picks.length) {
    cardsHtml = picks.map(function(p) {
      var color = p.model_pct >= 75 ? 'var(--accent)' : p.model_pct >= 50 ? 'var(--warning)' : 'var(--danger)';
      var timeStr = p.time ? new Date(p.time).toLocaleTimeString("es-MX",{hour:"2-digit",minute:"2-digit"}) : "";
      return '<div class="analysis-card">' +
        '<div class="analysis-header">' +
          '<div class="analysis-match">' +
            (p.home_logo ? '<img src="' + p.home_logo + '" style="width:24px;height:24px;margin-right:6px" onerror="this.style.display=&quot;none&quot;">' : '') +
            p.match +
            (p.away_logo ? '<img src="' + p.away_logo + '" style="width:24px;height:24px;margin-left:6px" onerror="this.style.display=&quot;none&quot;">' : '') +
          '</div>' +
          '<span class="conf-badge conf-' + p.confidence + '">' + p.confidence + '</span>' +
        '</div>' +
        '<div style="display:flex;justify-content:space-between;align-items:center;margin:10px 0;">' +
          '<div class="analysis-pick" style="margin:0;">' + p.pick + '</div>' +
          '<div style="background:' + color + ';color:var(--bg);padding:6px 14px;border-radius:8px;font-weight:800;font-family:var(--mono);font-size:16px;">' + p.model_pct + '%</div>' +
        '</div>' +
        '<div style="display:flex;gap:12px;font-size:12px;color:var(--text2);flex-wrap:wrap;">' +
          '<span>Esperado: ' + p.expected + '</span>' +
          '<span>' + p.league + '</span>' +
          '<span>' + timeStr + '</span>' +
        '</div>' +
      '</div>';
    }).join("");
  } else {
    cardsHtml = '<p style="color:var(--text2);text-align:center;padding:40px;">No hay picks de ' + smartPicksTab + ' para hoy</p>';
  }

  var summaryHtml = cats.map(function(c) {
    return '<div><div style="font-size:20px;">' + c.icon + '</div><div style="font-family:var(--mono);font-weight:800;font-size:18px;color:var(--accent);">' + c.count + '</div><div style="font-size:11px;color:var(--text2);">' + c.label + '</div></div>';
  }).join("");

  el.innerHTML = '<div style="display:flex;gap:4px;padding-bottom:16px;overflow-x:auto;scrollbar-width:none;">' + tabsHtml + '</div>' +
    '<div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:14px;margin-bottom:16px;display:flex;justify-content:space-around;text-align:center;">' + summaryHtml + '</div>' +
    cardsHtml;
}

async function loadValueBets(){
  const el=document.getElementById("valueBetsContent");
  if(!el)return;
  el.innerHTML='<div class="loading"><div class="spinner"></div></div>';
  const data=await api("/api/analysis/all");
  if(!data?.picks?.length){el.innerHTML='<p style="color:var(--text2);text-align:center;padding:40px;">No hay value bets</p>';return;}
  // Value = high probability + decent odds
  const value=data.picks.filter(p=>p.probability>=60&&p.odds_decimal>=1.3).sort((a,b)=>(b.probability*b.odds_decimal)-(a.probability*a.odds_decimal));
  if(!value.length){el.innerHTML='<p style="color:var(--text2);text-align:center;padding:40px;">No hay value bets disponibles</p>';return;}
  el.innerHTML=value.map(p=>{
    const ev=((p.probability/100)*p.odds_decimal-1)*100;
    return`<div class="analysis-card" style="cursor:pointer" onclick="openPickDetail(this)" data-home="${p.home}" data-away="${p.away}" data-time="${p.start_time}" data-sport="${p.sport}" data-pick="${p.pick}" data-odds="${p.odds_decimal}" data-prob="${p.probability}" data-conf="${p.confidence}"><div class="analysis-header"><span class="analysis-match">${p.match}</span><span class="badge badge-green">EV +${ev.toFixed(1)}%</span></div><div class="analysis-pick">${p.pick} @ ${p.odds_decimal}</div><div class="analysis-probs"><span class="prob-chip highlight">${p.probability}% prob real</span><span class="prob-chip">Momio implica ${(100/p.odds_decimal).toFixed(1)}%</span><span class="prob-chip" style="color:var(--accent)">Edge: +${(p.probability-(100/p.odds_decimal)).toFixed(1)}%</span></div><div class="analysis-odds">${p.sport.toUpperCase()} · ${p.confidence.toUpperCase()} · ${new Date(p.start_time).toLocaleDateString("es-MX",{weekday:"short",day:"numeric",month:"short"})}</div></div>`;
  }).join("");
}

// ============ STANDINGS ============
let activeStandingsLeague="laliga";
async function loadStandings(){
  const filterEl=document.getElementById("standingsFilter");
  const el=document.getElementById("standingsContent");
  if(!filterEl||!el)return;
  const leagues=["laliga","premier","seriea","ligamx","champions","bundesliga"];
  filterEl.innerHTML=leagues.map(l=>`<button class="filter-btn ${l===activeStandingsLeague?'active':''}" onclick="activeStandingsLeague='${l}';loadStandings()">${LEAGUES.find(x=>x.key===l)?.name||l}</button>`).join("");
  el.innerHTML='<div class="loading"><div class="spinner"></div></div>';
  const data=await api(`/api/football/standings/${activeStandingsLeague}`);
  if(!data?.standings?.length){el.innerHTML='<p style="color:var(--text2);text-align:center;padding:40px;">No hay standings disponibles</p>';return;}
  el.innerHTML=`<div style="padding:0 24px;overflow-x:auto"><table style="width:100%;border-collapse:collapse;font-size:13px;"><thead><tr style="color:var(--text2);font-size:11px;text-transform:uppercase;border-bottom:1px solid var(--border);"><th style="text-align:left;padding:8px 10px;">#</th><th style="text-align:left;padding:8px;">Equipo</th><th style="padding:8px;">PJ</th><th style="padding:8px;">G</th><th style="padding:8px;">E</th><th style="padding:8px;">P</th><th style="padding:8px;">Pts</th><th style="padding:8px;">Forma</th></tr></thead><tbody>${data.standings.map(t=>`<tr style="border-bottom:1px solid var(--border);"><td style="padding:8px 10px;font-family:var(--mono);color:var(--text2);">${t.rank}</td><td style="padding:8px;font-weight:600;">${t.team}</td><td style="padding:8px;text-align:center;color:var(--text2);">${t.played}</td><td style="padding:8px;text-align:center;color:var(--win);">${t.won}</td><td style="padding:8px;text-align:center;color:var(--text2);">${t.drawn}</td><td style="padding:8px;text-align:center;color:var(--loss);">${t.lost}</td><td style="padding:8px;text-align:center;font-weight:800;font-family:var(--mono);">${t.points}</td><td style="padding:8px;">${(t.form||"").split("").map(f=>f==="W"?'<span style="color:var(--win)">●</span>':f==="L"?'<span style="color:var(--loss)">●</span>':'<span style="color:var(--text3)">●</span>').join("")}</td></tr>`).join("")}</tbody></table></div>`;
}

// ============ USAGE ============
async function loadUsage(){
  const el=document.getElementById("usageContent");
  if(!el)return;
  const data=await api("/api/usage");
  if(!data){el.innerHTML='<p style="color:var(--text2);text-align:center;padding:40px;">No disponible</p>';return;}
  el.innerHTML=`<div class="stats-grid"><div class="stat-tile"><div class="stat-tile-val">${data.odds_api||0}</div><div class="stat-tile-label">The Odds API</div></div><div class="stat-tile"><div class="stat-tile-val">${data.sports_api||0}</div><div class="stat-tile-label">API-Sports</div></div></div>`;
}

// ============ REFRESH ALL ============
async function refreshAll(){
  if(activeView==="home")loadCalendar();
  else if(activeView==="picks")loadPicks();
  else if(activeView==="model")loadModelStats();
  else if(activeView==="ticket"){ if(!leagueTicketMode) generateTicket(); }
  else if(activeView==="history")loadHistory();
  else if(activeView==="nba"||activeView==="nfl")loadSportView(activeView);
  else if(activeView==="futbol-partidos")loadCalendar("futbol");
}


function toggleTicketDetail(id) {
  var el = document.getElementById("ticket-detail-" + id);
  if (el) el.style.display = el.style.display === "none" ? "block" : "none";
}

// ============ INIT ============
// ============ FILTER BY LEAGUE (sidebar shortcuts) ============
let filteredLeagueId = null;
function filterCalendarLeague(leagueId) {
  filteredLeagueId = leagueId;
  switchView("futbol-partidos");
  // After loading, highlight only that league
  setTimeout(() => {
    const leagues = document.querySelectorAll("#futbolLeagues .cal-league");
    leagues.forEach(el => {
      const header = el.querySelector(".cal-league-name");
      // Show all but collapse non-matching
      el.classList.remove("collapsed");
    });
    // Scroll to view
    if (filteredLeagueId) {
      filteredLeagueId = null; // Reset for next time
    }
  }, 1500);
}


function toggleTicketDetail(id) {
  var el = document.getElementById("ticket-detail-" + id);
  if (el) el.style.display = el.style.display === "none" ? "block" : "none";
}

// ============ INIT ============
updateClock();
setInterval(updateClock,1000);
switchView("home");

// Auto-track picks every 10 minutes
setInterval(async () => {
  await fetch("/api/model/auto-track", {method:"POST"}).catch(()=>{});
  await fetch("/api/model/resolve", {method:"POST"}).catch(()=>{});
  console.log("[BetIQ] Picks auto-tracked & resolved");
}, 600000);

// Track on first load after 5 seconds
setTimeout(async () => {
  await fetch("/api/model/auto-track", {method:"POST"}).catch(()=>{});
  await fetch("/api/model/resolve", {method:"POST"}).catch(()=>{});
  console.log("[BetIQ] Initial picks tracked");
}, 5000);

// ============ MATCH DETAIL PANEL ============

function openPickDetail(el) {
  var home = el.dataset.home;
  var away = el.dataset.away;
  var time = el.dataset.time;
  var sport = el.dataset.sport;
  var pick = el.dataset.pick;
  var odds = el.dataset.odds;
  var prob = el.dataset.prob;
  var conf = el.dataset.conf;
  var homeLogo = teamLogoUrl(home) || "";
  var awayLogo = teamLogoUrl(away) || "";
  var footballSports = ["laliga","premier","seriea","ligamx","champions","copadelrey","bundesliga","copaitalia","ligue1","carabao","dfbpokal","championship","portugal","saudi"];
  if (footballSports.indexOf(sport) >= 0) {
    openMatchDetail(home, away, homeLogo, awayLogo, time, "NS", null, null, sport.toUpperCase(), "");
    return;
  }
  var overlay = document.getElementById("match-detail-overlay");
  if (!overlay) return;
  overlay.style.display = "flex";
  var timeStr = time ? new Date(time).toLocaleTimeString("es-MX",{hour:"2-digit",minute:"2-digit"}) : "";
  var dateStr = time ? new Date(time).toLocaleDateString("es-MX",{weekday:"short",day:"numeric",month:"short"}) : "";
  var confColor = conf==="alta" ? "var(--accent)" : "var(--warning)";
  var h = '<div class="match-detail-panel">';
  h += '<button class="match-detail-close" onclick="document.getElementById(\x27match-detail-overlay\x27).style.display=\x27none\x27">✕</button>';
  h += '<div class="match-hero">';
  h += '<div class="match-hero-team">';
  if(homeLogo) h += '<img src="'+homeLogo+'" class="match-hero-logo" onerror="this.style.display=\x27none\x27">';
  h += '<span class="match-hero-name">'+home+'</span></div>';
  h += '<div class="match-hero-center"><div class="match-hero-time">'+timeStr+'</div><div class="match-hero-time-label">'+dateStr+'</div></div>';
  h += '<div class="match-hero-team">';
  if(awayLogo) h += '<img src="'+awayLogo+'" class="match-hero-logo" onerror="this.style.display=\x27none\x27">';
  h += '<span class="match-hero-name">'+away+'</span></div></div>';
  h += '<div style="padding:20px;">';
  h += '<div style="background:var(--surface);border-radius:12px;padding:16px;margin-bottom:12px;">';
  h += '<h3 style="color:var(--accent);margin-bottom:12px;">⚡ Prediccion IA</h3>';
  h += '<div style="display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px solid var(--border);"><span style="color:var(--text2);">Pick sugerido</span><strong style="color:var(--accent);">'+pick+'</strong></div>';
  h += '<div style="display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px solid var(--border);"><span style="color:var(--text2);">Momio</span><strong>@ '+odds+'</strong></div>';
  h += '<div style="display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px solid var(--border);"><span style="color:var(--text2);">Probabilidad</span><strong>'+prob+'%</strong></div>';
  h += '<div style="display:flex;justify-content:space-between;padding:8px 0;"><span style="color:var(--text2);">Confianza</span><strong style="color:'+confColor+';">'+conf.toUpperCase()+'</strong></div>';
  h += '</div>';
  h += '<button onclick="savePickAsTicket(\x27'+home.replace(/'/g,"")+'\x27,\x27'+away.replace(/'/g,"")+'\x27,\x27'+pick.replace(/'/g,"")+'\x27,'+odds+',\x27'+sport+'\x27,\x27'+time+'\x27,'+prob+')" style="width:100%;padding:14px;background:var(--accent);color:var(--bg);border:none;border-radius:10px;font-weight:700;cursor:pointer;font-size:15px;">🎫 Guardar como Ticket</button>';
  h += '</div></div>';
  overlay.innerHTML = h;
}

async function saveMatchPickAsTicket(pick, home, away) {
  var info = window._matchInfo || {};
  // Map league display name to sport key for auto-resolver
  var leagueToKey = {"LA LIGA":"laliga","LALIGA":"laliga","PREMIER":"premier","PREMIER LEAGUE":"premier","SERIE A":"seriea","BUNDESLIGA":"bundesliga","LIGUE 1":"ligue1","LIGA MX":"ligamx","CHAMPIONS":"champions","CHAMPIONS LEAGUE":"champions","UEFA CHAMPIONS LEAGUE":"champions","COPA DEL REY":"copadelrey","CARABAO":"carabao","CARABAO CUP":"carabao","COPPA ITALIA":"copaitalia","COPA ITALIA":"copaitalia","DFB POKAL":"dfbpokal","CHAMPIONSHIP":"championship","EFL CHAMPIONSHIP":"championship","PORTUGAL":"portugal","PRIMEIRA LIGA":"portugal","LIGA PORTUGAL":"portugal","SAUDI":"saudi","SAUDI PRO LEAGUE":"saudi","ROSHN SAUDI LEAGUE":"saudi","NFL":"nfl","NBA":"nba","NHL":"nhl","MLS":"mls"};
  var sportKey = leagueToKey[(info.league||"").toUpperCase()] || info.league || "futbol";
  var resp = await fetch("/api/tickets/save", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({
      picks: [{pick: pick, match: home + " vs " + away, home: home, away: away, sport: sportKey, odds_decimal: 1.5, confidence_score: 70, start_time: info.time || ""}],
      amount: 100
    })
  }).then(function(r){return r.json()}).catch(function(){return null});
  if (resp && !resp.error) {
    var overlay = document.getElementById("match-detail-overlay");
    if (overlay) overlay.style.display = "none";
    document.body.style.overflow = "";
    switchView("history");
  }
}

async function savePickAsTicket(home, away, pick, odds, sport, time, prob) {
  var resp = await fetch("/api/tickets/save", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({
      picks: [{pick: pick, match: home + " vs " + away, home: home, away: away, sport: sport, odds_decimal: odds, confidence_score: prob, start_time: time}],
      amount: 100
    })
  }).then(function(r){return r.json()}).catch(function(){return null});
  if (resp && !resp.error) {
    document.getElementById("match-detail-overlay").style.display = "none";
    switchView("history");
  }
}

let matchDetailTab = "predicciones";

async function openMatchDetail(homeName, awayName, homeLogo, awayLogo, time, status, homeGoals, awayGoals, league, country) {
  matchDetailTab = "predicciones";
  const isLive = ["1H","2H","HT","ET","BT","P","LIVE"].includes(status);
  const isFin = ["FT","AET","PEN"].includes(status);
  const timeStr = time ? new Date(time).toLocaleTimeString("es-MX",{hour:"2-digit",minute:"2-digit"}) : "";
  const dateStr = time ? new Date(time).toLocaleDateString("es-MX",{day:"numeric",month:"short",year:"numeric"}) : "";

  let centerHtml;
  if (isLive) {
    centerHtml = `<div class="match-hero-score">${homeGoals??0} - ${awayGoals??0}</div><div class="match-hero-time-label" style="color:var(--accent)">EN VIVO</div>`;
  } else if (isFin) {
    centerHtml = `<div class="match-hero-score">${homeGoals??0} - ${awayGoals??0}</div><div class="match-hero-time-label">Final</div>`;
  } else {
    centerHtml = `<div class="match-hero-time">${timeStr}</div><div class="match-hero-time-label">Hora local</div>`;
  }

  const statusText = isFin ? "Finalizado" : isLive ? "En Vivo" : "Programado";

  const overlay = document.createElement("div");
  overlay.className = "match-overlay";
  overlay.id = "matchOverlay";
  overlay.onclick = (e) => { if(e.target === overlay) closeMatchDetail(); };
  overlay.innerHTML = `
    <div class="match-panel">
      <button class="match-close" onclick="closeMatchDetail()">✕</button>
      <div class="match-hero">
        <div class="match-hero-status">${statusText}</div>
        <div class="match-hero-teams">
          <div class="match-hero-team">
            ${homeLogo ? `<img src="${homeLogo}" onerror="this.style.display='none'">` : `<div style="width:72px;height:72px;display:flex;align-items:center;justify-content:center;font-size:24px;font-weight:800;color:var(--text2);margin:0 auto 8px">${homeName.substring(0,3).toUpperCase()}</div>`}
            <div class="match-hero-team-name">${homeName}</div>
            <div class="match-hero-team-role">Local</div>
          </div>
          <div class="match-hero-center">${centerHtml}</div>
          <div class="match-hero-team">
            ${awayLogo ? `<img src="${awayLogo}" onerror="this.style.display='none'">` : `<div style="width:72px;height:72px;display:flex;align-items:center;justify-content:center;font-size:24px;font-weight:800;color:var(--text2);margin:0 auto 8px">${awayName.substring(0,3).toUpperCase()}</div>`}
            <div class="match-hero-team-name">${awayName}</div>
            <div class="match-hero-team-role">Visitante</div>
          </div>
        </div>
      </div>
      <div class="match-info-bar">
        <span class="match-info-item">📅 ${dateStr}</span>
        <span class="match-info-item">⏰ ${timeStr}</span>
        ${league ? `<span class="match-info-item">🏆 ${league}</span>` : ''}
      </div>
      <div class="match-tabs" id="matchTabs">
        <button class="match-tab active" onclick="switchMatchTab('predicciones')">🔮 Predicciones</button>
        <button class="match-tab" onclick="switchMatchTab('general')">📊 General</button>
        <button class="match-tab" onclick="switchMatchTab('goles')">⚽ Goles</button>
        <button class="match-tab" onclick="switchMatchTab('tarjetas')">🟨 Tarjetas</button>
        <button class="match-tab" onclick="switchMatchTab('corners')">🚩 Córners</button>
        <button class="match-tab" onclick="switchMatchTab('remates')">🎯 Remates</button>
        <button class="match-tab" onclick="switchMatchTab('h2h')">⚔️ H2H</button>
      </div>
      <div class="match-content" id="matchContent">
        <div class="loading"><div class="spinner"></div></div>
      </div>
    </div>
  `;
  document.body.appendChild(overlay);
  document.body.style.overflow = "hidden";

  // Fetch stats
  const stats = await api(`/api/match/stats/${encodeURIComponent(homeName)}/${encodeURIComponent(awayName)}`);
  if (stats) {
    window._matchStats = stats;
    window._matchInfo = {home: homeName, away: awayName, time: time, league: league, homeLogo: homeLogo, awayLogo: awayLogo};
    renderMatchTab("predicciones");
  } else {
    document.getElementById("matchContent").innerHTML = '<p style="color:var(--text2);text-align:center;padding:30px;">No hay estadísticas disponibles para este partido.</p>';
  }
}

function closeMatchDetail() {
  const overlay = document.getElementById("matchOverlay");
  if (overlay) overlay.remove();
  document.body.style.overflow = "";
}

function switchMatchTab(tab) {
  matchDetailTab = tab;
  document.querySelectorAll(".match-tab").forEach(t => t.classList.remove("active"));
  event.target.classList.add("active");
  renderMatchTab(tab);
}

function renderMatchTab(tab) {
  const el = document.getElementById("matchContent");
  const s = window._matchStats;
  if (!el || !s) return;

  const h = s.home || {};
  const a = s.away || {};
  const ha = h.avg || {};
  const aa = a.avg || {};
  const h2h = s.h2h || {};

  function statRow(label, hv, av) {
    const max = Math.max(hv, av, 1);
    const hPct = (hv / max * 100).toFixed(0);
    const aPct = (av / max * 100).toFixed(0);
    return `<div class="match-stat-row">
      <span class="match-stat-val ${hv>=av?'hi':''}">${hv}</span>
      <div class="match-stat-bar-wrap"><div style="display:flex;gap:4px;width:100%"><div style="flex:${hPct};height:8px;border-radius:4px;background:var(--accent);"></div><div style="flex:${100-hPct};"></div></div></div>
      <span class="match-stat-name">${label}</span>
      <div class="match-stat-bar-wrap"><div style="display:flex;gap:4px;width:100%"><div style="flex:${100-aPct};"></div><div style="flex:${aPct};height:8px;border-radius:4px;background:var(--danger);"></div></div></div>
      <span class="match-stat-val ${av>hv?'hi':''}">${av}</span>
    </div>`;
  }

  function formHtml(form) {
    if (!form || !form.length) return '<span style="color:var(--text3)">Sin datos</span>';
    return `<div class="form-row">${form.map(f => `<span class="form-dot ${f}">${f}</span>`).join("")}</div>`;
  }

  if (tab === "predicciones") {
    const hGoals = ha.goals || 0;
    const aGoals = aa.goals || 0;
    const total = hGoals + aGoals;
    // If one team has 0 data, use 50/50 instead of skewed results
    const hasData = (hGoals > 0 && aGoals > 0) || (h.form && h.form.length > 0 && a.form && a.form.length > 0);
    const hProb = !hasData ? 50 : total > 0 ? (hGoals / total * 100).toFixed(0) : 50;
    const aProb = !hasData ? 50 : total > 0 ? (aGoals / total * 100).toFixed(0) : 50;
    el.innerHTML = `
      <div class="match-pred">
        <div class="match-pred-title">🔮 Predicción basada en datos</div>
        <div class="match-pred-probs">
          <div class="match-pred-prob ${hProb>aProb?'best':''}"><span class="match-pred-prob-val">${hProb}%</span><span class="match-pred-prob-label">${h.name||'Local'}</span></div>
          <div class="match-pred-prob"><span class="match-pred-prob-val">${Math.abs(100-hProb-aProb)||0}%</span><span class="match-pred-prob-label">Empate</span></div>
          <div class="match-pred-prob ${aProb>hProb?'best':''}"><span class="match-pred-prob-val">${aProb}%</span><span class="match-pred-prob-label">${a.name||'Visitante'}</span></div>
        </div>
      </div>
      <div class="match-pred">
        <div class="match-pred-title">📈 Forma reciente (últimos 5)</div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;">
          <div style="text-align:center"><strong style="font-size:13px">${h.name||'Local'}</strong>${formHtml(h.form)}</div>
          <div style="text-align:center"><strong style="font-size:13px">${a.name||'Visitante'}</strong>${formHtml(a.form)}</div>
        </div>
      </div>
      <div class="match-pred">
        <div class="match-pred-title">📊 Promedios por partido</div>
        ${statRow("Goles", ha.goals||0, aa.goals||0)}
        ${statRow("Tiros", ha.shots||0, aa.shots||0)}
        ${statRow("Tiros a gol", ha.shots_on||0, aa.shots_on||0)}
        ${statRow("Córners", ha.corners||0, aa.corners||0)}
        ${statRow("Posesión %", ha.possession||0, aa.possession||0)}
      </div>
      <div style="padding:16px;">
        <div style="background:var(--surface);border-radius:12px;padding:16px;margin-bottom:8px;">
          <div style="font-weight:700;color:var(--accent);margin-bottom:12px;">🎫 Guardar como Ticket</div>
          <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;">
            <button onclick="saveMatchPickAsTicket('Gana ${h.name||"Local"}','${h.name||""}','${a.name||""}')" style="padding:10px;background:var(--accent);color:var(--bg);border:none;border-radius:8px;font-weight:700;cursor:pointer;font-size:12px;">Gana ${h.name?h.name.split(' ').pop():'Local'}</button>
            <button onclick="saveMatchPickAsTicket('Empate','${h.name||""}','${a.name||""}')" style="padding:10px;background:var(--text3);color:var(--bg);border:none;border-radius:8px;font-weight:700;cursor:pointer;font-size:12px;">Empate</button>
            <button onclick="saveMatchPickAsTicket('Gana ${a.name||"Visitante"}','${h.name||""}','${a.name||""}')" style="padding:10px;background:var(--danger);color:white;border:none;border-radius:8px;font-weight:700;cursor:pointer;font-size:12px;">Gana ${a.name?a.name.split(' ').pop():'Visit'}</button>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:8px;">
            <button onclick="saveMatchPickAsTicket('Over 2.5','${h.name||""}','${a.name||""}')" style="padding:10px;background:#ff9f43;color:var(--bg);border:none;border-radius:8px;font-weight:700;cursor:pointer;font-size:12px;">Over 2.5</button>
            <button onclick="saveMatchPickAsTicket('BTTS Si','${h.name||""}','${a.name||""}')" style="padding:10px;background:#a29bfe;color:var(--bg);border:none;border-radius:8px;font-weight:700;cursor:pointer;font-size:12px;">BTTS Si</button>
          </div>
        </div>
      </div>`;
  } else if (tab === "general") {
    el.innerHTML = `
      ${statRow("Goles prom.", ha.goals||0, aa.goals||0)}
      ${statRow("Tiros totales", ha.shots||0, aa.shots||0)}
      ${statRow("Tiros a gol", ha.shots_on||0, aa.shots_on||0)}
      ${statRow("Posesión %", ha.possession||0, aa.possession||0)}
      ${statRow("Faltas", ha.fouls||0, aa.fouls||0)}
      ${statRow("Offsides", ha.offsides||0, aa.offsides||0)}`;
  } else if (tab === "goles") {
    el.innerHTML = `
      <div class="match-pred"><div class="match-pred-title">⚽ Promedio de goles</div>
      ${statRow("Goles por partido", ha.goals||0, aa.goals||0)}
      <p style="color:var(--text2);font-size:12px;margin-top:12px;text-align:center;">Total esperado: ${((ha.goals||0)+(aa.goals||0)).toFixed(1)} goles</p></div>`;
  } else if (tab === "tarjetas") {
    el.innerHTML = `
      ${statRow("Amarillas prom.", ha.yellow||0, aa.yellow||0)}
      ${statRow("Rojas prom.", ha.red||0, aa.red||0)}
      <p style="color:var(--text2);font-size:12px;margin-top:12px;text-align:center;">Total tarjetas esperadas: ${((ha.yellow||0)+(aa.yellow||0)).toFixed(1)}</p>`;
  } else if (tab === "corners") {
    el.innerHTML = `
      ${statRow("Córners prom.", ha.corners||0, aa.corners||0)}
      <p style="color:var(--text2);font-size:12px;margin-top:12px;text-align:center;">Total córners esperados: ${((ha.corners||0)+(aa.corners||0)).toFixed(1)}</p>`;
  } else if (tab === "remates") {
    el.innerHTML = `
      ${statRow("Remates totales", ha.shots||0, aa.shots||0)}
      ${statRow("Remates a puerta", ha.shots_on||0, aa.shots_on||0)}
      <p style="color:var(--text2);font-size:12px;margin-top:12px;text-align:center;">Precisión: ${h.name} ${ha.shots?(ha.shots_on/ha.shots*100).toFixed(0):0}% — ${a.name} ${aa.shots?(aa.shots_on/aa.shots*100).toFixed(0):0}%</p>`;
  } else if (tab === "h2h") {
    if (h2h.matches && h2h.matches.length) {
      el.innerHTML = `
        <div class="match-pred"><div class="match-pred-title">⚔️ Historial directo</div>
        <div class="match-pred-probs" style="margin-bottom:16px">
          <div class="match-pred-prob ${h2h.home_wins>h2h.away_wins?'best':''}"><span class="match-pred-prob-val">${h2h.home_wins}</span><span class="match-pred-prob-label">Victorias ${h.name||'Local'}</span></div>
          <div class="match-pred-prob"><span class="match-pred-prob-val">${h2h.draws}</span><span class="match-pred-prob-label">Empates</span></div>
          <div class="match-pred-prob ${h2h.away_wins>h2h.home_wins?'best':''}"><span class="match-pred-prob-val">${h2h.away_wins}</span><span class="match-pred-prob-label">Victorias ${a.name||'Visitante'}</span></div>
        </div>
        ${h2h.matches.map(m => `<div class="h2h-row"><span>${m.home} vs ${m.away}</span><span class="h2h-score">${m.score}</span><span class="h2h-date">${m.date}</span></div>`).join("")}
        </div>`;
    } else {
      el.innerHTML = '<p style="color:var(--text2);text-align:center;padding:30px;">Sin historial H2H disponible</p>';
    }
  }
}

// ============ ADVANCED STATS TABLES (FutIQ style) ============
async function loadAdvancedStats(homeName, awayName) {
  const data = await api(`/api/match/advanced/${encodeURIComponent(homeName)}/${encodeURIComponent(awayName)}`);
  if (data && !data.error) {
    window._advancedStats = data;
  }
  return data;
}

function renderGoalsTable() {
  const s = window._advancedStats;
  if (!s || !s.goals) return '<p style="color:var(--text2);text-align:center;padding:30px;">Cargando datos avanzados...</p>';
  const g = s.goals;
  const h = s.home;
  const a = s.away;

  return `
    <div style="margin-bottom:16px;">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px;">
        <h3 style="font-size:16px;font-weight:800;">Goles Por Partido</h3>
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:var(--radius-sm);padding:10px 16px;text-align:center;">
          <div style="font-size:11px;color:var(--text2);">Goles Esperados</div>
          <div style="font-family:var(--mono);font-weight:800;font-size:22px;color:var(--accent);">${g.total_expected}</div>
          <div style="font-size:11px;color:var(--text2);">🏠 ${g.home_avg} · ✈️ ${g.away_avg}</div>
        </div>
      </div>
      <div style="overflow-x:auto;">
        <table style="width:100%;border-collapse:collapse;font-size:13px;">
          <thead>
            <tr style="border-bottom:2px solid var(--border);">
              <th style="text-align:left;padding:10px;color:var(--text2);font-size:11px;text-transform:uppercase;">GOLES</th>
              <th style="text-align:center;padding:10px;"><div style="display:flex;flex-direction:column;align-items:center;">${h.logo?`<img src="${h.logo}" style="width:24px;height:24px;margin-bottom:4px;" onerror="this.style.display='none'">`:''}<span style="font-size:11px;color:var(--text2)">${h.name?.split(' ').pop()||'LOCAL'}</span></div></th>
              <th style="text-align:center;padding:10px;"><div style="display:flex;flex-direction:column;align-items:center;">${a.logo?`<img src="${a.logo}" style="width:24px;height:24px;margin-bottom:4px;" onerror="this.style.display='none'">`:''}<span style="font-size:11px;color:var(--text2)">${a.name?.split(' ').pop()||'VISITA'}</span></div></th>
              <th style="text-align:center;padding:10px;color:var(--text2);font-size:11px;text-transform:uppercase;">PROMEDIO</th>
              <th style="text-align:center;padding:10px;color:var(--text2);font-size:11px;text-transform:uppercase;">MODELO</th>
            </tr>
          </thead>
          <tbody>
            ${g.lines.map(l => {
              const modelPct = l.avg_pct;
              const color = modelPct >= 70 ? 'var(--accent)' : modelPct >= 40 ? 'var(--warning)' : 'var(--danger)';
              return `<tr style="border-bottom:1px solid var(--border);">
                <td style="padding:10px;font-weight:700;">${l.line}</td>
                <td style="text-align:center;padding:10px;"><span style="color:${l.home_pct>=50?'var(--accent)':'var(--danger)'}; font-weight:700;">${l.home_pct}%</span> <span style="color:var(--text3);font-size:11px;">(${l.home_count})</span></td>
                <td style="text-align:center;padding:10px;"><span style="color:${l.away_pct>=50?'var(--accent)':'var(--danger)'}; font-weight:700;">${l.away_pct}%</span> <span style="color:var(--text3);font-size:11px;">(${l.away_count})</span></td>
                <td style="text-align:center;padding:10px;font-weight:700;">${l.avg_pct}%</td>
                <td style="text-align:center;padding:10px;"><span style="background:${color};color:var(--bg);padding:4px 10px;border-radius:6px;font-weight:800;font-size:13px;">${modelPct}%</span></td>
              </tr>`;
            }).join('')}
          </tbody>
        </table>
      </div>
    </div>`;
}

function renderCardsTable() {
  const s = window._advancedStats;
  if (!s || !s.cards) return '';
  const c = s.cards;
  return `
    <div style="margin-bottom:16px;">
      <h3 style="font-size:16px;font-weight:800;margin-bottom:12px;">🟨 Tarjetas Por Partido</h3>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px;">
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:var(--radius-sm);padding:14px;text-align:center;">
          <div style="font-size:11px;color:var(--text2);">${s.home.name}</div>
          <div style="font-family:var(--mono);font-weight:800;font-size:24px;color:var(--warning);">${c.home_yellow_avg}</div>
          <div style="font-size:11px;color:var(--text2);">amarillas/partido</div>
        </div>
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:var(--radius-sm);padding:14px;text-align:center;">
          <div style="font-size:11px;color:var(--text2);">${s.away.name}</div>
          <div style="font-family:var(--mono);font-weight:800;font-size:24px;color:var(--warning);">${c.away_yellow_avg}</div>
          <div style="font-size:11px;color:var(--text2);">amarillas/partido</div>
        </div>
      </div>
      <div style="background:var(--surface);border:1px solid var(--accent-border);border-radius:var(--radius-sm);padding:14px;text-align:center;">
        <div style="font-size:11px;color:var(--text2);">Total Tarjetas Esperadas</div>
        <div style="font-family:var(--mono);font-weight:800;font-size:28px;color:var(--accent);">${c.total_yellow_expected}</div>
      </div>
    </div>`;
}

function renderCornersTable() {
  const s = window._advancedStats;
  if (!s || !s.corners) return '';
  const c = s.corners;
  return `
    <div style="margin-bottom:16px;">
      <h3 style="font-size:16px;font-weight:800;margin-bottom:12px;">🚩 Córners Por Partido</h3>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px;">
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:var(--radius-sm);padding:14px;text-align:center;">
          <div style="font-size:11px;color:var(--text2);">${s.home.name}</div>
          <div style="font-family:var(--mono);font-weight:800;font-size:24px;color:var(--accent);">${c.home_avg}</div>
          <div style="font-size:11px;color:var(--text2);">córners/partido</div>
        </div>
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:var(--radius-sm);padding:14px;text-align:center;">
          <div style="font-size:11px;color:var(--text2);">${s.away.name}</div>
          <div style="font-family:var(--mono);font-weight:800;font-size:24px;color:var(--accent);">${c.away_avg}</div>
          <div style="font-size:11px;color:var(--text2);">córners/partido</div>
        </div>
      </div>
      <div style="background:var(--surface);border:1px solid var(--accent-border);border-radius:var(--radius-sm);padding:14px;text-align:center;">
        <div style="font-size:11px;color:var(--text2);">Total Córners Esperados</div>
        <div style="font-family:var(--mono);font-weight:800;font-size:28px;color:var(--accent);">${c.total_expected}</div>
      </div>
    </div>`;
}

function renderShotsTable() {
  const s = window._advancedStats;
  if (!s || !s.shots) return '';
  const sh = s.shots;
  return `
    <div style="margin-bottom:16px;">
      <h3 style="font-size:16px;font-weight:800;margin-bottom:12px;">🎯 Remates Por Partido</h3>
      <table style="width:100%;border-collapse:collapse;font-size:13px;">
        <thead><tr style="border-bottom:2px solid var(--border);"><th style="text-align:left;padding:10px;color:var(--text2);font-size:11px;">STAT</th><th style="text-align:center;padding:10px;font-size:11px;color:var(--text2);">${s.home.name?.split(' ').pop()}</th><th style="text-align:center;padding:10px;font-size:11px;color:var(--text2);">${s.away.name?.split(' ').pop()}</th></tr></thead>
        <tbody>
          <tr style="border-bottom:1px solid var(--border);"><td style="padding:10px;font-weight:600;">Remates totales</td><td style="text-align:center;padding:10px;font-family:var(--mono);font-weight:700;">${sh.home_avg}</td><td style="text-align:center;padding:10px;font-family:var(--mono);font-weight:700;">${sh.away_avg}</td></tr>
          <tr style="border-bottom:1px solid var(--border);"><td style="padding:10px;font-weight:600;">Remates a puerta</td><td style="text-align:center;padding:10px;font-family:var(--mono);font-weight:700;">${sh.home_on_avg}</td><td style="text-align:center;padding:10px;font-family:var(--mono);font-weight:700;">${sh.away_on_avg}</td></tr>
          <tr><td style="padding:10px;font-weight:600;">Precisión</td><td style="text-align:center;padding:10px;font-family:var(--mono);font-weight:700;color:var(--accent);">${sh.home_avg?(sh.home_on_avg/sh.home_avg*100).toFixed(0):0}%</td><td style="text-align:center;padding:10px;font-family:var(--mono);font-weight:700;color:var(--accent);">${sh.away_avg?(sh.away_on_avg/sh.away_avg*100).toFixed(0):0}%</td></tr>
        </tbody>
      </table>
    </div>`;
}

// Override the match tab renderer to use advanced stats
const _origRenderMatchTab = renderMatchTab;
renderMatchTab = async function(tab) {
  const el = document.getElementById("matchContent");
  const s = window._matchStats;
  if (!el || !s) return;

  // For advanced tabs, load advanced stats if not loaded
  if (["goles","tarjetas","corners","remates"].includes(tab)) {
    if (!window._advancedStats) {
      el.innerHTML = '<div class="loading"><div class="spinner"></div><p>Cargando estadísticas avanzadas...</p></div>';
      await loadAdvancedStats(s.home?.name, s.away?.name);
    }
    if (tab === "goles") { el.innerHTML = renderGoalsTable(); return; }
    if (tab === "tarjetas") { el.innerHTML = renderCardsTable(); return; }
    if (tab === "corners") { el.innerHTML = renderCornersTable(); return; }
    if (tab === "remates") { el.innerHTML = renderShotsTable(); return; }
  }

  // For other tabs use the original renderer
  _origRenderMatchTab(tab);
};

// Reset advanced stats when opening new match
// ============ BETIQ BOT ============
async function loadBot() {
  var el = document.getElementById("botContent");
  if (!el) return;
  el.innerHTML = '<div class="loading"><div class="spinner"></div><p style="color:var(--text2);margin-top:12px;">Bot analizando patrones...</p></div>';
  var data = await api("/api/bot/brain");
  if (!data || data.error) {
    el.innerHTML = '<p style="color:var(--text2);text-align:center;padding:40px;">' + (data && data.error || 'Error') + '</p>';
    return;
  }

  var html = '';
  var learnedAt = data.learned_at ? new Date(data.learned_at).toLocaleString("es-MX") : "Nunca";

  // Bot status header
  html += '<div style="padding:0 24px 20px;"><div style="background:var(--surface);border:2px solid var(--accent-border);border-radius:16px;padding:20px;display:flex;align-items:center;gap:16px;">';
  html += '<div style="width:56px;height:56px;border-radius:50%;background:var(--accent-dim);display:flex;align-items:center;justify-content:center;font-size:28px;">🤖</div>';
  html += '<div style="flex:1;"><div style="font-size:18px;font-weight:700;color:var(--accent);">BetIQ Bot activo</div>';
  html += '<div style="font-size:12px;color:var(--text2);margin-top:4px;">Analizados: ' + (data.total_picks_analyzed||0) + ' picks de ' + (data.total_analyzed||0) + ' tickets</div>';
  html += '<div style="font-size:11px;color:var(--text3);margin-top:2px;">Ultimo analisis: ' + learnedAt + '</div></div>';
  html += '<div style="text-align:center;"><div style="font-size:11px;color:var(--text3);">Reglas activas</div><div style="font-size:28px;font-weight:800;color:var(--accent);font-family:var(--mono);">' + (data.rules||[]).length + '</div></div>';
  html += '</div></div>';

  // Rules learned
  var rules = data.rules || [];
  if (rules.length) {
    html += '<div style="padding:0 24px 20px;"><div style="background:var(--surface);border:1px solid var(--border);border-radius:16px;overflow:hidden;">';
    html += '<div style="padding:16px 20px;border-bottom:1px solid var(--border);"><h3 style="font-size:15px;">🧠 Reglas aprendidas</h3></div>';
    rules.forEach(function(r) {
      var color = r.impact === "alto" ? 'var(--accent)' : 'var(--warning)';
      var icon = r.rule.startsWith("EVITAR") || r.rule.startsWith("LIMITAR") ? '🚫' : r.rule.startsWith("PRIORIZAR") || r.rule.startsWith("PREFERIR") ? '✅' : '📌';
      html += '<div style="padding:12px 20px;border-bottom:1px solid var(--border);display:flex;align-items:center;gap:12px;">';
      html += '<span style="font-size:20px;">' + icon + '</span>';
      html += '<div style="flex:1;"><div style="font-weight:700;font-size:14px;color:' + color + ';">' + r.rule + '</div>';
      html += '<div style="font-size:12px;color:var(--text2);margin-top:2px;">' + r.reason + '</div></div>';
      html += '<span style="font-size:10px;padding:3px 8px;border-radius:4px;background:' + (r.impact==='alto'?'var(--accent-dim)':'var(--warning-dim)') + ';color:' + color + ';font-weight:700;text-transform:uppercase;">' + r.impact + '</span>';
      html += '</div>';
    });
    html += '</div></div>';
  }

  // Stats by market
  var markets = data.stats && data.stats.by_market || {};
  html += '<div style="padding:0 24px 20px;"><div style="background:var(--surface);border:1px solid var(--border);border-radius:16px;overflow:hidden;">';
  html += '<div style="padding:16px 20px;border-bottom:1px solid var(--border);"><h3 style="font-size:15px;">📊 Hit rate por tipo de mercado</h3></div>';
  html += '<table style="width:100%;border-collapse:collapse;font-size:13px;"><thead><tr style="border-bottom:1px solid var(--border);color:var(--text3);font-size:11px;text-transform:uppercase;letter-spacing:1px;"><th style="text-align:left;padding:12px 20px;">Mercado</th><th style="text-align:center;padding:12px;">Picks</th><th style="text-align:center;padding:12px;">Ganados</th><th style="text-align:center;padding:12px;">Hit Rate</th><th style="text-align:center;padding:12px;">Odds Prom</th><th style="text-align:center;padding:12px;">EV</th></tr></thead><tbody>';
  var mktNames = {over:"Over 2.5",under:"Under 2.5",btts:"BTTS",ganador:"Ganador"};
  var mktIcons = {over:"⚽",under:"🛡️",btts:"🔄",ganador:"🏆"};
  for (var mk in markets) {
    var md = markets[mk];
    var hrC = md.hit_rate >= 50 ? 'var(--accent)' : md.hit_rate > 0 ? 'var(--warning)' : 'var(--danger)';
    var evC = md.ev >= 0 ? 'var(--accent)' : 'var(--danger)';
    html += '<tr style="border-bottom:1px solid var(--border);">';
    html += '<td style="padding:10px 20px;font-weight:600;">' + (mktIcons[mk]||'') + ' ' + (mktNames[mk]||mk) + '</td>';
    html += '<td style="text-align:center;padding:10px;font-family:var(--mono);">' + md.total + '</td>';
    html += '<td style="text-align:center;padding:10px;font-family:var(--mono);color:var(--accent);">' + md.won + '</td>';
    html += '<td style="text-align:center;padding:10px;font-family:var(--mono);font-weight:800;color:' + hrC + ';">' + md.hit_rate + '%</td>';
    html += '<td style="text-align:center;padding:10px;font-family:var(--mono);">@' + md.avg_odds + '</td>';
    html += '<td style="text-align:center;padding:10px;font-family:var(--mono);font-weight:700;color:' + evC + ';">' + (md.ev > 0 ? '+' : '') + (md.ev * 100).toFixed(1) + '%</td>';
    html += '</tr>';
  }
  html += '</tbody></table></div></div>';

  // Stats by number of legs
  var legs = data.stats && data.stats.by_legs || {};
  html += '<div style="padding:0 24px 20px;"><div style="background:var(--surface);border:1px solid var(--border);border-radius:16px;overflow:hidden;">';
  html += '<div style="padding:16px 20px;border-bottom:1px solid var(--border);"><h3 style="font-size:15px;">🎯 Hit rate por patas del parlay</h3></div>';
  for (var lg in legs) {
    var ld = legs[lg];
    var barW = Math.max(ld.hit_rate, 2);
    var barC = ld.hit_rate >= 50 ? 'var(--accent)' : ld.hit_rate > 0 ? 'var(--warning)' : 'var(--danger)';
    html += '<div style="padding:10px 20px;border-bottom:1px solid var(--border);display:flex;align-items:center;gap:12px;">';
    html += '<div style="min-width:60px;font-weight:700;font-size:14px;">' + lg + ' patas</div>';
    html += '<div style="flex:1;height:20px;background:var(--bg);border-radius:4px;overflow:hidden;"><div style="height:100%;width:' + barW + '%;background:' + barC + ';border-radius:4px;transition:width 0.5s;"></div></div>';
    html += '<div style="min-width:50px;text-align:right;font-family:var(--mono);font-weight:800;color:' + barC + ';">' + ld.hit_rate + '%</div>';
    html += '<div style="min-width:40px;text-align:right;font-size:12px;color:var(--text2);">' + ld.won + '/' + ld.total + '</div>';
    html += '</div>';
  }
  html += '</div></div>';

  // Confidence calibration
  var conf = data.stats && data.stats.confidence_calibration || {};
  html += '<div style="padding:0 24px 20px;"><div style="background:var(--surface);border:1px solid var(--border);border-radius:16px;overflow:hidden;">';
  html += '<div style="padding:16px 20px;border-bottom:1px solid var(--border);"><h3 style="font-size:15px;">⚠️ Calibracion del modelo</h3><p style="font-size:12px;color:var(--text2);margin-top:4px;">Si el modelo dice 80% confianza, deberia acertar 80% de las veces. Si no, esta descalibrado.</p></div>';
  for (var ck in conf) {
    var cd = conf[ck];
    if (cd.total === 0) continue;
    var expected = parseInt(ck.split("-")[0]) || parseInt(ck.replace("+","")) || 50;
    var diff = cd.hit_rate - expected;
    var diffC = Math.abs(diff) <= 15 ? 'var(--accent)' : 'var(--danger)';
    html += '<div style="padding:10px 20px;border-bottom:1px solid var(--border);display:flex;align-items:center;gap:12px;">';
    html += '<div style="min-width:80px;font-weight:600;">Conf ' + ck + '%</div>';
    html += '<div style="min-width:50px;text-align:center;font-family:var(--mono);color:var(--text2);">' + cd.total + ' picks</div>';
    html += '<div style="flex:1;text-align:center;"><span style="font-family:var(--mono);font-weight:800;color:' + diffC + ';">' + cd.hit_rate + '% real</span>';
    html += '<span style="font-size:11px;color:var(--text3);margin-left:8px;">(esperado ~' + expected + '%)</span></div>';
    html += '<div style="min-width:60px;text-align:right;font-size:12px;color:' + diffC + ';">' + (diff > 0 ? '+' : '') + diff.toFixed(1) + '%</div>';
    html += '</div>';
  }
  html += '</div></div>';

  // Adjustments the bot is applying
  var adj = data.adjustments || {};
  html += '<div style="padding:0 24px 20px;"><div style="background:var(--surface);border:2px solid var(--accent-border);border-radius:16px;padding:20px;">';
  html += '<h3 style="font-size:15px;margin-bottom:12px;">⚙️ Ajustes activos del bot</h3>';
  html += '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;">';
  html += '<div style="background:var(--bg);border-radius:8px;padding:12px;text-align:center;"><div style="font-size:11px;color:var(--text3);">Over 2.5 boost</div><div style="font-size:24px;font-weight:800;color:var(--accent);font-family:var(--mono);">x' + (adj.over_boost||1) + '</div></div>';
  html += '<div style="background:var(--bg);border-radius:8px;padding:12px;text-align:center;"><div style="font-size:11px;color:var(--text3);">Ganador penalty</div><div style="font-size:24px;font-weight:800;color:var(--danger);font-family:var(--mono);">x' + (adj.ganador_penalty||1) + '</div></div>';
  html += '<div style="background:var(--bg);border-radius:8px;padding:12px;text-align:center;"><div style="font-size:11px;color:var(--text3);">BTTS penalty</div><div style="font-size:24px;font-weight:800;color:var(--danger);font-family:var(--mono);">x' + (adj.btts_penalty||1) + '</div></div>';
  html += '<div style="background:var(--bg);border-radius:8px;padding:12px;text-align:center;"><div style="font-size:11px;color:var(--text3);">Max patas</div><div style="font-size:24px;font-weight:800;color:var(--accent);font-family:var(--mono);">' + (adj.max_legs||3) + '</div></div>';
  html += '</div></div></div>';

  el.innerHTML = html;
}

async function botLearn() {
  var el = document.getElementById("botContent");
  if (el) el.innerHTML = '<div class="loading"><div class="spinner"></div><p style="color:var(--text2);margin-top:12px;">Bot re-analizando...</p></div>';
  await api("/api/bot/learn");
  loadBot();
}

async function botGenerate() {
  var toast = document.createElement("div");
  toast.style.cssText = "position:fixed;top:20px;right:20px;background:var(--surface);border:2px solid var(--accent);border-radius:12px;padding:16px 24px;z-index:9999;box-shadow:0 8px 32px rgba(0,0,0,0.5);display:flex;align-items:center;gap:12px;";
  toast.innerHTML = '<div class="spinner" style="width:20px;height:20px;border-width:2px;"></div><span style="color:var(--accent);font-weight:600;">Bot generando parlays...</span>';
  document.body.appendChild(toast);
  var data = await fetch("/api/bot/generate", {method:"POST"}).then(function(r){return r.json()}).catch(function(){return null});
  toast.remove();
  if (data && data.generated > 0) {
    var ok = document.createElement("div");
    ok.style.cssText = "position:fixed;top:20px;right:20px;background:var(--surface);border:2px solid var(--accent);border-radius:12px;padding:16px 24px;z-index:9999;box-shadow:0 8px 32px rgba(0,0,0,0.5);";
    ok.innerHTML = '<div style="color:var(--accent);font-weight:700;font-size:16px;">🤖 ' + data.generated + ' parlays generados</div><div style="color:var(--text2);font-size:12px;margin-top:4px;">' + (data.brain_rules||0) + ' reglas aplicadas · Max ' + (data.adjustments?.max_legs||2) + ' patas</div><button onclick="this.parentElement.remove();switchView(\'history\')" style="margin-top:10px;padding:10px 16px;background:var(--accent);color:var(--bg);border:none;border-radius:8px;font-weight:700;cursor:pointer;width:100%;">Ver en Historial</button>';
    document.body.appendChild(ok);
  } else {
    var err = document.createElement("div");
    err.style.cssText = "position:fixed;top:20px;right:20px;background:var(--surface);border:2px solid var(--danger);border-radius:12px;padding:16px 24px;z-index:9999;box-shadow:0 8px 32px rgba(0,0,0,0.5);";
    err.innerHTML = '<span style="color:var(--danger);font-weight:600;">No hay picks disponibles ahora — intenta mas tarde</span>';
    document.body.appendChild(err);
    setTimeout(function(){err.remove()}, 3000);
  }
}

// ============ TRACKER DE RENDIMIENTO ============
async function loadTracker() {
  var el = document.getElementById("trackerContent");
  if (!el) return;
  el.innerHTML = '<div class="loading"><div class="spinner"></div><p style="color:var(--text2);margin-top:12px;">Analizando tu historial...</p></div>';
  var data = await api("/api/stats/tracker");
  if (!data || data.error) {
    el.innerHTML = '<p style="color:var(--text2);text-align:center;padding:40px;">' + (data && data.error || 'Error cargando stats') + '</p>';
    return;
  }

  var o = data.overview || {};
  var kelly = data.kelly || {};
  var roiColor = o.roi >= 0 ? 'var(--accent)' : 'var(--danger)';
  var profitColor = o.net_profit >= 0 ? 'var(--accent)' : 'var(--danger)';

  var html = '';

  // Overview cards
  html += '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;padding:0 24px 20px;">';
  html += '<div style="background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:20px;text-align:center;"><div style="font-size:11px;color:var(--text3);font-weight:700;letter-spacing:1px;margin-bottom:8px;">TICKETS</div><div style="font-size:36px;font-weight:800;font-family:var(--mono);color:var(--text);">' + o.total_tickets + '</div><div style="font-size:12px;color:var(--text2);margin-top:4px;">' + o.won + ' ganados · ' + o.lost + ' perdidos · ' + o.pending + ' pendientes</div></div>';
  html += '<div style="background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:20px;text-align:center;"><div style="font-size:11px;color:var(--text3);font-weight:700;letter-spacing:1px;margin-bottom:8px;">HIT RATE</div><div style="font-size:36px;font-weight:800;font-family:var(--mono);color:' + (o.hit_rate >= 50 ? 'var(--accent)' : 'var(--danger)') + ';">' + o.hit_rate + '%</div><div style="font-size:12px;color:var(--text2);margin-top:4px;">' + (o.won + o.lost) + ' resueltos de ' + o.total_tickets + '</div></div>';
  html += '<div style="background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:20px;text-align:center;"><div style="font-size:11px;color:var(--text3);font-weight:700;letter-spacing:1px;margin-bottom:8px;">ROI</div><div style="font-size:36px;font-weight:800;font-family:var(--mono);color:' + roiColor + ';">' + (o.roi > 0 ? '+' : '') + o.roi + '%</div><div style="font-size:12px;color:' + profitColor + ';margin-top:4px;">' + (o.net_profit >= 0 ? '+' : '') + '$' + o.net_profit + ' neto</div></div>';
  html += '<div style="background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:20px;text-align:center;"><div style="font-size:11px;color:var(--text3);font-weight:700;letter-spacing:1px;margin-bottom:8px;">KELLY CRITERION</div><div style="font-size:36px;font-weight:800;font-family:var(--mono);color:var(--accent);">' + kelly.kelly_pct + '%</div><div style="font-size:12px;color:var(--text2);margin-top:4px;">Apostar $' + kelly.recommended_bet + ' por ticket</div></div>';
  html += '</div>';

  // By Sport
  var sports = data.by_sport || {};
  var sportNames = {nfl:"🏈 NFL",nba:"🏀 NBA",laliga:"🇪🇸 La Liga",premier:"🏴 Premier",champions:"⭐ Champions",copadelrey:"👑 Copa del Rey",bundesliga:"🇩🇪 Bundesliga",seriea:"🇮🇹 Serie A",ligamx:"🇲🇽 Liga MX",ligue1:"🇫🇷 Ligue 1",portugal:"🇵🇹 Portugal",championship:"🏴 Championship",saudi:"🇸🇦 Saudi Pro League"};
  html += '<div style="padding:0 24px 20px;"><div style="background:var(--surface);border:1px solid var(--border);border-radius:16px;overflow:hidden;">';
  html += '<div style="padding:16px 20px;border-bottom:1px solid var(--border);"><h3 style="font-size:15px;">📊 Rendimiento por Deporte / Liga</h3></div>';
  html += '<table style="width:100%;border-collapse:collapse;font-size:13px;"><thead><tr style="border-bottom:1px solid var(--border);color:var(--text3);font-size:11px;text-transform:uppercase;letter-spacing:1px;"><th style="text-align:left;padding:12px 16px;">Deporte</th><th style="text-align:center;padding:12px;">Picks</th><th style="text-align:center;padding:12px;">Ganados</th><th style="text-align:center;padding:12px;">Perdidos</th><th style="text-align:center;padding:12px;">Hit Rate</th><th style="text-align:center;padding:12px;">Odds Prom</th></tr></thead><tbody>';
  for (var sk in sports) {
    var sp = sports[sk];
    var hrColor = sp.hit_rate >= 60 ? 'var(--accent)' : sp.hit_rate >= 40 ? 'var(--warning)' : 'var(--danger)';
    html += '<tr style="border-bottom:1px solid var(--border);" onmouseover="this.style.background=\'var(--surface2)\'" onmouseout="this.style.background=\'\'">';
    html += '<td style="padding:10px 16px;font-weight:600;">' + (sportNames[sk] || sk) + '</td>';
    html += '<td style="text-align:center;padding:10px;font-family:var(--mono);">' + sp.total + '</td>';
    html += '<td style="text-align:center;padding:10px;font-family:var(--mono);color:var(--accent);">' + sp.won + '</td>';
    html += '<td style="text-align:center;padding:10px;font-family:var(--mono);color:var(--danger);">' + sp.lost + '</td>';
    html += '<td style="text-align:center;padding:10px;font-family:var(--mono);font-weight:800;color:' + hrColor + ';">' + sp.hit_rate + '%</td>';
    html += '<td style="text-align:center;padding:10px;font-family:var(--mono);">@' + sp.avg_odds + '</td>';
    html += '</tr>';
  }
  html += '</tbody></table></div></div>';

  // By Confidence
  var confs = data.by_confidence || {};
  var confNames = {alta:"🟢 Alta",media:"🟡 Media",baja:"🔴 Baja"};
  html += '<div style="padding:0 24px 20px;"><div style="background:var(--surface);border:1px solid var(--border);border-radius:16px;overflow:hidden;">';
  html += '<div style="padding:16px 20px;border-bottom:1px solid var(--border);"><h3 style="font-size:15px;">🎯 Rendimiento por Confianza</h3></div>';
  html += '<table style="width:100%;border-collapse:collapse;font-size:13px;"><thead><tr style="border-bottom:1px solid var(--border);color:var(--text3);font-size:11px;text-transform:uppercase;letter-spacing:1px;"><th style="text-align:left;padding:12px 16px;">Nivel</th><th style="text-align:center;padding:12px;">Picks</th><th style="text-align:center;padding:12px;">Ganados</th><th style="text-align:center;padding:12px;">Perdidos</th><th style="text-align:center;padding:12px;">Hit Rate</th></tr></thead><tbody>';
  for (var ck in confs) {
    var cc = confs[ck];
    var chrColor = cc.hit_rate >= 60 ? 'var(--accent)' : cc.hit_rate >= 40 ? 'var(--warning)' : 'var(--danger)';
    html += '<tr style="border-bottom:1px solid var(--border);"><td style="padding:10px 16px;font-weight:600;">' + (confNames[ck] || ck) + '</td><td style="text-align:center;padding:10px;font-family:var(--mono);">' + cc.total + '</td><td style="text-align:center;padding:10px;color:var(--accent);font-family:var(--mono);">' + cc.won + '</td><td style="text-align:center;padding:10px;color:var(--danger);font-family:var(--mono);">' + cc.lost + '</td><td style="text-align:center;padding:10px;font-family:var(--mono);font-weight:800;color:' + chrColor + ';">' + cc.hit_rate + '%</td></tr>';
  }
  html += '</tbody></table></div></div>';

  // By Strategy
  var strats = data.by_strategy || {};
  html += '<div style="padding:0 24px 20px;"><div style="background:var(--surface);border:1px solid var(--border);border-radius:16px;overflow:hidden;">';
  html += '<div style="padding:16px 20px;border-bottom:1px solid var(--border);"><h3 style="font-size:15px;">🧠 Rendimiento por Estrategia</h3></div>';
  html += '<table style="width:100%;border-collapse:collapse;font-size:13px;"><thead><tr style="border-bottom:1px solid var(--border);color:var(--text3);font-size:11px;text-transform:uppercase;letter-spacing:1px;"><th style="text-align:left;padding:12px 16px;">Estrategia</th><th style="text-align:center;padding:12px;">Tickets</th><th style="text-align:center;padding:12px;">Hit Rate</th><th style="text-align:center;padding:12px;">Apostado</th><th style="text-align:center;padding:12px;">Ganado</th><th style="text-align:center;padding:12px;">ROI</th></tr></thead><tbody>';
  for (var stk in strats) {
    var st = strats[stk];
    var strColor = st.roi >= 0 ? 'var(--accent)' : 'var(--danger)';
    html += '<tr style="border-bottom:1px solid var(--border);"><td style="padding:10px 16px;font-weight:600;">' + stk + '</td><td style="text-align:center;padding:10px;font-family:var(--mono);">' + st.total + '</td><td style="text-align:center;padding:10px;font-family:var(--mono);font-weight:700;">' + st.hit_rate + '%</td><td style="text-align:center;padding:10px;font-family:var(--mono);">$' + st.total_bet + '</td><td style="text-align:center;padding:10px;font-family:var(--mono);color:var(--accent);">$' + st.total_payout + '</td><td style="text-align:center;padding:10px;font-family:var(--mono);font-weight:800;color:' + strColor + ';">' + (st.roi > 0 ? '+' : '') + st.roi + '%</td></tr>';
  }
  html += '</tbody></table></div></div>';

  // Kelly recommendation
  html += '<div style="padding:0 24px 20px;"><div style="background:var(--surface);border:2px solid var(--accent-border);border-radius:16px;padding:20px;">';
  html += '<h3 style="font-size:15px;margin-bottom:12px;">💡 Recomendación Kelly Criterion</h3>';
  html += '<p style="color:var(--text2);font-size:13px;margin-bottom:12px;">Basado en tu win rate de <strong style="color:var(--accent);">' + kelly.win_rate + '%</strong> y odds promedio de <strong>@' + kelly.avg_odds + '</strong>, Kelly recomienda apostar <strong style="color:var(--accent);">' + kelly.kelly_pct + '%</strong> de tu bankroll por ticket.</p>';
  html += '<div style="display:flex;gap:16px;align-items:center;"><div style="background:var(--bg);border-radius:12px;padding:16px 24px;text-align:center;"><div style="font-size:11px;color:var(--text3);">Apuesta sugerida</div><div style="font-size:28px;font-weight:800;color:var(--accent);font-family:var(--mono);">$' + kelly.recommended_bet + '</div></div>';
  html += '<div style="font-size:12px;color:var(--text2);flex:1;"><p>⚠️ Kelly asume que tu modelo es preciso. Si tienes pocos tickets resueltos, la muestra es chica — empieza con <strong>medio Kelly</strong> ($' + Math.round(kelly.recommended_bet / 2) + ') hasta tener 20+ tickets resueltos.</p></div></div>';
  html += '</div></div>';

  el.innerHTML = html;
}

// ============ GENERAR TICKET IA DESDE CALENDARIO ============
async function calLeagueTicket(leagueId, leagueName) {
  // Show loading toast
  var toast = document.createElement("div");
  toast.id = "calTicketToast";
  toast.style.cssText = "position:fixed;top:20px;right:20px;background:var(--surface);border:2px solid var(--accent);border-radius:12px;padding:16px 24px;z-index:9999;box-shadow:0 8px 32px rgba(0,0,0,0.5);display:flex;align-items:center;gap:12px;";
  toast.innerHTML = '<div class="spinner" style="width:20px;height:20px;border-width:2px;"></div><span style="color:var(--accent);font-weight:600;">Analizando ' + leagueName + '...</span>';
  document.body.appendChild(toast);

  var data = await fetch("/api/tickets/auto-generate-league", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({league_id: leagueId, legs: 4})
  }).then(function(r){return r.json()}).catch(function(){return null});

  var el = document.getElementById("calTicketToast");
  if (el) el.remove();

  if (!data || data.error || !data.tickets || !data.tickets.length) {
    // Show error toast
    var errToast = document.createElement("div");
    errToast.style.cssText = "position:fixed;top:20px;right:20px;background:var(--surface);border:2px solid var(--danger);border-radius:12px;padding:16px 24px;z-index:9999;box-shadow:0 8px 32px rgba(0,0,0,0.5);";
    errToast.innerHTML = '<span style="color:var(--danger);font-weight:600;">No hay suficientes partidos de ' + leagueName + ' para generar ticket</span>';
    document.body.appendChild(errToast);
    setTimeout(function(){errToast.remove()}, 3000);
    return;
  }

  // Show ticket in floating panel
  var panel = document.getElementById("ticketBuilderFloat");
  if (!panel) {
    panel = document.createElement("div");
    panel.id = "ticketBuilderFloat";
    panel.style.cssText = "position:fixed;bottom:20px;right:20px;background:var(--surface);border:2px solid var(--accent);border-radius:16px;padding:16px;width:360px;max-height:500px;overflow-y:auto;z-index:9999;box-shadow:0 8px 32px rgba(0,0,0,0.5);";
    document.body.appendChild(panel);
  }

  var t = data.tickets[0];
  var h = '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">';
  h += '<strong style="color:var(--accent);">🎫 ' + leagueName + ' — ' + (t.type||"Parlay") + '</strong>';
  h += '<button onclick="document.getElementById(\'ticketBuilderFloat\').remove()" style="background:none;border:none;color:var(--text2);cursor:pointer;font-size:18px;">✕</button></div>';

  (t.picks || []).forEach(function(p) {
    var confColor = p.confidence_score >= 70 ? 'var(--accent)' : p.confidence_score >= 50 ? 'var(--warning)' : 'var(--danger)';
    h += '<div style="padding:8px 0;border-bottom:1px solid var(--border);font-size:12px;">';
    h += '<div style="display:flex;justify-content:space-between;"><strong>' + p.pick + '</strong><span style="font-family:var(--mono);color:var(--accent);">@' + p.odds_decimal + '</span></div>';
    h += '<div style="display:flex;justify-content:space-between;color:var(--text2);font-size:11px;margin-top:2px;"><span>' + p.match + '</span><span style="color:' + confColor + ';">' + p.confidence_score + '%</span></div>';
    h += '</div>';
  });

  h += '<div style="margin-top:12px;display:flex;justify-content:space-between;font-size:14px;">';
  h += '<span>Momio combinado: <strong style="color:var(--accent);font-family:var(--mono);">@' + t.combined_odds + '</strong></span>';
  h += '<span>Retorno: <strong style="color:var(--accent);font-family:var(--mono);">$' + Math.round(100 * t.combined_odds) + '</strong></span></div>';
  h += '<div style="font-size:11px;color:var(--text2);margin-top:4px;">' + (t.picks||[]).length + ' picks · $100 apuesta</div>';

  h += '<button onclick="switchView(\'history\')" style="width:100%;margin-top:12px;padding:12px;background:var(--accent);color:var(--bg);border:none;border-radius:8px;font-weight:700;cursor:pointer;font-size:14px;">Ver en Historial</button>';

  panel.innerHTML = h;
}

// ============ NBA RANKINGS DEFENSIVOS ============
async function loadNbaRankings() {
  const el = document.getElementById("nbaRankingsContent");
  if (!el) return;
  el.innerHTML = '<div class="loading"><div class="spinner"></div><p style="color:var(--text2);margin-top:12px;">Cargando rankings...</p></div>';
  const data = await api("/api/nba/rankings/defensive");
  if (!data || data.error || !data.teams || !data.teams.length) {
    el.innerHTML = '<p style="color:var(--text2);text-align:center;padding:40px;">No hay datos de rankings disponibles.</p>';
    return;
  }

  const best = data.best || {};
  const worst = data.worst || {};
  const avg = data.league_avg || 0;

  let html = '';

  // Top cards: Best Defense, Worst Defense, League Average
  html += `
  <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px;padding:0 24px 20px;">
    <div style="background:var(--surface);border:2px solid var(--accent-border);border-radius:16px;padding:20px;">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
        <span style="font-size:11px;color:var(--accent);font-weight:700;letter-spacing:1px;">MEJOR DEFENSA</span>
        <span style="font-size:18px;">🛡️</span>
      </div>
      <div style="display:flex;align-items:center;gap:10px;margin-bottom:10px;">
        ${best.logo ? `<img src="${best.logo}" style="width:28px;height:28px;" onerror="this.style.display='none'">` : ''}
        <strong style="font-size:15px;">${best.name || '-'}</strong>
      </div>
      <div><span style="font-size:36px;font-weight:800;color:var(--accent);font-family:var(--mono);">${best.ppg_allowed || 0}</span> <span style="font-size:13px;color:var(--text2);">PTS / partido</span></div>
      <div style="font-size:12px;color:var(--accent);margin-top:6px;">${(best.ppg_allowed - avg).toFixed(2)} vs media de equipos</div>
    </div>
    <div style="background:var(--surface);border:2px solid rgba(255,107,107,0.25);border-radius:16px;padding:20px;">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
        <span style="font-size:11px;color:var(--danger);font-weight:700;letter-spacing:1px;">DEFENSA MÁS PERMISIVA</span>
        <span style="font-size:18px;">⚠️</span>
      </div>
      <div style="display:flex;align-items:center;gap:10px;margin-bottom:10px;">
        ${worst.logo ? `<img src="${worst.logo}" style="width:28px;height:28px;" onerror="this.style.display='none'">` : ''}
        <strong style="font-size:15px;">${worst.name || '-'}</strong>
      </div>
      <div><span style="font-size:36px;font-weight:800;color:var(--danger);font-family:var(--mono);">${worst.ppg_allowed || 0}</span> <span style="font-size:13px;color:var(--text2);">PTS / partido</span></div>
      <div style="font-size:12px;color:var(--danger);margin-top:6px;">+${(worst.ppg_allowed - avg).toFixed(2)} vs media de equipos</div>
    </div>
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:20px;">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
        <span style="font-size:11px;color:var(--text2);font-weight:700;letter-spacing:1px;">PROMEDIO DE LIGA</span>
        <span style="font-size:18px;">📊</span>
      </div>
      <div style="display:flex;align-items:center;gap:10px;margin-bottom:10px;">
        <strong style="font-size:15px;">Media de ${data.count} equipos</strong>
      </div>
      <div><span style="font-size:36px;font-weight:800;color:var(--text);font-family:var(--mono);">${avg}</span> <span style="font-size:13px;color:var(--text2);">PTS / partido</span></div>
    </div>
  </div>`;

  // Rankings table
  html += `
  <div style="padding:0 24px;">
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:16px;overflow:hidden;">
      <div style="padding:16px 20px;border-bottom:1px solid var(--border);display:flex;justify-content:space-between;align-items:center;">
        <h3 style="font-size:15px;font-weight:700;">PTS permitido</h3>
      </div>
      <table style="width:100%;border-collapse:collapse;font-size:13px;">
        <thead>
          <tr style="border-bottom:1px solid var(--border);color:var(--text3);font-size:11px;text-transform:uppercase;letter-spacing:1px;">
            <th style="text-align:left;padding:12px 16px;">Puesto</th>
            <th style="text-align:left;padding:12px;">Equipo</th>
            <th style="text-align:center;padding:12px;">PTS / partido</th>
            <th style="text-align:center;padding:12px;">PTS anotados</th>
            <th style="text-align:center;padding:12px;">Diferencia</th>
            <th style="text-align:center;padding:12px;">Record</th>
          </tr>
        </thead>
        <tbody>
          ${data.teams.map(function(t) {
            const diffColor = t.ppg_allowed < avg ? 'var(--accent)' : 'var(--danger)';
            const diff = (t.ppg_allowed - avg).toFixed(1);
            const diffSign = t.ppg_allowed < avg ? '' : '+';
            const ptsDiffColor = t.pts_diff > 0 ? 'var(--accent)' : 'var(--danger)';
            return `<tr style="border-bottom:1px solid var(--border);transition:background 0.15s;" onmouseover="this.style.background='var(--surface2)'" onmouseout="this.style.background=''">
              <td style="padding:10px 16px;font-weight:700;color:var(--text3);">#${t.rank}</td>
              <td style="padding:10px 12px;">
                <div style="display:flex;align-items:center;gap:10px;">
                  ${t.logo ? `<img src="${t.logo}" style="width:24px;height:24px;" onerror="this.style.display='none'">` : ''}
                  <span style="font-weight:600;">${t.name}</span>
                  <span style="font-size:10px;color:var(--text3);">${t.conference || ''}</span>
                </div>
              </td>
              <td style="text-align:center;padding:10px 12px;">
                <span style="font-family:var(--mono);font-weight:800;font-size:16px;color:${diffColor};">${t.ppg_allowed}</span>
                <div style="font-size:10px;color:${diffColor};">${diffSign}${diff}</div>
              </td>
              <td style="text-align:center;padding:10px 12px;font-family:var(--mono);font-weight:600;">${t.ppg_scored}</td>
              <td style="text-align:center;padding:10px 12px;">
                <span style="font-family:var(--mono);font-weight:700;color:${ptsDiffColor};">${t.pts_diff > 0 ? '+' : ''}${t.pts_diff}</span>
              </td>
              <td style="text-align:center;padding:10px 12px;font-family:var(--mono);font-size:12px;">${t.wins}-${t.losses}</td>
            </tr>`;
          }).join('')}
        </tbody>
      </table>
    </div>
  </div>`;

  el.innerHTML = html;
}

// ============ NBA/NFL MATCH DETAIL PANEL (FutIQ style) ============
async function openSportMatchDetail(matchId, home, away, startTime, sport) {
  const overlay = document.createElement("div");
  overlay.className = "match-overlay";
  overlay.id = "matchOverlay";
  overlay.onclick = (e) => { if(e.target === overlay) closeMatchDetail(); };

  const homeLogo = teamLogoUrl(home) || "";
  const awayLogo = teamLogoUrl(away) || "";
  const timeStr = startTime ? new Date(startTime).toLocaleTimeString("es-MX",{hour:"2-digit",minute:"2-digit"}) : "";
  const dateStr = startTime ? new Date(startTime).toLocaleDateString("es-MX",{day:"numeric",month:"short",year:"numeric"}) : "";
  const sportLabel = sport.toUpperCase();
  const sportIcon = sport==="nba" ? "🏀" : sport==="nfl" ? "🏈" : "🏒";

  overlay.innerHTML = `
    <div class="match-panel">
      <button class="match-close" onclick="closeMatchDetail()">✕</button>
      <div class="match-hero" style="background:linear-gradient(135deg,#0d1117 0%,#1a2332 50%,#0d1117 100%);">
        <div class="match-hero-status" style="color:var(--accent);font-size:11px;letter-spacing:2px;">${sportLabel} · CENTRO DEL PARTIDO</div>
        <div style="position:absolute;top:12px;right:16px;font-size:11px;color:var(--text3);">Programado</div>
        <div class="match-hero-teams">
          <div class="match-hero-team">
            ${homeLogo ? `<img src="${homeLogo}" onerror="this.style.display='none'" style="width:72px;height:72px;">` : `<div style="width:72px;height:72px;display:flex;align-items:center;justify-content:center;font-size:24px;font-weight:800;color:var(--text2);margin:0 auto 8px">${home.substring(0,3).toUpperCase()}</div>`}
            <div class="match-hero-team-name">${home}</div>
            <div class="match-hero-team-role">Visitante</div>
          </div>
          <div class="match-hero-center">
            <div class="match-hero-time" style="font-size:28px;font-weight:800;">${timeStr}</div>
            <div class="match-hero-time-label">${dateStr}</div>
            <div style="font-size:11px;color:var(--text3);margin-top:4px;">Temporada regular</div>
          </div>
          <div class="match-hero-team">
            ${awayLogo ? `<img src="${awayLogo}" onerror="this.style.display='none'" style="width:72px;height:72px;">` : `<div style="width:72px;height:72px;display:flex;align-items:center;justify-content:center;font-size:24px;font-weight:800;color:var(--text2);margin:0 auto 8px">${away.substring(0,3).toUpperCase()}</div>`}
            <div class="match-hero-team-name">${away}</div>
            <div class="match-hero-team-role">Local</div>
          </div>
        </div>
      </div>
      <div class="match-content" id="sportMatchContent">
        <div class="loading"><div class="spinner"></div><p style="color:var(--text2);margin-top:12px;">Cargando análisis...</p></div>
      </div>
    </div>
  `;
  document.body.appendChild(overlay);
  document.body.style.overflow = "hidden";

  // Fetch odds data
  const data = await api("/api/match/" + sport + "/" + matchId);
  const el = document.getElementById("sportMatchContent");
  if (!el) return;

  if (!data || data.error) {
    el.innerHTML = '<p style="color:var(--text2);text-align:center;padding:40px;">No hay datos disponibles para este partido.</p>';
    return;
  }

  // Calculate probabilities from best odds (American to implied probability)
  function amToProb(am) {
    if (!am || am === 0) return 0;
    if (am > 0) return Math.round(100 / (am + 100) * 1000) / 10;
    return Math.round(Math.abs(am) / (Math.abs(am) + 100) * 1000) / 10;
  }
  function amToDec(am) {
    if (!am || am === 0) return 0;
    return am > 0 ? Math.round((am/100+1)*100)/100 : Math.round((100/Math.abs(am)+1)*100)/100;
  }
  function fmtAm(am) {
    if (!am) return '-';
    return am > 0 ? '+'+am : ''+am;
  }

  const bo = data.best_odds || {};
  const homeProb = amToProb(bo.home);
  const awayProb = amToProb(bo.away);
  const homeDec = amToDec(bo.home);
  const awayDec = amToDec(bo.away);

  // Find spread and totals from first bookmaker
  let spreadHome = null, spreadAway = null, totalOver = null, totalUnder = null;
  const spreads = data.spreads || [];
  const totals = data.totals || [];
  if (spreads.length) {
    spreadHome = spreads.find(s => s.team_name === home || s.team === "home");
    spreadAway = spreads.find(s => s.team_name === away || s.team === "away");
  }
  if (totals.length) {
    totalOver = totals.find(t => t.type === "Over");
    totalUnder = totals.find(t => t.type === "Under");
  }

  // Determine projected spread from probability difference
  const probDiff = homeProb - awayProb;
  const projSpread = probDiff > 0 ? -Math.round(probDiff / 5 * 10) / 10 : Math.round(Math.abs(probDiff) / 5 * 10) / 10;
  const projTeam = probDiff > 0 ? home.split(' ').pop().substring(0,3).toUpperCase() : away.split(' ').pop().substring(0,3).toUpperCase();

  // Build the detail HTML
  let html = '';

  // === GANADOR DEL PARTIDO ===
  const homeBarW = Math.max(homeProb, 5);
  const awayBarW = Math.max(awayProb, 5);
  html += `
  <div style="background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:20px;margin:16px;">
    <h3 style="color:var(--text);font-size:15px;font-weight:700;margin-bottom:16px;">${sportIcon} Ganador del partido</h3>
    <div style="display:flex;justify-content:space-between;align-items:flex-start;">
      <div style="text-align:center;flex:1;">
        ${homeLogo ? `<img src="${homeLogo}" style="width:36px;height:36px;margin-bottom:6px;" onerror="this.style.display='none'">` : ''}
        <div style="font-size:12px;color:var(--text2);font-weight:600;">${home.split(' ').pop()}</div>
        <div style="font-size:32px;font-weight:800;color:${homeProb>awayProb?'var(--accent)':'var(--danger)'};">${homeProb}<span style="font-size:16px;">%</span></div>
        <div style="font-size:12px;color:var(--text3);">Cuota ${homeDec}</div>
      </div>
      <div style="text-align:center;flex:0 0 60px;padding-top:30px;">
        <div style="font-size:11px;color:var(--text3);">VS</div>
      </div>
      <div style="text-align:center;flex:1;">
        ${awayLogo ? `<img src="${awayLogo}" style="width:36px;height:36px;margin-bottom:6px;" onerror="this.style.display='none'">` : ''}
        <div style="font-size:12px;color:var(--text2);font-weight:600;">${away.split(' ').pop()}</div>
        <div style="font-size:32px;font-weight:800;color:${awayProb>homeProb?'var(--accent)':'var(--danger)'};">${awayProb}<span style="font-size:16px;">%</span></div>
        <div style="font-size:12px;color:var(--text3);">Cuota ${awayDec}</div>
      </div>
    </div>
    <div style="display:flex;gap:3px;margin-top:16px;border-radius:6px;overflow:hidden;">
      <div style="flex:${homeBarW};height:10px;background:var(--accent);border-radius:6px 0 0 6px;"></div>
      <div style="flex:${awayBarW};height:10px;background:var(--danger);border-radius:0 6px 6px 0;"></div>
    </div>
    <div style="display:flex;justify-content:space-between;margin-top:6px;font-size:11px;color:var(--text3);">
      <span>${data.h2h && data.h2h[0] ? data.h2h[0].bookmaker || 'Best Odds' : 'Best Odds'}</span>
      <span>Momios americanos</span>
    </div>
  </div>`;

  // === HÁNDICAP / SPREAD ===
  if (spreadHome || spreadAway) {
    const shLine = spreadHome ? spreadHome.line : '';
    const saLine = spreadAway ? spreadAway.line : '';
    const shPrice = spreadHome ? spreadHome.price : 0;
    const saPrice = spreadAway ? spreadAway.price : 0;
    const shProb = amToProb(shPrice);
    const saProb = amToProb(saPrice);
    html += `
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:20px;margin:0 16px 16px;">
      <h3 style="color:var(--text);font-size:15px;font-weight:700;margin-bottom:12px;">📏 Hándicap</h3>
      <div style="text-align:center;margin-bottom:16px;">
        <div style="font-size:11px;color:var(--text3);margin-bottom:4px;">Proyección BetIQ</div>
        <div style="font-size:24px;font-weight:800;color:var(--accent);">${projTeam} ${projSpread > 0 ? '+' : ''}${projSpread}</div>
      </div>
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <div style="text-align:center;flex:1;">
          <div style="font-size:13px;font-weight:700;color:var(--text);">${home.split(' ').pop()}</div>
          <div style="font-size:11px;color:var(--text3);">${shLine > 0 ? '+' : ''}${shLine}</div>
          <div style="font-size:24px;font-weight:800;color:${shProb>saProb?'var(--accent)':'var(--text)'};">${shProb}%</div>
          <button class="odds-btn" onclick="event.stopPropagation();addToTicketBuilder('${home.replace(/'/g,"\\'")} ${shLine>0?'+':''}${shLine}','${home.replace(/'/g,"\\'")}','${away.replace(/'/g,"\\'")}',${amToDec(shPrice)},'${startTime}','${sport}')" style="margin-top:6px;padding:6px 16px;">
            <span class="odds-label">Spread</span><span class="odds-val" style="color:#4dabf7;">${fmtAm(shPrice)}</span>
          </button>
        </div>
        <div style="text-align:center;flex:1;">
          <div style="font-size:13px;font-weight:700;color:var(--text);">${away.split(' ').pop()}</div>
          <div style="font-size:11px;color:var(--text3);">${saLine > 0 ? '+' : ''}${saLine}</div>
          <div style="font-size:24px;font-weight:800;color:${saProb>shProb?'var(--accent)':'var(--text)'};">${saProb}%</div>
          <button class="odds-btn" onclick="event.stopPropagation();addToTicketBuilder('${away.replace(/'/g,"\\'")} ${saLine>0?'+':''}${saLine}','${home.replace(/'/g,"\\'")}','${away.replace(/'/g,"\\'")}',${amToDec(saPrice)},'${startTime}','${sport}')" style="margin-top:6px;padding:6px 16px;">
            <span class="odds-label">Spread</span><span class="odds-val" style="color:#4dabf7;">${fmtAm(saPrice)}</span>
          </button>
        </div>
      </div>
    </div>`;
  }

  // === TOTAL (OVER/UNDER) ===
  if (totalOver || totalUnder) {
    const oLine = totalOver ? totalOver.line : '';
    const uLine = totalUnder ? totalUnder.line : '';
    const oPrice = totalOver ? totalOver.price : 0;
    const uPrice = totalUnder ? totalUnder.price : 0;
    const oProb = amToProb(oPrice);
    const uProb = amToProb(uPrice);
    html += `
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:20px;margin:0 16px 16px;">
      <h3 style="color:var(--text);font-size:15px;font-weight:700;margin-bottom:16px;">🎯 Total de puntos</h3>
      <div style="text-align:center;margin-bottom:12px;">
        <div style="font-size:11px;color:var(--text3);">Línea</div>
        <div style="font-size:28px;font-weight:800;color:var(--text);">${oLine || uLine}</div>
      </div>
      <div style="display:flex;gap:12px;justify-content:center;">
        <button class="odds-btn" onclick="event.stopPropagation();addToTicketBuilder('Over ${oLine}','${home.replace(/'/g,"\\'")}','${away.replace(/'/g,"\\'")}',${amToDec(oPrice)},'${startTime}','${sport}')" style="padding:12px 24px;flex:1;max-width:180px;">
          <span class="odds-label">OVER ${oLine}</span><span class="odds-val" style="color:#ff9f43;font-size:16px;">${fmtAm(oPrice)}</span>
        </button>
        <button class="odds-btn" onclick="event.stopPropagation();addToTicketBuilder('Under ${uLine}','${home.replace(/'/g,"\\'")}','${away.replace(/'/g,"\\'")}',${amToDec(uPrice)},'${startTime}','${sport}')" style="padding:12px 24px;flex:1;max-width:180px;">
          <span class="odds-label">UNDER ${uLine}</span><span class="odds-val" style="color:#a29bfe;font-size:16px;">${fmtAm(uPrice)}</span>
        </button>
      </div>
    </div>`;
  }

  // === MOMIOS POR CASA DE APUESTAS ===
  if (data.h2h && data.h2h.length > 1) {
    html += `
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:20px;margin:0 16px 16px;">
      <h3 style="color:var(--text);font-size:15px;font-weight:700;margin-bottom:12px;">📊 Comparar casas de apuestas</h3>
      <table style="width:100%;font-size:12px;border-collapse:collapse;">
        <tr style="color:var(--text3);border-bottom:1px solid var(--border);">
          <th style="text-align:left;padding:8px 4px;">Casa</th>
          <th style="text-align:center;padding:8px 4px;">${home.split(' ').pop()}</th>
          <th style="text-align:center;padding:8px 4px;">${away.split(' ').pop()}</th>
        </tr>
        ${data.h2h.map(h => `
          <tr style="border-bottom:1px solid var(--border);">
            <td style="padding:8px 4px;color:var(--text2);">${h.bookmaker||''}</td>
            <td style="padding:8px 4px;text-align:center;font-family:var(--mono);font-weight:700;color:${(h.home||0)>0?'var(--accent)':'var(--text)'};">${fmtAm(h.home)}</td>
            <td style="padding:8px 4px;text-align:center;font-family:var(--mono);font-weight:700;color:${(h.away||0)>0?'var(--accent)':'var(--text)'};">${fmtAm(h.away)}</td>
          </tr>
        `).join('')}
      </table>
    </div>`;
  }

  // === GUARDAR COMO TICKET ===
  html += `
  <div style="padding:0 16px 20px;">
    <div style="background:var(--surface);border:1px solid var(--accent-border);border-radius:16px;padding:20px;">
      <div style="font-weight:700;color:var(--accent);margin-bottom:14px;font-size:14px;">🎫 Agregar al Ticket</div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;">
        <button onclick="addToTicketBuilder('Gana ${home.replace(/'/g,"\\'")}','${home.replace(/'/g,"\\'")}','${away.replace(/'/g,"\\'")}',${homeDec},'${startTime}','${sport}');closeMatchDetail()" style="padding:12px;background:var(--accent);color:var(--bg);border:none;border-radius:10px;font-weight:700;cursor:pointer;font-size:13px;">Gana ${home.split(' ').pop()}<br><span style="font-size:11px;opacity:0.8;">@ ${homeDec}</span></button>
        <button onclick="addToTicketBuilder('Gana ${away.replace(/'/g,"\\'")}','${home.replace(/'/g,"\\'")}','${away.replace(/'/g,"\\'")}',${awayDec},'${startTime}','${sport}');closeMatchDetail()" style="padding:12px;background:var(--danger);color:white;border:none;border-radius:10px;font-weight:700;cursor:pointer;font-size:13px;">Gana ${away.split(' ').pop()}<br><span style="font-size:11px;opacity:0.8;">@ ${awayDec}</span></button>
      </div>
    </div>
  </div>`;

  el.innerHTML = html;
}

const _origOpenMatch = openMatchDetail;
openMatchDetail = async function(...args) {
  window._advancedStats = null;
  await _origOpenMatch(...args);
};

// =============================================================
// TEAM FORM DASHBOARD (Futbol + NBA/NFL/NHL)
// =============================================================
let _teamSearchTimer = null;
let _formSport = "futbol";

const US_TEAMS = {
  nba: ["Atlanta Hawks","Boston Celtics","Brooklyn Nets","Charlotte Hornets","Chicago Bulls","Cleveland Cavaliers","Dallas Mavericks","Denver Nuggets","Detroit Pistons","Golden State Warriors","Houston Rockets","Indiana Pacers","Los Angeles Clippers","Los Angeles Lakers","Memphis Grizzlies","Miami Heat","Milwaukee Bucks","Minnesota Timberwolves","New Orleans Pelicans","New York Knicks","Oklahoma City Thunder","Orlando Magic","Philadelphia 76ers","Phoenix Suns","Portland Trail Blazers","Sacramento Kings","San Antonio Spurs","Toronto Raptors","Utah Jazz","Washington Wizards"],
  nfl: ["Arizona Cardinals","Atlanta Falcons","Baltimore Ravens","Buffalo Bills","Carolina Panthers","Chicago Bears","Cincinnati Bengals","Cleveland Browns","Dallas Cowboys","Denver Broncos","Detroit Lions","Green Bay Packers","Houston Texans","Indianapolis Colts","Jacksonville Jaguars","Kansas City Chiefs","Las Vegas Raiders","Los Angeles Chargers","Los Angeles Rams","Miami Dolphins","Minnesota Vikings","New England Patriots","New Orleans Saints","New York Giants","New York Jets","Philadelphia Eagles","Pittsburgh Steelers","San Francisco 49ers","Seattle Seahawks","Tampa Bay Buccaneers","Tennessee Titans","Washington Commanders"],
  nhl: ["Anaheim Ducks","Arizona Coyotes","Boston Bruins","Buffalo Sabres","Calgary Flames","Carolina Hurricanes","Chicago Blackhawks","Colorado Avalanche","Columbus Blue Jackets","Dallas Stars","Detroit Red Wings","Edmonton Oilers","Florida Panthers","Los Angeles Kings","Minnesota Wild","Montreal Canadiens","Nashville Predators","New Jersey Devils","New York Islanders","New York Rangers","Ottawa Senators","Philadelphia Flyers","Pittsburgh Penguins","San Jose Sharks","Seattle Kraken","St. Louis Blues","Tampa Bay Lightning","Toronto Maple Leafs","Vancouver Canucks","Vegas Golden Knights","Washington Capitals","Winnipeg Jets"],
};

function setFormSport(sport) {
  _formSport = sport;
  // Update button styles
  ["Futbol","Nba","Nfl","Nhl"].forEach(s => {
    const btn = document.getElementById("formSport" + s);
    if (btn) {
      if (s.toLowerCase() === sport || (sport === "futbol" && s === "Futbol")) {
        btn.style.background = "var(--accent)";
        btn.style.color = "var(--bg)";
      } else {
        btn.style.background = "var(--card)";
        btn.style.color = "var(--text)";
      }
    }
  });
  document.getElementById("teamSearchInput").value = "";
  document.getElementById("teamSearchResults").style.display = "none";
  const placeholders = {futbol:"Real Madrid, Barcelona, Liverpool",nba:"Lakers, Celtics, Warriors",nfl:"Chiefs, Cowboys, Eagles",nhl:"Bruins, Rangers, Oilers"};
  document.getElementById("teamSearchInput").placeholder = "Buscar equipo... (ej: " + (placeholders[sport]||"") + ")";
}

function debounceTeamSearch(query) {
  clearTimeout(_teamSearchTimer);
  if (query.length < 2) {
    document.getElementById("teamSearchResults").style.display = "none";
    return;
  }
  _teamSearchTimer = setTimeout(() => searchTeams(query), 350);
}

async function searchTeams(query) {
  const el = document.getElementById("teamSearchResults");
  el.style.display = "block";
  el.innerHTML = '<div style="padding:12px;color:var(--text2);text-align:center;">Buscando...</div>';

  if (_formSport === "futbol") {
    // Football: use API search
    const data = await api(`/api/team/search/${encodeURIComponent(query)}`);
    if (!data || !data.length) {
      el.innerHTML = '<div style="padding:12px;color:var(--text2);text-align:center;">No se encontraron equipos</div>';
      return;
    }
    el.innerHTML = data.map(t => `
      <div onclick="selectTeam('${t.name.replace(/'/g, "\\'")}','${t.logo}')" style="display:flex;align-items:center;gap:10px;padding:10px 14px;cursor:pointer;border-bottom:1px solid var(--border);transition:background 0.15s;" onmouseenter="this.style.background='var(--surface)'" onmouseleave="this.style.background='transparent'">
        <img src="${t.logo}" alt="" style="width:28px;height:28px;border-radius:4px;" onerror="this.style.display='none'">
        <div>
          <div style="font-weight:600;font-size:14px;">${t.name}</div>
          <div style="font-size:11px;color:var(--text2);">${t.country || ''}</div>
        </div>
      </div>
    `).join('');
  } else {
    // US sports: local filter
    const teams = (US_TEAMS[_formSport] || []).filter(t => t.toLowerCase().includes(query.toLowerCase()));
    if (!teams.length) {
      el.innerHTML = '<div style="padding:12px;color:var(--text2);text-align:center;">No se encontraron equipos</div>';
      return;
    }
    const icons = {nba:"🏀",nfl:"🏈",nhl:"🏒"};
    el.innerHTML = teams.map(t => `
      <div onclick="selectTeam('${t.replace(/'/g, "\\'")}','')" style="display:flex;align-items:center;gap:10px;padding:10px 14px;cursor:pointer;border-bottom:1px solid var(--border);transition:background 0.15s;" onmouseenter="this.style.background='var(--surface)'" onmouseleave="this.style.background='transparent'">
        <span style="font-size:22px;">${icons[_formSport]||'🏅'}</span>
        <div style="font-weight:600;font-size:14px;">${t}</div>
      </div>
    `).join('');
  }
}

async function selectTeam(name, logo) {
  document.getElementById("teamSearchResults").style.display = "none";
  document.getElementById("teamSearchInput").value = name;
  const el = document.getElementById("teamFormContent");
  el.innerHTML = '<div style="text-align:center;padding:40px;"><div class="loader"></div><div style="margin-top:12px;color:var(--text2);">Cargando forma de ' + name + '...</div></div>';

  let endpoint;
  if (_formSport === "futbol") {
    endpoint = `/api/team/form/${encodeURIComponent(name)}`;
  } else {
    endpoint = `/api/team/form-us/${_formSport}/${encodeURIComponent(name)}`;
  }

  const data = await api(endpoint);
  if (!data || data.error) {
    el.innerHTML = '<div style="text-align:center;padding:40px;color:var(--danger);">Error: ' + (data?.error || 'No data') + '</div>';
    return;
  }
  renderTeamForm(data);
}

function renderTeamForm(data) {
  const el = document.getElementById("teamFormContent");
  const t = data.team;
  const s = data.stats;
  const sp = data.splits;
  const tr = data.trend;

  // Form badges
  const formBadges = data.form.split('').map(r => {
    const c = r === 'W' ? '#22c55e' : r === 'D' ? '#eab308' : '#ef4444';
    return `<span style="display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;border-radius:6px;background:${c};color:white;font-weight:700;font-size:12px;">${r === 'W' ? 'G' : r === 'D' ? 'E' : 'P'}</span>`;
  }).join(' ');

  // Trend color
  const trendColor = tr.direction === 'subiendo' ? '#22c55e' : tr.direction === 'bajando' ? '#ef4444' : '#eab308';
  const trendLabel = tr.direction === 'subiendo' ? 'Mejorando' : tr.direction === 'bajando' ? 'Empeorando' : 'Estable';

  // Mini chart SVG
  const chartSvg = renderFormChart(data.chart);

  let html = `
  <div style="padding:0 16px;">
    <!-- Header -->
    <div style="background:var(--card);border-radius:16px;padding:20px;margin-bottom:12px;display:flex;align-items:center;gap:16px;">
      <img src="${t.logo}" alt="${t.name}" style="width:56px;height:56px;border-radius:8px;" onerror="this.style.display='none'">
      <div style="flex:1;">
        <div style="font-size:20px;font-weight:800;color:var(--text);">${t.name}</div>
        <div style="display:flex;align-items:center;gap:8px;margin-top:6px;">
          ${formBadges}
          <span style="margin-left:8px;padding:4px 10px;border-radius:20px;background:${trendColor}22;color:${trendColor};font-size:12px;font-weight:700;">${tr.icon} ${trendLabel}</span>
        </div>
      </div>
    </div>

    <!-- Stats Grid -->
    ${_formSport === 'futbol' ? `
    <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-bottom:12px;">
      ${_statBox('Partidos', s.games, '#6366f1')}
      ${_statBox('Victorias', s.wins, '#22c55e')}
      ${_statBox('Empates', s.draws, '#eab308')}
      ${_statBox('Derrotas', s.losses, '#ef4444')}
      ${_statBox('PPG', s.ppg, '#8b5cf6')}
      ${_statBox('Goles/P', s.avg_scored, '#06b6d4')}
      ${_statBox('Enc/P', s.avg_conceded, '#f97316')}
      ${_statBox('Over 2.5', s.over_25_pct + '%', '#22c55e')}
    </div>
    <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-bottom:12px;">
      ${_statBox('Tiros/P', s.avg_shots, '#8b5cf6')}
      ${_statBox('A puerta', s.avg_shots_on, '#06b6d4')}
      ${_statBox('Corners/P', s.avg_corners, '#f59e0b')}
      ${_statBox('Posesion', s.avg_possession ? s.avg_possession + '%' : '-', '#3b82f6')}
      ${_statBox('Clean Sheets', s.clean_sheets, '#22c55e')}
      ${_statBox('No anoto', s.failed_to_score, '#ef4444')}
      ${_statBox('Win Rate', Math.round(s.wins / s.games * 100) + '%', '#22c55e')}
      ${_statBox('GolDiff/P', (s.avg_scored - s.avg_conceded).toFixed(2), s.avg_scored > s.avg_conceded ? '#22c55e' : '#ef4444')}
    </div>
    ` : `
    <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-bottom:12px;">
      ${_statBox('Partidos', s.games, '#6366f1')}
      ${_statBox('Victorias', s.wins, '#22c55e')}
      ${_statBox('Derrotas', s.losses, '#ef4444')}
      ${_statBox('Win Rate', s.games > 0 ? Math.round(s.wins / s.games * 100) + '%' : '-', '#8b5cf6')}
      ${_statBox('Pts/P', s.avg_scored, '#06b6d4')}
      ${_statBox('Pts Enc/P', s.avg_conceded, '#f97316')}
      ${_statBox('Diff/P', (s.avg_scored - s.avg_conceded).toFixed(1), s.avg_scored > s.avg_conceded ? '#22c55e' : '#ef4444')}
      ${_statBox('Blanqueadas', s.clean_sheets, '#22c55e')}
    </div>
    `}

    <!-- Trend Chart -->
    <div style="background:var(--card);border-radius:16px;padding:16px;margin-bottom:12px;">
      <div style="font-weight:700;font-size:15px;margin-bottom:12px;color:var(--text);">Tendencia de Rendimiento</div>
      <div style="display:flex;gap:16px;margin-bottom:12px;">
        <div style="font-size:12px;color:var(--text2);">
          PPG ultimos 5: <span style="color:${trendColor};font-weight:700;">${tr.recent_ppg.toFixed(2)}</span>
          ${tr.prev_ppg !== tr.recent_ppg ? ` vs previos 5: <span style="font-weight:600;">${tr.prev_ppg.toFixed(2)}</span>` : ''}
        </div>
        <div style="font-size:12px;color:var(--text2);">
          Goles ultimos 5: <span style="font-weight:700;">${tr.recent_avg_goals.toFixed(1)}</span>
          ${tr.prev_avg_goals !== null ? ` vs previos: <span style="font-weight:600;">${tr.prev_avg_goals.toFixed(1)}</span>` : ''}
        </div>
      </div>
      ${chartSvg}
    </div>

    <!-- Home / Away Splits -->
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px;">
      <div style="background:var(--card);border-radius:16px;padding:16px;">
        <div style="font-weight:700;font-size:14px;margin-bottom:10px;color:var(--accent);">🏠 Local</div>
        ${_splitStats(sp.home)}
      </div>
      <div style="background:var(--card);border-radius:16px;padding:16px;">
        <div style="font-weight:700;font-size:14px;margin-bottom:10px;color:var(--danger);">✈️ Visitante</div>
        ${_splitStats(sp.away)}
      </div>
    </div>

    <!-- Recent Matches Table -->
    <div style="background:var(--card);border-radius:16px;padding:16px;margin-bottom:20px;">
      <div style="font-weight:700;font-size:15px;margin-bottom:12px;color:var(--text);">Ultimos Partidos</div>
      <div style="overflow-x:auto;">
        <table style="width:100%;border-collapse:collapse;font-size:13px;">
          <thead>
            <tr style="color:var(--text2);font-size:11px;text-transform:uppercase;">
              <th style="text-align:left;padding:6px 8px;">Fecha</th>
              <th style="text-align:left;padding:6px 8px;">Rival</th>
              <th style="text-align:center;padding:6px 8px;">L/V</th>
              <th style="text-align:center;padding:6px 8px;">${_formSport === 'futbol' ? 'Goles' : 'Score'}</th>
              <th style="text-align:center;padding:6px 8px;">Res</th>
              <th style="text-align:left;padding:6px 8px;">Liga</th>
            </tr>
          </thead>
          <tbody>
            ${data.matches.map(m => {
              const rc = m.result === 'W' ? '#22c55e' : m.result === 'D' ? '#eab308' : '#ef4444';
              const rl = m.result === 'W' ? 'G' : m.result === 'D' ? 'E' : 'P';
              const dt = m.date ? new Date(m.date).toLocaleDateString('es-MX', {day:'2-digit',month:'short'}) : '-';
              return `<tr style="border-top:1px solid var(--border);">
                <td style="padding:8px;">${dt}</td>
                <td style="padding:8px;">
                  <div style="display:flex;align-items:center;gap:6px;">
                    <img src="${m.opponent_logo}" style="width:20px;height:20px;border-radius:3px;" onerror="this.style.display='none'">
                    ${m.opponent}
                  </div>
                </td>
                <td style="text-align:center;padding:8px;">${m.home_away === 'H' ? '🏠' : '✈️'}</td>
                <td style="text-align:center;padding:8px;font-weight:700;">${m.scored} - ${m.conceded}</td>
                <td style="text-align:center;padding:8px;"><span style="display:inline-flex;align-items:center;justify-content:center;width:24px;height:24px;border-radius:5px;background:${rc};color:white;font-weight:700;font-size:11px;">${rl}</span></td>
                <td style="padding:8px;">
                  <div style="display:flex;align-items:center;gap:4px;">
                    <img src="${m.league_logo}" style="width:16px;height:16px;" onerror="this.style.display='none'">
                    <span style="font-size:11px;color:var(--text2);">${m.league}</span>
                  </div>
                </td>
              </tr>`;
            }).join('')}
          </tbody>
        </table>
      </div>
    </div>
  </div>`;

  el.innerHTML = html;
}

function _statBox(label, value, color) {
  return `<div style="background:var(--card);border-radius:12px;padding:12px;text-align:center;">
    <div style="font-size:18px;font-weight:800;color:${color};">${value}</div>
    <div style="font-size:10px;color:var(--text2);margin-top:2px;">${label}</div>
  </div>`;
}

function _splitStats(sp) {
  if (!sp || sp.games === 0) return '<div style="color:var(--text2);font-size:12px;">Sin datos</div>';
  const isUS = _formSport !== 'futbol';
  const scoreLabel = isUS ? 'Pts' : 'Goles';
  return `
    <div style="font-size:12px;line-height:2;">
      <div>Partidos: <b>${sp.games}</b></div>
      <div>Record: <span style="color:#22c55e;font-weight:700;">${sp.wins}G</span>${!isUS ? ` <span style="color:#eab308;font-weight:700;">${sp.draws}E</span>` : ''} <span style="color:#ef4444;font-weight:700;">${sp.losses}P</span></div>
      <div>Win Rate: <b>${sp.win_pct}%</b></div>
      <div>${scoreLabel}: <b style="color:#22c55e;">${sp.avg_scored}</b> / Enc: <b style="color:#ef4444;">${sp.avg_conceded}</b></div>
    </div>`;
}

function renderFormChart(chartData) {
  if (!chartData || !chartData.length) return '';
  const W = 500, H = 160, pad = 30;
  const n = chartData.length;
  const maxG = Math.max(...chartData.map(d => Math.max(d.scored, d.conceded)), 4);
  const stepX = (W - pad * 2) / Math.max(n - 1, 1);

  let scoredPath = '', concededPath = '', dots = '';
  chartData.forEach((d, i) => {
    const x = pad + i * stepX;
    const ys = H - pad - (d.scored / maxG) * (H - pad * 2);
    const yc = H - pad - (d.conceded / maxG) * (H - pad * 2);
    if (i === 0) { scoredPath += `M${x},${ys}`; concededPath += `M${x},${yc}`; }
    else { scoredPath += ` L${x},${ys}`; concededPath += ` L${x},${yc}`; }

    const rc = d.result === 'W' ? '#22c55e' : d.result === 'D' ? '#eab308' : '#ef4444';
    dots += `<circle cx="${x}" cy="${ys}" r="4" fill="#22c55e" stroke="var(--bg)" stroke-width="1.5"/>`;
    dots += `<circle cx="${x}" cy="${yc}" r="4" fill="#ef4444" stroke="var(--bg)" stroke-width="1.5"/>`;
    // Result indicator at bottom
    dots += `<rect x="${x-8}" y="${H-18}" width="16" height="14" rx="3" fill="${rc}"/>`;
    dots += `<text x="${x}" y="${H-8}" text-anchor="middle" fill="white" font-size="8" font-weight="700">${d.result === 'W' ? 'G' : d.result === 'D' ? 'E' : 'P'}</text>`;
  });

  return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;">
    <line x1="${pad}" y1="${H-pad}" x2="${W-pad}" y2="${H-pad}" stroke="var(--border)" stroke-width="0.5"/>
    <text x="${pad-4}" y="${pad+4}" fill="var(--text2)" font-size="9" text-anchor="end">${maxG}</text>
    <text x="${pad-4}" y="${H-pad+4}" fill="var(--text2)" font-size="9" text-anchor="end">0</text>
    <path d="${scoredPath}" fill="none" stroke="#22c55e" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
    <path d="${concededPath}" fill="none" stroke="#ef4444" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="6,3"/>
    ${dots}
    <circle cx="${W-90}" cy="12" r="4" fill="#22c55e"/><text x="${W-82}" y="16" fill="var(--text2)" font-size="10">Anotados</text>
    <circle cx="${W-90}" cy="28" r="4" fill="#ef4444"/><text x="${W-82}" y="32" fill="var(--text2)" font-size="10">Recibidos</text>
  </svg>`;
}

// =============================================================
// PLAYER PROPS
// =============================================================
let _propsSport = "nba";

async function loadPropsEvents(sport) {
  _propsSport = sport;
  // Update buttons
  ["Nba","Nfl","Nhl","Futbol"].forEach(s => {
    const btn = document.getElementById("propsSport" + s);
    if (btn) {
      if (s.toLowerCase() === sport) {
        btn.style.background = "var(--accent)";
        btn.style.color = "var(--bg)";
      } else {
        btn.style.background = "var(--card)";
        btn.style.color = "var(--text)";
      }
    }
  });

  const el = document.getElementById("propsContent");
  el.innerHTML = '<div style="text-align:center;padding:40px;"><div class="loader"></div><div style="margin-top:12px;color:var(--text2);">Cargando partidos...</div></div>';

  const data = await api(`/api/props/events/${sport}`);
  if (!data || !data.length) {
    el.innerHTML = '<div style="text-align:center;padding:40px;color:var(--text2);">No hay partidos con props disponibles</div>';
    return;
  }

  el.innerHTML = '<div style="padding:0 16px;">' + data.map(e => {
    const dt = e.time ? new Date(e.time).toLocaleDateString('es-MX', {weekday:'short',day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'}) : '';
    return `
    <div onclick="loadEventProps('${sport}','${e.id}','${e.sport_key}')" style="background:var(--card);border-radius:14px;padding:16px;margin-bottom:10px;cursor:pointer;border:1px solid var(--border);transition:all 0.15s;" onmouseenter="this.style.borderColor='var(--accent)'" onmouseleave="this.style.borderColor='var(--border)'">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <div>
          <div style="font-weight:700;font-size:15px;">${e.home} vs ${e.away}</div>
          <div style="font-size:12px;color:var(--text2);margin-top:4px;">${dt}</div>
        </div>
        <div style="color:var(--accent);font-size:20px;">🎯</div>
      </div>
    </div>`;
  }).join('') + '</div>';
}

async function loadEventProps(sport, eventId, sportKey) {
  const el = document.getElementById("propsContent");
  el.innerHTML = '<div style="text-align:center;padding:40px;"><div class="loader"></div><div style="margin-top:12px;color:var(--text2);">Cargando props...</div></div>';

  let url = `/api/props/event/${sport}/${eventId}`;
  if (sport === 'futbol') url += `?sport_key=${sportKey}`;

  const data = await api(url);
  if (!data || data.error || !data.markets || !data.markets.length) {
    el.innerHTML = `<div style="padding:16px;">
      <button onclick="loadPropsEvents('${sport}')" style="padding:10px 16px;background:var(--card);border:1px solid var(--border);border-radius:8px;color:var(--text);cursor:pointer;margin-bottom:16px;">← Volver</button>
      <div style="text-align:center;padding:20px;color:var(--text2);">No hay props disponibles para este partido</div>
    </div>`;
    return;
  }

  const ev = data.event;
  let html = `<div style="padding:0 16px;">
    <button onclick="loadPropsEvents('${sport}')" style="padding:10px 16px;background:var(--card);border:1px solid var(--border);border-radius:8px;color:var(--text);cursor:pointer;margin-bottom:12px;">← Volver</button>
    <div style="background:var(--card);border-radius:16px;padding:16px;margin-bottom:12px;">
      <div style="font-size:18px;font-weight:800;">${ev.home} vs ${ev.away}</div>
      <div style="font-size:12px;color:var(--text2);margin-top:4px;">${ev.time ? new Date(ev.time).toLocaleDateString('es-MX',{weekday:'long',day:'2-digit',month:'long',hour:'2-digit',minute:'2-digit'}) : ''} · ${data.bookmakers_count} casas</div>
    </div>`;

  for (const mkt of data.markets) {
    html += `<div style="background:var(--card);border-radius:16px;padding:16px;margin-bottom:12px;">
      <div style="font-weight:700;font-size:15px;margin-bottom:12px;color:var(--accent);">🎯 ${mkt.label}</div>
      <div style="overflow-x:auto;">
        <table style="width:100%;border-collapse:collapse;font-size:13px;">
          <thead>
            <tr style="color:var(--text2);font-size:11px;text-transform:uppercase;">
              <th style="text-align:left;padding:6px 8px;">Jugador</th>
              <th style="text-align:center;padding:6px 8px;">Linea</th>
              <th style="text-align:center;padding:6px 8px;">Momio</th>
              <th style="text-align:left;padding:6px 8px;">Casa</th>
            </tr>
          </thead>
          <tbody>`;

    for (const player of mkt.players) {
      for (const line of player.lines) {
        const oddsColor = line.odds > 0 ? '#22c55e' : line.odds < -150 ? '#ef4444' : '#eab308';
        const oddsStr = line.odds > 0 ? `+${line.odds}` : `${line.odds}`;
        const typeIcon = line.type === 'Over' ? '⬆️' : line.type === 'Under' ? '⬇️' : line.type === 'Yes' ? '✅' : '❌';
        html += `<tr style="border-top:1px solid var(--border);">
          <td style="padding:8px;font-weight:600;">${player.player}</td>
          <td style="text-align:center;padding:8px;">${typeIcon} ${line.type}${line.line !== null && line.line !== undefined ? ' ' + line.line : ''}</td>
          <td style="text-align:center;padding:8px;"><span style="font-weight:700;color:${oddsColor};">${oddsStr}</span></td>
          <td style="padding:8px;font-size:11px;color:var(--text2);">${line.book}</td>
        </tr>`;
      }
    }

    html += `</tbody></table></div></div>`;
  }

  html += '</div>';
  el.innerHTML = html;
}

// =============================================================
// AUTO-GENERATE PROP TICKETS
// =============================================================
async function autoGeneratePropTickets() {
  const el = document.getElementById("propsContent");
  const btn = document.getElementById("propsAutoBtn");
  btn.disabled = true;
  btn.textContent = "⏳ Analizando props...";
  el.innerHTML = '<div style="text-align:center;padding:40px;"><div class="loader"></div><div style="margin-top:12px;color:var(--text2);">Analizando ' + _propsSport.toUpperCase() + ' props de todos los partidos...<br><span style="font-size:11px;">Esto puede tardar 15-30 segundos</span></div></div>';

  const data = await api(`/api/props/auto-ticket/${_propsSport}`);
  btn.disabled = false;
  btn.textContent = "🎫 Generar Tickets IA";

  if (!data || data.error || !data.tickets || !data.tickets.length) {
    el.innerHTML = '<div style="text-align:center;padding:40px;color:var(--danger);">Error: ' + (data?.error || 'No hay props disponibles') + '</div>';
    return;
  }

  renderPropTickets(data);
}

function _oddsToDecimal(american) {
  if (american > 0) return ((american / 100) + 1).toFixed(2);
  return ((100 / Math.abs(american)) + 1).toFixed(2);
}

function renderPropTickets(data) {
  const el = document.getElementById("propsContent");
  const tierColors = { "SEGURO": "#22c55e", "VALOR": "#eab308", "RIESGO": "#ef4444" };
  const tierGradients = {
    "SEGURO": "linear-gradient(135deg, #064e3b, #0f766e)",
    "VALOR": "linear-gradient(135deg, #422006, #854d0e)",
    "RIESGO": "linear-gradient(135deg, #450a0a, #991b1b)",
  };
  window._propTickets = [];

  let html = `<div style="padding:0 16px;">
    <div style="background:var(--surface);border-radius:12px;padding:10px 16px;margin-bottom:14px;display:flex;justify-content:space-between;align-items:center;">
      <span style="font-size:12px;color:var(--text2);"><b>${data.total_props_analyzed}</b> props · <b>${data.games_analyzed}</b> partidos</span>
      <span style="font-size:11px;color:var(--text2);">${new Date(data.generated_at).toLocaleTimeString('es-MX',{hour:'2-digit',minute:'2-digit'})}</span>
    </div>`;

  for (const ticket of data.tickets) {
    const color = tierColors[ticket.name] || '#8b5cf6';
    const gradient = tierGradients[ticket.name] || 'var(--card)';
    const ticketIdx = window._propTickets.length;

    // Store for save
    window._propTickets.push({
      name: ticket.name,
      combined_odds: ticket.combined_odds,
      suggested_bet: ticket.suggested_bet,
      picks: ticket.picks.map(p => ({
        pick: p.player + ' Over ' + (p.line !== null ? p.line : '') + ' ' + p.market,
        match: p.match,
        odds_decimal: parseFloat(_oddsToDecimal(p.odds)),
        start_time: p.time,
        sport: _propsSport,
        confidence: ticket.name,
      })),
      _copyText: '🎫 TICKET ' + ticket.name + ' (x' + ticket.combined_odds + ')\n' +
        ticket.picks.map(p => p.player + ' Over ' + (p.line !== null ? p.line : '') + ' ' + p.market +
          ' (' + _oddsToDecimal(p.odds) + 'x) - ' + p.match).join('\n'),
    });

    const parlayProb = ticket.parlay_probability || 0;
    const probColor = parlayProb >= 30 ? '#22c55e' : parlayProb >= 15 ? '#eab308' : '#ef4444';

    html += `
    <div style="background:${gradient};border-radius:20px;padding:20px;margin-bottom:16px;border:1px solid ${color}33;">
      <!-- Header -->
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
        <div style="display:flex;align-items:center;gap:8px;">
          <span style="font-size:22px;">${ticket.emoji}</span>
          <div>
            <div style="font-weight:800;font-size:17px;color:white;">TICKET ${ticket.name}</div>
            <div style="font-size:11px;color:rgba(255,255,255,0.6);">${ticket.description}</div>
          </div>
        </div>
        <div style="text-align:right;">
          <div style="font-size:24px;font-weight:900;color:${color};">${ticket.combined_odds}x</div>
        </div>
      </div>

      <!-- Probability bar + Kelly -->
      <div style="background:rgba(0,0,0,0.3);border-radius:12px;padding:12px;margin-bottom:14px;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
          <span style="font-size:12px;color:rgba(255,255,255,0.7);font-weight:600;">Probabilidad del parlay</span>
          <span style="font-size:16px;font-weight:800;color:${probColor};">${parlayProb}%</span>
        </div>
        <div style="background:rgba(255,255,255,0.1);border-radius:6px;height:8px;overflow:hidden;">
          <div style="background:${probColor};height:100%;border-radius:6px;width:${Math.min(parlayProb * 2, 100)}%;transition:width 0.5s;"></div>
        </div>
        <div style="display:flex;justify-content:space-between;margin-top:8px;font-size:11px;">
          <span style="color:rgba(255,255,255,0.5);">Kelly recomienda: <b style="color:${color};">$${ticket.suggested_bet}</b></span>
          <span style="color:rgba(255,255,255,0.5);">Ganancia: <b style="color:#22c55e;">$${Math.round(ticket.suggested_bet * ticket.combined_odds)}</b></span>
        </div>
      </div>

      <!-- Picks Grid estilo Draftea -->
      <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:10px;margin-bottom:14px;">`;

    for (const pick of ticket.picks) {
      const dec = pick.odds_decimal || _oddsToDecimal(pick.odds);
      const teams = pick.match.split(' vs ');
      const homeTeam = teams[0] || '';
      const awayTeam = teams[1] || '';
      const dt = pick.time ? new Date(pick.time).toLocaleTimeString('es-MX',{hour:'2-digit',minute:'2-digit'}) : '';
      const initials = pick.player.split(' ').map(w => w[0]).join('').substring(0,2);
      const pickProb = pick.probability || 50;
      const risk = pick.risk || {color:'#eab308',label:'MEDIO'};

      html += `
        <div style="background:rgba(0,0,0,0.3);border-radius:14px;padding:14px;border:1px solid rgba(255,255,255,0.08);">
          <!-- Match header -->
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
            <div style="font-size:10px;color:rgba(255,255,255,0.5);text-transform:uppercase;font-weight:600;">${homeTeam.split(' ').pop()} vs ${awayTeam.split(' ').pop()}</div>
            <span style="font-size:9px;padding:2px 6px;border-radius:4px;background:${risk.color}22;color:${risk.color};font-weight:700;">${risk.label}</span>
          </div>
          <!-- Player -->
          <div style="display:flex;align-items:center;gap:10px;margin-bottom:8px;">
            <div style="width:40px;height:40px;border-radius:50%;background:linear-gradient(135deg,#374151,#1f2937);display:flex;align-items:center;justify-content:center;font-weight:800;font-size:14px;color:rgba(255,255,255,0.7);border:2px solid ${risk.color}44;">${initials}</div>
            <div>
              <div style="font-weight:700;font-size:14px;color:white;">${pick.player}</div>
              <div style="font-size:11px;color:rgba(255,255,255,0.5);">${pick.market}</div>
            </div>
          </div>
          <!-- Probability mini bar -->
          <div style="display:flex;align-items:center;gap:6px;margin-bottom:8px;">
            <div style="flex:1;background:rgba(255,255,255,0.1);border-radius:4px;height:4px;overflow:hidden;">
              <div style="background:${risk.color};height:100%;width:${pickProb}%;border-radius:4px;"></div>
            </div>
            <span style="font-size:11px;font-weight:700;color:${risk.color};">${pickProb}%</span>
          </div>
          <!-- Over/Under buttons estilo Draftea -->
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;">
            <div style="background:rgba(34,197,94,0.15);border:1px solid rgba(34,197,94,0.3);border-radius:10px;padding:8px;text-align:center;">
              <div style="font-size:11px;color:#86efac;">↑ ${pick.line !== null ? pick.line : ''}</div>
              <div style="font-size:16px;font-weight:800;color:#22c55e;">${dec}x</div>
            </div>
            <div style="background:rgba(255,255,255,0.05);border:1px solid rgba(255,255,255,0.1);border-radius:10px;padding:8px;text-align:center;">
              <div style="font-size:11px;color:rgba(255,255,255,0.4);">↓ ${pick.line !== null ? pick.line : ''}</div>
              <div style="font-size:16px;font-weight:800;color:rgba(255,255,255,0.3);">—</div>
            </div>
          </div>
          <div style="text-align:center;margin-top:6px;font-size:10px;color:rgba(255,255,255,0.3);">${pick.books_count} casas · ${pick.book}</div>
        </div>`;
    }

    html += `</div>
      <!-- Action buttons -->
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;">
        <button onclick="savePropTicket(${ticketIdx}, this)" style="padding:12px;background:${color};border:none;border-radius:12px;color:white;font-weight:700;font-size:14px;cursor:pointer;transition:opacity 0.15s;" onmouseenter="this.style.opacity='0.85'" onmouseleave="this.style.opacity='1'">🎫 Guardar Ticket</button>
        <button onclick="navigator.clipboard.writeText(window._propTickets[${ticketIdx}]._copyText).then(function(){event.target.textContent='✅ Copiado!'})" style="padding:12px;background:rgba(255,255,255,0.1);border:1px solid rgba(255,255,255,0.2);border-radius:12px;color:white;font-weight:700;font-size:14px;cursor:pointer;">📋 Copiar</button>
      </div>
    </div>`;
  }

  html += '</div>';
  el.innerHTML = html;
}

async function savePropTicket(ticketIdx, btn) {
  btn.disabled = true;
  btn.textContent = '⏳ Guardando...';
  try {
    const t = window._propTickets[ticketIdx];
    const ticketData = {
      type: "parlay",
      name: "Props " + t.name + " - " + _propsSport.toUpperCase(),
      picks: t.picks,
      combined_odds: t.combined_odds,
      amount: t.suggested_bet,
      source: "props_ia",
    };
    const resp = await fetch(API_BASE + "/api/tickets/save", {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(ticketData),
    });
    const data = await resp.json();
    if (data.ok || data.id) {
      btn.textContent = '✅ Guardado!';
      btn.style.background = '#22c55e';
    } else {
      btn.textContent = '❌ Error';
      setTimeout(function(){ btn.textContent = '🎫 Guardar Ticket'; btn.disabled = false; }, 2000);
    }
  } catch(e) {
    console.error('Save prop ticket error:', e);
    btn.textContent = '❌ Error';
    setTimeout(function(){ btn.textContent = '🎫 Guardar Ticket'; btn.disabled = false; }, 2000);
  }
}

// ============ FULL TICKET (Multi-Mercado) ============
var _ftTimer=null;
function ftSearch(query,resultsId,inputId){
  clearTimeout(_ftTimer);
  var el=document.getElementById(resultsId);
  if(!el)return;
  if(query.length<3){el.style.display="none";return;}
  _ftTimer=setTimeout(async function(){
    var data=await api("/api/team/search/"+encodeURIComponent(query));
    if(!data||!data.results||!data.results.length){el.style.display="none";return;}
    el.style.display="block";
    el.innerHTML=data.results.slice(0,8).map(function(t){
      var logo=t.logo?'<img src="'+t.logo+'" style="width:24px;height:24px;border-radius:4px;" onerror="this.style.display=\'none\'">':'';
      return '<div onclick="ftSelectTeam(\''+inputId+'\',\''+resultsId+'\',\''+t.name.replace(/'/g,"\\'")+'\')" style="display:flex;align-items:center;gap:10px;padding:10px 14px;cursor:pointer;border-bottom:1px solid var(--border);font-size:13px;color:var(--text);transition:background .15s;" onmouseover="this.style.background=\'var(--surface2)\'" onmouseout="this.style.background=\'none\'">'+logo+'<span>'+t.name+'</span><span style="color:var(--text3);font-size:11px;margin-left:auto;">'+(t.country||'')+'</span></div>';
    }).join("");
  },350);
}
function ftSelectTeam(inputId,resultsId,name){
  document.getElementById(inputId).value=name;
  document.getElementById(resultsId).style.display="none";
}

async function generateFullTicket(){
  var home=document.getElementById("ftHome").value.trim();
  var away=document.getElementById("ftAway").value.trim();
  var el=document.getElementById("fullTicketContent");
  if(!home||!away){el.innerHTML='<p style="color:var(--danger);text-align:center;padding:20px;">Escribe ambos equipos</p>';return;}
  el.innerHTML='<div class="loading"><div class="spinner"></div></div><p style="text-align:center;color:var(--text2);margin-top:12px;">Analizando '+home+' vs '+away+' en todos los mercados...</p>';
  var data=await api("/api/match/full-ticket/"+encodeURIComponent(home)+"/"+encodeURIComponent(away));
  if(!data||data.error){el.innerHTML='<p style="color:var(--danger);text-align:center;padding:40px;">'+( data?data.error:'Error al analizar')+'</p>';return;}

  var picks=data.picks||[];
  var ticket=data.ticket||{};
  var stats=data.stats_summary||{};
  var hName=data.home?data.home.name:home;
  var aName=data.away?data.away.name:away;
  var hLogo=data.home?data.home.logo:'';
  var aLogo=data.away?data.away.logo:'';

  // Header
  var html='<div style="margin:0 16px;border-radius:16px;overflow:hidden;border:1px solid var(--border);">';
  html+='<div style="background:linear-gradient(135deg,#1a1a2e,#16213e);padding:20px;text-align:center;">';
  html+='<div style="display:flex;align-items:center;justify-content:center;gap:16px;margin-bottom:12px;">';
  if(hLogo)html+='<img src="'+hLogo+'" style="width:48px;height:48px;" onerror="this.style.display=\'none\'">';
  html+='<span style="font-size:20px;font-weight:800;color:var(--text);">'+hName+' vs '+aName+'</span>';
  if(aLogo)html+='<img src="'+aLogo+'" style="width:48px;height:48px;" onerror="this.style.display=\'none\'">';
  html+='</div>';

  // Stats summary row
  html+='<div style="display:flex;gap:8px;justify-content:center;flex-wrap:wrap;">';
  html+='<span style="background:rgba(255,255,255,.08);padding:4px 10px;border-radius:8px;font-size:11px;color:var(--text2);">⚽ '+stats.goals_expected+' goles</span>';
  html+='<span style="background:rgba(255,255,255,.08);padding:4px 10px;border-radius:8px;font-size:11px;color:var(--text2);">🚩 '+stats.corners_expected+' corners</span>';
  html+='<span style="background:rgba(255,255,255,.08);padding:4px 10px;border-radius:8px;font-size:11px;color:var(--text2);">🎯 '+stats.shots_expected+' tiros</span>';
  html+='<span style="background:rgba(255,255,255,.08);padding:4px 10px;border-radius:8px;font-size:11px;color:var(--text2);">🟨 '+stats.cards_expected+' tarjetas</span>';
  html+='</div></div>';

  // Picks
  if(picks.length===0){
    html+='<div style="padding:30px;text-align:center;color:var(--text2);">No se encontraron picks con valor para este partido</div>';
  } else {
    picks.forEach(function(p,i){
      var confColor=p.confidence==="alta"?"var(--accent)":"var(--warning)";
      var probColor=p.probability>=70?"var(--accent)":p.probability>=50?"var(--warning)":"var(--danger)";
      html+='<div style="padding:14px 20px;border-bottom:1px solid var(--border);display:flex;align-items:center;gap:12px;">';
      html+='<div style="font-size:24px;width:36px;text-align:center;">'+p.icon+'</div>';
      html+='<div style="flex:1;">';
      html+='<div style="font-weight:700;font-size:14px;color:var(--text);">'+p.pick+'</div>';
      html+='<div style="font-size:11px;color:var(--text2);margin-top:2px;">'+p.reasoning+'</div>';
      html+='</div>';
      html+='<div style="text-align:right;">';
      html+='<div style="font-family:var(--mono);font-size:18px;font-weight:800;color:'+probColor+';">'+p.probability+'%</div>';
      html+='<div style="font-size:10px;color:'+confColor+';font-weight:600;text-transform:uppercase;">'+p.confidence+'</div>';
      html+='</div></div>';
    });
  }

  // --- API PREDICTION ---
  var pred=data.api_prediction||{};
  if(pred.advice){
    html+='<div style="padding:14px 20px;border-bottom:1px solid var(--border);background:rgba(77,171,247,.06);">';
    html+='<div style="font-size:11px;color:var(--blue);font-weight:700;text-transform:uppercase;margin-bottom:4px;">🤖 Predicción API-Sports (6 algoritmos)</div>';
    html+='<div style="font-size:14px;font-weight:600;color:var(--text);">'+pred.advice+'</div>';
    if(pred.percent){
      var pct=pred.percent;
      html+='<div style="display:flex;gap:12px;margin-top:6px;font-size:12px;color:var(--text2);">';
      if(pct.home)html+='<span>🏠 Local: <b style="color:var(--accent);">'+pct.home+'</b></span>';
      if(pct.draw)html+='<span>🤝 Empate: <b style="color:var(--warning);">'+pct.draw+'</b></span>';
      if(pct.away)html+='<span>✈️ Visita: <b style="color:var(--danger);">'+pct.away+'</b></span>';
      html+='</div>';
    }
    if(pred.under_over)html+='<div style="font-size:12px;color:var(--text2);margin-top:4px;">Goles: <b>'+pred.under_over+'</b> | Esperados: '+pred.goals_home+' - '+pred.goals_away+'</div>';
    html+='</div>';
  }

  // --- INJURIES ---
  var injuries=data.injuries||[];
  if(injuries.length>0){
    html+='<div style="padding:14px 20px;border-bottom:1px solid var(--border);background:rgba(255,107,107,.04);">';
    html+='<div style="font-size:11px;color:var(--danger);font-weight:700;text-transform:uppercase;margin-bottom:6px;">🏥 Lesionados / Bajas ('+injuries.length+')</div>';
    injuries.forEach(function(inj){
      html+='<div style="display:flex;justify-content:space-between;padding:3px 0;font-size:12px;">';
      html+='<span style="color:var(--text);">'+inj.player+' <span style="color:var(--text3);">('+inj.team+')</span></span>';
      html+='<span style="color:var(--danger);font-size:11px;">'+inj.reason+'</span>';
      html+='</div>';
    });
    html+='</div>';
  }

  // --- LINEUPS ---
  var lineups=data.lineups||[];
  if(lineups.length>0){
    html+='<div style="padding:14px 20px;border-bottom:1px solid var(--border);">';
    html+='<div style="font-size:11px;color:var(--accent);font-weight:700;text-transform:uppercase;margin-bottom:6px;">📋 Alineaciones Confirmadas</div>';
    html+='<div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">';
    lineups.forEach(function(lu){
      html+='<div>';
      html+='<div style="font-weight:700;font-size:13px;color:var(--text);margin-bottom:4px;">'+lu.team+' <span style="color:var(--accent);font-family:var(--mono);">'+lu.formation+'</span></div>';
      if(lu.coach)html+='<div style="font-size:11px;color:var(--text2);margin-bottom:4px;">DT: '+lu.coach+'</div>';
      lu.starters.forEach(function(name){
        html+='<div style="font-size:11px;color:var(--text2);padding:1px 0;">• '+name+'</div>';
      });
      html+='</div>';
    });
    html+='</div></div>';
  }

  // ===== PLAYER ANALYSIS =====
  if(data.player_analysis) {
    html+='<div style="padding:16px 20px;">';
    html+='<h3 style="color:var(--accent);margin-bottom:12px;">\u{1F3AF} An\u00e1lisis de Jugadores</h3>';
    
    ["home","away"].forEach(function(side) {
      var pa = data.player_analysis[side];
      if(!pa) return;
      
      html+='<div style="background:var(--surface2);border-radius:10px;padding:12px;margin-bottom:10px;">';
      html+='<h4 style="color:var(--text);font-size:13px;margin-bottom:10px;">'+pa.team+'</h4>';
      
      // Top scorers
      if(pa.top_scorers && pa.top_scorers.length) {
        html+='<div style="margin-bottom:10px;">';
        html+='<div style="font-size:10px;color:var(--accent);text-transform:uppercase;font-weight:700;margin-bottom:6px;">\u26BD Goleadores</div>';
        pa.top_scorers.forEach(function(s) {
          var probColor = s.probability >= 40 ? "var(--accent)" : s.probability >= 20 ? "var(--warning)" : "var(--text2)";
          html+='<div style="display:flex;justify-content:space-between;align-items:center;padding:4px 0;border-bottom:1px solid var(--border);font-size:12px;">';
          html+='<div><strong>'+s.name+'</strong> <span style="color:var(--text2);font-size:10px;">'+s.position+'</span></div>';
          html+='<div style="display:flex;align-items:center;gap:8px;">';
          html+='<span style="font-size:10px;color:var(--text2);">'+s.goals+' goles / '+s.appearances+' PJ</span>';
          html+='<span style="font-family:var(--mono);font-weight:700;font-size:12px;color:'+probColor+';background:'+probColor+'15;padding:2px 6px;border-radius:4px;">'+s.probability+'%</span>';
          html+='</div></div>';
        });
        html+='</div>';
      }
      
      // Top assisters
      if(pa.top_assisters && pa.top_assisters.length) {
        html+='<div style="margin-bottom:10px;">';
        html+='<div style="font-size:10px;color:#ff9f43;text-transform:uppercase;font-weight:700;margin-bottom:6px;">\u{1F3C3} Asistentes</div>';
        pa.top_assisters.forEach(function(a) {
          html+='<div style="display:flex;justify-content:space-between;padding:3px 0;font-size:11px;color:var(--text2);">';
          html+='<span>'+a.name+'</span>';
          html+='<span style="font-family:var(--mono);">'+a.assists+' asist · '+a.probability+'%</span>';
          html+='</div>';
        });
        html+='</div>';
      }
      
      // Card risks
      if(pa.card_risks && pa.card_risks.length) {
        html+='<div style="margin-bottom:10px;">';
        html+='<div style="font-size:10px;color:var(--danger);text-transform:uppercase;font-weight:700;margin-bottom:6px;">\u{1F7E8} Riesgo Tarjeta</div>';
        pa.card_risks.forEach(function(c) {
          html+='<div style="display:flex;justify-content:space-between;padding:3px 0;font-size:11px;color:var(--text2);">';
          html+='<span>'+c.name+'</span>';
          html+='<span style="font-family:var(--mono);color:var(--danger);">'+c.yellows+'\u{1F7E8} · '+c.probability+'%</span>';
          html+='</div>';
        });
        html+='</div>';
      }
      
      // Shot takers
      if(pa.shot_takers && pa.shot_takers.length) {
        html+='<div>';
        html+='<div style="font-size:10px;color:#a29bfe;text-transform:uppercase;font-weight:700;margin-bottom:6px;">\u{1F3AF} Tiros a Puerta</div>';
        pa.shot_takers.forEach(function(s) {
          html+='<div style="display:flex;justify-content:space-between;padding:3px 0;font-size:11px;color:var(--text2);">';
          html+='<span>'+s.name+'</span>';
          html+='<span style="font-family:var(--mono);">'+s.shots_per_game+' tiros/juego</span>';
          html+='</div>';
        });
        html+='</div>';
      }
      
      html+='</div>';
    });
    
    // Player-based picks
    if(data.player_picks && data.player_picks.length) {
      html+='<div style="background:linear-gradient(135deg,rgba(139,92,246,0.08),rgba(6,182,212,0.08));border:1px solid rgba(139,92,246,0.2);border-radius:10px;padding:14px;margin-top:10px;">';
      html+='<h4 style="color:#8b5cf6;font-size:13px;margin-bottom:10px;">\u{1F3B0} Picks de Jugador Sugeridos</h4>';
      data.player_picks.forEach(function(pp) {
        var probColor = pp.probability >= 40 ? "var(--accent)" : pp.probability >= 25 ? "var(--warning)" : "var(--danger)";
        html+='<div style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid rgba(139,92,246,0.1);font-size:12px;">';
        html+='<div><strong>'+pp.pick+'</strong><div style="font-size:10px;color:var(--text2);margin-top:1px;">'+pp.reasoning+'</div></div>';
        html+='<span style="font-family:var(--mono);font-weight:700;color:'+probColor+';font-size:14px;">'+pp.probability+'%</span>';
        html+='</div>';
      });
      html+='</div>';
    }
    
    html+='</div>';
  }


  // ===== FULL PARLAY OPTIONS =====
  if(data.full_parlay && data.full_parlay.length) {
    html+='<div style="padding:16px 20px;">';
    html+='<h3 style="color:#8b5cf6;margin-bottom:12px;">\u{1F3AB} Parlays Armados</h3>';
    html+='<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:10px;">';
    
    var parlayColors = {safe:"var(--accent)",full:"#8b5cf6",players:"#ff9f43"};
    var parlayLabels = {safe:"SEGURO",full:"COMPLETO",players:"JUGADORES"};
    var parlayIcons = {safe:"\u{1f7e2}",full:"\u{1f7e3}",players:"\u{1f525}"};
    
    data.full_parlay.forEach(function(parlay, idx) {
      var color = parlayColors[parlay.type] || "var(--accent)";
      var label = parlayLabels[parlay.type] || parlay.name;
      var icon = parlayIcons[parlay.type] || "";
      
      html+='<div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:14px;border-top:3px solid '+color+';">';
      html+='<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">';
      html+='<div style="font-weight:800;font-size:14px;">'+icon+' '+parlay.name+'</div>';
      html+='<span style="font-size:9px;font-weight:700;padding:2px 7px;border-radius:5px;background:'+color+'20;color:'+color+';text-transform:uppercase;">'+label+'</span>';
      html+='</div>';
      
      parlay.picks.forEach(function(p) {
        var probColor = p.probability >= 50 ? "var(--accent)" : p.probability >= 30 ? "var(--warning)" : "var(--danger)";
        html+='<div style="display:flex;justify-content:space-between;align-items:center;padding:6px 0;border-bottom:1px solid var(--border);font-size:12px;">';
        html+='<div><strong>'+(p.icon||"")+' '+p.pick+'</strong></div>';
        html+='<span style="font-family:var(--mono);font-weight:700;color:'+probColor+';">'+p.probability+'%</span>';
        html+='</div>';
      });
      
      html+='<div style="display:flex;justify-content:space-between;align-items:center;margin-top:10px;padding-top:10px;border-top:1px solid var(--border);">';
      html+='<div><div style="font-size:10px;color:var(--text2);">Momio</div><div style="font-family:var(--mono);font-weight:800;font-size:16px;color:'+color+';">@'+parlay.combined_odds+'</div></div>';
      html+='<div style="text-align:center;"><div style="font-size:10px;color:var(--text2);">Prob.</div><div style="font-family:var(--mono);font-weight:700;font-size:14px;">'+parlay.combined_probability+'%</div></div>';
      html+='<div style="text-align:right;"><div style="font-size:10px;color:var(--text2);">$'+parlay.stake+'</div><div style="font-family:var(--mono);font-weight:800;font-size:16px;color:var(--accent);">\u2192 $'+parlay.potential_return+'</div></div>';
      html+='</div>';
      
      html+='<button onclick="saveFullParlay('+idx+')" id="saveParlay'+idx+'" style="width:100%;margin-top:8px;padding:9px;border-radius:8px;border:none;background:'+color+';color:var(--bg);font-weight:700;font-size:12px;cursor:pointer;font-family:var(--font);">\u{1F4BE} Guardar Parlay</button>';
      html+='</div>';
    });
    html+='</div></div>';
    
    window._fullParlays = data.full_parlay;
  }


  // Ticket summary footer
  html+='<div style="background:var(--surface2);padding:16px 20px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;">';
  html+='<div>';
  html+='<div style="font-size:11px;color:var(--text2);text-transform:uppercase;font-weight:600;">Parlay '+ticket.picks_count+' picks</div>';
  html+='<div style="font-family:var(--mono);font-size:20px;font-weight:800;color:var(--accent);">@'+ticket.combined_odds+'</div>';
  html+='</div>';
  html+='<div style="text-align:center;">';
  html+='<div style="font-size:11px;color:var(--text2);">Prob. combinada</div>';
  html+='<div style="font-family:var(--mono);font-size:16px;font-weight:700;color:'+(ticket.combined_probability>=20?'var(--accent)':'var(--warning)')+';">'+ticket.combined_probability+'%</div>';
  html+='</div>';
  html+='<div style="text-align:right;">';
  html+='<div style="font-size:11px;color:var(--text2);">$'+ticket.recommended_stake+' apostado</div>';
  html+='<div style="font-family:var(--mono);font-size:18px;font-weight:800;color:var(--accent);">→ $'+ticket.potential_return+'</div>';
  html+='</div></div>';

  // Save button
  html+='<div style="padding:16px 20px;">';
  html+='<button onclick="saveFullTicket()" id="saveFullTicketBtn" style="width:100%;padding:14px;background:linear-gradient(135deg,#8b5cf6,#06b6d4);color:white;border:none;border-radius:12px;font-weight:700;font-size:15px;cursor:pointer;">💾 Guardar Ticket Completo</button>';
  html+='</div></div>';

  // Store for saving
  window._fullTicketData={picks:picks,ticket:ticket,home:hName,away:aName,player_picks:data.player_picks||[],stats:stats,full_parlay:data.full_parlay||[]};
  el.innerHTML=html;
}


async function saveFullParlay(idx) {
  var p = (window._fullParlays||[])[idx];
  if(!p) return;
  var d = window._fullTicketData;
  var btn = document.getElementById("saveParlay"+idx);
  if(btn){btn.innerHTML="Guardando...";btn.disabled=true;}
  var payload = {
    picks: p.picks.map(function(pk){
      return {pick:pk.pick, match:(d?d.home+" vs "+d.away:""), home:d?d.home:"", away:d?d.away:"", sport:"futbol", odds_decimal:round2(1/(pk.probability/100)*0.92), confidence_score:pk.probability};
    }),
    combined_odds: p.combined_odds,
    amount: p.stake,
    strategy: "TICKET COMPLETO " + p.name.toUpperCase()
  };
  var resp = await fetch("/api/tickets/save",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)}).then(function(r){return r.json()}).catch(function(){return null});
  if(resp&&(resp.ok||resp.id||resp.success||resp.ticket_id)){
    if(btn){btn.innerHTML="\u2705 Guardado!";btn.style.opacity="0.7";}
  } else {
    if(btn){btn.innerHTML="\u274C Error";btn.disabled=false;}
  }
}

async function saveFullTicket(){
  var d=window._fullTicketData;
  if(!d)return;
  var btn=document.getElementById("saveFullTicketBtn");
  btn.textContent="Guardando...";btn.disabled=true;
  var allPicks=d.picks.map(function(p){
    return{pick:p.pick,match:d.home+" vs "+d.away,home:d.home,away:d.away,sport:"futbol",odds_decimal:round2(1/(p.probability/100)*0.92),confidence_score:p.probability,type:"equipo"};
  });
  if(d.player_picks&&d.player_picks.length){
    d.player_picks.forEach(function(pp){
      allPicks.push({pick:pp.pick,match:d.home+" vs "+d.away,home:d.home,away:d.away,sport:"futbol",odds_decimal:round2(1/(pp.probability/100)*0.92),confidence_score:pp.probability,type:"jugador"});
    });
  }
  var combinedOdds=1;
  allPicks.forEach(function(p){combinedOdds*=p.odds_decimal;});
  combinedOdds=round2(combinedOdds);
  var resp=await fetch("/api/tickets/save",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({picks:allPicks,combined_odds:combinedOdds,amount:d.ticket.recommended_stake,strategy:"TICKET COMPLETO",stats_summary:d.stats?{goals:d.stats.goals_expected,corners:d.stats.corners_expected,shots:d.stats.shots_expected,cards:d.stats.cards_expected}:null})}).then(function(r){return r.json()}).catch(function(){return null});
  if(resp&&(resp.ok||resp.id||resp.success||resp.ticket_id)){
    btn.textContent="Guardado!";
    setTimeout(function(){btn.textContent="Guardar Ticket Completo";btn.disabled=false;},2000);
  } else {
    btn.textContent="Error";
    setTimeout(function(){btn.textContent="Guardar Ticket Completo";btn.disabled=false;},2000);
  }
}
function round2(n){return Math.round(n*100)/100;}

// ============ LINE MOVEMENT ============
async function takeOddsSnapshot() {
  var el = document.getElementById("lineMovementContent");
  if(el) el.innerHTML = '<div class="loading"><div class="spinner"></div><p>Tomando snapshot de odds...</p></div>';
  var data = await fetch("/api/line-movement/snapshot", {method:"POST"}).then(function(r){return r.json()}).catch(function(){return null});
  if(data) {
    if(el) el.innerHTML = '<p style="color:var(--accent);text-align:center;padding:20px;">Snapshot tomado: ' + data.new_snapshots + ' juegos capturados, ' + data.total_games + ' total trackeados</p>';
    setTimeout(loadLineMovements, 1500);
  }
}

async function loadLineMovements(sportFilter) {
  var el = document.getElementById("lineMovementContent");
  if(!el) return;
  el.innerHTML = '<div class="loading"><div class="spinner"></div></div>';
  var url = "/api/line-movement";
  if(sportFilter) url += "?sport=" + sportFilter;
  var data = await api(url);
  if(!data || !data.movements || !data.movements.length) {
    el.innerHTML = '<div style="text-align:center;padding:40px;color:var(--text2);">' +
      '<p style="font-size:18px;margin-bottom:12px;">Sin datos de movimiento todav\u00eda</p>' +
      '<p style="font-size:13px;">Haz click en "Tomar Snapshot" para capturar los momios actuales.<br>Toma otro snapshot en 30-60 minutos para ver c\u00f3mo se mueven las l\u00edneas.</p>' +
      '<p style="font-size:13px;margin-top:12px;color:var(--text3);">El sistema tambi\u00e9n toma snapshots autom\u00e1ticos cada 30 minutos.</p></div>';
    return;
  }

  // Store movements globally for ticket generation
  window._currentLineFilter = sportFilter || '';
  window._lineMovements = data.movements;
  window._autoTickets = data.auto_tickets || [];
  window._lineRecommendations = data.recommendations || [];
  window._lineTicketPicks = window._lineTicketPicks || [];

  var html = '<div style="padding:0 16px;">';

  // Sport filter buttons (futbol first)
  html += '<div style="display:flex;gap:6px;margin-bottom:14px;flex-wrap:wrap;">';
  var filters = [{key:"",label:"Todos"},{key:"laliga",label:"\ud83c\uddea\ud83c\uddf8 La Liga"},{key:"premier",label:"\ud83c\udff4 Premier"},{key:"ligamx",label:"\ud83c\uddf2\ud83c\uddfd Liga MX"},{key:"champions",label:"\u2b50 Champions"},{key:"copadelrey",label:"\ud83d\udc51 Copa del Rey"},{key:"championship",label:"\ud83c\udff4 Championship"},{key:"portugal",label:"\ud83c\uddf5\ud83c\uddf9 Portugal"},{key:"saudi",label:"\ud83c\uddf8\ud83c\udde6 Saudi"},{key:"nba",label:"\ud83c\udfc0 NBA"},{key:"nfl",label:"\ud83c\udfc8 NFL"}];
  filters.forEach(function(f) {
    var active = (!sportFilter && f.key==="") || sportFilter===f.key;
    html += '<button onclick="loadLineMovements(\'' + f.key + '\')" style="padding:6px 14px;border-radius:8px;border:1px solid ' + (active?"var(--accent)":"var(--border)") + ';background:' + (active?"rgba(0,212,170,0.12)":"var(--surface)") + ';color:' + (active?"var(--accent)":"var(--text2)") + ';font-weight:600;font-size:12px;cursor:pointer;font-family:var(--font);">' + f.label + '</button>';
  });
  html += '</div>';

  // Stats row
  html += '<div style="display:flex;gap:10px;margin-bottom:16px;flex-wrap:wrap;">';
  html += '<div style="background:var(--surface);border-radius:10px;padding:10px 16px;flex:1;min-width:90px;"><span style="color:var(--text2);font-size:11px;">Trackeados</span><div style="font-size:22px;font-weight:800;color:var(--text);">' + data.total_games_tracked + '</div></div>';
  html += '<div style="background:var(--surface);border-radius:10px;padding:10px 16px;flex:1;min-width:90px;"><span style="color:var(--text2);font-size:11px;">Mov. Fuertes</span><div style="font-size:22px;font-weight:800;color:' + (data.significant_moves > 0 ? 'var(--danger)' : 'var(--text2)') + ';">' + data.significant_moves + '</div></div>';
  var recCount = (data.recommendations||[]).length;
  html += '<div style="background:var(--surface);border-radius:10px;padding:10px 16px;flex:1;min-width:90px;"><span style="color:var(--text2);font-size:11px;">Recomendaciones</span><div style="font-size:22px;font-weight:800;color:var(--accent);">' + recCount + '</div></div>';
  html += '</div>';

  // ===== AUTO TICKETS (generated by backend) =====
  if(data.auto_tickets && data.auto_tickets.length) {
    html += '<div style="margin-bottom:18px;">';
    html += '<div style="display:flex;align-items:center;gap:8px;margin-bottom:10px;">';
    html += '<div style="width:3px;height:16px;background:var(--accent);border-radius:2px;"></div>';
    html += '<h3 style="font-size:13px;font-weight:700;color:var(--text);text-transform:uppercase;letter-spacing:0.5px;">\u{1F3AB} Tickets Autom\u00e1ticos</h3>';
    html += '<span style="background:var(--surface2);color:var(--text2);font-size:10px;padding:2px 7px;border-radius:10px;font-weight:600;">' + data.auto_tickets.length + '</span>';
    html += '</div>';
    html += '<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:10px;">';
    var typeColors = {ultra_safe:"#00ff88",safe:"var(--accent)",mix:"var(--blue)",value:"var(--warning)",risk:"var(--danger)",goles:"#ff9f43",under:"#a29bfe",dream:"#e056fd"};
    var typeLabels = {ultra_safe:"100% SEGURO",safe:"SEGURO",mix:"MIX",value:"VALUE",risk:"RIESGO",goles:"GOLES",under:"DEFENSIVO",dream:"SONADORA"};
    data.auto_tickets.forEach(function(tk) {
      var color = typeColors[tk.type] || "var(--accent)";
      var label = typeLabels[tk.type] || tk.type.toUpperCase();
      html += '<div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:14px;border-top:3px solid ' + color + ';">';
      html += '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">';
      html += '<div style="font-weight:800;font-size:13px;">' + tk.name + '</div>';
      html += '<span style="font-size:9px;font-weight:700;padding:2px 7px;border-radius:5px;background:' + color + '20;color:' + color + ';text-transform:uppercase;">' + label + '</span>';
      html += '</div>';
      html += '<div style="font-size:10px;color:var(--text2);margin-bottom:10px;">' + tk.desc + '</div>';
      tk.picks.forEach(function(p) {
        html += '<div style="display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid var(--border);font-size:12px;">';
        html += '<div><strong>' + p.pick + '</strong><div style="font-size:10px;color:var(--text2);">' + p.game + (p.prob ? ' \u00b7 ' + p.prob + '%' : '') + '</div></div>';
        html += '<span style="font-family:var(--mono);color:var(--accent);font-weight:700;">@ ' + p.odds + '</span>';
        html += '</div>';
      });
      html += '<div style="display:flex;justify-content:space-between;align-items:center;margin-top:10px;padding-top:10px;border-top:1px solid var(--border);">';
      html += '<div><div style="font-size:10px;color:var(--text2);">Momio combinado</div><div style="font-family:var(--mono);font-weight:800;font-size:16px;color:' + color + ';">@ ' + tk.combined_odds + '</div></div>';
      html += '<div style="text-align:right;"><div style="font-size:10px;color:var(--text2);">$100 \u2192</div><div style="font-family:var(--mono);font-weight:800;font-size:16px;color:var(--accent);">$' + Math.round(tk.combined_odds * 100) + '</div></div>';
      html += '</div>';
      // Save button
      var tkIdx = data.auto_tickets.indexOf(tk);
      html += '<button id="autoTkSave' + tkIdx + '" onclick="saveAutoTicket(' + tkIdx + ')" style="width:100%;margin-top:10px;padding:9px;border-radius:8px;border:none;background:var(--accent);color:var(--bg);font-weight:700;font-size:12px;cursor:pointer;font-family:var(--font);">\u{1F4BE} Guardar Ticket</button>';
      html += '</div>';
    });
    html += '</div></div>';
  }

  // ===== COMBO ML + PROPS =====
  html += '<div style="margin-bottom:18px;">';
  html += '<div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:10px;">';
  html += '<div style="display:flex;align-items:center;gap:8px;">';
  html += '<div style="width:3px;height:16px;background:#ff9f43;border-radius:2px;"></div>';
  html += '<h3 style="font-size:13px;font-weight:700;color:var(--text);text-transform:uppercase;letter-spacing:0.5px;">\u{1F3AF} Combos ML + Player Props</h3>';
  html += '</div>';
  html += '<button onclick="loadComboTickets(window._currentLineFilter)" style="padding:6px 14px;border-radius:8px;border:1px solid #ff9f43;background:rgba(255,159,67,0.12);color:#ff9f43;font-weight:600;font-size:12px;cursor:pointer;font-family:var(--font);">\u26A1 Generar Combos</button>';
  html += '</div>';
  html += '<div id="comboTicketsContent" style="display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:10px;">';
  html += '<div style="text-align:center;padding:16px;color:var(--text2);font-size:12px;grid-column:1/-1;">Dale click a \u26A1 Generar Combos para armar parlays ML + TDs, Yardas, Goles</div>';
  html += '</div></div>';

  // ===== TICKET GENERATOR PANEL =====
  html += '<div style="background:linear-gradient(135deg,rgba(0,212,170,0.06),rgba(0,102,255,0.06));border:1px solid rgba(0,212,170,0.2);border-radius:14px;padding:16px;margin-bottom:18px;">';
  html += '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">';
  html += '<h3 style="color:var(--accent);font-size:14px;font-weight:800;">\ud83c\udfab Generar Ticket desde L\u00edneas</h3>';
  html += '<div style="display:flex;gap:6px;">';
  html += '<button onclick="lineAutoSelectPicks()" style="background:var(--accent);color:var(--bg);border:none;padding:7px 14px;border-radius:8px;font-weight:700;font-size:12px;cursor:pointer;font-family:var(--font);">\u26a1 Auto-seleccionar</button>';
  html += '<button onclick="lineClearPicks()" style="background:var(--surface);color:var(--text2);border:1px solid var(--border);padding:7px 14px;border-radius:8px;font-weight:600;font-size:12px;cursor:pointer;font-family:var(--font);">Limpiar</button>';
  html += '</div></div>';
  html += '<div id="lineTicketPreview"></div>';
  html += '</div>';

  // ===== GROUP BY SPORT/LEAGUE =====
  var sportNames = {
    "premier": "\ud83c\udff4 Premier League",
    "laliga": "\ud83c\uddea\ud83c\uddf8 La Liga",
    "ligamx": "\ud83c\uddf2\ud83c\uddfd Liga MX",
    "champions": "\u2b50 Champions League",
    "copadelrey": "\ud83d\udc51 Copa del Rey",
    "bundesliga": "\ud83c\udde9\ud83c\uddea Bundesliga",
    "seriea": "\ud83c\uddee\ud83c\uddf9 Serie A",
    "ligue1": "\ud83c\uddeb\ud83c\uddf7 Ligue 1",
    "nba": "\ud83c\udfc0 NBA",
    "nfl": "\ud83c\udfc8 NFL",
    "nhl": "\ud83c\udfd2 NHL"
  };

  // Group movements by sport
  var groups = {};
  data.movements.forEach(function(m) {
    var sport = m.sport || "otro";
    if(!groups[sport]) groups[sport] = [];
    groups[sport].push(m);
  });

  // Sport display order: futbol first, then US sports
  var sportOrder = ["premier","championship","portugal","saudi","laliga","champions","copadelrey","ligamx","bundesliga","seriea","ligue1","nba","nfl","nhl"];
  var sortedSports = Object.keys(groups).sort(function(a,b) {
    var ia = sportOrder.indexOf(a); if(ia<0) ia = 99;
    var ib = sportOrder.indexOf(b); if(ib<0) ib = 99;
    return ia - ib;
  });

  sortedSports.forEach(function(sport) {
    var games = groups[sport];
    var sportLabel = sportNames[sport] || sport.toUpperCase();
    
    html += '<div style="margin-bottom:20px;">';
    html += '<div style="display:flex;align-items:center;gap:8px;margin-bottom:10px;">';
    html += '<div style="width:3px;height:16px;background:var(--accent);border-radius:2px;"></div>';
    html += '<h3 style="font-size:13px;font-weight:700;color:var(--text);text-transform:uppercase;letter-spacing:0.5px;">' + sportLabel + '</h3>';
    html += '<span style="background:var(--surface2);color:var(--text2);font-size:10px;padding:2px 7px;border-radius:10px;font-weight:600;">' + games.length + '</span>';
    html += '</div>';

    // Games grid
    html += '<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:10px;">';
    
    games.forEach(function(m) {
      var biggest = m.biggest_move;
      var hasRec = !!m.recommendation;
      var isSharp = m.is_sharp;
      var borderColor = isSharp ? "rgba(255,76,76,0.4)" : hasRec ? "rgba(0,212,170,0.3)" : "var(--border)";
      var gameDate = new Date(m.commence_time);
      var dateStr = gameDate.toLocaleDateString("es-MX",{weekday:"short",day:"numeric",month:"short"});
      var timeStr = gameDate.toLocaleTimeString("es-MX",{hour:"2-digit",minute:"2-digit"});
      var isInTicket = (window._lineTicketPicks||[]).some(function(p){return p.game_key===m.game_key});

      html += '<div style="background:var(--surface);border:1px solid ' + borderColor + ';border-radius:12px;padding:14px;cursor:pointer;transition:border-color .2s;" onmouseover="this.style.borderColor=\'var(--accent)\'" onmouseout="this.style.borderColor=\'' + borderColor + '\'">';
      
      // Header: teams + date
      html += '<div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:10px;">';
      html += '<div style="flex:1;">';
      html += '<div style="font-weight:700;font-size:14px;" onclick="showGameLineHistory(\'' + m.game_key + '\')">' + m.home + ' vs ' + m.away + '</div>';
      html += '<div style="font-size:11px;color:var(--text2);margin-top:2px;">' + dateStr + ' \u00b7 ' + timeStr + '</div>';
      html += '</div>';
      if(isSharp) {
        html += '<span style="font-size:9px;font-weight:700;padding:3px 7px;border-radius:5px;background:rgba(255,76,76,0.15);color:var(--danger);text-transform:uppercase;">\ud83d\udea8 Sharp</span>';
      }
      html += '</div>';

      // Odds movement chips
      var keys = Object.keys(m.movements);
      if(keys.length) {
        html += '<div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px;">';
        keys.forEach(function(k) {
          var mv = m.movements[k];
          var c = mv.direction === "down" ? "var(--accent)" : "var(--danger)";
          var bg = mv.direction === "down" ? "rgba(0,212,170,0.1)" : "rgba(255,76,76,0.1)";
          var arr = mv.direction === "down" ? "\u25bc" : "\u25b2";
          html += '<div style="background:' + bg + ';border-radius:6px;padding:3px 8px;font-size:11px;">';
          html += '<span style="color:var(--text2);">' + mv.label + '</span> ';
          html += '<span style="color:' + c + ';font-weight:700;">' + mv.open.toFixed(2) + '\u2192' + mv.current.toFixed(2) + ' ' + arr + Math.abs(mv.pct_change) + '%</span>';
          html += '</div>';
        });
        html += '</div>';
      } else if(m.current_odds) {
        var co = m.current_odds;
        html += '<div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px;">';
        if(co.h2h_home) html += '<div style="background:rgba(0,212,170,0.08);border-radius:6px;padding:3px 8px;font-size:11px;"><span style="color:var(--text2);">1</span> <span style="color:var(--accent);font-weight:700;">' + co.h2h_home + '</span></div>';
        if(co.h2h_draw) html += '<div style="background:rgba(255,255,255,0.05);border-radius:6px;padding:3px 8px;font-size:11px;"><span style="color:var(--text2);">X</span> <span style="font-weight:700;">' + co.h2h_draw + '</span></div>';
        if(co.h2h_away) html += '<div style="background:rgba(255,76,76,0.08);border-radius:6px;padding:3px 8px;font-size:11px;"><span style="color:var(--text2);">2</span> <span style="color:var(--danger);font-weight:700;">' + co.h2h_away + '</span></div>';
        if(co.total_over) html += '<div style="background:rgba(255,159,67,0.08);border-radius:6px;padding:3px 8px;font-size:11px;"><span style="color:var(--text2);">O' + (m.total_point||'2.5') + '</span> <span style="color:#ff9f43;font-weight:700;">' + co.total_over + '</span></div>';
        html += '</div>';
      }

      // Mini-analysis
      if(m.analysis) {
        html += '<div style="background:var(--surface2);border-radius:8px;padding:8px 10px;margin-bottom:8px;font-size:11px;color:var(--text2);line-height:1.6;">';
        html += '<span style="color:var(--accent);font-weight:700;">\u{1F4CA} An\u00e1lisis:</span> ';
        var parts = m.analysis.split(" | ");
        parts.forEach(function(p, i) {
          if(i > 0) html += '<br>';
          // Highlight key words
          p = p.replace(/FAVORITO/g, '<span style="color:var(--accent);font-weight:700;">FAVORITO</span>');
          p = p.replace(/dinero entrando/g, '<span style="color:var(--accent);">dinero entrando</span>');
          p = p.replace(/dinero saliendo/g, '<span style="color:var(--danger);">dinero saliendo</span>');
          p = p.replace(/Over/g, '<span style="color:#ff9f43;font-weight:600;">Over</span>');
          p = p.replace(/Under/g, '<span style="color:#a29bfe;font-weight:600;">Under</span>');
          html += p;
        });
        // Stats line (corners, shots, cards)
        if(m.stats_line) {
          html += '<div style="display:flex;gap:8px;margin-top:6px;flex-wrap:wrap;">';
          m.stats_line.split(" | ").forEach(function(s) {
            var icon = "";
            var color = "var(--text2)";
            if(s.indexOf("goles") >= 0) { icon = "\u26bd"; color = "var(--accent)"; }
            else if(s.indexOf("corners") >= 0) { icon = "\u{1F6A9}"; color = "#ff9f43"; }
            else if(s.indexOf("tiros") >= 0) { icon = "\u{1F3AF}"; color = "#a29bfe"; }
            else if(s.indexOf("tarjetas") >= 0) { icon = "\u{1F7E8}"; color = "var(--warning)"; }
            html += '<span style="background:rgba(255,255,255,.06);padding:2px 8px;border-radius:6px;font-size:10px;color:'+color+';font-weight:600;">'+icon+" "+s+'</span>';
          });
          html += '</div>';
        }
        html += '</div>';
      }

      // Recommendation
      if(hasRec) {
        var rec = m.recommendation;
        var confColor = rec.confidence==="high" ? "var(--accent)" : "var(--warning)";
        html += '<div style="background:rgba(0,212,170,0.06);border:1px solid rgba(0,212,170,0.15);border-radius:8px;padding:8px 10px;margin-bottom:8px;">';
        html += '<div style="display:flex;align-items:center;gap:6px;margin-bottom:4px;">';
        html += '<span style="font-size:13px;">\ud83d\udca1</span>';
        html += '<strong style="color:var(--accent);font-size:12px;">' + rec.pick + '</strong>';
        html += '<span style="font-size:9px;color:var(--bg);background:' + confColor + ';padding:1px 6px;border-radius:4px;font-weight:700;">' + (rec.confidence==="high"?"ALTA":"MEDIA") + '</span>';
        html += '</div>';
        html += '<div style="font-size:10px;color:var(--text2);line-height:1.4;">' + rec.reasoning + '</div>';
        html += '</div>';
      }

      // Playdoit combos suggestions (NBA/NFL only)
      if(m.sport === "nba" || m.sport === "nfl") {
        var co = m.current_odds || {};
        var tp = m.total_point;
        var sp = m.spread_point;
        var hHome = co.h2h_home || 99;
        var hAway = co.h2h_away || 99;
        var favTeam = hHome < hAway ? m.home : m.away;
        var dogTeam = hHome < hAway ? m.away : m.home;
        var favSpread = sp ? (hHome < hAway ? sp : -sp) : null;

        html += '<div style="background:linear-gradient(135deg,rgba(255,0,0,0.06),rgba(255,100,0,0.06));border:1px solid rgba(255,50,50,0.2);border-radius:8px;padding:10px 12px;margin-bottom:8px;">';
        html += '<div style="display:flex;align-items:center;gap:6px;margin-bottom:8px;"><span style="font-size:13px;">\ud83c\udfb0</span><strong style="color:#ff6b6b;font-size:12px;">Combos Playdoit</strong><span style="font-size:9px;color:var(--text2);background:var(--surface2);padding:1px 6px;border-radius:4px;">Busca estos en Playdoit</span></div>';
        
        // Mercados principales
        html += '<div style="font-size:10px;color:var(--text2);margin-bottom:6px;text-transform:uppercase;font-weight:600;">Mercados Principales</div>';
        html += '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:6px;margin-bottom:8px;">';
        // Ganador
        html += '<div style="background:var(--surface);border-radius:6px;padding:6px;text-align:center;font-size:10px;">';
        html += '<div style="color:var(--text2);margin-bottom:2px;">Ganador</div>';
        html += '<div style="font-family:var(--mono);font-weight:700;color:var(--accent);">' + favTeam.split(" ").pop() + '</div></div>';
        // Handicap
        html += '<div style="background:var(--surface);border-radius:6px;padding:6px;text-align:center;font-size:10px;">';
        html += '<div style="color:var(--text2);margin-bottom:2px;">H\u00e1ndicap</div>';
        html += '<div style="font-family:var(--mono);font-weight:700;">' + (favSpread ? favTeam.split(" ").pop() + " " + favSpread : "-") + '</div></div>';
        // Total
        html += '<div style="background:var(--surface);border-radius:6px;padding:6px;text-align:center;font-size:10px;">';
        html += '<div style="color:var(--text2);margin-bottom:2px;">Total</div>';
        html += '<div style="font-family:var(--mono);font-weight:700;">' + (tp || "-") + '</div></div>';
        html += '</div>';

        // Combos sugeridos
        html += '<div style="font-size:10px;color:var(--text2);margin-bottom:4px;text-transform:uppercase;font-weight:600;">Combos Sugeridos</div>';
        
        var playdoitCombos = [];
        
        if(m.sport === "nba") {
          playdoitCombos.push({combo: favTeam + " Gana + Ambos equipos 110+ pts", risk: "medio", icon: "\ud83d\udfe1"});
          if(tp && tp > 228) {
            playdoitCombos.push({combo: favTeam + " Gana + Over " + tp, risk: "medio", icon: "\ud83d\udfe1"});
          }
          if(tp && tp <= 225) {
            playdoitCombos.push({combo: favTeam + " Gana + Under " + tp, risk: "bajo", icon: "\ud83d\udfe2"});
          }
          if(favSpread) {
            playdoitCombos.push({combo: favTeam + " " + favSpread + " + Over " + (tp||"220"), risk: "medio", icon: "\ud83d\udfe1"});
          }
          playdoitCombos.push({combo: favTeam + " Gana + Ambos equipos 120+ pts", risk: "alto", icon: "\ud83d\udd34"});
          if(hAway < 3.5 && hHome < 3.5) {
            playdoitCombos.push({combo: dogTeam + " Gana + Over " + (tp||"220"), risk: "alto", icon: "\ud83d\udd34"});
          }
        } else {
          // NFL
          playdoitCombos.push({combo: favTeam + " Gana + Under " + (tp||"44.5"), risk: "bajo", icon: "\ud83d\udfe2"});
          playdoitCombos.push({combo: favTeam + " Gana + Over " + (tp||"44.5"), risk: "medio", icon: "\ud83d\udfe1"});
          if(favSpread) {
            playdoitCombos.push({combo: favTeam + " " + favSpread + " + Under " + (tp||"44.5"), risk: "medio", icon: "\ud83d\udfe1"});
          }
          if(hAway < 3.5 || hHome < 3.5) {
            playdoitCombos.push({combo: dogTeam + " Gana + Under " + (tp||"44.5"), risk: "alto", icon: "\ud83d\udd34"});
          }
        }
        
        playdoitCombos.forEach(function(pc) {
          var riskColor = pc.risk === "bajo" ? "var(--accent)" : pc.risk === "medio" ? "var(--warning)" : "var(--danger)";
          html += '<div style="display:flex;justify-content:space-between;align-items:center;padding:4px 0;border-bottom:1px solid rgba(255,255,255,0.03);font-size:11px;">';
          html += '<span>' + pc.icon + ' ' + pc.combo + '</span>';
          html += '<span style="font-size:9px;color:' + riskColor + ';font-weight:700;background:' + riskColor + '15;padding:1px 5px;border-radius:3px;">' + pc.risk.toUpperCase() + '</span>';
          html += '</div>';
        });
        
        html += '</div>';
      }


      // Add to ticket button
      html += '<button onclick="event.stopPropagation();lineTogglePick(\'' + m.game_key + '\',\'' + (m.recommendation?m.recommendation.pick.replace(/'/g,"\\'"):"") + '\',\'' + m.home.replace(/'/g,"\\'") + '\',\'' + m.away.replace(/'/g,"\\'") + '\',\'' + (m.sport||"") + '\')" style="width:100%;padding:8px;border-radius:8px;border:1px solid ' + (isInTicket?"var(--accent)":"var(--border)") + ';background:' + (isInTicket?"rgba(0,212,170,0.12)":"var(--surface2)") + ';color:' + (isInTicket?"var(--accent)":"var(--text2)") + ';font-weight:600;font-size:11px;cursor:pointer;font-family:var(--font);transition:all .2s;">' + (isInTicket?"\u2713 En ticket \u2014 click para quitar":(hasRec?"\u002b Agregar " + m.recommendation.pick + " al ticket":"\u002b Agregar al ticket")) + '</button>';

      html += '</div>';
    });

    html += '</div></div>';
  });

  html += '</div>';
  el.innerHTML = html;
  lineRenderTicketPreview();
}

// ===== LINE TICKET FUNCTIONS =====



async function loadComboTickets(sportFilter) {
  var container = document.getElementById("comboTicketsContent");
  if(!container) return;
  container.innerHTML = '<div style="text-align:center;padding:20px;color:var(--text2);">Cargando combos ML + Props...</div>';
  var url = "/api/line-movement/combo-tickets";
  if(sportFilter) url += "?sport=" + sportFilter;
  var data = await api(url);
  if(!data || !data.combos || !data.combos.length) {
    container.innerHTML = '<div style="text-align:center;padding:20px;color:var(--text2);">No hay combos disponibles para ' + (sportFilter || "todos los deportes") + '. Necesita partidos proximos con player props.</div>';
    return;
  }
  window._comboTickets = data.combos;
  var html = '';
  var typeColors = {boost_safe:"#00d4aa",boost_value:"#ff9f43",boost_stars:"#a29bfe",boost_upset:"#ff6b6b"};
  var typeLabels = {boost_safe:"SEGURO",boost_value:"VALUE",boost_stars:"ESTRELLAS",boost_upset:"UPSET"};
  data.combos.forEach(function(tk, idx) {
    var color = typeColors[tk.type] || "#4dabf7";
    var label = typeLabels[tk.type] || "COMBO";
    html += '<div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:14px;border-top:3px solid ' + color + ';">';
    html += '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">';
    html += '<div style="font-weight:800;font-size:13px;">' + tk.name + '</div>';
    html += '<span style="font-size:9px;font-weight:700;padding:2px 7px;border-radius:5px;background:' + color + '20;color:' + color + ';">' + label + '</span>';
    html += '</div>';
    html += '<div style="font-size:10px;color:var(--text2);margin-bottom:10px;">' + tk.desc + '</div>';
    tk.picks.forEach(function(p) {
      var icon = p.type === "ML" ? "\u{1F3C6}" : "\u{1F3AF}";
      var pickColor = p.type === "ML" ? "var(--accent)" : "#ff9f43";
      html += '<div style="display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid var(--border);font-size:12px;">';
      html += '<div><span style="margin-right:4px;">' + icon + '</span><strong>' + p.pick + '</strong>';
      if(p.prob) html += ' <span style="font-size:10px;color:var(--text2);">(' + p.prob + '%)</span>';
      html += '</div>';
      html += '<span style="font-family:var(--mono);color:' + pickColor + ';font-weight:700;">@ ' + p.odds + '</span>';
      html += '</div>';
    });
    html += '<div style="display:flex;justify-content:space-between;align-items:center;margin-top:10px;padding-top:10px;border-top:1px solid var(--border);">';
    html += '<div><div style="font-size:10px;color:var(--text2);">Momio combinado</div><div style="font-family:var(--mono);font-weight:800;font-size:16px;color:' + color + ';">@ ' + tk.combined_odds + '</div></div>';
    html += '<div style="text-align:right;"><div style="font-size:10px;color:var(--text2);">$100 \u2192</div><div style="font-family:var(--mono);font-weight:800;font-size:16px;color:var(--accent);">$' + Math.round(tk.combined_odds * 100) + '</div></div>';
    html += '</div>';
    html += '<button id="comboSave' + idx + '" onclick="saveComboTicket(' + idx + ')" style="width:100%;margin-top:10px;padding:9px;border-radius:8px;border:none;background:' + color + ';color:var(--bg);font-weight:700;font-size:12px;cursor:pointer;font-family:var(--font);">\u{1F4BE} Guardar Combo</button>';
    html += '</div>';
  });
  container.innerHTML = html;
}

async function saveComboTicket(idx) {
  var tk = (window._comboTickets || [])[idx];
  if(!tk) return;
  var btn = document.getElementById("comboSave" + idx);
  if(btn) { btn.innerHTML = "Guardando..."; btn.disabled = true; }
  var payload = {
    picks: tk.picks.map(function(p) {
      return {pick: p.pick, match: tk.home + " vs " + tk.away, sport: tk.sport, home: tk.home, away: tk.away, odds_decimal: p.odds, start_time: tk.start_time || ""};
    }),
    combined_odds: tk.combined_odds,
    legs: tk.picks.length,
    amount: 100,
    source: "combo_ml_props",
    strategy: tk.name + " " + (tk.type === "combo_safe" ? "Seguro" : "Value")
  };
  try {
    var resp = await fetch("/api/tickets/save", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)});
    var d = await resp.json();
    if(d.success || d.ticket_id) {
      if(btn) { btn.innerHTML = "\u2705 Guardado!"; btn.style.background = "rgba(0,212,170,0.2)"; btn.style.color = "var(--accent)"; }
    } else {
      if(btn) { btn.innerHTML = d.error || "Error"; btn.disabled = false; }
    }
  } catch(e) {
    if(btn) { btn.innerHTML = "Error"; btn.disabled = false; }
  }
}


async function saveAutoTicket(idx) {
  var tk = (window._autoTickets || [])[idx];
  if(!tk) return;
  var btn = document.getElementById("autoTkSave" + idx);
  if(btn) { btn.innerHTML = "Guardando..."; btn.disabled = true; }
  var payload = {
    picks: tk.picks.map(function(p) {
      return {
        pick: p.pick,
        match: p.game,
        sport: tk.sport,
        home: p.home || "",
        away: p.away || "",
        odds_decimal: p.odds,
        start_time: p.start_time || ""
      };
    }),
    combined_odds: tk.combined_odds,
    legs: tk.picks.length,
    amount: 100,
    source: "auto_line_movement",
    strategy: tk.name
  };
  try {
    var resp = await fetch("/api/tickets/save", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)});
    var d = await resp.json();
    if(d.success || d.ticket_id) {
      if(btn) {
        btn.innerHTML = "\u2705 Ticket #" + (d.ticket_id||"") + " guardado!";
        btn.style.background = "rgba(0,212,170,0.2)";
        btn.style.color = "var(--accent)";
      }
    } else {
      if(btn) { btn.innerHTML = d.error || "Error"; btn.disabled = false; }
    }
  } catch(e) {
    if(btn) { btn.innerHTML = "Error de conexi\u00f3n"; btn.disabled = false; }
  }
}

function lineTogglePick(gameKey, pick, home, away, sport) {
  if(!window._lineTicketPicks) window._lineTicketPicks = [];
  var idx = window._lineTicketPicks.findIndex(function(p){return p.game_key===gameKey});
  if(idx >= 0) {
    window._lineTicketPicks.splice(idx, 1);
  } else {
    if(!pick) {
      // No recommendation, use the biggest movement side
      var m = (window._lineMovements||[]).find(function(x){return x.game_key===gameKey});
      if(m && m.biggest_move) {
        pick = m.biggest_move.label + " (" + home + " vs " + away + ")";
      } else {
        pick = home + " ML";
      }
    }
    window._lineTicketPicks.push({game_key:gameKey, pick:pick, home:home, away:away, sport:sport});
  }
  // Re-render just the ticket preview and buttons
  lineRenderTicketPreview();
  // Update buttons without full re-render
  document.querySelectorAll('#lineMovementContent button[onclick*="lineTogglePick"]').forEach(function(btn) {
    var gk = btn.getAttribute("onclick").match(/lineTogglePick\('([^']+)'/);
    if(gk) {
      var inTicket = window._lineTicketPicks.some(function(p){return p.game_key===gk[1]});
      btn.style.borderColor = inTicket ? "var(--accent)" : "var(--border)";
      btn.style.background = inTicket ? "rgba(0,212,170,0.12)" : "var(--surface2)";
      btn.style.color = inTicket ? "var(--accent)" : "var(--text2)";
      if(inTicket) {
        btn.innerHTML = "\u2713 En ticket \u2014 click para quitar";
      } else {
        var mv = (window._lineMovements||[]).find(function(x){return x.game_key===gk[1]});
        btn.innerHTML = mv && mv.recommendation ? "+ Agregar " + mv.recommendation.pick + " al ticket" : "+ Agregar al ticket";
      }
    }
  });
}

function lineAutoSelectPicks() {
  window._lineTicketPicks = [];
  var recs = window._lineRecommendations || [];
  // If we have recommendations, use those
  if(recs.length) {
    var sorted = recs.slice().sort(function(a,b) {
      var ca = a.confidence==="high"?2:1;
      var cb = b.confidence==="high"?2:1;
      return cb - ca;
    });
    sorted.slice(0, 4).forEach(function(rec) {
      window._lineTicketPicks.push({
        game_key: rec.game_key,
        pick: rec.pick,
        home: rec.home,
        away: rec.away,
        sport: rec.sport
      });
    });
  } else {
    // No strong recommendations — pick the FAVORITE of each game, prioritize biggest movements
    var allGames = (window._lineMovements || []).filter(function(m) {
      return m.current_odds && (m.current_odds.h2h_home || m.current_odds.h2h_away);
    });
    // Score each game: lower odds = stronger favorite = better pick
    var scored = allGames.map(function(m) {
      var co = m.current_odds;
      var homeOdds = co.h2h_home || 99;
      var awayOdds = co.h2h_away || 99;
      var drawOdds = co.h2h_draw || 99;
      var bestPick, bestOdds, pickType;
      // Pick the clear favorite (lowest odds)
      if(homeOdds < awayOdds && homeOdds < drawOdds) {
        bestPick = m.home + " ML";
        bestOdds = homeOdds;
        pickType = "fav";
      } else if(awayOdds < homeOdds && awayOdds < drawOdds) {
        bestPick = m.away + " ML";
        bestOdds = awayOdds;
        pickType = "fav";
      } else {
        // Very close — check if draw has value (odds dropping)
        var drawMove = m.movements && m.movements.h2h_draw;
        if(drawMove && drawMove.direction === "down" && Math.abs(drawMove.pct_change) >= 0.8) {
          bestPick = "Empate";
          bestOdds = drawOdds;
          pickType = "draw";
        } else if(homeOdds <= awayOdds) {
          bestPick = m.home + " ML";
          bestOdds = homeOdds;
          pickType = "fav";
        } else {
          bestPick = m.away + " ML";
          bestOdds = awayOdds;
          pickType = "fav";
        }
      }
      // Confidence: strong fav (<1.6) = high, medium fav (1.6-2.2) = medium
      var conf = bestOdds < 1.6 ? "high" : bestOdds < 2.2 ? "medium" : "low";
      return {m: m, pick: bestPick, odds: bestOdds, conf: conf, type: pickType, movePct: Math.abs(m.biggest_move.pct_change)};
    });
    // Sort: high confidence first, then by movement size
    scored.sort(function(a,b) {
      var ca = a.conf === "high" ? 3 : a.conf === "medium" ? 2 : 1;
      var cb = b.conf === "high" ? 3 : b.conf === "medium" ? 2 : 1;
      if(ca !== cb) return cb - ca;
      return b.movePct - a.movePct;
    });
    // Max 1 draw pick, max 4 total
    var drawCount = 0;
    scored.forEach(function(s) {
      if(window._lineTicketPicks.length >= 4) return;
      if(s.type === "draw") {
        if(drawCount >= 1) return;
        drawCount++;
      }
      if(s.conf === "low") return; // skip weak picks
      window._lineTicketPicks.push({
        game_key: s.m.game_key,
        pick: s.pick,
        home: s.m.home,
        away: s.m.away,
        sport: s.m.sport
      });
    });
  }
  lineRenderTicketPreview();
  // Also update the game card buttons
  document.querySelectorAll('#lineMovementContent button[onclick*="lineTogglePick"]').forEach(function(btn) {
    var gk = btn.getAttribute("onclick").match(/lineTogglePick\('([^']+)'/);
    if(gk) {
      var inTicket = window._lineTicketPicks.some(function(p){return p.game_key===gk[1]});
      btn.style.borderColor = inTicket ? "var(--accent)" : "var(--border)";
      btn.style.background = inTicket ? "rgba(0,212,170,0.12)" : "var(--surface2)";
      btn.style.color = inTicket ? "var(--accent)" : "var(--text2)";
      if(inTicket) btn.innerHTML = "\u2713 En ticket \u2014 click para quitar";
    }
  });
}

function lineClearPicks() {
  window._lineTicketPicks = [];
  lineRenderTicketPreview();
  document.querySelectorAll('#lineMovementContent button[onclick*="lineTogglePick"]').forEach(function(btn) {
    btn.style.borderColor = "var(--border)";
    btn.style.background = "var(--surface2)";
    btn.style.color = "var(--text2)";
    var gk = btn.getAttribute("onclick").match(/lineTogglePick\('([^']+)'/);
    if(gk) {
      var mv = (window._lineMovements||[]).find(function(x){return x.game_key===gk[1]});
      btn.innerHTML = mv && mv.recommendation ? "+ Agregar " + mv.recommendation.pick + " al ticket" : "+ Agregar al ticket";
    }
  });
}

function lineRenderTicketPreview() {
  var el = document.getElementById("lineTicketPreview");
  if(!el) return;
  var picks = window._lineTicketPicks || [];
  if(!picks.length) {
    el.innerHTML = '<p style="font-size:12px;color:var(--text2);text-align:center;padding:8px 0;">Selecciona picks de los partidos de abajo o usa \u26a1 Auto-seleccionar</p>';
    return;
  }
  var html = '';
  picks.forEach(function(p, i) {
    html += '<div style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid rgba(0,212,170,0.1);font-size:13px;">';
    html += '<div><strong style="font-family:var(--mono);">' + p.pick + '</strong>';
    html += '<div style="font-size:10px;color:var(--text2);margin-top:1px;">' + p.home + ' vs ' + p.away + ' \u00b7 ' + (p.sport||"").toUpperCase() + '</div></div>';
    html += '<button onclick="lineRemovePick(' + i + ')" style="background:none;border:none;color:var(--danger);cursor:pointer;font-size:14px;padding:4px 8px;">\u2715</button>';
    html += '</div>';
  });
  html += '<div style="display:flex;gap:8px;margin-top:12px;">';
  html += '<button onclick="lineSaveTicket()" style="flex:1;background:var(--accent);color:var(--bg);border:none;padding:10px;border-radius:8px;font-weight:700;font-size:13px;cursor:pointer;font-family:var(--font);">\ud83d\udcbe Guardar Ticket (' + picks.length + ' patas)</button>';
  html += '<button onclick="lineCopyTicket(this)" style="flex:1;background:var(--surface);color:var(--text);border:1px solid var(--border);padding:10px;border-radius:8px;font-weight:600;font-size:13px;cursor:pointer;font-family:var(--font);">\ud83d\udcCB Copiar</button>';
  html += '</div>';
  el.innerHTML = html;
}

function lineRemovePick(index) {
  window._lineTicketPicks.splice(index, 1);
  lineRenderTicketPreview();
  // Update buttons
  document.querySelectorAll('#lineMovementContent button[onclick*="lineTogglePick"]').forEach(function(btn) {
    var gk = btn.getAttribute("onclick").match(/lineTogglePick\('([^']+)'/);
    if(gk) {
      var inTicket = window._lineTicketPicks.some(function(p){return p.game_key===gk[1]});
      btn.style.borderColor = inTicket ? "var(--accent)" : "var(--border)";
      btn.style.background = inTicket ? "rgba(0,212,170,0.12)" : "var(--surface2)";
      btn.style.color = inTicket ? "var(--accent)" : "var(--text2)";
      if(!inTicket) {
        var mv = (window._lineMovements||[]).find(function(x){return x.game_key===gk[1]});
        btn.innerHTML = mv && mv.recommendation ? "+ Agregar " + mv.recommendation.pick + " al ticket" : "+ Agregar al ticket";
      }
    }
  });
}

async function lineSaveTicket() {
  var picks = window._lineTicketPicks || [];
  if(!picks.length) return;
  var payload = {
    picks: picks.map(function(p) {
      var mv = (window._lineMovements||[]).find(function(x){return x.game_key===p.game_key});
        return {pick: p.pick, match: p.home + " vs " + p.away, sport: p.sport, home: p.home, away: p.away, odds_decimal: mv&&mv.current_odds?(Math.min(mv.current_odds.h2h_home||99,mv.current_odds.h2h_away||99)):1.9, start_time: mv?mv.commence_time:""};
    }),
    combined_odds: Math.round(Math.pow(1.9, picks.length) * 100) / 100,
    legs: picks.length,
    amount: 100,
    source: "line_movement"
  };
  try {
    var resp = await fetch("/api/tickets/save", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)});
    var d = await resp.json();
    if(d.success || d.ticket_id) {
      var btn = document.querySelector('#lineTicketPreview button[onclick*="lineSaveTicket"]');
      if(btn) {
        btn.innerHTML = '\u2705 Ticket #' + (d.ticket_id||'') + ' guardado!';
        btn.style.background = 'rgba(0,212,170,0.2)';
        btn.style.color = 'var(--accent)';
        btn.disabled = true;
        setTimeout(function() {
          btn.innerHTML = '\ud83d\udcbe Guardar Ticket (' + picks.length + ' patas)';
          btn.style.background = 'var(--accent)';
          btn.style.color = 'var(--bg)';
          btn.disabled = false;
        }, 3000);
      }
    } else {
      alert(d.error || d.message || 'Error guardando ticket');
    }
  } catch(e) {
    alert('Error de conexi\u00f3n');
  }
}

function lineCopyTicket(btn) {
  var picks = window._lineTicketPicks || [];
  if(!picks.length) return;
  var text = '\ud83c\udfab BetIQ MX \u2014 Ticket Mov. L\u00ednea\n';
  text += picks.map(function(p){return '\u2022 ' + p.pick + ' \u2014 ' + p.home + ' vs ' + p.away + ' (' + (p.sport||"").toUpperCase() + ')'}).join('\n');
  text += '\nPatas: ' + picks.length;
  try {
    navigator.clipboard.writeText(text);
    btn.innerHTML = '\u2705 Copiado!';
    setTimeout(function(){btn.innerHTML = '\ud83d\udccb Copiar';}, 1500);
  } catch(e) {
    btn.innerHTML = 'Error';
    setTimeout(function(){btn.innerHTML = '\ud83d\udccb Copiar';}, 1500);
  }
}

async function showGameLineHistory(gameKey) {
  var data = await api("/api/line-movement/" + gameKey);
  if(!data || !data.timeline) return;
  
  var overlay = document.getElementById("match-detail-overlay");
  if(!overlay) {
    overlay = document.createElement("div");
    overlay.id = "match-detail-overlay";
    overlay.className = "match-detail-overlay";
    document.body.appendChild(overlay);
  }
  overlay.style.display = "flex";
  
  var t = data.timeline;
  var h = '<div class="match-detail-panel" style="max-width:700px;">';
  h += '<button class="match-detail-close" onclick="document.getElementById(\'match-detail-overlay\').style.display=\'none\';document.body.style.overflow=\'\'">\u2715</button>';
  h += '<div style="padding:20px;">';
  h += '<h2 style="color:var(--accent);margin-bottom:4px;">📈 ' + data.home + ' vs ' + data.away + '</h2>';
  h += '<p style="color:var(--text2);font-size:13px;margin-bottom:16px;">' + data.sport.toUpperCase() + ' · ' + new Date(data.commence_time).toLocaleDateString("es-MX",{weekday:"long",day:"numeric",month:"long"}) + ' · ' + data.total_snapshots + ' snapshots</p>';
  
  // Table of snapshots
  h += '<div style="overflow-x:auto;"><table style="width:100%;border-collapse:collapse;font-size:12px;">';
  h += '<tr style="border-bottom:2px solid var(--border);">';
  h += '<th style="padding:8px;text-align:left;color:var(--text2);">Hora</th>';
  h += '<th style="padding:8px;text-align:center;color:var(--accent);">Local</th>';
  h += '<th style="padding:8px;text-align:center;color:var(--text2);">Empate</th>';
  h += '<th style="padding:8px;text-align:center;color:var(--danger);">Visita</th>';
  h += '<th style="padding:8px;text-align:center;color:#ff9f43;">Over</th>';
  h += '<th style="padding:8px;text-align:center;color:#a29bfe;">Under</th>';
  h += '</tr>';
  
  for(var i=0; i<t.timestamps.length; i++) {
    var time = new Date(t.timestamps[i]).toLocaleTimeString("es-MX",{hour:"2-digit",minute:"2-digit"});
    var date = new Date(t.timestamps[i]).toLocaleDateString("es-MX",{day:"numeric",month:"short"});
    
    // Highlight changes from previous
    function cellStyle(arr, idx) {
      if(idx === 0 || !arr[idx] || !arr[idx-1]) return "";
      if(arr[idx] < arr[idx-1]) return "color:var(--accent);font-weight:700;";
      if(arr[idx] > arr[idx-1]) return "color:var(--danger);font-weight:700;";
      return "";
    }
    
    h += '<tr style="border-bottom:1px solid var(--border);">';
    h += '<td style="padding:6px 8px;color:var(--text2);">' + date + ' ' + time + '</td>';
    h += '<td style="padding:6px 8px;text-align:center;' + cellStyle(t.h2h_home,i) + '">' + (t.h2h_home[i]||'-') + '</td>';
    h += '<td style="padding:6px 8px;text-align:center;' + cellStyle(t.h2h_draw,i) + '">' + (t.h2h_draw[i]||'-') + '</td>';
    h += '<td style="padding:6px 8px;text-align:center;' + cellStyle(t.h2h_away,i) + '">' + (t.h2h_away[i]||'-') + '</td>';
    h += '<td style="padding:6px 8px;text-align:center;' + cellStyle(t.total_over,i) + '">' + (t.total_over[i]||'-') + '</td>';
    h += '<td style="padding:6px 8px;text-align:center;' + cellStyle(t.total_under,i) + '">' + (t.total_under[i]||'-') + '</td>';
    h += '</tr>';
  }
  h += '</table></div>';
  
  // Legend
  h += '<div style="margin-top:12px;font-size:11px;color:var(--text3);">';
  h += '<span style="color:var(--accent);">▼ Verde = odds bajando (dinero entrando)</span> · ';
  h += '<span style="color:var(--danger);">▲ Rojo = odds subiendo</span>';
  h += '</div>';
  
  h += '</div></div>';
  overlay.innerHTML = h;
  document.body.style.overflow = "hidden";
}

// ============ SONADORA TICKETS ============
async function loadDreamTickets(){
  var el=document.getElementById("dreamContent");
  if(!el)return;
  el.innerHTML='<div class="loading"><div class="spinner"></div><p style="color:var(--text2);margin-top:12px;">Generando Sonadoras...</p></div>';

  // First take a snapshot to get fresh data
  await fetch(API_BASE+"/api/line-movement/snapshot",{method:"POST"}).catch(function(){});

  // Then generate auto tickets
  var data=await api("/api/line-movement/auto-tickets");
  if(!data||!data.tickets){
    el.innerHTML='<p style="color:var(--text2);text-align:center;padding:40px;">No se pudieron generar tickets. Intenta tomar un snapshot primero.</p>';
    return;
  }

  // Filter only dream tickets
  var dreams=data.tickets.filter(function(t){return t.type==="dream"});

  if(!dreams.length){
    el.innerHTML='<p style="color:var(--text2);text-align:center;padding:40px;">No hay suficientes datos de estadisticas para generar Sonadoras hoy. Se necesitan partidos de futbol con datos de corners/tarjetas.</p>';
    return;
  }

  var html='';
  dreams.forEach(function(tk){
    var gradient='linear-gradient(135deg,rgba(224,86,253,0.1),rgba(243,156,18,0.1))';
    html+='<div style="margin:0 24px 20px;background:'+gradient+';border:2px solid #e056fd;border-radius:16px;overflow:hidden;">';
    html+='<div style="padding:16px 20px;border-bottom:1px solid rgba(224,86,253,0.3);display:flex;justify-content:space-between;align-items:center;">';
    html+='<div><div style="font-weight:800;font-size:16px;color:#e056fd;">'+tk.name+'</div>';
    html+='<div style="font-size:12px;color:var(--text2);margin-top:2px;">'+tk.desc+'</div></div>';
    html+='<span style="background:linear-gradient(135deg,#e056fd,#f39c12);color:#fff;padding:4px 10px;border-radius:6px;font-size:11px;font-weight:800;">SONADORA</span>';
    html+='</div>';

    tk.picks.forEach(function(p){
      var icon=p.pick.toLowerCase().includes("corner")?"⛳":p.pick.toLowerCase().includes("tarjeta")?"🟨":p.pick.toLowerCase().includes("over")?"⚽":"🛡️";
      html+='<div style="padding:10px 20px;border-bottom:1px solid var(--border);display:flex;justify-content:space-between;align-items:center;">';
      html+='<div><div style="font-weight:700;font-size:14px;">'+icon+' '+p.pick+'</div>';
      html+='<div style="font-size:11px;color:var(--text2);">'+p.game+' · '+(p.extra||"")+'</div></div>';
      html+='<span style="font-family:var(--mono);font-weight:800;color:#e056fd;">@ '+(p.odds||"-")+'</span>';
      html+='</div>';
    });

    html+='<div style="padding:14px 20px;display:flex;justify-content:space-between;align-items:center;background:rgba(224,86,253,0.05);">';
    html+='<div><span style="font-size:12px;color:var(--text2);">Momio combinado</span>';
    html+='<div style="font-family:var(--mono);font-weight:900;font-size:20px;color:#e056fd;">@ '+tk.combined_odds+'</div></div>';
    html+='<div style="text-align:right;"><span style="font-size:12px;color:var(--text2);">$100 →</span>';
    html+='<div style="font-family:var(--mono);font-weight:900;font-size:20px;color:#f39c12;">$'+Math.round(100*tk.combined_odds)+'</div></div>';
    html+='</div>';

    html+='<div style="padding:12px 20px;">';
    html+='<button onclick="saveDreamTicket('+JSON.stringify(tk).replace(/"/g,"&quot;")+');this.textContent=\'Guardado!\';this.disabled=true;" style="width:100%;padding:12px;background:linear-gradient(135deg,#e056fd,#f39c12);color:#fff;border:none;border-radius:10px;font-weight:800;font-size:14px;cursor:pointer;">💫 Guardar Sonadora</button>';
    html+='</div></div>';
  });

  el.innerHTML=html;
}

async function saveDreamTicket(tk){
  var picks=tk.picks.map(function(p){
    return{pick:p.pick,match:p.game,home:p.home,away:p.away,sport:p.sport||"futbol",odds_decimal:p.odds,confidence_score:p.prob||50,start_time:p.start_time};
  });
  await fetch(API_BASE+"/api/tickets/save",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({picks:picks,combined_odds:tk.combined_odds,amount:100,strategy:tk.name+" Sonadora"})}).then(function(r){return r.json()}).catch(function(){return null});
}

// ============ LEAGUE SEARCH FILTER ============
function filterLeagues(query){
  query=query.toLowerCase().trim();
  // Search in both home and futbol views
  var containers=document.querySelectorAll(".calendar-leagues");
  containers.forEach(function(container){
    var leagues=container.querySelectorAll(".cal-league");
    var otherSection=document.getElementById("otherLeaguesSection");
    // Show other leagues section when searching
    if(otherSection && query.length>0){
      otherSection.style.display="block";
    }
    leagues.forEach(function(league){
      var name=league.querySelector(".cal-league-name");
      var country=league.querySelector(".cal-league-country");
      var games=league.querySelectorAll(".cal-game");
      var leagueName=(name?name.textContent:"").toLowerCase();
      var countryName=(country?country.textContent:"").toLowerCase();
      // Check if any team in the league matches
      var teamMatch=false;
      games.forEach(function(g){
        if(g.textContent.toLowerCase().indexOf(query)>=0)teamMatch=true;
      });
      if(query===""||leagueName.indexOf(query)>=0||countryName.indexOf(query)>=0||teamMatch){
        league.style.display="";
        league.classList.remove("collapsed");
      }else{
        league.style.display="none";
      }
    });
  });
}
