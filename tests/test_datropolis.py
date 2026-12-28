"""Run with:  python -m unittest discover tests"""
import ctypes
import http.client
import json
import os
import re
import sys
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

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

    def test_grouped_files_keep_their_names(self):
        scan = scanner.Scan(str(self.root))
        scan.run()
        rest = next(f for f in scan.tree.dirs + [scan.tree] if f.name == "sub").files[-1]
        self.assertEqual(sorted(x[1] for x in rest["f"]), list(range(20)))
        live = next(d for d in scan.tree.node(2)["c"] if d["n"] == "sub")["c"][-1]
        self.assertEqual((live["k"], "f" in live), (20, False))

    def test_changes_since_the_last_scan(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for name, size in {"same/a.txt": 5, "grown/b.txt": 5, "gone/c.mp4": 70, "gone.txt": 9}.items():
                (root / name).parent.mkdir(exist_ok=True)
                (root / name).write_bytes(b"x" * size)

            def scan(old=None):
                s = scanner.Scan(d)
                s.run()
                return json.loads(s.dump(old))
            old = scan()
            self.assertNotIn("diff", old)
            (root / "grown/b.txt").write_bytes(b"x" * 25)
            (root / "new").mkdir()
            (root / "new/d.txt").write_bytes(b"x" * 7)
            (root / "gone/c.mp4").unlink()
            (root / "gone").rmdir()
            (root / "gone.txt").unlink()
            new = scan(old)
            self.assertEqual(new["diff"], {"since": old["time"], "gone": [[["gone"], 70, ""], [["gone.txt"], 9, "doc"]],
                                           "count": 2, "bytes": 79})
            self.assertEqual({c["n"]: (c.get("g"), c.get("w")) for c in new["tree"]["c"]},
                             {"same": (None, None), "grown": (20, None), "new": (None, 1)})
            self.assertEqual(new["tree"]["g"], 27 - 79)
            self.assertNotIn("diff", scan(old | {"tree": {"n": "elsewhere", "c": []}}))
            old["tree"]["c"] = [{"n": "", "s": 1, "t": "doc", "rest": 1, "k": 1}]  # an older scan without all names
            self.assertNotIn("w", next(c for c in scan(old)["tree"]["c"] if c["n"] == "same")["c"][0])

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

    def test_city_settings(self):
        good = {"colors": {"video": "#12ab9f", "other": "#000000"}, "people": 0, "ruler": False, "fog": False,
                "blimp": False, "hum": True, "daily": True, "vehicle": "capsule", "buildings": 120, "mode": "analysis", "signs": "none"}
        self.assertEqual(self.post("/settings", good)[0], 200)
        self.assertEqual({k: app.read_json("settings.json", {})[k] for k in good}, good)
        self.assertIn(b'"colors": {"video": "#12ab9f", "other": "#000000"}, "people": 0, "ruler": false', self.call("GET", "/")[1])
        for bad in ({"people": 51}, {"people": -1}, {"people": True}, {"people": "5"}, {"ruler": "no"}, {"buildings": 9999},
                    {"vehicle": "bus"}, {"mode": "dull"}, {"signs": "some"}, {"colors": []},
                    {"colors": {"video": "red"}}, {"colors": {"video": "#12ab9f;"}}, {"colors": {"gone": "#12ab9f"}}):
            self.assertEqual(self.post("/settings", bad)[0], 400, bad)
        self.assertEqual(self.post("/settings", {"colors": {}})[0], 200)

    def test_manual(self):
        status, page = self.call("GET", "/manual.html")[:2]
        self.assertEqual(status, 200)
        files = set(re.findall(r'(?:src="|url\()([^")]+)', page.decode()))
        self.assertGreater(len(files), 4)
        for name in files:
            self.assertEqual(self.call("GET", "/" + name)[0], 200, name)

    def test_vitals(self):
        self.post("/vitals")
        time.sleep(1)
        status, v = self.post("/vitals")
        self.assertEqual(status, 200)
        if os.name == "nt":
            self.assertTrue(0 <= v["cpu"] <= 100 and 0 < v["ram"]["used"] < v["ram"]["total"])
            self.assertTrue(v["net"]["in"] >= 0 and v["net"]["out"] >= 0)
            self.assertIn("python", " ".join(p["n"].lower() for p in v["people"]))
            self.assertTrue(all(p["ram"] >= 0 and 0 <= p["cpu"] <= 100 for p in v["people"]))
        else:
            self.assertEqual(v, {"cpu": None, "ram": None, "net": None, "people": None, "new": []})

    def test_traffic(self):
        table = (ctypes.c_ubyte * (8 + 2 * 1352))()
        at = ctypes.addressof(table)
        ctypes.c_uint32.from_address(at).value = 2
        for i, hardware in enumerate((1, 0)):  # the second one is a filter and must not count
            row = at + 8 + i * 1352
            table[8 + i * 1352 + 1152] = hardware
            for n, value in ((0, 7 + i), (1208, 5000), (1280, 900)):
                ctypes.c_uint64.from_address(row + n).value = value
        self.assertEqual(app.network(at), {7: [5000, 900]})
        app.net.update(at=0.0, seen={}, rate=None)
        app.traffic({7: [5000, 900]}, 10.0)
        self.assertIsNone(app.net["rate"])
        app.traffic({7: [9000, 1000], 8: [10**9, 10**9]}, 12.0)
        self.assertEqual(app.net["rate"], {"in": 2000, "out": 50})
        app.net.update(at=0.0, seen={}, rate=None)

    def test_people(self):
        rows = [("Registry", 4, 9, 0), ("Edge.exe", 10, 300, 10**7), ("edge.exe", 11, 200, 0), ("note.exe", 12, 100, 5)]
        table, texts = (ctypes.c_ubyte * (len(rows) * 256))(), []
        at = ctypes.addressof(table)
        for i, (name, pid, ram, used) in enumerate(rows):
            texts.append(ctypes.create_string_buffer(name.encode("utf-16-le")))
            row = at + i * 256
            ctypes.c_uint32.from_address(row).value = 256 if i < len(rows) - 1 else 0
            ctypes.c_uint16.from_address(row + 56).value = 2 * len(name)
            for n, value in ((8, ram), (32, 1), (40, used), (64, ctypes.addressof(texts[-1])), (80, pid)):
                ctypes.c_uint64.from_address(row + n).value = value
        seen = app.processes(at)
        self.assertEqual(seen, {(10, 1): ["Edge", 300, 10**7], (11, 1): ["edge", 200, 0], (12, 1): ["note", 100, 5]})
        app.folk.update(at=0.0, seen={}, list=None)
        app.population(seen, 10.0)
        self.assertEqual(app.folk["list"][0], {"n": "Edge", "ram": 500, "cpu": None})
        later = {k: [n, r, t + 10**7 * (os.cpu_count() or 1)] for k, (n, r, t) in seen.items() if k[0] != 12}
        app.population(later | {(13, 2): ["new", 1, 10**12]}, 14.0)  # a fresh process counts from the next look on
        self.assertEqual([(p["n"], p["cpu"]) for p in app.folk["list"]], [("Edge", 50.0), ("new", 0.0)])
        app.folk.update(at=0.0, seen={}, list=None)

    def test_program(self):
        old = app.program_files
        file = self.root / "a.pdf"
        app.folk.update(seen={(1, 116444736000000000 + 50_000): ["Edge", 1, 0], (2, 116444736000000000 + 90_000): ["edge", 1, 0]})
        try:
            app.program_files = lambda name: [str(file), "other"]
            self.calls.clear()
            self.assertEqual(self.post("/program", {"name": "EDGE"}),
                             (200, {"path": str(file), "more": 1, "size": 100, "show": True, "since": 5}))
            self.assertEqual(self.post("/program", {"name": "edge", "reveal": True}), (200, "revealed"))
            app.program_files = lambda name: []  # Windows keeps it to itself
            self.assertEqual(self.post("/program", {"name": "edge"})[1],
                             {"path": None, "more": 0, "size": None, "show": False, "since": 5})
            self.assertEqual(self.post("/program", {"name": "edge", "reveal": True}), (400, "gone"))
            self.assertEqual(self.post("/program", {"name": "gone", "reveal": True}), (400, "ended"))
            self.assertEqual(self.post("/program", {"name": 5})[0], 400)
            self.assertEqual(self.calls, ["explorer"])
        finally:
            app.program_files = old
            app.folk.update(at=0.0, seen={}, list=None)

    @unittest.skipUnless(os.name == "nt", "needs Windows")
    def test_program_on_windows(self):
        app.read_programs()
        p = app.program(Path(sys._base_executable).stem)
        self.assertTrue(p["path"].lower().endswith(".exe") and p["size"] > 0 and p["since"] < time.time() * 1000 + 2000)

    def test_changes(self):
        def record(action, name, last=False):
            text = name.encode("utf-16-le")
            size = (12 + len(text) + 3) // 4 * 4
            return b"".join(n.to_bytes(4, "little") for n in (0 if last else size, action, len(text))) + text.ljust(size - 12, b"\0")
        data = record(1, "sub\\ä.txt") + record(2, "gone.txt") + record(3, "b.txt") + record(3, "sub\\ä.txt", True)
        found = app.changes(data)
        self.assertEqual([n for n in found if found[n]["there"]], ["sub\\ä.txt", "b.txt"])
        self.assertEqual([n for n in found if found[n]["new"]], ["sub\\ä.txt"])
        self.assertEqual(app.changes(b""), {})  # too much happened at once
        # A download: temporary name, second name, final name
        data = b"".join([record(1, "a.tmp"), record(4, "a.tmp"), record(5, "a.part"), record(4, "a.part"), record(5, "a.zip", True)])
        self.assertEqual(app.changes(data)["a.zip"], {"there": True, "new": True, "old": "a.tmp"})
        self.assertFalse(app.changes(data)["a.part"]["there"])
        self.assertFalse(app.changes(record(4, "x.txt") + record(5, "y.txt", True))["y.txt"]["new"])  # only renamed

    def test_arrivals(self):
        part, file, now = self.root / "a.part", self.root / "a.zip", time.time()
        old = app.users
        app.folk.update(seen={(1, 5): ["MsMpEng", 1, 0], (2, 5): ["Edge", 1, 0]})
        try:
            app.users = lambda path: [(1, 5), (2, 5)]
            app.note_users(str(self.root / "a.pdf"), now)  # changed, but not new
            self.assertEqual(app.arrivals(), [])
            part.write_bytes(b"12")
            app.note_users(str(part), now, True)
            [first] = app.arrivals()
            self.assertEqual((first["path"], first["by"], first["size"]), (str(part), "Edge", 2))
            app.users = lambda path: []
            part.rename(file)
            app.note_users(str(file), now + 300, False, str(part))
            [last] = app.arrivals()
            self.assertEqual((last["path"], last["by"], last["id"], last["type"]), (str(file), "Edge", first["id"], "archive"))
            app.note_users(str(file), now + 600)  # much later by someone unknown
            self.assertEqual(app.arrivals()[0]["by"], "")
        finally:
            app.users = old
            app.work["new"].clear()
            app.work["files"].clear()
            app.folk.update(at=0.0, seen={}, list=None)
            for f in (part, file):
                f.unlink(missing_ok=True)

    def test_who_had_a_file_open(self):
        old, file = app.users, self.root / "a.pdf"
        app.folk.update(seen={(1, 5): ["Word", 1, 0], (2, 5): ["other", 1, 0]})
        try:
            app.users = lambda path: [(1, 5), (2, 6), (3, 5)]  # the second is a new program with an old number
            for path in (self.root / "sub", self.root / "gone.txt", app.DATA / "settings.json"):
                app.note_users(str(path), time.time())
            self.assertEqual(app.work["files"], {})
            app.note_users(str(file), time.time())
            people = [{"n": "Word"}, {"n": "other"}]
            self.assertEqual([p.get("file") for p in app.with_files(people)], [str(file), None])
            app.work["files"]["word"][1] -= 61
            self.assertEqual(app.with_files(people), people)
        finally:
            app.users = old
            app.work["files"].clear()
            app.folk.update(at=0.0, seen={}, list=None)

    @unittest.skipUnless(os.name == "nt", "needs Windows")
    def test_files_on_windows(self):
        file, name = self.root / "sub" / "deep" / "ö.log", Path(sys._base_executable).stem.lower()
        child = self.old[1]([sys._base_executable, "-c", "import os, sys, time\nwith open(sys.argv[1], 'a') as f:\n"
                             " while True: f.write('x'); f.flush(); os.fsync(f.fileno()); time.sleep(0.2)", str(file)])
        try:
            for _ in range(40):
                time.sleep(0.5)
                found = [p for p in self.post("/vitals", {"files": True})[1]["people"] if p.get("file") == str(file)]
                if found:
                    break
            self.assertEqual([p["n"].lower() for p in found], [name])
            self.assertEqual([e for e in app.arrivals() if e["path"] == str(file)], [])  # was there before
            # Like a download: written under another name, then renamed
            part, whole = file.with_name("new.part"), file.with_name("new.zip")
            load = self.old[1]([sys._base_executable, "-c", "import os, sys, time\ntime.sleep(2.5)\nwith open(sys.argv[1], 'wb') as f:\n"
                                " f.write(b'x' * 5000); f.flush(); time.sleep(2)\nos.rename(*sys.argv[1:])", str(part), str(whole)])
            for _ in range(24):
                time.sleep(0.5)
                came = [e for e in self.post("/vitals", {"files": True})[1]["new"] if e["path"] == str(whole)]
                if came:
                    break
            load.wait()
            self.assertEqual([(e["by"].lower(), e["size"], e["type"]) for e in came], [(name, 5000, "archive")])
            whole.unlink()
            for _ in range(10):
                time.sleep(0.5)
                if app.work["new"][str(whole)]["gone"]:
                    break
            self.assertTrue(app.work["new"][str(whole)]["gone"])
        finally:
            child.kill()
            child.wait()
            app.work["until"] = 0.0
            app.work["thread"].join(10)
            app.work["files"].clear()
            app.work["new"].clear()
        self.assertFalse(app.work["thread"].is_alive())  # the folder is let go

    def test_same_content(self):
        big, d = os.urandom(300_000), self.root / "twins"
        d.mkdir()
        other = big[:100_000] + b"?" + big[100_001:]  # the samples do not notice this
        for name, data in (("a", big), ("b", big), ("c", other), ("d", os.urandom(300_000)), ("e", big + b"x")):
            (d / name).write_bytes(data)
        os.link(d / "a", d / "same file")
        wanted = [str(d / n) for n in ("a", "same file", "b", "c", "d", "e", "gone")]
        for bad in (None, [1], [[0, []]], [["1", []]]):
            self.assertEqual(self.post("/twins", {"groups": bad})[0], 400)
        self.assertEqual(self.post("/twins", {"groups": [[1, [str(self.outside)]]]}), (400, "outside"))
        self.assertEqual(self.post("/twins", {"groups": [[300_000, wanted]]}), (200, "ok"))
        while (s := self.post("/twins/status")[1])["running"]:
            time.sleep(0.02)
        self.assertEqual(s["groups"], [[300_000, [str(d / "a"), str(d / "b")]]])
        self.assertEqual((s["read"], s["total"], s["skipped"], s["cloud"]), (900_000, 900_000, 1, 0))

    def test_same_content_leaves_the_cloud_alone(self):
        d = self.root / "cloud twins"
        d.mkdir()
        names = [str(d / n) for n in ("a", "b")]
        for n in names:
            Path(n).write_bytes(b"x" * 5000)
        cloud = mock.Mock(st_size=5000, st_ino=0, st_dev=0, st_file_attributes=0x400000)
        with mock.patch.object(app.os, "stat", return_value=cloud), mock.patch("builtins.open") as opened:
            app.twins.update(stop=False, skipped=0, cloud=0)
            self.assertEqual(app.split(names, 5000, False), [])
        opened.assert_not_called()
        self.assertEqual((app.twins["skipped"], app.twins["cloud"]), (2, 2))

    def test_folder_tree(self):
        status, drives = self.post("/folders")
        self.assertEqual(status, 200)
        self.assertTrue(drives and all(os.path.isabs(p) for _, p in drives))
        status, subs = self.post("/folders", {"path": str(self.root)})
        self.assertEqual((status, sorted(subs)), (200, [[n, str(self.root / n)] for n in ("empty", "sub")]))
        self.assertEqual(self.post("/folders", {"path": str(self.root / "empty")}), (200, []))
        self.assertEqual(self.post("/folders", {"path": str(self.root / "nope")}), (400, "denied"))
        self.assertEqual(self.post("/folders", {"path": 5})[0], 400)
        self.assertEqual(self.post("/folders", X_Key="wrong")[0], 403)

    def test_scan_errors(self):
        self.assertEqual(self.post("/scan", {"path": str(self.root / "nope")}), (400, "nofolder"))
        self.assertEqual(app.read_json("settings.json", {})["root"], str(self.root))


if __name__ == "__main__":
    unittest.main()
