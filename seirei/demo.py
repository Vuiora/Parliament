"""Offline fixtures for generation and voting. The checks run in real containers."""

from pathlib import Path

EXAMPLE = Path(__file__).resolve().parent.parent / "example"
MOTION = "是否应将全部自动化测试通过，设为代码部署的必要条件？"
TOPIC = "怎样减少代码上线后的故障，同时保持交付速度？"
PROPOSALS = {
    "demo/opal": ("分批发布，异常时暂停扩量",
                  "先向 5% 的用户发布，观察 30 分钟。若错误率比旧版高 0.5 个百分点以上，立即暂停并回滚。"
                  "否则逐步扩大到 25%、50% 和全部用户。\n\n小流量阶段可能漏掉少见问题。试行四周，记录故障影响人数和发布耗时。"),
    "demo/cobalt": ("按改动风险划分测试范围",
                    "文档和样式改动只运行相关检查，涉及数据写入和权限的改动运行全套测试。"
                    "无法确定影响范围时也运行全套测试。\n\n每天补跑一次全套测试。若连续两次发现漏测，暂停分级并修订规则。"),
    "demo/amber": ("给高风险改动增加独立复核",
                   "涉及数据迁移或权限变化时，由另一位维护者核对回滚步骤和测试结果。其余改动沿用现有流程。"
                   "\n\n复核可能增加等待时间。每周跟踪等待时长和遗漏的缺陷，四周后决定是否继续。"),
}
SEATS = [f"demo/seat-{i:02}" for i in range(1, 91)]
OPTIONS = {
    "demo": True,
    "prompt": "修复 slugify 函数，让文章标题可以转换成适合 URL 的短链接。保留中文和带重音的字母，英文转为小写。",
    "criteria": "将连续的空格、标点和下划线合并为一个短横线，去掉首尾短横线。空输入返回空字符串。只使用 Python 标准库。",
    "files": ["slug.py", "test_slug.py"],
    "editable": ["slug.py"],
    "support": [],
    "models": ["demo/opal", "demo/cobalt", "demo/amber"],
    "checks": [
        {"name": "英文与数字", "command": "python -m unittest test_slug.SlugTests.test_english"},
        {"name": "多语言支持", "command": "python -m unittest test_slug.SlugTests.test_unicode"},
        {"name": "边界处理", "command": "python -m unittest test_slug.SlugTests.test_edges"},
    ],
    "voting": True,
}

SOLUTIONS = {
    "demo/opal": (
        "用 Unicode 正则合并分隔符，同时保留各语言的字母和数字。",
        'import re\n\n\ndef slugify(title):\n    return re.sub(r"[\\W_]+", "-", title.lower()).strip("-")\n',
    ),
    "demo/cobalt": (
        "仅保留小写英文字母和数字，连续分隔符替换为短横线。",
        'import re\n\n\ndef slugify(title):\n    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")\n',
    ),
    "demo/amber": (
        "逐个判断 Unicode 字符，用 split 和 join 合并全部分隔符。",
        'def slugify(title):\n    words = "".join(c if c.isalnum() else " " for c in title.lower())\n    return "-".join(words.split())\n',
    ),
}


