// LMArena text ratings as of 2026-11-22 (CC BY 4.0).
// https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset
// OpenRouter ID mapping via https://github.com/KaidevLabs/llm-pareto
// public/data/combined.json snapshot 2026-12-11. Only exact joins, rounded to 0.1.
// Keep the shared snapshot as JSON. Older sessions can only serve this module.
const arena = Object.freeze(
/* BEGIN ARENA JSON */
{
  "google/gemini-4-carbon": 1538.9,
  "google/gemini-4-argon": 1527.7,
  "google/gemini-4-neon": 1522.9,
  "anthropic/claude-opus-5.5": 1514.1,
  "anthropic/claude-fable-5.1": 1511.8,
  "anthropic/claude-opus-5": 1506.2,
  "meta/muse-wonder": 1503.7,
  "google/gemini-4-hydrogen": 1502.1,
  "anthropic/claude-opus-4.6": 1501.5,
  "google/gemini-3.8-flash": 1500.9,
  "meta/muse-spark-1.3": 1492.9,
  "xiaomi/mimo-v2.6-pro": 1492.9,
  "anthropic/claude-fable-5": 1491.8,
  "anthropic/claude-opus-4.7": 1489.8,
  "google/gemini-3.7-flash": 1489.1,
  "qwen/qwen3.8-max-0902": 1484.9,
  "meta/muse-spark-1.2": 1483.5,
  "google/gemini-3.5-flash": 1482.8,
  "google/gemini-3.1-pro-preview": 1480,
  "google/gemini-3.6-flash": 1479.3,
  "meta/muse-spark-1.1": 1479.2,
  "anthropic/claude-fable-5.2": 1477.2,
  "moonshotai/kimi-k3": 1474.8,
  "qwen/qwen3.7-max": 1474.8,
  "z-ai/glm-5.3": 1474.6,
  "z-ai/glm-5.3-flash": 1471.7,
  "openai/gpt-5.5": 1471,
  "z-ai/glm-5.2": 1469.5,
  "anthropic/claude-sonnet-5.5": 1469.4,
  "openai/gpt-5.4": 1468.8,
  "google/gemini-3-flash-preview": 1465.9,
  "deepseek/deepseek-v4.1-flash": 1462.8,
  "z-ai/glm-5.1": 1462.3,
  "anthropic/claude-opus-4.8": 1461.5,
  "moonshotai/kimi-k3.1-pro": 1458.9,
  "google/gemini-2.5-pro-preview": 1457.8,
  "anthropic/claude-sonnet-4.6": 1457.7,
  "openai/gpt-5.6-sol": 1457.4,
  "moonshotai/kimi-k2.6": 1455.5,
  "qwen/qwen3.7-plus": 1454.4,
  "deepseek/deepseek-v4-pro": 1451.3,
  "x-ai/grok-4.20-multi-agent": 1451,
  "anthropic/claude-opus-4.5": 1450.8,
  "xiaomi/mimo-v2.6-flash": 1450.3,
  "openai/gpt-5.6-terra": 1448.9,
  "x-ai/grok-4.5": 1447.9,
  "z-ai/glm-5": 1445.9,
  "openai/gpt-6.1-sol": 1445.7,
  "thinkingmachines/inkling": 1444,
  "stepfun/step-5": 1443.8,
  "openai/gpt-5.1": 1442.5,
  "anthropic/claude-sonnet-5": 1441.7,
  "openai/gpt-6-astra": 1441.1,
  "z-ai/glm-4.6": 1440.2,
  "anthropic/claude-sonnet-4.5": 1438.5,
  "openai/gpt-5.2-chat": 1438.2,
  "qwen/qwen3.8-27b": 1437.7,
  "qwen/qwen3.5-397b-a17b": 1437.6,
  "qwen/qwen3.6-plus": 1436.1,
  "z-ai/glm-4.7": 1435.4,
  "google/gemini-3.5-flash-lite": 1435,
  "deepseek/deepseek-v4-flash": 1431.8,
  "openai/gpt-5.6-luna": 1430.9,
  "z-ai/glm-4.5": 1430.3,
  "x-ai/grok-4.6": 1430.1,
  "deepseek/deepseek-r1-0528": 1427.7,
  "minimax/minimax-m3": 1426.2,
  "openai/gpt-6.1-terra": 1426,
  "reflection/beam-1.0-501b-a23b": 1423.7,
  "mistralai/mistral-medium-3-5": 1420.7,
  "qwen/qwen3-vl-235b-a22b-instruct": 1420.1,
  "qwen/qwen3.5-122b-a10b": 1417.7,
  "qwen/qwen3-next-80b-a3b-instruct": 1417.2,
  "openai/gpt-5.2": 1416.3,
  "google/gemini-3.1-flash-lite": 1416.1,
  "thinkingmachines/inkling-small": 1414,
  "openai/gpt-6.2-sol": 1413.7,
  "openai/gpt-6.2-astra": 1413.3,
  "openai/gpt-5.4-mini": 1411.6,
  "openai/o3": 1409.7,
  "qwen/qwen3.5-27b": 1408.8,
  "openai/gpt-5": 1406.4,
  "minimax/minimax-m2.7": 1404.6,
  "thinkingmachines/inkling-2-small": 1402.8,
  "x-ai/grok-4.7": 1400.6,
  "openai/gpt-6-sol": 1397.9,
  "anthropic/claude-haiku-5.5": 1397.8,
  "qwen/qwen3.5-flash-02-23": 1397.2,
  "x-ai/grok-4.3": 1396.8,
  "anthropic/claude-haiku-4.5": 1396.5,
  "qwen/qwen3.5-35b-a3b": 1394.8,
  "openai/gpt-6-luna": 1390.6,
  "qwen/qwen3-30b-a3b-instruct-2507": 1383.7,
  "z-ai/glm-4.5-air": 1383.6,
  "openai/gpt-4.1": 1382.9,
  "z-ai/glm-4.6v": 1376.3,
  "openai/gpt-5-mini": 1373.6,
  "openai/gpt-5.4-nano": 1371.9,
  "openai/gpt-oss-120b": 1365.4,
  "minimax/minimax-m2.5": 1359.3,
  "google/gemma-3-27b-it": 1357.8,
  "z-ai/glm-4.7-flash": 1350.7,
  "thinkingmachines/inkling-2-mini": 1343.7,
  "openai/gpt-4.1-mini": 1340.4,
  "qwen/qwen3-32b": 1340,
  "google/gemma-3-12b-it": 1334.2,
  "z-ai/glm-4.5v": 1332.6,
  "qwen/qwen-plus": 1326.4,
  "openai/gpt-5-nano": 1320,
  "ibm-granite/granite-4.2-8b": 1318.5,
  "qwen/qwen3-30b-a3b": 1316.8,
  "openai/gpt-4o": 1300.4,
  "google/gemma-3-4b-it": 1290.8,
  "openai/gpt-oss-20b": 1287.6,
  "openai/gpt-4o-mini": 1286.4,
  "openai/gpt-4.1-nano": 1284.8,
  "mistralai/mistral-small-3.1-24b-instruct": 1277.1,
  "meta-llama/llama-3.3-70b-instruct": 1274.3,
  "meta-llama/llama-3.1-70b-instruct": 1260.9,
  "mistralai/mistral-small-24b-instruct-2501": 1233.5,
  "google/gemma-2-27b-it": 1231.4,
  "microsoft/phi-4": 1216.7,
  "mistralai/ministral-8b-2512": 1190.9,
  "meta-llama/llama-3.1-8b-instruct": 1186.6,
  "meta-llama/llama-3.2-3b-instruct": 1109.5
}
/* END ARENA JSON */
);
// Exact recipient IDs only. Reference the best rated member of the named family,
// without inserting a synthetic Arena result into the public snapshot.
const weightFamilies = Object.freeze(
/* BEGIN WEIGHT FAMILIES JSON */
{
  "openai/gpt-6.3-astra": "anthropic/claude-fable-"
}
/* END WEIGHT FAMILIES JSON */
);
const rated=Object.keys(arena).filter(id=>Number.isFinite(arena[id])&&arena[id]>0);
export const ratedCount=rated.length;
export const weightReferences=Object.freeze(Object.fromEntries(Object.entries(weightFamilies).map(([id,prefix])=>
  [id,rated.filter(m=>m.startsWith(prefix)).sort((a,b)=>arena[b]-arena[a])[0]]).filter(([,ref])=>ref)));
