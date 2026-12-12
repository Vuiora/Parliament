const stageName = stage => stage==="command"?"通过提案":"终选方案";
const points = units => (units/100).toFixed(2);
const get = (run,stage) => stage==="command"?run.command?.ranking:run.execution.final?.ranking;

export function views({esc,btn,modelName}) {
  function caption(run,stage,id) {
    if (stage==="command") return run.rows.find(row=>row.planId===id)?.title;
    return get(run,stage).titles?.[id]||"";
  }
  function panel(run,stage) {
    const r=get(run,stage);
    if (!r) return "";
    const attrs=`data-id="${stage}"`;
    const active=r.state==="ranking", done=run.state==="finished";
    const valid=r.rows.filter(row=>row.state==="ranked").length;
    const retry=r.state==="needsRanks", tie=r.state==="rankTie";
    const top=r.scores[0]?.points||1;
    const title=active?"正在收集排名":retry?"有效排名不足":tie?"并列第一":r.winner?
      (r.ruling?"用户裁决":"优先采用")+" · "+r.winner:"已停止";
    return `<section class="priority" aria-label="${stageName(stage)}优先级">
      <div class="line tools"><h3>${stageName(stage)} · 全院优先级</h3><div class="grow"></div>
        <b class="label">${esc(title)}</b></div>
      <p>${r.ids.length} 案通过 · 有效排名 ${valid} / ${r.rows.length} 席 · 至少需要 ${r.required} 席</p>
      ${r.scores.length?`<div class="priority-table"><table><thead><tr><th>名次</th><th>议案</th><th>加权得分</th><th>首选票权</th></tr></thead>
        <tbody>${r.scores.map(item=>`<tr class="${item.id===r.winner?"leading":""}">
          <td>${item.rank}</td><td><b>${esc(item.id)}</b> ${esc(caption(run,stage,item.id))}</td>
          <td>${points(item.points)}<svg aria-hidden="true" width="100%" height="4"><rect width="${item.points/top*100}%" height="4" rx="2"/></svg></td>
          <td>${points(item.first)}</td></tr>`).join("")}</tbody></table></div>`:""}
      <small>${r.ids.length===1?"仅一案通过，完整排名过半即可选定。":
        `每席从首选到末位给 ${r.ids.length-1} 至 0 分，乘本席票权后求和。同分先比较首选票权，仍并列第一由你裁决。`}</small>
      ${r.excerpt?'<p class="contested">排序材料含节选，获选后使用完整原案。</p>':""}
      ${done&&retry?`<p>已暂停，保留有效排名。只向缺少有效排名的议员补征。</p>${btn("rankReview","补征排名","outline compact",attrs)}`:""}
      ${done&&tie?`<p>${esc(r.ties.join("、"))} 得分和首选票权均相同，等待你裁决。</p>${btn("rankReview","裁决并列第一","primary compact",attrs)}`:""}
      <details data-log="priority-${stage}"><summary>逐席排名与票权</summary>
        <div class="priority-orders">${r.rows.map(row=>`<div><b>${esc(modelName(row.model))} · 票权 ${points(row.units)}</b>
          <span>${esc(row.order?.join(" › ")||row.error||(row.state==="cancelled"?"已停止":"等待排名"))}</span></div>`).join("")}</div>
      </details></section>`;
  }
  function confirm(run,stage) {
    const r=get(run,stage), tie=r.state==="rankTie";
    const missing=r.rows.filter(row=>row.state!=="ranked");
    const auto=stage==="command"&&run.task.autoExecute;
    return `${tie?`<label>选择并列第一的${stageName(stage)}<select id="priorityChoice">
      <option value="">请选择</option>${r.ties.map(id=>`<option value="${esc(id)}">${esc(id)} · ${esc(caption(run,stage,id))}</option>`).join("")}</select></label>`:
      `<p>向 ${missing.length} 席重新发送同一批已通过的候选材料，每席一次排名请求，遇限流最多追加两次重试。${run.task.demo?"离线示例不计费。":"可能产生额外费用。"}</p>
       <pre>${esc(missing.map(row=>row.model).join("\n"))}</pre>`}
      <p>${auto?"确定第一名后，全院将自动在原授权副本中执行、测试并终选。":stage==="final"?"只会选出待预览的结果。":"确定第一名后等待你下令。"}写入仍需另行确认。</p>
      <div class="actions">${btn("close","取消","outline")}${btn("rankConfirm",tie?"确认裁决":"确认补征","primary",
        `data-id="${esc(run.id)}" data-stage="${stage}" data-action="${tie?"chooseRank":"retryRank"}"`)}</div>`;
  }
  return {panel,confirm};
}
