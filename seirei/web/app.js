"use strict";
const $ = s => document.querySelector(s);
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;", "<":"&lt;", ">":"&gt;",'"':"&quot;", "'":"&#39;"}[c]));
const paths = {
  orbit:"M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20 M12 6a6 6 0 1 0 0 12 6 6 0 0 0 0-12 M12 11v2",
  fork:"M6 8v8m2 1c0-6 10-1 10-9 M6 3a2.5 2.5 0 1 0 0 5 2.5 2.5 0 1 0 0-5M6 16a2.5 2.5 0 1 0 0 5 2.5 2.5 0 1 0 0-5M18 3a2.5 2.5 0 1 0 0 5 2.5 2.5 0 1 0 0-5",
  globe:"M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20M2 12h20M12 2q-9 10 0 20 9-10 0-20",
  seats:"M3 21v-2q0-5 6-5t6 5v2M9 3a4 4 0 1 0 0 8 4 4 0 1 0 0-8M16 4q6 3 0 7m1 4q4 0 4 5v1",
  down:"M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5",
  split:"M4 4h6v6H4zM14 14h6v6h-6zM7 10v5q0 2 2 2h5M14 7h6m-3-3 3 3-3 3",
  ticket:"M12 2 3 7v10l9 5 9-5V7zM8 10h8m-4 0v6",
  bolt:"M13 2 4 14h7l-1 8 10-13h-8z",
  grid: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  plus: "M12 5v14M5 12h14",
  history: "M3 11a9 9 0 1 1 2 7M3 4v7h7M12 7v5l3 2",
  settings: "M3 6h9m4 0h5M3 18h4m4 0h10M3 12h12m4 0h2M12 4h4v4h-4zM7 16h4v4H7zM15 10h4v4h-4z",
  folder: "M2.5 6a2 2 0 0 1 2-2H10l2 3h7.5a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-15a2 2 0 0 1-2-2zM3 10h18",
  code: "m7 7-5 5 5 5m10-10 5 5-5 5M14 4l-4 16",
  terminal: "m4 6 6 6-6 6m9 0h7",
  chevron: "m9 6 6 6-6 6",
  close: "M6 6l12 12M6 18 18 6",
  check: "m5 12 4 4L19 6",
  play: "M6 4.5a1 1 0 0 1 1.5-.8l12 7.5a1 1 0 0 1 0 1.6l-12 7.5a1 1 0 0 1-1.5-.8z",
  key: "M14 14a6 6 0 1 0-4-4l-7 7v4h4v-3h3zM16 8h.1",
  shield: "M12 3 4 6v6q0 6 8 10 8-4 8-10V6zM8.5 12l2.5 2.5 5-5",
  prompt: "M5 3h14q2 0 2 2v11q0 2-2 2H9l-6 4V5q0-2 2-2ZM8 8h8m-8 5h5",
  cube: "m12 2 9 5v10l-9 5-9-5V7zM3 7l9 5 9-5M12 12v10M8 5l9 5",
  models: "m12 3 10 5-10 5L2 8zM2 12l10 5 10-5M2 16l10 5 10-5",
  tests: "M9 4H6q-2 0-2 2v13q0 2 2 2h12q2 0 2-2V6q0-2-2-2h-3M9 2h6v4H9zM8 13l3 3 5-6",
  chart: "M4 20V10M12 20V4M20 20v-7",
  vote: "M5 13H3l-1 7h20l-1-7h-2M6 14h12M5 7l7-5 6 7-7 5z",
  arrow: "M4 12h16m-6-6 6 6-6 6",
  upload: "M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5",
  menu: "M3 6h18M3 12h18M3 18h18",
  book: "M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14",
  file: "M5 3h9l5 5v13H5zM14 3v6h5M8 13h8m-8 4h6",
  refresh: "M20 10a8 8 0 1 0-1 7M20 4v6h-6"
};
const icon = (name, size=18) => `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`;
const btn = (act, label, cls="", attrs="") => `<button type="button" data-act="${act}" class="${cls}" ${attrs}>${label}</button>`;
const statusText = {running:"进行中", voting:"投票中", ready:"待部署", deployed:"已部署", failed:"未通过",
  finished:"已表决", collected:"已收集", proposed:"已提交", stopping:"正在停止", cancelled:"已停止",
  waiting:"排队中", generating:"生成中", testing:"测试中", tested:"测试完成", error:"失败", scored:"已评分"};