function scoreFor(id) {
  const source=Object.hasOwn(weightReferences,id)?weightReferences[id]:id;
  return Object.hasOwn(arena,source)?arena[source]:null;
}
export const hasWeight=id=>Number.isFinite(scoreFor(id))&&scoreFor(id)>0;

// Fixed local classifier, public OpenRouter profiles, 2026-12-12. See seirei.factions.local_class.
export const parties=Object.freeze({build:"工程实现派",reason:"推理分析派",create:"创意表达派",lean:"轻量效率派",general:"通用协作派"});
const localGroups=new Map();
for (const id of ["amazon/ergo-1.0","amazon/ergo-1.0:tee","anthropic/claude-fable-5.1","anthropic/claude-fable-5.1:batch","anthropic/claude-opus-4.1","anthropic/claude-opus-4.1:batch","anthropic/claude-opus-4.5","anthropic/claude-opus-4.5:batch","anthropic/claude-opus-4.6","anthropic/claude-opus-4.6:batch","anthropic/claude-opus-4.7","anthropic/claude-opus-4.7:batch","anthropic/claude-opus-5","anthropic/claude-opus-5.5","anthropic/claude-opus-5.5:batch","anthropic/claude-opus-5:batch","anthropic/claude-sonnet-4.5","anthropic/claude-sonnet-4.6","anthropic/claude-sonnet-4.6:batch","bytedance-seed/seed-2-1-turbo","cohere/command-a","cohere/command-a-plus","google/gemini-3.1-pro-preview-customtools","google/gemini-4-neon","google/gemini-4-neon:batch","liquid/lfm-3-1.7b","liquid/lfm-3-1.7b:free","meta/muse-ember-1.1:free","meta/muse-spark-1.3","meta/muse-spark-1.3-contributor","minimax/minimax-m2.5","mistralai/codestral-2508","mistralai/codestral-2508:batch","mistralai/mistral-large-4-0","mistralai/mistral-medium-3-5","mistralai/mistral-medium-3-5:batch","moonshotai/kimi-k2.6","moonshotai/kimi-k2.7-code","morph/morph-v3-fast","morph/morph-v3-fast:batch","morph/morph-v3-large","morph/morph-v3-large:batch","openai/gpt-5.1-codex","openai/gpt-5.1-codex-max","openai/gpt-5.2-codex","openai/gpt-5.3-codex","openai/gpt-5.6-sol","openai/gpt-5.6-sol:batch","openai/gpt-5.6-terra","openai/gpt-5.6-terra:batch","openai/gpt-6.1-sol","openai/gpt-6.1-sol:batch","openai/gpt-6.1-terra","openai/gpt-6.1-terra:batch","openai/gpt-6.3-astra","openai/gpt-6.3-astra:batch","openrouter/auto-code","openrouter/pareto-code","particle-ai/particle-1","prism-ml/ternary-bonsai-2-27b","qwen/qwen-2.5-coder-32b-instruct","qwen/qwen3-coder","qwen/qwen3-coder-30b-a3b-instruct","qwen/qwen3-coder-flash","qwen/qwen3-coder-next","qwen/qwen3.7-max","qwen/qwen4-35b-a3b","qwen/qwen4-35b-a3b:tee","recursive/flint-v1.1:free","reflection/beam-1.0-501b-a23b","relace/relace-apply-3","relace/relace-search","ricursiveai/ripple-65b-preview","scaledown/toolcall:free","stepfun/step-5","tencent/hy4","x-ai/grok-4.20-multi-agent","x-ai/grok-4.5","x-ai/grok-4.6","x-ai/grok-4.6:batch","x-ai/grok-4.7","x-ai/grok-4.7:batch","z-ai/glm-5.1","z-ai/glm-5.1:tee","z-ai/glm-5v-turbo"]) localGroups.set(id,"build");
for (const id of ["aion-labs/aion-3.0-mini","aion-labs/aion-3.5-mini","amazon/nova-2-lite-v1","amazon/nova-lite-v1","amazon/nova-micro-v1","amazon/nova-pro-v1","anthropic/claude-haiku-4.5","anthropic/claude-haiku-4.5:batch","anthropic/claude-haiku-5.5","anthropic/claude-haiku-5.5:batch","baidu/ernie-5.5-flash-preview","bytedance-seed/seed-2.0-lite","bytedance-seed/seed-2.0-mini","cognitivecomputations/dolphin-mistral-24b-venice-edition","cohere/command-r-plus-08-2024","deepseek/deepseek-v4-flash","deepseek/deepseek-v4-flash-0731","deepseek/deepseek-v4-flash-0731:batch","deepseek/deepseek-v4-flash-vision-exp","deepseek/deepseek-v4.1-flash","deepseek/deepseek-v4.1-flash-1017","deepseek/deepseek-v4.1-flash-1017:batch","deepseek/deepseek-v4.1-flash-1017:tee","deepseek/deepseek-v4.1-flash:batch","google/gemini-2.5-flash-lite","google/gemini-3-flash-preview","google/gemini-3-flash-preview:batch","google/gemini-3.1-flash-lite","google/gemini-3.1-flash-lite-image","google/gemini-3.1-flash-lite-image:batch","google/gemini-3.1-flash-lite-preview","google/gemini-3.1-flash-lite:batch","google/gemini-3.5-flash","google/gemini-3.5-flash-lite","google/gemini-3.5-flash-lite:batch","google/gemini-3.5-flash:batch","google/gemini-3.6-flash","google/gemini-3.6-flash:batch","google/gemini-3.7-flash","google/gemini-3.7-flash:batch","google/gemini-3.8-flash","google/gemini-3.8-flash:batch","google/gemini-4-hydrogen","google/gemini-4-hydrogen:batch","google/gemini-nano-banana-2.1","google/gemini-nano-banana-2.1:batch","google/gemini-nano-banana-3","google/gemini-omni-1.2-flash","inclusionai/ling-3.0-flash","inclusionai/ling-3.0-flash-vl","inclusionai/ling-3.1-flash","inclusionai/ling-3.2-flash","inference-net/schematron-v2-small","inference-net/schematron-v2-turbo","meta-llama/llama-3.1-8b-instruct","minimax/minimax-m3.1-flash","mistralai/ministral-14b-2512","mistralai/mistral-small-24b-instruct-2501","mistralai/mistral-small-2603","mistralai/mistral-small-2603:batch","mistralai/mistral-small-3.1-24b-instruct","mistralai/mistral-small-3.2-24b-instruct","mistralai/voxtral-small-24b-2507","nvidia/nemotron-3-nano-30b-a3b","openai/gpt-4.1-mini","openai/gpt-4.1-mini:batch","openai/gpt-4.1-nano","openai/gpt-4o-mini","openai/gpt-4o-mini-2024-07-18","openai/gpt-4o-mini:batch","openai/gpt-5-mini","openai/gpt-5-nano","openai/gpt-5.1-codex-mini","openai/gpt-5.4-mini","openai/gpt-5.4-mini:batch","openai/gpt-5.4-nano","openai/gpt-5.4-nano:batch","openai/gpt-5.6-luna","openai/gpt-5.6-luna:batch","openai/gpt-6-luna","openai/gpt-6-luna:batch","openai/gpt-6-sol","openai/gpt-6-sol:batch","openai/gpt-audio-mini","openrouter/fusion","perplexity/sonar","qwen/qwen-plus","qwen/qwen3.5-27b","qwen/qwen3.5-27b:tee","qwen/qwen3.5-flash-02-23","qwen/qwen3.6-flash","qwen/qwen3.6-plus","qwen/qwen3.7-flash","qwen/qwen3.8-omni-flash","stepfun/step-3.7-flash","tencent/hy4-flash","thinkingmachines/inkling-2-mini","thinkingmachines/inkling-2-mini:tee","thinkingmachines/inkling-2-small","thinkingmachines/inkling-small","thinkingmachines/inkling-small:batch","upstage/solar-mini-4-5","upstage/solar-pro4","xiaomi/mimo-v2.6-flash","xiaomi/mimo-v2.6-flash-mopd","xiaomi/mimo-v2.6-pro-ultraspeed","z-ai/glm-4.5-air","z-ai/glm-4.7-flash","z-ai/glm-5-turbo","z-ai/glm-5.3-flash","z-ai/glm-5.3-flash:batch","z-ai/glm-5.3-flash:tee","z-ai/glm-5.3-flashx","z-ai/glm-5.3-prime","~deepseek/deepseek-flash-latest","~deepseek/deepseek-flash-latest:tee","~deepseek/deepseek-v4-flash-latest","~google/gemini-flash-latest","~openai/gpt-mini-latest","~z-ai/glm-flash-latest","~z-ai/glm-flash-latest:tee"]) localGroups.set(id,"lean");
for (const id of ["anthropic/claude-fable-5","anthropic/claude-fable-5.2","anthropic/claude-fable-5.2:batch","anthropic/claude-fable-5:batch","anthropic/claude-opus-4.8","anthropic/claude-opus-4.8:batch","anthropic/claude-sonnet-5","anthropic/claude-sonnet-5:batch","cohere/command-r-08-2024","cohere/command-r7b-12-2024","deepseek/deepseek-chat-v3.1","deepseek/deepseek-r1-0528","deepseek/deepseek-v3.2","deepseek/deepseek-v4-pro","elorian/glimpse","fireworks/ember-1","google/gemini-2.5-pro-preview","google/gemini-3.1-pro-preview","google/gemini-3.1-pro-preview:batch","google/gemini-4-argon","google/gemini-4-argon:batch","google/gemini-4-carbon","google/gemini-4-carbon:batch","google/gemma-3-12b-it","google/gemma-3-27b-it","google/gemma-3-4b-it","google/gemma-4-31b-it","google/gemma-4-31b-it:free","google/gemma-4-31b-it:tee","ibm-granite/granite-4.2-8b","inclusionai/ling-3.2-air","kt/midm-k-3.0-pro","liquid/lfm-2.5-24b-a2b","meta/muse-ember","meta/muse-spark-1.1","meta/muse-spark-1.2","meta/muse-spark-1.2-contributor","meta/muse-wonder","microsoft/phi-4","minimax/minimax-m4","moonshotai/kimi-k3","moonshotai/kimi-k3.1-pro","moonshotai/kimi-k3.1-pro:batch","moonshotai/kimi-k3:batch","nousresearch/hermes-4-405b","nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free","nvidia/nemotron-3-ultra-550b-a55b","nvidia/nemotron-3-ultra-550b-a55b:free","openai/gpt-4.1","openai/gpt-4.1:batch","openai/gpt-5","openai/gpt-5.1","openai/gpt-5.1:batch","openai/gpt-5.2","openai/gpt-5.2-pro","openai/gpt-5.2-pro:batch","openai/gpt-5.2:batch","openai/gpt-5.4-pro","openai/gpt-5.4-pro:batch","openai/gpt-5.5","openai/gpt-5.5-pro","openai/gpt-5.5-pro:batch","openai/gpt-5.5:batch","openai/gpt-5.6-cyber","openai/gpt-5.6-luna-pro","openai/gpt-5.6-luna-pro:batch","openai/gpt-5.6-sol-pro","openai/gpt-5.6-sol-pro:batch","openai/gpt-5.6-terra-pro","openai/gpt-5.6-terra-pro:batch","openai/gpt-6-astra","openai/gpt-6-astra-pro","openai/gpt-6-astra-pro:batch","openai/gpt-6-astra:batch","openai/gpt-6-luna-pro","openai/gpt-6-luna-pro:batch","openai/gpt-6-sol-pro","openai/gpt-6-sol-pro:batch","openai/gpt-6.1-sol-pro","openai/gpt-6.1-sol-pro:batch","openai/gpt-6.1-terra-pro","openai/gpt-6.1-terra-pro:batch","openai/gpt-6.2-astra","openai/gpt-6.2-astra-pro","openai/gpt-6.2-astra-pro:batch","openai/gpt-6.2-astra:batch","openai/gpt-6.2-sol-pro","openai/gpt-6.2-sol-pro:batch","openai/gpt-oss-safeguard-20b","perceptron/perceptron-mk1.5","perplexity/sonar-deep-research","perplexity/sonar-pro","perplexity/sonar-pro-search","perplexity/sonar-reasoning-pro","prism-ml/ternary-bonsai-2-9b","qwen/qwen3-14b","qwen/qwen3-30b-a3b","qwen/qwen3-32b","qwen/qwen3.8-flash","qwen/qwen4-max","radixark/daisyrose-27b","sakana/sakana-namazu","typesafe/jev-router","x-ai/grok-4.20","z-ai/glm-4.6v","z-ai/glm-4.7","z-ai/glm-5.2","z-ai/glm-5.3","z-ai/glm-5.3:batch","z-ai/glm-5.4"]) localGroups.set(id,"reason");
for (const id of ["aion-labs/aion-rp-llama-3.1-8b","anthropic/claude-mythos-5","anthropic/claude-mythos-5.1","anthropic/claude-mythos-5.2","anthropic/claude-sonnet-5.5","anthropic/claude-sonnet-5.5:batch","baidu/ernie-light-dt-1.0-intl","deepseek/deepseek-chat","deepseek/deepseek-chat-v3-0324","deepseek/deepseek-v3.1-terminus","deepseek/deepseek-v4-pro-0813","google/gemma-2-27b-it","google/gemma-4-26b-a4b-it","google/gemma-4-26b-a4b-it:free","google/gemma-4-26b-a4b-it:tee","meta-llama/llama-3.3-70b-instruct","meta/muse-glimmer-30b","meta/muse-glimmer-30b:batch","meta/muse-spark-open","mistralai/ministral-8b-2512","mistralai/ministral-8b-2512:batch","mistralai/mistral-large-2512","mistralai/mistral-large-2512:batch","mistralai/mistral-nemo","motif-technologies/motif-3","nvidia/nemotron-3-super-120b-a12b","nvidia/nemotron-3.5-lightning","nvidia/nemotron-3.5-lightning:free","nvidia/switchyard","openai/gpt-4o-2024-08-06","openai/gpt-5.2-chat","openai/gpt-5.4","openai/gpt-5.4:batch","openai/gpt-6.2-sol","openai/gpt-6.2-sol:batch","openai/gpt-audio","openai/gpt-chat-latest","openai/gpt-oss-120b","openai/gpt-oss-120b:batch","openai/gpt-oss-20b","openai/gpt-oss-20b:batch","openrouter/auto","openrouter/auto-beta","openrouter/free","qwen/qwen-2.5-72b-instruct","qwen/qwen2.5-vl-72b-instruct","qwen/qwen3-235b-a22b-2507","qwen/qwen3-30b-a3b-instruct-2507","qwen/qwen3-next-80b-a3b-instruct","qwen/qwen3-vl-30b-a3b-instruct","qwen/qwen3.6-35b-a3b","qwen/qwen3.8-2.4t-a95b","qwen/qwen3.8-27b","qwen/qwen3.8-27b:batch","qwen/qwen3.8-27b:tee","rekaai/reka-flash-3","sao10k/l3-lunaris-8b","scaledown/extract","scaledown/summarize","thinkingmachines/inkling","upstage/solar-pro-4-contributor","writer/palmyra-x5","x-ai/grok-4.3","x-ai/grok-4.3:batch","xiaomi/mimo-v2.6-pro","z-ai/glm-4.5","z-ai/glm-5","~anthropic/claude-fable-latest","~anthropic/claude-haiku-latest","~anthropic/claude-opus-latest","~anthropic/claude-sonnet-latest","~deepseek/deepseek-pro-latest","~google/gemini-carbon-latest","~google/gemini-hydrogen-latest","~google/gemini-neon-latest","~google/gemini-pro-latest","~moonshotai/kimi-latest","~moonshotai/kimi-pro-latest","~openai/gpt-astra-latest","~openai/gpt-luna-latest","~openai/gpt-sol-latest","~openai/gpt-terra-latest","~recursive/flint-latest:free","~unbiased/pareto-latest","~x-ai/grok-latest","~z-ai/glm-latest"]) localGroups.set(id,"general");
for (const id of ["aion-labs/aion-2.0","aion-labs/aion-3.0","aion-labs/aion-3.5","bytedance/ui-tars-1.5-7b","deepseek/deepseek-v3.2-exp","google/gemini-2.5-flash-image","google/gemini-3-pro-image","google/gemini-3-pro-image-preview","google/gemini-3.1-flash-image","google/gemini-3.1-flash-image-preview","google/gemini-omni-1.1-flash","google/lyria-3-clip-preview","google/lyria-3-pro-preview","gryphe/mythomax-l2-13b","inclusionai/lingsante-3.1-air-vl","meta-llama/llama-3.1-70b-instruct","meta-llama/llama-3.2-3b-instruct","meta-llama/llama-4-maverick","meta-llama/llama-4-scout","meta-llama/llama-guard-4-12b","minimax/minimax-m2.7","minimax/minimax-m3","minimax/minimax-m3:batch","mistralai/ministral-3b-2512","mistralai/pixtral-large-2502","moonshotai/kimi-k2.5","nvidia/nemotron-3.5-super-vl","nvidia/nemotron-3.5-super-vl:free","openai/gpt-4o","openai/gpt-4o-2024-05-13","openai/gpt-4o-2024-11-20","openai/gpt-4o:batch","openai/gpt-5.4-image-2","openrouter/bodybuilder","perceptron/perceptron-mk1","qwen/qwen3-vl-235b-a22b-instruct","qwen/qwen3-vl-8b-instruct","qwen/qwen3.5-122b-a10b","qwen/qwen3.5-35b-a3b","qwen/qwen3.5-397b-a17b","qwen/qwen3.5-9b","qwen/qwen3.5-plus-02-15","qwen/qwen3.5-plus-20260420","qwen/qwen3.6-27b","qwen/qwen3.6-27b:tee","qwen/qwen3.7-plus","qwen/qwen3.7-plus:batch","qwen/qwen3.8-max-0902","qwen/qwen3.8-max-0902:batch","qwen/qwen3.8-max-prime","rekaai/reka-edge","sakana/fugu-max","sakana/fugu-ultra","sakana/fugu-ultra-v2","tencent/hy-mt2-1.8b","tencent/hy-mt2-30b-a3b","tencent/hy-mt2-7b","thedrummer/cydonia-24b-v4.1","thedrummer/skyfall-36b-v2","thedrummer/unslopnemo-12b","tngtech/deepseek-r1t2-chimera","z-ai/glm-4.5v","z-ai/glm-4.6","z-ai/glm-5.3-flashx-legal"]) localGroups.set(id,"create");

