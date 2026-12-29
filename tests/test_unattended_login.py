"""No network, no browser: server.tool_login is replaced."""
import os
import sqlite3
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import unattended_login as ul  # noqa: E402
import server  # noqa: E402

ID, PHONE, OTP = "000000018", "0500000000", "482913"


class UnattendedLogin(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.block = Path(self.tmp.name) / "blocked"

    def run_main(self, result="", env=None, messages=None, argv=()):
        seen = {}

        async def fake(phone, id_number):
            seen.update(phone=phone, id=id_number, env=dict(os.environ))
            if isinstance(result, Exception):
                raise result
            return result

        env = {"MEITAV_ID_NUMBER": ID, "MEITAV_PHONE": PHONE} if env is None else env
        out = StringIO()
        with mock.patch.dict(os.environ, env, clear=True), \
             mock.patch.object(ul, "BLOCK_FILE", self.block), \
             mock.patch.object(ul, "messages_error", return_value=messages), \
             mock.patch.object(server, "tool_login", fake), redirect_stdout(out):
            code = ul.main(list(argv))
        return code, out.getvalue(), seen

    def test_success_passes_values_and_hides_them(self):
        code, out, seen = self.run_main(f"✅ Login successful.\nOTP used: {OTP}")
        self.assertEqual((code, seen["id"], seen["phone"]), (0, ID, PHONE))
        self.assertNotIn(OTP, out)
        self.assertNotIn("MEITAV_ID_NUMBER", seen["env"])
        self.assertFalse(self.block.exists())

    def test_failure_is_redacted_and_blocks_next_run(self):
        code, out, _ = self.run_main(f"❌ failed {ID} {PHONE} {OTP}")
        self.assertEqual(code, 1)
        for secret in (ID, PHONE, OTP):
            self.assertNotIn(secret, out)
        code, _, seen = self.run_main("✅")
        self.assertEqual((code, seen), (4, {}))

    def test_crash_blocks(self):
        code, out, _ = self.run_main(RuntimeError(f"fill {ID}"))
        self.assertEqual(code, 1)
        self.assertNotIn(ID, out)
        self.assertTrue(self.block.exists())

    def test_preflight_failures_submit_nothing_and_do_not_block(self):
        good = {"MEITAV_ID_NUMBER": ID, "MEITAV_PHONE": PHONE}
        cases = [dict(messages="no access"), dict(env={}),
                 dict(env={**good, "MEITAV_ID_NUMBER": "123"}),
                 dict(env={**good, "CLAUDECODE": "1"})]
        for case in cases:
            with self.subTest(case=list(case)):
                code, _, seen = self.run_main("✅", **case)
                self.assertEqual((code, seen), (3, {}))
                self.assertFalse(self.block.exists())

    def test_messages_error(self):
        db = Path(self.tmp.name) / "chat.db"
        self.assertIsNotNone(ul.messages_error(db))
        conn = sqlite3.connect(db)
        conn.execute("CREATE TABLE message (x)")
        conn.commit()
        conn.close()
        self.assertIsNone(ul.messages_error(db))


if __name__ == "__main__":
    unittest.main()
