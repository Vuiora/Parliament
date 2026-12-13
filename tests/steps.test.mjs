import {test} from 'node:test';
import assert from 'node:assert/strict';
import {views,ruleMap} from '../seirei/web/steps.js';

const html=views({esc:s=>String(s??"").replaceAll("<","&lt;"),btn:(a,b)=>a+b,
  status:s=>s,modelName:s=>s,stopButton:()=>""});
test("per-step rules preserve commands while rejecting duplicate and invalid indices",()=>{
  assert.deepEqual(ruleMap("1 = 3+4\n3 = python verify.py --n=12",3),{1:"3+4",3:"python verify.py --n=12"});
  for(const raw of [" ","1=5\n01=2","4=5","0=4","1="])assert.throws(()=>ruleMap(raw,3));
});
test("the evidence editor and returned decision distinguish ballots, checks and future weights",()=>{
  const ui=views({esc:s=>String(s??"").replaceAll("<","&lt;"),btn:(a,b)=>a+b,stepEvidence:true,
     status:s=>s,modelName:s=>s,stopButton:()=>""});
  const editor=ui.editor({planner:"P",models:["A","B"]});
  for(const control of ["stepVerifier","stepConsent","stepDynamic","stepRuleText","step-support"])assert.ok(editor.includes(control));
  const run={task:{planner:"P",k:2,models:["A","B"],prompt:"q"},state:"finished",
    meter:{limit:1,charged:0,held:0,calls:9},steps:{phase:"finished",seats:{A:"a"},plan:[{task:"x",needs:[]}],
      resolution:{state:"returned",source:"fork_1",answer:"<answer>",returned:["fork_1"]},
      chambers:[{id:"main",members:["A","B"],state:"unresolved",rounds:[{step:1,errors:{},
        proposals:{A:{result:"1"}},checks:{a:{status:"fail"}},voteWinner:"a",winner:null,weights:{A:100},nextWeights:{A:90}}]}]}};
  const rendered=ui.results(run);
  for(const text of ["采用独立议会成果","fork_1","&lt;answer","原表决胜案","核验未通过","1.00 → 0.90"])assert.ok(rendered.includes(text));
  run.steps.resolution.state="conflict";
  run.alternatives={fork_1:"<diff>"};
  assert.ok(ui.results(run).includes("&lt;diff>"));
  assert.ok(ui.results(run).includes("stepResolve"));
});
test("multi-step launch discloses the planner, shared cap and scope",()=>{
  const out=html.editor({planner:"vendor/leader",models:["vendor/a","vendor/b"]});
  for(const item of ["vendor/leader","stepBudget","stepCount","stepVeto","stepTokens","stepLow","共享预算"])
    assert.ok(out.includes(item));
  assert.ok(!out.includes('value="vendor/leader"'));
});
test("token controls match provider defaults and preserve explicit limits and zero retries",()=>{
  const ui=views({esc:s=>String(s??""),btn:()=>"",status:()=>"",stopButton:()=>"",modelName:s=>s,
    stepTokenRecovery:true});
  const dir={planner:"P",models:["A","B"]};
  const controls=ui.editor(dir);
  for(const word of ['id="stepTokens" value="32768"','id="stepAuxTokens" value="8192"',
    'id="stepRecovery"','value="2" selected','共用本轮预算']) assert.ok(controls.includes(word),word);
  const prior={maxTokens:10000,auxTokens:4000,recoveryAttempts:0};
  const reused=ui.editor(dir,prior);
  assert.ok(reused.includes('value="0" selected'));
  assert.ok(reused.includes('id="stepAuxTokens" value="4000"'));
  assert.deepEqual(ui.settings(id=>({value:id==="#stepAuxTokens"?"4000":"0"}),3),
    {auxTokens:4000,recoveryAttempts:0});
  assert.ok(!html.editor(dir).includes("stepRecovery"));
  const result=ui.results({task:{...dir,...prior,k:3},state:"finished",
    meter:{calls:4,charged:0,held:0,limit:1,continuations:1,truncations:2,restarts:1,recovered:1}});
  for(const word of ["发生截断 2 次","续写 1 次","重答 1 次","恢复完整 JSON 1 份"])
    assert.ok(result.includes(word),word);
});
test("recovery displays original unanimous rejection separately from objective selection",()=>{
  const r={step:1,errors:{},proposals:{A:{result:"42"}},checks:{a:{status:"pass"}},
    votes:{},voteWinner:null,winner:"a",review:{enabled:true,lost:["a"],unanimous:["a"],recovered:["a"]}};
  const out=html.results({task:{planner:"P",k:1,models:["A","B"],prompt:"q"},state:"finished",
    meter:{limit:1,charged:0,held:0,calls:4},steps:{phase:"finished",seats:{A:"a",B:"b"},plan:[{task:"x",needs:[]}],
    chambers:[{id:"main",members:["A","B"],state:"complete",rounds:[r]}],
    resolution:{state:"verified",source:"main",answer:"42",returned:[]}}});
  for(const item of ["原表决胜案","全票否决后通过客观核验","核验后改选","落选提案 1 份","恢复候选资格 1 份"])
    assert.ok(out.includes(item),item);
});
test("the same seat can show an original position and a retraction without a second vote",()=>{
  const data={task:{planner:"P",k:2,models:["A","B"],prompt:"q"},state:"finished",
    meter:{limit:1,charged:0,held:0,calls:10},steps:{phase:"finished",seats:{A:"seat_001"},plan:[{task:"x",needs:[]}],
      chambers:[{id:"main",members:["A","B"],state:"unresolved",rounds:[
        {step:1,errors:{},actors:{A:"seat_001"},proposals:{A:{result:"<original>"}},ballots:{A:{reason:"review"}},
         splits:{A:{before:"seat_001_pre",after:"seat_001_post",branch:"fork_1",trigger:"reconsider",reason:"<script>"}}}]}]}};
  const out=html.results(data);
  for(const word of ["广播前","广播后","seat_001_pre","seat_001_post","领衔 fork_1","1 张有效选票","&lt;original","&lt;script"])
    assert.ok(out.includes(word));
  assert.ok(!out.includes("<script>"));
});
test("reports keep unresolved parents and completed children distinct and escape model data",()=>{
  const data={task:{planner:"P",k:2,models:["A","B"],prompt:"<question>"},state:"finished",
    meter:{limit:1,charged:0,held:0,calls:9},steps:{phase:"finished",seats:{A:"seat_001"},plan:[{task:"x",needs:[]}],
      chambers:[{id:"main",members:["A","B"],state:"unresolved",rounds:[
        {step:1,errors:{vote:{B:"<error>"}},proposals:{A:{result:"<img>",reason:"x"}},ballots:{A:{reason:"<svg>"}}}]},
        {id:"fork_1",members:["A","B"],parent:"main",forkAt:2,leader:"A",rounds:[],
         state:"complete",result:"separate",startingResult:"separate"}]}};
  const out=html.results(data);
  assert.ok(!/<(img|svg|question|error)>/.test(out));
  for(const item of ["独立议会","未选出方案","separate","assistant","seat_001","&lt;error"]) assert.ok(out.includes(item));
});
