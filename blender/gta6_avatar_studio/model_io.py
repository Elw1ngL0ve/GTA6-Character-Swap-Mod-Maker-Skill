"""Blender-side imports shared by the add-on and the isolated asset extractor."""
import bpy


def material_tree(material):
    # In 4.5 a disabled tree can still exist. In 5.x use_nodes is obsolete.
    if material is None or (bpy.app.version < (5, 0, 0) and not material.use_nodes):
        return None
    return material.node_tree


def import_model(source):
    """Pick a registered importer before touching the scene. Never retry a partial import."""
    ext = source.suffix.lower()
    if ext == ".fbx":
        native = ("wm.fbx_import", bpy.ops.wm.fbx_import)
        legacy = ("import_scene.fbx", bpy.ops.import_scene.fbx)
        operators = (native, legacy) if bpy.app.version >= (5, 0, 0) else (legacy, native)
        options = {"use_anim": False}
    elif ext in {".glb", ".gltf", ".vrm"}:
        operators = (("import_scene.gltf", bpy.ops.import_scene.gltf),)
        options = {"import_pack_images": True, "bone_heuristic": "BLENDER"}
    elif ext == ".obj":
        operators = (("wm.obj_import", bpy.ops.wm.obj_import),)
        options = {}
    else:
        raise ValueError(f"Unsupported model format: {ext}")
    for name, operator in operators:
        # bpy.ops can return a wrapper even for an unregistered operator.
        try:
            operator.get_rna_type()
        except (KeyError, RuntimeError, AttributeError):
            continue
        result = operator(filepath=str(source), **options)
        if "FINISHED" not in result:
            raise RuntimeError(f"Blender {bpy.app.version_string}: {name} cancelled for {source.name}")
        return name
    choices = " / ".join(name for name, _ in operators)
    raise RuntimeError(f"Blender {bpy.app.version_string}: enable the {ext} importer ({choices})")
