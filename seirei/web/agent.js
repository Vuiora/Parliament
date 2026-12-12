export function blank(folderAccess=false) {
  return {folder:".",access:folderAccess?"folder":"manual",files:[],editable:[],support:[],checks:[],steps:5,maxTokens:4096};
}

export function changeAccess(plan,access) {
  if (plan.access===access) return;
  Object.assign(plan,{access,files:[],editable:[],support:[]});
}

export function filesIn(paths,folder) {
  const prefix=folder==="."?"":folder+"/";
  return paths.filter(p=>p.startsWith(prefix)).map(p=>p.slice(prefix.length));
}

export function changeFolder(plan,folder) {
  if (folder===plan.folder) return;
  Object.assign(plan,{folder,files:[],editable:[],support:[],checks:[]});
}

export function validate(plan) {
  if (!plan.folder) throw Error("请重新选择目标文件夹");
  if (plan.checks.length>8) throw Error("最多添加 8 项指定测试");
  if (!Number.isInteger(plan.steps)||plan.steps<1||plan.steps>10) throw Error("执行步数须为 1 至 10");
  if (!Number.isInteger(plan.maxTokens)||plan.maxTokens<1||plan.maxTokens>65536)
    throw Error("每步输出须为 1 至 65,536 个 token");
}

export const labels={conflict:"待确认本次例外",advisory:"咨询完成，待你决定",dismissed:"用户已停止",pending:"待表决",approved:"已通过，待执行",rejected:"未通过",absent:"无有效票",challenged:"已质疑，待修订",
  disputed:"授权待裁决",running:"议员执行中",failed:"执行失败",cancelled:"执行已停止",
  ranking:"正在汇总全院排名",needsRanks:"等待补征排名",rankTie:"第一名待裁决",selecting:"全院终选中",declined:"终选否决",unresolved:"终选未选出方案",split:"终选待裁决",
  preview:"待确认写入",applied:"已写入",reported:"只读分析完成"};

const progress={waiting:"排队中",running:"执行中",testing:"测试中",failed:"未入选",eligible:"合格",cancelled:"已停止"};
const position=choice=>choice==="reject"?"全部否决":choice==="abstain"?"弃权":choice;
export function inspected(x,focus) {
  const members=x.members||[];
  return members.find(m=>m.model===focus)||members.find(m=>m.model===x.winner)||members[0];
}

// Project the original multi-choice ballots onto the option being inspected.
export function seatRows(final,option) {
  return final.rows.map(row=>{
    if (row.state!=="voted") return row;
    const state=row.choice==="abstain"?"abstain":row.choice===option?"yes":"no";
    return {...row,state,caption:position(row.choice)};
  });
}

