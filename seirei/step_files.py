"""Branch-local text edits. No OS paths, commands or model-supplied tools."""
from .steps import Problem, text


class FileProblem(Problem):
    def __init__(self, contents, writable):
        super().__init__()
        if not contents or not set(writable) <= contents.keys():
            raise ValueError("可编辑文件必须包含在提供的快照内")
        self.contents = dict(contents)
        self.files = {name: "editable" if name in writable else "read only" for name in contents}

    def materials(self, step):
        return {"files": {name: {"access": self.files[name], "content": self.contents[name]}
                          for name in step["files"]}}

    def instruction(self, final):
        return (
            'Solve this local task directly. Return one JSON object with '
            '{"result":"brief self-contained conclusion or handoff","reason":"why this is correct",'
            '"edits":[{"file":"exact name","before":"exact unique original substring","after":"replacement"}]}. '
            'For code changes give the actual necessary edits now, applied in order. Use exact whitespace, '
            'minimal unique context, JSON escaped newlines. Never edit read only files. Do not use ellipses. '
            'For an analysis-only task or if no edits are needed, edits may be []. Do not claim to have '
            'run tests. Limit result and reason to 600 characters each. Never change the assessment setup.'
        )

    def validate(self, data, step, final):
        edits = data.get("edits")
        if not isinstance(edits, list) or len(edits) > 40:
            raise ValueError("修改须为数组，最多 40 处")
        clean = []
        for edit in edits:
            if (not isinstance(edit, dict) or set(edit) != {"file", "before", "after"}
                    or edit["file"] not in step["files"] or self.files[edit["file"]] != "editable"):
                raise ValueError("只能修改本步可见且可编辑的文件")
            if (not all(isinstance(edit[k], str) and len(edit[k]) <= 32000 and "\0" not in edit[k]
                        for k in ("before", "after")) or not edit["before"]):
                raise ValueError("无效的文本修改")
            clean.append(dict(edit))
        self.preview(clean)
        return dict(result=text(data.get("result"), 1000), reason=text(data.get("reason"), 1000), edits=clean)

    def preview(self, edits):
        snapshot = self.contents.copy()
        for edit in edits:
            path, before, after = edit["file"], edit["before"], edit["after"]
            if snapshot[path].count(before) != 1:
                raise ValueError("原文未唯一匹配，整份修改未采用")
            snapshot[path] = snapshot[path].replace(before, after, 1)
            if len(snapshot[path].encode()) > 1_000_000:
                raise ValueError("文件过大")
        return snapshot

    def apply(self, proposal):
        self.contents = self.preview(proposal["edits"])
        return proposal["result"]