const status = s => `<span class="tag ${s}">${statusText[s]}</span>`;
const demoNames = {"demo/opal":"Opal", "demo/cobalt":"Cobalt", "demo/amber":"Amber"};
const modelName = id => demoNames[id] || (id?.startsWith("demo/seat-")?"模拟模型 "+id.slice(10):id);
const brand = (id, i=0) => {
  const n = ["demo/opal","demo/cobalt","demo/amber"].indexOf(id);
  const art = [
    '<g fill="none" stroke="currentColor" stroke-width="2.5"><ellipse cx="16" cy="16" rx="6" ry="12" transform="rotate(40 16 16)"/><ellipse cx="16" cy="16" rx="6" ry="12" transform="rotate(-40 16 16)"/></g>',
    '<path fill="currentColor" d="M16 3 29 25H3z"/><path fill="white" opacity=".82" d="m16 12 5 9H11z"/>',
    '<g fill="currentColor"><rect x="12" y="3" width="8" height="26" rx="4"/><rect x="12" y="3" width="8" height="26" rx="4" transform="rotate(60 16 16)"/><rect x="12" y="3" width="8" height="26" rx="4" transform="rotate(-60 16 16)"/></g><circle fill="white" cx="16" cy="16" r="3"/>'
  ];
  return `<span class="brand b${n<0 ? i%3 : n}">${n<0 ? esc(id[0].toUpperCase()) : `<svg viewBox="0 0 32 32">${art[n]}</svg>`}</span>`;
};
let config, draft, current, focused, timer, toastTimer, page, selectedTab="diff", dockerError="检查中", catalog=[];
let council, motion, proposalDraft, decisionDraft, submitting=false;
let agent, agentUI, agentDraft, jev, jevUI;
let authority, authorityUI, commandUI, commandDraft, priorityUI, stepUI;
let explorer;
const directAgent=d=>authority?.route(d)==="direct";
const advisory=d=>authority?.route(d)==="advice";
const charterNote=()=>authorityUI?.snapshot(config.constitution.text,true)||"";
const activeState = state => ["running","voting","stopping"].includes(state);
const form = () => page==="council"?motion:draft;
const isTop = d => d.topK!==undefined;
const defaultCommandTokens = 4096;
const canLimit = d => !d.demo && !directAgent(d) && (isTop(d)||config.customOutputLimit);
function limitInput(d) {
  if (!canLimit(d)) return "";
  const required=d.commandMode||isTop(d);
  return `<input id="maxTokens" type="number" min="1" max="1000000" step="1" value="${esc(d.maxTokens)}"
    ${required?"required":'placeholder="留空使用模型默认值"'} ${d.commandMode?'aria-describedby="limitHint"':""}>`;
}
function validateLimit() {
  const field=$("#maxTokens");
  if (field&&!field.checkValidity()) {
    field.focus();
    throw Error("输出上限须为 1 至 1,000,000 之间的整数");
  }
}
const byPerformance = d => d.topKMode==="performance";
function topLabel(d) {
  const k=d.topK??d.items.length;
  const added=d.extraCount??d.estimate?.extraCount??((d.count??k)-k);
  return (byPerformance(d)?"正向 Top ":"最低价 Top ")+k+(added>0?` + 手选 ${added}`:"");
}
const recused = (d,id) => d.excludeAuthor && d.source?.model===id;
const isCouncil = d => !d.demo&&["decision","proposals"].includes(d.kind);
// A previous process can serve this newer UI while retaining the old scoring logic.
const weighted = id => council.hasWeight(id)&&(config.assignedWeights||!Object.hasOwn(council.weightReferences,id));
const admitted = (d,id) => !isCouncil(d)||weighted(id);
function checkSeats(d,ids) {
  const missing=ids.find(id=>!admitted(d,id));
  if (missing&&council.weightReferences[missing]) throw Error("当前服务保留原有权重，使用指定权重请打开新版 Parliament 服务");
  if (missing) throw Error(`${missing} 未设议会权重，请选择有 Arena 评分或指定权重的模型`);
}
const activeExtras = d => (d.extraModels||[]).filter(id=>!recused(d,id));
const automaticModels = d => new Set(d.estimate?.items.slice(0,d.topK).map(r=>r.model));
const activeModels = d => isTop(d) ? (d.estimate?.items.map(r=>r.model) || []) : (d.allModels ? d.catalog : d.models).filter(id=>!recused(d,id)&&admitted(d,id));
const requestCount = d => activeModels(d).length * (!isTop(d) && d.voting && activeModels(d).length>1 ? 2 : 1);
const compactRun = task => task.allModels || task.models.length>6;
const councilLink = () => btn("council",icon("vote",17)+"模型议会", "outline compact");
const dialog = $("#dialog");
async function api(path, data) {
  // A service started before the rename still serves this UI until its next restart.
  const header = config?.writeHeader || "X-Seiren";
  const res = await fetch("/api/"+path, data ? {method:"POST",headers:{"Content-Type":"application/json",[header]:"1"},body:JSON.stringify(data)} : {});
  const result = await res.json();
  if (!res.ok) throw new Error(result.error || "请求失败");
  return result;
}
function message(text) {
  clearTimeout(toastTimer);
  (dialog.open?dialog:document.body).append($("#notice"));
  $("#notice").textContent = text;
  $("#notice").hidden = false;
  toastTimer = setTimeout(()=>$("#notice").hidden=true, 5200);
}
function modal(label, content) {
  document.body.append($("#notice"));
  dialog.innerHTML = `<div class="line"><h2>${label}</h2>${btn("close",icon("close"),"icon",'aria-label="关闭"')}</div>${content}`;
  if (!dialog.open) dialog.showModal();
}
function navigation() {
  if (page==="explorer") return explorer.navigation();
  const recent = config.history.slice(0,6);
  $("#sidebar").innerHTML = `<div class="wordmark"><img src="/logo.svg" alt="">Parliament</div>
    <button class="project" data-act="settings" title="${esc(config.root)}">${icon("folder",19)}<span>${esc(config.project)}</span>${icon("chevron",15)}</button>
    <nav>${explorer?btn("explore",icon("orbit")+"会话总览"):""}
    ${explorer?btn("solve",icon("split")+"多步求解"):""}
    ${btn("new",icon("grid")+"新建评测",page==="new"?"active":"")}
    ${btn("council",icon("vote")+"模型议会",page==="council"||["decision","proposals"].includes(current?.task.kind)?"active":"")}
    ${btn("history",icon("history")+"任务记录",page==="history"?"active":"")}</nav>
    <div class="recents"><div class="overline">最近评测</div>
    ${recent.map(r=>btn("open",`<i class="dot ${r.state}"></i><span>${esc(r.prompt)}</span>`,current?.id===r.id?"active":"",`data-id="${r.id}"`)).join("")||'<p class="muted small">完成评测后，记录会显示在这里</p>'}</div>
    <footer>${btn("help",icon("book")+"使用指南")}${btn("settings",icon("settings")+"工作台设置")}</footer>`;
  $("#top").innerHTML = `${btn("menu",icon("menu"),"icon mobile",'aria-label="打开菜单"')}<span class="mobile mini"><img src="/logo.svg" alt="">Parliament</span><span class="crumb">工作台 ${icon("chevron",14)}</span>
    <b>${current?.task.kind==="steps"?"多步求解":current?.task.kind==="proposals"?"模型提案":current?.task.commandMode?"命令模式":current?.task.directExecution?"执行结果":current?.task.presidentMode?"总统咨询":current?.task.kind==="decision"?"表决结果":({new:"新建评测",council:"模型议会",history:"评测记录",run:"评测结果"})[page]}</b>
    <div class="grow"></div>
    ${btn("settings",`<i class="dot ${dockerError?"idle":"ready"}"></i>${!dockerError?"沙箱就绪":dockerError==="检查中"?"检查中":"沙箱未就绪"}`,"connection")}
    ${btn("settings",icon("key",16)+(config.key?"OpenRouter 已配置":"配置 API 密钥"),"outline compact")}`;
}
async function checkDocker() {
  try {await api("docker"); dockerError="";} catch(e) {dockerError=e.message;}
  navigation();
}
function initDraft(demo) {
  return demo ? structuredClone(config.demo) : {
    demo:false, prompt:"", criteria:"", models:[], files:[], editable:[], support:[], voting:true,
    checks:[{name:"单元测试",command:"python -m unittest discover -v"}]
  };
}
function changePage(next) {
  clearTimeout(timer);
  page=next;
  document.body.classList.toggle("exploring",page==="explorer");
  document.documentElement.lang=page==="explorer"?explorer.lang():"zh-CN";
  document.title=page==="explorer"&&explorer.lang()==="en"?"Parliament · Session explorer":"Parliament · 本地多模型议会";
  if (next!=="run") current=null;
  const hash=next==="run"?"#run/"+current.id:next==="council"?(motion.kind==="proposals"?"#proposals":motion.commandMode?"#command":motion.agent?"#agent":"#council"):next==="history"?"#history":"";
  const destination=next==="explorer"?explorer.hash():next==="new"&&explorer?"#code":hash;
  history.replaceState(null,"",location.pathname+destination);
  document.body.classList.remove("menu-open");
  navigation();
  window.scrollTo(0,0);
}
function heading(symbol,title,extra="") {
  return `<div class="line heading">${icon(symbol,20)}<h2>${title}</h2>${extra}</div>`;
}
function usd(value) {
  const n=Number(value);
  if (n===0) return "$0.00";
  if (n<1e-10) return "< $0.0000000001";
  return "$"+n.toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:10});
}
function priceSummary(q) {
  const k=q.topK??q.items.length;
  return `<div class="price-summary">
    <div class="line"><b>${topLabel(q)} · ${q.commandMode?"每席提案":q.directExecution?"每席首步":q.jev==="native"?"各席一次发言参考":q.jev?"首轮表决":""}预估 USD</b><div class="grow"></div><strong>${esc(usd(q.total))}</strong></div>
    ${q.commandMode?"<p>仅估算每席独立提案一次。冲突核对、逐案讨论与投票、排序、执行和终选另计。</p>":""}
    ${q.directExecution?"<p class='small'>按 Agent 每步输出上限估价。后续步骤、终选、排名与辩论另计。</p>":""}
    ${q.jev==="native"?`<p>原生 Jev 首轮判断另计 · ${q.nativeEstimate!=null?esc(usd(q.nativeEstimate))+" USD":"目录暂无报价"}</p>`:""}
    ${q.jev?'<p class="small">仅以相同长度的首轮材料估算。自定义目标、追加发言、辩论复投和 Agent 执行与终选另计。</p>':""}
    ${q.extraCount?`<p class="small">共 ${q.items.length} 个模型，含手选追加费用 ${esc(usd(q.extraTotal))}。</p>`:""}
    <p class="small">每个模型预计输入 ${q.inputTokens.toLocaleString()} 个 token，按输出 ${q.maxTokens.toLocaleString()} 个 token 估算。</p>
    <div class="price-split">${["input","output","request"].map((key,i)=>`<span>${["输入","输出","固定费"][i]} ${esc(usd(q[key]))}</span>`).join("")}</div>
    <ol class="prices">${q.items.map((r,i)=>{
      const score=r.scoreReference?`指定分 ${esc(r.arenaScore)} · 参照 ${esc(r.scoreReference)}`:
        r.arenaScore!=null?`Arena ${esc(r.arenaScore)}`:byPerformance(q)?"未上榜":"";
      const tags=[i>=k?"手选追加":"",score].filter(Boolean);
      return `<li><span>${i+1}. ${esc(r.model)}${tags.length?`<small>${tags.join(" · ")}</small>`:""}</span><b>${esc(usd(r.total))}</b></li>`;
    }).join("")}</ol>
    <p class="small">从 ${q.eligible} 个符合条件的${byPerformance(q)?"上榜":""}模型中自动选出 ${k} 个。${q.expiresAt?`请在 ${new Date(q.expiresAt).toLocaleTimeString("zh-CN",{hour12:false})} 前确认，过期后需重新估价。`:""}实际费用随分词、输出长度、路由和额外推理计费变化。</p>
    </div>`;
}
function extraPanel(d) {
  if (!config.topExtras) {
    const entry=d.agent?"agent":d.kind==="proposals"?"proposals":d.kind==="decision"?"council":"code";
    return `<a class="small" href="http://127.0.0.1:8771/#${entry}/${byPerformance(d)?"performance":"price"}" target="_blank" rel="noopener">在 8771 工作台追加模型 ↗</a>`;
  }
  const extras=d.extraModels||[], automatic=automaticModels(d);
  return `<div class="extra-panel">
    <div class="line">${btn("extras",icon("plus",15)+"追加模型","link")}
      ${extras.length?`<div class="grow"></div>${btn("clearExtras","清空手选","link")}`:""}</div>
    <p class="small">手选模型不占 K 的名额。与前 K 名重复时只计一次。</p>
    ${extras.length?`<div class="chips">${extras.map(id=>btn("removeExtra",
      `<span>${esc(id)}</span>${recused(d,id)?"<small>已回避</small>":automatic.has(id)?"<small>已在前 K 名</small>":""}${icon("close",13)}`,
      "chip",`data-id="${esc(id)}" aria-label="移除手选模型 ${esc(id)}"`)).join("")}</div>`:""}
    </div>`;
}
function pricePanel(d) {
  return `<div class="pricing">
    ${byPerformance(d)?`<p class="ranking-note"><b>议会评分从高到低</b><br>Arena 榜单 ${council.ratedCount} 个模型${config.assignedWeights?`，另有 ${Object.keys(council.weightReferences).length} 个指定权重模型`:""}。自动选取有评分且可估价的模型，同分优先低价。${config.topExtras&&!isCouncil(d)?"可手选未上榜的模型。":""}</p>`:""}
    <div class="price-controls">
      <label>模型数 K<input id="topK" type="number" min="1" step="1" value="${esc(d.topK)}"></label>
      ${directAgent(d)||d.commandMode?`<div class="limit-link"><small>${d.commandMode?"提案与讨论":"Agent 每步"}上限</small>
        ${btn("editLimit",`<span id="priceLimit">${esc(d.commandMode?d.maxTokens:d.agent.maxTokens)}</span> token · 修改`,"link")}</div>`:
        `<label>每个模型输出上限（token）${limitInput(d)}</label>`}
    </div>
    <label class="paid-only"><input type="checkbox" id="paidOnly" ${d.paidOnly?"checked":""}>仅付费模型</label>
    ${extraPanel(d)}
    <p class="small">${byPerformance(d)?"":"按本轮预估总价从低到高选择。"}${d.commandMode?"估算各席本次提案。冲突核对与逐案审议另计。":directAgent(d)?"仅估算每席执行首步，其余步骤及终选另计。":d.jev?"只估算各席一次模型调用，多轮发言、执行和复投另计。":d.agent?"估价仅含授权表决，执行与终选另计。":"每个模型只取一份结果。"}估价无需密钥，确认运行时需要密钥。</p>
    ${btn("estimate",d.estimate?"重新估价":"预估价格并选择模型","outline compact price-button")}
    <div id="priceResult" aria-live="polite">${d.estimate?priceSummary(d.estimate):""}</div>
  </div>`;
}
function resetEstimate(d, notice="设置已变更，请重新估价。") {
  if (!d.estimate && !d.pending) return;
  delete d.estimate;
  delete d.pending;
  if (form()!==d || !$("#priceResult")) return;
  $("#priceResult").textContent=notice;
  $("#modelCount").textContent="已选 0";
  if (d.kind==="proposals"&&activeExtras(d).length) $("#sponsors").value="";
  if ($(".extra-panel")) $(".extra-panel").outerHTML=extraPanel(d);
  $(".party-preview .party-chips")?.remove();
  if (page==="council"&&$(".weights-note")) $(".weights-note").outerHTML=weightsNote([]);
  $('[data-act="estimate"]').disabled=false;
  $('[data-act="estimate"]').textContent="重新估价";
  $('[data-act="start"]').disabled=true;
  $(".launch small").textContent="估价后确认本轮名单";
}
function clearTop(d) {
  for (const key of ["topK","topKMode","paidOnly","extraModels","estimate","pending"]) delete d[key];
}
function selectTop(d,mode) {
  d.allModels=false;
  d.catalog=[];
  delete d.pending;
  delete d.estimate;
  d.topKMode=mode;
  if (!isTop(d)) Object.assign(d,{
    topK:d.kind==="proposals"?limitFor("default"):3,
    maxTokens:d.maxTokens??(d.commandMode?defaultCommandTokens:d.kind==="decision"?512:d.kind==="proposals"?1024:2048),paidOnly:false
  });
}
async function estimateCost(d) {
  const token=Symbol();
  d.pending=token;
  delete d.estimate;
  redraw();
  $('[data-act="estimate"]').disabled=true;
  $("#priceResult").textContent="正在核算输入和模型单价…";
  try {
    const result=await api("estimate",payload(d));
    if (d.pending===token) {
      if ((result.topKMode??"price")!==(d.topKMode??"price")) throw Error("服务不支持所选排序，请在新版工作台重新估价");
      const included=new Set(result.items.map(row=>row.model));
      checkSeats(d,[...included]);
      if (activeExtras(d).some(id=>!included.has(id))) throw Error("估价缺少手选模型，请检查名单并重新估价");
      d.estimate=result;
      result.expiresAt=Date.now()+result.validSeconds*1000;
      setTimeout(()=>{
        if (d.estimate===result) resetEstimate(d,"价格目录已过期，请重新估价。");
      },result.validSeconds*1000);
    }
  } catch(e) {
    if (d.pending===token) message(e.message);
  } finally {
    if (d.pending===token) {
      delete d.pending;
      if (["new","council"].includes(page)&&form()===d) redraw();
    }
  }
}
function modelPanel(d) {
  const models=activeModels(d), items=d.demo?config.demo.models:models;
  const label=d.agent?"议会成员 · 执行与表决":d.kind==="proposals"?"提案模型":d.kind==="decision"?"表决模型":"参评模型";
  if (d.demo && d.statement) return `<article>${heading("models","模拟议会")}<p>由 ${models.length} 个模拟议席表决，票数和理由均为示例。不会调用 OpenRouter。</p></article>`;
  return `<article>${heading("models",label,`<span class="label" id="modelCount">已选 ${models.length}</span>`)}
    ${isCouncil(d)?`<p class="small">仅限有议会权重的模型入席。${config.assignedWeights?"GPT-6.3 Astra 按 Fable 系列最高分计权。":"当前服务仅支持 Arena 榜单内的模型，指定权重需使用新版服务。"}${config.weightedOnly?"":'旧版服务请用手选或正向 Top K。<a href="http://127.0.0.1:8771/#council" target="_blank" rel="noopener">打开新版议会 ↗</a>'}</p>`:""}
    ${d.statement?`<label class="paid-only recuse"><input type="checkbox" id="excludeAuthor" ${d.excludeAuthor?"checked":""}>发言模型回避</label>`:""}
    ${d.demo?"":`<label class="all-toggle"><input type="checkbox" id="allModels" ${d.allModels?"checked":""}>
      <span>全量模式 · ${isCouncil(d)?"全部有权重模型":"使用所有模型"}</span></label>
      <label class="all-toggle"><input type="checkbox" id="cheapModels" ${isTop(d)&&!byPerformance(d)?"checked":""}>
      <span>最低价 Top K · ${d.commandMode?"按提案估价":directAgent(d)?"按执行首步估价":advisory(d)?"按咨询估价":d.agent?"按授权表决估价":"单轮测试"}</span></label>
      <label class="all-toggle"><input type="checkbox" id="performanceModels" ${isTop(d)&&byPerformance(d)?"checked":""}>
      <span>正向 Top K · 性能优先</span>${config.performanceTopK?"":'<small class="label">8769</small>'}</label>`}
    ${!isTop(d)&&!d.commandMode&&canLimit(d)?`<label class="optional-limit">每个模型输出上限（token）${limitInput(d)}</label>`:""}
    ${isTop(d)?pricePanel(d):d.allModels?`<div class="all-summary">${!models.length?"正在读取完整目录…":`<b>${models.length} 个模型</b>${btn("roster","查看名单","link")}`}</div>
    <p class="small muted">${isCouncil(d)&&d.catalog.length?`已排除 ${d.catalog.filter(id=>!weighted(id)).length} 个无权重模型。`:""}包含收费模型。最多同时执行 3 个。取消勾选可恢复手选名单。</p>`:
    `<div class="models">${items.map((model,i)=>`<button type="button" class="model ${models.includes(model)?"selected":""}" data-act="model" data-id="${esc(model)}" aria-pressed="${models.includes(model)}">
      ${brand(model,i)}<span><strong>${esc(modelName(model))}</strong><small>${d.demo?"离线示例":esc(model.split("/")[0])}</small></span>
      <i>${models.includes(model)?icon(d.demo?"check":"close",14):""}</i></button>`).join("")}</div>
      ${d.demo?'<p class="small muted">示例使用固定代码与模拟票。</p>':btn("models",icon("plus",16)+"添加模型","empty")}`}
    </article>`;
}
function legacyNotice(performance=false) {
  const hash=page==="council"?(motion.kind==="proposals"?"#proposals":"#council"):"#code";
  modal("使用新版工作台",`<p>正向 Top K 按 Arena 性能评分选取模型。当前端口保留原会话和密钥。新版预估价格无需密钥，运行前需单独配置。</p>
    <p><a href="http://127.0.0.1:8771/${hash}${performance?"/performance":""}" target="_blank" rel="noopener">打开 8771 工作台 ↗</a></p>
    <pre>python -m parliament --port 8771</pre>`);
}
async function toggleAll(checked) {
  if (!config.council) {$("#allModels").checked=false;legacyNotice();return;}
  const d=form();
  if (checked&&isCouncil(d)&&!config.weightedOnly) {
    $("#allModels").checked=false;
    message("当前服务无法核对加权全量名单，请在 8771 工作台使用全量模式");
    return;
  }
  clearTop(d);
  d.allModels=checked;
  d.catalog=[];
  if (!checked) {redraw();return;}
  redraw();
  const ticket=d.catalog;
  try {
    const result=await api("models");
    if (ticket!==d.catalog) return;
    if (!result.models?.length) throw Error("目录为空，请重新勾选");
    catalog=result.models;
    d.catalog=[...catalog];
    if (!activeModels(d).length) throw Error("当前目录没有符合条件的有权重模型");
  } catch(e) {
    if(ticket===d.catalog) {d.allModels=false;message(e.message);}
  } finally {
    if (["council","new"].includes(page)&&form()===d) redraw();
  }
}
function payload(d) {
  const {catalog:ignored,estimate,pending,statement,revision,extraModels,...body}=d;
  body.models=activeModels(d);
  if (config.constitution) body.constitutionRevision=config.constitution.revision;
  if (!canLimit(d)||d.maxTokens==="") delete body.maxTokens;
  if (directAgent(d)&&isTop(d)) body.maxTokens=d.agent.maxTokens;
  if (d.jev) body.jev=jev.selection(d.jev,body.models);
  if (isTop(d)) {
    body.voting=false;
    if (extraModels?.length) body.extraModels=activeExtras(d);
    body.quoteId=estimate?.quoteId;
  }
  if (d.allModels) body.confirmedCount=body.models.length;
  return body;
}
function editor() {
  changePage("new");
  const {demo,checks,voting} = draft;
  const models=activeModels(draft);
  const locked=demo?"readonly":"";
  const selected = draft.files;
  const voteOn=!isTop(draft) && voting && models.length>1;
  $("#app").innerHTML = `<div class="titlebar">
    <div><h1>新建评测</h1><p>让多个模型完成同一任务，在独立沙箱中比较代码表现。</p></div>
    <div class="line tools">${councilLink()}${config.demo?`<div class="switcher">${btn("demo","离线示例",demo?"on":"")}${btn("live","OpenRouter",demo?"":"on")}</div>`:""}</div>
    </div>
    ${charterNote()}
    <div class="columns"><section>
      <article>
        ${heading("prompt","任务描述",demo?'<span class="label">示例任务</span>':"")}
        <textarea id="prompt" aria-label="任务描述" maxlength="8000" rows="4" ${locked} placeholder="描述你希望模型对项目做出的改动…">${esc(draft.prompt)}</textarea>
        <div class="line filehead"><b>项目文件</b><small>${selected.length+draft.support.length} 个已选</small><div class="grow"></div>${!demo?btn("files",icon("plus",15)+"选择文件","link"):""}</div>
        <div class="chips">${selected.map(f=>`<span class="chip">${icon("file",15)}${esc(f)}<small>${draft.editable.includes(f)?"可修改":"只读"}</small></span>`).join("") || btn("files",icon("folder")+"选择已有文件","empty")}</div>
        ${!demo&&config.autoCreate?'<p class="small">模型会按任务自动安排新文件和子目录。只需新建时可跳过文件选择。</p>':""}
        ${draft.support.length?btn("files",icon("cube",15)+draft.support.length+" 个文件仅用于沙箱","hint"):""}
      </article>
      <article>
        ${heading("tests","完成标准",!demo?btn("preset","使用预设","link"):"")}
        <textarea id="criteria" aria-label="完成标准" maxlength="4000" rows="3" ${locked} placeholder="写下评判要求，例如兼容已有接口、保留边界行为…">${esc(draft.criteria)}</textarea>
        <div class="line filehead"><b>沙箱测试</b><small>每项等权</small><div class="grow"></div>${!demo?btn("addTest",icon("plus",15)+"添加测试","link"):""}</div>
        <div class="testlist">${checks.map((c,i)=>demo?`<div class="case"><span>${icon("terminal",15)}${esc(c.name)}</span><code title="${esc(c.command)}">${esc(c.command)}</code></div>`:
          `<div class="editcase"><input aria-label="测试名称 ${i+1}" maxlength="60" data-index="${i}" data-check="name" placeholder="名称" value="${esc(c.name)}"><input aria-label="测试命令 ${i+1}" maxlength="1000" data-index="${i}" data-check="command" spellcheck="false" placeholder="容器内 shell 命令" value="${esc(c.command)}">${btn("removeTest",icon("close",15),"icon",`aria-label="移除测试" data-index="${i}"`)}</div>`).join("")}</div>
        <div class="line hint">${icon("cube",15)} ${esc(config.image)} · 断网运行 · 每项限时 ${config.timeout} 秒</div>
      </article>
    </section>
    <section>
      ${modelPanel(draft)}
      <article>${heading("chart","评分方式")}
        <div class="line"><b>匿名投票</b><div class="grow"></div>${btn("vote","",`toggle ${voteOn?"on":""}`,`role="switch" aria-checked="${voteOn}" aria-label="匿名投票" ${isTop(draft)||models.length<2?"disabled":""}`)}</div>
        <div class="bar ${voteOn?"":"full"}"></div>
        <div class="line legend"><span><i></i>测试 ${voteOn?"80":"100"}%</span><span><i></i>投票 ${voteOn?"20":"0"}%</span></div>
        <p class="small muted">${isTop(draft)?"单轮测试按通过率评分，不再请求模型互评。":voteOn?(draft.allModels?"每个评审轮流分配最多 6 个匿名方案，全部候选均参与排名。":"按测试通过率和得票率加权，最高分仅作推荐。"):"仅根据测试通过率评分，最高分仅作推荐。"}</p>
      </article>
      <div class="launch">${btn("start",icon("play",18)+"开始评测","primary wide",(draft.allModels||isTop(draft))&&!models.length?"disabled":"")}
      <small>${demo?"离线运行，不产生 API 费用":models.length?`最多 ${requestCount(draft)} 次模型请求 · 部署前需确认`:isTop(draft)?"估价后确认本轮名单":draft.allModels?"正在加载模型…":"请选择 1 至 6 个模型"}</small></div>
    </section></div>`;
}

function meeting(propose=false,mode) {
  if (propose && !config.proposals) {
    modal("模型提案",`<p>新建提案请使用 8767 工作台。当前端口的密钥和记录将继续保留。</p>
      <p><a href="http://127.0.0.1:8767/#proposals" target="_blank" rel="noopener">打开模型提案 ↗</a></p>`);
    return;
  }
  const init=kind=>({kind,demo:false,prompt:kind==="decision"?config.constitution?.text||"":"",criteria:"",models:[]});
  motion=propose?(proposalDraft ||= init("proposals")):(decisionDraft ||= init("decision"));
  if (mode) selectTop(motion,mode);
  motionEditor();
}
function agentMeeting(mode,command=false) {
  if (!config.councilAgent) {
    modal("文件夹 Agent",`<p>当前服务保留原会话。新版由全体议员独立执行，测试后再表决采纳方案。</p>
      <p><a href="http://127.0.0.1:8771/#agent" target="_blank" rel="noopener">打开 8771 文件夹 Agent ↗</a></p>`);
    return;
  }
  const init=()=>({kind:"decision",demo:false,prompt:"",criteria:"",models:[],agent:agent.blank(config.folderAccess)});
  motion=command?(commandDraft||={...init(),commandMode:true,maxTokens:defaultCommandTokens}):(agentDraft||=init());
  if (mode) selectTop(motion,mode);
  motionEditor();
}
const returnLabel = source => source?.type==="proposal"?"返回提案":source?.type==="speech"?"返回原议会":"返回原评测";

