#!/usr/bin/env python3
"""Policy and host PID association tests using a fake /proc."""
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("mango", Path(__file__).resolve().parents[1] / "scripts/eve-mango-poc.py")
mango = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mango)


class PolicyTests(unittest.TestCase):
    def test_policy_focus_and_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proc = root / "proc"
            proc.mkdir()
            a, b = root / "session-a", root / "session-b"
            a.mkdir()
            b.mkdir()
            one, two, stale = a / "77.conf", b / "77.conf", a / "99.conf"
            for p in (one, two, stale):
                p.write_text("fps_limit=5\nfps_only\n")
                os.utime(p, (1, 1))
            for host, session in ((1000, a), (2000, b)):
                p = proc / str(host)
                p.mkdir()
                (p / "comm").write_text("exefile.exe\n")
                (p / "environ").write_bytes(b"EVE_MANGO_POC_DIR=" + os.fsencode(session) + b"\0")
                (p / "status").write_text(f"NSpid:\t{host}\t77\n")
            live, complete = mango.discover(root, proc)
            self.assertTrue(complete)
            self.assertEqual(set(live), {one, two})
            self.assertIsNone(mango.selected_config(live, 77))  # ambiguous namespace PID
            self.assertEqual(mango.selected_config(live, 2000), two)
            self.assertIsNone(mango.selected_config(live, None))
            self.assertEqual(mango.client_caps(live, 2000, True, 30, 1)[1], {one: 1, two: 30})
            self.assertEqual(mango.client_caps(live, None, True, 30, 1)[1], {one: 1, two: 1})
            self.assertEqual(mango.client_caps(live, None, False, 30, 1)[1], {one: 30, two: 30})
            self.assertEqual(mango.client_caps(live, 77, True, 30, 1)[1], {one: 30, two: 30})
            mango.prune(root, live, False, now=100)
            self.assertTrue(stale.exists())
            mango.prune(root, live, complete, now=100)
            self.assertFalse(stale.exists())
            self.assertTrue(one.exists() and two.exists())
            self.assertEqual(mango.policy(root), (30, 1))
            mango.set_policy(root, 60, 12)
            self.assertEqual(mango.policy(root), (60, 12))
            inode = one.stat().st_ino
            mango.set_limit(one, 60)
            self.assertEqual(one.stat().st_ino, inode)
            self.assertEqual(one.read_text(), "fps_limit=60\nfps_only\n")
            mtime = one.stat().st_mtime_ns
            mango.set_limit(one, 60)
            self.assertEqual(one.stat().st_mtime_ns, mtime)
            with self.assertRaises(ValueError):
                mango.set_policy(root, 999, 5)


if __name__ == "__main__":
    unittest.main()
