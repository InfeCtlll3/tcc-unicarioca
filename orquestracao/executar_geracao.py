from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CODE = ROOT / "codigoteste"
ROUNDS = {1, 2, 3}
CONDITIONS = {"controle1", "controle2", "controle3", "controle4"}


def sandbox_profile() -> str:
    return f'(version 1)\n(allow default)\n(deny file-read* file-write* (subpath "{ROOT}"))\n'


def prepare_workspace(condition: str) -> Path:
    workspace = Path(tempfile.mkdtemp(prefix=f"tcc2026_{condition}_", dir="/private/tmp"))
    shutil.copy2(CODE / "prompt_comum.md", workspace / "PROMPT.md")
    shutil.copy2(CODE / "ambiente_base" / "pyproject.toml", workspace / "pyproject.toml")
    shutil.copy2(CODE / "ambiente_base" / "uv.lock", workspace / "uv.lock")
    if condition == "controle2":
        shutil.copy2(CODE / "artefatos" / "controle2" / "AGENTS.md", workspace / "AGENTS.md")
    if condition == "controle3":
        shutil.copy2(CODE / "artefatos" / "controle3" / "spec.md", workspace / "spec.md")
    return workspace


def command_for(condition: str) -> list[str]:
    tools = "Read,Write,Edit,Bash" if condition == "controle2" else "Read,Write,Edit"
    context = "--bare --add-dir ." if condition == "controle2" else "--bare"
    invocation = (
        f'codex --print --output-format json --no-session-persistence {context} '
        f'--tools "{tools}" --allowedTools "{tools}" --permission-mode acceptEdits "$(cat PROMPT.md)"'
    )
    return ["sandbox-exec", "-p", sandbox_profile(), "/bin/zsh", "-ic", invocation]


def archive_workspace(workspace: Path, target: Path, metadata: dict[str, object], output: str, error: str) -> None:
    target.mkdir(parents=True, exist_ok=False)
    for source in workspace.iterdir():
        destination = target / source.name
        if source.is_dir():
            shutil.copytree(source, destination)
        else:
            shutil.copy2(source, destination)
    (target / "saida_codex.json").write_text(output, encoding="utf-8")
    (target / "stderr_codex.log").write_text(error, encoding="utf-8")
    (target / "execucao.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Executa uma geracao experimental isolada.")
    parser.add_argument("condition", choices=sorted(CONDITIONS))
    parser.add_argument("round", type=int, choices=sorted(ROUNDS))
    args = parser.parse_args()
    target = CODE / args.condition / f"rodada{args.round}"
    if target.exists():
        parser.error(f"A rodada ja existe e nao sera sobrescrita: {target}")
    workspace = prepare_workspace(args.condition)
    command = command_for(args.condition)
    started = time.time()
    try:
        completed = subprocess.run(command, cwd=workspace, capture_output=True, text=True, check=False)
        metadata: dict[str, object] = {
            "condicao": args.condition,
            "rodada": args.round,
            "duracao_segundos": time.time() - started,
            "returncode": completed.returncode,
            "sandbox": "nega leitura e escrita em toda a pasta do TCC durante a geracao",
            "llm_invocation": "codex",
            "tools": "Read,Write,Edit,Bash" if args.condition == "controle2" else "Read,Write,Edit",
        }
        archive_workspace(workspace, target, metadata, completed.stdout, completed.stderr)
        print(json.dumps({"arquivo": str(target), "returncode": completed.returncode}, ensure_ascii=False))
        return completed.returncode
    finally:
        shutil.rmtree(workspace, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
