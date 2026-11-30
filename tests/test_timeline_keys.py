import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# The tool modules import RLPy, which exists only inside iClone.
sys.modules.setdefault("RLPy", mock.MagicMock())

import RLPy  # noqa: E402
from tools import timeline, transform  # noqa: E402


class TestSetProjectLength(unittest.TestCase):
    def setUp(self):
        RLPy.RStatus.Success = "success"
        RLPy.RGlobal.SetProjectLength.reset_mock()
        RLPy.RGlobal.SetProjectLength.return_value = "success"
        self.fps = RLPy.RGlobal.GetFps.return_value
        self.fps.IndexedFrameTime.side_effect = lambda frame: ("time", frame)
        self.fps.GetFrameIndex.return_value = 0             # the play range is not what these tests are about

    def tearDown(self):
        self.fps.IndexedFrameTime.side_effect = None
        self.fps.GetFrameIndex.return_value = mock.MagicMock()

    def test_sets_the_length_in_frames(self):
        timeline.set_project_length({"frames": 4900})
        RLPy.RGlobal.SetProjectLength.assert_called_once_with(("time", 4900))

    def test_reports_a_refusal(self):
        RLPy.RGlobal.SetProjectLength.return_value = "failure"
        with self.assertRaises(RuntimeError):
            timeline.set_project_length({"frames": 4900})

    def test_rejects_a_length_without_frames(self):
        for frames in (0, -5):
            with self.assertRaises(ValueError):
                timeline.set_project_length({"frames": frames})
        RLPy.RGlobal.SetProjectLength.assert_not_called()


class TestSetTransformAtFrame(unittest.TestCase):
    """Blocking a scene means keys at many frames; moving the playhead for each one is slow and visible."""

    def setUp(self):
        self.obj = mock.MagicMock()
        self.control = self.obj.GetControl.return_value
        self.fps = RLPy.RGlobal.GetFps.return_value
        self.fps.IndexedFrameTime.side_effect = lambda frame: ("time", frame)
        RLPy.RGlobal.GetTime.return_value = "now"

    def tearDown(self):
        self.fps.IndexedFrameTime.side_effect = None

    def call(self, **args):
        with mock.patch.object(transform, "find_by_name", return_value=self.obj):
            transform.set_transform(dict(name="box", position={"x": 1}, **args))
        return self.control.SetValue.call_args[0][0]

    def test_keys_the_given_frame(self):
        self.assertEqual(self.call(frame=120), ("time", 120))

    def test_keys_the_playhead_when_no_frame_is_given(self):
        self.assertEqual(self.call(), "now")


if __name__ == "__main__":
    unittest.main()
