import test from "node:test";
import assert from "node:assert/strict";
import {route,views} from "../seirei/web/authority.js";
import {views as jev,requests} from "../seirei/web/jev.js";
import {views as commands} from "../seirei/web/command.js";
import {views as priority} from "../seirei/web/priority.js";

const helpers={esc:v=>String(v??"").replaceAll("<","&lt;"),btn:act=>"["+act+"]",icon:()=>""};
const ui=views(helpers);
const task={kind:"decision",prompt:"<draft>"};
const cfg={mode:"member",vetoPercent:50,forkEvery:5,maxBattles:2};

test("a command is distinct from constitutional editing, consultation and direct execution",()=>{
  const d={...task,commandMode:true,agent:{steps:3}};
  assert.equal(route(d),"command");
  assert.match(ui.switchMode(d),/仅本次有效/);
  assert.doesNotMatch(ui.switchMode(d),/presidentMode/);
  const html=jev(helpers).confirm(cfg,["a","b"],d.agent,{command:true,check:true});
  assert.match(html,/2 席各提一案/);
  assert.match(html,new RegExp("最多 "+(2*(2+2+requests(2,cfg)))+" 次请求"));
});

test("authorization covers all debates, execution and both rounds of rankings",()=>{
  const plan={steps:3};
  const confirm=jev(helpers).confirm;
  const html=confirm(cfg,["a","b"],plan,{command:true,check:true,priority:true});
  const total=2*(2+2+requests(2,cfg))+requests(2,cfg,plan,true)+4;
  assert.match(html,new RegExp("最多 "+total+" 次请求"));
  assert.match(html,/两轮排名/);
  const direct=confirm(cfg,["a","b"],plan,{direct:true,priority:true});
  assert.match(direct,new RegExp("最多 "+(requests(2,cfg,plan,true)+2)+" 次请求"));
  assert.doesNotMatch(confirm(cfg,["a","b"],plan,{advice:true,priority:true}),/完整排名/);
});

test("ranking details preserve ties, distinguish missing ballots and escape labels",()=>{
  const controls=priority({...helpers,modelName:m=>m});
  const ids=["C1","C2"];
  const ranking={state:"rankTie",ids,ties:ids,required:2,
    scores:ids.map(id=>({id,rank:1,points:137,first:137})),
    rows:ids.map((model,i)=>({model,state:"ranked",units:137,order:i?ids.slice().reverse():ids}))};
  const run={id:"test",state:"finished",command:{ranking},task:{autoExecute:true},
    rows:ids.map(planId=>({planId,title:"<unsafe>"}))};
  const panel=controls.panel(run,"command");
  assert.match(panel,/1\.37/);
  assert.match(panel,/C2 › C1/);
  assert.match(panel,/rankReview/);
  assert.doesNotMatch(panel,/<unsafe>|leading|agentApply/);
  const confirm=controls.confirm(run,"command");
  assert.match(confirm,/选择并列第一/);
  assert.match(confirm,/自动/);
  assert.doesNotMatch(confirm,/<unsafe>/);
  run.execution={members:[{option:"C1",summary:"a"},{option:"C2",summary:"b"}],
    final:{ranking:{...ranking,state:"needsRanks",scores:[],rows:[ranking.rows[0],{model:"missing",units:137,state:"error"}]}}};
  assert.match(controls.panel(run,"final"),/有效排名不足/);
  assert.match(controls.confirm(run,"final"),/向 1 席重新发送/);
  assert.doesNotMatch(controls.panel({...run,state:"running"},"final"),/rankReview/);
});

