import test from "node:test";
import assert from "node:assert/strict";
import {performance, hasWeight, agenda, weightedVotes, affiliations, division, partyFor, parties,
  profileIds, adjudicate, revisionDraft, topSettings, proposalAgenda, positions} from "../seirei/web/council.js";

const high = "google/gemini-4-carbon";
const low = "meta-llama/llama-3.2-3b-instruct";
const missing = "example/no-rating";
const neutral = "openai/gpt-4o";
const equal = ["openai/gpt-6-sol","anthropic/claude-haiku-5.5","qwen/qwen3.5-flash-02-23","x-ai/grok-4.3","anthropic/claude-haiku-4.5"];

test("seats fill complete rings clockwise, including the bottom half and closing gap",()=>{
  assert.deepEqual(positions(0),[]);
  const cardinal=positions(4).map(p=>[Math.round(p.x),Math.round(p.y)]);
  assert.deepEqual(cardinal,[[320,104],[536,320],[320,536],[104,320]]);
  const seats=positions(90);
  const rings=[144,216,288].map(radius=>seats.filter(p=>p.radius===radius));
  assert.deepEqual(rings.map(r=>r.length),[20,30,40]);
  for (const ring of rings) {
    const step=2*Math.PI/ring.length;
    ring.forEach((p,i)=>{
      const next=ring[(i+1)%ring.length];
      assert.ok(Math.abs((next.angle-p.angle+2*Math.PI)%(2*Math.PI)-step)<1e-10);
    });
  }
});

test("seats never overlap each other, the center label, or the outer border",()=>{
  for (const n of [1,2,3,6,22,23,62,63,90,200,500,2000]) {
    const points=positions(n);
    assert.equal(points.length,n);
    for (const [i,p] of points.entries()) {
      const distance=Math.hypot(p.x-320,p.y-320);
      assert.ok(p.r>0&&distance-p.r>108&&distance+p.r<316);
      if (i) assert.ok(p.angle>=points[i-1].angle);
      for (let j=0;j<i;j++) {
        const q=points[j];
        assert.ok((p.x-q.x)**2+(p.y-q.y)**2>(p.r+q.r)**2);
      }
    }
  }
});

test("exact ID lookup distinguishes a real 1.00 weight from an unrated model", () => {
  assert.equal(performance(high).score,1538.9);
  assert.equal(performance(low).score,1109.5);
  assert.equal(hasWeight(neutral),true);
  assert.equal(performance(neutral).units,100);
  assert.equal(hasWeight(missing),false);
  assert.equal(hasWeight(low+":free"),false);
  assert.equal(performance(missing).units,0);
  assert.equal(performance(missing,true).units,100);
  assert.equal(performance(low+":free").score,null);
  assert.equal(performance("cohere/command-r-08-2024").score,null);
});

test("Astra borrows the strongest Fable weight but keeps its own seat and exact ID", () => {
  const astra="openai/gpt-6.3-astra";
  const fable="anthropic/claude-fable-5.1";
  assert.equal(hasWeight(astra),true);
  assert.equal(performance(astra).score,performance(fable).score);
  assert.equal(performance(astra).units,180);
  assert.match(performance(astra).label,/指定权重.*claude-fable-5\.1/);
  assert.equal(partyFor(astra),"build");
  assert.equal(hasWeight(astra+":batch"),false);
  assert.equal(hasWeight("~openai/gpt-astra-latest"),false);
  assert.equal(division([{model:astra,state:"yes"},{model:fable,state:"no"}]).chamber,"tie");
  assert.deepEqual(agenda([low,astra,fable].map(model=>({model,state:"proposed"}))).map(r=>r.model),
    [astra,fable,low]);
});

test("only completed proposals occupy seats, in descending order with stable ties", () => {
  const rows = [low,missing,"other/same",high].map(model=>({model,state:"proposed"}));
  rows.unshift({model:high,state:"error"});
  assert.deepEqual(agenda(rows).slice(0,4).map(r=>r.model), [high,low,missing,"other/same"]);
  assert.deepEqual(proposalAgenda({task:{},rows},4).eligible.map(r=>r.model),[high,low]);
  assert.equal(agenda(rows).at(-1).state,"error");
  assert.equal(rows[0].state,"error");
});

