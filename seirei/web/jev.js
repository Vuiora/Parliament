const phases={review:"全院讨论",execution:"议员执行中",initial:"独立表决",veto:"否决方发言",counter:"征集反驳",dialogue:"双方对话",
  revote:"全院复投",challenge:"发起质疑",finished:"本题表决完成"};
const roles={review:"提案意见",veto:"否决理由",counter:"支持方反驳",reply:"否决方回应",closing:"支持方总结",challenge:"质疑"};
const decision={yes:"通过",no:"否决",disputed:"意见分歧",absent:"无有效票"};
const title=id=>id==="motion"?"原议题":id.startsWith("C")?"提案 "+id:"方案 "+id;
const mode=cfg=>cfg.mode==="native"?"原生 Jev 1.14":"各席独立判断";
const required=(n,cfg)=>Math.max(cfg.minSeats,Math.ceil(n*cfg.percent/100));

export function minorityHint(n,cfg) {
  if (!Number.isInteger(cfg.minSeats)||!Number.isInteger(cfg.percent)||cfg.minSeats<2||cfg.minSeats>500||
      cfg.percent<1||cfg.percent>49) return "请填写有效的联署人数和比例。";
  if (!n) return "确定本轮议员名单后计算联署门槛。";
  const seats=required(n,cfg);
  return `全院 ${n} 席，同一方向需 ${seats} 席联署。`+
    (2*seats>=n?"当前门槛达到或超过半数，无法组成少数派。":"");
}

export function minorityRequests(n,cfg) {
  if (!cfg) return 0;
  const max=Math.floor((n-1)/2), need=required(n,cfg);
  // One nomination, signature, finding and ballot per dissenter, one draft per group.
  return max<need?0:n*(4*max+Math.floor(max/need));
}

export function selection(cfg,models) {
  return {...cfg,goals:Object.fromEntries(models.filter(m=>cfg.goals?.[m]?.trim()).map(m=>[m,cfg.goals[m].trim()]))};
}

// Each question can have a first ballot, one speech/response per seat, a challenge
// and at most K pairs of replies and chamber votes. Every eligible plan is a new question.
export function requests(seats,cfg,plan,direct=false) {
  const perTopic=2*seats+1+Math.min(cfg.maxBattles,Math.max(0,seats-1))*(seats+2);
  return (direct?0:perTopic)+(plan?seats*(plan.steps+perTopic):0);
}

