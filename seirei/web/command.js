const phases={checking:"核对命令与宪法",conflict:"等待处理核对结果",proposing:"各席独立提案",
  voting:"全院讨论与表决",minority:"少数派独立研究",approved:"提案已通过 · 等待下令",dismissed:"已由你停止",
  ranking:"正在汇总全院排名",needsRanks:"等待补征排名",rankTie:"并列第一 · 等待裁决",
  unresolved:"本轮没有可执行提案",executing:"已启动议会执行"};
const studyStages={pending:"等待研究",belowThreshold:"反对席数不足",notMinority:"反对者未占少数",
  nominate:"征集替代方向",noDirection:"未提出有效方向",endorse:"征集联署",noConsensus:"没有方向达标",
  research:"组内研究中",investigate:"独立研究中",synthesize:"汇总研究成果",ballot:"组内表决中",
  incomplete:"研究材料不足",withdrawn:"已撤回",finished:"已完成",cancelled:"已停止"};
const votes={yes:"通过",no:"否决",disputed:"未达双多数",insufficient:"有效票未过半",challenged:"否决率超过 P"};

export function views({esc,btn,modelName,weight}) {
  const name=m=>esc(modelName(m));
  function limitPanel(input) {
    if (!input) return `<p class="small">当前服务仅支持在 Top K 下设置提案与讨论上限。手选和全量模式使用模型默认值。</p>`;
    return `<div class="command-limit">
      <label for="maxTokens">提案与讨论输出上限（token）</label>
      <div class="line">${input}${[2048,4096,8192].map(n=>btn("presetLimit",n,"outline compact",`data-id="${n}"`)).join("")}</div>
      <small id="limitHint">此上限适用于每席的单次回复，包括宪法核对、提案和讨论。调高可能增加费用。执行与终选使用 Agent 每步上限。</small>
    </div>`;
  }
  const failed=command=>Object.keys(command.checks).filter(m=>command.checks[m].error);
  function conflicts(command, reviewed=false) {
    const concerns=Object.entries(command.checks).filter(([,c])=>c.conflict);
    const errors=failed(command);
    return (concerns.length?`<h3>提示可能冲突 · ${concerns.length} 席</h3>`+concerns.map(([model,c])=>
      `<p><b>${name(model)}</b> · ${esc(c.conflict)}</p>`).join(""):"")+
      (errors.length?`<h3>核对未完成 · ${errors.length} 席</h3><p>${reviewed?"以下是核对时的原始错误记录，不影响当前进度。":"这些席位没有给出有效结论，仍需核对。"}</p>`+errors.map(m=>
        `<p><b>${name(m)}</b> · ${esc(command.checks[m].error)}</p>`).join(""):"");
  }

  function recheck(run) {
    const models=failed(run.command);
    return `<p>仅向以下 ${models.length} 席重发原命令、宪法和授权范围。保留其他席位的核对结果，包括已有的冲突提示。</p>
      <pre>${esc(models.join("\n"))}</pre>
      <p>每席核对一次，遇到限流最多追加两次重试，可能产生费用。${run.task.maxTokens?`每次输出上限 ${esc(run.task.maxTokens)} token。`:""}</p>
      <p>全部核对通过后，${run.rows.length} 席将按原设置继续提案、讨论和表决。仍有冲突或失败时保持暂停。${run.task.autoExecute?"选出最高分提案后，将按原授权自动在副本执行，写入仍需确认。":"执行仍需你下令。"}</p>
      <div class="actions">${btn("close","取消","outline")}${btn("confirmRecheck","确认重试核对","primary",`data-id="${esc(run.id)}"`)}</div>`;
  }

  function researchGroup(g,stopped) {
    const r=g.result, status=r?votes[r.outcome]:stopped&&["pending","investigate","synthesize","ballot"].includes(g.state)?"已停止":studyStages[g.state];
    return `<details class="study-group" data-log="group-${esc(g.id)}">
      <summary><b>${esc(g.id)} · ${esc(g.title||g.direction)}</b> · ${g.members.length} 席联署
        <span class="${r?.outcome==="yes"?"positive":r?"negative":""}">${r?"组内":""}${status}</span></summary>
      <p>研究方向 · ${esc(g.direction)}</p>
      ${g.content?`<p class="verbatim">${esc(g.content)}</p>`:""}
      ${r?`<div class="jev-score"><span class="positive">通过 ${r.yes}</span><span class="negative">否决 ${r.no}</span>
        <span>有效 ${r.valid} / ${g.members.length} 席 · 赞成票权 ${r.total?(100*r.scores.yes.units/r.total).toFixed(1)+"%":"—"} · 支持派系 ${r.scores.yes.parties.length} / ${r.active}</span></div>`:""}
      ${g.members.map(m=>`<div class="jev-line ${g.votes[m]==="no"?"veto":""}"><b>${name(m)}</b>${g.lead===m?" · 汇总人":""}
        ${r?" · "+(votes[g.votes[m]]||"无有效票"):""}<p class="verbatim">${esc(g.findings[m])}</p></div>`).join("")}
    </details>`;
  }

  function research(data,state) {
    if (!data) return "";
    const count=data.studies.reduce((n,s)=>n+s.groups.length,0);
    const stopped=state==="cancelled"||state==="failed";
    return `<section class="command-report minority-report">
      <div class="line tools"><b>少数派独立研究</b><span class="label">${count} 个小组</span>
        <small>至少 ${data.minSeats} 席且占全院 ${data.percent}% · 本轮需 ${data.required} 席</small></div>
      <p class="small">仅联署者参与研究和内部表决。结果不进入全院排名，不触发执行。</p>
      ${data.studies.map(s=>s.groups.map(g=>researchGroup(g,stopped)).join("")).join("")}
      ${data.studies.length?`<details data-log="study-log"><summary>联署记录 · ${data.studies.length} 案</summary>
        ${data.studies.map(s=>`<div class="jev-topic"><b>${esc(s.parent)} · ${s.opponents.length} 席反对 · ${studyStages[s.state]}</b>
          ${s.directions.map(d=>{
            const signers=s.opponents.filter(m=>s.endorsements[m]===d.id);
            return `<p>${esc(d.id)} · ${esc(d.text)}<br><small>${name(d.model)} 提出 · ${signers.length} 席联署 ${signers.map(name).join("、")}</small></p>`;
          }).join("")}
          ${s.errors.map(e=>`<small class="negative">${name(e.model)} · ${studyStages[e.stage]} · ${esc(e.error)}</small>`).join("")}
        </div>`).join("")}</details>`:`<small>${state==="finished"||stopped?"未触发联署":"等待符合条件的提案"}</small>`}
    </section>`;
  }

  function report(run) {
    const {task,command,rows,state,jev}=run;
    const pending=state==="finished"&&run.userDecision==="pending";
    const plan=task.approvedPlan;
    const stage=state==="cancelled"?"已停止":state==="failed"?"命令流程中断":phases[command.phase];
    const issues=conflicts(command,task.commandException||command.phase==="dismissed");
    const topics=new Map(jev.topics.map(t=>[t.id,t]));
    const proposals=rows.filter(r=>r.state==="proposed").length;
    const current=command.current&&rows.find(r=>r.planId===command.current);
    return `<section class="command-report">
      <div class="line tools"><span class="label">本次命令</span><b>${stage}</b><div class="grow"></div>
        <small>${["checking","conflict"].includes(command.phase)?`已取得核对结论 ${Object.keys(command.checks).length-failed(command).length}`:`已提案 ${proposals}`} / ${rows.length} 席</small></div>
      ${run.error?`<p class="warning">${esc(run.error)}</p>`:""}
      ${task.demo?"":`<p class="small">提案与讨论 · ${task.maxTokens?esc(task.maxTokens)+" token / 次":"模型默认"}　执行与终选 · ${esc(task.agent.maxTokens)} token / 次</p>`}
      ${command.phase==="unresolved"?`<p>${esc(run.execution.error)}</p>`:""}
      ${issues?`<details class="command-conflicts" ${pending&&!plan?"open":'data-log="checks"'}><summary>${task.commandException?"宪法核对记录 · 你已确认本次例外":command.phase==="dismissed"?"宪法核对记录 · 命令已停止":"请核对可能的冲突或未完成的检查"}</summary>${issues}</details>`:""}
      ${current?`<div class="command-plan"><b>${plan?"获选提案":"审议提案"} ${esc(current.planId)} · ${esc(current.title)}</b>
        <small>${name(current.model)} · 权重 ${(weight(current.model).units/100).toFixed(2)}</small>
        <p class="verbatim">${esc(current.content)}</p></div>`:""}
      ${pending?`<p>${plan?"执行前可再次核对提案、文件范围和测试。最终写入仍由你确认。":"流程已暂停。请检查冲突提示和未完成的核对。只有你可以批准本次例外。"}</p>
        <div class="line tools">
        ${command.canRecheck?btn("commandRecheck",`重试失败的 ${failed(command).length} 席`,"primary compact"):""}
        ${plan?btn("agentStart","下令执行","primary"):btn("commandException","核对本次例外",command.canRecheck?"outline compact":"primary")}
        ${btn("commandDismiss","停止本次命令","outline compact")}</div>`:""}
      ${(proposals||rows.some(r=>r.error))?`<details data-log="plans"><summary>查看各席提案和审议进度</summary>
        ${rows.map(r=>{
          const t=topics.get(r.planId);
          const verdict=t?.challenged?"否决率超过 P，本提案已淘汰":r.planId===command.selected?(command.ranking?"已获选":"已通过"):t?.result?.outcome==="yes"?"已通过":t?.result?
            (t.result.outcome==="disputed"?"意见分歧":"未通过"):t?"审议中":r.title?"未审议":r.error?"提交失败":"尚未提交";
          return `<details data-log="plan-${r.planId}"><summary>${r.planId} · ${name(r.model)} · ${verdict} · ${esc(r.title)}</summary>
            <p class="verbatim">${esc(r.content||r.error)}</p></details>`;
        }).join("")}</details>`:""}
      ${!pending&&state==="finished"&&!run.execution.members.length&&!task.demo?btn("reconsider","调整命令","link"):""}
    </section>${research(command.minority,state)}`;
  }
  function confirm(run,exception) {
    return `<p class="verbatim">${esc(run.task.prompt)}</p>
      ${exception?`<p class="verbatim">${esc(run.task.criteria)}</p>
        <p>目标目录 · ${esc(run.task.agent.folder)}</p><pre>${esc(run.task.agent.checks.join("\n")||"未指定测试")}</pre>
        <h3>当前宪法</h3><p class="verbatim">${esc(run.task.constitution)}</p>
        <h3>核对结果</h3>${conflicts(run.command)}
        <p>确认后，仅本次冲突部分以你的命令为准。议员会继续提案和讨论，${run.task.autoExecute?"获选后自动在已授权副本执行。写入仍需你确认。":"不能修改宪法、扩大权限或自动执行。"}</p>`:
        "<p>结束本次命令，不执行也不写入。常驻宪法不变。</p>"}
      <div class="actions">${btn("close","取消","outline")}${btn(exception?"confirmException":"confirmDismiss",
        exception?"确认本次例外并征集提案":"确认停止","primary",`data-id="${esc(run.id)}"`)}</div>`;
  }
  return {limitPanel,report,confirm,recheck};
}
