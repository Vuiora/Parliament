import test from "node:test";
import assert from "node:assert/strict";
import {selection,requests,views,minorityHint,minorityRequests} from "../seirei/web/jev.js";
import {views as agentUI,blank} from "../seirei/web/agent.js";

const cfg={mode:"member",forkEvery:5,maxBattles:5,vetoPercent:50};
const esc=v=>String(v??"").replaceAll("<","&lt;").replaceAll(">","&gt;");
const helpers={esc,btn:(act,label)=>`[${act}]${label}`,modelName:m=>m,parties:{build:"工程实现派"},
  icon:()=>"",weight:()=>({units:120})};
const ui=views(helpers);

test("minority research is opt-in and quotes every eligible group across the entire chamber",()=>{
  const minority={minSeats:2,percent:20}, options={...cfg,minority};
  const models=Array.from({length:20},(_,i)=>"m"+i);
  assert.doesNotMatch(ui.editor(cfg,models,{}),/minorityEnabled/);
  assert.match(ui.editor(cfg,models,{},{minority}),/minorityEnabled/);
  assert.doesNotMatch(ui.editor(cfg,models,{},{minority}),/data-minority/);
  const form=ui.editor(options,models,{},{minority});
  assert.match(form,/data-minority="minSeats"/);
  assert.match(form,/data-minority="percent"/);
  assert.match(form,/全院 20 席，同一方向需 4 席/);
  assert.match(minorityHint(4,minority),/无法组成少数派/);
  assert.match(minorityHint(11,minority),/需 3 席/);
  assert.match(minorityHint(0,minority),/确定本轮/);
  assert.deepEqual(selection(options,models).minority,minority);
  assert.equal(minorityRequests(4,minority),0);
  assert.equal(minorityRequests(20,minority),20*(9*4+2));
  const html=ui.confirm(options,models,null,{command:true});
  assert.match(html,/最多 760 次研究请求/);
  assert.match(html,new RegExp("最多 "+(20*(1+20+requests(20,cfg))+760)+" 次请求"));
  assert.doesNotMatch(ui.confirm(cfg,models,null,{command:true}),/研究请求/);
});

test("settings keep only the confirmed seats' goals and describe billing",()=>{
  const options={...cfg,goals:{a:"  验证可行性 ",b:"   ",c:"removed"}};
  assert.deepEqual(selection(options,["a","b"]).goals,{a:"验证可行性"});
  const html=ui.editor(options,["a"],{a:"build"});
  for(const id of Object.keys(cfg)) assert.match(html,new RegExp(`data-jev="${id}"`));
  assert.match(html,/工程实现派/);
  assert.doesNotMatch(html,/removed/);
  assert.match(ui.confirm({...cfg,mode:"native"},["a","b"]),/TypeSafe Jev/);
  assert.ok(requests(5,cfg,{steps:2})>requests(5,cfg));
});

test("review presents broadcasts, forked history and revision actions as escaped text",()=>{
  const run={state:"finished",rows:[{},{}],task:{jev:cfg},jev:{
    phase:"finished",goals:{a:"<goal>"},threads:{a:[{turns:[{topic:"motion",choice:"no"}]},{at:5,heard:1,turns:[]}]},
    messages:[{id:1,model:"a",role:"veto",topic:"motion",text:"<script>"},
              {id:2,model:"b",role:"counter",topic:"motion",text:"<counter>",replyTo:1}],
    topics:[{id:"motion",challenged:true,question:"<question>",battles:[{no:"a",yes:"b",objection:1,counter:2}],
      rounds:[{yes:1,no:1,outcome:"disputed"},{yes:0,no:2,outcome:"no",challenged:true}]}],errors:[]}};
  const html=ui.result(run);
  assert.match(html,/已广播至 2 席/);
  assert.match(html,/第 1 场复投/);
  assert.match(html,/继承 5 票/);
  assert.match(html,/\[reconsider\]/);
  assert.doesNotMatch(html,/<(script|counter|goal|question)>/);
});

test("binary terminal ballots use the selected plan's own denominator and show no abstention",()=>{
  const members=[{model:"a",option:"P1",state:"eligible",tests:[],events:[],step:1}];
  const poll={scores:{yes:{units:100,parties:["build"],votes:1}},total:150,active:1};
  const run={state:"finished",task:{models:["a"],agent:blank(),jev:cfg},
    execution:{members,state:"reported",winner:"a",selected:"P1",final:{rows:[],polls:{P1:poll}}}};
  const html=agentUI(helpers).report(run,"demo");
  assert.match(html,/66\.7%/);
  assert.doesNotMatch(html,/弃权|启动议会执行/);
});
