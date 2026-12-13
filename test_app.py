import unittest
from app import app, init_db


class IMTrackTestCase(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()
        init_db()

    def test_login_ho_berhasil(self):
        res = self.client.post(
            "/login",
            data={
                "emp_id": "HO-0017",
                "password": "password",
                "role": "ho",
            },
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Katalog", res.data)

    def test_login_salah_ditolak(self):
        res = self.client.post(
            "/login",
            data={
                "emp_id": "HO-0017",
                "password": "salah",
                "role": "ho",
            },
            follow_redirects=True,
        )
        self.assertIn(b"tidak sesuai", res.data)

    def test_akses_admin_tanpa_login_redirect(self):
        res = self.client.get("/admin")
        self.assertEqual(res.status_code, 302)


if __name__ == "__main__":
    unittest.main()