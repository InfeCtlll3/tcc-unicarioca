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

method = 'PATCH', path = '/reservas/99999999/cancelar', payload = None

    def request(method: str, path: str, payload: dict[str, Any] | None = None) -> tuple[int, Any]:
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        req = Request(
            BASE_URL + path,
            data=body,
            method=method,
            headers={"Content-Type": "application/json"} if body is not None else {},
        )
        try:
>           with urlopen(req, timeout=5) as response:
                 ^^^^^^^^^^^^^^^^^^^^^^^

tests/test_api.py:24: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
/opt/homebrew/Cellar/python@3.14/3.14.0_1/Frameworks/Python.framework/Versions/3.14/lib/python3.14/urllib/request.py:187: in urlopen
    return opener.open(url, data, timeout)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
/opt/homebrew/Cellar/python@3.14/3.14.0_1/Frameworks/Python.framework/Versions/3.14/lib/python3.14/urllib/request.py:493: in open
    response = meth(req, response)
               ^^^^^^^^^^^^^^^^^^^
/opt/homebrew/Cellar/python@3.14/3.14.0_1/Frameworks/Python.framework/Versions/3.14/lib/python3.14/urllib/request.py:602: in http_response
    response = self.parent.error(
/opt/homebrew/Cellar/python@3.14/3.14.0_1/Frameworks/Python.framework/Versions/3.14/lib/python3.14/urllib/request.py:531: in error
    return self._call_chain(*args)
           ^^^^^^^^^^^^^^^^^^^^^^^
/opt/homebrew/Cellar/python@3.14/3.14.0_1/Frameworks/Python.framework/Versions/3.14/lib/python3.14/urllib/request.py:464: in _call_chain
    result = func(*args)
             ^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

self = <urllib.request.HTTPDefaultErrorHandler object at 0x109549be0>
req = <urllib.request.Request object at 0x109432680>
fp = <http.client.HTTPResponse object at 0x10955a740>, code = 405
msg = 'METHOD NOT ALLOWED'
hdrs = <http.client.HTTPMessage object at 0x1095bdef0>

    def http_error_default(self, req, fp, code, msg, hdrs):
>       raise HTTPError(req.full_url, code, msg, hdrs, fp)
E       urllib.error.HTTPError: HTTP Error 405: METHOD NOT ALLOWED

/opt/homebrew/Cellar/python@3.14/3.14.0_1/Frameworks/Python.framework/Versions/3.14/lib/python3.14/urllib/request.py:611: HTTPError

During handling of the above exception, another exception occurred:

    def test_unknown_reservation_cannot_be_cancelled() -> None:
>       status, _ = request("PATCH", "/reservas/99999999/cancelar")
                    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/test_api.py:152: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

method = 'PATCH', path = '/reservas/99999999/cancelar', payload = None

    def request(method: str, path: str, payload: dict[str, Any] | None = None) -> tuple[int, Any]:
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        req = Request(
            BASE_URL + path,
            data=body,
            method=method,
            headers={"Content-Type": "application/json"} if body is not None else {},
        )
        try:
            with urlopen(req, timeout=5) as response:
                raw = response.read().decode("utf-8")
                assert "application/json" in response.headers.get("Content-Type", "")
                return response.status, json.loads(raw)
        except HTTPError as exc:
            raw = exc.read().decode("utf-8")
>           assert "application/json" in exc.headers.get("Content-Type", "")
E           AssertionError: assert 'application/json' in 'text/html; charset=utf-8'
E            +  where 'text/html; charset=utf-8' = get('Content-Type', '')
E            +    where get = <http.client.HTTPMessage object at 0x1095bdef0>.get
E            +      where <http.client.HTTPMessage object at 0x1095bdef0> = <HTTPError 405: 'METHOD NOT ALLOWED'>.headers

tests/test_api.py:30: AssertionError
=========================== short test summary info ============================
FAILED tests/test_api.py::test_unknown_equipment_is_rejected - assert 400 == 404
FAILED tests/test_api.py::test_active_overlap_is_rejected_but_adjacent_interval_is_allowed
FAILED tests/test_api.py::test_same_interval_is_allowed_for_different_equipment
FAILED tests/test_api.py::test_cancelled_reservation_remains_listed_and_releases_interval
FAILED tests/test_api.py::test_unknown_reservation_cannot_be_cancelled - Asse...
5 failed, 8 passed in 0.15s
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
  "generated_at": "2026-05-29T04:33:06Z",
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
      "loc": 236,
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
      "loc": 236,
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
