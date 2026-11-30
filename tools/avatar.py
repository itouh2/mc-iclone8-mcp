import RLPy
from tools.common import rl_string


def _avatar(name=None):
    if name:
        avatar = RLPy.RScene.FindObject(RLPy.EObjectType_Avatar, name)
        if avatar is None:
            raise ValueError("Avatar not found: %s" % name)
        return avatar
    avatars = RLPy.RScene.FindObjects(RLPy.EObjectType_Avatar)
    if not avatars:
        raise ValueError("No avatar in scene")
    return avatars[0]


def get_skin_bones(args):
    avatar = _avatar(args.get("avatar_name"))
    skeleton = avatar.GetSkeletonComponent()
    if skeleton is None:
        raise RuntimeError("Avatar has no skeleton component")
    bones = skeleton.GetSkinBones()
    return {
        "avatar": avatar.GetName(),
        "bone_count": len(bones),
        "bones": [{"name": bone.GetName()} for bone in bones],
    }


def get_bone_positions(args):
    """World positions of bones: the root bone by default, or the named skin bones."""
    avatar = _avatar(args.get("avatar_name"))
    skeleton = avatar.GetSkeletonComponent()
    if skeleton is None:
        raise RuntimeError("Avatar has no skeleton component")
    names = args.get("bones")
    if names:
        found = {bone.GetName(): bone for bone in skeleton.GetSkinBones()}
        missing = [name for name in names if name not in found]
        if missing:
            raise ValueError("Bones not found: %s" % ", ".join(missing))
        bones = [found[name] for name in names]
    else:
        bones = [skeleton.GetRootBone()]
    out = {}
    for bone in bones:
        position = bone.WorldTransform().T()
        out[bone.GetName()] = {"x": position.x, "y": position.y, "z": position.z}
    return {"avatar": avatar.GetName(), "bones": out}


def get_avatar_info(args):
    """Give an agent a compact, non-destructive view of an avatar's capabilities."""
    avatar = _avatar(args.get("avatar_name"))
    skeleton = avatar.GetSkeletonComponent()
    clips = skeleton.GetClipCount() if skeleton is not None else 0
    bones = len(skeleton.GetSkinBones()) if skeleton is not None else 0
    return {
        "avatar": avatar.GetName(),
        "id": avatar.GetID(),
        "has_skeleton": skeleton is not None,
        "skin_bone_count": bones,
        "clip_count": clips,
        "mesh_count": len(avatar.GetMeshNames()),
    }


def get_avatar_capabilities(args):
    """Report which optional iClone 8 avatar components are available on an asset."""
    avatar = _avatar(args.get("avatar_name"))
    components = {
        "skeleton": "GetSkeletonComponent",
        "face": "GetFaceComponent",
        "viseme": "GetVisemeComponent",
        "morph": "GetMorphComponent",
        "material": "GetMaterialComponent",
        "hik_effector": "GetHikEffectorComponent",
        "physics": "GetPhysicsComponent",
    }
    available = {}
    for name, method_name in components.items():
        method = getattr(avatar, method_name, None)
        available[name] = bool(method and method() is not None)
    return {"avatar": avatar.GetName(), "components": available}


def get_animation_clips(args):
    avatar = _avatar(args.get("avatar_name"))
    skeleton = avatar.GetSkeletonComponent()
    if skeleton is None:
        raise RuntimeError("Avatar has no skeleton component")
    clips = []
    fps = RLPy.RGlobal.GetFps()
    for index in range(skeleton.GetClipCount()):
        clip = skeleton.GetClip(index)
        clips.append({
            "index": index,
            "type": rl_string(clip.GetType()),
            "speed": clip.GetSpeed(),
            "loop_count": clip.GetLoopCount(),
            # Where the clip sits on the timeline, and how long one pass of its source motion is.
            "start_frame": fps.GetFrameIndex(clip.ClipTimeToSceneTime(fps.IndexedFrameTime(0))),
            "length_frames": fps.GetFrameIndex(clip.GetLength()),
            "source_length_frames": fps.GetFrameIndex(clip.GetClipLength()),
            "transition": _transition(clip, fps),
        })
    return {"avatar": avatar.GetName(), "clip_count": len(clips), "clips": clips}


