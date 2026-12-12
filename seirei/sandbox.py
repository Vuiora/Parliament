"""Run each check in its own Linux container. No project mounts or host test runner."""

import io
import json
import os
import subprocess
import tarfile
import tempfile
import threading
import time
import uuid

from .project import validate_path


DEFAULT_IMAGE = "python:3.13-alpine"
LOG_LIMIT = 12 * 1024
BOOTSTRAP = 'set -eu; mkdir /tmp/project; cd /tmp/project; tar -xf -; exec /bin/sh -c "$1"'


def docker_env():
    return {k: v for k, v in os.environ.items() if k.upper() != "OPENROUTER_API_KEY"}


class Docker:
    def __init__(self, image=DEFAULT_IMAGE, timeout=20):
        self.image = image
        self.timeout = timeout

    def check(self):
        try:
            result = subprocess.run(
                ["docker", "image", "inspect", self.image],
                capture_output=True, timeout=8, env=docker_env(),
            )
        except (OSError, subprocess.TimeoutExpired):
            raise ValueError("无法使用 Docker，请安装并启动 Docker Desktop") from None
        if result.returncode:
            if b"no such" in result.stderr.lower():
                raise ValueError(f"缺少镜像，请运行 docker pull {self.image}")
            raise ValueError("无法连接 Docker 引擎，请检查 Docker Desktop 和本地权限")
        info = json.loads(result.stdout)[0]
        if info["Os"] != "linux" or info["Config"].get("Volumes"):
            raise ValueError("需要带有 sh 和 tar 且不声明数据卷的 Linux 镜像")
        return info["Id"]

    def run(self, digest, files, command):
        name = "seirei-" + uuid.uuid4().hex
        args = [
            "docker", "run", "--rm", "-i", "--name", name, "--pull=never", "--network=none",
            "--read-only", "--user=65534:65534", "--cap-drop=ALL", "--security-opt=no-new-privileges",
            "--memory=256m", "--memory-swap=256m", "--cpus=1", "--pids-limit=64",
            "--tmpfs=/tmp:rw,nosuid,nodev,size=64m,mode=1777", "--log-driver=none",
            "--env=HOME=/tmp", "--entrypoint=/bin/sh", digest, "-c", BOOTSTRAP, "seirei", command,
        ]
        started = time.monotonic()
        output = bytearray()
        timed_out = False
        with tempfile.TemporaryFile() as archive:
            with tarfile.open(fileobj=archive, mode="w") as tar:
                for path, content in files.items():
                    validate_path(path)
                    data = content.encode()
                    info = tarfile.TarInfo(path)
                    info.size = len(data)
                    info.mode = 0o644
                    tar.addfile(info, io.BytesIO(data))
            archive.seek(0)
            with subprocess.Popen(args, stdin=archive, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  env=docker_env()) as proc:
                def drain():
                    while block := proc.stdout.read(8192):
                        output.extend(block[:max(0, LOG_LIMIT + 1 - len(output))])

                reader = threading.Thread(target=drain, daemon=True)
                reader.start()
                try:
                    proc.wait(timeout=self.timeout)
                except subprocess.TimeoutExpired:
                    timed_out = True
                    proc.kill()
                    proc.wait()
                    subprocess.run(["docker", "rm", "-f", name], capture_output=True,
                                   timeout=10, env=docker_env())
                reader.join()
        log = output[:LOG_LIMIT].decode("utf-8", "replace")
        if len(output) > LOG_LIMIT:
            log += "\n… 仅显示前 12 KiB"
        if timed_out:
            log += f"\n超过 {self.timeout} 秒，已终止"
        elif proc.returncode == 125:
            raise ValueError("容器启动失败 · " + log[:300])
        return {"passed": not timed_out and proc.returncode == 0, "log": log,
                "exit": None if timed_out else proc.returncode,
                "seconds": round(time.monotonic() - started, 2)}
