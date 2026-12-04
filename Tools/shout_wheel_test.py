"""Headless test of Shout Wheel: python Tools/shout_wheel_test.py <out.json> (run by drg test shout-wheel).

Spawns SW_Mod (BeginPlay: settings, catalog, default slots, the Shout key from the input settings), then builds the
labels of page 1 and page 2 as the wheel would show them. No player, no viewport: the wheel itself is not made.
"""
import json
import sys

from drgkit.bp.dsl import ACTOR, GS, cls, t, write_spec
from drgkit.bp.hexscan import G
from drgkit.mod import current

import shout_catalog as catalog

MOD = current()
CORE = cls(MOD.game_path + MOD.prefix + "Mod")


def labels(page):
    return "(%s)" % ",".join('"%s"' % label for label, _ in catalog.CATALOG[page * 8:(page + 1) * 8])


steps = [
    {"spawn": CORE, "as": "mod"},
    {"print": "mod", "fields": ["ModVersion", "KeyFound", "WheelKey"]},
    {"call": "mod.ShowPage", "args": {"Dir": "0"}},
    {"print": "mod", "fields": ["TLabels"]},
    {"props": "mod", "values": {"Page": "1"}},
    {"call": "mod.ShowPage", "args": {"Dir": "1"}},
    {"print": "mod", "fields": ["TLabels"]},
]
expect = [
    {"line": "TEST mod.ModVersion = ", "equals": MOD.full_version},
    {"line": "TEST mod.KeyFound = ", "equals": "True"},
    {"line": "TEST mod.WheelKey = ", "contains": "X"},
    {"line": "TEST mod.TLabels = ", "equals": labels(1)},
]

# Inspect two assignments in different pages without writing an editor or player save.
steps += [
    {"get": "mod.Settings", "as": "settings"},
    {"props": "settings", "values": {
        "Shouts": '("%s","%s","","","","","","","%s")' % (catalog.CATALOG[0][1], catalog.CATALOG[1][1], catalog.CATALOG[1][1]),
        "VoiceKeys": '("","","","","","","","","specific-audio")',
        "WheelLabels": '("","FOLLOW ME","","","","","","","Move out!")',
    }},
    {"call": "mod.Bindings", "args": {"Cat": "1"}},
    {"print": "mod", "fields": ["Badge"]},
    {"call": "mod.Bindings", "args": {"Cat": "1", "Key": "specific-audio", "Exact": "True"}},
    {"find": CORE, "as": "exact"},
    {"print": "exact", "fields": ["Badge"]},
    {"call": "mod.Bindings", "args": {"Cat": "1", "Exact": "True"}},
    {"find": CORE, "as": "random"},
    {"print": "random", "fields": ["Badge"]},
    {"props": "mod", "values": {"Page": "1"}},
    {"call": "mod.FixSlots"},
]
expect += [
    {"line": "TEST mod.Badge = ", "equals": "P1.2  P2.1"},
    {"line": "TEST exact.Badge = ", "equals": "P2.1"},
    {"line": "TEST random.Badge = ", "equals": "P1.2"},
]

# Construct an in-memory dialog. The editor stubs have no real subtitle or audio data.
dialog_class = "/Script/FSD.DialogDataAsset"
probe_path = MOD.game_path + "SW_TestDialog"
probe = G()
probe.node("begin", "event", name="ReceiveBeginPlay", **{"class": ACTOR})
spawn = probe.f(GS + ":SpawnObject", ObjectClass=dialog_class, Outer=probe.me())
cast, dlg = probe.cast_to(dialog_class, "@" + spawn + ".ReturnValue")
probe.flow("begin", spawn, cast, probe.put("Dialog", dlg))
fixture = {"kind": "blueprint", "path": probe_path, "parent": ACTOR,
           "variables": [t("Dialog", "object", dialog_class)], "graphs": {"EventGraph": probe.data()}}
clip_a = "/Game/Test/First.First"
clip_b = "/Game/Test/Second.Second"


def entries(*clips):
    return "(" + ",".join('(Enabled=True,audio="%s")' % clip for clip in clips) + ")"


steps += [
    {"spawn": cls(probe_path), "as": "fixture"},
    {"get": "fixture.Dialog", "as": "dialog"},
]
for alias, clips, key, index in [
    ("before", (clip_a, clip_b), clip_b, 1),
    ("after", (clip_b, clip_a), clip_b, 0),
    ("missing", (clip_a,), clip_b, -1),
]:
    steps += [
        {"props": "dialog", "values": {"Entries": entries(*clips)}},
        {"call": "mod.FindLine", "args": {"Dialog": "@dialog", "Key": key}},
        {"find": CORE, "as": alias},
        {"print": alias, "fields": ["VoiceIndex"]},
    ]
    expect.append({"line": "TEST %s.VoiceIndex = " % alias, "equals": index})

out = sys.argv[1]
write_spec([fixture, {"kind": "worldtest", "steps": steps}], out)
with open(out + ".expect.json", "w", encoding="utf-8") as f:
    json.dump(expect, f, indent=1)
