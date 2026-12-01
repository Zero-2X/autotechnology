"""Run account-free acceptance in a fresh, loopback-only portable PostgreSQL.

Requires existing PostgreSQL binaries (initdb/pg_ctl) and the optional driver.
Never installs a service, reads DATABASE_URL, or connects to operational state.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary-dir", type=Path, required=True)
    parser.add_argument("--driver-dir", type=Path, help="Optional project-local pip --target directory")
    args = parser.parse_args()
    binary_dir = args.binary_dir.resolve()
    suffix = ".exe" if os.name == "nt" else ""
    initdb, pg_ctl = (binary_dir / (name + suffix) for name in ("initdb", "pg_ctl"))
    if not all(path.is_file() for path in (initdb, pg_ctl)):
        parser.error("binary directory must contain initdb and pg_ctl")
    env = os.environ.copy()
    # Explicit, project-owned paths; preserve the caller's Python configuration.
    python_paths = [str(ROOT)]
    if args.driver_dir:
        python_paths.insert(0, str(args.driver_dir.resolve()))
    if env.get("PYTHONPATH"):
        python_paths.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(python_paths)
    output = ROOT / ".local/quality-pilot"
    output.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="g01-acceptance-", dir=output))
    password_file, config_file = work / "init-password", work / "connection.json"
    password = secrets.token_urlsafe(32)
    password_file.write_text(password, encoding="utf-8")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

    def control(command):
        with (work / "control.log").open("ab") as log:
            # Do not PIPE a daemon's inherited handles on Windows: that keeps
            # communicate() waiting even after pg_ctl itself has exited.
            subprocess.run(command, stdout=log, stderr=log, check=True, timeout=60,
                cwd=ROOT, creationflags=flags)

    initialized = False
    result = 1
    try:
        control([str(initdb), "-D", str(work / "data"), "-U", "g01_test",
            f"--pwfile={password_file}", "-A", "scram-sha-256", "--encoding=UTF8", "--locale=C"])
        initialized = True
        password_file.unlink()
        config_file.write_text(json.dumps(dict(host="127.0.0.1",port=port,dbname="postgres",
            user="g01_test",password=password)),encoding="utf-8")
        control([str(pg_ctl), "-D", str(work / "data"), "-l", str(work / "server.log"),
            "-o", f"-h 127.0.0.1 -p {port} -c max_connections=40", "-w", "start"])
        version = subprocess.check_output([str(binary_dir / ("postgres"+suffix)),"--version"],text=True).strip()
        print(f"Isolated acceptance: {version}; output={work}",flush=True)
        with (work / "pytest.log").open("w",encoding="utf-8") as log:
            process = subprocess.run([sys.executable,"-m","pytest","tests/postgres",
                "--postgres-config",str(config_file),"-q","--tb=short",f"--junitxml={work / 'results.xml'}"],
                cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=flags)
        result = process.returncode
        print((work / "pytest.log").read_text(encoding="utf-8"),flush=True)
        counts = {key:0 for key in ("tests","failures","errors","skipped")}
        if (work / "results.xml").is_file():
            for suite in ET.parse(work / "results.xml").getroot().iter("testsuite"):
                for key in counts:
                    counts[key] += int(suite.get(key,0))
        if not counts["tests"] or any(counts[key] for key in ("failures","errors","skipped")):
            result = result or 1
        (work / "summary.json").write_text(json.dumps(dict(postgres=version,exit_code=result,
            loopback_only=True,platform_actions=False,counts=counts),indent=2),encoding="utf-8")
    finally:
        try:
            if initialized and (work / "data/postmaster.pid").exists():
                control([str(pg_ctl),"-D",str(work / "data"),"-m","fast","-w","stop"])
        finally:
            password_file.unlink(missing_ok=True)
            config_file.unlink(missing_ok=True)
    return result


if __name__ == "__main__":
    raise SystemExit(main())
