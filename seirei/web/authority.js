// Only an original user request can enter presidential consultation.
export function route(d) {
  if (d.kind!=="decision"||d.source) return "task";
  if (d.commandMode===true) return "command";
  if (d.presidentMode===true) return "advice";
  return d.agent?"direct":"constitution";
}

export function views({esc,btn,icon}) {
  function switchMode(d) {
    if (route(d)==="task") return "";
    if (route(d)==="command") return `<div class="authority-switch"><div><b>命令与宪法同级 · 仅本次有效</b>
      <p>命令本身不表决。有宪法时，各席先核对冲突。发现问题会暂停，只有你能确认本次例外。</p></div></div>`;
    const agent=Boolean(d.agent);
    return `<div class="authority-switch">
      <div><b>${d.presidentMode?"总统模式":"宪法模式"}</b>
        <p>${d.presidentMode?"议会只提供建议，最终由你决定。":agent?"直接执行你的任务，仅表决议员生成的方案。":"你的需求直接生效，议会无权表决或修改。"}</p>
      </div>
      <label><input id="presidentMode" type="checkbox" role="switch" ${d.presidentMode?"checked":""}>总统模式</label>
    </div>`;
  }

  function snapshot(text,action=false) {
    if (!action&&!text) return "";
    return `<div class="authority-note">
      ${text?`<details><summary>${action?"常驻宪法 · 已生效":"本次使用的项目宪法"} · ${text.length} 字</summary>
        <p class="verbatim">${esc(text)}</p></details>`:"<small>尚未设置常驻宪法</small>"}
      ${action?btn("constitution","管理宪法","link"):""}</div>`;
  }

  function editor(d,saved,project) {
    return `<div class="columns charter"><article>
      <div class="line heading">${icon("prompt")}<h2>常驻宪法</h2>
        <span class="label">${saved?"已生效":"尚未设置"}</span></div>
      <label for="question">用户需求</label>
      <textarea id="question" maxlength="8000" rows="10" placeholder="例如，保留所有公开接口，新增功能要有回归测试。所有方案都应遵守这些需求。">${esc(d.prompt)}</textarea>
      <p class="small">这里是完整的宪法正文。可以追加或修改条款，保存后用于本项目的后续任务。保存不会调用模型。</p>
      <div class="line tools">
        ${btn("saveConstitution",icon("check",16)+"保存宪法","primary")}
        ${saved?btn("resetConstitution","恢复已保存内容","outline compact")+btn("clearConstitution","清空宪法","link"):""}
      </div>
    </article>
    <article><h2>${esc(project)} · 项目规则</h2>
      <p>宪法保存在本机，重启后继续有效。后续线上任务会将全文发送给相关模型，请勿填写密钥或敏感数据。</p>
      <p>保存后再选择具体任务。议员只能评审方案，文件写入始终由你确认。</p>
      ${saved?`<details><summary>查看当前生效内容</summary><p class="verbatim">${esc(saved)}</p></details>`:""}
      ${btn("propose","征集模型方案","outline wide") + btn("agent","发起文件夹任务","outline wide") + btn("new","新建代码评测","outline wide")}
    </article></div>`;
  }

  function advisory(run) {
    if (!run.task.presidentMode) return "";
    const pending=run.state==="finished"&&run.userDecision==="pending";
    const label={dismiss:"你已放弃本次需求",adopt:"你已将本次需求设为项目宪法",continue:"你已决定继续执行"}[run.userDecision];
    const blocked=run.veto?.challenged;
    return `<section class="authority-advice">
      <b>总统模式 · ${label||(pending?"等待你的决定":"议会意见仅供参考")}</b>
      ${pending?`<p>${blocked?"否决率超过阈值 P，已暂停。":""}任何票数都不能替你做决定。${run.execution?"继续后议员才会收到所需文件正文并运行指定测试。":run.task.demo?"离线演示不改变宪法。":"采用将以这份需求替换当前宪法。"}</p>
        <div class="line tools">
          ${run.execution?btn("agentStart","继续执行","primary compact"):run.task.demo?"":btn("adoptAdvice","采用为宪法","primary compact")}
          ${btn("dismissAdvice","不继续","outline compact")}
          ${!run.task.demo?btn("reconsider","修改需求","link"):""}
        </div>`:""}</section>`;
  }
  return {switchMode,snapshot,editor,advisory};
}
