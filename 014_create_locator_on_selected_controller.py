"""Create world-aligned locators for selected Maya controls."""

import maya.cmds as cmds


def _selected_transforms(objects=None):
    """Return unique transform nodes from explicit objects or current selection."""
    candidates = objects if objects is not None else cmds.ls(selection=True, long=True) or []
    transforms = []
    seen = set()
    for item in candidates:
        if not cmds.objExists(item):
            continue
        node = item
        if cmds.nodeType(node) != "transform":
            parents = cmds.listRelatives(node, parent=True, fullPath=True) or []
            if not parents:
                continue
            node = parents[0]
        matches = cmds.ls(node, long=True) or []
        if matches and matches[0] not in seen:
            transforms.append(matches[0])
            seen.add(matches[0])
    return transforms


def create_locator_on_selected_controller(objects=None, verbose=True):
    """Create an unparented locator at each control's current world pose."""
    controls = _selected_transforms(objects)
    if not controls:
        cmds.warning("[warn] Select at least one controller transform.")
        return []

    locators = []
    for control in controls:
        short_name = control.rsplit("|", 1)[-1].replace(":", "_")
        locator_name = short_name + "_LOC"
        try:
            world_translation = cmds.xform(
                control, query=True, worldSpace=True, translation=True
            )
            world_rotation = cmds.xform(
                control, query=True, worldSpace=True, rotation=True
            )
            locator = cmds.spaceLocator(name=locator_name)[0]
            cmds.xform(
                locator,
                worldSpace=True,
                translation=world_translation,
                rotation=world_rotation,
            )
            locators.append(locator)
            if verbose:
                print("[ok] Created {0} aligned to {1}.".format(locator, control))
        except (RuntimeError, ValueError) as exc:
            if verbose:
                print("[fail] Could not create locator for {0}: {1}".format(
                    control, exc
                ))

    if locators:
        cmds.select(locators, replace=True)
    return locators


if __name__ == "__main__":
    create_locator_on_selected_controller()