export function views({esc,btn,modelName,parties,weight}) {
  const name=m=>esc(modelName(m));
  function researchSettings(cfg,n) {
    return `<div class="minority-settings">
      <label><input id="minorityEnabled" type="checkbox" ${cfg?"checked":""}>少数派独立研究</label>
      <small>每案终投后，若否决票少于通过票，反对者可联署一个替代方向。达标后仅由联署者研究和表决，结果独立展示。额外调用按实际用量计费。</small>
      ${cfg?`<div class="jev-controls">
        <label>最低联署人数<input type="number" data-minority="minSeats" required min="2" max="500" step="1" value="${esc(cfg.minSeats)}"></label>
        <label>占全院至少 (%)<input type="number" data-minority="percent" required min="1" max="49" step="1" value="${esc(cfg.percent)}"></label>
      </div><b id="minorityHint" aria-live="polite">${minorityHint(n,cfg)}</b>`:""}
    </div>`;
  }
  function editor(cfg,models,groups,{direct=false,advice=false,minority=false}={}) {
    return `<article class="jev-settings">
      <div class="line tools"><h2>Jev 决策</h2><span class="label">通过 / 否决</span></div>
      <label>表决方式<select data-jev="mode" aria-label="表决方式">
        <option value="member" ${cfg.mode==="member"?"selected":""}>各席模型独立判断</option>
        <option value="native" ${cfg.mode==="native"?"selected":""}>原生 Jev 1.14 判断 · 各席模型发言</option>
      </select></label>
      <div class="jev-controls">${[["forkEvery","每几次决定分支",1,100],["vetoPercent","否决阈值 P (%)",0,100],["maxBattles","每题最多辩论",1,10]].map(([key,label,min,max])=>
        `<label>${label}<input type="number" required data-jev="${key}" min="${min}" max="${max}" step="1" value="${esc(cfg[key])}"></label>`).join("")}</div>
      <p class="small">${direct?"用户任务免投票。":""}否决票数 ÷ 有效票数严格超过 P 时，${advice?"咨询暂停，等你决定。":"停止当前方案，继续审议其他候选。"}未超过时先广播否决理由，有依据的反驳按否决者权重依次辩论，每场后全院复投。每席单独保存本题的对话分支。</p>
      ${minority?researchSettings(cfg.minority,models.length):""}
      ${models.length?`<details><summary>各席决策目标 · 默认沿用派系（${models.length} 席）</summary>
      <div class="jev-goals">${models.map(m=>`<label>${name(m)} · ${esc(parties[groups[m]])}<input data-goal="${esc(m)}" maxlength="240" value="${esc(cfg.goals?.[m])}" placeholder="选填，例：优先验证测试能否覆盖边界"></label>`).join("")}</div></details>`:""}
    </article>`;
  }

  function confirm(cfg,models,plan,{direct=false,advice=false,command=false,check=false,priority=false}={}) {
    const n=models.length;
    if (advice) plan=null;
    const ranking=priority&&plan;
    const extra=minorityRequests(n,cfg.minority);
    const commandMax=n*((check?2:1)+n+requests(n,cfg))+(ranking?2*n+requests(n,cfg,plan,true):0)+extra;
    return `<p><b>${mode(cfg)}</b> · 每 ${cfg.forkEvery} 次决定分支，否决率超过 ${cfg.vetoPercent}% ${advice?"由你决定":"仅淘汰本案，议会继续审议其余候选"}。每题最多 ${cfg.maxBattles} 场辩论，全院共享发言，按最后一轮计票。</p>
      ${cfg.mode==="native"?"<p>每席的材料、目标和对话会经 OpenRouter 发送给 TypeSafe Jev 判断，按席计费。各席原模型负责发言与执行。</p>":""}
      ${command&&cfg.minority?`<p><b>少数派独立研究</b> · ${minorityHint(n,cfg.minority)}仅组内表决，不进入排名或执行。下方总数包含最多 ${extra} 次研究请求，提案估价未包含这笔费用。</p>`:""}
      ${ranking?`<p>${command?"提案和代码终选分别":"代码终选"}对全部通过方案排序。各席原模型独立给出完整排名，每轮最多 ${n} 次请求。超过全院半数有效才按票权计分，同分先比较首选票权，仍并列第一由你裁决。</p>`:""}
      ${command?`<p class="warning">${n} 席各提一案。${check?"另有每席一次冲突核对，发现问题会暂停。":""}每案全体发言、投票，必要时辩论复投。${ranking?"含执行、终选和两轮排名，":""}最多 ${commandMax} 次请求，不含限流重试${ranking?"和手动补征":"和后续执行"}。</p>`:`<p class="warning">${direct?"首步执行":"首轮判断"} ${models.length} 次。含发言、复投${plan?"、执行与逐案终选":""}${ranking?"、排名":""}，最多 ${requests(n,cfg,plan,direct)+(ranking?n:0)} 次请求，不含限流重试和手动补征。请留意多轮费用。</p>`}`;
  }

  function result(run) {
    const j=run.jev, cfg=run.task.jev;
    const forkCount=Object.values(j.threads).reduce((n,b)=>n+b.length-1,0);
    const challenge=j.topics.find(t=>t.id==="motion"&&t.challenged);
    const line=m=>`<div class="jev-line ${m.role}"><b>#${m.id} · ${roles[m.role]} · ${name(m.model)}</b>
      ${m.replyTo?`<small>回应 #${m.replyTo}</small>`:""}<p>${esc(m.text)}</p></div>`;
    function score(round,i) {
      if (!round) return "";
      return `<div class="jev-score"><b>${i?`第 ${i} 场复投`:"首轮"}</b>
        <span class="positive">通过 ${round.yes}</span><span class="negative">否决 ${round.no}</span>
        <span>${round.valid?`否决率 ${(100*round.no/round.valid).toFixed(2)}% · P ${cfg.vetoPercent}%`:""}${round.valid?" · ":""}${round.challenged?"超过否决阈值 P":decision[round.outcome]}</span></div>`;
    }
    return `<section class="jev-log">
      <div class="line tools"><h3>${mode(cfg)}</h3><span class="label">${run.state==="cancelled"?"已停止":run.state==="failed"?"已中断":phases[j.phase]}</span>
      <small>全院广播 ${j.messages.length} 条 · ${forkCount} 个分支</small></div>
      ${challenge?`<div class="jev-warning"><b>${esc(title(challenge.id))}受到质疑 · ${run.task.presidentMode?"由你决定":"方案已停止"}</b>
        <p>否决票超过有效票的 ${cfg.vetoPercent}%。${esc(challenge.question||"正在整理需要澄清的问题。")}</p>
        ${run.state==="finished"&&!run.task.presidentMode?btn("reconsider","修订复议","primary compact"):""}</div>`:""}
      ${j.topics.map(t=>{
        const feed=j.messages.filter(m=>m.topic===t.id);
        const reviews=feed.filter(m=>m.role==="review");
        const objections=feed.filter(m=>m.role==="veto");
        return `<div class="jev-topic"><b>${esc(title(t.id))} · ${t.battles.length} / ${cfg.maxBattles} 场辩论</b>
          ${t.challenged&&t.id!=="motion"?`<p class="jev-warning">否决率超过 ${cfg.vetoPercent}%，${t.id.startsWith("C")?"本提案已淘汰":"该方案已停止"}。其他候选不受影响。${esc(t.question||"")}</p>`:""}
          ${reviews.length?`<details data-log="${esc(t.id)}-review"><summary>投票前讨论 · 已广播 ${reviews.length} 条意见</summary><div class="jev-feed">${reviews.map(line).join("")}</div></details>`:""}
          ${score(t.rounds[0],0)}
          ${objections.length?`<details data-log="${esc(t.id)}-veto"><summary>否决发言 · 已广播至 ${run.rows.length} 席（${objections.length} 条）</summary>
            <div class="jev-feed">${objections.map(line).join("")}</div></details>`:""}
          ${t.battles.map((battle,i)=>{
            const exchange=feed.filter(m=>m.id===battle.objection||m.id>=battle.counter&&m.id<(t.battles[i+1]?.counter??Infinity)&&m.role!=="challenge");
            return `<details data-log="${esc(t.id)}-${i}"><summary>第 ${i+1} 场 · ${name(battle.no)}（否决 · 权重 ${(weight(battle.no).units/100).toFixed(2)}）与 ${name(battle.yes)}（支持）</summary>
              ${exchange.map(line).join("")}</details>${score(t.rounds[i+1],i+1)}`;
          }).join("")}
          ${!t.challenged&&objections.length&&!t.battles.length&&t.result?.scores.yes.votes&&j.phase==="finished"?"<small>未收到可配对的反驳，保留首轮结果。</small>":""}</div>`;
      }).join("")}
      ${j.errors.length?`<details data-log="errors"><summary>未完成的发言 · ${j.errors.length}</summary>${j.errors.map(e=>`<p>${name(e.model)} · ${roles[e.stage]} · ${esc(e.error)}</p>`).join("")}</details>`:""}
      <details data-log="forks"><summary>议员目标与对话分支 · 每 ${cfg.forkEvery} 次有效决定保存</summary>
        <p class="small">每个分支继承原问题、此前的个人决定和全院广播。仅在当前服务的任务记录内保存。</p>
        <div class="jev-feed">${Object.entries(j.threads).map(([m,chain])=>`<div class="jev-thread"><b>${name(m)}</b><p>${esc(j.goals[m])}</p>
          ${chain.map((branch,i)=>`<div><small>${i?`分支 ${i} · 继承 ${branch.at} 票和 ${branch.heard} 条广播`:"起始对话"}</small> ${branch.turns.map(v=>`<span class="${v.choice==="yes"?"positive":"negative"}">${esc(title(v.topic))} ${v.battle?"第 "+v.battle+" 场":"首轮"} · ${decision[v.choice]}</span>`).join(" ")}</div>`).join("")}</div>`).join("")}</div>
      </details></section>`;
  }
  return {editor,confirm,result};
}
