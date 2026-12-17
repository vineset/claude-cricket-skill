"""Build a self-contained HTML explorer from data/schedule.csv (men's divisions).

Usage: python make_html.py   ->  data/arcl_grounds.html
Filters: season, division, town. Towns are grouped by default
(SeaTac -> Renton, Redmond + Bellevue together); a checkbox shows plain cities.
"""
import csv
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

GROUP = {"Redmond": "Redmond + Bellevue", "Bellevue": "Redmond + Bellevue"}


def plain_city(ground):
    g = ground.lower()
    if "seatac" in g:
        return "SeaTac"
    return None


def field(ground):
    return re.sub(r"\s*\((section|pitch)[^)]*\)", "", ground, flags=re.I).strip()


def main():
    rows = [r for r in csv.DictReader(open(os.path.join(DATA, "schedule.csv"), encoding="utf-8"))
            if 3 <= int(r["league_id"]) <= 16]
    seasons, divs, grounds, teams = [], [], [], []

    def idx(lst, v):
        if v not in lst:
            lst.append(v)
        return lst.index(v)

    for r in sorted(rows, key=lambda r: int(r["season_id"])):
        idx(seasons, r["season"])
    for d in sorted({r["division"] for r in rows}):
        idx(divs, d)
    ground_info = {}
    games = []
    for r in rows:
        g = r["ground"].strip()
        if g.lower() not in ground_info:
            city = plain_city(g) or r["city"]          # schedule.csv already maps SeaTac->Renton
            grouped = GROUP.get(r["city"], r["city"])
            ground_info[g.lower()] = len(grounds)
            grounds.append({"name": g, "field": field(g), "city": city, "town": grouped})
        games.append([seasons.index(r["season"]), divs.index(r["division"]), ground_info[g.lower()],
                      idx(teams, r["team1"]), idx(teams, r["team2"]), r["date"]])
    data = {"seasons": seasons, "divs": divs, "grounds": grounds, "teams": teams, "games": games}
    html = TEMPLATE.replace("__DATA__", json.dumps(data, separators=(",", ":")))
    out = os.path.join(DATA, "arcl_grounds.html")
    open(out, "w", encoding="utf-8").write(html)
    print(f"{len(games)} games -> {out}")


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ARCL grounds by town</title>
<style>
:root{--bg:#f7f7f5;--card:#fff;--ink:#1d1d1b;--mute:#6b6b66;--line:#e4e4df;--acc:#2f6f4f;--acc2:#e9f2ec}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,-apple-system,Segoe UI,sans-serif;background:var(--bg);color:var(--ink)}
header{padding:20px 24px 8px}h1{margin:0;font-size:20px}header p{margin:4px 0 0;color:var(--mute)}
.wrap{display:grid;grid-template-columns:260px 1fr;gap:16px;padding:12px 24px 32px}
@media(max-width:860px){.wrap{grid-template-columns:1fr}}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px}
.filters h3{margin:14px 0 6px;font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:var(--mute);display:flex;justify-content:space-between}
.filters h3:first-child{margin-top:0}.filters h3 a{font-size:11px;text-transform:none;letter-spacing:0;color:var(--acc);cursor:pointer}
.chips{display:flex;flex-wrap:wrap;gap:6px}
.chip{border:1px solid var(--line);border-radius:999px;padding:3px 10px;cursor:pointer;user-select:none;background:#fff;font-size:13px}
.chip.on{background:var(--acc);border-color:var(--acc);color:#fff}
label.opt{display:flex;gap:6px;align-items:center;margin-top:6px;font-size:13px;cursor:pointer}
main{display:flex;flex-direction:column;gap:16px;min-width:0}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
.kpi .v{font-size:22px;font-weight:600}.kpi .l{color:var(--mute);font-size:12px}
h2{margin:0 0 10px;font-size:15px;display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}
h2 .seg{font-weight:400;font-size:12px}
.seg button{border:1px solid var(--line);background:#fff;padding:3px 10px;cursor:pointer;font-size:12px}
.seg button:first-child{border-radius:6px 0 0 6px}.seg button:last-child{border-radius:0 6px 6px 0}
.seg button.on{background:var(--acc);color:#fff;border-color:var(--acc)}
.tbl{overflow:auto}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
th,td{padding:6px 10px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
th:first-child,td:first-child{text-align:left}th{font-size:12px;color:var(--mute);font-weight:600;cursor:pointer}
tr.tot td{font-weight:600;border-top:2px solid var(--line)}
td.heat{position:relative}td .bar{position:absolute;inset:3px 4px;border-radius:4px;background:var(--acc);z-index:0}
td .n{position:relative;z-index:1}
.note{color:var(--mute);font-size:12px;margin-top:8px}
.empty{color:var(--mute);padding:20px;text-align:center}
</style></head><body>
<header><h1>ARCL men's games by town</h1>
<p>Source: arcl.org league schedules. Share = games in a town ÷ all games in the selected seasons and divisions.</p></header>
<div class="wrap">
<aside class="card filters">
  <h3>Season <a data-all="season">all</a></h3><div class="chips" id="f-season"></div>
  <h3>Division <a data-all="div">all</a></h3><div class="chips" id="f-div"></div>
  <h3>Town <a data-all="town">all</a></h3><div class="chips" id="f-town"></div>
  <label class="opt"><input type="checkbox" id="grouped" checked> Group towns (SeaTac → Renton, Redmond + Bellevue)</label>
  <p class="note">Teams = teams in a division that played at least one game in the town. Fields = distinct fields (pitches/sections of one field count once). Hidden Valley is listed by ARCL as Bellevue.</p>
</aside>
<main>
  <div class="kpis">
    <div class="card kpi"><div class="v" id="k-games">–</div><div class="l">games in selected towns</div></div>
    <div class="card kpi"><div class="v" id="k-share">–</div><div class="l">share of all games</div></div>
    <div class="card kpi"><div class="v" id="k-divs">–</div><div class="l">division-seasons</div></div>
    <div class="card kpi"><div class="v" id="k-grounds">–</div><div class="l">fields used</div></div>
  </div>
  <section class="card"><h2>By town <span class="note" style="margin:0">averages are per division per season</span></h2><div class="tbl" id="t-town"></div></section>
  <section class="card"><h2>Share matrix
    <span class="seg" id="rows"><button data-v="div" class="on">Rows: division</button><button data-v="season">Rows: season</button></span>
    <span class="seg" id="metric"><button data-v="share" class="on">Share %</button><button data-v="games">Games</button></span></h2>
    <div class="tbl" id="t-matrix"></div></section>
  <section class="card"><h2>Grounds</h2><div class="tbl" id="t-ground"></div></section>
  <section class="card"><h2>Teams playing most in selected towns</h2><div class="tbl" id="t-team"></div></section>
</main></div>
<script>
const D=__DATA__;
const S={season:new Set(D.seasons.map((_,i)=>i)),div:new Set(D.divs.map((_,i)=>i)),town:null,grouped:true,rows:'div',metric:'share',sort:{}};
const townOf=g=>S.grouped?D.grounds[g].town:D.grounds[g].city;
const allTowns=()=>{const c={};D.games.forEach(x=>{const t=townOf(x[2]);c[t]=(c[t]||0)+1});return Object.keys(c).sort((a,b)=>c[b]-c[a])};
const pct=(v,T)=>!v?'–':(100*v/T<0.5?'<1%':Math.round(100*v/T)+'%');
const fmt=n=>n.toLocaleString();
function chips(id,labels,key){const el=document.getElementById(id);el.innerHTML='';labels.forEach((l,i)=>{const k=key=='town'?l:i;const c=document.createElement('span');c.className='chip'+(S[key].has(k)?' on':'');c.textContent=key=='div'?l.replace('Div ',''):l;c.onclick=()=>{S[key].has(k)?S[key].delete(k):S[key].add(k);render()};el.appendChild(c)})}
document.querySelectorAll('[data-all]').forEach(a=>a.onclick=()=>{const k=a.dataset.all;const full=k=='season'?D.seasons.map((_,i)=>i):k=='div'?D.divs.map((_,i)=>i):allTowns();S[k]=S[k].size==full.length?new Set():new Set(full);render()});
document.getElementById('grouped').onchange=e=>{S.grouped=e.target.checked;S.town=new Set(allTowns());render()};
for(const id of ['rows','metric'])document.getElementById(id).querySelectorAll('button').forEach(b=>b.onclick=()=>{S[id]=b.dataset.v;document.querySelectorAll('#'+id+' button').forEach(x=>x.classList.toggle('on',x==b));render()});
function table(el,head,rows,opts={}){
  const key=el.id,st=S.sort[key];
  if(st)rows.sort((a,b)=>{const x=a.v[st.i],y=b.v[st.i];return (typeof x=='string'?x.localeCompare(y):x-y)*st.d});
  let h='<table><thead><tr>'+head.map((t,i)=>`<th data-i="${i}">${t}${st&&st.i==i?(st.d>0?' ▲':' ▼'):''}</th>`).join('')+'</tr></thead><tbody>';
  rows.forEach(r=>h+=`<tr class="${r.cls||''}">`+r.c.map((c,i)=>{if(r.heat&&r.heat[i]!=null)return `<td class="heat"><span class="bar" style="opacity:${(.08+.6*r.heat[i]).toFixed(2)}"></span><span class="n" style="color:${r.heat[i]>.55?'#fff':'inherit'}">${c}</span></td>`;return `<td>${c}</td>`}).join('')+'</tr>');
  if(opts.total)h+=`<tr class="tot">`+opts.total.map(c=>`<td>${c}</td>`).join('')+'</tr>';
  el.innerHTML=rows.length?h+'</tbody></table>':'<div class="empty">No games match these filters.</div>';
  el.querySelectorAll('th').forEach(th=>th.onclick=()=>{const i=+th.dataset.i;S.sort[key]={i,d:st&&st.i==i?-st.d:-1};render()});
}
function render(){
  const towns=allTowns(); if(!S.town)S.town=new Set(towns);
  chips('f-season',D.seasons,'season');chips('f-div',D.divs,'div');chips('f-town',towns,'town');
  const base=D.games.filter(x=>S.season.has(x[0])&&S.div.has(x[1]));
  const sel=base.filter(x=>S.town.has(townOf(x[2])));
  const sd=new Set(base.map(x=>x[0]+'|'+x[1])); const N=sd.size||1;
  const fieldsUsed=new Set(sel.map(x=>D.grounds[x[2]].field.toLowerCase()));
  document.getElementById('k-games').textContent=fmt(sel.length);
  document.getElementById('k-share').textContent=base.length?pct(sel.length,base.length):'–';
  document.getElementById('k-divs').textContent=sd.size;
  document.getElementById('k-grounds').textContent=fieldsUsed.size;
  // by town
  const per={};base.forEach(x=>{const t=townOf(x[2]);const p=per[t]=per[t]||{g:0,t:{},f:{}};p.g++;const k=x[0]+'|'+x[1];(p.t[k]=p.t[k]||new Set()).add(x[3]).add(x[4]);(p.f[k]=p.f[k]||new Set()).add(D.grounds[x[2]].field.toLowerCase())});
  const sum=o=>Object.values(o).reduce((a,s)=>a+s.size,0);
  const tr=towns.filter(t=>S.town.has(t)&&per[t]).map(t=>{const p=per[t];const v=[t,p.g,p.g/base.length,sum(p.t)/N,sum(p.f)/N,p.g/N];return{v,c:[t,fmt(p.g),pct(p.g,base.length),v[3].toFixed(1),v[4].toFixed(1),v[5].toFixed(1)]}});
  table(document.getElementById('t-town'),['Town','Games','Share','Teams / div','Fields / div','Games / div'],tr);
  // matrix
  const rk=S.rows=='div'?1:0, labels=S.rows=='div'?D.divs:D.seasons;
  const inBase=new Set(base.map(x=>townOf(x[2])));const cols=towns.filter(t=>S.town.has(t)&&inBase.has(t));
  const mr=[];labels.forEach((l,i)=>{if(!(rk==1?S.div:S.season).has(i))return;const g=base.filter(x=>x[rk]==i);if(!g.length)return;const c={};g.forEach(x=>{const t=townOf(x[2]);c[t]=(c[t]||0)+1});
    const vals=cols.map(t=>c[t]||0);mr.push({v:[l,...vals.map(v=>v/g.length)],c:[l.replace('Div ','Div '),...vals.map(v=>S.metric=='share'?pct(v,g.length):(v?fmt(v):'–'))],heat:[null,...vals.map(v=>v/g.length)]})});
  const tc={};base.forEach(x=>{const t=townOf(x[2]);tc[t]=(tc[t]||0)+1});
  table(document.getElementById('t-matrix'),[S.rows=='div'?'Division':'Season',...cols],mr,{total:['All',...cols.map(t=>S.metric=='share'?pct(tc[t]||0,base.length):fmt(tc[t]||0))]});
  // grounds
  const gc={};sel.forEach(x=>{const f=D.grounds[x[2]].field;const k=f.toLowerCase();const o=gc[k]=gc[k]||{f,town:townOf(x[2]),g:0,s:new Set(),d:new Set()};o.g++;o.s.add(x[0]);o.d.add(x[1])});
  const gr=Object.values(gc).sort((a,b)=>b.g-a.g).map(o=>({v:[o.f,o.town,o.g,o.g/sel.length,o.s.size,o.d.size],c:[o.f,o.town,fmt(o.g),pct(o.g,sel.length),o.s.size,o.d.size]}));
  table(document.getElementById('t-ground'),['Field','Town','Games','Share of selection','Seasons','Divisions'],gr);
  // teams
  const tm={};sel.forEach(x=>{for(const t of [x[3],x[4]]){const k=t+'|'+x[1];const o=tm[k]=tm[k]||{n:D.teams[t],d:D.divs[x[1]],g:0,s:new Set()};o.g++;o.s.add(x[0])}});
  const tt=Object.values(tm).sort((a,b)=>b.g-a.g).slice(0,50).map(o=>({v:[o.n,o.d,o.g,o.s.size],c:[o.n,o.d,o.g,o.s.size]}));
  table(document.getElementById('t-team'),['Team','Division','Games here','Seasons'],tt);
}
render();
</script></body></html>
"""

if __name__ == "__main__":
    main()