test("only the separate minority panel shows findings and internal results without execution controls",()=>{
  const controls=commands({...helpers,modelName:m=>m,weight:()=>({units:100})});
  const group={id:"C1-D1",state:"finished",title:"<report>",content:"<body>",direction:"<method>",
    members:["a","b"],lead:"a",votes:{a:"yes",b:"yes"},findings:{a:"<finding>",b:"valid"},
    result:{outcome:"yes",yes:2,no:0,valid:2,total:200,active:1,scores:{yes:{units:200,parties:["build"]}}}};
  const study={parent:"C1",opponents:["a","b"],state:"finished",groups:[group],endorsements:{a:"D1",b:"D1"},
    directions:[{id:"D1",text:"<method>",model:"a"}],errors:[{model:"b",stage:"nominate",error:"<error>"}]};
  const run={task:{commandMode:true,agent:{}},state:"running",rows:[],jev:{topics:[]},
    command:{phase:"minority",checks:{},minority:{minSeats:2,percent:20,required:2,studies:[study]}}};
  const html=controls.report(run);
  assert.match(html,/C1-D1 · &lt;report>/);
  assert.match(html,/组内通过/);
  assert.match(html,/赞成票权 100.0%/);
  assert.match(html,/2 席联署 a、b/);
  assert.doesNotMatch(html,/<(report|body|method|finding|error)>|agentStart|rankReview|agentApply/);
  group.result.outcome="insufficient";
  assert.match(controls.report(run),/有效票未过半/);
  delete run.command.minority;
  run.command.phase="voting";
  assert.doesNotMatch(controls.report(run),/少数派/);
});

test("the command limit is separate from the execution budget and respects older services",()=>{
  const controls=commands({...helpers,modelName:m=>m,weight:()=>({units:100})});
  const input='<input id="maxTokens" value="6000">';
  assert.match(controls.limitPanel(input),/提案与讨论输出上限/);
  assert.ok(controls.limitPanel(input).includes(input));
  assert.match(controls.limitPanel(input),/presetLimit/);
  assert.match(controls.limitPanel(""),/仅支持在 Top K/);
  assert.doesNotMatch(controls.limitPanel(""),/presetLimit|maxTokens/);
  const report=controls.report({task:{commandMode:true,maxTokens:6000,agent:{maxTokens:12000}},
    state:"running",command:{phase:"proposing",checks:{}},rows:[],jev:{topics:[]}});
  assert.match(report,/提案与讨论 · 6000 token/);
  assert.match(report,/执行与终选 · 12000 token/);
});

test("failed constitution checks can be retried separately on capable services",()=>{
  const controls=commands({...helpers,modelName:m=>m,weight:()=>({units:100})});
  const run={id:"abc",task:{maxTokens:8192,agent:{maxTokens:4096}},state:"finished",userDecision:"pending",
    rows:[{},{},{}],execution:{members:[]},jev:{topics:[]},command:{phase:"conflict",checks:{
      passed:{conflict:""},opposed:{conflict:"存在冲突"},failed:{error:"<format>"}}}};
  const legacy=controls.report(run);
  assert.doesNotMatch(legacy,/commandRecheck|<format>/);
  assert.match(legacy,/提示可能冲突 · 1 席/);
  assert.match(legacy,/核对未完成 · 1 席/);
  run.command.canRecheck=true;
  assert.match(controls.report(run),/commandRecheck/);
  const confirmation=controls.recheck(run);
  assert.match(confirmation,/failed/);
  assert.match(confirmation,/8192/);
  assert.match(confirmation,/confirmRecheck/);
  assert.doesNotMatch(confirmation,/passed|opposed|confirmException|agentStart/);
  assert.doesNotMatch(controls.report({...run,state:"running"}),/commandRecheck/);
  const reviewed=controls.report({...run,state:"running",userDecision:null,task:{...run.task,commandException:true},
    command:{...run.command,phase:"proposing",canRecheck:false}});
  assert.match(reviewed,/你已确认本次例外/);
  assert.match(reviewed,/不影响当前进度/);
  assert.match(reviewed,/&lt;format>/);
  assert.doesNotMatch(reviewed,/仍需核对|commandRecheck/);
});

test("commands show a separate exception gate and display the actual plan before execution",()=>{
  const controls=commands({...helpers,modelName:m=>m,weight:()=>({units:100})});
  const run={task:{...task,commandMode:true,agent:{folder:".",checks:[]}},state:"finished",userDecision:"pending",
    rows:[],execution:{members:[]},jev:{topics:[]},command:{phase:"conflict",checks:{a:{conflict:"<conflict>"}}}};
  const conflict=controls.report(run);
  assert.match(conflict,/commandException/);
  assert.doesNotMatch(conflict,/agentStart|<conflict>/);
  assert.match(controls.confirm(run,true),/confirmException/);
  run.command={phase:"approved",checks:{},current:"C1",selected:"C1"};
  run.task.approvedPlan={title:"提案甲",content:"<plan>"};
  run.rows=[{model:"a",state:"proposed",planId:"C1",...run.task.approvedPlan}];
  const ready=controls.report(run);
  assert.match(ready,/提案甲/);
  assert.match(ready,/agentStart/);
  assert.match(ready,/commandDismiss/);
  assert.doesNotMatch(ready,/commandException|<plan>/);
  assert.doesNotMatch(controls.report({...run,userDecision:"continue"}),/agentStart|commandDismiss/);
});

