import replay from "./replay.js";
import {snapshot, ranked} from "./session.js";

const count=n=>n.toLocaleString("en-US");
const usd=n=>"$"+n.toFixed(4);
const pad=n=>String(n).padStart(2,"0");
const colors={"+":"#5de6ab","-":"#ff7a83",".":"#505661"};
const pretty=id=>id.split("/").pop().replace(/-instruct.*$|-(?:it|2512)$/,"")
  .replace(/^gpt-oss-(\d+)b/,"GPT-OSS-$1B").replace(/^gpt-/,"GPT-")
  .replace(/^glm-/,"GLM-").replace(/^(llama|gemma|phi|granite|qwen|ministral|mistral|minimax|inkling)/,m=>m[0].toUpperCase()+m.slice(1))
  .replace(/-(mini|nano|flash|plus|small)$/i,(_,s)=>" "+s[0].toUpperCase()+s.slice(1));

export function createExplorer({$,esc,btn,icon,changePage}) {
  let language=navigator.language.startsWith("zh")?"zh":"en", id, data, tab, branch, round, index, seat, endpoint;
  const t=(en,zh)=>language==="zh"?zh:en;
  const lang=()=>t("en","zh-CN");
  const hash=()=>"#explorer/"+language+(id?"/"+id:"");
  const control=(key,html,cls="",extra="")=>btn("explorer",html,cls,`data-key="${key}" ${extra}`);
  const name=i=>esc(pretty(data.names[i]));
  const title=i=>esc(data.names[i]);
  const label=c=>c.parent?c.id.replace("fork_",t("Fork ","分支 ")):t("Main chamber","主议会");
  const step=n=>t("Step "+n,"第 "+n+" 步");
  const vote=v=>({"+":t("Yes","通过"),"-":t("No","否决"),".":t("No ballot","无票")}[v]);
  const check=s=>s==="pass"?t("Passed","通过"):s==="fail"?t("Failed","未通过"):t("Unknown","未判定");
  const badge=s=>`<span class="x-badge ${s==="pass"?"positive":s==="fail"?"negative":""}">${icon(s==="pass"?"check":s==="fail"?"close":"history",13)}${check(s)}</span>`;
  const entry=(act,img,str,cls="")=>btn(act,icon(img,17)+str,cls);

  function navigation() {
    const area=t("Workspace","工作台"), view=t("Session explorer","会话总览");
    $("#sidebar").innerHTML=`<div class="wordmark"><img src="/logo.svg" alt="">Parliament</div>
      <nav><div class="x-over">${area}</div>
        ${entry("explore","orbit",view,"active")}
        ${entry("history","history",t("Run history","任务记录"))}
        <div class="x-over">${t("Tools","工具")}</div>
        ${entry("solve","split",t("Multi-step solve","多步求解"))}
        ${entry("debate","vote",t("Model council","模型议会"))}
        ${entry("command","terminal",t("Command mode","命令模式"))}
        ${entry("agent","folder",t("Folder agent","文件夹 Agent"))}
        ${entry("new","code",t("Code evaluation","代码评测"))}
      </nav>
      <footer>${entry("help","book",t("Guide","使用指南"))}
        ${entry("settings","settings",t("Settings","工作台设置"))}
        <div class="x-local"><i></i>${t("Local server","本地服务")}<span>${esc(location.port)}</span></div>
      </footer>`;
    $("#top").innerHTML=`${btn("menu",icon("menu"),"mobile",'aria-label="'+t("Menu","菜单")+'"')}
      <span class="mobile mini"><img src="/logo.svg" alt="">Parliament</span>
      <span class="crumb">${area} ${icon("chevron",13)}</span><b>${view}</b><div class="grow"></div>
      ${control("language",icon("globe",16)+t("中文","English"))}
      <span class="x-sep"></span>${entry("settings","key",t("API settings","API 设置"))}`;
  }

  function open(run,locale) {
    if (locale==="en"||locale==="zh") language=locale;
    id=run?.id;
    data=run?snapshot(run):replay;
    changePage("explorer");
    choose(data.branches[0]);
  }

  function choose(c,r=c.rounds.at(-1)) {
    branch=c;
    endpoint=null;
    round=r;
    tab="chamber";
    seat=null;
    index=0;
    render();
  }

  function seatMap(p) {
    const n=p.votes.length;
    const sizes=n<=18?[n]:n<=36?[Math.round(n*.4),n-Math.round(n*.4)]:
      n<=60?[Math.floor(n*.24),Math.floor(n*.33),n-Math.floor(n*.24)-Math.floor(n*.33)]:
        [Math.floor(n*.16),Math.floor(n*.22),Math.floor(n*.28),n-Math.floor(n*.16)-Math.floor(n*.22)-Math.floor(n*.28)];
    const radii=sizes.map((_,i)=>sizes.length===1?137:102+i*60/(sizes.length-1));
    const dot=Math.min(15,24/sizes.length,Math.PI*162/sizes.at(-1)*.77);
    let start=0;
    const rings=sizes.map((size,k)=>{
      const radius=radii[k];
      const points=Array.from({length:size},(_,i)=>{
        const j=start+i, angle=(i+.5)*Math.PI*2/size;
        const v=p.votes[j], member=branch.members[j];
        const desc=`${title(member)} · ${vote(v)}`;
        return `<g transform="translate(${radius*Math.sin(angle)} ${-radius*Math.cos(angle)})"
            role="button" tabindex="0" aria-pressed="${seat===j}" aria-label="${desc}" data-act="explorer" data-key="seat-${j}">
          <title>${desc}</title><circle r="${dot+4}" fill="${colors[v]}" opacity=".09"/>
          <circle class="x-disc" r="${dot}" fill="${colors[v]}" stroke="${colors[v]}"/>
          ${dot>8?`<text text-anchor="middle" y="3.5" font-size="10.5" font-weight="600" fill="${v==="."?"#e0e3eb":"#122226"}">${pad(member+1)}</text>`:""}</g>`;
      }).join("");
      start+=size;
      return `<circle r="${radius}" fill="none" stroke="#353b47"/>${points}`;
    }).join("");
    const j=seat, weight=round.weights[j];
    return `<div class="x-map"><svg viewBox="-202 -202 404 404" aria-label="${t("Ballots by seat","逐席选票")}">
      <circle r="190" stroke="#4f5663" stroke-width="6" stroke-dasharray="1 8.95" fill="none"/>
      <circle r="78" stroke="#363c47" stroke-dasharray="3 5" fill="#13171c"/>
      ${rings}
      <text text-anchor="middle" fill="#f6f8fd" y="5" font-size="36" font-weight="600" letter-spacing="-1.6">${p.percent}</text>
      <text text-anchor="middle" y="30" fill="#a8afbc" font-size="11" font-weight="600" letter-spacing="1.6">${t("YES VOTES","同意率")}</text>
      </svg></div>
      <div class="x-legend">${["+", "-", "."].map((v,i)=>`<span><i class="x-dot v${i}"></i>${vote(v)} <b>${[p.yes,p.no,p.missing][i]}</b></span>`).join("")}</div>
      <div class="x-focus">${seat===null?icon("seats",16)+t("Select a seat to inspect its vote and weight","选择议席查看投票与权重"):
        `<b title="${title(branch.members[j])}">#${pad(branch.members[j]+1)} ${name(branch.members[j])}</b> · ${vote(p.votes[j])} · ${t("Weight","权重")} ${weight==null?"—":(weight/100).toFixed(2)}`}</div>`;
  }

  function voting() {
    const proposals=round?ranked(round):[];
    const focus=proposals[index];
    const selector=`${endpoint?`<div class="x-origin">${esc(label(endpoint))} · ${t("Final-step fork. Showing the original proposal and its ballots.","末步直接成立分支，以下显示原提案及其选票。")}</div>`:""}
      <div class="x-controls">${control("branches",icon("fork",16)+esc(label(branch))+icon("chevron",13),"x-pick")}
      <div class="x-steps">${branch.rounds.map((r,i)=>control("round-"+i,step(r.step),r===round?"chosen":"")).join("")}</div></div>`;
    if (!focus) return selector+`<div class="x-card x-empty">${t("No proposals were recorded for this step.","这一步没有记录提案。")}</div>`;
    const rows=proposals.map((p,i)=>{
      const who=title(p.author);
      const bar=`<svg width="72" height="4" viewBox="0 0 100 4" preserveAspectRatio="none" aria-hidden="true">
        <rect width="100" height="4" fill="#424750"/><rect width="${100*(p.yes+p.no)/p.votes.length}" height="4" fill="${colors["-"]}"/>
        <rect width="${100*p.yes/p.votes.length}" height="4" fill="${colors["+"]}"/></svg>`;
      return control("proposal-"+i,`<span class="x-model"><span class="x-id">${pad(p.author+1)}</span>
        <b>${name(p.author)}</b>${p.selected?icon("shield",16):""}</span>
        <span class="x-score">${bar}<span>${p.yes} <em>/</em> ${p.no}</span></span> ${badge(p.check)}`,
        "x-row"+(index===i?" chosen":""),`title="${who}" aria-pressed="${index===i}"`);
    }).join("");
    const result=focus.selected&&focus.recovered?t("Verification overruled the vote","核验结果优先于表决"):
      focus.selected?t("Selected proposal","已选提案"):focus.recovered?t("Reinstated after verification","核验后恢复候选资格"):t("Proposal details","提案详情");
    const note=focus.recovered?t("This proposal lost the vote and passed the objective check.","提案在表决中落选，随后通过客观核验。"):
      t("Objective check","客观核验")+" · "+check(focus.check);
    return selector+`<div class="x-grid">
        <div class="x-card x-chamber">
          <div class="x-heading">${icon("orbit",19)} ${t("Seat map","圆形议席")}<span class="grow"></span>
          <span class="x-sub">${t((focus.yes+focus.no)+" of "+focus.votes.length+" voted",(focus.yes+focus.no)+" / "+focus.votes.length+" 席已投票")}</span></div>
          ${seatMap(focus)}
        </div>
        <div class="x-card x-list">
          <div class="x-heading">${icon("models",18)} ${t("Proposals","提案")} <span class="x-pill">${proposals.length}</span>
            <span class="grow"></span><span class="x-sub">${icon("shield",15)} ${t("Selected","已采用")}</span></div>
          <div class="x-row x-head"><span>${t("Author","提案人")}</span><span>${t("Yes / No","通过 / 否决")}</span><span>${t("Verification","核验")}</span></div>
          <div class="x-scroll">${rows}</div>
        </div>
      </div>
      <div class="x-card x-result"><span>${icon(focus.check==="pass"?"shield":"file",22)}</span>
      <div><b>${result}</b><div>${title(focus.author)} · ${note}</div></div>
      <div class="grow"></div>${control("branches",t("View branches","查看分支")+icon("arrow",16))}</div>`;
  }

  function forks() {
    const all=data.branches;
    const lines=[];
    function visit(c,level=0) {
      lines.push([c,level]);
      all.filter(d=>d.parent===c.id).forEach(d=>visit(d,level+1));
    }
    visit(all[0]);
    const checked=all.filter(c=>c.check==="pass").length;
    const rows=lines.map(([c,level],i)=>{
      const parent=all.find(b=>b.id===c.parent);
      const source=parent?.rounds.find(r=>r.step===c.fork);
      const available=c.rounds.length||source?.proposals.some(p=>p.author===c.leader);
      const end=c.state==="complete"?t("Complete","已完成"):c.state==="cancelled"?t("Stopped","已停止"):t("Unresolved","未解决");
      const color=c.check==="pass"?"positive":c.check==="fail"?"negative":"";
      const indent=Math.min(level,4)*23;
      const continued=depth=>lines.slice(i+1).find(([,d])=>d<=depth)?.[1]===depth;
      const graph=Array.from({length:Math.min(level,4)},(_,i)=>{
        const d=level-Math.min(level,4)+i+1;
        return `<path transform="translate(${i*23} 0)" d="${continued(d)?"M8 0v56":""} ${level===d?"M8 0v17q0 11 11 11h12":""}"/>`;
      }).join("");
      return control("fork-"+all.indexOf(c),`<span><svg width="${indent+18}" height="56" viewBox="0 0 ${indent+18} 56" preserveAspectRatio="none" fill="none" stroke="#555e70" stroke-width="1.5">
        ${graph}<circle cx="${indent+8}" cy="28" r="5" fill="${level?"#b098ff":"#c2f879"}" stroke="#191c24" stroke-width="2"/></svg>
        ${esc(c.parent?label(c):t("Main","主院"))}</span><span>${parent?step(c.fork):"—"}</span>
        <span title="${parent?title(c.leader):""}">${parent?name(c.leader):t("Full council","全院")}</span><span>${c.members.length}</span>
        <span class="x-badge ${color}">${c.check?check(c.check):end}</span>${available?icon("chevron",14):"<span></span>"}`,
        "x-tree"+(branch===c?" current":""),available?"":"disabled");
    }).join("");
    return `<div class="x-card x-treecard">
      <div class="x-heading">${icon("fork",19)} ${t("Branch history","议会分支")} <div class="grow"></div><span class="x-sub">${checked} / ${all.length} ${t("verified","核验通过")}</span></div>
      <div class="x-tree x-head">${[t("Chamber","议会"),t("Fork point","分支起点"),t("Lead model","领衔议员"),t("Seats","议席"),t("Outcome","结果")].map(k=>"<span>"+k+"</span>").join("")}</div>${rows}</div>`;
  }

  function usage() {
    const u=data.usage;
    const stats=[[t("Input tokens","输入 Token"),count(u.inputTokens),"down"],
      [t("Output tokens","输出 Token"),count(u.outputTokens),"upload"],
      [t("Requests","请求次数"),count(u.calls),"bolt"],[t("Billed","已计费"),usd(u.charged),"ticket"]];
    const blocks=data.blocks||[[u.inputTokens,u.outputTokens]];
    const max=Math.max(1,...blocks.map(([a,b])=>a+b));
    const unit=10**Math.floor(Math.log10(max/4));
    const bound=Math.ceil(max/4/unit)*unit*4;
    const grid=Array.from({length:5},(_,i)=>{
      const n=bound*i/4;
      return `<g transform="translate(0 ${222-50*i})"><path d="M54 0H1056" stroke="#333841" stroke-dasharray="3 4"/>
        <text x="41" y="4" text-anchor="end">${n>=1000?n/1000+"k":Math.round(n)}</text></g>`;
    }).join("");
    const interval=1000/blocks.length;
    const bars=blocks.map(([a,b],i)=>{
      const width=Math.min(155,interval*.62), input=200*a/bound, output=200*b/bound;
      const n=Math.min((i+1)*10,u.calls);
      return `<g transform="translate(${54+interval*(i+.5)} 222)"><title>${count(a)} ${t("in","输入")} · ${count(b)} ${t("out","输出")}</title>
        <rect x="-${width/2}" y="-${input}" width="${width}" height="${input}" fill="#ab90fc" rx="2"/>
        <rect x="-${width/2}" y="-${input+output}" width="${width}" height="${output}" fill="#b9ef77" rx="2"/>
        ${(!data.blocks||i%3===0)?`<text y="28" text-anchor="middle">${data.blocks?n:t("Total","合计")}</text>`:""}</g>`;
    }).join("");
    const items=[[t("Truncated outputs","截断"),u.truncations],[t("Fresh attempts","重新生成"),u.restarts],
      [t("Continuations","续写"),u.continuations],[t("Recovered responses","成功恢复"),u.recovered]];
    return `<div class="x-stats">${stats.map(([k,n,img])=>`<div class="x-card"><div class="x-sub">${icon(img,16)} ${k}</div>${n}</div>`).join("")}</div>
      <div class="x-card x-chart"><div class="x-heading">${t("Token consumption","Token 用量")}<div class="grow"></div>
        <span class="x-sub"><i class="x-dot v3"></i>${t("Input","输入")}</span><span class="x-sub"><i class="x-dot v4"></i>${t("Output","输出")}</span></div>
        <svg viewBox="0 0 1070 266" role="img" aria-label="${t("Input and output tokens","输入和输出 Token")}">${grid}${bars}</svg>
        <div class="x-focus">${data.blocks?t("Completed requests · grouped in tens","每 10 次完成的请求合为一组"):t("Total recorded tokens","记录的 Token 总数")}</div></div>
      <div class="x-card x-recovery"><div class="x-heading">${icon("refresh",18)} ${t("Output recovery","截断恢复")}</div>
        <div class="x-stats">${items.map(([k,n])=>`<div><div class="x-sub">${k}</div>${n}</div>`).join("")}</div></div>
      <div class="x-caption">${t("Reserved","预留")} ${usd(u.held)} · ${u.capped} ${t("requests with reduced token limits","次请求调低输出上限")}</div>`;
  }

  function render() {
    const main=data.branches[0], n=data.branches.length-1;
    const tabs=[["chamber","orbit",t("Chamber","议席")],["branches","fork",t("Branches","分支")+" <span class='x-pill'>"+n+"</span>"],
      ["usage","chart",t("Token usage","Token 用量")]];
    const old=$(".x-scroll")?.scrollTop||0;
    const stepOffset=$(".x-steps")?.scrollLeft||0;
    const heading=id?t("Multi-step session","多步求解会话"):t("HLE · Modular arithmetic","HLE · 模运算");
    const info=[[main.members.length,t("models","席模型"),"seats"],[main.rounds.length,t("steps","步"),"split"],
      [n,t("forks","个分支"),"fork"],[usd(data.usage.charged),t("billed","已计费"),"ticket"]];
    $("#app").innerHTML=`<div class="x-title">
      <div><div class="x-heading"><h1>${heading}</h1><span class="x-tag">${id?t("Local run","本地任务"):t("Recorded run","回放示例")}</span></div>
      <div class="x-meta">${info.map(([v,l,s])=>`<span>${icon(s,15)}${v} ${l}</span>`).join("")}</div></div>
      <div class="x-actions">${id?btn("open",icon("file",16)+t("Full report","完整报告"),"x-secondary",`data-id="${esc(id)}"`):""}
        ${control("export",icon("down",16)+t("Export","导出"),"x-secondary")}
        ${entry("solve","plus",t("New run","新建求解"),"x-primary")}</div></div>
      <div class="x-tabs">${tabs.map(([k,s,l])=>control(k,icon(s,16)+l,tab===k?"chosen":"",`aria-pressed="${tab===k}"`)).join("")}</div>
      ${tab==="chamber"?voting():tab==="branches"?forks():usage()}`;
    if ($(".x-scroll")) $(".x-scroll").scrollTop=old;
    if ($(".x-steps")) $(".x-steps").scrollLeft=stepOffset;
    $("#app").querySelectorAll(".x-map [role=button]").forEach(node=>{
      node.onkeydown=e=>{
        if(e.key===" "||e.key==="Enter") { e.preventDefault(); action(node); }
      };
    });
  }

  function action(el) {
    const key=el.dataset.key;
    const [kind,n]=key.split("-");
    if (kind==="export") {
      const link=document.createElement("a");
      link.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));
      link.download="parliament-session.json";
      link.click();
      setTimeout(()=>URL.revokeObjectURL(link.href),1000);
      return;
    }
    if (kind==="fork") {
      const c=data.branches[n];
      if(c.rounds.length) {
        choose(c);
        window.scrollTo(0,0);
        return;
      }
      // A final-step fork endorses an existing proposal without another ballot.
      const parent=data.branches.find(b=>b.id===c.parent);
      choose(parent,parent.rounds.find(r=>r.step===c.fork));
      index=ranked(round).findIndex(p=>p.author===c.leader);
      endpoint=c;
    } else if (kind==="round") {
      choose(branch,branch.rounds[n]);
      if ($(".x-scroll")) $(".x-scroll").scrollTop=0;
      el=$('[data-key="'+key+'"]');
      el.focus({preventScroll:true});
      return;
    } else if (kind==="proposal") {
      endpoint=null;
      index=Number(n);
      seat=null;
    } else if (kind==="seat") seat=seat===Number(n)?null:Number(n);
    else if (kind==="language") {
      language=t("zh","en");
      changePage("explorer");
    } else tab=key;
    render();
    const next=$('[data-key="'+key+'"]');
    if (next) next.focus({preventScroll:true});
    if (kind==="fork") {
      window.scrollTo(0,0);
      $(".x-scroll .chosen")?.scrollIntoView({block:"nearest"});
    }
  }

  return {open,action,navigation,hash,lang};
}
