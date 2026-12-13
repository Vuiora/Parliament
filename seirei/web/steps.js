const phases={plan:"拆分问题",proposal:"独立提案",vote:"全员评选",reconsider:"广播后复核",checking:"本地核验",branches:"独立议会并行求解",elected:"已选定",finished:"已结束",cancelled:"已停止"};
const states={queued:"排队中",active:"进行中",complete:"已完成",unresolved:"未选出方案",cancelled:"已停止"};

export function ruleMap(lines,k){
  const rules={};
  for(const line of lines.split("\n").map(x=>x.trim()).filter(Boolean)){
    const match=line.match(/^(\d+)\s*[=＝]\s*(.+)$/);
    if(!match||Number(match[1])<1||Number(match[1])>k) throw Error("每行请填写“步骤编号 = 核验规则”，编号不能超过 K");
    const key=String(Number(match[1]));
    if(Object.hasOwn(rules,key)) throw Error("同一步只能填写一条规则");
    rules[key]=match[2].trim();
  }
  if(!Object.keys(rules).length) throw Error("请填写核验规则");
  return rules;
}

export function views({esc,btn,status,stopButton,modelName,splitIdentities=false,stepEvidence=false,stepTokenRecovery=false}) {
  function controls(prior){
    const v=prior.verification||{}, mode=v.mode||"auto";
    const rules=Object.entries(v.rules||{}).map(([i,t])=>i+" = "+t).join("\n");
    const field=(key,title)=>`<label>${title}<textarea rows="2" id="step-${key}">${esc((v[key]||[]).join("\n"))}</textarea></label>`;
    return `<section class="step-evidence">
      <h3>客观核验与分支回流</h3>
      <p class="small">客观核验优先于投票。已配置规则的步骤逐案检查，落选、撤回和全票否决的提案通过核验后都能重新入选，无需联署。</p>
      <select id="stepVerifier" aria-label="核验方式">${[["auto","自动识别纯整数算式"],["integer","指定整数或等价算式"],["sandbox","代码或形式化证明 · Docker 检查"]].map(([v,t])=>`<option value="${v}" ${mode===v?"selected":""}>${t}</option>`).join("")}</select>
      <p class="small" id="stepAuto">输入纯整数算式会自动核验最后一步。文字题请指定规则。没有证据时保留原票权和主议会决议。</p>
      <div id="stepRules" hidden>
        <label>每行填写步骤编号和检查内容<textarea id="stepRuleText" rows="3">${esc(rules)}</textarea></label>
        <p class="small">已设置规则的步骤只采用通过核验的提案。请为最后一步设置规则，才能让通过检查的分支纠正主议会结果。规则只在本地使用。</p>
      </div>
      <div id="stepSandbox" hidden>
        <p>每步只接受你指定的测试命令。每个有效提案会在独立的断网容器中检查，退出码 0 表示通过，1 表示未通过。请使用可信、能独立判断结果的测试。文件名按项目相对路径每行一个。</p>
        ${field("editable","可发给模型并允许修改的文件")}${field("readonly","可发给模型的只读文件")}${field("support","仅供沙箱使用的检查文件")}
        <label><input id="stepConsent" type="checkbox"> 确认发送指定文件并运行这些检查，仅预览差异</label>
      </div>
      <label><input type="checkbox" id="stepDynamic" ${prior.dynamicWeights===false?"":"checked"}> 动态议员权重</label>
      <p class="small">提案与评审表现按核验结果调整，从下一步生效。分身沿用原席位，票权限于基准的 50% 至 150%。</p>
    </section>`;
  }
  function bind($){
    if (!stepEvidence) return;
    const mode=$("#stepVerifier");
    mode.onchange=()=>{
      $("#stepAuto").hidden=mode.value!=="auto";
      $("#stepRules").hidden=mode.value==="auto";
      $("#stepSandbox").hidden=mode.value!=="sandbox";
      $("#stepRuleText").placeholder=mode.value==="sandbox"?"1 = python check_api.py\n3 = python verify.py":"1 = 2^10\n3 = 27^123 mod 101";
      $("#stepConsent").checked=false;
    };
    mode.onchange();
    $(".step-evidence").oninput=e=>{if(e.target.id!=="stepConsent") $("#stepConsent").checked=false;};
  }
  function settings($,k){
    const limits=stepTokenRecovery?{auxTokens:Number($("#stepAuxTokens").value),
      recoveryAttempts:Number($("#stepRecovery").value)}:{};
    if(!stepEvidence) return limits;
    const mode=$("#stepVerifier").value, verification={mode};
    if(mode!=="auto") verification.rules=ruleMap($("#stepRuleText").value,k);
    if(mode==="sandbox"){
      for(const key of ["editable","readonly","support"])
        verification[key]=$("#step-"+key).value.split("\n").map(t=>t.trim()).filter(Boolean);
      if(!verification.editable.length||!$("#stepConsent").checked) throw Error("请指定可修改文件并确认检查范围");
      verification.confirmSandbox=true;
    }
    return {...limits,verification,dynamicWeights:$("#stepDynamic").checked};
  }
  function editor({planner,models},prior={}){
    const chosen=new Set(prior.models||[]);
    return `<p>由 <b>${esc(planner)}</b> 单独拆题，议员仅收到当前子题与必要的已选结论。常驻宪法始终生效。</p>
      <label>问题<textarea id="stepPrompt" maxlength="8000" rows="4" placeholder="填写要分步解决的问题">${esc(prior.prompt)}</textarea></label>
      <div class="step-fields">
      <label>步骤数 K<input type="number" id="stepCount" min="2" max="20" value="${esc(prior.k??3)}"></label>
      <label>总预算（美元）<input type="number" min="0.01" step="0.01" id="stepBudget" value="${esc(prior.budget??1)}"></label>
      <label>${stepTokenRecovery?"提案上限":"输出上限"}（token）<input type="number" min="1" max="1000000" required id="stepTokens" value="${esc(prior.maxTokens??(stepTokenRecovery?32768:4096))}"></label>
      <label>否决率阈值（%）<input type="number" min="0" max="100" id="stepVeto" value="${esc(prior.vetoPercent??50)}"></label>
      ${stepTokenRecovery?`<label>拆题、投票及复议上限（token）<input type="number" min="1" max="1000000" required id="stepAuxTokens" value="${esc(prior.auxTokens??Math.min(prior.maxTokens??8192,8192))}"></label>
      <label>截断后自动恢复<select id="stepRecovery">${[0,1,2].map(n=>`<option value="${n}" ${n===(prior.recoveryAttempts??2)?"selected":""}>${n?"最多追加 "+n+" 次":"关闭"}</option>`).join("")}</select></label>`:""}</div>
      ${stepTokenRecovery?`<p class="small">上限按每次请求计算，模型输出与上下文容量可能进一步限制可用空间。提案截断时优先由原模型续写。没有可用正文或其他环节截断时，重新生成完整回复。追加请求会计费，共用本轮预算。</p>`:""}
      ${stepEvidence?controls(prior):""}
      <div class="line"><h3 id="stepSeats">选择议员</h3><span class="grow"></span>
        ${btn("stepHigh","前 5 席","link")}${btn("stepLow","后 30 席","link")}${btn("stepClear","清空","link")}</div>
      <div id="stepChoices" class="step-choices">${models.map(m=>`<label><input type="checkbox" value="${esc(m)}" ${chosen.has(m)?"checked":""}> ${esc(m)}</label>`).join("")}</div>
      <p class="small">按性能排序。${splitIdentities?"作者否决自己的提案或听取广播后撤回时，保留广播前后两个身份。广播后身份留在原议会。落选提案至少有一席联署时，广播前身份可带队独立求解。每个议会每席一票。":"作者听取广播后仍坚持，且至少一席明确联署，就成立独立议会。"}所有分支共享预算，按调用预留费用，未结算费用继续占用预算。仅求解，不写入文件。</p>
      <div class="actions">${btn("close","取消","outline")}${btn("stepRun","确认预算并开始","primary",`data-id="${esc(planner)}"`)}</div>`;
  }

  function splitCard(split,proposal,won) {
    if (!split) return "";
    const destination=split.branch?"领衔 "+split.branch:won?"原案已当选":"保留原案";
    return `<div class="split-identities">
      <div><b>广播前 · ${esc(destination)}</b><small>${esc(split.before)}</small>
      <p>${esc(proposal.result)}</p></div>
      <div><b>广播后 · 留在原议会</b><small>${esc(split.after)}</small>
      <p>${split.trigger==="vote"?"对自己的提案投否决票":"复核后撤回原案"} · ${esc(split.reason)}</p></div>
    </div>`;
  }

  function reviewSummary(chambers){
    const rounds=(chambers||[]).flatMap(c=>c.rounds.filter(r=>r.review?.enabled));
    if(!rounds.length)return "";
    const count=what=>rounds.reduce((n,r)=>n+r.review[what].length,0);
    const used=rounds.filter(r=>r.review.recovered.includes(r.winner));
    const unanimous=rounds.reduce((n,r)=>n+r.review.unanimous.filter(k=>r.review.recovered.includes(k)).length,0);
    return '<p>已核验落选提案 '+count("lost")+' 份，恢复候选资格 '+count("recovered")+' 份，实际改选 '+used.length+' 次。全票否决的 '+count("unanimous")+' 份中有 '+unanimous+' 份通过核验。</p>';
  }
  function decision(run) {
    const d=run.steps?.resolution;
    if(!d) return "";
    const origin=run.steps.chambers?.find(c=>c.id===d.source);
    const last=origin?.rounds?.at(-1);
    const recovered=last?.review?.recovered.includes(last.winner);
    const title={verified:"主议会通过核验",returned:"采用独立议会成果",decided:"按你的裁决采用",conflict:"多份通过检查的改动不同，需要裁决",
      vote:"沿用主议会表决",unverified:"没有方案通过最终核验",unresolved:"主议会未形成决议"};
    return `<article class="step-report"><h2>${title[d.state]}${d.source&&d.source!=="main"?" · "+esc(d.source):""}</h2>
      ${recovered?'<p>最终采用的提案由 '+esc(modelName(Object.keys(run.steps.seats).find(m=>run.steps.seats[m]===last.winner)))+' 提出，'+(last.review.unanimous.includes(last.winner)?"全票否决":"原表决落选")+"后通过客观核验。</p>":""}
      ${d.returned.length?`<p>通过最终核验的独立议会　${esc(d.returned.join("、"))}</p>`:""}
      ${d.state==="conflict"?Object.entries(run.alternatives||{}).map(([cid,diff])=>
        `<details><summary>${esc(cid)} · 比较改动</summary><pre>${esc(diff||"无文件变化")}</pre>
        ${btn("stepResolve","选为最终方案，仅预览","outline",`data-id="${esc(cid)}"`)}</details>`).join(""):""}
      ${d.answer?`<p class="step-proposal elected">${esc(d.answer)}</p>`:""}
      ${run.solutionDiff?`<h3>最终方案差异 · 未写入</h3><pre>${esc(run.solutionDiff)}</pre>`:""}</article>`;
  }
  function mark(check){
    if(!check)return "";
    return `<span class="label">${({pass:"核验通过",fail:"核验未通过",unknown:"无法核验"})[check.status]} ${esc(check.reason||check.value||"")}</span>`;
  }
  function session(r, info, id, open){
    const proposals=Object.entries(r.proposals||{}), ballots=Object.entries(r.ballots||{});
    const chosen=proposals.find(([m])=>info.seats[m]===r.winner);
    const key=id+"-"+r.step;
    const errors=Object.entries(r.errors).flatMap(([stage,items])=>Object.entries(items).map(([m,error])=>
      `<p>${phases[stage]} · ${esc(m)} · ${esc(error)}</p>`));
    return `<details class="step-round" data-round="${key}" ${open.has(key)?"open":""}>
      <summary>第 ${r.step} 步 · ${proposals.length} 份提案 · ${ballots.length} 张有效选票 · ${chosen?esc(modelName(chosen[0])):r.counts?"无胜案":phases[info.phase]}</summary>
      <p>${esc(info.plan[r.step-1].task)}</p>
      ${r.voteWinner!==undefined&&r.voteWinner!==r.winner?`<p>原表决胜案　${esc(r.voteWinner||"无")}　核验后采用　${esc(r.winner||"无")}</p>`:""}
      ${r.nextWeights?`<p class="small">票权变化 · 本轮 → 下轮<br>${Object.entries(r.nextWeights).filter(([m,n])=>r.weights[m]!==n).map(([m,n])=>esc(m)+" "+(r.weights[m]/100).toFixed(2)+" → "+(n/100).toFixed(2)).join("<br>")||"无变化"}</p>`:""}
      ${proposals.map(([m,p])=>{
        const name=info.seats[m], counts=r.counts?.[name], again=r.reconsider?.[m], split=r.splits?.[m];
        return `<section class="step-proposal ${r.winner===name?"elected":""}">
        <b>${r.winner===name?"当选 · ":""}${esc(m)}</b> <small>assistant · ${esc(r.actors?.[m]||name)}</small>
        ${r.review?.unanimous.includes(name)?'<span class="label">有效票全票否决</span>':""}
        ${r.review?.recovered.includes(name)?'<span class="label">'+(r.winner===name?"核验后改选":"核验后恢复候选资格")+'</span>':""}
        ${mark(r.checks?.[name])}
        ${counts?`<p>通过 ${counts.veto.yes} · 否决 ${counts.veto.no} · 首选票权 ${(counts.first/100).toFixed(2)} · ${counts.veto.challenged?"原表决超否决阈值":counts.eligible?"原表决通过":"原表决未通过"}</p>`:""}
        ${split?splitCard(split,p,r.winner===name):`<p>${esc(p.result)}</p>`}<small>${esc(p.reason)}</small>
        ${again&&split?.trigger!=="reconsider"?`<p>广播后${again.stand?"坚持":"撤回"} · ${esc(again.reason)}</p>`:""}</section>`;
      }).join("")}
      ${ballots.length?"<h3>议员广播与联署</h3>":""}
      ${ballots.map(([m,b])=>`<p><b>${esc(m)}</b> · 首选 ${esc(b.best||"无")} · 联署 ${esc(b.join||"无")}<br>${esc(b.reason)}</p>`).join("")}
      ${errors.length?`<h3>未计入的回复</h3>${errors.join("")}`:""}</details>`;
  }

  function tokenReport(task,meter){
    if(task.recoveryAttempts==null)return "";
    const n=value=>Number(value||0).toLocaleString("zh-CN");
    const retry=meter.continuations||meter.restarts;
    return `<p>提案上限 ${n(task.maxTokens)} token · 其余阶段 ${n(task.auxTokens)} token · ${task.recoveryAttempts?"截断后最多追加 "+n(task.recoveryAttempts)+" 次":"自动恢复已关闭"}</p>
      <p>已记录输入 ${n(meter.inputTokens)} token · 输出 ${n(meter.outputTokens)} token · 模型或上下文限制调低上限 ${n(meter.capped)} 次</p>
      <p>发生截断 ${n(meter.truncations)} 次${retry?" · 续写 "+n(meter.continuations)+" 次 · 重答 "+n(meter.restarts)+" 次 · 恢复完整 JSON "+n(meter.recovered)+" 份":""}</p>`;
  }
  function results(run,open=new Set(),canInspect=false){
    const {task,steps:info,meter,state}=run;
    return `<div class="titlebar"><div><div class="line"><h1>多步求解</h1>${status(state)}</div>
      <p>${esc(task.planner)} 拆题 · ${task.k} 步 · ${task.models.length} 席 · ${phases[info?.phase]||"准备中"}</p></div>
      <div class="line tools">${stopButton(state)}${canInspect&&info?.chambers?.[0]?.rounds?.length?btn("inspectRun","会话总览","primary"):""}${btn("stepAgain","复用配置","outline")}</div></div>
      ${decision(run)}
      <article class="step-report"><h2>${esc(task.prompt)}</h2>
      ${tokenReport(task,meter)}
      ${reviewSummary(info?.chambers)}
      ${info?.checkSteps?`<p>核验步骤　${info.checkSteps.join("、")||"无"}　动态票权　${info.dynamic?"开启":"关闭"}</p>`:""}
      <p>${meter.calls} 次请求 · 已计费 $${Number(meter.charged).toFixed(5)} · 预留 $${Number(meter.held).toFixed(5)} · 总预算 $${esc(meter.limit)}</p>
      ${run.error?`<p class="error">${esc(run.error)}</p>`:""}
      ${(info?.plan||[]).map((s,i)=>`<p><b>第 ${i+1} 步 · ${s.needs.length?"依赖 "+s.needs.join("、"):"独立子题"}</b><br>${esc(s.task)}</p>`).join("")}</article>
      ${(info?.chambers||[]).map(c=>`<article class="step-report"><div class="line"><h2>${c.parent?"独立议会 "+esc(c.id):"主议会"} · ${c.members.length} 席</h2>
      <span class="label">${states[c.state]}</span></div>
      ${mark(c.check)}
      ${c.parent?`<p>从 ${esc(c.parent)} 第 ${c.forkAt} 步分出 · 领衔 ${esc(c.leader)}${c.founder?"（广播前身份 "+esc(c.founder)+"）":""}<br>联署 ${esc(c.members.slice(1).join("、"))}</p>
      <p>分支起点 · ${esc(c.startingResult)}</p>`:""}
      ${c.result&&(!c.parent||c.rounds.length)?`<p class="step-proposal elected">${esc(c.result)}</p>`:""}
      ${c.rounds.map(r=>session(r,info,c.id,open)).join("")}</article>`).join("")}`;
  }
  return {editor,results,bind,settings};
}
