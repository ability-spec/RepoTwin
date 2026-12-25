"""Standalone RepoTwin web page."""

PAGE = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#FFCF33">
<title>__TITLE__</title><meta name="description" content="Find GitHub projects that do the same job as yours.">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Dela+Gothic+One&family=Golos+Text:wght@400;500;700&display=swap" rel="stylesheet">
<style>
:root{--ink:#14213D;--sun:#FFCF33;--you:#4D8DFF;--them:#FF8468;--both:#4D4A6A;--soft:#DCE4F2;--display:"Dela Gothic One","Arial Black",sans-serif}
*{box-sizing:border-box}body{margin:0;min-height:100vh;background:var(--ink);color:white;font:17px/1.5 "Golos Text",system-ui,sans-serif}h1,h2,p{margin:0}
.wrap{max-width:1120px;margin:auto;padding:0 24px}.top{background:var(--sun);color:var(--ink)}
.bar{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px 24px;padding:18px 0}.brand{font:24px/1.2 var(--display);color:var(--ink);text-decoration:none}
form{display:flex;gap:8px;flex:1 1 320px;max-width:540px;min-width:0}input{min-width:0;flex:1;height:52px;padding:0 18px;border:3px solid var(--ink);border-radius:28px;font:inherit}
button{font:inherit;cursor:pointer}form button{border:0;border-radius:28px;padding:0 22px;background:var(--ink);color:white;font-weight:bold}
.home{min-height:100vh;background:var(--sun)}.hero{display:flex;align-items:center;flex-wrap:wrap;gap:32px 48px;padding:8vh 0 56px}
.hero-copy{flex:1 1 460px;display:flex;flex-direction:column;gap:24px;min-width:0}.hero h1{font:clamp(36px,6vw,72px)/1.05 var(--display)}
.hero-art{width:100%;max-width:420px;flex:1 1 300px}.swap{font-size:clamp(20px,2.8vw,32px);font-weight:bold;overflow-wrap:anywhere}.swap b{padding:0 4px}.hub{background:#1B4FD6;color:white}.twin{background:var(--them)}
.lead{max-width:46ch;font-size:19px}.results{display:flex;flex-direction:column;gap:28px;padding-top:36px;padding-bottom:64px}
.target{display:flex;justify-content:space-between;align-items:flex-end;flex-wrap:wrap;gap:18px 36px}.target>div{min-width:0;flex:1 1 380px}
.target h1{font:clamp(22px,2.6vw,30px)/1.2 var(--display);overflow-wrap:anywhere}.target h1 a{color:white;text-decoration:none}.target p{margin-top:6px;color:var(--soft)}
.modes,.twins{display:flex;flex-wrap:wrap;gap:7px}.modes a{padding:10px 15px;border-radius:22px;color:white;text-decoration:none}.modes a[aria-current]{background:var(--sun);color:var(--ink);font-weight:bold}
.twins button{border:2px solid var(--them);border-radius:24px;padding:9px 16px;background:none;color:white}.twins button[aria-pressed=true]{background:var(--them);color:var(--ink)}
.notice{padding:14px 18px;border-radius:14px;background:#26365A}.tabs{display:flex;justify-content:space-between;margin-bottom:-1px}.tabs i{height:28px;width:32%;border-radius:14px 14px 0 0}
.tabs i:first-child,.you{background:var(--you)}.tabs i:last-child,.them{background:var(--them)}.folders{display:flex;min-height:350px;border-radius:0 0 16px 16px;overflow:hidden}
.folders>section{min-width:0;padding:24px;display:flex;flex-direction:column;justify-content:space-between;gap:20px}.you,.them{flex:1 1 200px;color:var(--ink)}.both{flex:1 1 300px;background:var(--both)}
.score{font:clamp(40px,6vw,72px)/1 var(--display)}.folders h2{margin-bottom:12px;font-size:17px}
dl{margin:0;display:flex;flex-direction:column;gap:10px}dt{font-size:15px;line-height:1.3}dd{margin:0;font-size:19px;font-weight:bold;overflow-wrap:anywhere}.both dt{color:var(--soft)}
.about{display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:18px 36px}.about>div{flex:1 1 380px;display:flex;flex-direction:column;gap:8px;min-width:0}
.what{font-size:20px}.why{color:var(--soft)}.open{padding:13px 24px;border-radius:26px;background:white;color:var(--ink);font-weight:bold;text-decoration:none}
.quotes{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:24px}.quotes h2{margin-bottom:10px}.quotes ul{list-style:none;padding:0;margin:0;display:grid;gap:12px}.quotes b{display:block}.quotes q{color:var(--soft);overflow-wrap:anywhere}
.state{display:flex;flex-wrap:wrap;align-items:center;gap:24px 44px;padding:24px 0}.state svg{width:240px;max-width:100%}.state>div{display:flex;flex-direction:column;align-items:flex-start;gap:12px;max-width:56ch}.state h2{font:clamp(24px,3vw,36px)/1.2 var(--display)}
.state button{border:0;border-radius:24px;padding:12px 22px;background:var(--sun);font-weight:bold}.busy .right{animation:meet 1.8s ease-in-out infinite alternate}@keyframes meet{from{transform:translateX(45px)}to{transform:translateX(0)}}
@media(max-width:760px){.wrap{padding:0 16px}.bar form{flex:1 1 100%;max-width:none}.folders{flex-direction:column}.folders>section{flex:none!important}.tabs i{width:50%}.tabs i:last-child{display:none}.hero-art{max-width:320px}}
@media(prefers-reduced-motion:reduce){.busy .right{animation:none}}
</style></head><body><div id="app"></div><noscript><p>RepoTwin needs JavaScript to show results.</p></noscript>
<script>
const BOOT=__BOOT__,app=document.getElementById("app");
const MODE_NAMES={analogs:"Twins",approach:"Same job, other field",neighbors:"Same field, other job"};
const FIELD_NAMES={problem:"Job",inputs:"Takes in",outputs:"Gives back",users:"Made for",approach:"How it works",domain:"Field",language:"Language"};
function el(tag,attrs,...kids){const n=document.createElement(tag);for(const [k,v] of Object.entries(attrs||{})){if(k==="class")n.className=v;else if(k==="onclick")n.addEventListener("click",v);else n.setAttribute(k,v)}for(const k of kids)if(k!=null)n.append(k&&k.nodeType?k:String(k));return n}
function drawing(markup){const t=document.createElement("template");t.innerHTML = markup;return t.content.firstElementChild}
function folders(busy=false,alone=false,sad=false){
 const mouth=sad?"M74 195c12-14 32-14 44 0":"M74 185c12 14 32 14 44 0";
 const right=alone?"":'<g class="right" transform="translate(120 0)"><path d="M120 252V325h14M170 252V325h14" fill="none" stroke="#14213D" stroke-width="6"/><path d="M30 82a14 14 0 0 1 14-14h52l18 24h82a14 14 0 0 1 14 14v132a14 14 0 0 1-14 14H44a14 14 0 0 1-14-14z" fill="#FF8468" stroke="#14213D" stroke-width="6"/><g fill="#fff" stroke="#14213D" stroke-width="6"><circle cx="126" cy="148" r="20"/><circle cx="176" cy="148" r="20"/></g><g fill="#14213D"><circle cx="128" cy="148" r="8"/><circle cx="178" cy="148" r="8"/></g><path d="M130 186c10 14 32 14 42 0" fill="none" stroke="#14213D" stroke-width="6"/></g>';
 const svg='<svg class="'+(busy?"busy":"")+'" viewBox="'+(alone?"20 50 200 285":busy?"10 50 420 285":"10 50 340 285")+'" aria-hidden="true"><path d="M80 252V325H66M130 252V325H116" fill="none" stroke="#14213D" stroke-width="6"/><path d="M30 82a14 14 0 0 1 14-14h52l18 24h82a14 14 0 0 1 14 14v132a14 14 0 0 1-14 14H44a14 14 0 0 1-14-14z" fill="#4D8DFF" stroke="#14213D" stroke-width="6"/><g fill="#14213D"><circle cx="72" cy="148" r="8"/><circle cx="118" cy="148" r="8"/></g><path d="'+mouth+'" fill="none" stroke="#14213D" stroke-width="6"/>'+right+'</svg>';
 return drawing(svg)
}
function searchForm(){return el("form",{action:"/go",method:"get"},el("input",{name:"repo",placeholder:"github.com/owner/repo",required:"","aria-label":"GitHub repository",autocapitalize:"off",autocomplete:"off"}),el("button",{type:"submit"},"Find twins"))}
function brand(){return el("a",{href:"/",class:"brand"},"RepoTwin")}
function renderIndex(){
 const bad=location.search.includes("error=1");
 app.append(el("div",{class:"top home"},el("div",{class:"wrap"},el("header",{class:"bar"},brand()),el("main",{class:"hero"},
 el("div",{class:"hero-copy"},el("h1",{},"Meet your repo’s twin"),
 el("div",{class:"swap"},el("div",{},"github.com/",el("b",{class:"hub"},"owner"),"/repo"),el("div",{},"gitrepotwin.com/",el("b",{class:"twin"},"owner"),"/repo")),
 el("p",{class:"lead"},"Change one word in the address, or paste a link. We read the README and find projects that do the same job."),
 searchForm(),bad?el("p",{role:"alert"},"That link doesn’t look like a GitHub repo."):null),folders()))))
}
function state(picture,title,text,extra){return el("div",{class:"state"},picture,el("div",{},el("h2",{},title),text?el("p",{},text):null,extra))}
function fieldList(match,side){
 const list=el("dl",{});
 for(const [key,same] of Object.entries(match.matches||{})){
  if(same!==(side==="both"))continue;
  const pair=(match.facts||{})[key]||{},value=side==="them"?pair.theirs:side==="you"?pair.yours:(pair.yours||pair.theirs);
  list.append(el("div",{},el("dt",{},FIELD_NAMES[key]||key),el("dd",{},value||(side==="both"?"Same":"Not stated"))))
 }
 return list.childElementCount?list:el("p",{},side==="both"?"Nothing on our list.":"Nothing. It matches on every point.")
}
function quoteList(match){
 const box=el("div",{class:"quotes"}),diffs=match.differences||[];
 for(const label of new Set(diffs.map(d=>d.label))){const ul=el("ul",{});for(const d of diffs)if(d.label===label)ul.append(el("li",{},el("b",{},d.feature),el("q",{},d.quote)));box.append(el("section",{},el("h2",{},label),ul))}
 return box.childElementCount?box:null
}
function renderMatch(m){
 const side="flex-grow:"+(m.total-m.score+1),tabs=el("div",{class:"tabs","aria-hidden":"true"},el("i"),el("i"));
 const panels=el("div",{class:"folders"},
 el("section",{class:"you",style:side},folders(false,true),el("div",{},el("h2",{},"Only yours"),fieldList(m,"you"))),
 el("section",{class:"both",style:"flex-grow:"+(m.score+1)},el("p",{class:"score"},m.score+" of "+m.total),el("div",{},el("h2",{},"Both"),fieldList(m,"both"))),
 el("section",{class:"them",style:side},folders(false,true),el("div",{},el("h2",{},"Only theirs"),fieldList(m,"them"))));
 return el("div",{style:"display:flex;flex-direction:column;gap:28px"},el("div",{},tabs,panels),
 el("div",{class:"about"},el("div",{},el("p",{class:"what"},m.summary||m.description||""),m.reason?el("p",{class:"why"},m.reason):null,el("p",{class:"why"},Number(m.stars||0).toLocaleString("en")+" stars on GitHub")),
 el("a",{class:"open",href:"https://github.com/"+m.full_name,target:"_blank",rel:"noopener"},"Open on GitHub")),quoteList(m))
}
function renderMatches(matches){
 const stage=el("div",{"aria-live":"polite"}),buttons=matches.map((m,i)=>el("button",{type:"button","aria-pressed":String(i===0),onclick:()=>show(i)},m.full_name));
 function show(i){buttons.forEach((b,k)=>b.setAttribute("aria-pressed",String(k===i)));stage.replaceChildren(renderMatch(matches[i]))}
 show(0);return [el("div",{class:"twins",role:"group","aria-label":"Found projects"},...buttons),stage]
}
async function renderRepo(repo,mode){
 const about=el("p",{}),modes=el("nav",{class:"modes","aria-label":"Kinds of match"});
 for(const m of BOOT.modes)modes.append(el("a",Object.assign({href:"/"+repo+"/"+m},m===mode?{"aria-current":"page"}:{}),MODE_NAMES[m]||BOOT.labels[m]));
 const body=el("div",{style:"display:flex;flex-direction:column;gap:28px"});
 app.append(el("div",{class:"top"},el("div",{class:"wrap"},el("header",{class:"bar"},brand(),searchForm()))),
 el("main",{class:"wrap results"},el("div",{class:"target"},el("div",{},el("h1",{},el("a",{href:"https://github.com/"+repo,target:"_blank",rel:"noopener"},repo)),about),modes),body));
 async function load(){
  body.replaceChildren(state(folders(true),"Looking for a twin","We read your README, search GitHub and check the best candidates. The first search may take a minute."));
  let data;
  try{const r=await fetch("/api/similar/"+repo+"?mode="+encodeURIComponent(mode));data=await r.json().catch(()=>({}));if(!r.ok)throw new Error(data.error||"The server didn’t answer properly.")}
  catch(e){body.replaceChildren(state(folders(false,true,true),"The search didn’t finish",e instanceof TypeError?"The connection dropped. Check your internet and try again.":e.message,el("button",{type:"button",onclick:load},"Try again")));return}
  const known=s=>s&&s!=="unknown",job=data.card?.problem||"";
  about.textContent=known(job)?job[0].toUpperCase()+job.slice(1)+(known(data.card.domain)?" ("+data.card.domain+")":""):data.target?.description||"";
  body.replaceChildren();if(data.notice)body.append(el("p",{class:"notice"},data.notice));
  if(data.matches?.length)body.append(...renderMatches(data.matches));
  else if(!data.notice){const other=mode==="neighbors"?"approach":"neighbors";body.append(state(folders(false,true),"One of a kind, so far","We checked "+data.judged+" of "+data.candidates_found+" projects and none fits here. We’d rather show nothing than a bad match.",el("a",{href:"/"+repo+"/"+other},"See "+MODE_NAMES[other])))}
  body.append(el("details",{},el("summary",{},"How we searched"),el("p",{},"Found "+data.candidates_found+" projects and checked "+data.judged+". The score counts matching points out of 7. It comes from READMEs, not code."),el("p",{},"Searches: "+(data.queries||[]).join(" | "))))
 }
 load()
}
if(BOOT.page)renderRepo(BOOT.page.repo,BOOT.page.mode);else renderIndex();
</script></body></html>
"""