class Demo:
    def judge(self, model, state, question, mode):
        if (state["candidate"] or {}).get("kind") == "commandPlan":
            if model in SEATS:
                return "no" if state["topic"] == "C1" and model in SEATS[:2] else "yes"
            return "no" if model == "demo/cobalt" and not state["history"] else "yes"
        if state["candidate"]:
            return "yes"
        if model in SEATS:
            # Keep several live objections so the demo exercises successive forks.
            battles = sum(m["role"] == "counter" for m in state["broadcasts"])
            return "yes" if SEATS.index(model) < 57 + 4 * battles else "no"
        if "agent" in state["context"] and state["history"]:
            return "yes"
        return self.decide(model, state["question"], state["context"])["choice"]

    def chat(self, model, system, payload):
        if payload["stage"] == "rank":
            order = sorted(c["id"] for c in payload["options"])
            if model == "demo/cobalt":
                order.reverse()
            elif model == "demo/amber" and len(order) > 2:
                order[1], order[2] = order[2], order[1]
            return {"order": order}
        if payload["stage"] == "check":
            return {"conflict": "离线演示无法判断自定义宪法，请手动核对本次任务与宪法是否冲突。"}
        if payload["stage"] == "nominate":
            return {"direction": "用逐字符扫描替代正则，遇到下一个有效字符才补分隔符。" if model == SEATS[0] else ""}
        if payload["stage"] == "endorse":
            return {"choice": "D1"}
        if payload["stage"] == "investigate":
            return {"finding": ("用 isalnum() 判断中文和重音字母。例如 É_中 应得到 é-中。"
                                if model == SEATS[0] else "连续标点只记录一个待插入的分隔符，尾部不补。例：a...b! 应得到 a-b。")}
        if payload["stage"] == "synthesize":
            return {"title": "单次扫描，延迟插入短横线",
                    "content": "转小写后逐字符检查。遇到分隔符时置位，下一个字母或数字到来且已有输出时才插入短横线。"
                               "用 É_中 和 a...b! 验证多语言与边界。此方案仍需实际测试。"}
        stage, state = payload["stage"], payload["state"]
        code = "agent" in state["context"] or "tests" in state["context"]
        if stage == "review":
            return {"text": ("用多语言用例验证非英文字符能否保留。", "还应测试连续标点和下划线。",
                             "建议增加全部字符均为分隔符的边界用例。")[self._speaker_index(model) % 3]}
        if stage == "counter":
            targets = [m for m in state["broadcasts"] if m["role"] == "veto"]
            item = targets[self._speaker_index(model) % len(targets)]
            return {"replies": [{"id": item["id"], "text":
                    "当前已覆盖中文和边界情况，未通过指定测试的方案不能入选。" if code else
                    "可以记录每次失败，并在同一版本上复跑，区分偶发失败与真实回归。"}]}
        if stage == "veto":
            if code:
                return {"text": "需要明确保留中文和连续分隔符的验收用例。"}
            return {"text": ("偶发失败会拖延紧急修复，如何验证测试稳定性？",
                             "应先明确哪些改动需要全部检查，否则可能增加等待时间。")[self._speaker_index(model) % 2]}
        return {"text": {
            "reply": "现有检查仍可能漏掉边界，请说明怎样复核。" if code else "复跑也要耗时，能否限制等待时间？",
            "closing": "可以在写入前核对差异和每项测试结果。" if code else "为复跑设定时限，超时后由维护者复核。",
            "challenge": "请补充关键测试范围、失败后的处理方式和可接受的等待时间。",
        }[stage]}

    @staticmethod
    def _speaker_index(model):
        return SEATS.index(model) if model in SEATS else OPTIONS["models"].index(model)

    def propose(self, model, task):
        if task.get("commandMode"):
            if model in SEATS:
                title = ("先统一分隔符再合并", "按标点拆分再拼接", "逐字符过滤", "使用 Unicode 正则", "先分词再小写")[SEATS.index(model)]
                return {"title": title, "content": title + "，保留多语言字符，运行指定的三组测试。"}
            return {"title": ("使用 Unicode 正则", "按英文字符筛选", "逐字符处理分隔符")[self._speaker_index(model)],
                    "content": SOLUTIONS[model][0] + "运行指定的三组测试，检查多语言和边界输入。"}
        title, content = PROPOSALS[model]
        return {"title": title, "content": content}

    def decide(self, model, question, context):
        if "agent" in context:
            if model == "demo/cobalt":
                return {"choice": "no", "reason": "建议先补充更多输入边界的测试。"}
            return {"choice": "yes", "reason": "目标清晰，修改范围明确，可在示例副本中验证。"}
        if model in SEATS:
            index = SEATS.index(model)
            if "statement" in context:
                if index < 60:
                    return {"choice": "yes", "reason": "方向可行，建议先小范围验证，再决定是否推广。"}
                if index < 84:
                    return {"choice": "no", "reason": "目前的论据不足以证明收益能够覆盖实施成本。"}
                return {"choice": "abstain", "reason": "需要更多实际运行数据。"}
            if index < 57:
                reasons = ["能在发布之前拦截已知回归。", "同一套验收标准更容易复核。", "可以减少紧急回滚次数。"]
                return {"choice": "yes", "reason": reasons[index % 3]}
            if index < 86:
                reasons = ["偶发失败的非关键测试可能阻塞紧急修复。", "建议按风险分级，只要求关键测试全部通过。"]
                return {"choice": "no", "reason": reasons[index % 2]}
            return {"choice": "abstain", "reason": "缺少测试稳定性和紧急发布流程的信息。"}
        if not all(t["passed"] for t in context["tests"]):
            return {"choice": "no", "reason": "方案仍有未通过的验收测试。"}
        if model == "demo/cobalt":
            return {"choice": "no", "reason": "建议补充超长标题的测试后再采用。"}
        return {"choice": "yes", "reason": "该方案已通过给定的全部验收测试。"}

    def generate(self, model, task, snapshot):
        if model in SEATS:
            model = "demo/opal" if SEATS.index(model) % 2 else "demo/amber"
        summary, content = SOLUTIONS[model]
        return {"summary": summary, "files": [{"path": "slug.py", "content": content}]}

    def vote(self, model, task, choices):
        preferred = "isalnum" if model == "demo/opal" else r"[\W_]"
        choice = next((c for c in choices if preferred in c["diff"]), choices[0])
        return {"choice": choice["id"], "reason": "示例票 · 偏好" +
                ("逐字符处理" if preferred == "isalnum" else "简洁的正则表达式")}

    adopt = vote
