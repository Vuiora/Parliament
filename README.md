<p align="center">
  <img src="seirei/web/logo.svg" width="64" alt="">
</p>

<h1 align="center">Parliament</h1>

<p align="center">
  A local workbench for asking multiple models to solve a problem, challenge each other’s proposals, and test the result.
</p>

<p align="center">
  <strong>English</strong> · <a href="README.zh-CN.md">简体中文</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#inside-a-session">Session explorer</a> ·
  <a href="#working-with-code">Code tasks</a> ·
  <a href="LICENSE">Apache 2.0</a>
</p>

![Parliament showing 30 seats and 21 proposals in the final step of a recorded session. The selected proposal passed verification with seven yes votes and fifteen no votes.](docs/screenshots/chamber-en.png)

**What happens when a vote and a test disagree?** In the session above, all 22 valid ballots rejected GPT-OSS-20B’s proposal. It still passed the local arithmetic check. GPT-OSS-120B’s proposal passed the same check and Parliament selected it, with 7 votes in favor and 15 against.

Parliament uses OpenRouter to collect independent proposals and run debates. You can give a step an objective check, such as a calculation or a test command. Parliament then checks every valid proposal, including withdrawn and unanimously rejected ones. Only proposals that pass that check can win the step.

## Quick start

Use **Python 3.12+** and a version of Git that supports SHA-256 repositories. Git 2.41+ is recommended. The server uses the Python standard library and the browser loads JavaScript directly.

```sh
git clone https://github.com/Vuiora/Parliament.git
cd Parliament
python -m parliament
```

