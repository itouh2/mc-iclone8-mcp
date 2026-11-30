import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# The tool modules import RLPy, which exists only inside iClone.
sys.modules.setdefault("RLPy", mock.MagicMock())

import RLPy  # noqa: E402
from tools import facial  # noqa: E402


class TestRemoveVocal(unittest.TestCase):
    """Loading a line again should replace it, so a caller removes the old lip-sync clip first."""

    def setUp(self):
        RLPy.RStatus.Success = "success"
        RLPy.RGlobal.GetFps.return_value.IndexedFrameTime.side_effect = lambda frame: ("time", frame)
        self.viseme = mock.MagicMock()
        self.avatar = mock.MagicMock()
        self.avatar.GetName.return_value = "mio"
        patcher = mock.patch.object(facial, "_viseme", return_value=(self.avatar, self.viseme))
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        RLPy.RGlobal.GetFps.return_value.IndexedFrameTime.side_effect = None

    def test_removes_the_clip_at_that_frame(self):
        self.viseme.GetClipByTime.return_value = mock.MagicMock()
        self.viseme.RemoveVisemesClip.return_value = "success"
        out = facial.remove_vocal({"avatar_name": "mio", "start_frame": 474})
        self.viseme.RemoveVisemesClip.assert_called_once_with(("time", 474))
        self.assertTrue(out["removed"])

    def test_says_when_there_was_nothing_to_remove(self):
        self.viseme.GetClipByTime.return_value = None
        out = facial.remove_vocal({"avatar_name": "mio", "start_frame": 474})
        self.viseme.RemoveVisemesClip.assert_not_called()
        self.assertFalse(out["removed"])

    def test_reports_a_refusal(self):
        self.viseme.GetClipByTime.return_value = mock.MagicMock()
        self.viseme.RemoveVisemesClip.return_value = "failure"
        with self.assertRaises(RuntimeError):
            facial.remove_vocal({"avatar_name": "mio", "start_frame": 474})


if __name__ == "__main__":
    unittest.main()
