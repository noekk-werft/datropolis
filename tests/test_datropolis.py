"""Run with:  python -m unittest discover tests"""
import http.client
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

TMP = tempfile.TemporaryDirectory()
os.environ["DATROPOLIS_DATA"] = str(Path(TMP.name) / "data")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import datropolis as app  # noqa: E402
import scanner  # noqa: E402


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(TMP.name) / cls.__name__ / "röot & more"
        (cls.root / "sub" / "deep").mkdir(parents=True)
        (cls.root / "empty").mkdir()
        (cls.root / "a.pdf").write_bytes(b"x" * 100)
        (cls.root / "run.BAT").write_text("x")
        (cls.root / "sub" / "deep" / "b.mp4").write_bytes(b"x" * 50)
        for i in range(scanner.SINGLE + 20):
            (cls.root / "sub" / f"n{i}.txt").write_bytes(b"x" * i)
        cls.outside = cls.root.parent / "outside.txt"
        cls.outside.write_text("x")


class Scan(Base):
    def test_totals_match_the_disk(self):
        scan = scanner.Scan(str(self.root))
        self.assertTrue(scan.run())
        tree, stats = scan.tree.node(), scan.stats
        files = [p for p in self.root.rglob("*") if p.is_file()]
        self.assertEqual(stats["files"], len(files))
        self.assertEqual(stats["bytes"], sum(p.stat().st_size for p in files))
        self.assertEqual(stats["folders"], 3)

        def total(n):
            return sum(map(total, n["c"])) if "c" in n else n["s"]
        self.assertEqual(total(tree), stats["bytes"])
        self.assertEqual((scan.tree.size, scan.tree.count), (stats["bytes"], stats["files"]))
        self.assertEqual(sum(scan.tree.types.values()), stats["bytes"])

    def test_small_files_are_grouped(self):
        scan = scanner.Scan(str(self.root))
        scan.run()
        tree = scan.tree.node()
        sub = next(c for c in tree["c"] if c["n"] == "sub")
        self.assertEqual([c["k"] for c in sub["c"] if c.get("rest")], [20])

    def test_links_are_not_followed(self):
        link = self.root / "loop"
        try:
            link.symlink_to(self.root, target_is_directory=True)
        except OSError:
            self.skipTest("no right to create links")
        try:
            scan = scanner.Scan(str(self.root))
            scan.run()
            self.assertEqual(scan.stats["links"], 1)
        finally:
            link.unlink()

    def test_cancel(self):
        scan = scanner.Scan(str(self.root))
        scan.cancelled = True
        self.assertFalse(scan.run())

    def test_unreadable_root(self):
        scan = scanner.Scan(str(self.root / "missing"))
        scan.run()
        self.assertTrue(scan.tree.denied)

    def test_look_into_a_scan(self):
        scan = scanner.Scan(str(self.root))
        scan.run()
        app.job["scan"] = scan
        try:
            d = app.look(["sub", "deep", "gone"])
            self.assertEqual(([u["n"] for u in d["up"]], d["node"]["n"], d["node"]["s"]), ([str(self.root), "sub"], "deep", 50))
            self.assertEqual(d["up"][0]["s"], scan.stats["bytes"])
        finally:
            app.job["scan"] = None


class Server(Base):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.calls = []
        cls.old = getattr(os, "startfile", None), app.subprocess.Popen
        os.startfile = lambda p: cls.calls.append("start")
        app.subprocess.Popen = lambda c, **k: cls.calls.append("explorer")
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        app.start_scan(str(cls.root))
        while app.job["running"]:
            time.sleep(0.02)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        app.subprocess.Popen = cls.old[1]

    def call(self, method, way, body=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.server.server_port)
        c.request(method, way, None if body is None else json.dumps(body), {k.replace("_", "-"): v for k, v in headers.items()})
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, data

    def post(self, way, body=None, **headers):
        status, data = self.call("POST", way, body or {}, **{"X_Key": app.KEY, **headers})
        return status, json.loads(data)

    def test_open(self):
        self.calls.clear()
        self.assertEqual(self.post("/open", {"path": str(self.root / "a.pdf")}), (200, "opened"))
        self.assertEqual(self.post("/open", {"path": str(self.root / "a.pdf"), "reveal": True}), (200, "revealed"))
        self.assertEqual(self.post("/open", {"path": str(self.root / "run.BAT")}), (200, "program"))
        self.assertEqual(self.calls, ["start", "explorer", "explorer"])

    def test_open_refuses_everything_else(self):
        self.calls.clear()
        for path in (str(self.outside), str(self.root / ".." / "outside.txt"), str(self.root) + "x", "", None, 5):
            self.assertEqual(self.post("/open", {"path": path}), (400, "outside"), path)
        self.assertEqual(self.post("/open", {"path": str(self.root / "no.txt")}), (400, "gone"))
        self.assertEqual(self.calls, [])

    def test_other_sites_get_nothing(self):
        self.assertEqual(self.call("GET", "/data/scan.js", Sec_Fetch_Site="cross-site")[0], 404)
        self.assertEqual(self.call("GET", "/", Host="evil.example")[0], 403)
        self.assertEqual(self.post("/open", {"path": str(self.root)}, Origin="http://evil.example")[0], 403)
        self.assertEqual(self.post("/pulse", X_Key="wrong")[0], 403)
        self.assertEqual(self.call("GET", "/data/settings.json")[0], 404)
        self.assertEqual(self.call("GET", "/../scanner.py")[0], 404)

    def test_marks_and_language(self):
        mark = {"p": "ä", "s": 1, "k": 0, "a": 2, "t": "doc"}
        self.assertEqual(self.post("/marks/save", {"marks": [mark | {"extra": 1}]})[0], 200)
        self.assertEqual(self.post("/marks"), (200, [mark]))
        self.assertEqual(self.post("/marks/save", {"marks": [{"p": 1}]})[0], 400)
        self.assertEqual(self.post("/settings", {"lang": "de", "glow": False})[0], 200)
        self.assertEqual(self.post("/settings", {"root": "C:\\"})[0], 400)
        self.assertIn(b'"lang": "de", "glow": false', self.call("GET", "/")[1])
        self.assertEqual(self.post("/settings", {"lang": "<script>"})[0], 400)

    def test_scan_errors(self):
        self.assertEqual(self.post("/scan", {"path": str(self.root / "nope")}), (400, "nofolder"))
        self.assertEqual(app.read_json("settings.json", {})["root"], str(self.root))


if __name__ == "__main__":
    unittest.main()