def _transition(clip, fps):
    """How the clip blends in from the one before it, where iClone gives that (8.76 does, though the
    Python docs do not list it); None where it does not."""
    if not hasattr(clip, "GetTransitionRange"):
        return None
    # Type and strength take bFadeIn: True for the start of the clip, False for its end (8.76).
    # GetTransitionRange takes no argument and returns an RTime.
    return {
        "range_frames": fps.GetFrameIndex(clip.GetTransitionRange()),
        # GetTransitionData returns a TimeVector, which the manual's four triangles look like.
        "data_frames": [fps.GetFrameIndex(time) for time in clip.GetTransitionData()],
        "in": {"type": str(clip.GetTransitionType(True)), "strength": clip.GetTransitionStrength(True)},
        "out": {"type": str(clip.GetTransitionType(False)), "strength": clip.GetTransitionStrength(False)},
    }


def set_clip_transition(args):
    """Blend into the clip from the one before it over range_frames (0 is a hard cut, which is what
    iClone 8.76 gives clips loaded from Python).

    iClone stores the values and shows them on the timeline, but does not rebuild the blended motion:
    the pose at the cut stays as it was until a transition triangle of that cut is dragged on the
    timeline (which also rebuilds the cuts next to it). Telling iClone the motion changed
    (ObjectModified), BeginAction/EndAction, RIAvatar.Update, setting speed or length again and
    playing did not rebuild it (2026-11-30)."""
    avatar = _avatar(args.get("avatar_name"))
    skeleton = avatar.GetSkeletonComponent()
    if skeleton is None:
        raise RuntimeError("Avatar has no skeleton component")
    index = args["clip_index"]
    if index < 0 or index >= skeleton.GetClipCount():
        raise ValueError("clip_index is outside the available clips")
    frames = int(args["range_frames"])
    if frames < 0:
        raise ValueError("range_frames must be 0 or more")
    kind = args.get("type")
    names = {"linear": "Linear", "step": "Step", "ease_in": "Ease_In", "ease_out": "Ease_Out", "ease_in_out": "Ease_In_Out"}
    if kind is not None and kind not in names:
        raise ValueError("Unsupported transition type: %s" % kind)
    clip = skeleton.GetClip(index)
    result = clip.SetTransitionRange(RLPy.RGlobal.GetFps().IndexedFrameTime(frames))
    if result != RLPy.RStatus.Success:
        raise RuntimeError("iClone could not set the clip transition")
    out = {"status": "ok", "avatar": avatar.GetName(), "clip_index": index, "range_frames": frames}
    if index > 0 and args.get("with_previous", True):
        # The blend needs the clip before to fade out too: TransitionData[3], negative (found by
        # dragging the triangles on the timeline, 2026-11-30). The fade-in alone did not change the pose.
        previous = skeleton.GetClip(index - 1)
        data = previous.GetTransitionData()
        data[3] = RLPy.RGlobal.GetFps().IndexedFrameTime(-frames)
        if previous.SetTransitionData(data) != RLPy.RStatus.Success:
            raise RuntimeError("iClone could not set the fade-out of the clip before")
        out["previous_fade_out_frames"] = frames
    if kind is not None:
        # SetTransitionType(bFadeIn, eTransitionType, fTransitionStrength); True = the blend in.
        strength = float(args.get("strength", 50))
        result = clip.SetTransitionType(True, getattr(RLPy, "ETransitionType_" + names[kind]), strength)
        if result != RLPy.RStatus.Success:
            raise RuntimeError("iClone could not set the clip transition type")
        out.update(type=kind, strength=strength)
    return out


def get_clip_api(args):
    """The public methods of the avatar's first motion clip in the running iClone, to find out what
    the Python API can do with clips (transitions, alignment) beyond what the docs list."""
    avatar = _avatar(args.get("avatar_name"))
    skeleton = avatar.GetSkeletonComponent()
    if skeleton is None or skeleton.GetClipCount() < 1:
        raise ValueError("The avatar has no motion clip to inspect")
    clip = skeleton.GetClip(0)
    methods = sorted(name for name in dir(clip) if not name.startswith("_"))
    # SWIG writes the C++ signature into each docstring: the only place the arguments are told.
    docs = {name: (getattr(clip, name).__doc__ or "").strip() for name in methods
            if any(word in name for word in ("Transition", "StartOffset", "Speed"))}
    return {"avatar": avatar.GetName(), "methods": methods, "docs": {k: v for k, v in docs.items() if v}}


def set_clip_speed(args):
    avatar = _avatar(args.get("avatar_name"))
    skeleton = avatar.GetSkeletonComponent()
    if skeleton is None:
        raise RuntimeError("Avatar has no skeleton component")
    index = args["clip_index"]
    if index < 0 or index >= skeleton.GetClipCount():
        raise ValueError("clip_index is outside the available clips")
    speed = float(args["speed"])
    if speed <= 0:
        raise ValueError("speed must be greater than zero")
    result = skeleton.GetClip(index).SetSpeed(speed)
    if result != RLPy.RStatus.Success:
        raise RuntimeError("iClone could not set clip speed")
    return {"status": "ok", "avatar": avatar.GetName(), "clip_index": index, "speed": speed}


