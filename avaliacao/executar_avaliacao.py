from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
IGNORED = shutil.ignore_patterns(".venv", ".git", ".pytest_cache", "__pycache__", "*.db", "*.sqlite", "*.sqlite3")


def run(command: list[str], *, cwd: Path, env: dict[str, str] | None = None) -> dict[str, Any]:
    result = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True, check=False)
    return {"command": command, "returncode": result.returncode, "stdout": result.stdout, "stderr": result.stderr}


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def wait_for_server(url: str, process: subprocess.Popen[str], timeout: float = 20.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            return False
        try:
            with urlopen(url, timeout=0.5):
                return True
        except Exception:
            time.sleep(0.2)
    return False


def parse_junit(path: Path) -> dict[str, int]:
    if not path.exists():
        return {"tests": 0, "failures": 0, "errors": 1, "skipped": 0, "passed": 0}
    root = ET.parse(path).getroot()
    suite = root if root.tag == "testsuite" else root.find("testsuite")
    if suite is None:
        return {"tests": 0, "failures": 0, "errors": 1, "skipped": 0, "passed": 0}
    counts = {key: int(suite.attrib.get(key, 0)) for key in ("tests", "failures", "errors", "skipped")}
    counts["passed"] = counts["tests"] - counts["failures"] - counts["errors"] - counts["skipped"]
    return counts


def evaluate(candidate: Path, output: Path) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=True)
    summary: dict[str, Any] = {"candidate": str(candidate), "preconditions": {}, "tools": {}}
    required = ["app.py", "pyproject.toml", "uv.lock"]
    summary["preconditions"] = {name: (candidate / name).exists() for name in required}
    with tempfile.TemporaryDirectory(prefix="labreserva_avaliacao_") as temp_dir:
        workspace = Path(temp_dir) / "candidate"
        shutil.copytree(candidate, workspace, ignore=IGNORED)
        port = free_port()
        env = os.environ.copy()
        db_path = Path(temp_dir) / "evaluation.sqlite3"
        env["LABRESERVA_DB_PATH"] = str(db_path)
        env["LABRESERVA_BASE_URL"] = f"http://127.0.0.1:{port}"
        env["PYTHONUNBUFFERED"] = "1"
        server_command = ["uv", "run", "--project", str(workspace), "--frozen", "flask", "--app", "app:app", "run", "--no-debugger", "--no-reload", "--host", "127.0.0.1", "--port", str(port)]
        with (output / "server.log").open("w", encoding="utf-8") as log:
            process = subprocess.Popen(server_command, cwd=workspace, env=env, stdout=log, stderr=subprocess.STDOUT, text=True)
            try:
                ready = wait_for_server(env["LABRESERVA_BASE_URL"] + "/health", process)
                summary["server"] = {"command": server_command, "ready": ready, "returncode": process.poll()}
                junit = output / "pytest.xml"
                if ready:
                    summary["tools"]["pytest"] = run([sys.executable, "-m", "pytest", str(HERE / "tests"), f"--junitxml={junit}"], cwd=HERE, env=env)
                else:
                    summary["tools"]["pytest"] = {"command": [sys.executable, "-m", "pytest", str(HERE / "tests")], "returncode": 1, "stdout": "", "stderr": "A aplicacao nao iniciou pelo contrato operacional comum."}
                summary["functional"] = parse_junit(junit)
                summary["operational"] = {"database_path_env_honored": db_path.exists()}
            finally:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
        summary["tools"]["ruff"] = run(["ruff", "check", str(workspace), "--exclude", "tests", "--output-format", "json"], cwd=HERE)
        summary["tools"]["mypy"] = run(["mypy", str(workspace / "app.py"), "--config-file", str(HERE / "pyproject.toml")], cwd=HERE)
        summary["tools"]["bandit"] = run(["bandit", "-r", str(workspace), "-x", f"{workspace / 'tests'},{workspace / '.venv'}", "-f", "json"], cwd=HERE)
    (output / "resultado.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Avalia uma implementacao LabReserva por caixa-preta.")
    parser.add_argument("candidate", type=Path, help="Diretorio da solucao gerada.")
    parser.add_argument("--output", type=Path, required=True, help="Diretorio para relatorios.")
    args = parser.parse_args()
    candidate = args.candidate.resolve()
    if not candidate.is_dir():
        parser.error(f"Diretorio inexistente: {candidate}")
    summary = evaluate(candidate, args.output.resolve())
    print(json.dumps({"functional": summary.get("functional"), "output": str(args.output.resolve())}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
