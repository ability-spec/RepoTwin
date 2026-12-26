"""The one HTML page. web.py fills __TITLE__ and __BOOT__; everything else happens in the browser.

All text from GitHub or the LLM goes in through textContent (see el()), never innerHTML.
"""

PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#FFCF33">
<title>__TITLE__</title>
<meta name="description" content="Find GitHub projects that do the same job as yours.">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Cpath d='M1 5h8l3 4h8v18H1z' fill='%234D8DFF'/%3E%3Cpath d='M12 5h8l3 4h8v18H12z' fill='%23FF8468'/%3E%3Cpath d='M12 9h8v18h-8z' fill='%2314213D'/%3E%3C/svg%3E">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Dela+Gothic+One&family=Golos+Text:wght@400;500;700&display=swap">
<style>
  :root { --ink:#14213D; --sun:#FFCF33; --you:#4D8DFF; --them:#FF8468; --both:#4D4A6A; --soft:#DCE4F2;
          --display:"Dela Gothic One","Arial Black",sans-serif; }
  * { box-sizing:border-box }
  html { background:var(--ink) }
  body { margin:0; min-height:100vh; background:var(--ink); color:#fff; font:17px/1.5 "Golos Text",system-ui,sans-serif }
  h1,h2,h3,p { margin:0 }
  :focus-visible { outline:3px solid #fff; outline-offset:3px }
  .wrap { max-width:1120px; margin:0 auto; padding:0 24px }

  .top { background:var(--sun); color:var(--ink) }
  .top :focus-visible { outline-color:var(--ink) }
  .bar { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:12px 32px; padding:18px 0 }
  .brand { color:var(--ink); text-decoration:none; font:400 24px/1.2 var(--display) }
  form { display:flex; flex:1 1 320px; min-width:0; max-width:540px; gap:8px }
  input { flex:1 1 0; min-width:0; height:52px; padding:0 20px; border:3px solid var(--ink); border-radius:26px; background:#fff; color:var(--ink); font:inherit }
  input::placeholder { color:#4F5B75; opacity:1 }
  button { font:inherit; cursor:pointer }
  form button { height:52px; padding:0 24px; border:0; border-radius:26px; background:var(--ink); color:#fff; font-weight:700; white-space:nowrap }

  .home { min-height:100vh; background:var(--sun) }
  .hero { display:flex; flex-wrap:wrap; align-items:center; gap:24px 40px; padding:5vh 0 48px }
  .hero > div { flex:1 1 480px; min-width:0; display:flex; flex-direction:column; gap:26px }
  .hero h1 { font:400 clamp(36px,6vw,72px)/1.04 var(--display); letter-spacing:-.02em; text-wrap:balance }
  .hero svg { flex:1 1 320px; min-width:0; width:100%; max-width:480px }
  .hero form { flex:none }
  .swap { font-size:clamp(21px,2.8vw,32px); line-height:1.35; font-weight:700; letter-spacing:-.02em; overflow-wrap:anywhere }
  .swap b { padding:0 5px }
  .swap .hub { background:#1B4FD6; color:#fff }
  .swap .twin { background:var(--them) }
  .lead { max-width:46ch; font-size:19px }

  .stage { background:var(--sun); color:var(--ink); border-bottom:6px solid var(--ink) }
  .stage :focus-visible { outline-color:var(--ink) }
  .stage .wrap { display:flex; flex-direction:column; gap:24px; padding-top:20px; padding-bottom:28px }
  .target { display:flex; flex-wrap:wrap; align-items:flex-end; justify-content:space-between; gap:18px 40px }
  .target > div { flex:1 1 400px; min-width:0 }
  .target h1 { font:400 clamp(21px,2.6vw,30px)/1.2 var(--display); overflow-wrap:anywhere }
  .target h1 a { color:var(--ink); text-decoration:none }
  .target h1 a:hover { text-decoration:underline }
  .target p { margin-top:6px }
  .modes { display:flex; flex-wrap:wrap; gap:4px }
  .modes a { padding:10px 16px; border-radius:24px; color:var(--ink); text-decoration:none; font-weight:500 }
  .modes a:hover { background:#FFE07A }
  .modes a[aria-current] { background:var(--ink); color:#fff; font-weight:700 }

  /* the line-up: you first, then everyone we found, all standing on one line */
  [hidden] { display:none !important }
  .lineup { display:flex; overflow-x:auto; padding:4px 4px 8px }
  .who { flex:1 0 158px; max-width:230px; min-width:0; padding:0; border:0; background:none; color:var(--ink); font:inherit; text-align:left; display:flex; flex-direction:column }
  .who svg { display:block; width:100%; height:216px; border-bottom:6px solid var(--ink); transition:transform .2s ease; transform-origin:50% 100% }
  .who span { display:block; margin:10px 10px 0 0; padding:8px 12px; border-radius:14px; line-height:1.3; overflow-wrap:anywhere }
  .who b { display:block }
  button.who:hover span { background:#FFE07A }
  button.who[aria-pressed=true] span { background:var(--ink); color:#fff }

  .results { display:flex; flex-direction:column; gap:36px; padding-top:40px; padding-bottom:64px }
  .verdict { display:flex; flex-wrap:wrap; align-items:flex-start; justify-content:space-between; gap:18px 40px }
  .verdict > div { flex:1 1 400px; min-width:0; max-width:70ch; display:flex; flex-direction:column; gap:8px }
  .verdict h2 { font:400 clamp(26px,3.6vw,42px)/1.12 var(--display); text-wrap:balance; margin-bottom:6px }
  .verdict .what { font-size:20px; line-height:1.4 }
  .why { color:var(--soft) }
  .open { padding:13px 26px; border-radius:26px; background:#fff; color:var(--ink); font-weight:700; text-decoration:none; white-space:nowrap }
  .open:hover { background:var(--sun) }
  .cols { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr)); gap:36px 56px }
  .cols h3 { margin-bottom:16px; font-size:20px; line-height:1.3 }
  .cols ul { margin:0; padding:0; list-style:none; display:flex; flex-direction:column; gap:16px }
  .cols li { overflow-wrap:anywhere }
  .cols li b { display:block }
  .cols q { color:var(--soft) }
  .wide { grid-column:1/-1 }
  .wide .same { display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:18px 40px }
  .clue { display:flex; align-items:center; gap:18px }
  .clue svg { flex:none; width:84px; height:84px; border-radius:18px; background:var(--sun) }
  .clue div { min-width:0 }
  .clue p { color:var(--soft) }
  details { color:var(--soft); font-size:15px }
  summary { padding:8px 0; cursor:pointer }
  details p { max-width:80ch; overflow-wrap:anywhere }

  .state { color:#fff; display:flex; flex-wrap:wrap; align-items:center; gap:24px 48px; padding:24px 0 }
  .state svg { width:260px; max-width:100%; flex:none }
  .state > div { flex:1 1 320px; max-width:56ch; display:flex; flex-direction:column; align-items:flex-start; gap:12px }
  .state h2 { font:400 clamp(24px,3.2vw,36px)/1.15 var(--display); text-wrap:balance }
  .state a { color:#fff }
  .state button { padding:12px 24px; border:0; border-radius:26px; background:var(--sun); color:var(--ink); font-weight:700 }
  .busy .right { animation:meet 1.8s ease-in-out infinite alternate }
  @keyframes meet { from { transform:translateX(60px) } to { transform:translateX(0) } }

  @media (max-width:760px) {
    .wrap { padding-left:16px; padding-right:16px }
    .bar form { flex:1 1 100%; max-width:none }
    form button { padding:0 18px }
    .who { flex-basis:176px }
    .who svg { height:190px }
  }
  @media (prefers-reduced-motion:reduce) { .busy .right { animation:none } }
</style>
</head>
<body>
<div id="app"></div>
<noscript><p style="padding:24px">RepoTwin needs JavaScript to show results.</p></noscript>
<script>
const BOOT = __BOOT__;
const app = document.getElementById("app");
const MODE_NAMES = {analogs: "Twins", approach: "Same job, other field", neighbors: "Same field, other job"};
const FIELD_NAMES = {problem: "Job", inputs: "Takes in", outputs: "Gives back", users: "Made for",
                     approach: "How it works", domain: "Field", language: "Language"};

function el(tag, attrs, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === "class") n.className = v; else if (k === "onclick") n.addEventListener("click", v); else n.setAttribute(k, v);
  }
  for (const k of kids) if (k != null) n.append(k.nodeType ? k : String(k));
  return n;
}
const gh = (name) => "https://github.com/" + name;  // names are validated server-side

// Drawings are fixed strings: no outside text ever goes through here.
function drawing(markup) {
  const t = document.createElement("template");
  t.innerHTML = markup;
  return t.content.firstElementChild;
}
const FOLDER = "M30 82a14 14 0 0 1 14-14h52l18 24h82a14 14 0 0 1 14 14v132a14 14 0 0 1-14 14H44a14 14 0 0 1-14-14z";

// Every checklist point is one thing about the twin's looks. Same point = same look,
// so 7 of 7 is an identical twin, and each difference is something you can see.
const CLUES = {
  domain:   {name: "New color",  means: "it’s about another field", crop: "20 60 200 200"},
  problem:  {name: "Mustache",   means: "it does another job", crop: "72 128 96 96"},
  inputs:   {name: "Glasses",    means: "it takes in something else", crop: "62 90 116 116"},
  outputs:  {name: "Bow tie",    means: "it gives back something else", crop: "72 168 96 96"},
  users:    {name: "Hat",        means: "it’s made for someone else", crop: "106 22 112 112"},
  approach: {name: "Boots",      means: "it works another way", crop: "66 252 108 92"},
  language: {name: "Eyebrows",   means: "it’s in another language", crop: "62 66 116 116"},
};
function person(matches, crop) {
  const differs = (key) => matches != null && !matches[key];
  const ink = `stroke="#14213D" stroke-width="6" stroke-linejoin="round" stroke-linecap="round"`;
  const body = differs("domain") ? "#FF8468" : "#4D8DFF";
  return drawing(`<svg viewBox="${crop || "20 26 200 318"}" aria-hidden="true">
    <path d="M92 252V335M148 252V335" fill="none" ${ink}/>
    ${differs("approach")
      ? `<path d="M80 296h24v42H70v-10q0-8 10-10zM136 296h24v22q10 2 10 10v10h-34z" fill="#fff" ${ink}/>`
      : `<path d="M92 338H78M148 338h14" fill="none" ${ink}/>`}
    <path d="${FOLDER}" fill="${body}" ${ink}/>
    ${differs("inputs") ? `<g fill="#fff" ${ink}><circle cx="92" cy="148" r="21"/><circle cx="148" cy="148" r="21"/><path d="M113 148h14"/></g>` : ""}
    <g fill="#14213D"><circle cx="92" cy="148" r="8"/><circle cx="148" cy="148" r="8"/></g>
    ${differs("language") ? `<path d="M72 114l34 6M168 114l-34 6" fill="none" stroke="#14213D" stroke-width="10" stroke-linecap="round"/>` : ""}
    ${differs("problem")
      ? `<path d="M120 180c-10-12-26-10-30 2-3 8-12 8-16 4 2 18 32 22 46 6 14 16 44 12 46-6-4 4-13 4-16-4-4-12-20-14-30-2z" fill="#14213D"/>`
      : `<path d="M99 186c10 14 32 14 42 0" fill="none" ${ink}/>`}
    ${differs("outputs") ? `<path d="M120 226l-30-15v30zM120 226l30-15v30z" fill="#FFCF33" ${ink}/>` : ""}
    ${differs("users") ? `<path d="M118 92h88M134 92V42h56v50z" fill="#14213D" ${ink}/><path d="M136 78h52" stroke="#fff" stroke-width="8"/>` : ""}
  </svg>`);
}

// two folders that overlap; pass alone=true for a single folder, sad=true for the error face
function folders({busy = false, alone = false, sad = false, line = "#14213D"} = {}) {
  const mouth = sad ? "M74 196c10-14 32-14 42 0" : "M74 186c10 14 32 14 42 0";
  const stroke = `stroke="${line}" stroke-width="6" stroke-linejoin="round" stroke-linecap="round"`;
  const legs = `<path d="M80 252V325H66M130 252V325H116" fill="none" ${stroke}/>`;
  const eyes = `<g fill="#14213D"><circle cx="72" cy="148" r="8"/><circle cx="118" cy="148" r="8"/></g>`;
  const smile = `<path d="${mouth}" fill="none" stroke="#14213D" stroke-width="6" stroke-linecap="round"/>`;
  const right = alone ? "" : `<g class="right"><g transform="translate(120 0)">
    <path d="M120 252V325h14M170 252V325h14" fill="none" ${stroke}/>
    <path d="${FOLDER}" fill="#FF8468" fill-opacity=".9" ${stroke}/>
    <g fill="#fff" stroke="#14213D" stroke-width="6"><circle cx="126" cy="148" r="20"/><circle cx="176" cy="148" r="20"/></g>
    <g fill="#14213D"><circle cx="128" cy="148" r="8"/><circle cx="178" cy="148" r="8"/></g>
    <path d="M130 186c10 14 32 14 42 0" fill="none" stroke="#14213D" stroke-width="6" stroke-linecap="round"/></g></g>`;
  const overlap = alone || busy ? "" : `<path d="M150 92H196a14 14 0 0 1 14 14v132a14 14 0 0 1-14 14H164a14 14 0 0 1-14-14z" fill="#4D4A6A" ${stroke}/>`;
  return drawing(`<svg class="${busy ? "busy" : ""}" viewBox="${alone ? "20 50 200 285" : "10 50 " + (busy ? 420 : 340) + " 285"}" aria-hidden="true">
    ${legs}<path d="${FOLDER}" fill="#4D8DFF" ${stroke}/>${eyes}${smile}${right}${overlap}</svg>`);
}

function searchForm() {
  return el("form", {action: "/go", method: "get"},
    el("input", {name: "repo", placeholder: "github.com/owner/repo", required: "", "aria-label": "GitHub repository",
                 autocapitalize: "off", autocomplete: "off", spellcheck: "false"}),
    el("button", {type: "submit"}, "Find twins"));
}
const brand = () => el("a", {href: "/", class: "brand"}, "RepoTwin");

function renderIndex() {
  const bad = location.search.includes("error=1");
  app.append(el("div", {class: "top home"}, el("div", {class: "wrap"},
    el("header", {class: "bar"}, brand()),
    el("main", {class: "hero"},
      el("div", {},
        el("h1", {}, "Meet your repo’s twin"),
        el("div", {class: "swap"},
          el("div", {}, "git", el("b", {class: "hub"}, "hub"), ".com/you/repo"),
          el("div", {}, "git", el("b", {class: "twin"}, "repotwin"), ".com/you/repo")),
        el("p", {class: "lead"}, "Change one word in the address, or paste a link. We read the README and find projects that do the same job."),
        searchForm(),
        bad ? el("p", {role: "alert"}, el("b", {}, "That link isn’t a GitHub repo. "), "It should look like github.com/owner/repo.") : null),
      folders()))));
}

function state(picture, title, text, extra) {
  return el("div", {class: "state"}, picture, el("div", {}, el("h2", {}, title), text ? el("p", {}, text) : null, extra));
}

const upper = (s) => s ? s[0].toUpperCase() + s.slice(1) : "";
// "owner/repo" may only break after the slash
function repoName(name) {
  const [owner, repo] = name.split("/");
  return [owner + "/", el("wbr"), repo];
}

function quotes(match) {
  const box = el("div", {class: "cols"});
  // labels come from compare.py: "They have, not found in yours" / "You have, not found in theirs"
  for (const label of new Set((match.differences || []).map((d) => d.label))) {
    const list = el("ul", {});
    for (const d of match.differences) if (d.label === label) list.append(el("li", {}, el("b", {}, upper(d.feature)), el("q", {}, d.quote)));
    box.append(el("section", {}, el("h3", {}, label), list));
  }
  return box.childElementCount ? box : null;
}

function renderMatch(m) {
  const keys = Object.keys(CLUES).filter((k) => k in m.matches);
  const fact = (k) => (m.facts || {})[k] || {};
  const different = el("ul", {}), same = el("ul", {class: "same"});
  for (const k of keys) {
    const {yours, theirs} = fact(k);
    if (m.matches[k]) same.append(el("li", {}, el("b", {}, FIELD_NAMES[k]), upper(yours || theirs) || "Same as yours"));
    else different.append(el("li", {class: "clue"}, person(m.matches, CLUES[k].crop), el("div", {},
      el("b", {}, `${CLUES[k].name}: ${CLUES[k].means}`),
      el("p", {}, `Theirs: ${theirs || "not stated"}`), el("p", {}, `Yours: ${yours || "not stated"}`))));
  }
  const n = m.total - m.score;
  const title = n === 0 ? "Identical twins" : n === 1 ? "Spot the difference" : `Spot the ${n} differences`;
  return el("div", {style: "display:flex;flex-direction:column;gap:36px"},
    el("div", {class: "verdict"},
      el("div", {}, el("h2", {}, title),
        el("p", {class: "what"}, el("b", {}, m.full_name), ". ", m.summary || m.description || ""),
        m.reason ? el("p", {class: "why"}, upper(m.reason)) : null,
        el("p", {class: "why"}, `${m.stars.toLocaleString("en")} ${m.stars === 1 ? "star" : "stars"} on GitHub`)),
      el("a", {class: "open", href: gh(m.full_name), target: "_blank", rel: "noopener"}, "Open on GitHub")),
    el("div", {class: "cols"},
      n ? el("section", {}, el("h3", {}, "What gives them away"), different) : null,
      m.score ? el("section", n ? {} : {class: "wide"}, el("h3", {}, `The same in both: ${m.score} of ${m.total}`), same) : null),
    quotes(m));
}

function renderMatches(matches, lineup, body) {
  const detail = el("div", {"aria-live": "polite"});
  const buttons = matches.map((m, i) => el("button", {type: "button", class: "who", onclick: () => show(i)},
    person(m.matches), el("span", {}, el("b", {}, ...repoName(m.full_name)), `${m.score} of ${m.total} the same`)));
  function show(i) {
    buttons.forEach((b, k) => b.setAttribute("aria-pressed", String(k === i)));
    detail.replaceChildren(renderMatch(matches[i]));
  }
  show(0);
  lineup.replaceChildren(el("div", {class: "who"}, person(null), el("span", {}, el("b", {}, "Your repo"), "Everyone is compared to this one")), ...buttons);
  body.append(detail);
}

async function renderRepo(repo, mode) {
  const about = el("p", {}), notice = el("p", {}), lineup = el("div", {class: "lineup", role: "group", "aria-label": "Found projects"});
  notice.hidden = lineup.hidden = true;
  const modes = el("nav", {class: "modes", "aria-label": "Kinds of match"});
  for (const m of BOOT.modes) modes.append(el("a", Object.assign({href: `/${repo}/${m}`}, m === mode ? {"aria-current": "page"} : {}), MODE_NAMES[m] || BOOT.labels[m]));
  const body = el("div", {style: "display:flex;flex-direction:column;gap:36px"});
  app.append(
    el("div", {class: "top"}, el("div", {class: "wrap"}, el("header", {class: "bar"}, brand(), searchForm()))),
    el("div", {class: "stage"}, el("div", {class: "wrap"},
      el("div", {class: "target"},
        el("div", {}, el("h1", {}, el("a", {href: gh(repo), target: "_blank", rel: "noopener"}, ...repoName(repo))), about), modes),
      notice, lineup)),
    el("main", {class: "wrap results"}, body));

  async function load() {
    body.replaceChildren(state(folders({busy: true, line: "#fff"}), "Looking for a twin",
      "We read your README, search GitHub and check the best candidates. The first time takes a minute or two."));
    let data;
    try {
      const r = await fetch(`/api/similar/${repo}?mode=${encodeURIComponent(mode)}`);
      data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(data.error || "The server didn’t answer properly.");
    } catch (e) {
      const text = e instanceof TypeError ? "The connection dropped. Check your internet and try again." : e.message;
      body.replaceChildren(state(folders({alone: true, sad: true, line: "#fff"}), "The search didn’t finish", text,
        el("button", {type: "button", onclick: load}, "Try again")));
      return;
    }
    const known = (s) => s && s !== "unknown";
    const job = data.card.problem || "";
    about.textContent = known(job) ? job[0].toUpperCase() + job.slice(1) + (known(data.card.domain) ? ` (${data.card.domain})` : "") : data.target.description || "";
    body.replaceChildren();
    if (data.notice) { notice.textContent = data.notice; notice.hidden = false; }
    if (data.matches.length) { lineup.hidden = false; renderMatches(data.matches, lineup, body); }
    else if (!data.notice) {
      const other = mode === "neighbors" ? "approach" : "neighbors";
      body.append(state(folders({alone: true, line: "#fff"}), "One of a kind, so far",
        `We checked ${data.judged} of ${data.candidates_found} projects and none fits here. We’d rather show nothing than a bad match.`,
        el("a", {href: `/${repo}/${other}`}, `See “${MODE_NAMES[other]}”`)));
    }
    body.append(el("details", {}, el("summary", {}, "How we searched"),
      el("p", {}, `Found ${data.candidates_found} projects and checked ${data.judged}. The score counts matching points out of 7. It comes from READMEs, not from code.`),
      el("p", {}, "Searches: " + data.queries.join(" | "))));
  }
  load();
}

if (BOOT.page) renderRepo(BOOT.page.repo, BOOT.page.mode); else renderIndex();
</script>
</body>
</html>
"""