test("both Top K modes grant every selected model a seat regardless of the old manual limit",()=>{
  const rows=agenda(profileIds.filter(hasWeight).slice(0,8).map(model=>({model,state:"proposed"})));
  for (const topKMode of ["price","performance",undefined]) {
    const task={topK:8,topKMode};
    const full=proposalAgenda({task,rows},3);
    assert.equal(full.seats,8);
    assert.deepEqual(full.eligible,rows);
    const partial=proposalAgenda({task,rows:rows.map((r,i)=>i===1?{...r,state:"error"}:r)},2);
    assert.equal(partial.seats,8);
    assert.equal(partial.complete,7);
    assert.deepEqual(partial.eligible,rows.filter((_,i)=>i!==1));
  }
  assert.equal(proposalAgenda({task:{allModels:true},rows},3).eligible.length,3);
  assert.equal(proposalAgenda({task:{},rows},2).eligible.length,2);
});

test("automatic and added members share one seat each and retain their selection on revision",()=>{
  const task={topK:2,topKMode:"performance",models:[high,low,neutral],extraModels:[low,neutral],
    prompt:"议题",maxTokens:1024,paidOnly:false,estimate:{quoteId:"old"}};
  const rows=task.models.map(model=>({model,state:"proposed"}));
  const agenda=proposalAgenda({task,rows},1);
  assert.equal(agenda.seats,3);
  assert.deepEqual(agenda.eligible.map(r=>r.model),[high,neutral,low]);
  const ballot=topSettings(task,512);
  assert.deepEqual(ballot.extraModels,[low,neutral]);
  ballot.extraModels.pop();
  const revision=revisionDraft({id:"original",task});
  assert.deepEqual(revision.extraModels,[low,neutral]);
  assert.deepEqual(revision.models,[]);
  assert.equal(revision.estimate,undefined);
});

test("subsequent ballots and revisions keep Top K strategy and discard the old quote",()=>{
  const task={topK:5,topKMode:"performance",maxTokens:1024,paidOnly:true,
    prompt:"议题",models:[high],estimate:{quoteId:"old"}};
  const next=topSettings(task,512);
  assert.deepEqual(next,{topK:5,topKMode:"performance",maxTokens:512,paidOnly:true});
  assert.equal(topSettings({topK:5}).topKMode,"price");
  const revision=revisionDraft({id:"prior",task});
  assert.equal(revision.topKMode,"performance");
  assert.equal(revision.topK,5);
  assert.equal(revision.estimate,undefined);
});

test("weight can change the verdict, failed seats and abstentions never count", () => {
  const rows = [{model:high,state:"yes"}, {model:low,state:"no"},
    {model:"mistralai/ministral-8b-2512",state:"no"}, {model:high,state:"abstain"},
    {model:high,state:"error"}, {model:high,state:"cancelled"}];
  const w=weightedVotes(rows);
  assert.ok(w.yes>w.no);
  assert.equal(w.yes,performance(high).units);
  assert.equal(w.no,performance(low).units+performance(rows[2].model).units);
  assert.equal(weightedVotes(rows.slice(3)).percent,null);
  const unknown=[{model:missing,state:"yes"},{model:"x/y",state:"no"}];
  assert.equal(weightedVotes(unknown).percent,null);
  assert.equal(division(unknown).active,0);
  assert.equal(division(unknown).outcome,"absent");
  assert.equal(division(unknown,{},"finished",true).w.percent,50);
  assert.equal(division([...unknown,{model:low,state:"no"}]).valid,1);
});

function outcome(votes,state="finished") {
  const rows=[], groups={};
  for (const [party,states] of Object.entries(votes)) {
    for (const code of states) {
      const model=[...equal,neutral,low][rows.length];
      groups[model]=party;
      rows.push({model,state:({y:"yes",n:"no",a:"abstain",x:"error",c:"cancelled",w:"waiting"})[code]});
    }
  }
  return division(rows,groups,state);
}

test("only independent matching majorities can pass or reject a motion",()=>{
  assert.equal(outcome({build:"yyyy",reason:"n",lean:"n"}).outcome,"disputed");
  assert.equal(outcome({build:"nnnn",reason:"y",lean:"y"}).outcome,"disputed");
  assert.equal(outcome({build:"yy",reason:"yy",lean:"nnn"}).outcome,"yes");
  assert.equal(outcome({build:"nn",reason:"nn",lean:"yyy"}).outcome,"no");
  assert.equal(outcome({build:"yy",reason:"n"}).outcome,"disputed");
  assert.equal(outcome({build:"yy",reason:"n",lean:"n"}).outcome,"disputed");
});

