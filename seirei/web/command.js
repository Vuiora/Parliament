const phases={checking:"核对命令与宪法",conflict:"等待确认本次例外",proposing:"各席独立提案",
  voting:"全院讨论与表决",approved:"提案已通过 · 等待下令",dismissed:"已由你停止",
  unresolved:"本轮没有可执行提案",executing:"已下令执行"};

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
  function conflicts(command) {
    return Object.entries(command.checks).filter(([,c])=>c.conflict||c.error).map(([model,c])=>
      `<p><b>${name(model)}</b> · ${esc(c.error?"核对失败，需手动检查。"+c.error:c.conflict)}</p>`).join("");
  }

  function report(run) {
    const {task,command,rows,state,jev}=run;
    const pending=state==="finished"&&run.userDecision==="pending";
    const plan=task.approvedPlan;
    const stage=state==="cancelled"?"已停止":state==="failed"?"命令流程中断":phases[command.phase];
    const issues=conflicts(command);
    const topics=new Map(jev.topics.map(t=>[t.id,t]));
    const proposals=rows.filter(r=>r.state==="proposed").length;
    const current=command.current&&rows.find(r=>r.planId===command.current);
    return `<section class="command-report">
      <div class="line tools"><span class="label">本次命令</span><b>${stage}</b><div class="grow"></div>
        <small>${command.phase==="checking"?`已核对 ${Object.keys(command.checks).length}`:`已提案 ${proposals}`} / ${rows.length} 席</small></div>
      ${run.error?`<p class="warning">${esc(run.error)}</p>`:""}
      ${task.demo?"":`<p class="small">提案与讨论 · ${task.maxTokens?esc(task.maxTokens)+" token / 次":"模型默认"}　执行与终选 · ${esc(task.agent.maxTokens)} token / 次</p>`}
      ${command.phase==="unresolved"?`<p>${esc(run.execution.error)}</p>`:""}
      ${issues?`<details class="command-conflicts" ${pending&&!plan?"open":""}><summary>${task.commandException?"你已确认仅本次例外":"请核对可能的冲突或未完成的检查"}</summary>${issues}</details>`:""}
      ${current?`<div class="command-plan"><b>${plan?"获选提案":"审议提案"} ${esc(current.planId)} · ${esc(current.title)}</b>
        <small>${name(current.model)} · 权重 ${(weight(current.model).units/100).toFixed(2)}</small>
        <p class="verbatim">${esc(current.content)}</p></div>`:""}
      ${pending?`<p>${plan?"执行前可再次核对提案、文件范围和测试。最终写入仍由你确认。":"流程已暂停。确认例外后才会征集提案，常驻宪法保持原样。"}</p>
        <div class="line tools">${plan?btn("agentStart","下令执行","primary"):btn("commandException","核对本次例外","primary")}
        ${btn("commandDismiss","停止本次命令","outline compact")}</div>`:""}
      ${(proposals||rows.some(r=>r.error))?`<details data-log="plans"><summary>查看各席提案和审议进度</summary>
        ${rows.map(r=>{
          const t=topics.get(r.planId);
          const verdict=t?.challenged?"超过 P，已停止":r.planId===command.selected?"已通过":t?.result?
            (t.result.outcome==="disputed"?"意见分歧":"未通过"):t?"审议中":r.title?"未审议":r.error?"提交失败":"尚未提交";
          return `<details data-log="plan-${r.planId}"><summary>${r.planId} · ${name(r.model)} · ${verdict} · ${esc(r.title)}</summary>
            <p class="verbatim">${esc(r.content||r.error)}</p></details>`;
        }).join("")}</details>`:""}
      ${!pending&&state==="finished"&&!run.execution.members.length&&!task.demo?btn("reconsider","调整命令","link"):""}
    </section>`;
  }
  function confirm(run,exception) {
    return `<p class="verbatim">${esc(run.task.prompt)}</p>
      ${exception?`<p class="verbatim">${esc(run.task.criteria)}</p>
        <p>目标目录 · ${esc(run.task.agent.folder)}</p><pre>${esc(run.task.agent.checks.join("\n")||"未指定测试")}</pre>
        <h3>当前宪法</h3><p class="verbatim">${esc(run.task.constitution)}</p>
        <h3>核对结果</h3>${conflicts(run.command)}
        <p>确认后，仅本次冲突部分以你的命令为准。议员会继续提案和讨论，不能修改宪法、扩大权限或自动执行。</p>`:
        "<p>结束本次命令，不执行也不写入。常驻宪法不变。</p>"}
      <div class="actions">${btn("close","取消","outline")}${btn(exception?"confirmException":"confirmDismiss",
        exception?"确认本次例外并征集提案":"确认停止","primary",`data-id="${esc(run.id)}"`)}</div>`;
  }
  return {limitPanel,report,confirm};
}
