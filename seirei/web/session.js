// Keep the explorer independent of prompts, completions and provider logs.
// Votes are in the same order as the branch's members. A period means no ballot.
export function snapshot({steps, meter}) {
  const names = Object.keys(steps.seats);
  const branches = steps.chambers.map(c => ({
    id:c.id, parent:c.parent, fork:c.forkAt, leader:names.indexOf(c.leader),
    members:c.members.map(m=>names.indexOf(m)), state:c.state, check:c.check?.status,
    rounds:c.rounds.map(r=>({
      step:r.step,
      weights:c.members.map(m=>r.weights?.[m] ?? null),
      proposals:Object.keys(r.proposals || {}).map(m=>{
        const seat=steps.seats[m];
        const votes=c.members.map(voter=>{
          const vote=r.ballots?.[voter]?.votes?.[seat];
          return vote==="yes"?"+":vote==="no"?"-":".";
        }).join("");
        return {
          author:names.indexOf(m), votes, check:r.checks?.[seat]?.status ?? "unknown",
          selected:r.winner===seat, recovered:r.review?.recovered?.includes(seat) ?? false
        };
      })
    }))
  }));
  const usage={};
  for(const key of ["inputTokens","outputTokens","calls","charged","held","truncations","restarts","continuations","recovered","capped"])
    usage[key]=Number(meter?.[key]||0);
  return {names,branches,usage};
}

export function tally(p) {
  const yes=p.votes.split("+").length-1, no=p.votes.split("-").length-1;
  return {yes,no,missing:p.votes.length-yes-no,percent:yes+no?(100*yes/(yes+no)).toFixed(1)+"%":"—"};
}

export function ranked(round) {
  const priority={pass:2,unknown:1,fail:0};
  return round.proposals.map(p=>({...p,...tally(p)})).sort((a,b)=>
    Number(b.selected)-Number(a.selected)||priority[b.check]-priority[a.check]||b.yes-a.yes||a.author-b.author);
}
