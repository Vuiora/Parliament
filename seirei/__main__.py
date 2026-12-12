import argparse
import os
import shutil
from pathlib import Path

from .demo import EXAMPLE
from .engine import Workbench
from .sandbox import DEFAULT_IMAGE, Docker
from .server import make_server


def main():
    parser = argparse.ArgumentParser(description="Parliament（议会）本地多模型工作台")
    parser.add_argument("project", nargs="?", type=Path, help="代码区根目录，省略时使用示例副本")
    parser.add_argument("--image", default=DEFAULT_IMAGE, help="本地 Linux 测试镜像")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--timeout", type=int, default=20, help="每项测试的秒数上限")
    args = parser.parse_args()
    if not 1 <= args.timeout <= 600 or not 1 <= args.port <= 65535:
        parser.error("端口或超时时间不在有效范围内")
    if not args.image or args.image.startswith("-"):
        parser.error("无效的镜像名称")
    playground = Path(".parliament/playground")
    if not args.project and not playground.exists():
        # Keep the user's existing offline project when upgrading.
        for legacy in (Path(".congress/playground"), Path(".seirei/playground"), Path(".seiren/playground")):
            if legacy.is_dir():
                playground = legacy
                break
    root = (args.project or playground).resolve()
    if not args.project and not root.exists():
        shutil.copytree(EXAMPLE, root, ignore=shutil.ignore_patterns("__pycache__"))
    if not root.is_dir():
        parser.error("指定的代码目录不存在")
    app = Workbench(root, Docker(args.image, args.timeout), os.getenv("OPENROUTER_API_KEY", "").strip(),
                    allow_demo=args.project is None)
    with make_server(app, args.port) as server:
        print(f"Parliament  http://127.0.0.1:{server.server_port}  ·  {root}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
