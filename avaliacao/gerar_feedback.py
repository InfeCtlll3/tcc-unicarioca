from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent


def sanitize(text: str) -> str:
    text = text.replace(str(HERE / "tests"), "<suite_externa>")
    return re.sub(r"/\S*labreserva_avaliacao_\S*/candidate", "<solucao>", text)


def tool_block(name: str, result: dict[str, Any]) -> str:
    output = sanitize((result.get("stdout", "") + "\n" + result.get("stderr", "")).strip())
    if not output:
        output = "Sem mensagens adicionais."
    return f"## {name} (codigo de saida {result.get('returncode')})\n\n```text\n{output}\n```"


def main() -> int:
    parser = argparse.ArgumentParser(description="Converte a avaliacao externa em feedback para controle4.")
    parser.add_argument("resultado", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    data = json.loads(args.resultado.read_text(encoding="utf-8"))
    sections = [
        "# Feedback de Validacao Automatizada",
        "Corrija a implementacao existente com base apenas nos relatorios abaixo. Nao procure a suite externa nem altere o contrato da tarefa.",
        tool_block("pytest", data["tools"]["pytest"]),
        tool_block("ruff", data["tools"]["ruff"]),
        tool_block("mypy", data["tools"]["mypy"]),
        tool_block("bandit", data["tools"]["bandit"]),
    ]
    args.output.write_text("\n\n".join(sections) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