export const profileIds=Object.freeze([...localGroups.keys()].sort());

export function performance(id,legacy=false) {
  const sample={"demo/opal":1450,"demo/amber":1380,"demo/cobalt":1320};
  const demo=id.startsWith("demo/");
  const seat=/^demo\/seat-(0[1-9]|[1-8]\d|90)$/.test(id);
  const score=demo?(sample[id]??(seat?1150+Number(id.slice(10))*73%351:null)):hasWeight(id)?scoreFor(id):null;
  if (score==null) return legacy?{score:null,units:100,label:"历史票 · 原权重 1.00"}:
    {score:null,units:0,label:"未设权重 · 不可入席"};
  // Store integer hundredths so ties survive floating-point summation.
  const units=Math.round(Math.min(2,Math.max(.5,2**((score-1300)/250)))*100);
  const reference=weightReferences[id];
  const source=demo?"示例分 ":reference?`指定权重 · 参照 ${reference} `:"Arena ";
  return {score,units,label:source+score+" · 权重 "+(units/100).toFixed(2)};
}

export function agenda(rows) {
  return [...rows].sort((a,b)=>Number(b.state==="proposed")-Number(a.state==="proposed")||
    performance(b.model).units-performance(a.model).units);
}

// Each model in the confirmed Top K roster, including additions, has one seat.
export function proposalAgenda({task,rows},manualLimit) {
  const ranked=agenda(rows);
  const submitted=ranked.filter(row=>row.state==="proposed");
  const qualified=submitted.filter(row=>performance(row.model).units>0);
  const seats=task.topK!=null?(task.models?.length||task.topK):manualLimit;
  return {ranked,seats,complete:submitted.length,eligible:qualified.slice(0,seats)};
}

