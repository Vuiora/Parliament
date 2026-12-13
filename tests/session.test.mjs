import assert from "node:assert/strict";
import {test} from "node:test";
import replay from "../seirei/web/replay.js";
import {snapshot, ranked, tally} from "../seirei/web/session.js";

test("project a session into ballots, keeping private content out of the export",()=>{
  const steps={seats:{a:"seat_001",b:"seat_002",c:"seat_003"},plan:["private question"],
    chambers:[{id:"main",members:["a","b","c"],result:"private answer",rounds:[{
      step:1,proposals:{b:{reason:"private contribution"}},winner:"seat_002",
      ballots:{a:{votes:{seat_002:"no"}},b:{votes:{seat_002:"yes"},reason:"private ballot"}},
      weights:{a:99,b:120,c:140},checks:{seat_002:{status:"pass",reason:"private check"}},
      review:{recovered:["seat_002"]}
    }]},{id:"fork_1",parent:"main",leader:"b",members:["b","a"],rounds:[],forkAt:1}]};
  const out=snapshot({steps,meter:{charged:"0.25",modelLog:"private log"}});
  assert.doesNotMatch(JSON.stringify(out),/private/);
  assert.equal(out.usage.charged,0.25);
  const [main, fork]=out.branches;
  assert.deepEqual(main.rounds[0].weights,[99,120,140]);
  assert.deepEqual(main.rounds[0].proposals,[{author:1,votes:"-+.",selected:true,recovered:true,check:"pass"}]);
  assert.deepEqual(fork.members,[1,0]);
  assert.equal(fork.leader,1);
});

test("zero ballots differs from unanimous opposition, and missing ballots do not dilute support",()=>{
  assert.equal(tally({votes:"..."}).percent,"—");
  assert.equal(tally({votes:"---"}).percent,"0.0%");
  assert.equal(tally({votes:"-+."}).percent,"50.0%");
  assert.deepEqual(ranked({proposals:[]}),[]);
});

test("recorded session preserves vetoes, verification and token totals",()=>{
  assert.equal(replay.names.length,30);
  assert.equal(replay.branches.length,10);
  const rounds=replay.branches.flatMap(b=>b.rounds);
  const proposals=rounds.flatMap(r=>r.proposals);
  assert.equal(proposals.length,95);
  assert.equal(proposals.filter(p=>p.check==="pass").length,33);
  assert.equal(proposals.filter(p=>p.recovered).length,29);
  for(const b of replay.branches){
    assert.ok(!b.parent||replay.branches.some(parent=>parent.id===b.parent));
    for(const r of b.rounds)for(const p of r.proposals){
      assert.ok(b.members.includes(p.author));
      assert.match(p.votes,/^[+.-]+$/);
      assert.equal(p.votes.length,b.members.length);
    }
  }
  const final=ranked(replay.branches[0].rounds.at(-1));
  assert.equal(replay.names[final[0].author],"openai/gpt-oss-120b");
  assert.deepEqual(tally(final[0]),{yes:7,no:15,missing:8,percent:"31.8%"});
  assert.ok(final.some(p=>p.yes===0&&p.no===22&&p.check==="pass"));
  const {calls,inputTokens,outputTokens}=replay.usage;
  assert.equal(replay.blocks.length,Math.ceil(calls/10));
  assert.deepEqual(replay.blocks.reduce(([i,o],[x,y])=>[i+x,o+y],[0,0]),[inputTokens,outputTokens]);
});