test("default is a local constitution editor, and only an explicit switch consults the chamber",()=>{
  assert.equal(route(task),"constitution");
  assert.equal(route({...task,presidentMode:"true"}),"constitution");
  assert.equal(route({...task,presidentMode:true}),"advice");
  assert.equal(route({...task,agent:{}}),"direct");
  assert.equal(route({...task,agent:{},presidentMode:true}),"advice");
  for (const d of [{kind:"proposals"},{kind:"code"},{...task,source:{id:"previous"},presidentMode:true}]) {
    assert.equal(route(d),"task");
    assert.equal(ui.switchMode(d),"");
  }
  const html=ui.editor(task,"<current>","<project>");
  assert.match(html,/\[saveConstitution\]/);
  assert.match(html,/\[clearConstitution\]/);
  assert.doesNotMatch(html,/<(draft|current|project)>|\[start\]/);
  assert.doesNotMatch(ui.switchMode(task),/checked/);
});

test("even a vetoed consultation permits a single user decision and keeps file execution separate",()=>{
  const run={task:{...task,presidentMode:true},state:"finished",userDecision:"pending",veto:{challenged:true}};
  assert.equal(ui.advisory({...run,task}),"");
  assert.match(ui.advisory(run),/已暂停.*\n.*\n.*adoptAdvice/);
  const html=ui.advisory({...run,execution:{}});
  assert.match(html,/agentStart/);
  assert.match(html,/dismissAdvice/);
  assert.doesNotMatch(html,/adoptAdvice/);
  for (const userDecision of ["adopt","continue","dismiss"])
    assert.doesNotMatch(ui.advisory({...run,userDecision}),/\[/);
});

test("presidential estimates end at consultation, direct execution excludes a user vote",()=>{
  const plan={steps:3};
  const panel=jev(helpers);
  assert.equal(requests(3,cfg,plan,true),requests(3,cfg,plan)-requests(3,cfg));
  assert.equal(panel.confirm(cfg,["a","b"],plan,{advice:true}),panel.confirm(cfg,["a","b"],null,{advice:true}));
  assert.match(panel.confirm(cfg,["a","b"],plan,{direct:true}),/首步执行/);
});

test("a stopped candidate does not label the whole session paused or require reconsideration",()=>{
  const topic={id:"P1",challenged:true,question:"<question>",rounds:[],battles:[]};
  const data={phase:"finished",topics:[topic,{...topic,id:"P2",challenged:false}],
    messages:[],threads:{},errors:[]};
  const html=jev(helpers).result({task:{jev:cfg},state:"finished",jev:data});
  assert.match(html,/该方案已停止/);
  assert.match(html,/方案 P2/);
  assert.doesNotMatch(html,/已暂停|\[reconsider\]|<question>/);
});

test("a majority veto eliminates C1 while the chamber votes on C2",()=>{
  const controls=commands({...helpers,modelName:m=>m,weight:()=>({units:100})});
  const rows=["C1","C2"].map(planId=>({planId,title:planId,model:planId,state:"proposed"}));
  const topics=rows.map(r=>({id:r.planId,challenged:r.planId==="C1",rounds:[],battles:[]}));
  const run={state:"running",task:{commandMode:true,jev:cfg,agent:{}},rows,
    command:{phase:"voting",current:"C2",checks:{}},
    jev:{phase:"initial",topics,messages:[],threads:{},errors:[]}};
  const html=controls.report(run)+jev(helpers).result(run);
  assert.match(html,/C1 · C1 · 否决率超过 P，本提案已淘汰/);
  assert.match(html,/C2 · C2 · 审议中/);
  assert.match(html,/否决率超过 50%，本提案已淘汰。其他候选不受影响/);
  assert.doesNotMatch(html,/已暂停|已停止|\[reconsider\]|\[agentStart\]/);
});
