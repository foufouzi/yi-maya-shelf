"""
Camera Gate Controls for Maya 2025.

Controls Film Gate, Resolution Gate, and Gate Mask display flags on the
currently focused model panel. A camera transform or camera shape must be
selected as a safety check. The tool does not change the panel's active camera.

Usage:
    import importlib
    import camera_gate
    importlib.reload(camera_gate)
    camera_gate.get_camera_gate_display()
    camera_gate.set_camera_gate_display(film_gate=True, resolution_gate=True)
    camera_gate.toggle_camera_gate_display("gate_mask")
    camera_gate.show_camera_gate_ui()
"""

import maya.cmds as cmds

WINDOW_NAME = "cameraGateControlsWin"
GATE_FLAGS = {
    "film_gate": "displayFilmGate",
    "resolution_gate": "displayResolution",
    "gate_mask": "displayGateMask",
}
GATE_LABELS = {
    "film_gate": "Film Gate",
    "resolution_gate": "Resolution Gate",
    "gate_mask": "Gate Mask",
}


def _resolve_cameras(objects=None):
    """Return unique camera shape paths from explicit objects or selection."""
    if objects is None:
        targets = cmds.ls(selection=True, long=True) or []
        if not targets:
            cmds.warning("Select a camera transform or camera shape first")
            return []
    else:
        if isinstance(objects, str):
            objects = [objects]
        targets = []
        for item in objects:
            matches = cmds.ls(item, long=True) or []
            if not matches:
                cmds.warning("Object not found: {}".format(item))
            targets.extend(matches)

    cameras = []
    for node in targets:
        if cmds.objectType(node) == "camera":
            shapes = [node]
        else:
            shapes = cmds.listRelatives(
                node, shapes=True, type="camera", fullPath=True) or []
        for shape in shapes:
            if shape not in cameras:
                cameras.append(shape)
        if not shapes:
            cmds.warning("{} is not a camera transform or camera shape".format(node))
    return cameras


def _resolve_model_panel(panel=None):
    """Return the explicit panel or the currently focused model panel."""
    candidate = panel or cmds.getPanel(withFocus=True)
    if not candidate:
        cmds.warning("Focus a model panel before changing camera gate display")
        return None
    try:
        panel_type = cmds.getPanel(typeOf=candidate)
    except RuntimeError:
        panel_type = None
    if panel_type != "modelPanel":
        cmds.warning("The focused panel is not a model panel: {}".format(candidate))
        return None
    return candidate


def get_camera_gate_display(objects=None, panel=None, verbose=True):
    """Read gate display flags from the focused model panel.

    Args:
        objects: Camera transform or shape name/list; None uses selection.
        panel: Model panel name; None uses the currently focused panel.
        verbose: Print the selected camera, panel camera, and gate states.

    Returns:
        A dictionary of camera paths, panel name, panel camera, and gate states;
        None if no valid camera or model panel is available.
    """
    cameras = _resolve_cameras(objects)
    if not cameras:
        return None
    model_panel = _resolve_model_panel(panel)
    if not model_panel:
        return None

    try:
        panel_camera = cmds.modelEditor(model_panel, query=True, camera=True)
        gates = {
            key: bool(cmds.modelEditor(model_panel, query=True, **{flag: True}))
            for key, flag in GATE_FLAGS.items()
        }
    except (RuntimeError, TypeError) as error:
        cmds.warning("Could not query gate display on {}: {}".format(
            model_panel, error))
        return None

    result = {
        "cameras": cameras,
        "panel": model_panel,
        "panel_camera": panel_camera,
        "gates": gates,
    }
    if verbose:
        print("[info] Selected camera(s): {}".format(", ".join(cameras)))
        print("[info] Model panel: {} (viewing {})".format(
            model_panel, panel_camera))
        for key, enabled in gates.items():
            print("[ok] {}: {}".format(
                GATE_LABELS[key], "on" if enabled else "off"))
    return result


