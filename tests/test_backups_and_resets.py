"""What System Recovery saves, resets and puts back of a person's settings."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TREE = Path(__file__).resolve().parent.parent / "big-recovery/usr/share/big-recovery"
sys.path.insert(0, str(TREE))

from big_recovery import actions, backups
from big_recovery.desktop import BIG_WM_WAYLAND, BIG_WM_X11, GNOME


class Home(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.root = self.home / "backups"

    def write(self, name: str, text: str) -> Path:
        path = self.home / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path


class Backups(Home):
    def test_put_back_and_put_back_again(self):
        setting = self.write("a", "old")
        folder = self.write("d/inside", "old").parent
        backups.save("desktop", "big-wm", [setting, folder], self.root)
        setting.write_text("new", encoding="utf-8")
        backups.remove(folder)

        backups.restore(backups.saved("desktop", "big-wm", self.root)[0])
        self.assertEqual(setting.read_text(encoding="utf-8"), "old")
        self.assertEqual((folder / "inside").read_text(encoding="utf-8"), "old")

        backups.restore(backups.saved("desktop", "big-wm", self.root)[0])
        self.assertEqual(setting.read_text(encoding="utf-8"), "new")

    def test_undo_that_fails_halfway_can_be_repeated(self):
        paths = [self.write("a", "old a"), self.write("closed/b", "old b")]
        saved = backups.save("desktop", "big-wm", paths, self.root)
        paths[0].write_text("new a", encoding="utf-8")
        backups.remove(paths[1].parent)
        self.write("closed", "a file where the folder goes")

        with self.assertRaises(OSError):
            backups.restore(saved)
        self.assertEqual(paths[0].read_text(encoding="utf-8"), "new a")
        self.assertEqual(backups.saved("desktop", "big-wm", self.root)[0], saved)

        (self.home / "closed").unlink()
        backups.restore(saved)
        self.assertEqual(
            [path.read_text(encoding="utf-8") for path in paths], ["old a", "old b"]
        )
        self.assertEqual(
            sorted(p.name for p in self.home.iterdir()), ["a", "backups", "closed"]
        )

    def test_undo_interrupted_between_files_loses_none(self):
        paths = [self.write("a", "old a"), self.write("b", "old b")]
        saved = backups.save("desktop", "big-wm", paths, self.root)
        for path in paths:
            path.write_text(f"new {path.name}", encoding="utf-8")
        rename = Path.rename

        def second_fails(path, target):
            if path.name == "new" and target == paths[1]:
                raise PermissionError
            return rename(path, target)

        with (
            mock.patch.object(Path, "rename", second_fails),
            self.assertRaises(PermissionError),
        ):
            backups.restore(saved)
        self.assertEqual(
            [path.read_text(encoding="utf-8") for path in paths], ["new a", "new b"]
        )
        self.assertEqual(backups.saved("desktop", "big-wm", self.root), [saved])
        self.assertEqual(
            sorted(p.name for p in self.home.iterdir()), ["a", "b", "backups"]
        )
        backups.restore(saved)
        self.assertEqual(
            [path.read_text(encoding="utf-8") for path in paths], ["old a", "old b"]
        )

    def test_undo_over_a_folder_that_cannot_be_removed(self):
        folder = self.write("d/kept/inside", "old").parent.parent
        saved = backups.save("desktop", "big-wm", [folder], self.root)
        (folder / "kept/inside").write_text("new", encoding="utf-8")
        (folder / "kept").chmod(0o555)
        self.addCleanup(
            lambda: [p.chmod(0o755) for p in self.home.glob("**/kept") if p.is_dir()]
        )
        backups.restore(saved)
        self.assertEqual((folder / "kept/inside").read_text(encoding="utf-8"), "old")

    def test_later_changes_leave_the_first_copy_in_reach(self):
        path = self.write("a", "mine")
        for text in ("default", "other"):
            backups.save("desktop", "big-wm", [path], self.root)
            path.write_text(text, encoding="utf-8")
        for _undo in range(2):
            backups.restore(backups.saved("desktop", "big-wm", self.root)[0])
        backups.restore(backups.saved("desktop", "big-wm", self.root)[-1])
        self.assertEqual(path.read_text(encoding="utf-8"), "mine")

    def test_each_desktop_and_kind_has_its_own(self):
        path = self.write("a", "x")
        saved = backups.save("display", "big-wm", [path], self.root)
        self.assertEqual(backups.saved("display", "big-wm", self.root)[0], saved)
        self.assertEqual(backups.saved("display", "big-wm-wayland", self.root), [])
        self.assertEqual(backups.saved("desktop", "big-wm", self.root), [])

    def test_failed_save_leaves_nothing(self):
        with self.assertRaises(OSError):
            backups.save("desktop", "big-wm", [self.home / "absent"], self.root)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_damaged_manifest_is_passed_over(self):
        saved = backups.save("display", "big-wm", [self.write("a", "x")], self.root)
        for name, text in (("zz1", ""), ("zz2", "{}")):
            self.write(f"backups/{name}/{backups.MANIFEST}", text)
        self.assertEqual(backups.saved("display", "big-wm", self.root)[0], saved)


PROFILES = {
    "profiles": [
        {"session": "x11", "name": "a"},
        {"session": "wayland", "name": "b"},
    ],
    "last_applied": {"x11\nDP-1": "a", "wayland\nDP-1": "b"},
    "version": 1,
}


class ResetDisplay(Home):
    def setUp(self):
        super().setUp()
        config = self.home / ".config"
        self.profiles = self.write(
            ".config/display/profiles.json", json.dumps(PROFILES)
        )
        patch = mock.patch.multiple(
            actions,
            HOME=self.home,
            CONFIG=config,
            BIG_WM_DISPLAY=self.profiles.parent,
        )
        patch.start()
        self.addCleanup(patch.stop)
        patch = mock.patch.object(backups.save, "__defaults__", (self.root,))
        patch.start()
        self.addCleanup(patch.stop)

    def test_the_other_session_keeps_its_profile(self):
        for target, gone, kept in (
            (BIG_WM_X11, "a", "b"),
            (BIG_WM_WAYLAND, "b", "a"),
        ):
            with self.subTest(target=target.name):
                self.profiles.write_text(json.dumps(PROFILES), encoding="utf-8")
                backup = actions.reset_display(target)
                data = json.loads(self.profiles.read_text(encoding="utf-8"))
                self.assertEqual([p["name"] for p in data["profiles"]], [kept])
                self.assertEqual(list(data["last_applied"].values()), [kept])
                self.assertEqual(data["version"], 1)
                backups.restore(backup)
                self.assertIn(gone, self.profiles.read_text(encoding="utf-8"))
                self.assertEqual(
                    json.loads(self.profiles.read_text(encoding="utf-8")),
                    PROFILES,
                )

    def test_damaged_profiles_go_with_a_copy(self):
        for text in ("{", json.dumps({**PROFILES, "last_applied": None})):
            with self.subTest(text=text):
                self.profiles.write_text(text, encoding="utf-8")
                backup = actions.reset_display(BIG_WM_X11)
                self.assertFalse(self.profiles.exists())
                backups.restore(backup)
                self.assertEqual(self.profiles.read_text(encoding="utf-8"), text)

    def test_a_profile_without_a_session_is_no_damage(self):
        data = {**PROFILES, "profiles": [*PROFILES["profiles"], {"name": "c"}]}
        self.profiles.write_text(json.dumps(data), encoding="utf-8")
        actions.reset_display(BIG_WM_X11)
        kept = json.loads(self.profiles.read_text(encoding="utf-8"))["profiles"]
        self.assertEqual([p["name"] for p in kept], ["b", "c"])

    def test_unreadable_profiles_fail_in_the_reset(self):
        self.profiles.unlink()
        self.profiles.mkdir()
        self.assertEqual(actions.display_settings(BIG_WM_X11), [self.profiles])

    def test_gnome_zoom_goes_without_a_monitor_file(self):
        with mock.patch.object(actions.subprocess, "run") as run:
            self.assertTrue(actions.reset_display(GNOME))
        self.assertEqual(
            [call.args[0][-1] for call in run.call_args_list],
            ["screen-magnifier-enabled", "text-scaling-factor"],
        )

    def test_wlmakers_own_record_goes_too(self):
        state = self.write(".config/wlmaker/OutputState.plist", "{}")
        actions.reset_display(BIG_WM_X11)
        self.assertTrue(state.exists())
        actions.reset_display(BIG_WM_WAYLAND)
        self.assertFalse(state.exists())

    def test_nothing_saved_is_nothing_done(self):
        self.profiles.unlink()
        self.assertIsNone(actions.reset_display(BIG_WM_X11))
        self.assertFalse(self.root.exists())


class ResetDesktop(Home):
    def test_only_the_chosen_parts(self):
        dock = self.write("WMState", "dock")
        menu = self.write("WMRootMenu", "menu")
        parts = {BIG_WM_X11: {"dock": (dock,), "menu": (menu,)}}
        with (
            mock.patch.object(actions, "DESKTOP_PARTS", parts),
            mock.patch.object(backups.save, "__defaults__", (self.root,)),
        ):
            backup = actions.reset_desktop(BIG_WM_X11, ["menu"])
            self.assertTrue(dock.exists())
            self.assertFalse(menu.exists())
            self.assertEqual(backup.paths, [menu])
            # Already at the defaults: no empty backup to undo.
            self.assertIsNone(actions.reset_desktop(BIG_WM_X11, ["menu"]))


class PackageProgress(unittest.TestCase):
    def test_fraction_of_the_packages(self):
        progress = actions.PackageProgress()
        lines = {
            ":: Synchronizing package databases...": None,
            "Packages (4) a-1 b-2": None,
            "downloading a": None,
            "upgrading a...": 0.25,
            "installing b...": 0.5,
            "removing c...": 0.75,
            "installing d...": 1.0,
            "installing e...": 1.0,
        }
        for line, expected in lines.items():
            with self.subTest(line=line):
                self.assertEqual(progress.feed(line), expected)


if __name__ == "__main__":
    unittest.main()
