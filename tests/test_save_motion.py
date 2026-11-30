import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.modules.setdefault("RLPy", mock.MagicMock())

from tools import project  # noqa: E402


class TestSaveMotion(unittest.TestCase):
    """The timeline motion of a frame range goes to a motion file, which export_fbx can then include
    (with no motion file, the FBX held only the pose of the current frame, 2026-11-30)."""

    def setUp(self):
        self.fake = mock.MagicMock()
        self.fake.ESaveFileType_Motion = 13
        self.fake.RFileIO.SaveFile.return_value = self.fake.RStatus.Success
        self.fake.RGlobal.GetFps.return_value.IndexedFrameTime.side_effect = lambda f: ("time", f)
        patcher = mock.patch.object(project, "RLPy", self.fake)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.obj = mock.MagicMock()
        self.obj.GetName.return_value = "LS_mio"
        finder = mock.patch.object(project, "find_by_name", return_value=self.obj)
        finder.start()
        self.addCleanup(finder.stop)
        self.path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mio.rlMotion")

    def test_saves_the_range_as_a_motion_file(self):
        out = project.save_motion({"name": "LS_mio", "path": self.path, "start_frame": 0, "end_frame": 474})
        setting = self.fake.RSaveFileSetting.return_value
        setting.SetSaveType.assert_called_once_with(13)
        setting.SetSaveRange.assert_called_once_with(("time", 0), ("time", 474))
        self.fake.RFileIO.SaveFile.assert_called_once_with(self.obj, setting, self.path)
        self.assertEqual(out["status"], "ok")

    def test_refuses_an_empty_range(self):
        with self.assertRaises(ValueError):
            project.save_motion({"name": "LS_mio", "path": self.path, "start_frame": 10, "end_frame": 10})
        self.fake.RFileIO.SaveFile.assert_not_called()

    def test_reports_a_failed_save(self):
        self.fake.RFileIO.SaveFile.return_value = "failure"
        with self.assertRaises(RuntimeError):
            project.save_motion({"name": "LS_mio", "path": self.path, "start_frame": 0, "end_frame": 60})