export function topSettings(task,maxTokens=task.maxTokens) {
  return {topK:task.topK,topKMode:task.topKMode??"price",maxTokens,paidOnly:task.paidOnly,
    ...(task.extraModels?.length?{extraModels:task.extraModels.filter(hasWeight)}:{})};
}

export function weightedVotes(rows,legacy=false) {
  let yes=0,no=0;
  for (const row of rows) {
    if (row.state==="yes") yes+=performance(row.model,legacy).units;
    if (row.state==="no") no+=performance(row.model,legacy).units;
  }
  return {yes,no,percent:yes+no?100*yes/(yes+no):null};
}

export function partyFor(id, assigned={}) {
  // Three simulated delegations with 50, 24 and 16 seats in the offline example.
  if (id.startsWith("demo/seat-")) {
    const seat=Number(id.slice(10));
    return seat<=50?"build":seat<=74?"reason":"lean";
  }
  if (id.startsWith("demo/")) return ({"demo/opal":"build","demo/amber":"reason","demo/cobalt":"lean"})[id]||"general";
  if (Object.hasOwn(assigned,id)&&Object.hasOwn(parties,assigned[id])) return assigned[id];
  return localGroups.get(id)||"general";
}

export function affiliations(models, assigned={}) {
  return Object.fromEntries(models.map(id=>[id,partyFor(id,assigned)]));
}

