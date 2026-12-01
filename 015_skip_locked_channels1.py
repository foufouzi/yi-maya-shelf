"""Graph Editor: skip locked channels.

When enabled, every selection made in the Graph Editor outliner is filtered so
that locked channels are removed from the curve view. A channel is treated as
locked when either:
  1. the attribute itself is locked (Channel Box > Lock Selected), or
  2. the animCurve driving it is locked (node lock or keyTimeValue lock).

Selecting an object row is expanded into its unlocked keyable channels, so the
locked curves of that object are no longer displayed.
"""

import maya.cmds as cmds

_STATE = {"enabled": False, "busy": False, "previous_cmd": {}}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _graph_outliners():
    """Return outlinerEditor names of all Graph Editor panels."""
    editors = []
    for panel in cmds.getPanel(scriptType="graphEditor") or []:
        editor = panel + "OutlineEd"
        if cmds.outlinerEditor(editor, exists=True):
            editors.append(editor)
    return editors


def _curve_is_locked(plug):
    """True if an animCurve feeding this plug is locked."""
    curves = cmds.listConnections(
        plug, source=True, destination=False,
        type="animCurve", skipConversionNodes=True
    ) or []
    for curve in curves:
        try:
            if cmds.lockNode(curve, query=True, lock=True)[0]:
                return True
            if cmds.getAttr(curve + ".ktv", lock=True):
                return True
        except (RuntimeError, ValueError, IndexError):
            continue
    return False


def is_channel_locked(plug):
    """True if the attribute or its animCurve is locked."""
    try:
        if cmds.getAttr(plug, lock=True):
            return True
    except (RuntimeError, ValueError):
        return False
    return _curve_is_locked(plug)


def _expand_item(item):
    """Turn an outliner item into a list of unlocked plugs (or keep it)."""
    if "." in item:
        return [] if is_channel_locked(item) else [item]

    if not cmds.objExists(item):
        return [item]

    attrs = cmds.listAttr(item, keyable=True) or []
    plugs = []
    for attr in attrs:
        plug = "{}.{}".format(item, attr)
        if not cmds.objExists(plug):
            continue
        if not is_channel_locked(plug):
            plugs.append(plug)
    return plugs


# ---------------------------------------------------------------------------
# Core functions
# ---------------------------------------------------------------------------

def filter_graph_editor_selection(editor=None, verbose=True):
    """Remove locked channels from the Graph Editor outliner selection."""
    editors = [editor] if editor else _graph_outliners()
    if not editors:
        if verbose:
            print("[warn] No Graph Editor is open.")
        return []

    result = []
    _STATE["busy"] = True
    try:
        for ed in editors:
            conn = cmds.outlinerEditor(ed, query=True, selectionConnection=True)
            if not conn:
                continue
            items = cmds.selectionConnection(conn, query=True, object=True) or []
            if not items:
                continue

            kept = []
            removed = 0
            for item in items:
                expanded = _expand_item(item)
                if "." in item and not expanded:
                    removed += 1
                elif "." not in item:
                    total = len(cmds.listAttr(item, keyable=True) or []) if cmds.objExists(item) else 0
                    removed += max(total - len(expanded), 0)
                for plug in expanded:
                    if plug not in kept:
                        kept.append(plug)

            if removed == 0:
                continue

            cmds.selectionConnection(conn, edit=True, clear=True)
            for plug in kept:
                cmds.selectionConnection(conn, edit=True, select=plug)
            result.extend(kept)

            if verbose:
                print("[ok] {}: removed {} locked channel(s), kept {}.".format(
                    ed, removed, len(kept)))
    finally:
        _STATE["busy"] = False
    return result


def _on_outliner_select(*_):
    if not _STATE["enabled"] or _STATE["busy"]:
        return
    cmds.evalDeferred(lambda: filter_graph_editor_selection(verbose=False),
                      lowestPriority=True)


def enable_skip_locked(verbose=True):
    """Turn on automatic filtering for every open Graph Editor."""
    editors = _graph_outliners()
    if not editors:
        if verbose:
            print("[warn] Open the Graph Editor first, then enable the filter.")
        return False
    for ed in editors:
        if ed not in _STATE["previous_cmd"]:
            try:
                _STATE["previous_cmd"][ed] = cmds.outlinerEditor(
                    ed, query=True, selectCommand=True)
            except RuntimeError:
                _STATE["previous_cmd"][ed] = None
        cmds.outlinerEditor(ed, edit=True, selectCommand=_on_outliner_select)
    _STATE["enabled"] = True
    filter_graph_editor_selection(verbose=verbose)
    if verbose:
        print("[ok] Skip locked channels: ON")
    return True


def disable_skip_locked(verbose=True):
    """Turn off automatic filtering and restore the original select command."""
    for ed, previous in _STATE["previous_cmd"].items():
        if not cmds.outlinerEditor(ed, exists=True):
            continue
        try:
            cmds.outlinerEditor(ed, edit=True, selectCommand=previous or "")
        except RuntimeError:
            pass
    _STATE["previous_cmd"].clear()
    _STATE["enabled"] = False
    if verbose:
        print("[ok] Skip locked channels: OFF")
    return True


def toggle_skip_locked(verbose=True):
    """Toggle automatic filtering on or off."""
    if _STATE["enabled"]:
        return not disable_skip_locked(verbose)
    return enable_skip_locked(verbose)


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

_WIN = "geSkipLockedChannelsWindow"
_BTN = "geSkipLockedChannelsToggle"


def _refresh_button():
    if not cmds.button(_BTN, exists=True):
        return
    if _STATE["enabled"]:
        cmds.button(_BTN, edit=True, label="Skip Locked: ON",
                    backgroundColor=(0.30, 0.55, 0.30))
    else:
        cmds.button(_BTN, edit=True, label="Skip Locked: OFF",
                    backgroundColor=(0.35, 0.35, 0.35))


def _ui_toggle(*_):
    toggle_skip_locked()
    _refresh_button()


def show_ge_skip_locked_ui():
    """Small window with an ON/OFF toggle and a one-shot filter button."""
    if cmds.window(_WIN, exists=True):
        cmds.deleteUI(_WIN)
    cmds.window(_WIN, title="GE Skip Locked Channels", sizeable=False)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=6,
                      columnOffset=("both", 8))
    cmds.text(label="Auto-remove locked channels from Graph Editor selection.")
    cmds.button(_BTN, height=34, command=_ui_toggle,
                annotation="Toggle automatic filtering on Graph Editor selection")
    cmds.button(label="Filter Current Selection Once", height=26,
                command=lambda *_: filter_graph_editor_selection(),
                annotation="Remove locked channels from the current Graph Editor selection")
    cmds.showWindow(_WIN)
    _refresh_button()


show_ge_skip_locked_ui()
