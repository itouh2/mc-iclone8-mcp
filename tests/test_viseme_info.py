import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# The tool modules import RLPy, which exists only inside iClone.
sys.modules.setdefault("RLPy", mock.MagicMock())

import RLPy  # noqa: E402
from tools import facial  # noqa: E402


class TestVisemeClips(unittest.TestCase):
    """Where each lip-sync clip sits, so a caller can see doubled or leftover clips."""

    def setUp(self):
        fps = RLPy.RGlobal.GetFps.return_value
        fps.GetFrameIndex.side_effect = lambda time: time
        fps.IndexedFrameTime.side_effect = lambda frame: frame
        clips = []
        for start, length in ((474, 165), (639, 246)):
            clip = mock.MagicMock()
            clip.ClipTimeToSceneTime.side_effect = lambda t, s=start: s + t
            clip.GetLength.return_value = length
            clips.append(clip)
        self.viseme = mock.MagicMock()
        self.viseme.GetClipCount.return_value = len(clips)
        self.viseme.GetClip.side_effect = lambda index: clips[index]
        self.viseme.GetVisemeKeys.return_value = [object()] * 42
        self.avatar = mock.MagicMock()
        patcher = mock.patch.object(facial, "_viseme", return_value=(self.avatar, self.viseme))
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        fps = RLPy.RGlobal.GetFps.return_value
        fps.GetFrameIndex.side_effect = None
        fps.IndexedFrameTime.side_effect = None

    def test_lists_where_each_clip_sits(self):
        out = facial.get_viseme_info({})
        self.assertEqual(out["clips"], [{"index": 0, "start_frame": 474, "length_frames": 165},
                                        {"index": 1, "start_frame": 639, "length_frames": 246}])

    def test_counts_the_keys(self):
        self.assertEqual(facial.get_viseme_info({})["key_count"], 42)


if __name__ == "__main__":
    unittest.main()
