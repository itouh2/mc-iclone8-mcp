import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# The tool modules import RLPy, which exists only inside iClone.
sys.modules.setdefault("RLPy", mock.MagicMock())

from tools import avatar  # noqa: E402


class _Clip:
    """A clip with a few public methods and a private one."""

    def SetSpeed(self, speed):
        pass

    def SetTransitionRange(self, start, end):
        """SetTransitionRange(self, kTime) -> RStatus"""

    def _hidden(self):
        pass


class TestClipApi(unittest.TestCase):
    """Which methods the running iClone gives a motion clip (the Python docs list fewer than 8.x has)."""

    def setUp(self):
        skeleton = mock.MagicMock()
        skeleton.GetClipCount.return_value = 1
        skeleton.GetClip.return_value = _Clip()
        self.avatar = mock.MagicMock()
        self.avatar.GetName.return_value = "mio"
        self.avatar.GetSkeletonComponent.return_value = skeleton
        patcher = mock.patch.object(avatar, "_avatar", return_value=self.avatar)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_lists_the_public_methods_of_a_real_clip(self):
        out = avatar.get_clip_api({"avatar_name": "mio"})
        self.assertEqual(out["avatar"], "mio")
        self.assertIn("SetTransitionRange", out["methods"])
        self.assertIn("SetSpeed", out["methods"])
        self.assertNotIn("_hidden", out["methods"])

    def test_gives_the_docstrings_of_the_transition_methods(self):
        # SWIG writes the C++ signature into each method's docstring; that is how to learn the arguments.
        out = avatar.get_clip_api({"avatar_name": "mio"})
        self.assertEqual(out["docs"]["SetTransitionRange"], "SetTransitionRange(self, kTime) -> RStatus")
        self.assertNotIn("SetSpeed", out["docs"])

    def test_refuses_an_avatar_without_clips(self):
        self.avatar.GetSkeletonComponent.return_value.GetClipCount.return_value = 0
        with self.assertRaises(ValueError):
            avatar.get_clip_api({"avatar_name": "mio"})

    def test_is_registered(self):
        registry = {}
        avatar.register(registry)
        self.assertIn("get_clip_api", registry)


if __name__ == "__main__":
    unittest.main()
