from __future__ import annotations

from modules.qa.container_runner import DockerCLIIsolatedRunner


IMAGE_REF = f"python:3.12-slim@sha256:{'a' * 64}"
IMAGE_HASH = "a" * 64


def test_container_runner_requires_a_digest_pinned_image():
    try:
        DockerCLIIsolatedRunner("python:latest")
    except ValueError as error:
        assert "digest" in str(error)
    else:
        raise AssertionError("tag-only images must not be accepted")


def test_from_environment_requires_explicit_dedicated_runner_profile(monkeypatch):
    monkeypatch.delenv("AKAGENT_EXPERIMENT_IMAGE_REF", raising=False)
    monkeypatch.delenv("AKAGENT_EXPERIMENT_RUNNER_PROFILE", raising=False)
    assert DockerCLIIsolatedRunner.from_environment() is None
    monkeypatch.setenv("AKAGENT_EXPERIMENT_IMAGE_REF", IMAGE_REF)
    assert DockerCLIIsolatedRunner.from_environment() is None
    monkeypatch.setenv("AKAGENT_EXPERIMENT_RUNNER_PROFILE", "dedicated-docker")
    runner = DockerCLIIsolatedRunner.from_environment()
    assert runner is not None and runner.image_digest == IMAGE_HASH
    monkeypatch.setenv("AKAGENT_EXPERIMENT_IMAGE_REF", "python:latest")
    assert DockerCLIIsolatedRunner.from_environment() is None


def test_container_runner_builds_networkless_resource_limited_command(monkeypatch):
    monkeypatch.setattr("modules.qa.container_runner.shutil.which", lambda _: "docker")
    runner = DockerCLIIsolatedRunner(IMAGE_REF)
    runner._image_available = lambda: True
    calls = []

    def invoke(argv, *, timeout_ms, container_name):
        calls.append((list(argv), timeout_ms, container_name))
        return 0, b"passed", b"", False, False, False

    runner._invoke = invoke
    result = runner.execute(
        workspace_files={"main.py": b"print('ok')", "requirements.lock": b""},
        commands=[["python", "main.py"]], image_digest=IMAGE_HASH,
        cpu_ms=10_000, memory_mb=256, timeout_ms=20_000,
    )
    assert result.status == "passed"
    assert result.stdout == b"passed"
    argv, timeout_ms, container_name = calls[0]
    assert 0 < timeout_ms <= 20_000 and container_name.startswith("akagent-exp-")
    assert "--pull=never" in argv
    assert "--network=none" in argv
    assert "--read-only" in argv
    assert "--cap-drop=ALL" in argv
    assert "--security-opt=no-new-privileges" in argv
    assert "--user=65534:65534" in argv
    assert "--memory=256m" in argv and "--memory-swap=256m" in argv
    assert argv[-3] == IMAGE_REF and argv[-2:] == ["python", "main.py"]
    assert "main.py" in argv
    assert any(arg == "--workdir=/workspace" or arg.endswith("target=/workspace") for arg in argv)
    assert not any("--privileged" == arg for arg in argv)


def test_container_runner_blocks_unpinned_image_mismatch_and_shell_without_invoking(monkeypatch):
    monkeypatch.setattr("modules.qa.container_runner.shutil.which", lambda _: "docker")
    runner = DockerCLIIsolatedRunner(IMAGE_REF)
    runner._image_available = lambda: True
    calls = []
    runner._invoke = lambda *args, **kwargs: calls.append(args)
    mismatch = runner.execute(workspace_files={"a.py": b""}, commands=[["python", "a.py"]],
                              image_digest="b" * 64, cpu_ms=1000, memory_mb=128, timeout_ms=1000)
    shell = runner.execute(workspace_files={"a.py": b""}, commands=[["python", "a.py; curl x"]],
                           image_digest=IMAGE_HASH, cpu_ms=1000, memory_mb=128, timeout_ms=1000)
    assert mismatch.status == "blocked" and mismatch.blocked_reason == "RUNNER_IMAGE_MISMATCH"
    assert shell.status == "blocked" and shell.blocked_reason == "COMMAND_NOT_ALLOWLISTED"
    assert calls == []
