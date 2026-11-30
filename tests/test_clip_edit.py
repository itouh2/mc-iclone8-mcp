import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.modules.setdefault("RLPy", mock.MagicMock())

from tools import avatar  # noqa: E402


class TestClipEdit(unittest.TestCase):
    """Make room on the timeline for a motion brought back from another tool (Cascadeur, 2026-11-30)."""

    def setUp(self):
        self.fake = mock.MagicMock()
        self.fake.RStatus.Success = "ok"
        self.fake.RGlobal.GetFps.return_value.IndexedFrameTime.side_effect = lambda f: ("time", f)
        patcher = mock.patch.object(avatar, "RLPy", self.fake)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.skeleton = mock.MagicMock()
        self.skeleton.GetClipCount.return_value = 3
        self.skeleton.BreakClip.return_value = "ok"
        self.skeleton.DeleteClip.return_value = "ok"
        self.person = mock.MagicMock()
        self.person.GetName.return_value = "LS_mio"
        self.person.GetSkeletonComponent.return_value = self.skeleton
        finder = mock.patch.object(avatar, "_avatar", return_value=self.person)
        finder.start()
        self.addCleanup(finder.stop)

    def test_breaks_the_clip_at_a_frame(self):
        out = avatar.break_clip({"avatar_name": "LS_mio", "frame": 600})
        self.skeleton.BreakClip.assert_called_once_with(("time", 600))
        self.assertEqual(out["clip_count"], 3)

    def test_reports_a_failed_break(self):
        self.skeleton.BreakClip.return_value = "fail"
        with self.assertRaises(RuntimeError):
            avatar.break_clip({"avatar_name": "LS_mio", "frame": 600})

    def test_deletes_one_clip(self):
        avatar.delete_clip({"avatar_name": "LS_mio", "clip_index": 1})
        self.skeleton.DeleteClip.assert_called_once_with(self.skeleton.GetClip.return_value)
        self.skeleton.GetClip.assert_called_with(1)

    def test_refuses_a_clip_that_is_not_there(self):
        with self.assertRaises(ValueError):
            avatar.delete_clip({"avatar_name": "LS_mio", "clip_index": 3})
        self.skeleton.DeleteClip.assert_not_called()