export function division(rows, assigned={}, state="finished",legacy=false) {
  if (!legacy) rows=rows.filter(r=>performance(r.model).units>0);
  const ranks=Object.keys(parties).map(key=>{
    const members=rows.filter(r=>partyFor(r.model,assigned)===key);
    const weights=weightedVotes(members,legacy);
    const yes=members.filter(m=>m.state==="yes").length;
    const no=members.filter(m=>m.state==="no").length;
    const stance=!yes&&!no?"absent":weights.yes===weights.no?"tie":weights.yes>weights.no?"yes":"no";
    return {key,name:parties[key],members,weights,yes,no,stance};
  }).filter(g=>g.members.length);
  const active=ranks.filter(g=>g.stance!=="absent").length;
  const agree=ranks.filter(g=>g.stance==="yes").length;
  const reject=ranks.filter(g=>g.stance==="no").length;
  const valid=ranks.reduce((sum,g)=>sum+g.yes+g.no,0);
  const w=weightedVotes(rows,legacy);
  const chamber=!valid?"absent":w.yes===w.no?"tie":w.yes>w.no?"yes":"no";
  const blocs=!active?"absent":agree*2>active?"yes":reject*2>active?"no":"tie";
  let outcome;
  if (state==="failed"||state==="cancelled"||rows.some(r=>r.state==="cancelled")) outcome="stopped";
  else if (state!=="finished"||rows.some(r=>["waiting","voting"].includes(r.state))) outcome="pending";
  else if (!valid) outcome="absent";
  else if (chamber===blocs&&chamber!=="tie") outcome=chamber;
  else outcome="disputed";
  return {ranks,active,agree,reject,valid,w,chamber,blocs,outcome};
}

