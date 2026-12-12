import test from "node:test";
import assert from "node:assert/strict";
import {route,views} from "../seirei/web/authority.js";
import {views as jev,requests} from "../seirei/web/jev.js";

const helpers={esc:v=>String(v??"").replaceAll("<","&lt;"),btn:act=>"["+act+"]",icon:()=>""};
const ui=views(helpers);
const task={kind:"decision",prompt:"<draft>"};
const cfg={mode:"member",vetoPercent:50,forkEvery:5,maxBattles:2};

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
