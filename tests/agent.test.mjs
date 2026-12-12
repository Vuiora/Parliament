import test from "node:test";
import assert from "node:assert/strict";
import {blank, changeAccess, changeFolder, filesIn, validate, views, inspected, seatRows} from "../seirei/web/agent.js";

const esc=value=>String(value??"").replaceAll("<","&lt;").replaceAll(">","&gt;");
const ui=views({esc,btn:(act,label)=>`[${act}]${label}`,icon:()=>""});
const models=["vote/a","vote/b","vote/c"];
const plan=()=>({...blank(),folder:"src",files:["a.py","b.py"],
  editable:["a.py"],support:["spec.py"],checks:["python spec.py"]});
const ballot=state=>({id:"run",task:{agent:plan(),models},state:"finished",
  execution:{state,members:[]}});

test("folder selection uses complete path segments and drops previous permissions",()=>{
  const paths=["src/a.py","src/lib/b.py","src-alt/c.py","d.py"];
  assert.deepEqual(filesIn(paths,"src"),["a.py","lib/b.py"]);
  assert.deepEqual(filesIn(paths,"."),paths);
  const a=plan();
  changeFolder(a,"src");
  assert.deepEqual(a,plan());
  changeFolder(a,"docs");
  assert.deepEqual(a,{...blank(),folder:"docs"});
});

test("the target folder alone is sufficient without an executor or new path list",()=>{
  assert.doesNotThrow(()=>validate(plan()));
  assert.doesNotThrow(()=>validate(blank()));
  assert.doesNotThrow(()=>validate({...blank(),files:["a.py"]}));
  assert.equal("model" in blank(),false);
  assert.equal("new" in blank(),false);
  const html=ui.editor(blank(),{folders:[".","src"],root:"root"});
  assert.doesNotMatch(html,/agentModel|agentChoose|指定执行模型|允许新建|新建路径|newPaths/);
  assert.match(html,/选择已有文件/);
  assert.match(html,/议会根据任务自行安排新文件和子目录/);
  for (const change of [{steps:0},{maxTokens:0},{checks:Array(9).fill("test")}]) {
    assert.throws(()=>validate({...plan(),...change}));
  }
});

test("folder authority removes per-file setup and keeps the frozen list for preview",()=>{
  const a=blank(true);
  const config={root:"root",folders:[".","src"],folderAccess:true};
  changeFolder(a,"src");
  const editor=ui.editor(a,config);
  assert.match(editor,/value="folder" selected/);
  assert.doesNotMatch(editor,/选择已有文件|agentFiles/);
  assert.match(editor,/按需读取/);
  const run=ballot("preview");
  run.task.agent=a;
  Object.assign(run.execution,{folderFiles:["foo/a.py","b.md"],folderCount:2,
    selected:"P1",paths:["foo/a.py","new/note.txt"],diff:"+hello"});
  const html=ui.confirm(run,"root",true);
  assert.match(html,/查看可读写清单 · 2 个目录 · 2 个文件/);
  assert.match(html,/修改  foo\/a.py\n新建  new\/note.txt/);
  changeAccess(a,"manual");
  assert.match(ui.editor(a,config),/选择已有文件/);
  a.files=["a.py"]; a.editable=["a.py"]; a.support=["test.py"];
  changeAccess(a,"folder");
  assert.deepEqual(a,{...blank(true),folder:"src"});
  changeFolder(a,"");
  assert.throws(()=>validate(a),/重新选择/);
  assert.match(ui.editor(a,config),/目录已变化/);
});

test("disputed and rejected tasks cannot start, previews alone can request confirmation",()=>{
  for (const state of ["disputed","rejected","absent","pending","applied","reported","split","declined","unresolved","selecting"]) {
    assert.doesNotMatch(ui.report(ballot(state),"root"),/agentStart|agentApply/);
  }
  assert.match(ui.report(ballot("approved"),"root"),/agentStart/);
  const view=ballot("preview");
  Object.assign(view.execution,{selected:"P1",winner:"vote/a",paths:["a.py"],diff:"+<em>text</em>",previewId:"version",
    members:[{model:"vote/a",option:"P1",step:2,tests:[],events:[],diff:"+<em>text</em>",paths:["a.py"]}]});
  const report=ui.report(view,"root");
  assert.match(report,/agentApply/);
  assert.match(report,/&lt;em&gt;text/);
  assert.doesNotMatch(report,/<em>/);
  assert.match(ui.confirm(view,"root",true),/agentWrite/);
  assert.match(ui.confirm(view,"root",false),/agentExecute/);
});

test("the execution confirmation lists the frozen roster and the full request limit",()=>{
  const html=ui.confirm(ballot("approved"),"root",false);
  for (const model of models) assert.ok(html.includes(model));
  assert.match(html,/15 次执行和 3 次终选请求，共 18 次/);
  assert.match(html,/最多尝试 54 次/);
  assert.doesNotMatch(html,/agentWrite/);
});

test("comparison preserves raw votes, renders disagreement and never changes the chosen diff",()=>{
  const run=ballot("split"), x=run.execution;
  x.members=models.map((model,i)=>({model,state:"eligible",option:i>0?"P2":"P1",summary:model,
    paths:["a.py"],diff:"+"+model,tests:[{passed:true,log:"<unsafe>",command:"test"}]}));
  x.final={scores:{P1:{units:100,votes:1,parties:["lean"]},P2:{units:100,votes:1,parties:["build"]},
    reject:{units:0,votes:0,parties:[]}},total:200,valid:2,active:2,outcome:"disputed",
    rows:models.map((model,i)=>({model,state:"voted",choice:["P1","P2","abstain"][i]}))};
  const copy=structuredClone(x.final);
  assert.deepEqual(seatRows(x.final,"P2").map(v=>v.state),["no","yes","abstain"]);
  assert.deepEqual(seatRows(x.final,"P1").map(v=>v.state),["yes","no","abstain"]);
  assert.deepEqual(x.final,copy);
  const html=ui.report(run,"root","vote/b");
  assert.match(html,/agentResolve/);
  assert.match(html,/相同结果/);
  assert.match(html,/&lt;unsafe&gt;/);
  assert.doesNotMatch(html,/agentApply/);
  assert.equal(ui.resolution(run).match(/value="P2"/g).length,1);
  assert.match(ui.resolution(run),/全部否决/);
  Object.assign(x,{state:"preview",selected:"P1",winner:"vote/a",paths:["a.py"],diff:"+vote/a"});
  assert.equal(inspected(x).model,"vote/a");
  assert.equal(inspected(x,"vote/b").model,"vote/b");
  assert.match(ui.report(run,"root","vote/b"),/\+vote\/b/);
  const modal=ui.confirm(run,"root",true);
  assert.match(modal,/\+vote\/a/);
  assert.doesNotMatch(modal,/\+vote\/b/);
});
