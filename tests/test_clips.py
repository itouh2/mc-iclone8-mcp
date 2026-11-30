import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# The tool modules import RLPy, which exists only inside iClone.
sys.modules.setdefault("RLPy", mock.MagicMock())

import RLPy  # noqa: E402
from tools import avatar, timeline  # noqa: E402


class _Time:
    """Stands in for RTime: comparable, and multiplied by a float like the real one."""

    def __init__(self, frames):
        self.frames = frames

    def __mul__(self, times):
        return _Time(self.frames * times)

    def __eq__(self, other):
        return isinstance(other, _Time) and self.frames == other.frames


class _Fps:
    def GetFrameIndex(self, time):
        return int(time.frames)

    def IndexedFrameTime(self, frame):
        return _Time(frame)

    def ToFloat(self):
        return 60.0


class _Base(unittest.TestCase):
    def setUp(self):
        RLPy.RStatus.Success = "success"
        self.saved_fps = RLPy.RGlobal.GetFps
        RLPy.RGlobal.GetFps = mock.MagicMock(return_value=_Fps())

    def tearDown(self):
        RLPy.RGlobal.GetFps = self.saved_fps


class TestClips(_Base):
    def setUp(self):
        super().setUp()
        self.clip = mock.MagicMock()
        self.clip.GetClipLength.return_value = _Time(300)
        self.clip.GetLength.return_value = _Time(600)
        self.clip.ClipTimeToSceneTime.return_value = _Time(120)
        self.clip.SetLength.return_value = "success"
        skeleton = mock.MagicMock()
        skeleton.GetClipCount.return_value = 1
        skeleton.GetClip.return_value = self.clip
        self.avatar = mock.MagicMock()
        self.avatar.GetSkeletonComponent.return_value = skeleton
        patcher = mock.patch.object(avatar, "_avatar", return_value=self.avatar)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_clip_list_says_where_each_clip_sits_on_the_timeline(self):
        clip = avatar.get_animation_clips({})["clips"][0]
        self.assertEqual((clip["start_frame"], clip["length_frames"], clip["source_length_frames"]), (120, 600, 300))

    def test_loop_count_stretches_the_clip_to_that_many_repeats(self):
        # RIClip has no SetLoopCount in iClone 8.76: a clip loops by being longer than its source.
        avatar.set_clip_loop_count({"clip_index": 0, "loop_count": 4})
        self.clip.SetLength.assert_called_once_with(_Time(1200))

    def test_loop_count_reports_a_refusal(self):
        self.clip.SetLength.return_value = "failure"
        with self.assertRaises(RuntimeError):
            avatar.set_clip_loop_count({"clip_index": 0, "loop_count": 4})


class TestProjectLengthMovesTheEndMark(_Base):
    """A project longer than its play range stops playing at the old end."""

    def setUp(self):
        super().setUp()
        RLPy.RGlobal.SetProjectLength.return_value = "success"
        RLPy.RGlobal.SetEndTime.reset_mock()
        RLPy.RGlobal.GetProjectLength.return_value = _Time(1800)

    def test_extends_a_play_range_that_reached_the_old_end(self):
        RLPy.RGlobal.GetEndTime.return_value = _Time(1799)
        timeline.set_project_length({"frames": 4900})
        RLPy.RGlobal.SetEndTime.assert_called_once_with(_Time(4900))

    def test_leaves_a_play_range_the_user_set_shorter(self):
        RLPy.RGlobal.GetEndTime.return_value = _Time(900)
        timeline.set_project_length({"frames": 4900})
        RLPy.RGlobal.SetEndTime.assert_not_called()


if __name__ == "__main__":
    unittest.main()
