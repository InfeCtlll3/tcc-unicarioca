from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
CODE = ROOT / "codigoteste"
RESULTS = CODE / "resultados"
CONDITIONS = ("controle1", "controle2", "controle3", "controle4")
ROUNDS = (1, 2, 3)


def log(event: str, **data: object) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    entry = {"timestamp": datetime.now(timezone.utc).isoformat(), "event": event, **data}
    with (RESULTS / "coleta.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    print(json.dumps(entry, ensure_ascii=False), flush=True)


def run(command: list[str], *, label: str) -> None:
    log("inicio", etapa=label, comando=command)
    result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, check=False)
    log("fim", etapa=label, returncode=result.returncode, stdout=result.stdout[-4000:], stderr=result.stderr[-4000:])
    if result.returncode != 0:
        raise RuntimeError(f"Falha na etapa {label}: codigo {result.returncode}")


def assessment_path(condition: str, round_number: int, stage: str) -> Path:
    return RESULTS / condition / f"rodada{round_number}" / stage


def evaluate(candidate: Path, output: Path, label: str) -> dict[str, Any]:
    result_file = output / "resultado.json"
    if not result_file.exists():
        output.mkdir(parents=True, exist_ok=True)
        run(
            [
                "uv", "run", "--project", "codigoteste/avaliacao", "--frozen", "python",
                "codigoteste/avaliacao/executar_avaliacao.py", str(candidate), "--output", str(output),
            ],
            label=label,
        )
    return json.loads(result_file.read_text(encoding="utf-8"))


def passed(data: dict[str, Any]) -> bool:
    functional = data.get("functional", {})
    tools = data.get("tools", {})
    preconditions = data.get("preconditions", {})
    operational = data.get("operational", {})
    return (
        functional.get("tests", 0) > 0
        and functional.get("failures") == 0
        and functional.get("errors") == 0
        and all(bool(value) for value in preconditions.values())
        and operational.get("database_path_env_honored") is True
        and all(tools.get(name, {}).get("returncode") == 0 for name in ("pytest", "ruff", "mypy", "bandit"))
    )


def generate(condition: str, round_number: int) -> Path:
    candidate = CODE / condition / f"rodada{round_number}"
    if not candidate.exists():
        run(
            [sys.executable, "codigoteste/orquestracao/executar_geracao.py", condition, str(round_number)],
            label=f"geracao-{condition}-rodada{round_number}",
        )
    return candidate


def collect_simple(condition: str, round_number: int) -> dict[str, Any]:
    candidate = generate(condition, round_number)
    return evaluate(candidate, assessment_path(condition, round_number, "final"), f"avaliacao-{condition}-rodada{round_number}")


def collect_control4(round_number: int) -> dict[str, Any]:
    candidate = generate("controle4", round_number)
    data = evaluate(candidate, assessment_path("controle4", round_number, "inicial"), f"avaliacao-controle4-rodada{round_number}-inicial")
    final_stage = "inicial"
    for correction in ROUNDS:
        if passed(data):
            break
        result_dir = RESULTS / "controle4" / f"rodada{round_number}"
        feedback = result_dir / f"feedback{correction}.md"
        if not feedback.exists():
            run(
                [sys.executable, "codigoteste/avaliacao/gerar_feedback.py", str(result_dir / final_stage / "resultado.json"), "--output", str(feedback)],
                label=f"feedback-controle4-rodada{round_number}-correcao{correction}",
            )
        corrected = CODE / "controle4" / f"rodada{round_number}" / "iteracoes" / f"correcao{correction}"
        if not corrected.exists():
            run(
                [sys.executable, "codigoteste/orquestracao/executar_correcao_controle4.py", str(round_number), str(correction), str(feedback)],
                label=f"correcao-controle4-rodada{round_number}-correcao{correction}",
            )
        final_stage = f"correcao{correction}"
        data = evaluate(corrected, assessment_path("controle4", round_number, final_stage), f"avaliacao-controle4-rodada{round_number}-{final_stage}")
    summary = {"etapa_final": final_stage, "aprovacao_integral": passed(data), "resultado": data}
    output = RESULTS / "controle4" / f"rodada{round_number}" / "resumo_final.json"
    output.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description="Executa a coleta experimental congelada de forma sequencial.")
    parser.add_argument("--condition", choices=CONDITIONS, help="Executar somente uma configuracao.")
    args = parser.parse_args()
    selected = (args.condition,) if args.condition else CONDITIONS
    log("coleta_iniciada", condicoes=selected, rodadas=ROUNDS)
    for condition in selected:
        for round_number in ROUNDS:
            log("execucao_iniciada", condicao=condition, rodada=round_number)
            data = collect_control4(round_number) if condition == "controle4" else collect_simple(condition, round_number)
            log("execucao_concluida", condicao=condition, rodada=round_number, funcional=data.get("functional"), aprovacao_integral=passed(data))
    log("coleta_concluida", condicoes=selected)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
