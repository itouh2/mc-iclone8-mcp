import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# The tool modules import RLPy, which exists only inside iClone.
sys.modules.setdefault("RLPy", mock.MagicMock())

import RLPy  # noqa: E402
from tools import project  # noqa: E402


class TestLoadMotion(unittest.TestCase):
    """RFileIO.LoadMotion refuses .iMotionPlus files (seen in iClone 8.76); LoadFile with the object takes them."""

    def setUp(self):
        RLPy.RStatus.Success = "success"
        self.obj = mock.MagicMock()
        self.obj.GetName.return_value = "probe"
        RLPy.RGlobal.GetFps.return_value.IndexedFrameTime.side_effect = lambda frame: ("time", frame)
        for call in (RLPy.RFileIO.LoadMotion, RLPy.RFileIO.LoadFile):
            call.reset_mock()
            call.side_effect = None
        patches = [mock.patch.object(project, "find_by_name", return_value=self.obj),
                   mock.patch.object(project.os.path, "isfile", return_value=True)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        RLPy.RGlobal.GetFps.return_value.IndexedFrameTime.side_effect = None

    def test_uses_load_motion_when_it_works(self):
        RLPy.RFileIO.LoadMotion.return_value = "success"
        project.load_motion({"name": "probe", "path": "walk.rlMotion", "start_frame": 60})
        RLPy.RFileIO.LoadMotion.assert_called_once_with("walk.rlMotion", ("time", 60), self.obj)
        RLPy.RFileIO.LoadFile.assert_not_called()

    def test_falls_back_to_load_file_on_the_object_at_that_frame(self):
        RLPy.RFileIO.LoadMotion.return_value = "failure"
        RLPy.RFileIO.LoadFile.return_value = "success"
        out = project.load_motion({"name": "probe", "path": "talk.iMotionPlus", "start_frame": 60})
        RLPy.RFileIO.LoadFile.assert_called_once_with("talk.iMotionPlus", True, self.obj, ("time", 60))
        self.assertEqual(out["status"], "ok")

    def test_reports_when_neither_works(self):
        RLPy.RFileIO.LoadMotion.return_value = "failure"
        RLPy.RFileIO.LoadFile.return_value = "failure"
        with self.assertRaises(RuntimeError):
            project.load_motion({"name": "probe", "path": "talk.iMotionPlus"})


if __name__ == "__main__":
    unittest.main()
