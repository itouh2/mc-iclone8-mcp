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

    def test_clip_list_gives_the_transition_into_each_clip(self):
        # iClone 8.76 has these on RIClip though the Python docs do not list them (get_clip_api, 2026-11-30).
        # Type and strength take bFadeIn: True for the start of the clip, False for its end.
        self.clip.GetTransitionRange.return_value = _Time(15)  # an RTime (8.76)
        self.clip.GetTransitionData.return_value = [_Time(0), _Time(10), _Time(290), _Time(300)]  # a TimeVector
        self.clip.GetTransitionType.side_effect = lambda fade_in: 1 if fade_in else 2
        self.clip.GetTransitionStrength.side_effect = lambda fade_in: 50.0 if fade_in else 30.0
        clip = avatar.get_animation_clips({})["clips"][0]
        self.assertEqual(clip["transition"], {
            "range_frames": 15,
            "data_frames": [0, 10, 290, 300],
            "in": {"type": "1", "strength": 50.0},
            "out": {"type": "2", "strength": 30.0},
        })

    def test_loop_count_says_so_when_iclone_cannot_loop_a_clip(self):
        # iClone 8.76: RIClip has GetLoopCount but no SetLoopCount, and SetLength only
        # makes the clip longer (it still reports one loop). Say that instead of pretending.
        del self.clip.SetLoopCount
        with self.assertRaisesRegex(RuntimeError, "load the motion again"):
            avatar.set_clip_loop_count({"clip_index": 0, "loop_count": 4})
        self.clip.SetLength.assert_not_called()

    def test_loop_count_uses_the_api_where_it_exists(self):
        self.clip.SetLoopCount.return_value = "success"
        avatar.set_clip_loop_count({"clip_index": 0, "loop_count": 4})
        self.clip.SetLoopCount.assert_called_once_with(4)


class TestSetClipTransition(_Base):
    """The blend into a clip from the one before it; iClone 8.76 leaves it at 0 frames (a hard cut)."""

    def setUp(self):
        super().setUp()
        self.clip = mock.MagicMock()
        self.clip.SetTransitionRange.return_value = "success"
        self.clip.SetTransitionData.return_value = "success"  # the same mock stands for the clip before
        self.clip.GetTransitionData.return_value = [_Time(0), _Time(0), _Time(0), _Time(0)]
        skeleton = mock.MagicMock()
        skeleton.GetClipCount.return_value = 2
        skeleton.GetClip.return_value = self.clip
        patcher = mock.patch.object(avatar, "_avatar", return_value=mock.MagicMock(**{
            "GetName.return_value": "mio", "GetSkeletonComponent.return_value": skeleton}))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_sets_the_transition_range_in_frames(self):
        out = avatar.set_clip_transition({"avatar_name": "mio", "clip_index": 1, "range_frames": 24})
        self.clip.SetTransitionRange.assert_called_once_with(_Time(24))
        self.assertEqual(out, {"status": "ok", "avatar": "mio", "clip_index": 1, "range_frames": 24,
                               "previous_fade_out_frames": 24})

    def test_can_set_the_type_and_strength_of_the_blend_in(self):
        # SetTransitionType(bFadeIn, eTransitionType, fTransitionStrength) (its docstring, 8.76).
        self.clip.SetTransitionType.return_value = "success"
        RLPy.ETransitionType_Linear = "linear-enum"
        out = avatar.set_clip_transition({"avatar_name": "mio", "clip_index": 1, "range_frames": 24,
                                          "type": "linear", "strength": 60})
        self.clip.SetTransitionType.assert_called_once_with(True, "linear-enum", 60.0)
        self.assertEqual((out["type"], out["strength"]), ("linear", 60.0))

    def test_leaves_the_type_alone_when_not_given(self):
        avatar.set_clip_transition({"avatar_name": "mio", "clip_index": 1, "range_frames": 24})
        self.clip.SetTransitionType.assert_not_called()

    def test_rejects_an_unknown_type(self):
        with self.assertRaises(ValueError):
            avatar.set_clip_transition({"avatar_name": "mio", "clip_index": 1, "range_frames": 24, "type": "wobble"})
        self.clip.SetTransitionRange.assert_not_called()

    def test_allows_zero_for_a_hard_cut(self):
        avatar.set_clip_transition({"avatar_name": "mio", "clip_index": 1, "range_frames": 0})
        self.clip.SetTransitionRange.assert_called_once_with(_Time(0))

    def test_rejects_a_negative_range(self):
        with self.assertRaises(ValueError):
            avatar.set_clip_transition({"avatar_name": "mio", "clip_index": 1, "range_frames": -1})

    def test_rejects_a_clip_outside_the_list(self):
        with self.assertRaises(ValueError):
            avatar.set_clip_transition({"avatar_name": "mio", "clip_index": 2, "range_frames": 10})

    def test_reports_a_refusal(self):
        self.clip.SetTransitionRange.return_value = "failure"
        with self.assertRaises(RuntimeError):
            avatar.set_clip_transition({"avatar_name": "mio", "clip_index": 1, "range_frames": 10})