export function views({esc,btn,icon,parties={}}) {
  const readonly=a=>a.files.filter(f=>!a.editable.includes(f));
  function permissions(a) {
    const categories=[["只读",readonly(a)],["可修改",a.editable],["仅测试",a.support]];
    return categories.filter(([,paths])=>paths.length).map(([name,paths])=>
      `<div class="agent-permission"><b>${name}</b><span>${paths.map(esc).join(" · ")}</span></div>`).join("");
  }
  function editor(a,config) {
    const picked=a.files.length+a.support.length;
    const auto=a.access==="folder";
    return `<article class="agent-form">
      <div class="line heading">${icon("folder",20)}<h2>Agent 操作范围</h2>${btn("agentRefresh","刷新目录","link")}</div>
      <div class="agent-root"><small>启动项目</small><code>${esc(config.root)}</code></div>
      <label>目标文件夹<select id="agentFolder" aria-label="目标文件夹">
        ${!a.folder?'<option value="" selected disabled>目录已变化，请重新选择</option>':""}
        ${config.folders.map(path=>`<option value="${esc(path)}" ${path===a.folder?"selected":""}>${path==="."?"项目根目录":esc(path)}</option>`).join("")}
      </select></label>
      ${config.folderAccess?`<label>访问方式<select id="agentAccess" aria-label="访问方式">
        <option value="folder" ${auto?"selected":""}>文件夹自主读写</option>
        <option value="manual" ${auto?"":"selected"}>逐文件授权</option>
      </select></label>`:'<p class="small">当前服务仅支持逐文件授权。<a href="http://127.0.0.1:8771/#agent" target="_blank" rel="noopener">打开新版文件夹自主读写 ↗</a></p>'}
      ${auto?`<p class="small">议员可以浏览该目录及子目录，自行选取、读取和修改源码，也可新建文件和子目录。执行时所选模型会收到目录清单和按需读取的正文。请避开含私密数据的目录。</p>
        <p class="small">每席在副本中操作，确认写入后才会改动项目。隐藏路径、链接和常见密钥文件名会被过滤。</p>`:
      `<p class="small">议会根据任务自行安排新文件和子目录。只需新建时，选好目标文件夹即可。</p>
      <div class="line filehead"><b>已有文件 · ${picked} 项</b><div class="grow"></div>${btn("agentFiles","选择已有文件","link")}</div>
      ${picked?permissions(a):'<p class="small">未选择的已有文件不会被读取或修改。</p>'}`}
      <div class="price-controls">
        <label>每席最多步数<input id="agentSteps" type="number" min="1" max="10" value="${esc(a.steps)}"></label>
        <label>Agent 每步输出上限（token）<input id="agentTokens" type="number" min="1" max="65536" value="${esc(a.maxTokens)}"></label>
      </div>
      <label>指定测试 <small>选填 · 每行一条，最多 8 项</small>
        <textarea id="agentChecks" aria-label="指定测试" rows="2" spellcheck="false" placeholder="python -m unittest discover -v">${esc(a.checks.join("\n"))}</textarea>
      </label>
      <p class="small">每位议员使用独立副本。指定的测试在断网容器中运行，全部通过才能进入终选。未指定测试时，符合授权范围的结果直接参选。</p>
    </article>`;
  }
  function scope(a,root,x) {
    return `<div class="agent-scope">
      <div class="agent-root"><small>目标文件夹</small><code>${esc(root)}${a.folder==="."?"":"/"+esc(a.folder)}</code></div>
      <p>全体议员独立执行 · 每席最多 ${a.steps} 步 · 每步上限 ${a.maxTokens} token</p>
      ${a.access==="folder"?`<p><b>文件夹自主读写</b> · 所有议员均可浏览目标目录及子目录，自行读取和修改源码、新建文件和子目录。执行时会向所选模型发送相对路径和按需读取的正文。每席最多读取 40 个文件、256 KiB。</p>
        ${x?.folderFiles?`<details><summary>查看可读写清单 · ${x.folderCount} 个目录 · ${x.folderFiles.length} 个文件</summary><pre>${esc(x.folderFiles.join("\n")||"没有可读取的源码文件，仍可新建文件。")}</pre></details>
        ${x.testOnlyCount?`<p>另有 ${x.testOnlyCount} 个大文件仅用于测试。</p>`:""}`:""}`:
      `<p>议会可在目标文件夹内规划新文件和子目录。已有文件只可修改下方标为「可修改」的内容。</p>${permissions(a)}`}
      ${a.checks.length?`<pre>${esc(a.checks.join("\n"))}</pre>`:'<p class="contested">未指定测试，本轮不运行测试。</p>'}
    </div>`;
  }
  function difference(diff) {
    return `<pre class="agent-diff">${(diff||"新建空文件").split("\n").map(line=>
      `<span class="${({"+":"add","-":"del","@":"at"})[line[0]]||""}">${esc(line)}</span>`).join("\n")}</pre>`;
  }
  function memberDetails(row) {
    return `<div class="agent-detail">
      <div class="line tools"><b>${esc(row.model)}</b><div class="grow"></div><small>${esc(row.option||progress[row.state])} · 已用 ${row.step} 步</small></div>
      ${row.error?`<p class="warning">${esc(row.error)}</p>`:""}
      ${row.summary?`<p class="verbatim">${esc(row.summary)}</p>`:""}
      ${row.paths?`<b>文件差异 · ${row.paths.map(esc).join("、")}</b>${difference(row.diff)}`:""}
      ${row.events?.length?`<details><summary>查看执行记录</summary>
        <div class="agent-events">${row.events.map(m=>`<p>${esc(m)}</p>`).join("")}</div></details>`:""}
      ${row.tests.map((t,i)=>`<details><summary class="${t.passed?"positive":"negative"}">测试 ${i+1} · ${t.passed?"通过":"失败"} · ${esc(t.command)}</summary><pre>${esc(t.log||"无输出")}</pre></details>`).join("")}
    </div>`;
  }
  function comparison(x,plan,focus) {
    const members=x.members||[];
    if (!members.length) return "";
    const f=x.final, row=inspected(x,focus);
    const eligible=members.filter(m=>m.state==="eligible").length;
    const complete=members.filter(m=>["eligible","failed","cancelled"].includes(m.state)).length;
    const count=new Set(members.map(m=>m.option).filter(Boolean)).size;
    const scores=f?.scores;
    const share=(s,poll=f)=>s&&poll.total?(100*s.units/poll.total).toFixed(1)+"%":"—";
    const partiesFor=(s,poll=f)=>s&&poll.active?s.parties.length+" / "+poll.active:"—";
    const selected=scores?.[row.option]||f?.polls?.[row.option]?.scores.yes;
    const picked=x.selected&&x.selected!=="reject";
    return `<div class="agent-compare">
      <div class="line tools"><b>独立副本 · 完成 ${complete} / ${members.length}</b><div class="grow"></div>
        <small>${eligible} 席合格${f?` · ${count} 份候选`:""}</small></div>
      <div class="agent-grid agent-titles"><span>议员与方案</span><span>测试</span><span>权重占比</span><span>支持派系</span></div>
      <div class="agent-members">${members.map(m=>{
        const poll=f?.polls?.[m.option];
        const score=scores?.[m.option]||poll?.scores.yes;
        return btn("focus",`<span><strong>${esc(m.model)}</strong><small>${esc(m.option||progress[m.state])}${picked&&m.option===x.selected?" · 已采纳":""}${score?` · ${score.votes} 票`:""}${poll?.stopped?" · 否决率超过 P，本方案已淘汰":""}</small></span>
          <span>${plan.checks.length?m.tests.filter(t=>t.passed).length+" / "+plan.checks.length:"—"}</span>
          <span>${share(score,poll)}</span><span>${partiesFor(score,poll)}</span>`,
          `agent-grid ${row===m?"chosen":""}`,`data-id="${esc(m.model)}" aria-pressed="${row===m}"`);
      }).join("")}</div>
      ${scores?`<div class="agent-grid agent-reject"><span>全部否决 · ${scores.reject.votes} 票</span><span></span><span>${share(scores.reject)}</span><span>${partiesFor(scores.reject)}</span></div>`:""}
      <p class="small">选择议员查看执行记录和方案。${count&&eligible>count?"相同结果共用一个方案编号，票数只计算一次。":""}${!plan.checks.length?"未指定测试。":""}</p>
      ${f?`<div class="agent-tally">
        <b>全院终选 · ${f.polls?`逐案表决 · 已审议 ${Object.keys(f.polls).length} / ${count}`:scores?`有效票 ${f.valid} / ${members.length}`:`已返回 ${f.rows.filter(v=>["voted","error"].includes(v.state)).length} / ${members.length}`}</b>
        <p>${f.ranking?"按全院加权排名选取最高优先级方案。":f.polls&&!picked?"按倡议者权重依次表决，超过否决阈值的方案停止。":x.state==="split"?"没有选项同时获得全院及派系过半支持。请裁决或修订复议。":x.state==="declined"?"全部否决，本轮不写入。":
          picked?`${f.ruling?"主席裁决":"双多数通过"} · 采纳 ${esc(x.selected)}`:"全院权重和支持派系数须分别过半。弃权和无效票不计入。"}</p>
        ${f.ruling?`<p>裁决理由 · ${esc(f.ruling.reason)}</p>`:""}
        ${f.excerpt?'<p class="contested">部分候选过长，议员收到带标记的节选。请在下方核对本地完整结果。</p>':""}
        ${selected?`<small>${esc(row.option)} · 支持权重 ${(selected.units/100).toFixed(2)} / ${((f.polls?.[row.option]?.total??f.total)/100).toFixed(2)} · ${selected.parties.map(p=>esc(parties[p]||p)).join("、")||"暂无派系过半支持"}</small>`:""}
        ${x.state==="split"?btn("agentResolve","由我裁决终选","outline compact"):""}
      </div>`:""}
      ${f?'<div id="agentAssembly"></div>':""}
      ${memberDetails(row)}
    </div>`;
  }
  function report(run,root,focus) {
    const {task,execution:x,state}=run, a=task.agent;
    const stopped=state==="failed"||state==="cancelled";
    const done=state==="finished";
    const canStart=done&&["approved","failed","cancelled"].includes(x.state);
    const preview=done&&x.state==="preview";
    return `<section class="agent-report">
      <div class="line tools">${icon("folder",18)}<h2>议会执行 · ${task.models.length} 席</h2><div class="grow"></div>
        <span class="label">${stopped?"表决已中止":esc(labels[x.state])}</span></div>
      <details><summary>${esc(a.folder==="."?"项目根目录":a.folder)} · 查看授权</summary>${scope(a,root,x)}</details>
      ${canStart?`<div class="line tools">${btn("agentStart",x.state==="approved"?"启动议会执行":"全院重新执行","primary compact")}<small>每席独立出方案，测试后由全院终选</small></div>`:""}
      ${x.error?`<p class="warning">${esc(x.error)}</p>`:""}
      ${preview?`<div class="line tools">${btn("agentApply","核对并写入 "+esc(x.selected),"primary compact")}<small>${a.checks.length?"指定测试全部通过":"未运行测试"} · 尚未写入</small></div>`:""}
      ${x.state==="applied"?`<p class="success">已写入 ${esc(a.folder==="."?root:root+"/"+a.folder)} · ${esc(new Date(x.appliedAt).toLocaleString("zh-CN"))}</p>`:""}
      ${comparison(x,a,focus)}
      ${done&&!task.demo&&x.state!=="advisory"&&x.state!=="disputed"&&x.state!=="absent"&&x.state!=="challenged"?btn("reconsider",task.commandMode?"重新发出命令":task.directExecution?"调整任务":task.presidentMode?"调整需求并重新咨询":"调整任务并重新表决","link"):""}
    </section>`;
  }
  function resolution(run) {
    const choices=Object.keys(run.execution.final.scores);
    return `<p>终选未形成双多数。可采纳一份合格结果，或全部否决。原票保留，写入须另行确认。</p>
      <label>终选裁决<select id="finalChoice"><option value="">请选择</option>${choices.map(id=>{
        const names=run.execution.members.filter(m=>m.option===id).map(m=>m.model);
        return `<option value="${esc(id)}">${esc(position(id))} ${esc(names.join("、"))}</option>`;
      }).join("")}</select></label>
      <h3>裁决理由</h3><textarea rows="3" maxlength="1200" id="finalReason" aria-label="终选裁决理由"></textarea>
      <div class="actions">${btn("close","取消","outline")}${btn("agentRule","确认裁决","primary",`data-id="${esc(run.id)}"`)}</div>`;
  }
  function confirm(run,root,apply) {
    const {execution:x,task,id}=run,a=task.agent;
    const seats=task.models.length, requests=seats*(a.steps+1);
    return `${!apply&&task.approvedPlan?`<h3>${esc(task.approvedPlan.id)} · ${esc(task.approvedPlan.title)}</h3><p class="verbatim">${esc(task.approvedPlan.content)}</p>`:""}${scope(a,root,x)}
      ${apply?`<p>仅写入已采纳的 ${esc(x.selected)}。写入前会复查授权文件是否发生变化。</p>
        <pre>${esc(x.paths.map(path=>((x.folderFiles||a.files).includes(path)?"修改  ":"新建  ")+path).join("\n"))}</pre>${difference(x.diff)}`:
        `<details ${seats<=6?"open":""}><summary>执行与终选名单 · ${seats} 席</summary><pre>${esc(task.models.join("\n"))}</pre></details>
        <p class="${task.allModels?"warning":""}">${task.demo?"离线示例不调用线上模型。":task.jev?`本次最多 ${seats*a.steps} 次执行请求。终选将逐案表决，发言、复投和排名另计，每案最多 ${task.jev.maxBattles} 场辩论。`:`本次新增最多 ${seats*a.steps} 次执行和 ${seats} 次终选请求，共 ${requests} 次。计入限流重试最多尝试 ${requests*3} 次，费用另计。`}</p>
        <p>${task.constitution?"本次也会发送项目宪法全文。":""}每位议员可按需读取授权文件正文。全院将收到匿名候选差异或报告及测试通过情况。超长候选会标注节选。测试日志和仅测试文件留在本地。</p>
        <p>所有改动只保存在独立副本中。终选通过后仍需你确认写入。</p>`}
      <div class="actions">${btn("close","取消","outline")}${btn(apply?"agentWrite":"agentExecute",
        apply?"确认写入":task.commandMode?"确认下令执行":"确认执行","primary",`data-id="${esc(id)}" data-preview="${esc(x.previewId)}"`)}</div>`;
  }
  return {editor,scope,report,confirm,resolution};
}
