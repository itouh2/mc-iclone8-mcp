import RLPy

from tools.objects import _SEARCH_TYPES


def _frame(time, fps):
    return fps.GetFrameIndex(time)


def _time(frame, fps):
    return fps.IndexedFrameTime(frame)


def _fps_value(fps):
    return fps.ToFloat()


def get_timeline(_args):
    fps = RLPy.RGlobal.GetFps()
    current, start, end = RLPy.RGlobal.GetTime(), RLPy.RGlobal.GetStartTime(), RLPy.RGlobal.GetEndTime()
    return {
        "fps": _fps_value(fps),
        "playing": RLPy.RGlobal.IsPlaying(),
        "current_frame": _frame(current, fps),
        "start_frame": _frame(start, fps),
        "end_frame": _frame(end, fps),
    }


def set_timeline(args):
    if "frame" in args:
        target = _time(args["frame"], RLPy.RGlobal.GetFps())
    elif "milliseconds" in args:
        target = RLPy.RTime(args["milliseconds"])
    else:
        raise ValueError("frame or milliseconds is required")
    result = RLPy.RGlobal.SetTime(target)
    if result != RLPy.RStatus.Success:
        raise RuntimeError("iClone could not change timeline position")
    return get_timeline({})


def set_project_length(args):
    frames = int(args["frames"])
    if frames < 1:
        raise ValueError("frames must be at least 1")
    fps = RLPy.RGlobal.GetFps()
    # A play range that reached the old end follows the new one; a shorter range the user set stays.
    range_was_full = _frame(RLPy.RGlobal.GetEndTime(), fps) >= _frame(RLPy.RGlobal.GetProjectLength(), fps) - 1
    if RLPy.RGlobal.SetProjectLength(_time(frames, fps)) != RLPy.RStatus.Success:
        raise RuntimeError("iClone could not change the project length")
    if range_was_full:
        RLPy.RGlobal.SetEndTime(_time(frames, fps))
    return get_timeline({})


def set_play_range(args):
    fps = RLPy.RGlobal.GetFps()
    if "start_frame" not in args and "end_frame" not in args:
        raise ValueError("start_frame or end_frame is required")
    for key, setter in (("start_frame", RLPy.RGlobal.SetStartTime), ("end_frame", RLPy.RGlobal.SetEndTime)):
        if key in args and setter(_time(int(args[key]), fps)) != RLPy.RStatus.Success:
            raise RuntimeError("iClone could not change the play range (%s)" % key)
    return get_timeline({})


def play(args):
    fps = RLPy.RGlobal.GetFps()
    start = _time(args.get("start_frame", _frame(RLPy.RGlobal.GetStartTime(), fps)), fps)
    end = _time(args.get("end_frame", _frame(RLPy.RGlobal.GetEndTime(), fps)), fps)
    RLPy.RGlobal.Play(start, end)
    return {"status": "ok"}


def pause(_args):
    RLPy.RGlobal.Pause()
    return get_timeline({})


def stop(_args):
    RLPy.RGlobal.Stop()
    return get_timeline({})


def clear_scene_animations(args):
    if args.get("confirm") != "DELETE_ALL_SCENE_ANIMATIONS":
        raise ValueError("confirm must be DELETE_ALL_SCENE_ANIMATIONS")
    RLPy.RGlobal.Stop()
    objects, seen, failed = [], set(), []
    for object_type in _SEARCH_TYPES:
        for obj in RLPy.RScene.FindObjects(object_type):
            if obj.GetID() in seen:
                continue
            seen.add(obj.GetID())
            if RLPy.RGlobal.RemoveAllAnimations(obj) == RLPy.RStatus.Success:
                objects.append(obj.GetName())
            else:
                failed.append(obj.GetName())
    RLPy.RGlobal.SetTime(RLPy.RGlobal.GetStartTime())
    return {"status": "ok", "cleared_objects": objects, "failed_objects": failed}


def register(registry):
    registry["get_timeline"] = {"handler": get_timeline, "main_thread": True, "description": "Retourne FPS, lecture et bornes de la timeline.", "inputSchema": {"type": "object", "properties": {}}}
    registry["set_timeline"] = {"handler": set_timeline, "main_thread": True, "description": "Place la tête de lecture par frame ou millisecondes.", "inputSchema": {"type": "object", "properties": {"frame": {"type": "integer"}, "milliseconds": {"type": "integer"}}}}
    registry["set_project_length"] = {"handler": set_project_length, "main_thread": True, "description": "Règle la durée du projet en frames.", "inputSchema": {"type": "object", "properties": {"frames": {"type": "integer", "minimum": 1}}, "required": ["frames"]}}
    registry["set_play_range"] = {"handler": set_play_range, "main_thread": True, "description": "Place les marques de début et de fin de lecture (frames).", "inputSchema": {"type": "object", "properties": {"start_frame": {"type": "integer", "minimum": 0}, "end_frame": {"type": "integer", "minimum": 0}}}}
    registry["play_timeline"] = {"handler": play, "main_thread": True, "description": "Lance la lecture de la timeline.", "inputSchema": {"type": "object", "properties": {"start_frame": {"type": "integer"}, "end_frame": {"type": "integer"}}}}
    registry["pause_timeline"] = {"handler": pause, "main_thread": True, "description": "Met la timeline en pause.", "inputSchema": {"type": "object", "properties": {}}}
    registry["stop_timeline"] = {"handler": stop, "main_thread": True, "description": "Arrête la timeline.", "inputSchema": {"type": "object", "properties": {}}}
    registry["clear_scene_animations"] = {"handler": clear_scene_animations, "main_thread": True, "description": "Supprime toutes les animations des objets pris en charge dans la scène. Action destructive.", "inputSchema": {"type": "object", "properties": {"confirm": {"type": "string", "enum": ["DELETE_ALL_SCENE_ANIMATIONS"]}}, "required": ["confirm"]}}