class TestTransitionAlsoFadesOutThePreviousClip(_Base):
    """The blend works only with both ends set: the next clip's fade-in (TransitionData[0], what
    SetTransitionRange writes) and the previous clip's fade-out (TransitionData[3], negative).
    Found by dragging the triangles on the timeline (2026-11-30): with the fade-in alone the foot
    still jumped 20 cm at the cut, with both 2.8 cm."""

    def setUp(self):
        super().setUp()
        self.previous, self.next = mock.MagicMock(), mock.MagicMock()
        self.next.SetTransitionRange.return_value = "success"
        self.previous.SetTransitionData.return_value = "success"
        self.previous.GetTransitionData.return_value = [_Time(5), _Time(0), _Time(0), _Time(0)]
        skeleton = mock.MagicMock()
        skeleton.GetClipCount.return_value = 2
        skeleton.GetClip.side_effect = lambda index: [self.previous, self.next][index]
        patcher = mock.patch.object(avatar, "_avatar", return_value=mock.MagicMock(**{
            "GetName.return_value": "mio", "GetSkeletonComponent.return_value": skeleton}))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_sets_the_fade_out_of_the_clip_before(self):
        out = avatar.set_clip_transition({"avatar_name": "mio", "clip_index": 1, "range_frames": 24})
        self.next.SetTransitionRange.assert_called_once_with(_Time(24))
        self.previous.SetTransitionData.assert_called_once_with([_Time(5), _Time(0), _Time(0), _Time(-24)])
        self.assertEqual(out["previous_fade_out_frames"], 24)

    def test_can_leave_the_clip_before_alone(self):
        avatar.set_clip_transition({"avatar_name": "mio", "clip_index": 1, "range_frames": 24, "with_previous": False})
        self.previous.SetTransitionData.assert_not_called()

    def test_the_first_clip_has_no_clip_before(self):
        self.previous.SetTransitionRange.return_value = "success"
        out = avatar.set_clip_transition({"avatar_name": "mio", "clip_index": 0, "range_frames": 24})
        self.previous.SetTransitionData.assert_not_called()
        self.assertNotIn("previous_fade_out_frames", out)

    def test_reports_a_refused_fade_out(self):
        self.previous.SetTransitionData.return_value = "failure"
        with self.assertRaises(RuntimeError):
            avatar.set_clip_transition({"avatar_name": "mio", "clip_index": 1, "range_frames": 24})


class TestSetClipLength(TestClips):
    def test_cuts_the_clip_to_that_many_frames(self):
        avatar.set_clip_length({"clip_index": 0, "length_frames": 300})
        self.clip.SetLength.assert_called_once_with(_Time(300))

    def test_rejects_a_clip_without_frames(self):
        with self.assertRaises(ValueError):
            avatar.set_clip_length({"clip_index": 0, "length_frames": 0})
        self.clip.SetLength.assert_not_called()

    def test_reports_a_refusal(self):
        self.clip.SetLength.return_value = "failure"
        with self.assertRaises(RuntimeError):
            avatar.set_clip_length({"clip_index": 0, "length_frames": 300})


class TestClearClips(_Base):
    """Removing every motion clip of an avatar leaves its transform keys alone."""

    def setUp(self):
        super().setUp()
        self.clips = [mock.MagicMock(name="clip%d" % i) for i in range(3)]
        self.skeleton = mock.MagicMock()
        self.skeleton.GetClipCount.side_effect = lambda: len(self.clips)
        self.skeleton.GetClip.side_effect = lambda index: self.clips[index]

        def delete(clip):
            self.clips.remove(clip)
            return "success"

        self.skeleton.DeleteClip.side_effect = delete
        self.avatar = mock.MagicMock()
        self.avatar.GetSkeletonComponent.return_value = self.skeleton
        patcher = mock.patch.object(avatar, "_avatar", return_value=self.avatar)
        patcher.start()
        self.addCleanup(patcher.stop)
        RLPy.RGlobal.RemoveAllAnimations.reset_mock()

    def test_deletes_every_clip(self):
        out = avatar.clear_clips({"avatar_name": "mio"})
        self.assertEqual((self.clips, out["deleted"]), ([], 3))

    def test_does_not_touch_transform_keys(self):
        avatar.clear_clips({"avatar_name": "mio"})
        RLPy.RGlobal.RemoveAllAnimations.assert_not_called()

    def test_stops_when_iclone_refuses(self):
        self.skeleton.DeleteClip.side_effect = lambda clip: "failure"
        with self.assertRaises(RuntimeError):
            avatar.clear_clips({"avatar_name": "mio"})


class TestSetPlayRange(_Base):
    def setUp(self):
        super().setUp()
        for call in (RLPy.RGlobal.SetStartTime, RLPy.RGlobal.SetEndTime):
            call.reset_mock()
            call.return_value = "success"

    def test_moves_only_the_mark_that_was_given(self):
        timeline.set_play_range({"end_frame": 4900})
        RLPy.RGlobal.SetEndTime.assert_called_once_with(_Time(4900))
        RLPy.RGlobal.SetStartTime.assert_not_called()

    def test_needs_at_least_one_mark(self):
        with self.assertRaises(ValueError):
            timeline.set_play_range({})

    def test_reports_a_refusal(self):
        RLPy.RGlobal.SetEndTime.return_value = "failure"
        with self.assertRaises(RuntimeError):
            timeline.set_play_range({"end_frame": 4900})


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