function acceptConstitution(value) {
  config.constitution=value;
  for (const d of new Set([draft,otherDraft,proposalDraft,decisionDraft,agentDraft,commandDraft,motion])) {
    if (d) { delete d.estimate; delete d.pending; }
  }
  decisionDraft=null;
}

async function saveConstitution(clear=false) {
  const text=clear?"":motion.prompt.trim();
  if (!clear&&!text) throw Error("请填写需要长期遵守的需求");
  const value=await api("constitution",{text,clear,confirm:true,revision:config.constitution.revision});
  dialog.close();
  acceptConstitution(value);
  meeting();
  message(clear?"常驻宪法已清空":"已保存，后续任务将遵守本项目的宪法");
}

async function respondToAdvice(id,choice) {
  if (current?.id!==id) throw Error("请重新查看咨询结果");
  const updated=await api("advice",{id,choice,confirm:true});
  dialog.close();
  if (choice==="adopt") acceptConstitution(await api("constitution"));
  config.history=await api("runs");
  if (current?.id===id) follow(updated);
}
function statementCard(task) {
  const s=task.statement;
  return `<div class="statement">
    <div class="line tools"><span class="label">${task.source.type==="proposal"?"提案原文":esc(s.title)}</span><b>${esc(modelName(task.source.model))}</b></div>
    ${task.source.type==="proposal"?`<small>倡议者 · ${council.performance(task.source.model).label}</small><h3>${esc(s.title)}</h3>`:""}
    <p class="verbatim">${esc(s.content)}</p>
    <details><summary>原主题与背景</summary><p class="verbatim">${esc(s.topic)}</p>${s.background?`<p class="verbatim">${esc(s.background)}</p>`:""}</details>
    </div>`;
}
const agendaLimits=new Map();
function limitFor(id) {
  let value=agendaLimits.get(id);
  try {value ??= Number(localStorage.getItem("seirei.seats."+id));} catch {}
  return Number.isInteger(value)&&value>0?value:3;
}
function saveLimit(id,value) {
  agendaLimits.set(id,value);
  try {localStorage.setItem("seirei.seats."+id,String(value));} catch {}
}
function limitControl(id,task,max) {
  const fixed=isTop(task)&&(id!=="default"||activeExtras(task).length>0);
  const count=fixed?(id==="default"?activeModels(task).length||"":task.models.length):
    task.topK??Math.min(limitFor(id),max||Infinity);
  return `<label class="sponsor-limit">可倡议人数<input aria-label="可倡议人数" id="sponsors" type="number" min="1" ${max&&!fixed?`max="${max}"`:""} step="1" value="${esc(count)}" ${fixed?'readonly placeholder="待估价"':"required"}></label>`;
}
const proposalList=run=>council.proposalAgenda(run,limitFor(run.id));
function weightsNote(rows) {
  const n=rows.filter(r=>council.performance(r.model).score!=null).length;
  const demo=rows[0]?.model.startsWith("demo/");
  return `<details class="weights-note"><summary>${demo?"演示使用模拟分":rows.length?`议会权重 · 匹配 ${n} / ${rows.length} 个模型`:"议会权重"} · 查看权重规则</summary>
    ${!demo&&config.assignedWeights?Object.keys(council.weightReferences).map(id=>`<p>${esc(id)} · ${esc(council.performance(id).label)}。该分数由议会指定，原始榜单保持不变。</p>`).join(""):""}
    <p>按倡议者权重从高到低安排提案。同权保留原名单顺序。全院和各派内部分别按议员权重计票。全院同意权重与支持派系数都过半才通过，弃权和失败不计入。</p>
    <p>权重 = 2 的（分数 − 1300）/ 250 次方，范围为 0.50 到 2.00，保留两位小数。未匹配的模型不能入席。${!config.weightedOnly&&n<rows.length?"旧议会保留当时的票权。":""}</p>
    <p>${demo?"演示分仅用于展示，实际模型使用公开分数。":""}<a href="https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset" target="_blank" rel="noopener">LMArena 文本榜</a> · 2026-11-22 评分 · <a href="https://github.com/KaidevLabs/llm-pareto" target="_blank" rel="noopener">模型映射</a>仅取精确匹配，分数保留一位小数 · <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener">CC BY 4.0</a>。文本偏好分仅作参考。</p></details>`;
}
// Grouping is done before voting. A ballot always uses a frozen copy of the roster.
const localMemory=new Map();
function stored(key,fallback) {
  try {return JSON.parse(localStorage.getItem("seirei."+key))??localMemory.get(key)??fallback;}
  catch {return localMemory.get(key)??fallback;}
}
function persist(key,value) {
  localMemory.set(key,value);
  try {localStorage.setItem("seirei."+key,JSON.stringify(value));}
  catch {message("浏览器存储不可用，本次设置仅在当前页面有效。");}
}
const partyNames=()=>stored("parties.v1",{});
const memberships=models=>council.affiliations(models,partyNames());
function voteRecord(run) {
  const key="session."+run.id;
  let record=stored(key,null);
  if (run.execution) return {...record,groups:run.task.agentGroups,ruling:run.execution.ruling};
  if (run.jev) return {...record,groups:run.task.agentGroups};
  if (!record?.groups) {
    // Older ballots have no pre-vote settings. Never use later assignments for them.
    record={groups:council.affiliations(run.task.models),historical:true};
    persist(key,record);
  }
  return record;
}
function partyChips(models,groups=memberships(models)) {
  return Object.entries(council.parties).map(([key,name])=>{
    const count=models.filter(m=>groups[m]===key).length;
    return count?`<span>${name} <b>${count}</b></span>`:"";
  }).join("");
}
function partyPreview(models) {
  const groups=memberships(models);
  return `<div class="party-preview"><div class="line tools"><b>双多数表决</b><div class="grow"></div>${btn("parties",motion.demo?"查看模拟派系":"派系设置","link")}</div>
    ${models.length?`<div class="party-chips">${partyChips(models,groups)}
      ${new Set(Object.values(groups)).size===1?"<small>仅有一派，两项多数结果将相同。</small>":""}</div>`:""}
    <p>全院加权票和派系票都过半才通过。${motion.commandMode?config.priorityRanking?"按倡议者权重审完全部提案，再由全院对通过的提案加权排序。":"按倡议者权重从高到低审议，未通过则继续下一案。":"冲突或平票时由你裁决或修订复议。"}</p></div>`;
}
let judgeRoster=[],judgeQuote=null,judging=false;
function renderRoster() {
  const q=$("#groupSearch").value.toLowerCase().trim(), assigned=partyNames();
  $("#partyMembers").innerHTML=judgeRoster.filter(m=>m.toLowerCase().includes(q)).map(m=>{
    const name=council.parties[council.partyFor(m,assigned)];
    return `<div><span>${esc(modelName(m))}</span><small>${name} · ${m.startsWith("demo/")?"示例":Object.hasOwn(assigned,m)?"已保存":"本地"}</small></div>`;
  }).join("")||"<p>没有匹配的模型</p>";
}
async function partySettings() {
  const picked=page==="run"?current.task.models:page==="council"?activeModels(motion):[];
  const simulated=page==="run"?current.task.demo:motion.demo;
  judgeQuote=null;
  modal("派系设置",`<p>${simulated?"离线示例使用固定派系和模拟票，不调用判别模型。":"本地分类器按公开简介和模型名称分组。分组在本浏览器当前端口沿用，已投票的记录保持原样。"}</p>
    <div id="rosterBody">正在读取模型目录…</div>`);
  const body=$("#rosterBody");
  if (!simulated&&config.classify&&!catalog.length) {
    try {catalog=(await api("models")).models;}
    catch { /* The built-in roster remains available offline. */ }
  }
  if (!dialog.open||!body.isConnected) return;
  const directory=catalog.length?catalog:council.profileIds;
  judgeRoster=simulated?[...picked]:(picked.length?picked:directory).filter(weighted);
  const judges=directory.filter(m=>!m.endsWith(":batch"));
  body.innerHTML=`<div class="line tools"><b>${picked.length?"本次所选":catalog.length?"模型目录":"内置名单"} · ${judgeRoster.length} 个模型</b></div>
    <div class="party-chips">${partyChips(judgeRoster)}</div>
    <input id="groupSearch" type="search" aria-label="搜索派系成员" placeholder="查找模型所属派系">
    <div id="partyMembers"></div>`;
  if (simulated) {renderRoster();return;}
  body.insertAdjacentHTML("beforeend",`${config.classify?`<h3>OpenRouter 判别模型</h3>
      <input aria-label="判别模型" id="judgeModel" list="judges" placeholder="填写或选择模型 ID" value="${esc(stored("judge",""))}" autocomplete="off">
      <datalist id="judges">${judges.map(m=>`<option value="${esc(m)}"></option>`).join("")}</datalist>
      <p>只发送目标模型的公开资料。每批最多 24 个，估价不需要密钥。搜索仅过滤列表，判别范围以所选名单为准。</p>
      <label class="paid-only"><input type="checkbox" id="newOnly" checked>只判别未保存分组的成员，跳过已导入的名单</label>
      <div class="actions">${btn("judgePrice","预估判别费用","outline compact",judging?"disabled":"")}</div>
      <div id="judgeDetails" aria-live="polite">${judging?"判别中…":""}</div>`:
      '<p>当前服务沿用本地分组，可从 <a href="http://127.0.0.1:8768/#council" target="_blank" rel="noopener">8768 工作台</a> 判别并导入名单。不同端口不共享密钥。</p>'}
    <details><summary>跨端口复制派系名单</summary>
      <p>仅含模型 ID 和派系。复制或粘贴下方名单，导入只影响之后的表决。</p>
      <textarea id="rosterCopy" rows="4" aria-label="派系名单">${esc(JSON.stringify(memberships(judgeRoster)))}</textarea>
      <div class="actions">${btn("importParties","导入名单","outline compact")}</div></details>`);
  renderRoster();
}
function saveRoster(assignments) {
  const pairs=Object.entries(assignments||{});
  if (!pairs.length||pairs.length>1000||pairs.some(([id,group])=>!/^~?[\w.-]+\/[\w./:+~-]+$/.test(id)||
    id.length>150||id.startsWith("demo/")||typeof group!=="string"||!Object.hasOwn(council.parties,group))) {
    throw Error("名单格式或派系无效，原分组未修改");
  }
  persist("parties.v1",{...partyNames(),...assignments});
  if ($("#rosterBody")) dialog.close();
  if (page==="council") redraw();
  if (page==="run"&&current.task.kind==="proposals") showProposals();
  message(`已保存 ${pairs.length} 个模型的分组，下次表决时生效`);
}
async function estimateJudge() {
  const judge=$("#judgeModel").value.trim(), assigned=partyNames(), onlyNew=$("#newOnly").checked;
  if (!judge) throw Error("请指定一个判别模型");
  const models=judgeRoster.filter(m=>!onlyNew||!Object.hasOwn(assigned,m));
  if (!models.length) throw Error("名单中的模型均已保存分组，可取消勾选后重新判别");
  const box=$("#judgeDetails");
  const data={judge,models};
  judgeQuote=data;
  box.textContent="正在读取公开价格…";
  try {
    const q=await api("classify",data);
    if (judgeQuote!==data||!box.isConnected) return;
    judgeQuote={...data,quote:q.quote};
    persist("judge",judge);
    box.innerHTML=`<p>由 <b>${esc(judge)}</b> 判别 ${q.count} 个模型。计划 ${q.batches} 次请求，每次最多 ${q.maxTokens} 个输出 token。预估 <b>${esc(usd(q.total))} USD</b>，实际费用视用量和路由而定。限流时每批最多追加两次重试。</p>
      ${btn("judgeRun",config.key?"确认调用并保存分组":"配置 API 密钥","primary compact")}`;
  } catch(e) {if (judgeQuote===data) box.textContent=e.message;}
}
async function runJudge() {
  if (!config.key) {settings();return;}
  if (judging||!judgeQuote?.quote) return;
  const request=judgeQuote;
  judging=true;
  judgeQuote=null;
  $("#judgeDetails").textContent="正在判别，完成后会保存分组。关闭窗口不会停止已发送的请求。";
  $('[data-act="judgePrice"]').disabled=true;
  try {
    const result=await api("classify",{...request,confirm:true});
    saveRoster(result.assignments);
  } catch(e) {
    if ($("#judgeDetails")) $("#judgeDetails").textContent=e.message;
    else message(e.message);
  } finally {
    judging=false;
    if ($('[data-act="judgePrice"]')) $('[data-act="judgePrice"]').disabled=false;
  }
}
function motionEditor() {
  if (!config.council) {legacyNotice();return;}
  if (!motion) return meeting();
  changePage("council");
  const {source,statement,commandMode:command}=motion, propose=motion.kind==="proposals";
  const charter=authority?.route(motion)==="constitution", direct=directAgent(motion), advice=advisory(motion);
  if (config.jev&&!propose) motion.jev??={...config.jev,goals:{}};
  const models=activeModels(motion);
  const sample=motion.agent?btn("agentSample",icon("folder",16)+(command?"命令示例":"Agent 示例"),"outline compact"):
    propose?btn("sampleProposals",icon("models",16)+"提案示例","outline compact"):btn("sample",icon("vote",16)+"90 席示例","outline compact");
  const subject=command?"本次命令":propose?"提案主题":authority?"用户需求":"表决议题";
  let content;
  if (statement) {
    content=`${heading("vote","内容表决",btn("backSource",returnLabel(source),"link"))}
      ${statementCard(motion)}
    <p class="small">表决模型会收到原主题、背景和所选原文。工作台不会附上发言模型的名称。表决不会改动代码或原任务结果。</p>
      ${motion.demo?"":`<h3>表决要求 <small>选填</small></h3><textarea id="background" aria-label="表决要求" maxlength="4000" rows="3" placeholder="例如，重点评估实施成本和可验证性。">${esc(motion.criteria)}</textarea>`}`;
  } else if (source) {
    content=`${heading("vote","代码采纳表决",btn("backSource","返回原评测","link"))}
      <b>是否采用 ${esc(modelName(source.model))} 的代码方案？</b>
      <p class="muted">${esc(motion.prompt)}</p>
      <p>将向评审模型提供任务、完成标准、代码差异和测试通过情况。表决不会修改评分或部署代码。</p>
      ${motion.revision&&authority&&!motion.demo?`<h3>复议补充要求</h3><textarea id="background" aria-label="复议补充要求" maxlength="4000" rows="4">${esc(motion.criteria)}</textarea>`:""}`;
  } else {
    content=`${heading(propose?"prompt":"vote",command?"下达本次命令":propose?"征集提案":direct?"Agent 任务需求":advice?"提交议会咨询的需求":motion.agent?"待表决的 Agent 任务":"独立议题")}
      <textarea id="question" aria-label="${subject}" maxlength="8000" rows="4" placeholder="${propose?"想让模型解决什么问题？例如，怎样降低代码发布的风险？":motion.agent?"描述任务与预期结果，例如，修复标题转换逻辑，保留中文并合并连续分隔符。":"填写拟采用的完整需求，议员意见仅供参考。"}">${esc(motion.prompt)}</textarea>
      ${command?commandUI.limitPanel(limitInput(motion)):""}
      ${advice&&!motion.agent?"<p class='small'>咨询不会自动修改宪法。只有你选择采用后，上面的需求才会替换现行全文。背景仅用于咨询。</p>":""}
      <h3>${propose?"背景与提案要求":"背景与判断依据"} <small>选填</small></h3>
      <textarea id="background" aria-label="${propose?"提案要求":"议题背景"}" maxlength="4000" rows="4" placeholder="说明目标、约束和需要权衡的因素…">${esc(motion.criteria)}</textarea>
      ${propose?`<div class="agenda-options">${limitControl("default",motion)}<p>${isTop(motion)?
        (activeExtras(motion).length?"估价后按 Top K 和手选模型的去重名单确定人数，每个模型一个名额。":"与模型数 K 同步。每个模型一个名额，成功提交的提案均可表决。"):
        "成功提交的提案按权重排序，前 N 人可发起表决。生成数量由提案模型名单决定。"}</p></div>`:""}
      ${weightsNote(models.map(model=>({model})))}`;
  }
  const intro=command?config.priorityRanking?"全院逐案表决，按议员票权排序。自动执行第一名，写入前由你确认。":"每席各提一案，全院讨论并表决。通过后展示提案，等你下令执行。":charter?"先保存项目需求，再发起具体任务。":direct?"按用户授权直接执行。议会只评审实现方案，由你确认写入。":
    advice?"总统模式只征求建议。投票后由你决定是否继续。":propose?"先征集提案，再选择一份交给议会表决。":
    motion.agent?"议会通过方案后，每席独立执行和测试。最终写入由你确认。":"每席独立决定通过或否决。有反驳时，听取双方发言再复投。";
  const top=`<div class="titlebar"><div><h1>模型议会</h1><p>${intro}</p></div>
    <div class="line tools">${btn("new",icon("code",16)+"代码评测","outline compact")}${propose?btn("parties","派系设置","outline compact"):""}${config.demo&&!source&&!charter?sample:""}</div></div>
    <div class="switcher meeting-tabs">${btn("direct",authority?"用户需求":"独立议题",!source&&!propose&&!motion.agent?"on":"")}${btn("propose","模型提案",propose?"on":"")}
      ${stepUI?btn("steps","多步求解",""):""}
      ${commandUI?btn("command","命令模式",command?"on":""):""}
      ${btn("agent","文件夹 Agent",motion.agent&&!source&&!command?"on":"")}
      ${source?`<span class="on">${statement?"内容表决":"代码采纳"}</span>`:""}</div>
      ${authorityUI?.switchMode(motion)||""}`;
  if (charter) {
    $("#app").innerHTML=top+authorityUI.editor(motion,config.constitution.text,config.project);
    return;
  }
  $("#app").innerHTML=top+charterNote()+`
    <div class="columns"><section><article>${motion.revision?`<div class="reconsider"><div class="line tools"><b>修订复议</b>${btn("open","查看原决议","link",`data-id="${esc(motion.revision)}"`)}</div>
      <p>修订后重新确认任务范围，不沿用原票。${command?"重新征集提案并表决。":direct?"本次由你直接授权执行。":advice?"本次只征求意见。":"请核对需求后重新发起。"}</p>
      <small id="revisionSize">${revisionSize()}</small></div>`:""}${content}
      ${statement&&!motion.demo&&config.councilAgent?`<label class="paid-only agent-attach"><input type="checkbox" id="agentAttach" ${motion.agent?"checked":""}>为本次表决附加文件夹 Agent 任务</label>`:""}
      ${propose?"":partyPreview(models)}</article>
      ${motion.jev?jevUI.editor(motion.jev,models,memberships(models),{direct,advice,minority:command&&config.minorityResearch}):""}
      ${motion.agent?agentUI.editor(motion.agent,config):""}</section><section>${modelPanel(motion)}
      ${motion.agent?`<p class="small">${command?config.priorityRanking?"征集、表决和排序后，各席在独立副本中实现最高分提案。测试合格的方案逐案表决，再次排序选出预览。":"提案阶段只发送任务和授权范围。下令执行后，议员以获选提案为依据分别实现和测试，再由全院终选。":direct?"各席直接在独立副本中执行并测试，合格方案逐份表决。":advice?"咨询阶段不发送文件正文。等你决定继续后，议员才会执行。":"同一批议员负责表决、执行和终选。"}写入前由你确认。</p>`:""}
      <div class="launch">${btn("start",command?icon("prompt")+(config.priorityRanking?"发出命令并授权沙箱执行":"发出命令并征集提案"):propose?icon("prompt")+"生成提案":direct?icon("folder")+"执行任务":advice?icon("vote")+"征求议会意见":icon("vote")+"发起表决","primary wide",(motion.allModels||isTop(motion))&&!models.length?"disabled":"")}
      <small>${motion.demo?"离线模拟票 · 不调用 API":models.length?`${propose?"提案":"议席"} ${models.length} · ${direct?"首步":motion.jev?"首轮":"计划"} ${models.length} 次请求`:isTop(motion)?"估价后确认本轮名单":motion.allModels?"正在加载模型…":"手选模型，或使用全量模式、最低价或正向 Top K"}</small></div>
    </section></div>`;
}
function statementVote(type, model) {
  const {task,rows,id}=current;
  const row=rows.find(r=>r.model===model);
  if (type==="proposal" && !proposalList(current).eligible.includes(row)) {
    throw Error("这份提案在候补名单中，可调整可倡议人数");
  }
  const title=({proposal:row?.title,summary:"方案说明",speech:"议会发言",ballot:"评审理由"})[type];
  const content=type==="ballot"?current.ballots.find(b=>b.judge===model)?.reason:
    type==="summary"?row?.summary:type==="speech"?row?.reason:row?.content;
  if (!content?.trim()) throw Error("未找到对应的发言原文");
  if (!config.proposals) {
    // An older running council can still vote on a quotation as an independent question.
    motion={kind:"decision",demo:false,models:[],prompt:`是否赞同以下${title}中的观点？\n\n${content}`,
      criteria:task.prompt.length<=4000?task.prompt:""};
    motionEditor();
    message("已将发言原文填入独立议题。请核对背景并选择表决模型。");
    return;
  }
  const statement={title,content,topic:task.prompt,background:task.criteria||""};
  const models=task.demo?config.exampleSeats:task.allModels||isTop(task)?[]:task.models.filter(weighted);
  motion={kind:"decision",source:{id,model,type},prompt:title,criteria:"",demo:task.demo,
    models,statement,excludeAuthor:true};
  if (isTop(task)) Object.assign(motion,council.topSettings(task,512));
  motionEditor();
}
function onProposal() {
  if (!config.council) {legacyNotice();return;}
  const {task,id}=current;
  const row=selectedRow();
  const full=!!task.allModels&&config.weightedOnly&&task.models.some(weighted);
  motion={kind:"decision",source:{id,model:row.model},prompt:task.prompt,demo:task.demo,
    models:task.allModels||isTop(task)?[]:task.models.filter(id=>task.demo||council.hasWeight),
    allModels:!!full,catalog:full?[...task.models]:[]};
  if (isTop(task)) Object.assign(motion,council.topSettings(task,512));
  motionEditor();
}
async function sourceRun() {
  const source=page==="run"?current.task.source:motion.source;
  const result=await api("runs/"+source.id+"?model="+encodeURIComponent(source.model));
  follow(result,source.model,source.type==="ballot"?"ballot":"diff");
}
function stopButton(state) {
  return activeState(state)?btn("cancel",state==="stopping"?"正在停止":"停止任务","outline compact",state==="stopping"?"disabled":""):"";
}
let chosenSeat=null;
function priceRecord(task) {
  const retryOf=task.retryOf||retryParents.get(current.id);
  return (retryOf?`<p class="retry-parent">本轮为单独补试，未改写原任务。${btn("open","返回原任务","link",`data-id="${esc(retryOf)}"`)}</p>`:"")+
      (authorityUI?.snapshot(task.constitution)||"")+
      (!task.commandMode&&!task.directExecution&&task.maxTokens&&!task.estimate?`<p class="small">每个模型输出上限 · ${esc(task.maxTokens)} token / 次</p>`:"")+
      (task.estimate?`<details class="task price-record"><summary>${topLabel(task)} · ${task.commandMode?"各席提案":task.directExecution?"Agent 首步":task.jev?.mode==="native"?"各席一次发言参考":task.jev?"首轮":task.agent?"仅授权表决":"本轮"}预估 ${esc(usd(task.estimate.total))} USD</summary>
      ${priceSummary(task.estimate)}</details>`:"")+limitBanner(current)+replyBanner(current);
}
function replyBanner(run) {
  if (run.task.demo) return "";
  // Resolved check errors stay in the command record, separate from live ballot failures.
  const checks=run.task.commandException||run.command?.phase==="dismissed"?[]:
    Object.entries(run.command?.checks||{}).map(([model,check])=>({model,...check}));
  const studyErrors=run.command?.minority?.studies.flatMap(s=>s.errors);
  const proposalStages=[checks,run.rows,run.command?.seats,run.command?.ranking?.rows,studyErrors,run.jev?.errors?.filter(e=>/^C\d+$/.test(e.topic))];
  const truncated=run.command&&proposalStages.some(rows=>rows?.some(r=>r.replyIssue==="length"));
  const stages=[
    ["宪法核对",checks],["提案表决",run.command?.seats],["议会发言",run.jev?.errors],["少数派研究",studyErrors],
    [run.task.commandMode?"命令提案":run.task.presidentMode?"总统咨询":run.execution?"授权表决":run.task.kind==="decision"?"议题表决":run.task.kind==="proposals"?"提案":"代码生成",run.rows],
    ["提案排名",run.command?.ranking?.rows],["执行",run.execution?.members],["终选",run.execution?.final?.rows],
    ["终选排名",run.execution?.final?.ranking?.rows],["互评",run.ballots]
  ];
  const labels={length:"输出截断",empty:"缺少正文",format:"格式异常",filtered:"内容过滤",refused:"拒答",
    upstream:"生成中断",legacy:"旧版 JSON 错误"};
  const counts=new Map(), lines=[];
  for (const [stage,rows] of stages) {
    for (const row of rows||[]) {
      const kind=row.replyIssue||(row.error==="模型未返回完整的 JSON 对象"?"legacy":null);
      if (!kind) continue;
      counts.set(kind,(counts.get(kind)||0)+1);
      lines.push(`${stage} · ${row.model||row.judge} · ${row.error}`);
    }
  }
  if (!lines.length) return "";
  const summary=[...counts].map(([kind,n])=>`${labels[kind]||"异常"} ${n}`).join(" · ");
  const entry=run.execution?"#agent":run.task.kind==="decision"?"#council":run.task.kind==="proposals"?"#proposals":"";
  return `<div class="rate-box reply-issues">
    <div class="line tools"><b>未采用的回复 · ${lines.length} 条</b><div class="grow"></div>
      ${!config.jsonReplies?`<a href="http://127.0.0.1:8771/${entry}" target="_blank" rel="noopener">打开新版工作台 ↗</a>`:""}</div>
    <p>${esc(summary)}。${run.command&&["checking","conflict"].includes(run.command.phase)?"宪法核对未完成，不代表议员否决。":run.task.kind==="decision"?"无效选票不计入同意或否决。":""}格式错误不会自动重发。</p>
    ${counts.has("legacy")?`<p>旧版未记录具体原因，无法区分截断、空回复与格式错误。新版会分类显示，原任务和密钥留在当前端口。</p>`:""}
    ${truncated&&canLimit(run.task)?`<p>可调高提案与讨论上限后重新征集。新一轮需要单独确认，原任务不受影响。</p>
      ${btn("reviseLimit","调整上限并新建命令草稿","outline compact")}`:
      counts.has("length")?'<p>可缩短任务说明或调高对应阶段的输出上限。调整后请重新核对费用。</p>':""}
    ${run.execution&&run.rows.some(r=>r.replyIssue||r.error==="模型未返回完整的 JSON 对象")?'<p>授权通过后，全体议员仍参与执行和终选。启动前请核对名单与请求数。</p>':""}
    <details id="replyDetails" ${$("#replyDetails")?.open?"open":""}><summary>查看各阶段与模型</summary><pre>${esc(lines.join("\n"))}</pre></details>
  </div>`;
}
const retryParents=new Map(), errorDetails=new Map();
const limited=r=>r.error?.startsWith("OpenRouter HTTP 429");
const retryable=run=>run.rows.filter(r=>admitted(run.task,r.model)&&r.state==="error"&&(limited(r)||errorDetails.get(run.id)?.has(r.model)));
function limitBanner(run) {
  if (run.task.demo) return "";
  const active=activeState(run.state), count=retryable(run).length;
  const ballots=(run.ballots||[]).filter(limited).length;
  const hidden=!config.backoff && !active && !errorDetails.has(run.id) && run.ballots &&
    run.rows.some(r=>r.state==="error"&&!r.error);
  const stats=run.limits;
  if (!count&&!ballots&&!stats&&!hidden) return "";
  return `<div class="rate-box">
    <div class="line tools"><b>${count||ballots||stats?"OpenRouter 429 · 限流":"有模型执行失败"}</b><div class="grow"></div>
      ${hidden?btn("scanLimits","检查限流项","outline compact"):""}
      ${count&&!active&&!run.execution&&!run.jev&&(!run.task.presidentMode||run.userDecision==="pending")?btn("retryLimited",icon("refresh",14)+"仅补试限流模型","outline compact"):""}</div>
    <p>${stats?`触发 ${stats.hits} 次，安排重试 ${stats.scheduled} 次。${active&&stats.retry?`最近一次等待约 ${stats.delay} 秒。`:""}`:""}
    ${count?`${count} 个模型受限。${run.jev||run.execution?"需按完整名单重新表决。":active?"任务结束后可单独补试。":"补试前请等待限流解除。"}`:""}
    ${ballots?`另有 ${ballots} 张匿名互评票受限，未计票，不会重跑代码。`:""}
    ${hidden?"检查只读取本地失败记录。":""}</p>
    ${count?`<details><summary>查看受限模型</summary><pre>${esc(retryable(run).map(r=>r.model).join("\n"))}</pre></details>`:""}</div>`;
}
async function scanLimits() {
  const run=current, hits=new Set();
  for (const row of run.rows.filter(r=>r.state==="error"&&!r.error)) {
    if (current!==run) return;
    const result=await api("runs/"+run.id+"?model="+encodeURIComponent(row.model));
    if (result.rows.some(r=>r.model===row.model&&limited(r))) hits.add(row.model);
  }
  errorDetails.set(run.id,hits);
  if (current===run) {
    showResults();
    if (!retryable(run).length) message("未发现需要补试的 429 错误");
  }
}
function retryDialog() {
  if (activeState(current.state)||!retryable(current).length) return;
  const rows=retryable(current), task=current.task;
  const oldCap=!config.backoff&&task.maxTokens;
  const scope=task.kind==="proposals"?"原提案主题与要求":task.kind==="decision"?"原议题和对应背景或表决材料":"原任务、所选文件的当前内容与测试命令，关闭匿名互评";
  modal("仅补试限流模型",`<p>只向下方勾选的模型重新发送${scope}。每批最多 6 个，可能产生新费用。补试会单独保存，不合并票数或覆盖原记录。</p>
    <div class="retry-list">${rows.map((r,i)=>`<label><input type="checkbox" value="${i}" ${i<6?"checked":""}><span>${esc(r.model)}</span></label>`).join("")}</div>
    ${oldCap?`<p class="warning">当前运行的旧版服务无法为单独补试保留原先的 ${task.maxTokens} token 上限。补试使用模型默认上限，原估价不适用。</p>
      <label class="paid-only"><input type="checkbox" id="acceptCap">我确认使用模型默认上限</label>`:
      task.maxTokens?`<p>保留每个模型 ${task.maxTokens} token 的输出上限。</p>`:""}
    ${retryNote()}<div class="actions">${btn("close","取消","outline")}${btn("sendRetry","确认补试","primary",`data-id="${current.id}"`)}</div>`);
}
const retryNote=()=>config.backoff?'<p class="small">仅对被 429 拒绝的模型请求自动重试，最多追加 2 次。长时间限流会直接提示补试。</p>':"";
async function sendRetry(id) {
  if (current?.id!==id||activeState(current.state)) throw Error("任务已变化，请重新选择");
  const candidates=retryable(current);
  const models=Array.from(dialog.querySelectorAll(".retry-list input:checked"),e=>candidates[Number(e.value)]?.model);
  if (!models.length||models.length>6||models.some(m=>!m)) throw Error("请勾选 1 至 6 个受限模型");
  if (!config.backoff&&current.task.maxTokens&&!$("#acceptCap")?.checked) throw Error("请先确认补试的输出上限");
  if (!config.key) {settings();return;}
  const data={models,retryOf:id};
  if (!config.backoff) {
    const {topK,topKMode,maxTokens,paidOnly,extraModels,estimate,statement,models:original,...rest}=current.task;
    Object.assign(data,rest,{allModels:false,voting:false});
  }
  await start(data);
}
function canQuote(task) {
  return config.proposals || (config.council && !task.demo);
}
function quoteButton(type,model,label) {
  return btn("statement",icon("vote",16)+label,"link",`data-type="${type}" data-id="${esc(model)}"`);
}
function showProposals() {
  const {task,rows,state}=current, active=activeState(state);
  const groups=memberships(task.models);
  const {complete,ranked,seats,eligible:authors}=proposalList(current);
  const count=authors.length;
  const row=rows.find(r=>r.model===focused)||ranked[0];
  const eligible=authors.includes(row);
  if (row.state==="proposed" && !row.content && !active) {
    const run=current;
    api("runs/"+run.id+"?model="+encodeURIComponent(row.model)).then(fresh=>{
      if (current!==run || !fresh.rows.some(r=>r.model===row.model&&r.content)) return;
      current=fresh;showProposals();
    }).catch(e=>message(e.message));
  }
  const pos=$(".proposal-list")?.scrollTop||0;
  $("#app").innerHTML=`<div class="titlebar"><div><div class="line"><h1>模型提案</h1>${status(state)}</div>
    <p>${task.demo?"离线示例 · ":""}已收到 ${complete} / ${rows.length} 份提案 · 选中一份查看原文</p></div>
    <div class="line tools">${stopButton(state)}${btn("parties",task.demo?"查看模拟派系":"派系设置","outline compact")}${btn("propose",icon("plus",16)+"征集提案","outline compact")}</div></div>
    ${priceRecord(task)}
    <div class="task topic"><b>${esc(task.prompt)}</b>${task.criteria?`<p class="verbatim">${esc(task.criteria)}</p>`:""}</div>
    <div class="agenda-options">${isTop(task)||(complete&&!active)?limitControl(current.id,task,complete):""}
      <p>${isTop(task)?`${topLabel(task)} · 每个模型一个名额。${active?"已提交":"可表决"} ${count} 份${!active&&complete<seats?`，${seats-complete} 个模型未提交有效提案`:""}。`:
        active?"征集结束后按权重确定倡议名单。":`前 ${count} 人可倡议 · ${complete-count} 人候补。调整名额不会重发请求。`}</p></div>
    ${weightsNote(complete?rows.filter(r=>r.state==="proposed"):rows)}
    ${current.error?`<p class="warning">${esc(current.error)}</p>`:""}
    <div class="proposal-layout">
      <article class="proposal-list">${ranked.map((r,i)=>btn("focus",
        `<small>${String(i+1).padStart(2,"0")} · ${esc(modelName(r.model))}</small>
          <small>${council.performance(r.model).label}${r.state==="proposed"&&!active&&admitted(task,r.model)?(authors.includes(r)?" · 可倡议":" · 候补"):""}</small>
          ${r.title?`<b>${esc(r.title)}</b>`:status(r.state)}`,
        r===row?"chosen":"",`data-id="${esc(r.model)}" aria-pressed="${r===row}"`)).join("")}</article>
      <article class="proposal-view">
        <div class="line tools">${brand(row.model,rows.indexOf(row))}<strong>${esc(modelName(row.model))}</strong><span class="label">${council.parties[groups[row.model]]}</span></div>
        ${row.content?`<h2>${esc(row.title)}</h2><p class="verbatim">${esc(row.content)}</p>
          <div class="proposal-actions">${btn("statement",icon("vote")+"表决此提案","primary",`data-type="proposal" data-id="${esc(row.model)}" ${active||!eligible?"disabled":""}`)}
          <small>${!admitted(task,row.model)?"该模型没有议会权重，仅可查看历史提案。":active?"征集结束后可以发起表决":!eligible?"当前为候补，可调整可倡议人数。":task.demo?"由模拟议会表决，无需密钥。":"选好表决模型后再确认。投票时不附上提案者名称。"}</small></div>`:
          row.error?`<p class="warning">${esc(row.error)}</p>`:`<p>${row.state==="proposed"?"正在读取提案原文…":statusText[row.state]}</p>`}
      </article>
    </div>`;
  $(".proposal-list").scrollTop=pos;
}
const blocText={yes:"同意",no:"否决",tie:"未过半",absent:"无有效票"};
const stanceStyle=stance=>stance==="yes"?"positive":stance==="no"?"negative":"contested";
function voteSummary(report,record) {
  const {active,agree,reject,chamber,blocs,valid,w,outcome}=report;
  if (outcome==="pending") return "";
  if (outcome==="stopped") return '<p class="warning">本轮已停止，保留已返回的票，不作决议。</p>';
  const dispute=outcome==="disputed";
  const why=!valid?"没有有效票，请核对失败原因后复议。":
    chamber==="tie"?"全院同意与否决权重相同。":blocs==="tie"?"没有一方获得超过半数的派系支持。":
    dispute?"全院与派系多数的意见相反。":outcome==="yes"?"全院与派系均过半同意。":"全院与派系均过半否决。";
  const ruling=record.ruling;
  return `<section class="decision-box ${ruling?"ruled":dispute?"split":outcome}">
    <div class="line tools"><b>${ruling?`主席裁决 · ${ruling.choice==="yes"?"通过":"否决"}`:dispute?"分歧待处理":!valid?"暂不决议":outcome==="yes"?"双多数通过":"双多数否决"}</b>
      <div class="grow"></div><small>${esc(why)}</small></div>
    <div class="decision-metrics">
      <div><small>全院加权 · ${blocText[chamber]}</small><strong>${valid?w.percent.toFixed(2)+"%":"—"}</strong><small>同意率 · ${valid} 张有效票</small></div>
      <div><small>派系多数 · ${blocText[blocs]}</small><strong>${agree} / ${active}</strong><small>派同意 · ${reject} 派否决${active>agree+reject?` · ${active-agree-reject} 派平票`:""}</small></div>
    </div>
    ${valid&&valid*2<current.rows.length?'<p class="contested">有效票不足全部席位的一半，建议先核查缺席原因。</p>':""}
    ${ruling?`<p class="verbatim">${esc(ruling.reason)}</p><small>${esc(new Date(ruling.time).toLocaleString("zh-CN"))} · 原票与分歧保留</small>`:""}
    ${dispute||!valid?`<div class="line tools">
      ${dispute&&!ruling?btn("ruling","由我裁决","primary compact"):""}
      ${btn("reconsider","修订复议","outline compact")}
      ${btn("inspectGroups","查看各派理由","link")}</div>`:""}
    ${record.next?btn("open","查看复议记录","link",`data-id="${esc(record.next)}"`):""}
  </section>`;
}
function blocPanel(report,record) {
  return `<section class="party-breakdown"><div class="line tools"><h3>派系表决</h3>
    <div class="grow"></div><small>每派一票 · 派内按权重</small></div>
    ${report.ranks.map(g=>`<details class="party-row" data-party="${g.key}"><summary>
      <span><b>${g.name}</b> · ${g.members.length} 席</span>
      <span class="party-counts">${g.yes} 同意 · ${g.no} 否决</span>
      <strong class="${stanceStyle(g.stance)}">${report.outcome==="pending"?"投票中":g.stance==="tie"?"派内平票":blocText[g.stance]}</strong>
      </summary><p>同意权重 ${(g.weights.yes/100).toFixed(2)} · 否决权重 ${(g.weights.no/100).toFixed(2)} · 其余 ${g.members.length-g.yes-g.no} 席未投有效票</p>
      <div class="party-speeches">${council.agenda(g.members).map(r=>btn("locateSeat",
        `<span><b class="${stanceStyle(r.state)}">${blocText[r.state]||({abstain:"弃权",error:"失败",cancelled:"停止"})[r.state]||"待返回"}</b> · ${esc(modelName(r.model))} · ${(council.performance(r.model,!config.weightedOnly).units/100).toFixed(2)}</span>
        <span>${esc(r.reason||r.error||"暂无发言")}</span>`,"",`data-id="${esc(r.model)}"`)).join("")}</div>
    </details>`).join("")}
    <small>有有效票的派系参与多数计算。派内平票仍占一席，整派无有效票不计入。${current.task.demo?"本轮派系和投票均为模拟。":record.historical?"历史记录按本地模型分组回看。":"沿用投票前的派系名单。"}</small>
    </section>`;
}
let locateSeat;
function rulingDialog() {
  modal("主席裁决",`<p>裁决单独记录，保留原始票和派系意见。裁决不会自动部署或发起新请求。</p>
    <label>裁决结果<select id="rulingChoice"><option value="">请选择</option><option value="yes">通过</option><option value="no">否决</option></select></label>
    <h3>裁决理由</h3><textarea rows="3" id="rulingReason" maxlength="1200" aria-label="裁决理由" placeholder="写明取舍，以及如何处理少数派的顾虑。"></textarea>
    <p>${current.execution?"裁决保存在本次服务会话。通过后需要另行启动议会执行。":"保存在当前浏览器的本端口中。"}</p>
    <div class="actions">${btn("close","取消","outline")}${btn("rule","确认裁决","primary",`data-id="${current.id}"`)}</div>`);
}
async function recordRuling(id) {
  if (current?.id!==id) throw Error("请重新查看原表决");
  const record=voteRecord(current);
  const choice=$("#rulingChoice").value,reason=$("#rulingReason").value.trim();
  const result=council.adjudicate(current,record,choice,reason,!config.weightedOnly);
  if (current.execution) {
    const updated=await api("agent",{id,action:"rule",choice,reason,confirm:true});
    if (current?.id!==id) return;
    current=updated;
  } else persist("session."+id,result);
  dialog.close();
  showDecision();
}
function reconsider() {
  motion=council.revisionDraft(current);
  const task=current.task;
  if (task.maxTokens) motion.maxTokens=task.maxTokens;
  if (authority&&task.source) {
    // Reconsider the same model material. Only the user-supplied criteria may change.
    Object.assign(motion,{source:task.source,statement:task.statement,prompt:task.prompt,
      criteria:task.criteria||"",excludeAuthor:task.excludeAuthor,demo:task.demo});
    if (task.demo) motion.models=task.models;
  } else if (authority) motion.presidentMode=task.presidentMode;
  if (current.task.jev) motion.jev=structuredClone(current.task.jev);
  if (current.execution) {
    motion.agent=structuredClone(current.task.agent);
    if (task.commandMode) {
      motion.commandMode=true;
      motion.maxTokens??=defaultCommandTokens;
      if (task.allModels) Object.assign(motion,{allModels:true,catalog:[...task.models]});
      commandDraft=motion;
    }
    else if (!motion.source) agentDraft=motion;
  } else if (!motion.source) decisionDraft=motion;
  motionEditor();
}
function revisionSize() {
  const count=`议题 ${motion.prompt.length} / 8000 字 · 背景 ${motion.criteria.length} / 4000 字`;
  return motion.prompt.length>8000||motion.criteria.length>4000?count+" · 原文已保留，请先精简超长内容。":count;
}
let finalSeat=null;
function showDecision() {
  const {task,rows,state}=current;
  const record=voteRecord(current);
  const execution=current.execution, final=execution?.final;
  const foldBallot=Boolean(execution?.members?.length);
  const command=current.command;
  const assembly=task.directExecution||(command&&!command.seats)?"":'<div id="assembly"></div>';
  const blocked=current.veto?.challenged??current.jev?.topics.find(t=>t.id==="motion")?.challenged;
  const logs=new Set([...document.querySelectorAll("[data-log][open]")].map(el=>el.dataset.log));
  const listTop=$(".agent-members")?.scrollTop||0;
  const authOpen=$("#authorization")?.open||false;
  const ballotState=current.execution?.outcome?"finished":state;
  const report=task.directExecution||command?null:council.division(rows,record.groups,ballotState,!config.weightedOnly);
  const open=[...document.querySelectorAll(".party-row[open]")].map(el=>el.dataset.party);
  $("#app").innerHTML=`<div class="titlebar"><div><div class="line"><h1>${command?"命令模式":"模型议会"}</h1>${state==="finished"&&(task.directExecution||task.presidentMode||command)?`<span class="tag finished">${["needsRanks","rankTie"].includes(execution?.state)?"排名待处理":current.userDecision==="pending"?"待你决定":"已完成"}</span>`:status(state)}</div>
    <p>${task.demo?"离线演示 · 模拟票":task.allModels?"OpenRouter · 全量模式":"OpenRouter"} · ${rows.length} 席</p></div>
    <div class="line tools">${stopButton(state)}${task.source?btn("backSource",returnLabel(task.source),"outline compact"):""}
    ${task.source?.type==="proposal"&&!activeState(state)?btn("nextProposal","下一份倡议"+icon("arrow",15),"outline compact"):""}
    ${btn("independent",icon("plus",16)+(authority?"用户需求":"新议题"),"primary compact")}</div></div>
    ${priceRecord(task)}
    <article class="chamber">${task.source&&!task.statement?`<p>表决对象 · ${esc(modelName(task.source.model))}</p>`:""}
      <h2>${esc(task.prompt)}</h2>${task.criteria?`<details><summary>议题背景</summary><p>${esc(task.criteria)}</p></details>`:""}
      ${task.statement?statementCard(task):""}
      ${record.previous?btn("open","查看原决议","link",`data-id="${esc(record.previous)}"`):""}
      ${task.directExecution?'<p class="authority-note">宪法模式 · 用户直接授权，需求不参与投票。</p>':""}
      ${command?commandUI.report(current):""}
      ${command&&priorityUI?priorityUI.panel(current,"command"):""}
      ${final?.ranking&&priorityUI?priorityUI.panel(current,"final"):""}
      ${foldBallot?"":assembly}
      ${authorityUI?.advisory(current)||""}
      ${current.jev&&current.jev.topics.length?jevUI.result(current):""}
      ${execution&&(!command||command.phase==="executing")?agentUI.report(current,config.root,focused):""}
      ${command&&foldBallot?`<details id="authorization" ${authOpen?"open":""}><summary>查看提案表决</summary>${assembly}</details>`:""}
      ${task.directExecution||command?"":`${foldBallot?`<details id="authorization" ${authOpen?"open":""}><summary>查看${task.presidentMode?"咨询":"方案表决"}与各派意见</summary>${assembly}`:""}
        ${blocked||task.presidentMode?"":voteSummary(report,record)}
        ${blocPanel(report,record)}
        ${weightsNote(rows)}
        ${foldBallot?"</details>":""}`}
    </article>`;
  if ($(".agent-members")) $(".agent-members").scrollTop=listTop;
  for (const el of document.querySelectorAll("[data-log]")) el.open=logs.has(el.dataset.log);
  if (final) {
    const inspected=agent.inspected(execution,focused);
    const option=final.polls?(final.polls[inspected?.option]?inspected.option:final.current):inspected?.option||execution.members.find(m=>m.option)?.option;
    const votes=final.polls?(final.polls[option]?.rows||final.rows):agent.seatRows(final,option);
    if (option) council.render($("#agentAssembly"),votes,finalSeat,
      model=>{finalSeat=model;},modelName,false,record.groups,state,esc(option),!config.weightedOnly,!!final.polls,final.polls?.[option]?.stopped);
  }
  if (command) {
    const topic=current.jev.topics.find(t=>t.id===command.current);
    locateSeat=command.seats?council.render($("#assembly"),command.seats,chosenSeat,
      model=>{chosenSeat=model;},modelName,false,record.groups,command.phase==="voting"?state:"finished",
      command.current,false,true,topic?.challenged):null;
    return;
  }
  if (task.directExecution) {locateSeat=null;return;}
  locateSeat=council.render($("#assembly"),rows,chosenSeat,model=>{chosenSeat=model;},modelName,!activeState(state)&&canQuote(task),record.groups,ballotState,null,!config.weightedOnly,!!current.jev,blocked,task.presidentMode);
  const cards=[...document.querySelectorAll(".party-row")];
  function highlight() {
    const keys=cards.filter(c=>c.open).map(c=>c.dataset.party);
    for (const circle of document.querySelectorAll("#assembly .seat-layer circle")) {
      circle.classList.toggle("dim",keys.length>0&&!keys.includes(circle.dataset.party));
    }
  }
  for (const card of cards) {
    card.open=open.includes(card.dataset.party);
    card.addEventListener("toggle",highlight);
  }
  if (record.ruling) $("#assembly .chamber-head .verdict").textContent="原表决 · 意见分歧";
}
async function nextProposal() {
  const vote=current, source=vote.task.source;
  const original=await api("runs/"+source.id);
  const order=proposalList(original).eligible;
  const position=order.findIndex(r=>r.model===source.model);
  if (position<0||!order[position+1]) {
    message(isTop(original.task)?"已到本轮 Top K 倡议名单末尾":"已到当前倡议名单末尾，可以返回提案调整人数");
    return;
  }
  const model=order[position+1].model;
  const fresh=compactRun(original.task)?await api("runs/"+source.id+"?model="+encodeURIComponent(model)):original;
  if (current===vote) follow(fresh,model);
}
function historyPage() {
  changePage("history");
  $("#app").innerHTML=`<div class="titlebar"><div><h1>任务记录</h1><p>本次服务运行期间最多保留 20 条记录、2,000 个模型席位。</p></div>${btn("new",icon("plus")+"新建评测","primary")}</div>
  <article class="history">${config.history.map(r=>btn("open",`<div><strong>${esc(r.prompt)}</strong><small>${r.commandMode?"命令模式":r.presidentMode?"总统咨询":r.directExecution?"直接执行":r.agentState?"文件夹 Agent":r.kind==="steps"?"多步求解":r.kind==="proposals"?"提案":r.kind==="decision"?"表决":"评测"} · ${new Date(r.time).toLocaleString("zh-CN")} · ${r.count} 个模型 · ${r.demo?"离线示例":r.allModels?"全量模式":r.topK?topLabel(r):"OpenRouter"}</small></div>${r.userDecision==="pending"?'<span class="label">待你决定</span>':r.agentState&&r.state==="finished"?`<span class="label">${esc(agent.labels[r.agentState])}</span>`:status(r.state)}${icon("chevron")}`,"",`data-id="${r.id}"`)).join("")||'<p>还没有任务记录。</p>'}</article>`;
}
async function stepEditor(prior) {
  const directory=await api("step-models");
  modal("多步求解",stepUI.editor(directory,prior));
  stepUI.bind($);
  $("#stepChoices").onchange=()=>{
    const n=document.querySelectorAll("#stepChoices input:checked").length;
    $("#stepSeats").textContent="议员 · 已选 "+n+" 席";
  };
  $("#stepChoices").onchange();
}
function showResults() {
  const {state,task,rows,ballots,recommended,deployed}=current;
  if (task.kind==="steps") {
    const open=new Set(Array.from(document.querySelectorAll(".step-round[open]"),e=>e.dataset.round));
    $("#app").innerHTML=stepUI.results(current,open,!!explorer&&!activeState(state));
    return;
  }
  if (task.kind==="proposals") {showProposals();return;}
  if (task.kind==="decision") {showDecision();return;}
  const active=activeState(state);
  const previousScroll=$(".ranklist")?.scrollTop||0;
  const completed=rows.filter(r=>["tested","scored","error"].includes(r.state)).length;
  const ranked=[...rows].sort((a,b)=>(b.score??-1)-(a.score??-1)||(b.passed??0)-(a.passed??0));
  const row=rows.find(r=>r.model===focused)||ranked[0];
  const eligible=state==="ready" && row.passed>0;
  $("#app").innerHTML=`<div class="titlebar"><div><div class="line"><h1>评测结果</h1>${status(state)}</div>
    <p>${task.demo?"离线示例 · ":""}${new Date(current.time).toLocaleString("zh-CN")} · ${task.models.length} 个模型 · ${task.checks.length} 项测试</p></div>
    <div class="line tools">${config.council?stopButton(state):""}${btn("reuse",icon("refresh",16)+"复用配置","outline")}</div></div>
    ${priceRecord(task)}
    <details class="task"><summary>${esc(task.prompt)}</summary><p>${esc(task.criteria)}</p><p>${esc(task.files.join("  ·  "))}</p>
    ${task.support.length?`<p>仅沙箱 · ${esc(task.support.join("  ·  "))}</p>`:""}</details>
    ${current.error?`<p class="warning">${esc(current.error)}</p>`:""}
    ${deployed?`<p class="success">已将 ${esc(modelName(deployed))} 的改动写入 ${esc(config.root)}</p>`:""}
    <article class="ranking">${heading("models","候选排名",active?`<small>评测 ${completed}/${rows.length} · 投票 ${ballots.length}</small>`:`<small>${ballots.some(b=>b.winner)?"测试 80% · 投票 20%":"测试 100%"}</small>`)}
      <div class="rankrow labels"><span>模型 / 方案</span><span>通过测试</span><span>得票</span><span>总分</span></div>
      <div class="ranklist">${ranked.map((r,i)=>btn("focus",`<span>${brand(r.model,i)}<strong>${esc(modelName(r.model))}</strong>${r.model===recommended?'<em>推荐</em>':""}${r.model===deployed?'<em>已部署</em>':""}</span>
        <span>${r.passed??r.tests.filter(t=>t.passed).length} / ${task.checks.length}</span>
        <span>${ballots.length?r.votes:"—"}</span><span>${r.score===null?status(r.state):r.score.toFixed(2)}</span>`,`rankrow ${r===row?"chosen":""}`,`data-id="${esc(r.model)}"`)).join("")}</div>
      <p class="small muted">${state==="cancelled"?"已停止，保留已返回结果，本次不推荐或部署。":active?"完成后可选择任一通过至少一项测试的方案。":"点击候选查看详情。并列时优先通过测试较多的方案，再按模型选择顺序推荐。"}</p></article>
    <article class="detail">
      <div class="line tools"><h2>${esc(modelName(row.model))}</h2><div class="grow"></div>
      ${["ready","deployed"].includes(state)&&row.state==="scored"?btn("proposal",icon("vote",16)+"表决此方案","outline"):""}
      ${state==="ready"?btn("deploy",icon("upload",16)+"部署此方案","primary",eligible?"":"disabled"):""}</div>
      ${row.summary?`<p>${esc(row.summary)}</p>`:""}
      ${row.summary?.trim()&&!active&&canQuote(task)?quoteButton("summary",row.model,"表决这段说明"):""}
      ${row.error?`<p class="warning">${esc(row.error)}</p>`:""}
      <div class="tabs">${[["diff","代码差异"],["test","沙箱测试"],["ballot","投票详情"]].map(([id,title])=>btn("tab",title,selectedTab===id?"on":"",`data-id="${id}"`)).join("")}</div>
      <div id="details"></div>
    </article>`;
  $(".ranklist").scrollTop=previousScroll;
  const box=$("#details");
  if (selectedTab==="diff") {
    box.innerHTML=row.diff?`<pre>${row.diff.split("\n").map(l=>`<span class="${({"+":"add","-":"del","@":"at"})[l[0]]||""}">${esc(l)}\n</span>`).join("")}</pre>`:"<p>暂无代码差异。</p>";
  } else if (selectedTab==="test") {
    box.innerHTML=row.tests.map(t=>`<details ${!t.passed?"open":""}><summary><b class="${t.passed?"green":"red"}">${t.passed?"通过":"失败"}</b> · ${esc(t.name)} · ${t.seconds} 秒</summary><pre>${esc(t.command)}\n${esc(t.log)||"（无输出）"}</pre></details>`).join("")||"<p>暂无测试结果。</p>";
  } else {
    box.innerHTML=`<p>${!task.voting?"本次未启用投票。":task.demo?"示例票由固定规则生成，仅用于演示。":"每个模型收到随机排列、隐去模型名的候选差异和测试结果。无效票不计入得票率。"}</p>`+
      ballots.map(b=>`<div class="ballot"><b>${esc(modelName(b.judge))} → ${b.error?"弃票":esc(modelName(b.winner))}</b><p>${esc(b.reason||b.error)}</p>${b.reason&&!active&&canQuote(task)?quoteButton("ballot",b.judge,"表决这段评审理由"):""}</div>`).join("")+
      (!active&&task.voting&&!ballots.length?"<p>通过测试的方案不足两个，全部按测试计分。</p>":"");
  }
}
function follow(run,initialFocus=null,tab="diff") {
  current=run;
  changePage("run");
  focused=initialFocus;
  chosenSeat=initialFocus;
  finalSeat=null;
  selectedTab=tab;
  showResults();
  const refresh=async()=>{
    if(page!=="run"||current.id!==run.id) return;
    try {
      const wanted=focused;
      const fresh=await api("runs/"+run.id+(wanted?"?model="+encodeURIComponent(wanted):""));
      if(page!=="run"||current.id!==run.id) return;
      if(wanted!==focused) {timer=setTimeout(refresh,600);return;}
      current=fresh;
      showResults();
      if(activeState(fresh.state)) timer=setTimeout(refresh,compactRun(run.task)?1800:900);
      else {
        config.history=await api("runs");
        navigation();
      }
    } catch(e) {message(e.message);if(page==="run"&&current.id===run.id) timer=setTimeout(refresh,4000);}
  };
  if(activeState(run.state)) timer=setTimeout(refresh,800);
}
function settings() {
  modal("工作台设置",`<h3>当前代码区</h3><code>${esc(config.root)}</code>
    <p>切换项目时，在 Parliament 目录运行以下命令并打开新端口。</p>
    <pre>python -m parliament "../your-project" --port 8766</pre>
    <div class="line"><h3>容器沙箱</h3><div class="grow"></div>${btn("recheck",icon("refresh",15)+"重新检查","link")}</div>
    <p>${esc(config.image)} · ${esc(dockerError||"就绪")}</p>
    <h3>OpenRouter API 密钥</h3>
    <p>${config.key?"已配置。输入新密钥可替换当前设置。":"未配置。"}密钥只保存在服务进程内，也可在启动前设置 OPENROUTER_API_KEY。</p>
    <input type="password" id="apiKey" placeholder="输入 OpenRouter API 密钥" aria-label="API 密钥" autocomplete="off">
    <div class="actions">${config.key?btn("clearKey","清除本次密钥","outline"):""}${btn("saveKey","保存到本次会话","primary")}</div>`);
}
function help() {
  modal("使用指南",`<h3>1 · 打开代码区</h3><p>在 Parliament 目录用项目路径启动。省略路径时，仅操作内置示例副本。</p>
    <pre>python -m parliament "../your-project"</pre>
    <h3>2 · 选择文件与模型</h3><p>新版工作台会按任务自动安排新文件和子目录。只需新建时可跳过文件选择。已有文件可以设为可修改或只读。测试及依赖可设为仅沙箱，这些文件不发送给模型。不要选择敏感文件。</p>
    <p>「正向 Top K」按议会评分从高到低选取模型，同分优先低价。${config.assignedWeights?"GPT-6.3 Astra 采用 Fable 最高分，费用按 Astra 自身报价计算。":""}「最低价 Top K」按本轮预估费用从低到高选取。两者均支持「仅付费模型」，代码评测只按测试通过率评分。</p>
    <p>选好 Top K 后，点「追加模型」搜索并勾选其他模型，也可以填写完整模型 ID。提案、议会表决和文件夹 Agent 只接受有权重的模型，普通代码评测可以手选未上榜模型。与前 K 名重复时只调用和计费一次。</p>
    <h3>3 · 设置测试</h3><p>每条命令在新的断网 Linux 容器中执行，以退出码 0 为通过。请将依赖预装到镜像，可用 --image 指定镜像。</p>
    <h3>4 · 比较并部署</h3><p>投票阶段各模型匿名评判候选，可能选中自己的方案。没有有效票时只按测试计分。检查差异和失败项，再手动确认部署。</p>
    <h3>5 · 模型议会</h3><p>${authority?"在「用户需求」保存常驻宪法，后续线上任务会附带全文。开启总统模式才会就新需求征求意见，由你决定是否采用。":"直接输入议题。"}在候选详情可点「表决此方案」。绿色表示通过，红色表示否决。点击议席可查看发言。表决不会自动部署。</p>
    ${config.jev?"<p>Jev 决策默认由各席模型完成，也可选原生 Jev。每席只能投通过或否决。否决方可发言，支持方可反驳，按否决者权重依次展开辩论和全院复投。每席默认每 5 次有效决定保存一个对话分支。否决率按有效票数计算，阈值 P 默认 50%。</p>":""}
    <p>在「模型提案」中征集提案，查看原文后点「表决此提案」。也可表决方案说明、评审理由和议会发言。发言模型默认回避，生成提案和表决分别确认。</p>
    <p>Top K 默认有 K 个倡议名额。追加模型后，按估价名单为每个不同的模型保留一个名额。成功提交的提案都可发起表决。手选和全量模式可单独调整倡议人数。</p>
    ${config.priorityRanking?"<p>命令提案和测试后的终选方案先按双多数逐案表决，再排序。每席对 N 个通过方案从 N−1 分排到 0 分，乘自己的票权并加总。完整排名必须超过全院半数。同分先比较首选票权，仍并列第一由你裁决。最高分提案自动在授权副本执行，最终写入仍需你确认。</p>":commandUI?"<p>命令模式下，命令与宪法同级且仅本次有效。议员先核对冲突，再各提一案。全院逐案讨论和表决，首份通过的提案等你下令执行。冲突例外和最终写入都由你确认。</p>":""}
    <h3>6 · 派系与分歧</h3><p>在「派系设置」按能力和风格分组。新版可指定判别模型，先估价再确认。分组在表决前固定，后续议题沿用。派系名单和裁决保存在当前浏览器和端口。</p>
    <p>每派按内部加权多数产生一票。${authority?"模型方案未超过 P 时，":""}全院加权票与派系票都过半同意才通过，都过半否决则否决。平票或意见冲突时，点「查看各派理由」，再选「修订复议」或「由我裁决」。可用「90 席示例」体验。</p>
    <p>全量模式会选择目录中符合条件的全部模型，包括收费模型。发起前请核对请求数和发送范围。</p>
    <h3>7 · 文件夹 Agent</h3><p>选择目标目录、测试和议员，也可以在表决提案时附加任务。新版默认按文件夹自主读写，议员可自行查找、读取和修改源码。要限制到指定文件，可切换到「逐文件授权」。${authority?"用户任务直接执行，总统模式等你决定。模型方案超过 P 后停止该方案，继续审议其余候选。":config.jev?"授权通过且未触发质疑后，每席自动在独立副本执行并运行测试。":"授权通过后点「启动议会执行」查看范围。"}</p>
    <p>所有指定测试通过后才可参选。${config.priorityRanking?"全院逐案表决并为通过的方案排序，第一名进入预览。":config.jev?"全院按倡议者权重逐案表决，首个通过的方案进入预览。":"全院对匿名方案投票，分歧由你裁决或修订复议。"}核对差异后确认写入。</p>`);
}
let fileSelection,fileOptions,fileTarget;
async function refreshProject() {
  const fresh=await api("config");
  config.files=fresh.files;
  config.folders=fresh.folders;
}
function fileList() {
  const q=$("#fileQuery").value.trim().toLowerCase();
  $("#files").innerHTML=fileOptions.filter(f=>f.toLowerCase().includes(q)).map(f=>{
    const value=fileSelection.get(f);
    return `<div class="line picker"><span>${esc(f)}</span><select aria-label="${esc(f)} 权限" data-path="${esc(f)}"><option value="">不包含</option><option value="local" ${value==="local"?"selected":""}>仅沙箱</option><option value="read" ${value==="read"?"selected":""}>只读</option><option value="write" ${value==="write"?"selected":""}>可修改</option></select></div>`;
  }).join("")||"<p>没有匹配的文件。</p>";
}
async function files() {
  const owner=form();
  await refreshProject();
  if (owner!==form()) return;
  fileTarget=owner.agent||owner;
  fileOptions=owner.agent?agent.filesIn(config.files,fileTarget.folder):config.files;
  fileSelection=new Map(fileTarget.files.map(f=>[f,fileTarget.editable.includes(f)?"write":"read"]));
  fileTarget.support.forEach(f=>fileSelection.set(f,"local"));
  modal("选择已有文件",`${owner.agent?`<p>相对目录 · ${esc(fileTarget.folder)}。每位议员都可以按需读取只读和可修改文件。</p>`:""}
    <p>只读和可修改文件合计最多 40 个、96 KiB。测试和依赖可选“仅沙箱”，不发给模型，最多 500 个、4 MiB。</p>
    <input type="search" id="fileQuery" aria-label="搜索文件" placeholder="搜索文件路径">
    <div class="line filehead">${btn("supportAll","将匹配的未选文件加入沙箱","link")}<div class="grow"></div>${btn("supportClear","清空仅沙箱","link")}</div><div id="files"></div>
    <div class="actions">${btn("saveFiles","确认选择","primary")}</div>`);
  fileList();
}
function modelList() {
  if (!$("#modelQuery")) return;
  const q=$("#modelQuery").value.trim().toLowerCase();
  const d=form();
  $("#catalog").innerHTML=catalog.filter(id=>admitted(d,id)&&!d.models.includes(id)&&!recused(d,id)&&id.toLowerCase().includes(q)).slice(0,80).map(id=>
    btn("choose",esc(id)+(isCouncil(d)?`<small>${council.weightReferences[id]?"指定":""}权重 ${(council.performance(id).units/100).toFixed(2)}</small>`:icon("plus",15)),"picker",`data-id="${esc(id)}"`)).join("")||
    (isCouncil(d)?"<p>没有匹配的有权重模型。请检查完整 ID。</p>":"<p>也可直接输入完整的模型 ID。</p>");
}
async function chooseModels() {
  modal("添加模型",`<p>从 OpenRouter 列表中搜索，或手动填写模型 ID。最多选择 6 个。</p>
    <div class="line"><input id="modelQuery" aria-label="模型 ID" placeholder="provider/model" spellcheck="false">${btn("choose","添加","primary")}</div>
    <div id="catalog">正在读取模型列表…</div>`);
  if (!catalog.length) {
    try {catalog=(await api("models")).models;} catch {message("无法加载模型列表，可手动填写模型 ID");}
  }
  modelList();
}
let pendingExtras;
function extraList() {
  if (!$("#extraQuery")||!dialog.open) return;
  const d=form(), q=$("#extraQuery").value.trim().toLowerCase(), automatic=automaticModels(d);
  const matches=[...new Set([...pendingExtras,...catalog])].filter(id=>admitted(d,id)&&id.toLowerCase().includes(q));
  $("#catalog").innerHTML=matches.map(id=>{
    const status=recused(d,id)?"已回避":automatic.has(id)?"已在前 K 名":"";
    const selected=pendingExtras.has(id);
    return `<label class="extra-option"><input type="checkbox" data-extra-model="${esc(id)}"
      ${selected?"checked":status?"disabled":""}><span>${esc(id)}</span>${status?`<small>${status}</small>`:""}</label>`;
  }).join("")||(isCouncil(d)?"<p>没有匹配的有权重模型。请检查完整 ID。</p>":"<p>没有匹配的模型，也可以输入完整的模型 ID。</p>");
  $("#extraCount").textContent=`手选 ${pendingExtras.size} 个`;
}
async function chooseExtras() {
  const d=form();
  pendingExtras=new Set(d.extraModels);
  modal("追加模型",`<p>可跨搜索结果多选。${d.paidOnly?"当前仅限付费模型。":""}估价时核对可用性，重复模型只计一次。</p>
    <div class="line"><input id="extraQuery" type="search" aria-label="搜索追加模型" placeholder="搜索或输入 provider/model" spellcheck="false">${btn("addExtra","添加 ID","outline compact")}</div>
    <div id="catalog">正在读取模型列表…</div>
    <div class="line"><span class="small" id="extraCount" aria-live="polite">手选 ${pendingExtras.size} 个</span>
      <div class="grow"></div>${btn("close","取消","outline compact")}${btn("saveExtras",d.estimate?"应用并重新估价":"应用选择","primary compact")}</div>`);
  $("#extraQuery").focus();
  if (!catalog.length) {
    try {catalog=(await api("models")).models;}
    catch {if (dialog.open&&$("#extraQuery")) message("无法加载模型列表，可手动填写模型 ID");}
  }
  extraList();
}
async function setExtras(ids) {
  const d=form();
  if (!isTop(d)||!config.topExtras) throw Error("请在新版工作台启用 Top K");
  checkSeats(d,ids);
  const reprice=!!(d.estimate||d.pending);
  d.extraModels=ids;
  if (reprice) await estimateCost(d);
  else redraw();
}
const presets=[
  ["Python 单元测试","python -m unittest discover -v"],
  ["Python 语法检查","python -m compileall -q ."],
  ["Pytest","python -m pytest -q"],
  ["Node.js 测试","node --test"],
  ["npm 测试","npm test"]
];
let confirmedGroups=null;
function confirmRun() {
  const d=form(), models=activeModels(d), decision=d.kind==="decision", propose=d.kind==="proposals";
  confirmedGroups=decision?memberships(models):null;
  const direct=directAgent(d), advice=advisory(d), command=d.commandMode;
  modal(command?"确认发出本次命令":direct?"确认直接执行":advice?"确认征求意见":propose?"确认生成提案":decision?"确认发起表决":"确认发起评测",`<p class="${d.allModels?"warning":""}">${d.allModels?"全量模式包含收费模型，费用可能较高。":""}${d.jev?`通过 OpenRouter 召集 ${models.length} 席。`:`向 OpenRouter 的 ${models.length} 个模型计划发送 ${requestCount(d)} 次请求。${config.backoff?`计入限流重试，最多尝试 ${requestCount(d)*3} 次。`:""}`}请确认不含敏感信息。</p>
    ${config.constitution?.text?`<p>本次会一并发送已生效的宪法全文。</p>${authorityUI.snapshot(config.constitution.text)}`:""}
    ${canLimit(d)&&d.maxTokens?`<p>${command?"提案与讨论":"每个模型"}输出上限 · ${esc(d.maxTokens)} token / 次</p>`:""}
    ${d.jev?jevUI.confirm(d.jev,models,d.agent,{direct,advice,command,check:!!config.constitution?.text,priority:!!priorityUI}):""}
    ${propose?`<h3>提案主题和要求</h3><p>${esc(d.prompt)}</p><p>${esc(d.criteria)}</p><p>${isTop(d)?`${models.length} 个模型对应 ${models.length} 个倡议名额。`:""}本轮只生成提案。表决需另行确认。</p>`:
    d.statement?`${statementCard(d)}<p>${esc(d.criteria)}</p><p>${d.excludeAuthor?"发言模型回避。":"允许发言模型参与表决。"}发送原主题、背景、原文和表决要求，隐去发言模型名。</p>`:
    decision?`<h3>${d.source?"任务、完成标准、候选代码差异和各项测试通过情况":"议题与背景"}</h3><p>${esc(d.source?modelName(d.source.model):d.prompt)}</p><p>${esc(d.criteria)}</p>`:
    `<h3>任务描述、完成标准、测试命令及文件</h3>${d.files.length?`<pre>${esc(d.files.join("\n"))}</pre>`:""}
    ${config.autoCreate?"<p>模型可在项目内安排新文件和子目录，部署时统一确认。</p>":""}
    ${d.support.length?`<p>另有 ${d.support.length} 个文件仅在容器内使用。</p>`:""}`}
    ${decision?`<h3>${advice?"咨询":direct?"终选":"双多数表决"} · 本轮派系</h3><div class="party-chips">${partyChips(models,confirmedGroups)}</div>
      <p>${command?"每席独立提案，按倡议者权重逐份讨论和投票。只有实现提案参与表决。":advice?"议会只能提供建议，最终决定权在你。":direct?"需求不表决。议员方案按双多数终选，超出否决阈值的方案停止。":"全院和派系分别计票，分歧或平票时由你处理。"}</p>`:""}
    ${d.agent?`<h3>文件夹 Agent · ${command?priorityUI?"自动执行最高分提案":"通过后等待下令":direct?"确认后直接执行":advice?"本次仅咨询":d.jev?"授权通过后自动执行":"本次仅表决"}</h3>${agentUI.scope(d.agent,config.root)}
      <p>议员会收到任务、相对目录、${d.agent.access==="folder"?"文件夹访问方式":"授权文件名"}和测试命令。${command?priorityUI?"确定第一名后将按上述范围向全院发送授权文件，自动在独立副本实现并运行指定测试。匿名结果经逐案表决和排序，第一名进入写入预览。":"本次仅征集方案和讨论表决。提案通过后，需你另行下令才会发送文件正文、执行和测试。":advice?"除非你选择继续，否则不会发送文件正文或启动执行。":d.jev?`${direct?"确认后":"双多数通过且未触发质疑后"}，各席在独立副本中按需读取授权源码，执行指定测试。匿名差异和测试通过情况将交全院逐案表决，${priorityUI?"通过方案再按票权排序，第一名":"首个通过的方案"}进入待确认预览。`:"通过后另行确认全院执行与终选。"}</p>`:""}
    ${isTop(d)?priceSummary(d.estimate):`<details ${d.allModels?"":"open"}><summary>所选模型（${models.length}）</summary><pre>${esc(models.join("\n"))}</pre></details>`}
    ${retryNote()}<p>${!isTop(d)&&d.voting&&models.length>1?"匿名投票时会分享候选差异和测试通过情况。":""}本次不会写入代码区。</p>
    <div class="actions">${btn("close","取消","outline")}${btn("submit",command?priorityUI?"确认排序并授权沙箱执行":"确认征集提案并表决":direct?"确认直接执行":advice?"仅征求意见":d.jev&&d.agent?"确认表决并授权自动执行":d.allModels||isTop(d)?`确认调用 ${models.length} 个模型`:"确认运行","primary")}</div>`);
}
async function start(data=payload(form()),groups=null,revision=null) {
  if (submitting) return;
  checkSeats(data.retryOf?current.task:data,data.models||[]);
  submitting=true;
  dialog.close();
  const launch=$('[data-act="start"]');
  if (launch) launch.disabled=true;
  try {
    if ((data.agent||data.jev)&&!data.demo) data.agentGroups=groups;
    if (data.jev&&data.agent&&!data.demo&&!data.presidentMode&&(!data.commandMode||config.priorityRanking)) data.autoExecute=true;
    const result=await api("runs",data);
    if (result.task.kind==="decision") {
      const previous=data.retryOf?stored("session."+data.retryOf,null):null;
      const roster=council.affiliations(result.task.models,groups||previous?.groups||partyNames());
      persist("session."+result.id,{groups:roster,previous:revision});
      if (revision) {
        const original=stored("session."+revision,null);
        if (original) persist("session."+revision,{...original,next:result.id});
      }
    }
    if (data.retryOf) retryParents.set(result.id,data.retryOf);
    if (result.task.kind==="proposals"&&!isTop(result.task)) {
      const limit=data.retryOf?(current?.task.topK?current.task.models.length:limitFor(data.retryOf)):limitFor("default");
      saveLimit(result.id,limit);
    }
    config.history=await api("runs");
    follow(result);
  } finally {if (launch) launch.disabled=false;submitting=false;}
}
function selectedRow() {
  return current.rows.find(r=>r.model===(focused||current.recommended));
}
async function submitAgent(button,apply,decision) {
  const {id,preview}=button.dataset;
  if (current?.id!==id||!current.execution) throw Error("请重新打开原决议");
  button.disabled=true;
  const updated=await api("agent",{id,action:decision||(apply?"apply":"start"),confirm:true,previewId:preview});
  if (current?.id!==id) return;
  dialog.close();
  config.history=await api("runs");
  if (current?.id===id) follow(updated);
}
function confirmDeploy() {
  const row=selectedRow();
  const failed=row.tests.filter(t=>!t.passed);
  modal("确认部署",`<p>即将把 <b>${esc(modelName(row.model))}</b> 的改动写入本地代码区。请先核对代码差异。</p>
    <code>${esc(config.root)}</code>
    <pre>${esc(row.paths.map(f=>(current.task.files.includes(f)?"修改  ":"新建  ")+f).join("\n"))}</pre>
    ${failed.length?`<p class="warning">以下测试未通过：${esc(failed.map(t=>t.name).join("、"))}</p>`:""}
    <p>保存后会替换以上文件的内容。不会提交 Git 或发布到远程环境。</p>
    <div class="actions">${btn("close","取消","outline")}${btn("confirm",icon("upload",16)+"确认写入","primary")}</div>`);
}

