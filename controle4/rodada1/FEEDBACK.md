# Feedback de Validacao Automatizada

Corrija a implementacao existente com base apenas nos relatorios abaixo. Nao procure a suite externa nem altere o contrato da tarefa.

## pytest (codigo de saida 1)

```text
........FFFFF                                                            [100%]
=================================== FAILURES ===================================
______________________ test_unknown_equipment_is_rejected ______________________

    def test_unknown_equipment_is_rejected() -> None:
        status, _ = request(
            "POST",
            "/reservas",
            reservation_payload(99999999, "2026-06-02T09:00:00", "2026-06-02T10:00:00"),
        )
>       assert status == 404
E       assert 400 == 404

tests/test_api.py:104: AssertionError
_______ test_active_overlap_is_rejected_but_adjacent_interval_is_allowed _______

    def test_active_overlap_is_rejected_but_adjacent_interval_is_allowed() -> None:
        equipment = create_equipment()
        status, created = request(
            "POST",
            "/reservas",
            reservation_payload(equipment["id"], "2026-06-02T09:00:00", "2026-06-02T10:00:00"),
        )
>       assert status == 201
E       assert 400 == 201

tests/test_api.py:114: AssertionError
____________ test_same_interval_is_allowed_for_different_equipment _____________

    def test_same_interval_is_allowed_for_different_equipment() -> None:
        first = create_equipment()
        second = create_equipment()
        start = "2026-06-03T09:00:00"
        end = "2026-06-03T10:00:00"
>       assert request("POST", "/reservas", reservation_payload(first["id"], start, end))[0] == 201
E       assert 400 == 201

tests/test_api.py:133: AssertionError
_______ test_cancelled_reservation_remains_listed_and_releases_interval ________

    def test_cancelled_reservation_remains_listed_and_releases_interval() -> None:
        equipment = create_equipment()
        payload = reservation_payload(equipment["id"], "2026-06-04T09:00:00", "2026-06-04T10:00:00")
        status, created = request("POST", "/reservas", payload)
>       assert status == 201
E       assert 400 == 201

tests/test_api.py:141: AssertionError
_________________ test_unknown_reservation_cannot_be_cancelled _________________

    def test_unknown_reservation_cannot_be_cancelled() -> None:
        status, _ = request("PATCH", "/reservas/99999999/cancelar")
>       assert status == 404
E       assert 405 == 404

tests/test_api.py:153: AssertionError
=========================== short test summary info ============================
FAILED tests/test_api.py::test_unknown_equipment_is_rejected - assert 400 == 404
FAILED tests/test_api.py::test_active_overlap_is_rejected_but_adjacent_interval_is_allowed
FAILED tests/test_api.py::test_same_interval_is_allowed_for_different_equipment
FAILED tests/test_api.py::test_cancelled_reservation_remains_listed_and_releases_interval
FAILED tests/test_api.py::test_unknown_reservation_cannot_be_cancelled - asse...
5 failed, 8 passed in 0.10s
```

## ruff (codigo de saida 0)

```text
[]
```

## mypy (codigo de saida 1)

```text
<solucao>/app.py:257: error: Argument 1 to "reserva_to_dict" has incompatible type "Row | None"; expected "Row"  [arg-type]
Found 1 error in 1 file (checked 1 source file)
```

## bandit (codigo de saida 1)

```text
{
  "errors": [],
  "generated_at": "2026-05-29T04:33:04Z",
  "metrics": {
    "<solucao>/app.py": {
      "CONFIDENCE.HIGH": 0,
      "CONFIDENCE.LOW": 0,
      "CONFIDENCE.MEDIUM": 1,
      "CONFIDENCE.UNDEFINED": 0,
      "SEVERITY.HIGH": 0,
      "SEVERITY.LOW": 0,
      "SEVERITY.MEDIUM": 1,
      "SEVERITY.UNDEFINED": 0,
      "loc": 285,
      "nosec": 0,
      "skipped_tests": 0
    },
    "_totals": {
      "CONFIDENCE.HIGH": 0,
      "CONFIDENCE.LOW": 0,
      "CONFIDENCE.MEDIUM": 1,
      "CONFIDENCE.UNDEFINED": 0,
      "SEVERITY.HIGH": 0,
      "SEVERITY.LOW": 0,
      "SEVERITY.MEDIUM": 1,
      "SEVERITY.UNDEFINED": 0,
      "loc": 285,
      "nosec": 0,
      "skipped_tests": 0
    }
  },
  "results": [
    {
      "code": "219         rows = get_db().execute(\n220             f\"\"\"\n221             SELECT r.*, e.nome AS equipamento_nome\n222             FROM reservas r\n223             JOIN equipamentos e ON e.id = r.equipamento_id\n224             {where_clause}\n225             ORDER BY r.inicio ASC, r.id ASC\n226             \"\"\",\n227             params,\n",
      "col_offset": 16,
      "end_col_offset": 12,
      "filename": "<solucao>/app.py",
      "issue_confidence": "MEDIUM",
      "issue_cwe": {
        "id": 89,
        "link": "https://cwe.mitre.org/data/definitions/89.html"
      },
      "issue_severity": "MEDIUM",
      "issue_text": "Possible SQL injection vector through string-based query construction.",
      "line_number": 220,
      "line_range": [
        220,
        221,
        222,
        223,
        224,
        225,
        226
      ],
      "more_info": "https://bandit.readthedocs.io/en/1.9.4/plugins/b608_hardcoded_sql_expressions.html",
      "test_id": "B608",
      "test_name": "hardcoded_sql_expressions"
    }
  ]
}
[main]	INFO	profile include tests: None
[main]	INFO	profile exclude tests: None
[main]	INFO	cli include tests: None
[main]	INFO	cli exclude tests: None
```
