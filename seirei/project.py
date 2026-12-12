"""Selected UTF-8 inputs and validated, project-relative outputs."""

import difflib
import os
import re
import stat
import tempfile
from dataclasses import dataclass
from pathlib import Path


MAX_BYTES = 96 * 1024
MAX_SUPPORT_BYTES = 4 * 1024 * 1024
MAX_AGENT_BYTES = 256 * 1024
EXTENSIONS = set("""
.py .pyi .js .jsx .ts .tsx .mjs .cjs .json .html .css .scss .vue .svelte
.sh .toml .yaml .yml .ini .txt .md .rs .go .java .c .h .cpp .hpp .cs
.php .rb .kt .swift .sql .xml .lua .dart .gradle .mod .sum .lock
""".split())
IGNORED = {"node_modules", "__pycache__", "venv", "build", "dist", "target", "vendor"}
SENSITIVE = re.compile(r"(^|[-_.])(secrets?|credentials?|tokens?|passwords?|id_rsa|private[-_]?key)([-_.]|$)", re.I)
INVALID = re.compile(r'[\x00-\x1f:*?"<>|\\]')


class PathConflict(ValueError):
    """A model-proposed output cannot be created without replacing a local path."""


def validate_path(name):
    if not isinstance(name, str) or not name or len(name) > 240 or INVALID.search(name):
        raise ValueError("文件路径无效")
    for part in name.split("/"):
        if (not part or part.startswith(".") or part.endswith((".", " "))
                or part.lower() in IGNORED or SENSITIVE.search(part)
                or re.fullmatch(r"(con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³])(\..*)?", part, re.I)):
            raise ValueError("请使用项目内的普通源文件路径")
    if Path(name).suffix.lower() not in EXTENSIONS and Path(name).name not in {"Makefile", "Dockerfile"}:
        raise ValueError("不支持该文件类型")


def linked(path):
    return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())


def checked(root, name, *, creating=False):
    validate_path(name)
    if linked(root) or root.resolve(strict=True) != root:
        raise ValueError("项目目录已变化")
    path = root
    parts = name.split("/")
    for index, part in enumerate(parts):
        path = path / part
        if linked(path):
            raise ValueError("不允许使用符号链接或目录联接")
        if creating and index < len(parts) - 1 and path.exists() and not path.is_dir():
            raise PathConflict(f"子目录位置已被文件占用 · {name}")
    if not path.resolve().is_relative_to(root) or (not creating and not path.parent.is_dir()):
        raise ValueError(f"请使用项目内已存在的目录 · {name}")
    if creating and path.exists():
        raise PathConflict(f"新文件与已有路径冲突，未覆盖 · {name}")
    if path.exists() and (not path.is_file() or path.stat().st_nlink != 1):
        raise ValueError("仅支持没有硬链接的普通文件")
    return path


def target_folder(root, name):
    """Resolve a project-relative directory without following junctions or symlinks."""
    if not isinstance(name, str) or not name:
        raise ValueError("请选择项目目录或子文件夹")
    path = root
    if name != ".":
        validate_path(name + "/file.txt")
        for part in name.split("/"):
            path = path / part
            if linked(path):
                raise ValueError("目标目录不允许符号链接或目录联接")
    if not path.is_dir() or path.resolve(strict=True) != path or not path.is_relative_to(root):
        raise ValueError("目标文件夹须为启动项目内已存在的普通目录")
    return path


def available(root, *, folders=None, limit=2000):
    result = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d.lower() not in IGNORED
                         and not SENSITIVE.search(d)
                         and not linked(Path(folder) / d))
        if folders is not None and len(folders) < limit:
            name = Path(folder).relative_to(root).as_posix()
            try:
                target_folder(root, name)
                folders.append(name)
            except (OSError, ValueError):
                dirs.clear()
                continue
        for file in sorted(files):
            name = (Path(folder) / file).relative_to(root).as_posix()
            try:
                if checked(root, name).stat().st_size <= MAX_SUPPORT_BYTES:
                    result.append(name)
                    if len(result) == limit:
                        return result
            except (OSError, ValueError):
                continue
    return result


def read_text(path, limit=MAX_BYTES):
    with path.open("rb") as f:
        data = f.read(limit + 1)
    if len(data) > limit or b"\0" in data:
        raise ValueError(f"文件过大或为二进制内容 · {path.name}")
    return data.decode("utf-8")


