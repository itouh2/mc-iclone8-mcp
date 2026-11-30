import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# The tool modules import RLPy, which exists only inside iClone.
sys.modules.setdefault("RLPy", mock.MagicMock())

from tools import avatar  # noqa: E402


def _bone(name, x, y, z):
    bone = mock.MagicMock()
    bone.GetName.return_value = name
    position = bone.WorldTransform.return_value.T.return_value
    position.x, position.y, position.z = x, y, z
    return bone


class TestBonePositions(unittest.TestCase):
    """Where a motion has carried the body: the root bone, not the bounding box (arms move that)."""

    def setUp(self):
        skeleton = mock.MagicMock()
        skeleton.GetRootBone.return_value = _bone("CC_Base_BoneRoot", 10.0, -20.0, 0.0)
        skeleton.GetSkinBones.return_value = [_bone("CC_Base_Hip", 11.0, -19.0, 95.0), _bone("CC_Base_Head", 12.0, -18.0, 170.0)]
        self.avatar = mock.MagicMock()
        self.avatar.GetName.return_value = "mio"
        self.avatar.GetSkeletonComponent.return_value = skeleton
        patcher = mock.patch.object(avatar, "_avatar", return_value=self.avatar)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_gives_the_root_bone_by_default(self):
        out = avatar.get_bone_positions({"avatar_name": "mio"})
        self.assertEqual(out["bones"], {"CC_Base_BoneRoot": {"x": 10.0, "y": -20.0, "z": 0.0}})

    def test_gives_the_named_skin_bones(self):
        out = avatar.get_bone_positions({"avatar_name": "mio", "bones": ["CC_Base_Hip"]})
        self.assertEqual(out["bones"], {"CC_Base_Hip": {"x": 11.0, "y": -19.0, "z": 95.0}})

    def test_says_which_bone_is_missing(self):
        with self.assertRaisesRegex(ValueError, "CC_Base_Tail"):
            avatar.get_bone_positions({"avatar_name": "mio", "bones": ["CC_Base_Tail"]})


if __name__ == "__main__":
    unittest.main()
