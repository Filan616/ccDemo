"""Docker sandbox executor. Uses create_subprocess_exec (no shell injection)."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass


@dataclass
class DockerConfig:
    image: str = "python:3.11-slim"
    memory: str = "512m"
    cpus: str = "1.0"
    network: str = "none"
    workspace_mount: str = "/workspace"


class DockerExecutor:
    def __init__(self, config: DockerConfig | None = None) -> None:
        self.config = config or DockerConfig()
        self._container_id: str | None = None

    async def start(self, host_dir: str) -> str:
        proc = await asyncio.create_subprocess_exec(
            "docker", "run", "-d",
            f"--memory={self.config.memory}",
            f"--cpus={self.config.cpus}",
            f"--network={self.config.network}",
            "-v", f"{host_dir}:{self.config.workspace_mount}",
            "-w", self.config.workspace_mount,
            self.config.image,
            "sleep", "infinity",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(f"docker start failed: {stderr.decode()}")
        self._container_id = stdout.decode().strip()[:12]
        return self._container_id

    async def exec(self, command: str, timeout: float = 30.0) -> tuple[int, str, str]:
        if not self._container_id:
            raise RuntimeError("container not started")
        proc = await asyncio.create_subprocess_exec(
            "docker", "exec", self._container_id, "bash", "-lc", command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except asyncio.TimeoutError:
            proc.kill()
            return 124, "", f"timeout after {timeout}s"
        return (
            proc.returncode or 0,
            (stdout or b"").decode("utf-8", errors="replace"),
            (stderr or b"").decode("utf-8", errors="replace"),
        )

    async def stop(self) -> None:
        if self._container_id:
            await asyncio.create_subprocess_exec(
                "docker", "rm", "-f", self._container_id,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            self._container_id = None