def set_clip_length(args):
    """Make a clip end sooner (or later) on the timeline, e.g. to make room for the next motion."""
    avatar = _avatar(args.get("avatar_name"))
    skeleton = avatar.GetSkeletonComponent()
    if skeleton is None:
        raise RuntimeError("Avatar has no skeleton component")
    index = args["clip_index"]
    if index < 0 or index >= skeleton.GetClipCount():
        raise ValueError("clip_index is outside the available clips")
    frames = int(args["length_frames"])
    if frames < 1:
        raise ValueError("length_frames must be at least 1")
    result = skeleton.GetClip(index).SetLength(RLPy.RGlobal.GetFps().IndexedFrameTime(frames))
    if result != RLPy.RStatus.Success:
        raise RuntimeError("iClone could not change the clip length")
    return {"status": "ok", "avatar": avatar.GetName(), "clip_index": index, "length_frames": frames}


def _skeleton(args):
    person = _avatar(args.get("avatar_name"))
    skeleton = person.GetSkeletonComponent()
    if skeleton is None:
        raise RuntimeError("Avatar has no skeleton component")
    return person, skeleton


def break_clip(args):
    """Split the clip under a frame in two at that frame."""
    person, skeleton = _skeleton(args)
    frame = int(args["frame"])
    if skeleton.BreakClip(RLPy.RGlobal.GetFps().IndexedFrameTime(frame)) != RLPy.RStatus.Success:
        raise RuntimeError("iClone could not break a clip at frame %d" % frame)
    return {"status": "ok", "avatar": person.GetName(), "frame": frame, "clip_count": skeleton.GetClipCount()}


def delete_clip(args):
    """Delete one motion clip of an avatar (get_animation_clips gives the indices)."""
    person, skeleton = _skeleton(args)
    index = int(args["clip_index"])
    if index < 0 or index >= skeleton.GetClipCount():
        raise ValueError("clip_index is outside the available clips")
    if skeleton.DeleteClip(skeleton.GetClip(index)) != RLPy.RStatus.Success:
        raise RuntimeError("iClone could not delete the clip")
    return {"status": "ok", "avatar": person.GetName(), "clip_index": index, "clip_count": skeleton.GetClipCount()}


def clear_clips(args):
    """Delete every motion clip of an avatar. Transform keys (where it stands) stay."""
    avatar = _avatar(args.get("avatar_name"))
    skeleton = avatar.GetSkeletonComponent()
    if skeleton is None:
        raise RuntimeError("Avatar has no skeleton component")
    deleted = 0
    while skeleton.GetClipCount() > 0:
        if skeleton.DeleteClip(skeleton.GetClip(0)) != RLPy.RStatus.Success:
            raise RuntimeError("iClone could not delete a clip (%d deleted before)" % deleted)
        deleted += 1
    return {"status": "ok", "avatar": avatar.GetName(), "deleted": deleted}


def set_clip_loop_count(args):
    avatar = _avatar(args.get("avatar_name"))
    skeleton = avatar.GetSkeletonComponent()
    if skeleton is None:
        raise RuntimeError("Avatar has no skeleton component")
    index = args["clip_index"]
    if index < 0 or index >= skeleton.GetClipCount():
        raise ValueError("clip_index is outside the available clips")
    loop_count = int(args["loop_count"])
    if loop_count < 0:
        raise ValueError("loop_count must be zero or greater")
    clip = skeleton.GetClip(index)
    if not hasattr(clip, "SetLoopCount"):
        # iClone 8.76: RIClip has GetLoopCount only, and SetLength makes the clip longer without looping it.
        raise RuntimeError("This iClone cannot set a clip's loop count from Python. "
                           "To repeat a motion, load the motion again at the frame where the clip ends.")
    result = clip.SetLoopCount(loop_count)
    if result != RLPy.RStatus.Success:
        raise RuntimeError("iClone could not set clip loop count")
    return {"status": "ok", "avatar": avatar.GetName(), "clip_index": index, "loop_count": loop_count}