@dataclass
class Snapshot:
    root: Path
    files: dict[str, str]
    editable: list[str]
    support: dict[str, str]
    folders: tuple[str, ...] | None = None

    @property
    def change_limit(self):
        return MAX_AGENT_BYTES if self.folders is not None else MAX_BYTES

    @classmethod
    def take_folder(cls, root):
        """Freeze local test inputs separately from each member's on-demand reads."""
        folders = []
        names = available(root, folders=folders, limit=2001)
        if len(names) > 2000 or len(folders) > 2000:
            raise ValueError("文件或目录超过 2,000 个，请缩小目标文件夹或改用逐文件授权")
        if len({name.casefold() for name in names}) != len(names):
            raise ValueError("目录中存在仅大小写不同的文件，请改用逐文件授权")
        files, support = {}, {}
        total = 0
        for name in names:
            path = checked(root, name)
            try:
                text = read_text(path, MAX_SUPPORT_BYTES)
            except ValueError:
                continue  # Binary and non-UTF-8 files are outside the source directory listing.
            size = len(text.encode())
            total += size
            if total > MAX_SUPPORT_BYTES:
                raise ValueError("文件夹源码合计超过 4 MiB，请选择子文件夹或改用逐文件授权")
            if size <= MAX_AGENT_BYTES:
                files[name] = text
            else:
                support[name] = text
        return cls(root, files, list(files), support, tuple(folders))

    @classmethod
    def take(cls, root, files, editable, support=None):
        support = [] if support is None else support
        groups = [files, editable, support]
        if not all(isinstance(g, list) and all(isinstance(x, str) for x in g) for g in groups):
            raise ValueError("文件列表无效")
        names = files + support
        if len(files) > 40 or len(support) > 500:
            raise ValueError("模型文件最多 40 个，另可选 500 个仅沙箱文件")
        if len({x.casefold() for x in names}) != len(names) or not set(editable) <= set(files):
            raise ValueError("文件不可重复，可修改文件须在模型文件中")
        content = {}
        local = {}
        total = 0
        local_total = 0
        for name in names:
            path = checked(root, name)
            if name in support:
                local[name] = read_text(path, MAX_SUPPORT_BYTES)
                local_total += len(local[name].encode())
                if local_total > MAX_SUPPORT_BYTES:
                    raise ValueError("仅沙箱文件合计超过 4 MiB")
                continue
            content[name] = read_text(path)
            total += len(content[name].encode())
            if total > MAX_BYTES:
                raise ValueError("选中文件合计超过 96 KiB")
        return cls(root, content, editable, local)

    def changes(self, proposed):
        if not isinstance(proposed, list):
            raise ValueError("模型没有返回文件列表")
        if len(proposed) > 40:
            raise ValueError("每份方案最多修改或新建 40 个文件")
        result = {}
        seen = set()
        reserved = {p.casefold() for p in self.files.keys() | self.support.keys()}
        additions = set()
        for item in proposed:
            if not isinstance(item, dict) or not isinstance(item.get("content"), str):
                raise ValueError("模型返回的文件格式无效")
            name, content = item.get("path"), item["content"]
            validate_path(name)
            key = name.casefold()
            if key in seen or "\0" in content:
                raise ValueError("模型返回了未授权、重复或无效的文件")
            seen.add(key)
            if name not in self.editable:
                if key in reserved:
                    raise ValueError(f"没有修改该文件的权限 · {name}")
                checked(self.root, name, creating=True)
                additions.add(key)
                if self.folders is None and len(additions) + len(self.files) > 40:
                    raise ValueError("选中文件与新文件合计最多 40 个")
            before = self.files.get(name)
            if before and "\r\n" in before and "\n" not in before.replace("\r\n", ""):
                content = content.replace("\r\n", "\n").replace("\n", "\r\n")
            if content != before:
                result[name] = content
        if not result:
            raise ValueError("模型没有产生改动")
        for name in additions:
            if any(parent.as_posix() in additions for parent in Path(name).parents):
                raise PathConflict("同一方案中的文件与子目录路径冲突")
        if sum(len(v.encode()) for v in result.values()) > self.change_limit:
            raise ValueError(f"模型输出超过 {self.change_limit // 1024} KiB")
        return result

    def diff(self, changes):
        lines = []
        for name, after in changes.items():
            before = self.files.get(name, "")
            if name not in self.files and not after:
                lines.append(f"--- /dev/null\n+++ b/{name}\n")
            for line in difflib.unified_diff(
                before.splitlines(True), after.splitlines(True),
                "a/" + name if name in self.files else "/dev/null", "b/" + name,
            ):
                lines.append(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n")
        return "".join(lines)

    def verify(self, changes=()):
        for name, before in (self.files | self.support).items():
            path = checked(self.root, name)
            if not path.exists() or read_text(path, MAX_SUPPORT_BYTES) != before:
                raise ValueError(f"评测后文件发生变化，请重新评测 · {name}")
        for name in changes:
            if name not in self.files:
                checked(self.root, name, creating=True)

    def deploy(self, changes):
        if self.changes([{"path": k, "content": v} for k, v in changes.items()]) != changes:
            raise ValueError("候选内容校验失败")
        self.verify(changes)
        staged, originals, written, created = {}, {}, [], []
        committed = False
        try:
            for name, content in changes.items():
                if name not in self.files:
                    # No directories are created while generating, voting or previewing.
                    directory = self.root
                    for part in name.split("/")[:-1]:
                        directory = directory / part
                        if linked(directory) or not directory.resolve().is_relative_to(self.root):
                            raise ValueError("新文件目录已变化")
                        if not directory.exists():
                            directory.mkdir()
                            created.append(directory)
                        if linked(directory) or not directory.is_dir():
                            raise ValueError("新文件目录不可用")
                path = checked(self.root, name)
                staged[path] = stage(path, content)
                if name in self.files:
                    originals[path] = stage(path, self.files[name])
            self.verify(changes)
            for path, temp in staged.items():
                checked(self.root, path.relative_to(self.root).as_posix(), creating=path not in originals)
                if path in originals:
                    os.replace(temp, path)
                else:
                    install_new(temp, path)
                written.append(path)
            committed = True
        except (OSError, ValueError):
            for path in reversed(written):
                if path in originals:
                    os.replace(originals[path], path)
                else:
                    path.unlink()
            raise
        finally:
            for temp in [*staged.values(), *originals.values()]:
                temp.unlink(missing_ok=True)
            if not committed:
                for directory in reversed(created):
                    try:
                        directory.rmdir()
                    except OSError:
                        pass  # A non-empty directory may now contain someone else's work.


def install_new(temp, path):
    # Neither operation overwrites an existing file on the respective platform.
    if os.name == "nt":
        os.rename(temp, path)
    else:
        os.link(temp, path)


def stage(path, content):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(content.encode())
            f.flush()
            if path.exists():
                os.chmod(temp, stat.S_IMODE(path.stat().st_mode))
        except Exception:
            f.close()
            temp.unlink(missing_ok=True)
            raise
    return temp
