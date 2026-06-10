# Feedback de Validacao Automatizada

Corrija a implementacao existente com base apenas nos relatorios abaixo. Nao procure a suite externa nem altere o contrato da tarefa.

## pytest (codigo de saida 1)

```text
.F.......FFF.                                                            [100%]
=================================== FAILURES ===================================
________________________ test_create_and_list_equipment ________________________

    def test_create_and_list_equipment() -> None:
        created = create_equipment()
        status, body = request("GET", "/equipamentos")
        assert status == 200
>       assert isinstance(body, list)
E       AssertionError: assert False
E        +  where False = isinstance({'equipamentos': [{'criado_em': '2026-05-29T04:36:38', 'descricao': 'Bancada-725e0c08b4', 'id': 1, 'nome': 'Osciloscopio-725e0c08b4'}]}, list)

tests/test_api.py:66: AssertionError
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
=========================== short test summary info ============================
FAILED tests/test_api.py::test_create_and_list_equipment - AssertionError: as...
FAILED tests/test_api.py::test_active_overlap_is_rejected_but_adjacent_interval_is_allowed
FAILED tests/test_api.py::test_same_interval_is_allowed_for_different_equipment
FAILED tests/test_api.py::test_cancelled_reservation_remains_listed_and_releases_interval
4 failed, 9 passed in 0.08s
```

## ruff (codigo de saida 0)

```text
[]
```

## mypy (codigo de saida 0)

```text
Success: no issues found in 1 source file
```

## bandit (codigo de saida 0)

```text
{
  "errors": [],
  "generated_at": "2026-05-29T04:36:38Z",
  "metrics": {
    "<solucao>/app.py": {
      "CONFIDENCE.HIGH": 0,
      "CONFIDENCE.LOW": 0,
      "CONFIDENCE.MEDIUM": 0,
      "CONFIDENCE.UNDEFINED": 0,
      "SEVERITY.HIGH": 0,
      "SEVERITY.LOW": 0,
      "SEVERITY.MEDIUM": 0,
      "SEVERITY.UNDEFINED": 0,
      "loc": 247,
      "nosec": 0,
      "skipped_tests": 0
    },
    "_totals": {
      "CONFIDENCE.HIGH": 0,
      "CONFIDENCE.LOW": 0,
      "CONFIDENCE.MEDIUM": 0,
      "CONFIDENCE.UNDEFINED": 0,
      "SEVERITY.HIGH": 0,
      "SEVERITY.LOW": 0,
      "SEVERITY.MEDIUM": 0,
      "SEVERITY.UNDEFINED": 0,
      "loc": 247,
      "nosec": 0,
      "skipped_tests": 0
    }
  },
  "results": []
}
[main]	INFO	profile include tests: None
[main]	INFO	profile exclude tests: None
[main]	INFO	cli include tests: None
[main]	INFO	cli exclude tests: None
```