test("tied caucus keeps one seat, absent caucus has none, pending and cancelled results do not pass",()=>{
  const report=outcome({build:"yy",reason:"ny",general:"xa"});
  assert.equal(report.active,2);
  assert.equal(report.agree,1);
  assert.equal(report.reject,0);
  assert.equal(report.outcome,"disputed");
  assert.equal(outcome({lean:"x",build:"a"}).outcome,"absent");
  assert.equal(outcome({lean:"yw"}).outcome,"pending");
  assert.equal(outcome({lean:"y"},"running").outcome,"pending");
  assert.equal(outcome({lean:"yc"}).outcome,"stopped");
  assert.equal(outcome({lean:"y"},"cancelled").outcome,"stopped");
});

test("membership is independent from votes and frozen before subsequent reclassification",()=>{
  const roster={[high]:"reason",[low]:"reason"};
  const frozen=affiliations([high,low],roster);
  roster[high]="build";
  const rows=[{model:high,state:"yes"},{model:low,state:"no"}];
  assert.equal(division(rows,frozen).outcome,"yes");
  assert.equal(division(rows,roster).outcome,"disputed");
  assert.equal(partyFor("vendor/future"),"general");
  assert.equal(partyFor("vendor/future",{"vendor/future":"unknown"}),"general");
});

test("offline 90 seat example demonstrates conflicting majorities",()=>{
  const rows=Array.from({length:90},(_,i)=>({model:"demo/seat-"+String(i+1).padStart(2,"0"),
    state:i<57?"yes":i<86?"no":"abstain"}));
  const result=division(rows);
  assert.equal(result.chamber,"yes");
  assert.equal(result.blocs,"no");
  assert.equal(result.outcome,"disputed");
});

test("the offline roster covers all five caucuses and survives JSON transfer",()=>{
  const groups=affiliations(profileIds);
  assert.equal(Object.keys(groups).length,466);
  assert.deepEqual(new Set(Object.values(groups)),new Set(Object.keys(parties)));
  assert.deepEqual(affiliations(profileIds,JSON.parse(JSON.stringify(groups))),groups);
});

test("only a disputed result allows a single reasoned ruling without altering ballots",()=>{
  const run={state:"finished",rows:[{model:high,state:"yes"},{model:low,state:"no"}]};
  const record={groups:{[high]:"build",[low]:"lean"}};
  const original=structuredClone(run);
  for (const [choice,reason] of [["yes","   "],["abstain","undecided"]]) {
    assert.throws(()=>adjudicate(run,record,choice,reason),/理由/);
  }
  const updated=adjudicate(run,record,"no","  缺少验证  ");
  assert.deepEqual(run,original);
  assert.equal(updated.ruling.reason,"缺少验证");
  assert.equal(updated.ruling.choice,"no");
  assert.equal(division(run.rows,updated.groups).outcome,"disputed");
  assert.equal(record.ruling,undefined);
  assert.throws(()=>adjudicate(run,updated,"yes","再改一次"),/无需裁决/);
  assert.throws(()=>adjudicate({...run,state:"voting"},record,"yes","同意"),/无需裁决/);
  assert.throws(()=>adjudicate({...run,rows:run.rows.slice(0,1)},record,"no","反对"),/无需裁决/);
});

test("revision drafts preserve material, never carry votes, pricing confirmation or a demo call",()=>{
  const task={models:["a/1"],prompt:"原议题",criteria:"表决要求",
    statement:{topic:"主题",background:"背景",content:"待修改的原文"},source:{model:"author/1"},
    topK:3,paidOnly:true,maxTokens:512,estimate:{quoteId:"stale"}};
  const draft=revisionDraft({id:"previous",task,rows:[{reason:"private"}]});
  assert.equal(draft.revision,"previous");
  assert.deepEqual(draft.models,[]);
  assert.equal(draft.topK,3);
  assert.equal(draft.estimate,undefined);
  assert.equal(draft.source,undefined);
  assert.match(draft.prompt,/待修改的原文/);
  assert.equal(draft.criteria,"主题\n背景\n表决要求");
  assert.doesNotMatch(JSON.stringify(draft),/author|private|stale/);
  const demo=revisionDraft({id:"sample",task:{demo:true,prompt:"模拟",models:["demo/opal"]}});
  assert.equal(demo.demo,false);
  assert.deepEqual(demo.models,[]);
  const code=revisionDraft({id:"code",task:{source:{model:"author/2"},models:[high,missing],
    prompt:"是否采用该代码方案完成以下任务？\n优化展示"}});
  assert.equal(code.prompt,"");
  assert.match(code.criteria,/优化展示/);
  assert.deepEqual(code.models,[high]);
  assert.deepEqual(topSettings({topK:1,extraModels:[low,missing]}).extraModels,[low]);
});