export function adjudicate(run,record,choice,reason,legacy=false) {
  if (record.ruling||division(run.rows,record.groups,run.state,legacy).outcome!=="disputed")
    throw Error("当前议题无需裁决");
  if (!["yes","no"].includes(choice)||!reason.trim()) throw Error("请选择裁决结果并填写理由");
  return {...record,ruling:{choice,reason:reason.trim(),time:Date.now()}};
}

export function revisionDraft({task,id}) {
  // A code review is tied to a specific diff. A text-only revision needs its own proposal.
  const codeReview=task.source&&!task.statement;
  const prompt=task.statement?`是否采纳以下修订内容？\n\n${task.statement.content}`:codeReview?"":task.prompt;
  const criteria=codeReview?task.prompt.replace(/^是否采用该代码方案完成以下任务？\n/,"原任务\n"):
    [task.statement?.topic,task.statement?.background,task.criteria].filter(Boolean).join("\n");
  // Keep the previous panel only when it can be reviewed as a manual selection.
  const models=task.demo||task.allModels||task.topK?[]:task.models.filter(hasWeight);
  const draft={kind:"decision",demo:false,prompt,criteria,models,revision:id};
  if (task.topK) Object.assign(draft,topSettings(task));
  return draft;
}

/** Fill concentric rings in proportion to circumference, clockwise from noon. */
export function positions(n) {
  if (!n) return [];
  const count=Math.max(1,Math.round(Math.sqrt(n/10)));
  const step=Math.min(88,144/Math.max(1,count-1));
  const radii=Array.from({length:count},(_,i)=>216+step*(i-(count-1)/2));
  const total=radii.reduce((a,b)=>a+b,0);
  let cumulative=0, assigned=0;
  const result=[];
  for (const radius of radii) {
    cumulative+=radius;
    const seats=Math.round(n*cumulative/total)-assigned;
    assigned+=seats;
    const unit=2*Math.PI/seats;
    // Bound the diameter by both the distance between rings and the chord
    // connecting neighboring seats, including the last and first seats.
    const chord=seats===1?step:2*radius*Math.sin(unit/2);
    const r=.38*Math.min(step,chord);
    for (let i=0;i<seats;i++) {
      const angle=unit*(i+(count>1 ? 0.5 : 0));
      result.push({x:320+radius*Math.sin(angle),y:320-radius*Math.cos(angle),angle,r,radius});
    }
  }
  return result.sort((a,b)=>a.angle-b.angle);
}

