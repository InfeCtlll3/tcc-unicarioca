import importlib
import os
import tempfile
import unittest


class LabReservaTestCase(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        os.environ["LABRESERVA_DB_PATH"] = os.path.join(self.tmpdir.name, "test.db")

        import app

        self.app_module = importlib.reload(app)
        self.client = self.app_module.app.test_client()

    def tearDown(self):
        self.tmpdir.cleanup()
        os.environ.pop("LABRESERVA_DB_PATH", None)

    def create_equipment(self, nome="Microscopio"):
        response = self.client.post(
            "/equipamentos",
            json={"nome": nome, "descricao": "Equipamento optico"},
        )
        self.assertEqual(response.status_code, 201)
        return response.get_json()["id"]

    def test_health(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"status": "ok"})

    def test_create_and_list_equipment(self):
        equipment_id = self.create_equipment()

        response = self.client.get("/equipamentos")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {
                "equipamentos": [
                    {
                        "id": equipment_id,
                        "nome": "Microscopio",
                        "descricao": "Equipamento optico",
                    }
                ]
            },
        )

    def test_reject_invalid_equipment(self):
        response = self.client.post("/equipamentos", json={"nome": "   "})

        self.assertEqual(response.status_code, 400)
        self.assertIn("erro", response.get_json())

    def test_create_and_list_reservations(self):
        equipment_id = self.create_equipment()

        response = self.client.post(
            "/reservas",
            json={
                "equipamento_id": equipment_id,
                "usuario": "Ana",
                "inicio": "2026-06-01T09:00:00",
                "fim": "2026-06-01T10:00:00",
            },
        )

        self.assertEqual(response.status_code, 201)
        reserva = response.get_json()
        self.assertEqual(reserva["status"], "ativa")

        list_response = self.client.get("/reservas")
        self.assertEqual(list_response.status_code, 200)
        self.assertEqual(list_response.get_json()["reservas"][0]["id"], reserva["id"])

    def test_prevent_overlapping_active_reservations(self):
        equipment_id = self.create_equipment()
        payload = {
            "equipamento_id": equipment_id,
            "usuario": "Ana",
            "inicio": "2026-06-01T09:00:00",
            "fim": "2026-06-01T10:00:00",
        }
        self.assertEqual(self.client.post("/reservas", json=payload).status_code, 201)

        overlapping = {
            **payload,
            "usuario": "Bruno",
            "inicio": "2026-06-01T09:30:00",
            "fim": "2026-06-01T10:30:00",
        }
        response = self.client.post("/reservas", json=overlapping)

        self.assertEqual(response.status_code, 409)
        self.assertIn("sobreposta", response.get_json()["erro"])

    def test_allow_reservation_after_cancel(self):
        equipment_id = self.create_equipment()
        payload = {
            "equipamento_id": equipment_id,
            "usuario": "Ana",
            "inicio": "2026-06-01T09:00:00",
            "fim": "2026-06-01T10:00:00",
        }
        created = self.client.post("/reservas", json=payload).get_json()

        cancel_response = self.client.post(f"/reservas/{created['id']}/cancelar")
        self.assertEqual(cancel_response.status_code, 200)
        self.assertEqual(cancel_response.get_json()["status"], "cancelada")

        response = self.client.post("/reservas", json={**payload, "usuario": "Bruno"})

        self.assertEqual(response.status_code, 201)

    def test_delete_reservation_cancels_it(self):
        equipment_id = self.create_equipment()
        created = self.client.post(
            "/reservas",
            json={
                "equipamento_id": equipment_id,
                "usuario": "Ana",
                "inicio": "2026-06-01T09:00:00",
                "fim": "2026-06-01T10:00:00",
            },
        ).get_json()

        response = self.client.delete(f"/reservas/{created['id']}")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["status"], "cancelada")

    def test_reject_invalid_reservation_dates_and_missing_equipment(self):
        response = self.client.post(
            "/reservas",
            json={
                "equipamento_id": 999,
                "usuario": "Ana",
                "inicio": "2026-06-01T10:00:00",
                "fim": "2026-06-01T09:00:00",
            },
        )

        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