Open the [English session explorer](http://127.0.0.1:8765/#explorer/en). The recorded run works without an API key or Docker. Select a proposal, then click a numbered seat to see that member’s vote and weight. **Export** downloads a JSON summary that omits prompts, answers, messages and raw request logs.

The explorer supports English and Chinese. Setup forms, detailed reports and the [operator guide](docs/guide.md) are in Chinese.

| To try | Open after starting the server | Requirements |
| --- | --- | --- |
| Inspect the recorded math session | [Session explorer](http://127.0.0.1:8765/#explorer/en) | Python |
| See a simulated debate | [Model council](http://127.0.0.1:8765/#council) → 总统模式 → 90 席示例 | Python |
| Compare three fixes for a Python function | [Code evaluation](http://127.0.0.1:8765/#code) → 离线示例 → 开始评测 | Docker with the image below |
| Solve a new problem | [Multi-step solve](http://127.0.0.1:8765/#steps) | OpenRouter key and a spending limit |

For a live run, enter your own OpenRouter key under **API settings** or set `OPENROUTER_API_KEY` before launch. Choose **New run**, enter the problem, set the number of steps and the budget in USD, then select 2–100 members. Review the settings before clicking **确认预算并开始**. After the run ends, choose **会话总览** in its report to explore your own results.

## Inside a session

### Who sees what

The highest-ranked eligible model produces a plan and sits out the vote. At each step, members receive the current subproblem and the selected conclusions it depends on. They work independently before seeing each other’s proposals. Each speaker’s broadcast uses a separate `assistant` message with a unique speaker `name` and model identity. The next step starts with fresh messages.

Every member votes yes or no on each proposal and names a first choice if they support any. The seat map shows the **unweighted** share of valid yes votes. Green means yes, red means no and gray means a missing ballot. The shield marks the selected proposal. An unknown check means the system could not establish a result or no check was configured.

### Following a dissenting proposal

![Branch history showing the main chamber, nine forks, their leaders, and the step where each fork began.](docs/screenshots/branches-en.png)

If the author of a losing proposal still backs it and another member explicitly joins, they can continue the remaining steps in a separate chamber. If a broadcast changes the author’s mind, Parliament preserves the earlier position for a possible fork. The revised position stays in the original chamber. Each seat gets one vote per chamber.

Choose a row in **Branches** to inspect the fork. A fork formed on the last step links to its original proposal. With a final-step check, a verified branch can supply the final result. If several passing code changes differ, you decide which to keep. Optional dynamic weights use verified proposal and voting outcomes to adjust each member’s influence on later steps, within 50–150% of its baseline.

### Tracking cost and recovery

![Token usage in the recorded run, including input and output tokens, billed costs, truncations and recovered responses.](docs/screenshots/tokens-en.png)

The planner, members, forks and retries share one budget. Parliament reserves estimated cost before sending a request, reconciles reported charges and keeps unresolved amounts reserved. The recorded solver made **275 requests** with **$0.8756 billed** and **$0.1123 reserved**. External grading was separate. The replay groups requests in tens. Local reports show aggregate token totals.

| Multi-step setting | Default |
| --- | ---: |
| Steps | 3 |
| Proposal output limit per request | 32,768 tokens |
| Planning, voting and reconsideration limit per request | 8,192 tokens |
| Additional attempts after truncation | 2 |

Provider and context limits can reduce these ceilings. When a proposal cuts off, Parliament can ask the original model to continue. If the response has no usable text, or a different stage cuts off, it requests a fresh, shorter response. In this run, 26 outputs were truncated and 10 complete responses were recovered.

> **How to interpret this example**
>
> The [bundled replay](seirei/web/replay.js) covers one closed-book Humanity’s Last Exam (HLE) math problem. Across the main chamber and nine forks, 33 of 95 proposals passed task-specific checks. The final answer from the main chamber matched the reference under exact integer arithmetic. A separate GPT-4o judge marked all eight submitted results incorrect. The replay reports the local checks. It carries no official HLE score and contains no benchmark question or solution.

## Working with code

Start a Linux container engine and pull the default test image. Launch Parliament from its repository with the directory you want it to work in.

```sh
docker pull python:3.13-alpine
python -m parliament "../my-project" --port 8766
```

1. Open the [folder agent](http://127.0.0.1:8766/#agent). Select a subdirectory or explicitly choose files. With folder access, members can inspect files and propose new paths within the authorized scope.
2. Describe the change and specify trusted tests, such as `python -m unittest discover -v`. Check the models, cost estimate and files that may be sent.
3. Members work on independent copies. Parliament runs your tests in network-disabled containers and votes on eligible changes.
4. Inspect the diff before clicking **确认写入**. Parliament checks whether the original files changed before applying the selected patch.

Without a project path, Parliament uses a local copy of [the example project](example) in `.parliament/playground`. Multi-step code verification provides a preview only. Use the folder agent or code evaluation workflow for confirmed writes.

## Decision rules

| Mode | What the user controls |
| --- | --- |
| Constitution | A standing project requirement applies to future tasks. The council cannot vote it down. |
| President | The vote is advisory. If vetoes exceed the threshold, the run pauses for your decision. |
| Command | A one-time instruction has constitutional priority. You approve any exception, review the ranked proposals and decide when execution starts. |

- **Membership.** Seats require an Arena score or an assigned weight. In the council, select models manually, use all eligible models or take the top K by performance or lowest estimated cost. Either top-K list accepts extra models.
- **Majorities.** Regular votes require a weighted majority across members and a majority of active factions. In a regular council vote, a tie or conflict goes to you for a ruling or revision. The default veto threshold is strictly above 50% of valid votes. A veto removes that proposal from ordinary consideration while other candidates continue.
- **Debate.** Members can explain objections, answer a rebuttal and vote again. Each member’s own model makes the binary decision by default. Native Jev is optional. The original models still write speeches and perform tasks.
- **Minority research.** In command mode, members can investigate a shared alternative when both thresholds are met. The defaults are two seats and 20% of the chamber. Only the sponsors vote on that separate report.

## Local data and costs

The server listens on `127.0.0.1` for one trusted user. Tabs connected to the same process share its key and run history. A key entered through the UI lives in server memory. Restarting clears it. Project constitutions persist as plain text in `.parliament/constitutions.sqlite3`.

Live runs send the constitution, task and authorized content to OpenRouter and the selected providers. Folder access may expose source files and candidate diffs. Choose a narrow scope and keep credentials out of prompts, files and test commands. Top-K estimates cover the initial calls. Speeches, rankings, retries, agent steps and additional votes can add cost.

## Development

Python tests use simulated model responses. Frontend tests require Node.js 22.7+. Set `SEIREI_DOCKER_TESTS=1` to include the container integration tests.

```sh
python -m unittest discover -s tests -v
node --test tests/*.test.mjs
git rev-parse --show-object-format
```

The last command prints `sha256` in a Git checkout.

## License and attribution

Parliament is licensed under [Apache 2.0](LICENSE). The bundled text rankings come from the [LMArena dataset](https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Model ID mappings draw on [llm-pareto](https://github.com/KaidevLabs/llm-pareto). See [NOTICE](NOTICE) for details.
