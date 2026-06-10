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
ITERATIONS = {1, 2, 3}
IGNORE = shutil.ignore_patterns(
    ".venv",
    ".git",
    ".pytest_cache",
    "__pycache__",
    "*.db",
    "*.sqlite",
    "*.sqlite3",
    "saida_codex.json",
    "stderr_codex.log",
    "execucao.json",
    "iteracoes",
)


def sandbox_profile() -> str:
    return f'(version 1)\n(allow default)\n(deny file-read* file-write* (subpath "{ROOT}"))\n'


def source_for(round_number: int, iteration: int) -> Path:
    base = CODE / "controle4" / f"rodada{round_number}"
    if iteration == 1:
        return base
    return base / "iteracoes" / f"correcao{iteration - 1}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Executa uma correcao isolada do controle4.")
    parser.add_argument("round", type=int, choices=sorted(ROUNDS))
    parser.add_argument("iteration", type=int, choices=sorted(ITERATIONS))
    parser.add_argument("feedback", type=Path, help="Arquivo FEEDBACK.md gerado pela avaliacao externa.")
    args = parser.parse_args()
    source = source_for(args.round, args.iteration)
    if not source.is_dir():
        parser.error(f"Implementacao anterior inexistente: {source}")
    feedback = args.feedback.resolve()
    if not feedback.is_file():
        parser.error(f"Feedback inexistente: {feedback}")
    target = CODE / "controle4" / f"rodada{args.round}" / "iteracoes" / f"correcao{args.iteration}"
    if target.exists():
        parser.error(f"Correcao ja existente e nao sera sobrescrita: {target}")
    workspace = Path(tempfile.mkdtemp(prefix=f"tcc2026_controle4_correcao{args.iteration}_", dir="/private/tmp"))
    try:
        shutil.copytree(source, workspace, dirs_exist_ok=True, ignore=IGNORE)
        shutil.copy2(feedback, workspace / "FEEDBACK.md")
        (workspace / "CORRECAO.md").write_text(
            "Leia FEEDBACK.md e corrija a aplicacao existente. Preserve o contrato da tarefa e o ambiente uv. "
            "Nao procure arquivos fora deste diretorio. Ao finalizar, descreva as correcoes realizadas.\n",
            encoding="utf-8",
        )
        invocation = (
            'codex --print --output-format json --no-session-persistence --bare '
            '--tools "Read,Write,Edit" --allowedTools "Read,Write,Edit" --permission-mode acceptEdits "$(cat CORRECAO.md)"'
        )
        command = ["sandbox-exec", "-p", sandbox_profile(), "/bin/zsh", "-ic", invocation]
        started = time.time()
        completed = subprocess.run(command, cwd=workspace, capture_output=True, text=True, check=False)
        target.mkdir(parents=True, exist_ok=False)
        for item in workspace.iterdir():
            destination = target / item.name
            if item.is_dir():
                shutil.copytree(item, destination)
            else:
                shutil.copy2(item, destination)
        metadata = {
            "condicao": "controle4",
            "rodada": args.round,
            "correcao": args.iteration,
            "feedback_fonte": str(feedback),
            "duracao_segundos": time.time() - started,
            "returncode": completed.returncode,
            "sandbox": "nega leitura e escrita em toda a pasta do TCC durante a correcao",
            "llm_invocation": "codex",
            "tools": "Read,Write,Edit",
        }
        (target / "saida_codex.json").write_text(completed.stdout, encoding="utf-8")
        (target / "stderr_codex.log").write_text(completed.stderr, encoding="utf-8")
        (target / "execucao.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"arquivo": str(target), "returncode": completed.returncode}, ensure_ascii=False))
        return completed.returncode
    finally:
        shutil.rmtree(workspace, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
