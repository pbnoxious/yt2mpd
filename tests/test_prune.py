import os
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from yt2mpd.yt2mpd import prune_dir


@patch("yt2mpd.yt2mpd.subprocess.check_output")
class PruneDirTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.music_dir = Path(tmp.name)

    def test_non_utf8_playlist_entry_does_not_interrupt_cleanup(self, check_output):
        queued = self.music_dir / "café.ogg"
        stale = self.music_dir / "old.ogg"
        queued.touch()
        stale.touch()
        check_output.return_value = (
            b"other/\x94.ogg\n" + os.fsencode(queued.name) + b"\n"
        )

        remaining = prune_dir([queued.name, stale.name], self.music_dir)

        self.assertEqual(remaining, [queued.name])
        self.assertTrue(queued.exists())
        self.assertFalse(stale.exists())

    @unittest.skipUnless(os.name == "posix", "requires byte-valued filenames")
    def test_distinguishes_non_utf8_filenames(self, check_output):
        queued = os.fsdecode(b"track-\x94.ogg")
        stale = os.fsdecode(b"track-\x95.ogg")
        check_output.return_value = b"track-\x94.ogg\n"

        with patch("yt2mpd.yt2mpd.os.remove") as remove:
            remaining = prune_dir([queued, stale], self.music_dir)

        self.assertEqual(remaining, [queued])
        remove.assert_called_once_with(os.path.join(self.music_dir, stale))

    def test_failed_playlist_query_leaves_files_alone(self, check_output):
        track = self.music_dir / "queued.ogg"
        track.touch()
        check_output.side_effect = subprocess.CalledProcessError(1, "mpc")

        with self.assertRaises(subprocess.CalledProcessError):
            prune_dir([track.name], self.music_dir)

        self.assertTrue(track.exists())
