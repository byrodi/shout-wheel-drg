"""Draws the wheel's shapes (shout_wheel_art.py) and imports them as UI textures into /Game/_ShoutWheel/Art.

Runs inside the editor (UE Python) before BPForge, as the [[pre]] step of drgmod.toml (drg build shout-wheel --save).
Each <name>.png becomes T_SW_<Name> (petal_fill.png -> T_SW_PetalFill): UserInterface2D compression, no mips, UI
group, never streamed. Drawn and re-imported every run, so shout_wheel_art.py is the source of truth.
"""
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import shout_wheel_art as art  # noqa: E402

SRC = os.path.join(HERE, "art")
DEST = "/Game/_ShoutWheel/Art"


def asset_name(png):
    base = os.path.splitext(os.path.basename(png))[0]
    return "T_SW_" + "".join(part.capitalize() for part in base.split("_"))


def main():
    pngs = art.write_all(SRC)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    for png in pngs:
        name = asset_name(png)
        task = unreal.AssetImportTask()
        task.set_editor_property("filename", png)
        task.set_editor_property("destination_path", DEST)
        task.set_editor_property("destination_name", name)
        task.set_editor_property("replace_existing", True)
        task.set_editor_property("automated", True)
        task.set_editor_property("save", False)
        tools.import_asset_tasks([task])
        path = DEST + "/" + name
        tex = unreal.load_asset(path)
        if not tex:
            raise RuntimeError("import failed: " + png)
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
        tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
        tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        tex.set_editor_property("never_stream", True)
        tex.set_editor_property("srgb", True)
        if not unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False):
            raise RuntimeError("save failed: " + path)
        unreal.log("ShoutWheelArt: imported %s -> %s" % (os.path.basename(png), path))
    name = "SW_WheelVoiceLimit"
    path = DEST + "/" + name
    limit = unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else tools.create_asset(
        name, DEST, unreal.SoundConcurrency, unreal.SoundConcurrencyFactory())
    settings = limit.get_editor_property("concurrency")
    settings.set_editor_property("max_count", 1)
    settings.set_editor_property("limit_to_owner", True)
    settings.set_editor_property("resolution_rule", unreal.MaxConcurrentResolutionRule.STOP_OLDEST)
    settings.set_editor_property("voice_steal_release_time", 0.0)
    limit.set_editor_property("concurrency", settings)
    if not unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False):
        raise RuntimeError("save failed: " + path)
    unreal.log("ShoutWheelArt: done, %d textures" % len(pngs))


main()