def set_camera_gate_display(film_gate=None, resolution_gate=None,
                            gate_mask=None, objects=None, panel=None,
                            verbose=True):
    """Set one or more gate display flags on the focused model panel.

    Args:
        film_gate: True/False to set Film Gate; None leaves it unchanged.
        resolution_gate: True/False to set Resolution Gate; None leaves unchanged.
        gate_mask: True/False to set Gate Mask; None leaves it unchanged.
        objects: Camera transform or shape name/list; None uses selection.
        panel: Model panel name; None uses the currently focused panel.
        verbose: Print each flag change.

    Gate flags belong to a model panel, not the camera node. The selected camera
    is validated for safety, but this function does not switch the panel camera.
    """
    cameras = _resolve_cameras(objects)
    if not cameras:
        return False
    model_panel = _resolve_model_panel(panel)
    if not model_panel:
        return False

    values = {
        "film_gate": film_gate,
        "resolution_gate": resolution_gate,
        "gate_mask": gate_mask,
    }
    updates = {key: value for key, value in values.items() if value is not None}
    if not updates:
        cmds.warning("Specify at least one gate flag to change")
        return False
    for key, value in updates.items():
        if not isinstance(value, bool):
            cmds.warning("{} must be True or False".format(GATE_LABELS[key]))
            return False

    try:
        for key, value in updates.items():
            cmds.modelEditor(model_panel, edit=True,
                             **{GATE_FLAGS[key]: value})
            if verbose:
                print("[ok] {} set to {} on {}".format(
                    GATE_LABELS[key], "on" if value else "off", model_panel))
    except (RuntimeError, TypeError) as error:
        cmds.warning("Could not set gate display on {}: {}".format(
            model_panel, error))
        return False
    return True


def toggle_camera_gate_display(gate, objects=None, panel=None, verbose=True):
    """Toggle one gate flag: film_gate, resolution_gate, or gate_mask."""
    if gate not in GATE_FLAGS:
        cmds.warning("Unknown gate '{}'. Use: {}".format(
            gate, ", ".join(sorted(GATE_FLAGS))))
        return False
    state = get_camera_gate_display(objects=objects, panel=panel, verbose=False)
    if state is None:
        return False
    new_value = not state["gates"][gate]
    return set_camera_gate_display(
        objects=state["cameras"], panel=state["panel"],
        verbose=verbose, **{gate: new_value})


def show_camera_gate_ui():
    """Open a compact UI for the focused model panel's gate display flags."""
    if cmds.window(WINDOW_NAME, exists=True):
        cmds.deleteUI(WINDOW_NAME)

    window = cmds.window(
        WINDOW_NAME, title="Camera Gate Controls", widthHeight=(310, 190),
        sizeable=False)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=8,
                      columnOffset=("both", 10))
    cmds.text(label="Selected camera is a safety check only.", align="left")
    cmds.text(label="Gate display settings apply to the focused model panel.",
              align="left")
    cmds.separator(height=8, style="in")

    controls = {}
    state = get_camera_gate_display(verbose=False)
    initial = state["gates"] if state else {
        "film_gate": False,
        "resolution_gate": False,
        "gate_mask": False,
    }
    for key in GATE_FLAGS:
        controls[key] = cmds.checkBox(
            label=GATE_LABELS[key], value=initial[key], align="left")

    def _refresh(*_):
        current = get_camera_gate_display(verbose=False)
        if current is None:
            return
        for key, control in controls.items():
            cmds.checkBox(control, edit=True, value=current["gates"][key])

    def _apply(*_):
        values = {
            key: cmds.checkBox(control, query=True, value=True)
            for key, control in controls.items()
        }
        set_camera_gate_display(**values)

    cmds.separator(height=6, style="none")
    cmds.rowLayout(numberOfColumns=2, columnWidth2=(140, 140),
                   columnAttach2=("both", "both"))
    cmds.button(label="Apply to Focused Panel", height=30, command=_apply)
    cmds.button(label="Refresh", height=30, command=_refresh)
    cmds.setParent("..")
    cmds.showWindow(window)
    return window


if __name__ == "__main__":
    show_camera_gate_ui()
