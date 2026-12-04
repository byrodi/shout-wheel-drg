"""Headless test of Shout Wheel: python Tools/shout_wheel_test.py <out.json> (run by drg test shout-wheel).

Spawns SW_Mod (BeginPlay: settings, catalog, default slots, the Shout key from the input settings), then builds the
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
    }},
    {"call": "mod.Bindings", "args": {"Cat": "1"}},
    {"print": "mod", "fields": ["Badge"]},
    {"props": "mod", "values": {"Page": "1"}},
    {"call": "mod.FixSlots"},
]
expect += [
    {"line": "TEST mod.Badge = ", "equals": "P1.2  P2.1"},
]

out = sys.argv[1]
write_spec([{"kind": "worldtest", "steps": steps}], out)
with open(out + ".expect.json", "w", encoding="utf-8") as f:
    json.dump(expect, f, indent=1)
