"""Headless test of Shout Wheel: python Tools/shout_wheel_test.py <out.json> (run by drg test shout-wheel).

Spawns SW_Mod (BeginPlay: settings, catalog, default slots), then builds the
labels of page 1 and page 2 as the wheel would show them. No player, no viewport: the wheel itself is not made.
"""
import json
import sys

from drgkit.bp.dsl import cls, write_spec
from drgkit.mod import current

import shout_catalog as catalog

MOD = current()
CORE = cls(MOD.game_path + MOD.prefix + "Mod")


def labels(page):
    return "(%s)" % ",".join('"%s"' % label for label, _ in catalog.CATALOG[page * 8:(page + 1) * 8])


steps = [
    {"spawn": CORE, "as": "mod"},
    {"call": "mod.Press", "args": {"PressedKey": "RightMouseButton"}},
    {"print": "mod", "fields": ["ModVersion", "WheelKey", "Discovered"]},
    {"call": "mod.ShowPage", "args": {"Dir": "0"}},
    {"print": "mod", "fields": ["TLabels"]},
    {"props": "mod", "values": {"Page": "1"}},
    {"call": "mod.ShowPage", "args": {"Dir": "1"}},
    {"print": "mod", "fields": ["TLabels"]},
]
expect = [
    {"line": "TEST mod.ModVersion = ", "equals": MOD.full_version},
    {"line": "TEST mod.WheelKey = ", "equals": "RightMouseButton"},
    {"line": "TEST mod.Discovered = ", "equals": "False"},
    {"line": "TEST mod.TLabels = ", "equals": labels(1)},
]

# Inspect two assignments in different pages without writing an editor or player save.
steps += [
    {"get": "mod.Settings", "as": "settings"},
    {"props": "settings", "values": {
        "Shouts": '("%s","%s","","","","","","","%s")' % (catalog.CATALOG[0][1], catalog.CATALOG[1][1], catalog.CATALOG[1][1]),
    }},
    {"call": "mod.Bindings", "args": {"Cat": "1"}},
    {"print": "mod", "fields": ["Badge"]},
    {"props": "mod", "values": {"Page": "1"}},
    {"call": "mod.FixSlots"},
    {"call": "mod.ShowPage", "args": {"Dir": "0"}},
    {"find": CORE, "as": "repaired"},
    {"print": "repaired", "fields": ["TLabels"]},
]
expect += [
    {"line": "TEST mod.Badge = ", "equals": "P1.2  P2.1"},
    {"line": "TEST repaired.TLabels = ", "equals": labels(1).replace(
        catalog.CATALOG[8][0], catalog.CATALOG[1][0], 1)},
]

steps += [
    {"call": "mod.Discover"},
    {"find": CORE, "as": "catalog"},
    {"print": "catalog", "fields": ["Discovered"]},
]
expect.append({"line": "TEST catalog.Discovered = ", "equals": "True"})

out = sys.argv[1]
write_spec([{"kind": "worldtest", "steps": steps}], out)
with open(out + ".expect.json", "w", encoding="utf-8") as f:
    json.dump(expect, f, indent=1)