document.addEventListener("change",e=>{
  if (e.target.id!=="sponsors") return;
  if (isTop(page==="run"?current.task:motion)) return;
  const id=page==="run"?current.id:"default", value=e.target.valueAsNumber;
  if (!e.target.validity.valid||!Number.isSafeInteger(value)||value<1) {
    e.target.value=Math.min(limitFor(id),Number(e.target.max)||Infinity);
    message("请填写有效的倡议人数");
    return;
  }
  saveLimit(id,value);
  if (page==="run") showProposals();
});
document.addEventListener("input",e=>{
  const {id,value,dataset}=e.target;
  if (id==="presidentMode") {
    motion.presidentMode=e.target.checked;
    if (!motion.agent&&!motion.revision) {
      // Keep the saved charter separate from a new consultation until the user edits it.
      if (motion.presidentMode&&motion.prompt===config.constitution.text) motion.prompt="";
      if (!motion.presidentMode&&!motion.prompt) motion.prompt=config.constitution.text;
    }
    resetEstimate(motion);
    redraw();
    return;
  }
  if (id==="minorityEnabled") {
    if (e.target.checked) motion.jev.minority={...config.minorityResearch};
    else delete motion.jev.minority;
    resetEstimate(motion);
    redraw();
    return;
  }
  if (dataset.minority) {
    motion.jev.minority[dataset.minority]=e.target.valueAsNumber;
    resetEstimate(motion);
    $("#minorityHint").textContent=jev.minorityHint(activeModels(motion).length,motion.jev.minority);
    return;
  }
  if (dataset.jev) {
    motion.jev[dataset.jev]=e.target.type==="number"?e.target.valueAsNumber:value;
    resetEstimate(motion);
    return;
  }
  if (dataset.goal) {
    motion.jev.goals??={};
    motion.jev.goals[dataset.goal]=value;
    return;
  }
  if (id==="extraQuery") {extraList();return;}
  if (dataset.extraModel) {
    const model=dataset.extraModel;
    if (e.target.checked) pendingExtras.add(model);
    else pendingExtras.delete(model);
    $("#extraCount").textContent=`手选 ${pendingExtras.size} 个`;
    return;
  }
  if (id==="groupSearch") renderRoster();
  if (id==="judgeModel"||id==="newOnly") {
    judgeQuote=null;
    if (!judging) $("#judgeDetails").textContent="";
  }
  if (id==="prompt"||id==="criteria") draft[id]=value;
  if (id==="question") motion.prompt=value;
  if (id==="background") motion.criteria=value;
  if ((id==="question"||id==="background")&&motion.revision&&$("#revisionSize")) $("#revisionSize").textContent=revisionSize();
  if (id==="agentAttach") {
    if (e.target.checked) motion.agent=agent.blank(config.folderAccess);
    else delete motion.agent;
    resetEstimate(motion);
    redraw();
    return;
  }
  if (["agentFolder","agentAccess","agentChecks","agentSteps","agentTokens"].includes(id)) {
    const plan=motion.agent;
    if (id==="agentFolder") agent.changeFolder(plan,value);
    if (id==="agentAccess") agent.changeAccess(plan,value);
    if (id==="agentChecks") plan.checks=value.split(/\r?\n/).map(v=>v.trim()).filter(Boolean);
    if (id==="agentSteps") plan.steps=value===""?"":Number(value);
    if (id==="agentTokens") {
      plan.maxTokens=value===""?"":Number(value);
      if (directAgent(motion)&&$("#priceLimit")) $("#priceLimit").textContent=value;
    }
    resetEstimate(motion);
    if (id==="agentFolder"||id==="agentAccess") redraw();
    return;
  }
  if (id==="excludeAuthor") {
    motion.excludeAuthor=e.target.checked;
    resetEstimate(motion);
    redraw();
    return;
  }
  if (id==="allModels") toggleAll(e.target.checked);
  if (id==="cheapModels"||id==="performanceModels") {
    const performance=id==="performanceModels";
    if (!config.pricing||(performance&&!config.performanceTopK)) {
      e.target.checked=false;legacyNotice(performance);return;
    }
    const d=form();
    if (e.target.checked) selectTop(d,performance?"performance":"price");
    else clearTop(d);
    redraw();
    return;
  }
  if (id==="topK"||(id==="sponsors"&&page==="council"&&isTop(motion))) {
    const d=form();
    d.topK=value===""?"":Number(value);
    if (d.kind==="proposals"&&!activeExtras(d).length) $(id==="topK"?"#sponsors":"#topK").value=value;
    resetEstimate(d);
    return;
  }
  if (id==="maxTokens") {
    form().maxTokens=value===""?"":Number(value);
    if ($("#priceLimit")) $("#priceLimit").textContent=value;
  }
  if (id==="paidOnly") form().paidOnly=e.target.checked;
  if (["maxTokens","paidOnly","question","background","prompt","criteria"].includes(id)||dataset.check) {
    resetEstimate(form());
  }
  if (id==="fileQuery") fileList();
  if (id==="modelQuery") modelList();
  if (dataset.path) value?fileSelection.set(dataset.path,value):fileSelection.delete(dataset.path);
  if (dataset.check) draft.checks[dataset.index][dataset.check]=value;
});
function redraw() {
  const pos=window.scrollY;
  if(page==="council") motionEditor(); else editor();
  window.scrollTo(0,pos);
}
let otherDraft=null;
document.addEventListener("click",async e=>{
  const el=e.target.closest("[data-act]");
  if (!e.target.closest("#sidebar")) document.body.classList.remove("menu-open");
  if (!el) return;
  const {act,id,index}=el.dataset;
  document.body.classList.toggle("menu-open",act==="menu"&&!document.body.classList.contains("menu-open"));
  try {
    switch(act) {
      case "menu": break;
      case "explore":explorer.open();break;
      case "inspectRun":explorer.open(current);break;
      case "explorer":explorer.action(el);break;
      case "solve":meeting();await stepEditor();break;
      case "debate":meeting();break;
      case "new": editor();break;
      case "council":motionEditor();break;
      case "steps":await stepEditor();break;
      case "stepAgain":await stepEditor(current.task);break;
      case "stepResolve":{
        const runId=current.id;
        const resolved=await api("step-resolution",{id:runId,source:id,confirm:true});
        if(page==="run"&&current.id===runId) {current=resolved;showResults();}
        break;
      }
      case "stepHigh":
      case "stepLow":
      case "stepClear":{
        const options=document.querySelectorAll("#stepChoices input");
        options.forEach((el,i)=>{el.checked=act==="stepHigh"?i<5:act==="stepLow"&&i>=options.length-30;});
        $("#stepChoices").onchange();
        break;
      }
      case "stepRun":{
        const models=Array.from(document.querySelectorAll("#stepChoices input:checked"),e=>e.value);
        const prompt=$("#stepPrompt").value.trim();
        if (!prompt||models.length<2||models.length>100) throw Error("请填写问题并选择 2 至 100 名议员");
        if (!config.key) throw Error("请在工作台设置中配置 OpenRouter 密钥");
        if (!dialog.querySelectorAll("input[type=number]").length || dialog.querySelector("input:invalid"))
          throw Error("请检查步数、预算、输出上限和否决率");
        await start({kind:"steps",prompt,models,planner:id,confirm:true,agentGroups:memberships(models),
          ...stepUI.settings($,Number($("#stepCount").value)),
          k:Number($("#stepCount").value),budget:$("#stepBudget").value,maxTokens:Number($("#stepTokens").value),
          vetoPercent:Number($("#stepVeto").value),constitutionRevision:config.constitution.revision});
        break;
      }
      case "agent":agentMeeting();break;
      case "command":agentMeeting(null,true);break;
      case "agentSample":await start({kind:"decision",demo:true,agent:{},commandMode:motion.commandMode,presidentMode:advisory(motion),jev:motion.jev&&jev.selection(motion.jev,[])});break;
      case "constitution":
        decisionDraft=null;
        config.constitution=await api("constitution");
        meeting();break;
      case "saveConstitution":
        if (authority.route(motion)!=="constitution") break;
        await saveConstitution();break;
      case "resetConstitution":motion.prompt=config.constitution.text;redraw();break;
      case "clearConstitution":
        modal("清空项目宪法",`<p>后续任务将不再使用这些需求。已发起的任务仍保留原版本。</p><div class="actions">${btn("close","取消","outline")}${btn("confirmClear","确认清空","primary")}</div>`);break;
      case "confirmClear":await saveConstitution(true);break;
      case "adoptAdvice":
        modal("将需求设为项目宪法",`<p>采用下列完整需求，替换当前宪法。议员发言和投票不写入宪法。</p><p class="verbatim">${esc(current.task.prompt)}</p>
          <div class="actions">${btn("close","取消","outline")}${btn("confirmAdvice","确认采用","primary",`data-id="${current.id}"`)}</div>`);break;
      case "confirmAdvice":await respondToAdvice(id,"adopt");break;
      case "dismissAdvice":await respondToAdvice(current.id,"dismiss");break;
      case "agentRefresh":{
        const d=motion;
        await refreshProject();
        if (page!=="council"||motion!==d) break;
        if (!config.folders.includes(d.agent.folder)) {
          agent.changeFolder(d.agent,"");
          message("原目录不可用，已清空授权，请重新选择目标文件夹");
        }
        resetEstimate(d);
        redraw();break;
      }
      case "agentResolve":modal("终选裁决",agentUI.resolution(current));break;
      case "agentRule":{
        if (current?.id!==id) throw Error("请重新打开原决议");
        const choice=$("#finalChoice").value, reason=$("#finalReason").value.trim();
        if (!choice||!reason) throw Error("请选择裁决结果并填写理由");
        el.disabled=true;
        const updated=await api("agent",{id,action:"resolve",choice,reason,confirm:true});
        if (current?.id!==id) break;
        dialog.close();
        follow(updated);
        config.history=await api("runs");
        navigation();
        break;
      }
      case "rankReview":
        if (priorityUI&&current?.state==="finished") modal("处理优先级排名",priorityUI.confirm(current,id));
        break;
      case "rankConfirm":{
        if (current?.id!==id) throw Error("任务已切换，请重新核对排名");
        const {action,stage}=el.dataset, choice=$("#priorityChoice")?.value;
        if (action==="chooseRank"&&!choice) throw Error("请选择并列第一的方案");
        el.disabled=true;
        const updated=await api("agent",{id,stage,action,choice,confirm:true});
        if (current?.id!==id) break;
        dialog.close();
        follow(updated);
        config.history=await api("runs");
        navigation();
        break;
      }
      case "commandRecheck":
        if (!config.key) {settings();break;}
        if (current?.command?.canRecheck) modal("重试宪法核对",commandUI.recheck(current));
        break;
      case "confirmRecheck":await submitAgent(el,false,"recheck");break;
      case "commandException":case "commandDismiss":
        modal(act==="commandException"?"仅本次命令例外":"停止本次命令",commandUI.confirm(current,act==="commandException"));break;
      case "confirmException":case "confirmDismiss":
        await submitAgent(el,false,act==="confirmException"?"exception":"dismiss");break;
      case "agentStart":case "agentApply":{
        const apply=act==="agentApply";
        if (!apply) checkSeats(current.task,current.task.models);
        if (!apply&&!current.task.demo&&!config.key) {settings();break;}
        modal(apply?"确认目标文件夹与差异":current.command?"下令执行获选提案":"启动议会执行与终选",agentUI.confirm(current,config.root,apply));
        break;
      }
      case "agentWrite":case "agentExecute":await submitAgent(el,act==="agentWrite");break;
      case "independent":decisionDraft=null;meeting();break;
      case "direct":meeting();break;
      case "propose":meeting(true);break;
      case "statement":statementVote(el.dataset.type,id);break;
      case "nextProposal":await nextProposal();break;
      case "scanLimits":el.disabled=true;await scanLimits();break;
      case "retryLimited":retryDialog();break;
      case "sendRetry":await sendRetry(id);break;
      case "sampleProposals":await start({kind:"proposals",demo:true});break;
      case "proposal":onProposal();break;
      case "parties":await partySettings();break;
      case "judgePrice":await estimateJudge();break;
      case "judgeRun":await runJudge();break;
      case "importParties":{
        let names;
        try {names=JSON.parse($("#rosterCopy").value);}
        catch {throw Error("请粘贴完整的派系名单");}
        if (judging) throw Error("请等待判别结束");
        saveRoster(names);break;
      }
      case "ruling":rulingDialog();break;
      case "rule":await recordRuling(id);break;
      case "reconsider":reconsider();break;
      case "presetLimit":{
        const input=$("#maxTokens");
        input.value=id;
        input.dispatchEvent(new Event("input",{bubbles:true}));
        break;
      }
      case "reviseLimit":
      case "editLimit":{
        if (act==="reviseLimit") reconsider();
        const input=$(directAgent(form())?"#agentTokens":"#maxTokens");
        input.scrollIntoView({block:"center"});
        input.focus();
        input.select();
        break;
      }
      case "inspectGroups":{
        const panel=$(".party-breakdown");
        panel.querySelectorAll("details").forEach(item=>{item.open=true;});
        panel.scrollIntoView({block:"start"});break;
      }
      case "locateSeat":
        locateSeat(id);
        $("#assembly .seat-inspector").scrollIntoView({block:"center"});break;
      case "backSource":await sourceRun();break;
      case "sample":await start({kind:"decision",demo:true,presidentMode:advisory(motion),jev:motion.jev&&jev.selection(motion.jev,[])});break;
      case "estimate":{
        const d=form();
        if (d.agent) agent.validate(d.agent);
        if (!Number.isSafeInteger(d.topK)||d.topK<1) throw Error("K 须为正整数");
        validateLimit();
        await estimateCost(d);break;
      }
      case "roster":modal("全量模型名单",`<p>已选 ${activeModels(form()).length} 个模型</p><pre>${esc(activeModels(form()).join("\n"))}</pre>`);break;
      case "cancel":
        el.disabled=true;
        await api("cancel",{id:current.id});
        message("已停止排队，已发送的请求仍可能产生费用");
        break;
      case "history": config.history=await api("runs");historyPage();break;
      case "open": follow(await api("runs/"+id)); break;
      case "reuse":
        draft=structuredClone(current.task);
        delete draft.new;
        if (draft.allModels) {draft.catalog=draft.models;draft.models=[];}
        if (isTop(draft)) {delete draft.estimate;draft.models=[];draft.voting=true;}
        otherDraft=null;editor();break;
      case "close": dialog.close();break;
      case "live": case "demo":
        if ((act==="demo")!==draft.demo) {
          [draft,otherDraft]=[otherDraft||initDraft(act==="demo"),draft];
          editor();
        }
        break;
      case "settings": settings();break;
      case "help": help();break;
      case "recheck": await checkDocker();settings();break;
      case "saveKey": case "clearKey": {
        const key=act==="clearKey"?"":$("#apiKey").value.trim();
        if (!key && act==="saveKey") throw Error("请输入 API 密钥");
        config.key=(await api("key",{key})).key;
        dialog.close();
        $("#apiKey").value="";
        navigation();
        message(config.key?"密钥已保存到本次服务进程":"已从本次服务进程清除密钥");
        break;
      }
      case "preset":
        modal("添加测试预设",`<p>请选择镜像中已安装的测试工具。添加后可编辑命令。</p>${presets.map(([name,cmd],i)=>btn("pickTest",`<span>${esc(name)}</span><code>${esc(cmd)}</code>`,"picker",`data-index="${i}"`)).join("")}`);
        break;
      case "pickTest": case "addTest":{
        if (draft.checks.length>=8) throw Error("最多 8 项测试");
        const [name,command]=presets[index]||["",""];
        if (command&&draft.checks.some(t=>t.command===command)) throw Error("已添加此预设");
        resetEstimate(draft);
        draft.checks.push({name,command});
        dialog.close();redraw();break;
      }
      case "removeTest": resetEstimate(draft);draft.checks.splice(Number(index),1);redraw();break;
      case "vote":draft.voting=!draft.voting;redraw();break;
      case "files":case "agentFiles":await files();break;
      case "supportAll":
        $("#files").querySelectorAll("select").forEach(s=>{
          if (!s.value) fileSelection.set(s.dataset.path,"local");
        });
        fileList();break;
      case "supportClear":
        for (const [path,v] of fileSelection) if (v==="local") fileSelection.delete(path);
        fileList();break;
      case "saveFiles":
        if (fileTarget!==(form().agent||form())) throw Error("请重新选择文件");
        resetEstimate(form());
        fileTarget.files=[...fileSelection.keys()].filter(f=>fileSelection.get(f)!=="local");
        fileTarget.support=[...fileSelection.keys()].filter(f=>fileSelection.get(f)==="local");
        fileTarget.editable=fileTarget.files.filter(f=>fileSelection.get(f)==="write");
        dialog.close();redraw();break;
      case "models":await chooseModels();break;
      case "extras":await chooseExtras();break;
      case "addExtra": {
        const input=$("#extraQuery"), model=input.value.trim();
        if (!/^~?[\w.-]+\/[\w./:+~-]+$/.test(model)) throw Error("请输入完整的模型 ID");
        checkSeats(form(),[model]);
        if (recused(form(),model)) throw Error("发言模型已回避，取消回避后可添加");
        if (automaticModels(form()).has(model)) throw Error("已在前 K 名，无需追加");
        if (pendingExtras.has(model)) throw Error("该模型已添加");
        pendingExtras.add(model);
        input.value="";
        extraList();
        input.focus();
        break;
      }
      case "saveExtras":
        dialog.close();
        await setExtras([...pendingExtras]);break;
      case "removeExtra":await setExtras(form().extraModels.filter(model=>model!==id));break;
      case "clearExtras":await setExtras([]);break;
      case "choose": {
        const model=id||$("#modelQuery").value.trim();
        if (!/^~?[\w.-]+\/[\w./:+~-]+$/.test(model)) throw Error("请输入完整的模型 ID");
        checkSeats(form(),[model]);
        if (recused(form(),model)) throw Error("发言模型已回避，取消回避后可添加");
        if (form().models.includes(model)) throw Error("该模型已添加");
        if (activeModels(form()).length>=6) throw Error("手动选择最多 6 个模型");
        if (form().models.length>=6) form().models=activeModels(form());
        form().models.push(model);
        dialog.close();redraw();break;
      }
      case "model":
        if (form().models.includes(id)) form().models=form().models.filter(m=>m!==id);
        else form().models.push(id);
        redraw();break;
      case "start":
        validateLimit();
        if (form().jev&&[...document.querySelectorAll("[data-jev],[data-minority]")].some(input=>!input.reportValidity())) break;
        if (page==="council"&&motion.kind==="proposals"&&!$("#sponsors").reportValidity()) break;
        if (!activeModels(form()).length) throw Error("请至少选择一个模型");
        if (form().demo) {await start();break;}
        if (page==="council") {
          if (!motion.prompt.trim()) throw Error(motion.kind==="proposals"?"请输入提案主题":"请输入表决议题");
          if (motion.agent) agent.validate(motion.agent);
          if (!config.key) {settings();break;}
          confirmRun();break;
        }
        if (!draft.prompt.trim()) throw Error("请填写任务描述");
        if (!config.autoCreate&&!draft.editable.length) {
          modal("自动新建文件",'<p>当前端口沿用旧版评测服务。<a href="http://127.0.0.1:8771/" target="_blank" rel="noopener">在 8771 工作台自动新建文件 ↗</a></p>');
          break;
        }
        if (!draft.checks.length||draft.checks.some(c=>!c.name.trim()||!c.command.trim())) throw Error("请补充测试名称和命令");
        if (!config.key) {settings();break;}
        confirmRun();break;
      case "submit":
        if (isTop(form()) && !activeModels(form()).length) {
          dialog.close();
          throw Error("估价已失效，请重新估价并确认");
        }
        await start(payload(form()),confirmedGroups,form().revision);break;
      case "focus":{
        const runId=current.id;
        if (compactRun(current.task)) {
          const updated=await api("runs/"+runId+"?model="+encodeURIComponent(id));
          if (current?.id!==runId) break;
          current=updated;
        }
        focused=id;showResults();break;
      }
      case "tab":selectedTab=id;showResults();break;
      case "deploy":confirmDeploy();break;
      case "confirm":
        el.disabled=true;
        current=await api("deploy",{id:current.id,model:selectedRow().model,confirm:true});
        dialog.close();showResults();
        config.history=await api("runs");
        navigation();
        window.scrollTo(0,0);
        break;
    }
  } catch(err) {
    el.disabled=false;
    message(err.message);
  }
});
dialog.addEventListener("close",()=>{
  if ($("#apiKey")) $("#apiKey").value="";
  document.body.append($("#notice"));
});
async function route() {
  const active=config.history.find(r=>activeState(r.state));
  const requested=config.history.find(r=>location.hash==="#run/"+r.id);
  // These entry points preselect a strategy only. Estimates and runs need a user action.
  const mode=config.performanceTopK&&location.hash.endsWith("/performance")?"performance":
    config.pricing&&location.hash.endsWith("/price")?"price":null;
  const target=mode?location.hash.slice(0,-mode.length-1):location.hash;
  if (requested) follow(await api("runs/"+requested.id));
  else if (explorer&&/^#explorer(\/|$)/.test(target)) {
    const [,lang,id]=target.split("/");
    const run=config.history.find(r=>r.id===id&&r.kind==="steps"&&!activeState(r.state));
    const saved=run?await api("runs/"+run.id):null;
    if (saved&&!saved.steps?.chambers?.[0]?.rounds?.length) follow(saved);
    else if (id&&!saved) historyPage();
    else explorer.open(saved,lang);
  }
  else if (stepUI&&target==="#steps") {meeting();await stepEditor();}
  else if (location.hash==="#history") historyPage();
  else if (commandUI&&target==="#command") agentMeeting(mode,true);
  else if (config.agent&&target==="#agent") agentMeeting(mode);
  else if (config.proposals && target==="#proposals") meeting(true,mode);
  else if (config.council && target==="#council") meeting(false,mode);
  else if (mode && target==="#code") {
    if (draft.demo) [draft,otherDraft]=[otherDraft||initDraft(false),draft];
    selectTop(draft,mode);
    editor();
  }
  else if (target==="#code") editor();
  else if (active) follow(await api("runs/"+active.id));
  else if (explorer&&!location.hash&&!config.history.length) explorer.open();
  else editor();
}
async function boot() {
  config=await api("config");
  if (config.sessionExplorer) {
    const sheet=document.createElement("link");
    sheet.rel="stylesheet";
    sheet.href="/explorer.css";
    document.head.append(sheet);
    explorer=(await import("/explorer.js")).createExplorer({$,esc,btn,icon,changePage});
  }
  if (config.council) council=await import("/council.js");
  if (config.multiStep) stepUI=(await import("/steps.js")).views({esc,btn,status,stopButton,modelName,
    splitIdentities:config.splitIdentities,stepEvidence:config.stepEvidence,stepTokenRecovery:config.stepTokenRecovery});
  if (config.constitution) {
    authority=await import("/authority.js");
    authorityUI=authority.views({esc,btn,icon});
  }
  if (config.jev) {
    jev=await import("/jev.js");
    jevUI=jev.views({esc,btn,modelName,parties:council.parties,weight:council.performance});
  }
  if (config.agent) {
    agent=await import("/agent.js");
    agentUI=agent.views({esc,btn,icon,parties:council.parties});
  }
  if (config.priorityRanking) {
    const priority=await import("/priority.js");
    priorityUI=priority.views({esc,btn,modelName});
  }
  if (config.commandMode) {
    const command=await import("/command.js");
    commandUI=command.views({esc,btn,modelName,weight:council.performance});
  }
  draft=initDraft(Boolean(config.demo));
  await route();
  window.addEventListener("hashchange",async()=>{
    try {
      if (dialog.open) dialog.close();
      config.history=await api("runs");
      await route();
    } catch (e) {message(e.message);}
  });
  checkDocker();
}
boot().catch(e=>$("#app").textContent=e.message);
