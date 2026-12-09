import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from fpdstudio import core  # noqa: E402

MODELS = core.load_models()


def model(name):
    found = core.find_model(MODELS, name)
    assert found, name
    return found


class ModelPresets(unittest.TestCase):
    def test_all_models_have_table_fields(self):
        self.assertGreater(len(MODELS), 100)
        for m in MODELS:
            self.assertTrue(m["name"])
            self.assertTrue(m["chip"])
            self.assertTrue(m["lcd"])

    def test_b316_fills_lcd_and_split_rotation(self):
        p = core.apply_model(core.default_profile(), model("Texet TM-B316"))
        self.assertEqual(p["lcd_id"], "0x8083760f")
        self.assertEqual(p["rotate"], "1")
        self.assertEqual(p["key_rotate"], "0")

    def test_nokia_3210_backlight(self):
        p = core.apply_model(core.default_profile(), model("Nokia 3210 4G (TA-1618)"))
        args = core.build_system_args(p)
        self.assertIn("--spi_mode", args)
        self.assertIn("rgbw=0x14", args)

    def test_nobby_has_no_rotation(self):
        p = core.apply_model(core.default_profile(), model("Nobby 170B"))
        self.assertEqual(p["mac"], "0xa8")
        self.assertEqual(p["rotate"], "")
        self.assertNotIn("--rotate", core.build_system_args(p))

    def test_nokia_ums9117_pre_command(self):
        p = core.apply_model(core.default_profile(), model("Nokia 3210 4G (TA-1618)"))
        cmd = core.build_spd_command(p)
        self.assertEqual(cmd[1:3], ["t117_exec_dist", "0x314d"])
        self.assertIn("ram", cmd)

    def test_unknown_option_goes_to_extra_args(self):
        p = core.default_profile()
        p["extra_args"] = "--custom value"
        self.assertEqual(core.build_system_args(p)[-2:], ["--custom", "value"])


class Commands(unittest.TestCase):
    def setUp(self):
        self.p = core.apply_model(core.default_profile(), model("F+ F256"))
        self.p["brightness"] = 40
        self.p["rotate"] = "3"

    def test_spd_command(self):
        cmd = core.build_spd_command(self.p)
        self.assertEqual(cmd[0], "spd_dump")
        self.assertEqual(cmd[-3:], ["fdl", "fpdoom.bin", "ram"])
        self.assertIn("0x40004000", cmd)

    def test_launch_command_structure(self):
        self.p["app"] = "fpdoom"
        self.p["app_args"] = "-timedemo demo1"
        cmd = core.build_launch_command(self.p)
        self.assertEqual(cmd[0], "../libc_server")
        self.assertEqual(cmd[1], "--")
        self.assertIn("--bright", cmd)
        self.assertIn("fpdoom", cmd)
        self.assertEqual(cmd[-2:], ["-timedemo", "demo1"])

    def test_script_is_runnable_text(self):
        script = core.build_script(self.p)
        self.assertTrue(script.startswith("#!/bin/sh"))
        self.assertIn("cd ", script)
        self.assertIn("libc_server", script)

    def test_scan_games_and_diagnostics(self):
        with tempfile.TemporaryDirectory() as tmp:
            pathlib.Path(tmp, "doom1.wad").write_bytes(b"x" * 2048)
            pathlib.Path(tmp, "fpdoom.bin").write_bytes(b"x")
            self.p["workdir"] = tmp
            names = [g["name"] for g in core.scan_games(tmp)]
            self.assertEqual(names, ["doom1.wad"])
            levels = [level for level, _ in core.diagnostics(self.p)]
            self.assertIn("ok", levels)

    def test_missing_workdir_is_error(self):
        self.p["workdir"] = "/nope/not/here"
        self.assertEqual(core.diagnostics(self.p)[0][0], "error")


