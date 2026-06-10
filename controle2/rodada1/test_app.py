import importlib
import os
import tempfile
import unittest


class LabReservaApiTest(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        os.environ["LABRESERVA_DB_PATH"] = os.path.join(self.tmpdir.name, "test.sqlite")

        app_module = importlib.import_module("app")
        importlib.reload(app_module)
        self.client = app_module.app.test_client()

    def tearDown(self):
        self.tmpdir.cleanup()
        os.environ.pop("LABRESERVA_DB_PATH", None)

    def create_equipment(self, nome="Microscopio"):
        response = self.client.post(
            "/equipamentos",
            json={"nome": nome, "descricao": "Bancada 2"},
        )
        self.assertEqual(response.status_code, 201)
        return response.get_json()["id"]

    def create_reservation(
        self,
        equipamento_id,
        inicio="2026-06-01T09:00:00",
        fim="2026-06-01T10:00:00",
        responsavel="Ana",
    ):
        return self.client.post(
            "/reservas",
            json={
                "equipamento_id": equipamento_id,
                "responsavel": responsavel,
                "inicio": inicio,
                "fim": fim,
            },
        )

    def test_health(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"status": "ok"})

    def test_create_and_list_equipment(self):
        equipment_id = self.create_equipment("Centrifuga")

        response = self.client.get("/equipamentos")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            [{"id": equipment_id, "nome": "Centrifuga", "descricao": "Bancada 2"}],
        )

    def test_equipment_requires_name(self):
        response = self.client.post("/equipamentos", json={"descricao": "sem nome"})

        self.assertEqual(response.status_code, 400)
        self.assertIn("erro", response.get_json())

    def test_create_list_conflict_cancel_and_rebook_reservation(self):
        equipment_id = self.create_equipment()

        created = self.create_reservation(equipment_id)
        self.assertEqual(created.status_code, 201)
        reservation = created.get_json()
        self.assertEqual(reservation["status"], "ativa")

        conflict = self.create_reservation(
            equipment_id,
            inicio="2026-06-01T09:30:00",
            fim="2026-06-01T10:30:00",
            responsavel="Bruno",
        )
        self.assertEqual(conflict.status_code, 409)

        listed = self.client.get("/reservas")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.get_json()), 1)

        canceled = self.client.delete(f"/reservas/{reservation['id']}")
        self.assertEqual(canceled.status_code, 200)
        self.assertEqual(canceled.get_json()["status"], "cancelada")

        rebooked = self.create_reservation(
            equipment_id,
            inicio="2026-06-01T09:30:00",
            fim="2026-06-01T10:30:00",
            responsavel="Bruno",
        )
        self.assertEqual(rebooked.status_code, 201)

    def test_reservation_validates_dates_and_equipment(self):
        equipment_id = self.create_equipment()

        invalid_dates = self.create_reservation(
            equipment_id,
            inicio="2026-06-01T10:00:00",
            fim="2026-06-01T09:00:00",
        )
        self.assertEqual(invalid_dates.status_code, 400)

        missing_equipment = self.create_reservation(999)
        self.assertEqual(missing_equipment.status_code, 404)


if __name__ == "__main__":
    unittest.main()
