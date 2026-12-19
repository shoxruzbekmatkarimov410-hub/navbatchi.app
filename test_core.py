"""Ishga tushirish: python test_core.py  (hech narsa o'rnatish shart emas)"""
import os, tempfile, unittest

os.environ["KNT_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
os.environ["KNT_SECRET"] = "test-secret"
import core


class Core(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = core.init_db()

    def test_first_run_creates_random_passwords(self):
        self.assertEqual(set(self.pw), {"owner", "reception"})
        self.assertNotEqual(self.pw["owner"], self.pw["reception"])
        self.assertEqual(core.init_db(), {})  # ikkinchi marta yangi parol yaratmaydi

    def test_password_and_token(self):
        h = core.hash_pw("sir123")
        self.assertTrue(core.check_pw("sir123", h))
        self.assertFalse(core.check_pw("xato", h))
        tok = core.make_token({"username": "a", "role": "owner", "doctor_id": None})
        self.assertEqual(core.read_token(tok)["r"], "owner")
        self.assertIsNone(core.read_token(tok[:-2] + "00"))  # soxtalashtirilgan
        self.assertIsNone(core.read_token(core.make_token({"username": "a", "role": "owner", "doctor_id": None}, ttl=-5)))

    def test_queue_flow_priority_and_status(self):
        with core.db() as c:
            n1, k1 = core.create_ticket(c, "Ali", 1)
            n2, k2 = core.create_ticket(c, "Vali", 1)
            n3, k3 = core.create_ticket(c, "Keksa", 1, priority=1)
            self.assertEqual(core.public_ticket(c, k3)["ahead"], 0)  # ustuvor oldinda
            self.assertEqual(core.public_ticket(c, k2)["ahead"], 2)
            self.assertEqual(core.advance(c, 1), n3)  # birinchi ustuvor chaqiriladi
            self.assertEqual(c.execute("SELECT status FROM doctors WHERE id=1").fetchone()[0], "busy")
            self.assertEqual(core.public_ticket(c, k1)["ahead"], 1)  # ichkarida kishi bor
            self.assertEqual(core.advance(c, 1), n1)
            self.assertEqual(core.public_ticket(c, k3)["status"], "done")
            self.assertEqual(core.miss_next(c, 1), n2)  # kelmadi
            self.assertIsNone(core.advance(c, 1))
            self.assertEqual(c.execute("SELECT status FROM doctors WHERE id=1").fetchone()[0], "free")

    def test_break_status_kept_and_unknown_doctor(self):
        with core.db() as c:
            c.execute("UPDATE doctors SET status='break' WHERE id=5")
            core.advance(c, 5)
            self.assertEqual(c.execute("SELECT status FROM doctors WHERE id=5").fetchone()[0], "break")
            with self.assertRaises(ValueError):
                core.create_ticket(c, "X", 999)
            self.assertIsNone(core.public_ticket(c, "yoq-kod"))

    def test_sql_injection_is_inert_and_stats(self):
        with core.db() as c:
            _, code = core.create_ticket(c, "'); DROP TABLE tickets;--", 2)
            self.assertIsNotNone(core.public_ticket(c, code))
            s = core.stats(c)
            self.assertIn("served_total", s)
            self.assertEqual(len(s["per_doctor"]), 5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