def register(registry):
    registry["get_avatar_info"] = {"handler": get_avatar_info, "main_thread": True, "description": "Retourne les informations essentielles d’un avatar : squelette, clips et meshes.", "inputSchema": {"type": "object", "properties": {"avatar_name": {"type": "string"}}}}
    registry["get_avatar_capabilities"] = {"handler": get_avatar_capabilities, "main_thread": True, "description": "Indique les composants réellement disponibles sur l’avatar : squelette, face, visème, morph, matériau, HIK et physique.", "inputSchema": {"type": "object", "properties": {"avatar_name": {"type": "string"}}}}
    registry["get_bone_positions"] = {"handler": get_bone_positions, "main_thread": True, "description": "Positions monde des os : l’os racine par défaut, ou les os nommés.", "inputSchema": {"type": "object", "properties": {"avatar_name": {"type": "string"}, "bones": {"type": "array", "items": {"type": "string"}}}}}
    registry["get_skin_bones"] = {"handler": get_skin_bones, "main_thread": True, "description": "Liste les os de skin d’un avatar iClone 8. Les anciens motion bones d’iClone 7 ne sont pas utilisés.", "inputSchema": {"type": "object", "properties": {"avatar_name": {"type": "string"}}}}
    registry["get_animation_clips"] = {"handler": get_animation_clips, "main_thread": True, "description": "Liste les clips d’animation de l’avatar et leurs paramètres de lecture.", "inputSchema": {"type": "object", "properties": {"avatar_name": {"type": "string"}}}}
    registry["set_clip_transition"] = {"handler": set_clip_transition, "main_thread": True, "description": "Règle la transition (fondu depuis le clip précédent) d'un clip d'animation, en frames (0 = coupure nette).", "inputSchema": {"type": "object", "properties": {"avatar_name": {"type": "string"}, "clip_index": {"type": "integer", "minimum": 0}, "range_frames": {"type": "integer", "minimum": 0}, "type": {"type": "string", "enum": ["linear", "step", "ease_in", "ease_out", "ease_in_out"]}, "strength": {"type": "number", "minimum": 0, "maximum": 100}, "with_previous": {"type": "boolean", "description": "Fondu sortant du clip précédent sur la même durée (par défaut true ; sans lui la transition n'a pas d'effet)"}}, "required": ["avatar_name", "clip_index", "range_frames"]}}
    registry["get_clip_api"] = {"handler": get_clip_api, "main_thread": True, "description": "Liste les méthodes disponibles sur un clip d'animation de l'avatar (diagnostic, sans modifier la scène).", "inputSchema": {"type": "object", "properties": {"avatar_name": {"type": "string"}}, "required": ["avatar_name"]}}
    registry["set_clip_speed"] = {"handler": set_clip_speed, "main_thread": True, "description": "Change la vitesse d’un clip d’animation existant.", "inputSchema": {"type": "object", "properties": {"avatar_name": {"type": "string"}, "clip_index": {"type": "integer", "minimum": 0}, "speed": {"type": "number", "exclusiveMinimum": 0}}, "required": ["clip_index", "speed"]}}
    registry["set_clip_length"] = {"handler": set_clip_length, "main_thread": True, "description": "Change la durée d’un clip d’animation sur la timeline (frames), par exemple pour laisser la place au clip suivant.", "inputSchema": {"type": "object", "properties": {"avatar_name": {"type": "string"}, "clip_index": {"type": "integer", "minimum": 0}, "length_frames": {"type": "integer", "minimum": 1}}, "required": ["clip_index", "length_frames"]}}
    registry["clear_clips"] = {"handler": clear_clips, "main_thread": True, "description": "Supprime tous les clips de mouvement d’un avatar (les clés de transformation restent).", "inputSchema": {"type": "object", "properties": {"avatar_name": {"type": "string"}}}}
    registry["break_clip"] = {"handler": break_clip, "main_thread": True, "description": "Coupe en deux le clip de mouvement sous une frame.", "inputSchema": {"type": "object", "properties": {"avatar_name": {"type": "string"}, "frame": {"type": "integer", "minimum": 0}}, "required": ["avatar_name", "frame"]}}
    registry["delete_clip"] = {"handler": delete_clip, "main_thread": True, "description": "Supprime un clip de mouvement d'un avatar (index de get_animation_clips).", "inputSchema": {"type": "object", "properties": {"avatar_name": {"type": "string"}, "clip_index": {"type": "integer", "minimum": 0}}, "required": ["avatar_name", "clip_index"]}}
    registry["set_clip_loop_count"] = {"handler": set_clip_loop_count, "main_thread": True, "description": "Règle le nombre de boucles d’un clip d’animation existant (0 ou plus).", "inputSchema": {"type": "object", "properties": {"avatar_name": {"type": "string"}, "clip_index": {"type": "integer", "minimum": 0}, "loop_count": {"type": "integer", "minimum": 0}}, "required": ["clip_index", "loop_count"]}}
