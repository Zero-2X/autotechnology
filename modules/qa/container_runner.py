"""Digest-pinned, fail-closed Docker runner for local technical experiments."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tempfile
from threading import Thread
from time import monotonic
from typing import Mapping, Sequence
from uuid import uuid4


_IMAGE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/:@-]*@sha256:([a-fA-F0-9]{64})$")
_HASH = re.compile(r"^[a-fA-F0-9]{64}$")
_COMMANDS = frozenset({"python", "pytest", "ruff", "mypy"})
_SHELL = re.compile(r"(?:&&|\|\||[;|><`&]|\$\(|\r|\n)")
_OUTPUT_LIMIT = 256 * 1024


@dataclass(frozen=True)
class ContainerRunResult:
    status: str
    image_digest: str
    network: str = "none"
    secret_mounts: tuple[str, ...] = ()
    exit_code: int | None = None
    stdout: bytes = b""
    stderr: bytes = b""
    stdout_truncated: bool = False
    stderr_truncated: bool = False
    blocked_reason: str | None = None


class DockerCLIIsolatedRunner:
    """Run each structured command in a disposable networkless container.

    The image must already exist locally and be selected by a digest-pinned
    server setting. This backend shares the Docker host kernel; use it only on
    an explicitly dedicated runner host. There is no subprocess fallback.
    """

    def __init__(self, image_ref: str, *, executable: str = "docker") -> None:
        normalized = image_ref.strip() if isinstance(image_ref, str) else ""
        match = _IMAGE.fullmatch(normalized) if normalized and normalized.count("@") == 1 else None
        if not match:
            raise ValueError("experiment image must be pinned with @sha256:<digest>")
        self.image_ref = normalized
        self.image_digest = match.group(1).lower()
        self.executable = executable

    @classmethod
    def from_environment(cls) -> "DockerCLIIsolatedRunner | None":
        image_ref = os.environ.get("AKAGENT_EXPERIMENT_IMAGE_REF", "").strip()
        profile = os.environ.get("AKAGENT_EXPERIMENT_RUNNER_PROFILE", "").strip().casefold()
        executable = os.environ.get("AKAGENT_DOCKER_EXECUTABLE", "docker").strip() or "docker"
        if not image_ref or profile != "dedicated-docker":
            return None
        try:
            return cls(image_ref, executable=executable)
        except ValueError:
            return None

    @property
    def configured(self) -> bool:
        return bool(shutil.which(self.executable) or Path(self.executable).is_file())

    def _image_available(self) -> bool:
        if not self.configured:
            return False
        try:
            checked = subprocess.run(
                [self.executable, "image", "inspect", self.image_ref], shell=False,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=5, check=False,
                env={key: value for key, value in os.environ.items() if key.upper() in {"PATH", "PATHEXT", "SYSTEMROOT", "WINDIR"}},
            )
            return checked.returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False

    @staticmethod
    def _capture(pipe, output: bytearray, truncated: list[bool]) -> None:
        while True:
            chunk = pipe.read(64 * 1024)
            if not chunk:
                return
            available = max(0, _OUTPUT_LIMIT - len(output))
            if available:
                output.extend(chunk[:available])
            if len(chunk) > available:
                truncated[0] = True

    def _invoke(self, argv: Sequence[str], *, timeout_ms: int, container_name: str) -> tuple[int, bytes, bytes, bool, bool, bool]:
        process = subprocess.Popen(
            list(argv), shell=False, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            env={key: value for key, value in os.environ.items() if key.upper() in {"PATH", "PATHEXT", "SYSTEMROOT", "WINDIR"}},
        )
        stdout, stderr = bytearray(), bytearray()
        out_truncated, err_truncated = [False], [False]
        out_thread = Thread(target=self._capture, args=(process.stdout, stdout, out_truncated), daemon=True)
        err_thread = Thread(target=self._capture, args=(process.stderr, stderr, err_truncated), daemon=True)
        out_thread.start(); err_thread.start()
        timed_out = False
        try:
            process.wait(timeout=timeout_ms / 1000)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                subprocess.run(
                    [self.executable, "kill", container_name], shell=False,
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    timeout=3, check=False,
                    env={key: value for key, value in os.environ.items() if key.upper() in {"PATH", "PATHEXT", "SYSTEMROOT", "WINDIR"}},
                )
            except (OSError, subprocess.SubprocessError):
                pass
            process.kill()
            process.wait(timeout=5)
        out_thread.join(timeout=5); err_thread.join(timeout=5)
        return process.returncode, bytes(stdout), bytes(stderr), timed_out, out_truncated[0], err_truncated[0]

    def execute(
        self, *, workspace_files: Mapping[str, bytes], commands: Sequence[Sequence[str]],
        image_digest: str, cpu_ms: int, memory_mb: int, timeout_ms: int,
    ) -> ContainerRunResult:
        digest = str(image_digest).lower() if isinstance(image_digest, str) else ""
        if not _HASH.fullmatch(digest) or digest != self.image_digest:
            return ContainerRunResult("blocked", self.image_digest, blocked_reason="RUNNER_IMAGE_MISMATCH")
        if not self.configured:
            return ContainerRunResult("blocked", self.image_digest, blocked_reason="ISOLATED_RUNNER_UNAVAILABLE")
        if not self._image_available():
            return ContainerRunResult("blocked", self.image_digest, blocked_reason="ISOLATED_IMAGE_UNAVAILABLE")
        if type(cpu_ms) is not int or type(memory_mb) is not int or type(timeout_ms) is not int:
            return ContainerRunResult("blocked", self.image_digest, blocked_reason="INVALID_RESOURCE_LIMITS")
        if min(cpu_ms, memory_mb, timeout_ms) <= 0 or cpu_ms > 600_000 or memory_mb > 2_048 or timeout_ms > 120_000:
            return ContainerRunResult("blocked", self.image_digest, blocked_reason="RESOURCE_LIMIT_EXCEEDED")
        if not isinstance(workspace_files, Mapping) or not workspace_files or not commands:
            return ContainerRunResult("blocked", self.image_digest, blocked_reason="INVALID_WORKSPACE")
        if cpu_ms / timeout_ms < 0.01:
            return ContainerRunResult("blocked", self.image_digest, blocked_reason="CPU_BUDGET_TOO_SMALL")
        for command in commands:
            if not isinstance(command, (list, tuple)) or not command or any(not isinstance(arg, str) or not arg for arg in command):
                return ContainerRunResult("blocked", self.image_digest, blocked_reason="STRUCTURED_ARGV_REQUIRED")
            if ("\x00" in " ".join(command) or _SHELL.search(" ".join(command))
                    or str(command[0]).casefold() not in _COMMANDS):
                return ContainerRunResult("blocked", self.image_digest, blocked_reason="COMMAND_NOT_ALLOWLISTED")

        stdout = bytearray(); stderr = bytearray(); status = "passed"; exit_code = 0; blocked_reason = None
        stdout_truncated = stderr_truncated = False
        deadline = monotonic() + timeout_ms / 1000
        with tempfile.TemporaryDirectory(prefix="akagent-experiment-") as temp_dir:
            root = Path(temp_dir)
            for relative_path, content in workspace_files.items():
                normalized = str(relative_path).replace("\\", "/")
                pure = PurePosixPath(normalized)
                if (pure.is_absolute() or any(part in {"", ".", ".."} for part in pure.parts)
                        or re.match(r"^[A-Za-z]:", normalized) or not isinstance(content, bytes)):
                    return ContainerRunResult("blocked", self.image_digest, blocked_reason="WORKSPACE_PATH_BLOCKED")
                target = root.joinpath(*pure.parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
                try:
                    target.chmod(0o666)
                except OSError:
                    pass
            for directory, _, _ in os.walk(root):
                try:
                    Path(directory).chmod(0o777)
                except OSError:
                    pass
            mount_source = str(root.resolve()).replace("\\", "/")
            if "," in mount_source:
                return ContainerRunResult("blocked", self.image_digest, blocked_reason="WORKSPACE_PATH_UNSUPPORTED")
            # CPU quota is coupled to the wall-clock limit, so the requested
            # aggregate CPU budget also bounds the maximum permitted CPU rate.
            cpu_quota = max(1_000, min(500_000, int(cpu_ms / timeout_ms * 100_000)))
            for command in commands:
                remaining_ms = int((deadline - monotonic()) * 1000)
                if remaining_ms <= 0:
                    status = "timed_out"; exit_code = -1
                    break
                container_name = f"akagent-exp-{uuid4().hex}"
                argv = [
                    self.executable, "run", "--rm", "--pull=never", "--network=none", "--read-only",
                    "--cap-drop=ALL", "--security-opt=no-new-privileges", "--pids-limit=64",
                    f"--memory={memory_mb}m", f"--memory-swap={memory_mb}m", "--cpu-period=100000",
                    f"--cpu-quota={cpu_quota}", "--user=65534:65534", "--workdir=/workspace",
                    "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=64m", "--mount",
                    f"type=bind,source={mount_source},target=/workspace", "--name", container_name,
                    self.image_ref, *command,
                ]
                try:
                    code, out, err, timed_out, out_cut, err_cut = self._invoke(
                        argv, timeout_ms=remaining_ms, container_name=container_name,
                    )
                except FileNotFoundError:
                    return ContainerRunResult("blocked", self.image_digest, blocked_reason="ISOLATED_RUNNER_UNAVAILABLE")
                except (OSError, subprocess.SubprocessError):
                    return ContainerRunResult("blocked", self.image_digest, blocked_reason="ISOLATED_RUNNER_FAILED")
                stdout_available = max(0, _OUTPUT_LIMIT - len(stdout))
                stderr_available = max(0, _OUTPUT_LIMIT - len(stderr))
                stdout.extend(out[:stdout_available]); stderr.extend(err[:stderr_available])
                stdout_truncated = stdout_truncated or out_cut or len(out) > stdout_available
                stderr_truncated = stderr_truncated or err_cut or len(err) > stderr_available
                if timed_out:
                    status = "timed_out"; exit_code = -1
                    break
                if code == 125:
                    status = "blocked"; exit_code = None; blocked_reason = "CONTAINER_START_FAILED"
                    break
                exit_code = code
                if code != 0:
                    status = "failed"
                    break
        return ContainerRunResult(
            status, self.image_digest, exit_code=exit_code, stdout=bytes(stdout), stderr=bytes(stderr),
            stdout_truncated=stdout_truncated, stderr_truncated=stderr_truncated, blocked_reason=blocked_reason,
        )


__all__ = ["ContainerRunResult", "DockerCLIIsolatedRunner"]
