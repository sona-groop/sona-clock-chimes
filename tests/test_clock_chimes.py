"""Unit and end-to-end tests for sona-clock and sona-clock-chime."""

import importlib.machinery
import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
import wave


REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SONA_CLOCK_PATH = os.path.join(REPO_DIR, "sona-clock")
SONA_CHIME_CLI_PATH = os.path.join(REPO_DIR, "sona-clock-chime")
SONA_ANDROID_PUSH_PATH = os.path.join(REPO_DIR, "sona-clock-android-push")


def load_script_module(name, path):
    """Load an extensionless Python CLI script as a module."""
    loader = importlib.machinery.SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


class TestCustomClockChimes(unittest.TestCase):
    """Verify custom chime/alarm discovery, config preservation, and builder CLI."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data_home = os.path.join(self.tmp.name, "share")
        self.state_home = os.path.join(self.tmp.name, "state")
        self.sound_dir = os.path.join(self.data_home, "sona-clock", "sounds")
        self.cache_dir = os.path.join(self.tmp.name, "cache")
        self.config_path = os.path.join(self.tmp.name, "clock.json")
        os.makedirs(self.sound_dir, exist_ok=True)
        os.makedirs(self.cache_dir, exist_ok=True)

        self._old_xdg_data = os.environ.get("XDG_DATA_HOME")
        self._old_xdg_state = os.environ.get("XDG_STATE_HOME")
        os.environ["XDG_DATA_HOME"] = self.data_home
        os.environ["XDG_STATE_HOME"] = self.state_home
        self.addCleanup(self._restore_env)

    def _restore_env(self):
        if self._old_xdg_data is None:
            os.environ.pop("XDG_DATA_HOME", None)
        else:
            os.environ["XDG_DATA_HOME"] = self._old_xdg_data
        if self._old_xdg_state is None:
            os.environ.pop("XDG_STATE_HOME", None)
        else:
            os.environ["XDG_STATE_HOME"] = self._old_xdg_state

    def _make_wav(self, path, seconds=1.0):
        subprocess.run(
            ["sox", "-n", "-r", "44100", "-c", "2", "-b", "16",
             path, "synth", str(seconds), "sine", "440"],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )

    def _load_clock(self):
        mod = load_script_module("sona_clock_under_test", SONA_CLOCK_PATH)
        mod.CONFIG = self.config_path
        mod.CACHE = self.cache_dir
        return mod

    def test_custom_sound_discovery_and_config_preservation(self):
        chime_wav = os.path.join(self.sound_dir, "chime_pink_fluffy_unicorns.wav")
        alarm_ogg = os.path.join(self.sound_dir, "alarm_pink_fluffy_unicorns.ogg")
        meta_json = os.path.join(self.sound_dir, "pink_fluffy_unicorns.json")
        self._make_wav(chime_wav, seconds=1.0)
        subprocess.run(
            ["sox", chime_wav, "-C", "4", alarm_ogg],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        with open(meta_json, "w") as f:
            json.dump({
                "name": "Pink Fluffy Unicorns",
                "chime_name": "Pink Fluffy Unicorns",
                "alarm_name": "Pink Fluffy Unicorns",
                "spacing": 0,
            }, f)

        clock = self._load_clock()
        chimes = dict(clock.all_chime_sounds())
        alarms = dict(clock.all_alarm_choices())
        packs = dict(clock.all_packs())

        self.assertEqual(chimes.get("pink_fluffy_unicorns"), "Pink Fluffy Unicorns")
        self.assertEqual(alarms.get("pink_fluffy_unicorns"), "Pink Fluffy Unicorns")
        self.assertEqual(packs.get("pink_fluffy_unicorns"), "Pink Fluffy Unicorns")
        self.assertEqual(clock.custom_sound_meta("pink_fluffy_unicorns").get("spacing"), 0)
        self.assertEqual(clock.chime_spacing("pink_fluffy_unicorns"), 0)

        with open(self.config_path, "w") as f:
            json.dump({
                "chime": "hour",
                "style": "both",
                "hour24": True,
                "quiet": False,
                "chime_sound": "pink_fluffy_unicorns",
                "alarm_sound": "digital",
            }, f)

        loaded = clock.load()
        self.assertEqual(loaded["chime"], "hour")
        self.assertEqual(loaded["chime_sound"], "pink_fluffy_unicorns")
        self.assertEqual(loaded["alarm_sound"], "digital")

        resolved_chime = clock.struck_file("pink_fluffy_unicorns", 0, 16)
        self.assertEqual(resolved_chime, chime_wav)
        self.assertEqual(os.listdir(self.cache_dir), [])

        loaded["alarm_sound"] = "pink_fluffy_unicorns"
        self.assertEqual(clock.alarm_path(loaded), alarm_ogg)

    def test_chime_builder_cli_end_to_end(self):
        src_wav = os.path.join(self.tmp.name, "synthetic_song.wav")
        self._make_wav(src_wav, seconds=20.0)

        with open(self.config_path, "w") as f:
            json.dump({
                "chime": "quarter",
                "style": "both",
                "hour24": True,
                "quiet": False,
                "quiet_from": "22:00",
                "quiet_to": "07:00",
                "alarms": [{"id": 1, "time": "07:30", "label": "Morning", "repeat": "daily", "on": True}],
                "timers": [],
                "chime_sound": "digital",
                "alarm_sound": "digital",
            }, f)

        env = dict(os.environ)
        env["XDG_DATA_HOME"] = self.data_home
        env["XDG_STATE_HOME"] = self.state_home
        proc = subprocess.run(
            [
                SONA_CHIME_CLI_PATH,
                "--id", "test-song",
                "--name", "Test Song",
                "--input", src_wav,
                "--chime-start", "1.0",
                "--chime-duration", "8.4",
                "--alarm-start", "1.0",
                "--alarm-duration", "16.5",
                "--norm-db", "-4.0",
                "--spacing", "0",
                "--activate",
                "--chime-frequency", "hour",
                "--sound-dir", self.sound_dir,
                "--config", self.config_path,
                "--progress-job", "test_song_job",
            ],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )

        for pct in range(10, 101, 10):
            self.assertIn(f"{pct}% - ", proc.stdout)

        prog_file = os.path.join(self.state_home, "sona", "progress", "test_song_job.json")
        self.assertTrue(os.path.isfile(prog_file))
        with open(prog_file) as f:
            prog = json.load(f)
        self.assertEqual(prog["percent"], 100)
        self.assertEqual(prog["job"], "test_song_job")

        chime_path = os.path.join(self.sound_dir, "chime_test_song.wav")
        alarm_path = os.path.join(self.sound_dir, "alarm_test_song.ogg")
        meta_path = os.path.join(self.sound_dir, "test_song.json")
        self.assertTrue(os.path.isfile(chime_path))
        self.assertTrue(os.path.isfile(alarm_path))
        self.assertTrue(os.path.isfile(meta_path))

        with wave.open(chime_path) as w:
            self.assertEqual(w.getnchannels(), 2)
            self.assertEqual(w.getsampwidth(), 2)
            self.assertEqual(w.getframerate(), 44100)
            dur = w.getnframes() / w.getframerate()
            self.assertAlmostEqual(dur, 8.4, delta=0.05)

        soxi_alarm = subprocess.run(
            ["soxi", "-t", alarm_path],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(soxi_alarm.stdout.strip().lower(), "vorbis")
        soxi_dur = subprocess.run(
            ["soxi", "-D", alarm_path],
            capture_output=True, text=True, check=True,
        )
        self.assertAlmostEqual(float(soxi_dur.stdout.strip()), 16.5, delta=0.1)

        with open(meta_path) as f:
            meta = json.load(f)
        self.assertEqual(meta["name"], "Test Song")
        self.assertEqual(meta["spacing"], 0.0)

        with open(self.config_path) as f:
            cfg = json.load(f)
        self.assertEqual(cfg["chime"], "hour")
        self.assertEqual(cfg["chime_sound"], "test_song")
        self.assertEqual(cfg["style"], "both")
        self.assertEqual(cfg["hour24"], True)
        self.assertEqual(cfg["quiet"], False)
        self.assertEqual(cfg["alarm_sound"], "digital")
        self.assertEqual(len(cfg["alarms"]), 1)

        clock = self._load_clock()
        self.assertIn(("test_song", "Test Song"), clock.all_chime_sounds())
        self.assertIn(("test_song", "Test Song"), clock.all_alarm_choices())
        self.assertEqual(clock.struck_file("test_song", 0, 12), chime_path)


class TestAndroidPushCLI(unittest.TestCase):
    """Verify sona-clock-android-push parsing, settings sync, and ADB handling."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = load_script_module("sona_android_push_under_test", SONA_ANDROID_PUSH_PATH)

    def test_parse_adb_devices_and_pick_device(self):
        out = "List of devices attached\n61191JEA313170\tdevice usb:1-2\nemulator-5554\toffline\n"
        devs = self.mod.parse_adb_devices(out)
        self.assertEqual(devs, [("61191JEA313170", "device"), ("emulator-5554", "offline")])
        self.assertEqual(self.mod.pick_device(devs), "61191JEA313170")
        with self.assertRaises(RuntimeError):
            self.mod.pick_device([])
        with self.assertRaises(RuntimeError):
            self.mod.pick_device([("abc", "unauthorized")])

    def test_build_import_settings(self):
        cfg_path = os.path.join(self.tmp.name, "clock.json")
        with open(cfg_path, "w") as f:
            json.dump({
                "chime": "hour",
                "style": "both",
                "chime_sound": "pink_fluffy_unicorns",
                "alarm_sound": "digital",
                "hour24": True,
            }, f)
        self.assertEqual(
            self.mod.build_import_settings(cfg_path),
            {
                "chime": "hour",
                "style": "both",
                "chime_sound": "pink_fluffy_unicorns",
            },
        )

    def test_exit_code_2_when_no_device_connected(self):
        fake_bin = os.path.join(self.tmp.name, "bin")
        os.makedirs(fake_bin, exist_ok=True)
        fake_adb = os.path.join(fake_bin, "adb")
        with open(fake_adb, "w") as f:
            f.write("#!/usr/bin/env bash\necho 'List of devices attached'\n")
        os.chmod(fake_adb, 0o755)

        env = dict(os.environ)
        env["PATH"] = fake_bin + ":" + env.get("PATH", "")
        proc = subprocess.run(
            [SONA_ANDROID_PUSH_PATH],
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("No Android phone is connected", proc.stderr)

    def test_push_end_to_end_with_fake_adb(self):
        fake_bin = os.path.join(self.tmp.name, "bin")
        os.makedirs(fake_bin, exist_ok=True)
        log_path = os.path.join(self.tmp.name, "adb_calls.log")
        fake_adb = os.path.join(fake_bin, "adb")
        with open(fake_adb, "w") as f:
            f.write(
                "#!/usr/bin/env bash\n"
                "if [ \"$1\" = \"devices\" ]; then\n"
                "  printf 'List of devices attached\\nPIXEL10A\\tdevice\\n'\n"
                "  exit 0\n"
                "fi\n"
                f"echo \"$*\" >> {log_path}\n"
            )
        os.chmod(fake_adb, 0o755)

        apk_path = os.path.join(self.tmp.name, "TalkingClock.apk")
        with open(apk_path, "wb") as f:
            f.write(b"fake-apk")
        sounds_dir = os.path.join(self.tmp.name, "sounds")
        os.makedirs(sounds_dir, exist_ok=True)
        with open(os.path.join(sounds_dir, "chime_pink_fluffy_unicorns.wav"), "wb") as f:
            f.write(b"RIFF")
        with open(os.path.join(sounds_dir, "pink_fluffy_unicorns.json"), "w") as f:
            json.dump({"name": "Pink Fluffy Unicorns"}, f)
        cfg_path = os.path.join(self.tmp.name, "clock.json")
        with open(cfg_path, "w") as f:
            json.dump({"chime": "hour", "style": "both", "chime_sound": "pink_fluffy_unicorns"}, f)

        env = dict(os.environ)
        env["PATH"] = fake_bin + ":" + env.get("PATH", "")
        env["XDG_STATE_HOME"] = os.path.join(self.tmp.name, "state")
        proc = subprocess.run(
            [
                SONA_ANDROID_PUSH_PATH,
                "--apk", apk_path,
                "--sounds-dir", sounds_dir,
                "--config", cfg_path,
                "--progress-job", "push_test",
            ],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("100% - ", proc.stdout)
        with open(log_path) as f:
            calls = f.read()
        self.assertIn(f"-s PIXEL10A install -r {apk_path}", calls)
        self.assertIn("chime_pink_fluffy_unicorns.wav", calls)
        self.assertIn("pink_fluffy_unicorns.json", calls)
        self.assertIn("import_settings.json", calls)
        self.assertIn("am start -n io.github.jhdrummer3.talkingclock/.MainActivity", calls)


if __name__ == "__main__":
    unittest.main()
