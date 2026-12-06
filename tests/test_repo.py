# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Repository checks that need no firmware and no helper files: syntax, JSON, Markdown links, patch configuration.
Run from the repository root:  python3 -m unittest discover -s tests -v"""
import ast, json, pathlib, re, unittest, urllib.parse
ROOT = pathlib.Path(__file__).resolve().parent.parent
SKIP = {".git", "__pycache__", "dist"}
def files(pattern):
    return [p for p in ROOT.rglob(pattern) if not (set(p.relative_to(ROOT).parts) & SKIP)]


class Syntax(unittest.TestCase):
    def test_python_files_parse(self):
        bad = []
        for p in files("*.py") + [ROOT / "ahu-stockmod"]:
            try: ast.parse(p.read_text(encoding="utf8"), str(p))
            except SyntaxError as e: bad.append(f"{p.relative_to(ROOT)}: {e}")
        self.assertEqual(bad, [])


class Imports(unittest.TestCase):
    def test_all_modules_import(self):
        import importlib, pkgutil, sys
        sys.path.insert(0, str(ROOT))
        import ahu_stockmod
        bad = []
        for m in pkgutil.walk_packages(ahu_stockmod.__path__, "ahu_stockmod."):
            try: importlib.import_module(m.name)
            except Exception as e: bad.append(f"{m.name}: {type(e).__name__}: {e}")
        self.assertEqual(bad, [])


class StatsMath(unittest.TestCase):
    def test_cpu_ram_temperature_math(self):
        import shutil, subprocess, tempfile
        if not (shutil.which("javac") and shutil.which("java")): self.skipTest("no JDK")
        src = ROOT / "mod/netspeed"
        if not (src / "StatsMath.java").is_file(): self.skipTest("mod/netspeed not in this tree")
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(["javac", "-d", d, str(src / "StatsMath.java"), str(src / "StatsMathTest.java")], check=True, capture_output=True)
            r = subprocess.run(["java", "-cp", d, "com.hct.mod.StatsMathTest"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout[-600:])


class K706Extras(unittest.TestCase):
    def test_apk_checks_for_android_10(self):
        import sys; sys.path.insert(0, str(ROOT))
        from ahu_stockmod.roco import extras
        ok = {"problem": "", "min_sdk": 24, "split": False}
        self.assertEqual(extras.problem(dict(ok)), "")
        self.assertIn("SDK 30", extras.problem(dict(ok, min_sdk=30)))
        self.assertEqual(extras.problem(dict(ok, min_sdk=29)), "")
        self.assertIn("split", extras.problem(dict(ok, split=True)))
        self.assertEqual(extras.problem(dict(ok, problem="no arm64-v8a")), "no arm64-v8a")

    def test_addon_catalogue(self):
        import sys, re; sys.path.insert(0, str(ROOT))
        from ahu_stockmod.roco import addons
        ids = [e["id"] for e in addons.load()]
        self.assertEqual(len(ids), len(set(ids)))
        for e in addons.load():
            self.assertTrue(e["source"].startswith("https://"), e["id"])
            self.assertIn(e["kind"], ("apk", "magisk-module", "other"))
            if e["kind"] == "apk": self.assertTrue(re.fullmatch(r"[0-9a-f]{64}", e["sha256"]) and e["package"], e["id"])
        d = {"package": "com.radiorubka.wdsp", "sha256": addons.load()[0]["sha256"]}
        self.assertEqual(addons.known_apk(d)[0]["id"], "wdsp"); self.assertTrue(addons.known_apk(d)[1])
        self.assertFalse(addons.known_apk(dict(d, sha256="0" * 64))[1]); self.assertEqual(addons.known_apk({"package": "x.y", "sha256": ""})[0], None)
        self.assertFalse(addons.known_apk({"package": "com.radiorubka.wdsp"})[1])          # no hash on the scanned side: never exact
        self.assertIsNone(addons.identified(dict(d, sha256="0" * 64))); self.assertEqual(addons.identified(d)["id"], "wdsp")
        self.assertIn("not verified", addons.tag(dict(d, sha256="0" * 64)))


class Config(unittest.TestCase):
    def test_json_valid(self):
        bad = []
        for p in files("*.json"):
            try: json.loads(p.read_text(encoding="utf8"))
            except ValueError as e: bad.append(f"{p.relative_to(ROOT)}: {e}")
        self.assertEqual(bad, [])

    def test_patches_structure(self):
        pat = json.loads((ROOT / "config/patches.json").read_text(encoding="utf8"))
        for k, v in pat.items():
            if not isinstance(v, dict) or "variants" not in v: continue
            self.assertIn("enabled", v, k); self.assertIn("choice", v, k)
            self.assertIn(v["choice"], v["variants"], f"{k}: default variant is not in the variant list")

    def test_generated_patches_have_arguments_and_keys(self):
        pat = json.loads((ROOT / "config/patches.json").read_text(encoding="utf8"))
        l3 = pat["launcher3qs"]
        self.assertEqual(set(l3["variants"]), set(l3["variant_args"]))
        self.assertIn(l3["generate"]["sign"], ("testkey", "platform")); self.assertIn(pat["settings_dev_tile"]["generate"]["sign"], ("testkey", "platform"))

    def test_new_v12_patches_off_by_default(self):
        pat = json.loads((ROOT / "config/patches.json").read_text(encoding="utf8"))
        for k in ("split_screen_overlay", "systemui_overlay", "recents_spacing_overlay", "navbar_overlay", "statusbar_extras"):
            self.assertIs(pat[k]["enabled"], False, k)

    def test_removed_switches_stay_removed(self):
        pat = json.loads((ROOT / "config/patches.json").read_text(encoding="utf8"))
        self.assertNotIn("volume_overlay", pat); self.assertNotIn("audio_volume", pat)


class Docs(unittest.TestCase):
    def test_markdown_links_resolve(self):
        bad = []
        for f in files("*.md"):
            for m in re.finditer(r"\[[^\]]*\]\(([^)\s]+)\)", f.read_text(encoding="utf8", errors="replace")):
                link = m.group(1)
                if re.match(r"(https?:|mailto:|#)", link): continue
                if not (f.parent / urllib.parse.unquote(link.split("#")[0])).resolve().exists(): bad.append(f"{f.relative_to(ROOT)} -> {link}")
        self.assertEqual(bad, [])

    def test_no_private_material(self):
        bad = []
        for p in files("*"):
            if not p.is_file() or p.suffix in (".png", ".jpg", ".zip", ".apk", ".pyz") : continue
            try: t = p.read_text(encoding="utf8")
            except UnicodeDecodeError: continue
            if any(n in t for n in ("BEGIN " + "PRIVATE KEY", "BEGIN RSA " + "PRIVATE KEY")): bad.append(str(p.relative_to(ROOT)))
        self.assertEqual(bad, [])


if __name__ == "__main__": unittest.main()