class AutoDetect(unittest.TestCase):
    def make_root(self, tmp):
        root = pathlib.Path(tmp, "fpdoom")
        (root / "workdir").mkdir(parents=True)
        (root / "libc_server").mkdir()
        (root / "libc_server" / "libc_server.c").write_text("/* x */")
        server = root / "libc_server" / "libc_server"
        server.write_bytes(b"x")
        os.chmod(server, 0o755)
        (root / "fpdoom.bin").write_bytes(b"BIN")
        return root

    def test_find_server_and_firmware(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_root(tmp)
            self.assertEqual(str(root / "libc_server" / "libc_server"), core.find_server(root))
            p = core.default_profile()
            p["workdir"] = str(root / "workdir")
            p["server"] = "../libc_server"
            notes = core.autodetect(p)
            self.assertEqual(p["server"], str(root / "libc_server" / "libc_server"))
            self.assertTrue((root / "workdir" / "fpdoom.bin").is_file())
            self.assertTrue(notes)

    def test_server_path_uses_workdir(self):
        p = core.default_profile()
        p["workdir"] = "/tmp/example"
        p["server"] = "../libc_server"
        self.assertEqual(str(core.server_path(p)), "/tmp/libc_server")

    def test_find_workdir_prefers_folder_with_games(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp)
            empty = home / "fpdoom" / "workdir"
            empty.mkdir(parents=True)
            play = home / "Doom"
            play.mkdir()
            (play / "doom1.wad").write_bytes(b"wad")
            self.assertEqual(core.find_workdir(None, home=home), str(play))

    def test_phone_devices_is_a_list(self):
        self.assertIsInstance(core.phone_devices(), list)

    def test_diagnostics_ok_with_found_server(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_root(tmp)
            p = core.default_profile()
            p["workdir"] = str(root / "workdir")
            p["server"] = "../libc_server/libc_server"
            pathlib.Path(root / "workdir" / "doom1.wad").write_bytes(b"wad")
            levels = dict((text, level) for level, text in core.diagnostics(p))
            self.assertEqual(levels["libc_server נמצא"], "ok")


class Profile(unittest.TestCase):
    def test_empty_saved_paths_are_restored(self):
        old = core.CONFIG
        try:
            with tempfile.TemporaryDirectory() as tmp:
                core.CONFIG = pathlib.Path(tmp, "profile.json")
                core.CONFIG.write_text('{"spd_dump": "", "workdir": "", "fdl": ""}',
                                       encoding="utf-8")
                p = core.load_profile(MODELS)
                self.assertEqual(p["spd_dump"], "spd_dump")
                self.assertTrue(p["workdir"])
                self.assertEqual(p["fdl"], "fpdoom.bin")
        finally:
            core.CONFIG = old

    def test_default_profile_roundtrip(self):
        p = core.apply_model(core.default_profile(), model("Texet TM-122"))
        self.assertEqual(p["lcd_id"], "0x80009106")
        self.assertEqual(p["model"], "Texet TM-122")


class Bundle(unittest.TestCase):
    """The release ships the tools, the FDL and the firmware next to the app."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self.tmp.name)
        self.bundle = self.base / "bundle"
        (self.bundle / "bin").mkdir(parents=True)
        (self.bundle / "fdl").mkdir()
        (self.bundle / "firmware").mkdir()
        self.spd = self.bundle / "bin" / "spd_dump"
        self.spd.write_text("#!/bin/sh\n", encoding="utf-8")
        self.spd.chmod(0o755)
        self.server = self.bundle / "bin" / "libc_server"
        self.server.write_text("#!/bin/sh\n", encoding="utf-8")
        self.server.chmod(0o755)
        (self.bundle / "fdl" / "nor_fdl1.bin").write_bytes(b"fdl")
        (self.bundle / "firmware" / "fpdoom.bin").write_bytes(b"firmware")
        self.old = os.environ.get("FPDOOM_BUNDLE")
        os.environ["FPDOOM_BUNDLE"] = str(self.bundle)

    def tearDown(self):
        if self.old is None:
            os.environ.pop("FPDOOM_BUNDLE", None)
        else:
            os.environ["FPDOOM_BUNDLE"] = self.old
        self.tmp.cleanup()

    def test_bundle_is_found(self):
        self.assertEqual(core.bundle_root(), self.bundle)
        self.assertEqual(core.bundle_file("bin", "spd_dump"), self.spd)
        self.assertIsNone(core.bundle_file("bin", "missing"))

    def test_bundled_tools_come_first(self):
        self.assertEqual(core.find_spd_dump(), str(self.spd))
        self.assertEqual(core.find_server(), str(self.server))

    def test_autodetect_copies_fdl_and_firmware(self):
        workdir = self.base / "workdir"
        workdir.mkdir()
        p = core.default_profile()
        p["workdir"] = str(workdir)
        p["spd_dump"] = ""
        p["server"] = ""
        core.autodetect(p)
        self.assertEqual(p["spd_dump"], str(self.spd))
        self.assertEqual(p["server"], str(self.server))
        self.assertEqual((workdir / "nor_fdl1.bin").read_bytes(), b"fdl")
        self.assertEqual((workdir / "fpdoom.bin").read_bytes(), b"firmware")

    def test_wad_download_tries_every_mirror(self):
        cmd = core.wad_download_command("/tmp/x")
        self.assertEqual(cmd[0], "sh")
        for url in core.WAD_URLS:
            self.assertIn(url, cmd[2])


if __name__ == "__main__":
    unittest.main()