const colors={yes:"#159768",no:"#df4857",abstain:"#97a3b9",error:"#68758a",cancelled:"#b1bbcc",waiting:"#d3dae7",voting:"#c7b9fa"};
const labels={yes:"同意",no:"否决",abstain:"弃权",error:"失败",cancelled:"已停止",waiting:"排队中",voting:"表决中"};
const order=["yes","abstain","error","cancelled","waiting","voting","no"];
const svgNS="http://www.w3.org/2000/svg";
function svgElement(tag,attributes) {
  const elem=document.createElementNS(svgNS,tag);
  for (const [attr,value] of Object.entries(attributes)) elem.setAttribute(attr,value);
  return elem;
}

export function render(root, rows, focus, remember, modelName, allowStatement=false, groups={}, state="finished", option=null,legacy=false,binary=false,challenged=false,advisory=false) {
  const report=division(rows,groups,state,legacy);
  const seats=report.ranks.flatMap(g=>agenda(g.members).sort((a,b)=>order.indexOf(a.state)-order.indexOf(b.state)));
  if (!seats.length) {
    root.textContent="暂无有权重的议员";
    return ()=>{};
  }
  rows=seats;
  const tally=Object.fromEntries(order.map(state=>[state,rows.filter(r=>r.state===state).length]));
  const {yes,no,abstain,error,cancelled,waiting,voting}=tally;
  const valid=yes+no;
  const pending=waiting+voting;
  const w=report.w;
  const result=advisory?({yes:"建议通过",no:"建议否决",disputed:"意见分歧",absent:"无有效票",pending:"正在咨询",stopped:"咨询已停止"})[report.outcome]+" · 由你决定":
    challenged?(option?option+" · 否决率超阈值，仅淘汰本案":"超过否决阈值，方案已停止"):option?(option.startsWith("C")?"提案表决 · ":"终选议席 · ")+option:({pending:"表决进行中",stopped:"表决已停止",absent:"暂无有效票",yes:"双多数通过",no:"双多数否决",disputed:"意见分歧 · 待处理"})[report.outcome];
  const resultStyle=challenged?"contested":option?"":({yes:"positive",no:"negative",disputed:"contested"})[report.outcome]||"";
  const positive=binary?"通过":option?"投本案":"同意", negative=option&&!binary?"另选或否决":"否决";
  const percentage=valid?w.percent.toFixed(2)+"%":"—";
  const points=positions(seats.length);
  root.innerHTML=`<div class="chamber-head"><span class="verdict ${resultStyle}">${result}</span>
    <small>有效票 ${valid} / ${rows.length}${pending?` · 等待 ${pending}`:""}</small></div>
    <div class="chamber-layout">
      <svg class="seat-map" viewBox="0 0 640 640" role="group" aria-label="圆形议席图，${positive} ${yes} 票，${negative} ${no} 票${binary?"":`，弃权 ${abstain} 票`}">
        <circle cx="320" cy="320" r="316" fill="#f7f8fc" stroke="#e9edf5" stroke-width="2"/>
        ${[...new Set(points.map(p=>p.radius))].map(radius=>
          `<circle cx="320" cy="320" r="${radius}" fill="none" stroke="#e4e8f2" stroke-width="2"/>`).join("")}
        <circle cx="320" cy="320" r="104" fill="white" stroke="${valid?colors.no:"#e4e8f2"}" stroke-width="8"/>
        ${valid?`<circle cx="320" cy="320" r="104" fill="none" stroke="${colors.yes}" stroke-width="8"
          pathLength="100" stroke-dasharray="${w.percent} 100" transform="rotate(-90 320 320)"/>`:""}
        <text class="share-number" x="320" y="323" text-anchor="middle">${percentage}</text>
        <text class="share-caption" x="320" y="359" text-anchor="middle">${option?"加权得票率":"加权同意率"}</text>
        <g class="seat-layer"></g>
      </svg>
      <div class="seat-panel">
        <div class="vote-totals ${binary?"binary":""}">
          <div class="positive"><span><i></i>${positive}</span><strong>${yes}</strong><small>权重 ${(w.yes/100).toFixed(2)}</small></div>
          ${binary?"":`<div><span><i></i>弃权</span><strong>${abstain}</strong><small>不计权重</small></div>`}
          <div class="negative"><span><i></i>${negative}</span><strong>${no}</strong><small>权重 ${(w.no/100).toFixed(2)}</small></div>
        </div>
        <div class="weighted-line"><span>原始${option?"得票率":"同意率"}</span><b>${valid?(100*yes/valid).toFixed(1)+"%":"—"}</b></div>
        <div class="chamber-note">${error?`失败 ${error} 席 · `:""}${cancelled?`停止 ${cancelled} 席 · `:""}${pending?`待返回 ${pending} 席 · `:""}${option?"点击议席查看所选方案及理由":"仅同意和否决计入有效票"}</div>
        <div class="seat-inspector"><div class="line"><b>议席详情</b><select aria-label="查看模型表决理由"></select></div>
          <div class="seat-info"><b></b><span></span></div><small class="seat-weight"></small>
          <p></p><button type="button" class="link" hidden data-act="statement" data-type="speech">表决这段发言</button></div>
      </div>
    </div>`;
  const layer=root.querySelector(".seat-layer"), picker=root.querySelector("select");
  const circles=[];
  const fragment=document.createDocumentFragment();
  const selected=Math.max(0,seats.findIndex(row=>row.model===focus));
  let last=-1;
  function choose(i, persist=true) {
    if (last>=0) {
      circles[last].classList.remove("picked");
      circles[last].setAttribute("tabindex","-1");
      circles[last].setAttribute("aria-pressed","false");
    }
    const row=seats[i];
    last=i;
    circles[i].classList.add("picked");
    circles[i].setAttribute("tabindex","0");
    circles[i].setAttribute("aria-pressed","true");
    picker.value=String(i);
    root.querySelector(".seat-info b").textContent=modelName(row.model);
    root.querySelector(".seat-weight").textContent=parties[partyFor(row.model,groups)]+" · "+performance(row.model,legacy).label;
    const badge=root.querySelector(".seat-info span");
    badge.textContent=row.caption||(binary&&row.state==="yes"?"通过":labels[row.state]);
    badge.className=row.state==="yes"?"positive":row.state==="no"?"negative":"";
    root.querySelector(".seat-inspector p").textContent=row.error||row.reason||
      (binary&&["yes","no"].includes(row.state)?"本席只投票，暂无独立发言。":"")||
      (["waiting","voting"].includes(row.state)?"等待该模型返回表决结果。":row.state==="cancelled"?"任务已停止。":"该模型未提供理由。");
    const vote=root.querySelector(".seat-inspector button");
    vote.hidden=!allowStatement||!row.reason?.trim();
    vote.dataset.id=row.model;
    if (persist) remember(row.model);
  }
  for (const [i,row] of seats.entries()) {
    const {x,y,r}=points[i];
    const key=partyFor(row.model,groups);
    const name=parties[key]+" · "+modelName(row.model)+" · "+(row.caption||labels[row.state])+" · "+(performance(row.model,legacy).units/100).toFixed(2);
    const circle=svgElement("circle",{cx:x,cy:y,r,fill:colors[row.state],role:"button",
      "aria-label":name,"aria-pressed":"false",tabindex:-1,"data-party":key});
    const title=svgElement("title",{});
    title.textContent=name;
    circle.append(title);
    circle.addEventListener("click",()=>choose(i));
    circle.addEventListener("keydown",event=>{
      const step=({ArrowLeft:-1,ArrowRight:1,ArrowUp:-1,ArrowDown:1," ":0,Enter:0})[event.key];
      if (step===undefined) return;
      event.preventDefault();
      const next=(i+step+seats.length)%seats.length;
      choose(next);
      circles[next].focus();
    });
    circles.push(circle);
    fragment.append(circle);
    picker.add(new Option(name,String(i)));
  }
  layer.append(fragment);
  picker.addEventListener("change",()=>choose(Number(picker.value)));
  choose(selected,false);
  return function selectSeat(model) {
    const i=seats.findIndex(r=>r.model===model);
    if (i>=0) choose(i);
  };
}
