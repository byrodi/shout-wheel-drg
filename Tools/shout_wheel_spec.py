"""Blueprint spec of Shout Wheel.

Usage: python Tools/shout_wheel_spec.py <out.json>   (normally run by `drg build shout-wheel`)
drg sets DRG_MOD_DIR and PYTHONPATH, so drgkit.mod.current() is this mod (name, version, folder, prefix).

What the player does:
- Hold the Shout key (the game's own binding, X by default). A short press is the game's shout, as before.
  After HoldTime (0.2 s) the wheel opens: 8 numbered petals round an open centre with the page number (1 / 4)
  and four diamonds, the current page's lit; slot 1 on top, then clockwise. A pointer follows the mouse over the wheel (the camera stays still).
- The petal under the pointer grows and turns orange, the others dim a little; the light flows smoothly from
  petal to petal.
- Release the key, or left click, over a petal: the dwarf says it, and every player hears it
  (CommunicationComponent.ShoutCustom with a vanilla DialogDataAsset: players without the mod hear it too).
  Released over the centre: nothing is said.
- 1-8 say that slot at once (each petal shows its number). Q / E or the mouse wheel turn the pages (4 pages of 8).
  A right click on a petal opens the editor on that shout.
- Editor (a game window): pick a page and a slot, then a shout from the catalog. Click a shout to save it. The adjacent play button previews it locally. RESET PAGE puts the page's default shouts back.

Assets (dependency order; Keys, Entry and Picker are declared first and filled after SW_Mod, phased style):
  SW_Settings         save game: Mod Hub values and Shouts (32 asset paths), slot Mods/ShoutWheel/Settings
  UI/SW_Wheel         the wheel (a HUD widget, Tick only while shown); its shapes are Art/T_SW_* textures
                      drawn by shout_wheel_art.py
  SW_Keys             actor whose input is on only while the wheel is open: mouse wheel, Q, E, 1-8, left and
                      right mouse button (consumed, so the weapon does not change or fire)
  UI/SW_Entry         one button of the editor (page, slot or catalog shout)
  UI/SW_Picker        the editor window (FSD WindowWidget: the game handles cursor and Escape)
  SW_Mod              core actor: key, pages, slots, catalog, playing shouts
  UI/SW_Page, UI/SW_Hub   Mod Hub page and hub (drgkit.bp.modhub; Mod Hub is loaded by path only)
  InitCave, InitSpacerig  loader children of SW_Mod

Cost: nothing ticks while the wheel is closed. The core listens to the game's Shout action and starts a one-shot
timer on a press. The wheel ticks only while it is on screen (Slate does not tick a collapsed
widget). Nothing scans the level; joining late costs nothing. The only network traffic is the game's own shout RPC.
"""
import math
import sys

from drgkit.bp import ui
from drgkit.bp.dsl import ACTOR, GS, KARR, KINPUT, KML, KSL, KSTR, KTXT, UMG, USERWIDGET, WBL, cls, t, write_spec
from drgkit.bp.hexscan import G, checked, num
from drgkit.bp.modhub import Check, Slider, settings_kit
from drgkit.bp.ui import (BLACK_TEXT, BODY, CARBON, DARK, LABEL, LIGHT_TEXT, MUTED, ORANGE, ORANGE_LIGHT, RIFT,
                          WHITE, border, box, colour, font, hbox, image, margin, oslot, shadow, slate, text, vbox,
                          vslot, w)
from drgkit.mod import current

import shout_catalog as catalog
import shout_wheel_art as art

MOD = current()
ROOT = MOD.game_path                    # /Game/_ShoutWheel/
P = MOD.prefix
CORE = ROOT + P + "Mod"
KEYS = ROOT + P + "Keys"
WHEEL = ROOT + "UI/" + P + "Wheel"
ENTRY = ROOT + "UI/" + P + "Entry"
PICKER = ROOT + "UI/" + P + "Picker"

# ----------------------------------------------------------------------------- game and engine types
FSD = "/Script/FSD."
GFL = FSD + "GameFunctionLibrary"
PLAYERCHAR = FSD + "PlayerCharacter"
COMMS = FSD + "CommunicationComponent"
DIALOG = FSD + "DialogDataAsset"
DIALOGSTRUCT = FSD + "DialogStruct"
WINDOWWIDGET = FSD + "WindowWidget"
WINDOWMANAGER = FSD + "WindowManager"
PC = "/Script/Engine.PlayerController"
CONTROLLER = "/Script/Engine.Controller"
KEY = "/Script/InputCore.Key"
SOUND = "/Script/Engine.SoundBase"
TEXTURE = "/Script/Engine.Texture2D"
VEC2 = "/Script/CoreUObject.Vector2D"
WIDGET = UMG + "Widget:"
TEXTBLOCK = UMG + "TextBlock:"
BORDER = UMG + "Border:"

# Textures: the wheel's own shapes (Tools/shout_wheel_art.py, imported by the [[pre]] step), loaded by path at
# run time: a missing one leaves a plain rectangle, nothing breaks.
ART = ROOT + "Art/"


def tex(name):
    return "%sT_SW_%s.T_SW_%s" % (ART, name, name)


SND_HOVER = "/Game/Audio/SFX/UI/Menu/Button_RollOver_Cue.Button_RollOver_Cue"
SND_PAGE = "/Game/Audio/SFX/UI/Menu/Button_Click_Cue.Button_Click_Cue"

# ----------------------------------------------------------------------------- behaviour
SHOUT_ACTION = "Shout"   # the game's input action (DefaultInput.ini: X, Gamepad_LeftShoulder)
N = catalog.SLOTS        # 8 shouts per page
PAGES = len(catalog.PAGE_NAMES)
HOOK_EVERY = 0.5         # s between tries to find the player controller at the start
WATCH_EVERY = 0.1        # s between checks for a lost key release while the wheel is open
ZORDER = 30              # over the HUD, under game windows (60)

SETTINGS = [
    Check("Enabled", "Enabled", "Off: the Shout key works as in the game only.", True),
    Slider("HoldTime", "Hold time", "How long to hold the Shout key before the wheel opens. A shorter press "
           "is the game's shout.", 0.1, 0.5, 0.05, 0.2, digits=2),
    Slider("Sensitivity", "Pointer speed", "How fast the pointer on the wheel follows the mouse.", 0.5, 2.0, 0.1,
           1.0, digits=1),
]
KIT = settings_kit(MOD.name, MOD.author, MOD.full_version, ROOT, P, cls(CORE), SETTINGS,
                   subtitle="Hold the Shout key, point at a shout, release or click. Right-click a "
                            "shout to change it.")
KIT["settings"]["variables"].append(t("Shouts", "string", array=True))
SETTINGS_CLS = KIT["classes"]["settings"]

# ----------------------------------------------------------------------------- the wheel's look and motion
# Slate units at 1920x1080. The petal geometry lives in shout_wheel_art.py (the textures are drawn from it).
LABEL_W, LABEL_H = 150, 64
LABEL_R = 208.0          # centre to a label
NUM_R = art.A_IN + 22.0  # centre to a slot number, by the petal's inner edge
PIP = 8.0                # a page diamond: a square this wide, turned 45 degrees
PIP_STEP = 18.0          # between two diamonds
MOUSE_K = 8.0            # pointer units per unit of mouse delta (MouseX axis sensitivity 0.07 in DefaultInput.ini)
POINTER_MAX = art.OUTER_R + 20.0   # the pointer stays on the wheel
CENTRE = 95.0            # the pointer this close to the centre picks nothing
DT_MAX = 0.05            # s: the longest animation step (a hitch must not throw the petals)
HUB_OPEN = 0.07          # seconds for the centre to appear
PETALS_OPEN = 0.17       # seconds for the ring to expand from the centre
CLOSE_T = 0.16           # s of the closing fade
HOVER_SPEED = 13.0       # FInterpTo speed of a petal's highlight: the light flows from petal to petal
HOVER_SCALE = 0.07       # a highlighted petal grows by 7 % (away from the centre)
DIM = 0.25               # the other petals lose up to 25 % of their opacity while one is lit
PULSE_SPEED = 9.0        # a page change: the petals dip and the labels fade in again
# The game's overlay look: light black glass, thin orange lines, the orange bar of its panels on the outer
# edge. No plate in the centre, wide gaps: the game stays visible through the wheel.
FILL = (0.0, 0.0, 0.0, 0.5)
FILL_HOT = (ORANGE[0], ORANGE[1], ORANGE[2], 0.96)
EDGE = (ORANGE[0], ORANGE[1], ORANGE[2], 0.5)
EDGE_HOT = ORANGE_LIGHT
BAR = ORANGE
BAR_HOT = ORANGE_LIGHT
MENU_Y = art.A_OUT + 32
MENU_W, MENU_H = 100, 26


EVENT_KINDS = {"event": ("then",), "boundevent": ("then",), "customevent": ("then",),
               "inputkey": ("Pressed", "Released"), "inputaction": ("Pressed", "Released")}


def wired(graphs):
    """checked() plus: every event node starts something (an unlinked Tick once left the wheel frozen)."""
    for name, graph in checked(graphs).items():
        outs = {link[0] for link in graph["links"]}
        for node in graph["nodes"]:
            pins = EVENT_KINDS.get(node.get("k"))
            if pins and not any("%s.%s" % (node["id"], pin) in outs for pin in pins):
                raise SystemExit("%s: event %s runs nothing" % (name, node["id"]))
    return graphs


def unref(pin):
    return pin[1:] if pin.startswith("@") else pin


def txt(g, value):
    """FText of a string pin."""
    return g.rv(KTXT + ":Conv_StringToText", InString=value)


def soft(g, path, cast_to):
    """Loads an asset by path (blocking: small assets only). Returns (first node, cast node, result ref)."""
    p = g.rv(KSL + ":MakeSoftObjectPath", PathString=path)
    r = g.rv(KSL + ":Conv_SoftObjPathToSoftObjRef", SoftObjectPath=p)
    load = g.f(KSL + ":LoadAsset_Blocking", Asset=r)
    cast, out = g.cast_to(cast_to, "@%s.ReturnValue" % load)
    g.flow(load, cast)
    return load, cast, out


def ease(g, x):
    """1 - (1 - x)^3: fast out, soft landing."""
    inv = g.fsub("1", x)
    return g.fsub("1", g.fmul(inv, g.fmul(inv, inv)))


# ============================================================================= UI/SW_Wheel

def centred(node):
    node["slot"] = oslot("HAlign_Center", "VAlign_Center")
    return node


def petal_tree(i):
    """Petal i: a fill and an outline, both the top petal's shape. The box is the top petal's; the render
    transform turns it by i * 45 degrees round its pivot, which is the wheel's centre (below the box)."""
    body = w("Overlay", "PetalBody%d" % i, children=[image("Fill%d" % i, FILL, var=True, slot=oslot()),
                                                     image("Edge%d" % i, EDGE, var=True, slot=oslot()),
                                                     image("Bar%d" % i, BAR, var=True, slot=oslot())])
    petal = centred(box("Petal%d" % i, art.PETAL_W, art.PETAL_H, child=body, var=True))
    petal["props"]["RenderOpacity"] = "0.0"
    petal["props"]["RenderTransformPivot"] = "(X=%g,Y=%g)" % art.PETAL_PIVOT
    return petal


def label_tree(i):
    label = shadow(text("Label%d" % i, "", RIFT, 21, WHITE, var=True, wrap=True, justify="Center"))
    label["slot"] = {"HorizontalAlignment": "HAlign_Center", "VerticalAlignment": "VAlign_Center"}
    box_ = centred(box("LabelBox%d" % i, LABEL_W, LABEL_H, child=label, var=True))
    box_["props"]["RenderOpacity"] = "0.0"
    return box_


def num_tree(i):
    digit = text("Num%d" % i, str(i + 1), CARBON, 15, ORANGE, var=True, justify="Center")
    digit["slot"] = {"HorizontalAlignment": "HAlign_Fill", "VerticalAlignment": "VAlign_Center"}
    box_ = centred(box("NumBox%d" % i, 32, 24, child=digit, var=True))
    box_["props"]["RenderOpacity"] = "0.0"
    return box_


def centre_tree():
    """The page: "1 / 4" and four diamonds under it (the current page's orange, the others dim)."""
    page = centred(shadow(text("PageNum", "1 / %d" % PAGES, RIFT, 36, ORANGE, var=True, justify="Center"),
                          (0.0, 0.0, 0.0, 0.6)))
    page["props"]["RenderTransform"] = "(Translation=(X=0,Y=-6))"
    pips = []
    for k in range(PAGES):
        pip = centred(image("Pip%d" % k, ORANGE, size=(PIP, PIP), var=True))
        pip["props"]["RenderTransform"] = "(Translation=(X=%g,Y=30.5),Angle=45)" % ((k - (PAGES - 1) / 2.0) * PIP_STEP)
        pips.append(pip)
    for key, direction in (("Q", -1), ("E", 1)):
        label = centred(shadow(text("PageKey" + key, key, CARBON, 13, LIGHT_TEXT)))
        x = direction * ((PAGES - 1) * PIP_STEP / 2 + 19)
        label["props"]["RenderTransform"] = "(Translation=(X=%g,Y=30.5))" % x
        pips.append(label)
    return centred(box("Centre", 160, 120, child=w("Overlay", "CentreBody", children=[page] + pips), var=True))


def wheel_tree():
    icon = image("MenuMouse", ORANGE, size=(16, 20), var=True, slot=vslot(valign="VAlign_Center"))
    caption = text("MenuCaption", "MENU", CARBON, 14, LIGHT_TEXT)
    caption["slot"] = vslot(pad=(7, 0, 0, 0), valign="VAlign_Center")
    menu = border("MenuFace", FILL, child=hbox("MenuRow", [icon, caption]), var=True,
                  halign="HAlign_Center", valign="VAlign_Center")
    hint_box = centred(box("HintBox", MENU_W, MENU_H, child=menu, var=True))
    hint_box["props"]["RenderTransform"] = "(Translation=(X=0,Y=%g))" % MENU_Y
    children = ([petal_tree(i) for i in range(N)]
                + [num_tree(i) for i in range(N)]
                + [label_tree(i) for i in range(N)]
                + [centre_tree(), hint_box,
                   centred(image("Arrow", WHITE, size=(art.POINTER_SIZE, art.POINTER_SIZE), var=True))])
    return w("Overlay", "Root", children=children)


def wheel_members():
    variables = [
        t("Page", "int", default="0"), t("Hover", "int", default="-1"), t("Sens", "float", default="1.0"),
        t("MouseX", "float"), t("MouseY", "float"), t("MenuHover", "bool"), t("Pointer", "struct", VEC2), t("T", "float"), t("Dt", "float"), t("Shown", "bool"),
        t("Closing", "bool"), t("CloseAge", "float"), t("Chosen", "int", default="-1"), t("Fade", "float"),
        t("Ready", "bool"), t("HoverSnd", "object", SOUND), t("PageSnd", "object", SOUND),
        t("PagePulse", "float"), t("HMax", "float"), t("RingOpen", "float"),
    ] + [t("H%d" % i, "float") for i in range(N)]
    functions = [
        {"name": "Prepare"},
        {"name": "Open"},
        {"name": "Close", "inputs": [t("Said", "bool")]},
        {"name": "SetPage", "inputs": [t("NewPage", "int"), t("Labels", "string", array=True), t("Dir", "int")]},
        {"name": "Steer"},
    ]
    return variables, functions


def g_wheel_prepare():
    """Once, after Create: the textures (each loaded once, set on every image that uses it) and two UI sounds."""
    g = G()
    start = g.br(g.not_(g.v("Ready")))
    ready = g.put("Ready", "true")
    g.flow("entry", start, ready)
    segments = []
    for path, names in ((tex("PetalFill"), ["Fill%d" % i for i in range(N)]),
                        (tex("PetalEdge"), ["Edge%d" % i for i in range(N)]),
                        (tex("PetalBar"), ["Bar%d" % i for i in range(N)]), (tex("Pointer"), ["Arrow"]),
                        (tex("RightMouse"), ["MenuMouse"])):
        first, cast, texture = soft(g, path, TEXTURE)
        segments.append((first, cast, [g.set_image(name, texture) for name in names]))
    for var, path in (("HoverSnd", SND_HOVER), ("PageSnd", SND_PAGE)):
        first, cast, snd = soft(g, path, SOUND)
        segments.append((first, cast, [g.put(var, snd)]))
    g.flow(ready, segments[0][0])
    for n, (first, cast, acts) in enumerate(segments):
        nxt = segments[n + 1][0] if n + 1 < len(segments) else None
        g.flow(cast, *acts)
        if nxt:
            g.flow(acts[-1], nxt)
            g.flow(cast + ".CastFailed", nxt)   # a missing asset: skip to the next one
    return g.data()


def g_wheel_open():
    g = G()
    steps = [g.put("MouseX", "0"), g.put("MouseY", "0"), g.put("T", "0"), g.put("Closing", "false"), g.put("Chosen", "-1"), g.put("Hover", "-1"),
             g.put("MenuHover", "false"), g.put("Pointer", g.vec("0", "0")), g.put("PagePulse", "0"), g.put("Fade", "1"), g.put("Shown", "true")]
    for i in range(N):
        steps.append(g.put("H%d" % i, "0"))
        steps.extend(g.fade("%s%d" % (name, i), "0") for name in ("Petal", "LabelBox", "NumBox"))
    steps.extend(g.fade(name, "0") for name in ("Centre", "HintBox", "Arrow"))
    steps.append(g.set_vis_self("HitTestInvisible"))
    g.flow("entry", *steps)
    return g.data()


def g_wheel_close():
    g = G()
    said = g.br("@entry.Said")
    keep = g.put("Chosen", g.v("Hover"))
    none = g.put("Chosen", "-1")
    rest = [g.put("Closing", "true"), g.put("CloseAge", "0")]
    g.flow("entry", said, keep, *rest)
    g.flow(said + ".else", none, rest[0])
    return g.data()


def g_wheel_set_page():
    """New page: the number and diamonds in the centre, the labels; on a turn the petals dip and the labels
    fade in."""
    g = G()
    num_text = g.rv(KSTR + ":Concat_StrStr", A=g.rv(KSTR + ":Conv_IntToString", InInt=g.k(
        "Add_IntInt", A="@entry.NewPage", B="1")), B=" / %d" % PAGES)
    steps = [g.put("Page", "@entry.NewPage"), g.set_text("PageNum", txt(g, num_text))]
    for i in range(N):
        steps.append(g.set_text("Label%d" % i, txt(g, g.at("@entry.Labels", str(i)))))
    for k in range(PAGES):
        steps.append(g.fade("Pip%d" % k, g.pick(g.ieq("@entry.NewPage", str(k)), "1", "0.3")))
    moved = g.br(g.ine("@entry.Dir", "0"))
    pulse = g.put("PagePulse", "1")
    has_snd = g.br(g.and_(g.valid(g.v("PageSnd")), g.v("Shown")))
    snd = g.f(GS + ":PlaySound2D", Sound=g.v("PageSnd"), VolumeMultiplier="0.6", PitchMultiplier="1.0",
              StartTime="0")
    g.flow("entry", *steps, moved, pulse, has_snd, snd)
    return g.data()


def g_wheel_steer():
    """The pointer: the mouse moves it anywhere on the wheel (camera input is off while open). The petal in its
    direction is picked, unless it is over the centre octagon. A new pick clicks softly."""
    g = G()
    k = g.fmul(num(MOUSE_K), g.v("Sens"))
    # mouse up is positive Y; the screen's Y goes down
    step = g.vec(g.fmul(g.v("MouseX"), k), g.fmul(g.v("MouseY"), g.fmul(k, "-1")))
    raw = g.vadd(g.v("Pointer"), step)
    keep_in = g.put("Pointer", g.vmul(raw, g.fdiv(num(POINTER_MAX), g.fmax(g.vlen(raw), num(POINTER_MAX)))))
    ptr = g.v("Pointer")
    far = g.fgt(g.vlen(ptr), num(CENTRE))
    on_menu = g.and_(g.fge(num(MENU_W / 2), g.k("Abs", A=g.vx(ptr))),
                     g.fge(num(MENU_H / 2), g.k("Abs", A=g.fsub(g.vy(ptr), num(MENU_Y)))))
    menu_hover = g.put("MenuHover", on_menu)
    face = g.k("SelectColor", A=colour(DARK), B=colour(FILL), bPickA=g.v("MenuHover"))
    menu_face = g.f(BORDER + "SetBrushColor", target=g.v("MenuFace"), InBrushColor=face)
    # 0 degrees up, clockwise
    ang = g.k("DegAtan2", Y=g.vx(ptr), X=g.fmul(g.vy(ptr), "-1"))
    sector = g.k("Percent_IntInt", A=g.k("Add_IntInt", A=g.k("Round", A=g.fdiv(ang, "45")), B=str(N)), B=str(N))
    sel = g.uid("sel")
    g.node(sel, "select", index="bool", type={"type": "int"})
    g.pins(sel, {"Index": g.and_(far, g.not_(g.v("MenuHover"))), "Option 0": "-1", "Option 1": sector})
    pick = "@%s.ReturnValue" % sel
    changed = g.br(g.ine(pick, g.v("Hover")))
    keep = g.put("Hover", pick)
    tick = g.br(g.and_(g.valid(g.v("HoverSnd")), g.ine(g.v("Hover"), "-1")))
    snd = g.f(GS + ":PlaySound2D", Sound=g.v("HoverSnd"), VolumeMultiplier="0.45", PitchMultiplier="1.1",
              StartTime="0")
    g.flow("entry", keep_in, g.put("MouseX", "0"), g.put("MouseY", "0"), menu_hover, menu_face, changed, keep, tick, snd)
    return g.data()


def petal_frame(g, i, steps):
    """Each petal shares the opening radius and keeps its own hover highlight."""
    target = g.pick(g.ieq(g.v("Hover"), str(i)), "1", "0")
    h = g.put("H%d" % i, g.k("FInterpTo", Current=g.v("H%d" % i), Target=target, DeltaTime=g.v("Dt"),
                             InterpSpeed=num(HOVER_SPEED)))
    ev, hv = g.v("RingOpen"), g.v("H%d" % i)
    chosen = g.ieq(g.v("Chosen"), str(i))
    bump = g.pick(g.and_(g.v("Closing"), chosen), g.fmul(g.v("CloseAge"), "0.9"), "0")
    dip = g.fsub("1", g.fmul(g.v("PagePulse"), "0.06"))
    scale = g.fmul(g.fmul(g.fadd("0.36", g.fmul("0.64", ev)), dip),
                   g.fadd(g.fadd("1", g.fmul(num(HOVER_SCALE), hv)), bump))
    angle = i * 360.0 / N
    petal = g.place("Petal%d" % i, g.vec("0", num(art.PETAL_SHIFT)), scale, angle=num(angle))
    keep_lit = g.pick(chosen, "1", g.v("Fade"))
    dim = g.fmin("1", g.fsub("1", g.fmul(num(DIM), g.fsub(g.v("HMax"), hv))))
    alpha = g.fmul(g.fmul(ev, dim), g.pick(g.v("Closing"), g.fmul(keep_lit, g.fmax(g.v("Fade"), "0")), "1"))
    fade = g.fade("Petal%d" % i, alpha)
    fill = g.tint("Fill%d" % i, g.k("LinearColorLerp", A=colour(FILL), B=colour(FILL_HOT), Alpha=hv))
    edge = g.tint("Edge%d" % i, g.k("LinearColorLerp", A=colour(EDGE), B=colour(EDGE_HOT), Alpha=hv))
    bar = g.tint("Bar%d" % i, g.k("LinearColorLerp", A=colour(BAR), B=colour(BAR_HOT), Alpha=hv))
    r = g.fmul(num(LABEL_R), scale)
    sx, sy = math.sin(math.radians(angle)), -math.cos(math.radians(angle))
    label = g.place("LabelBox%d" % i, g.vec(g.fmul(r, num(sx)), g.fmul(r, num(sy))), scale)
    rn = g.fmul(num(NUM_R), scale)
    digit = g.place("NumBox%d" % i, g.vec(g.fmul(rn, num(sx)), g.fmul(rn, num(sy))), scale)
    digit_fade = g.fade("NumBox%d" % i, alpha)
    digit_ink = g.f(TEXTBLOCK + "SetColorAndOpacity", target=g.v("Num%d" % i), InColorAndOpacity=g.slate_of(
        g.k("LinearColorLerp", A=colour(ORANGE), B=colour(BLACK_TEXT), Alpha=hv)))
    label_fade = g.fade("LabelBox%d" % i, g.fmul(alpha, g.fsub("1", g.fmul(g.v("PagePulse"), "0.8"))))
    ink = g.k("LinearColorLerp", A=colour(WHITE), B=colour(BLACK_TEXT), Alpha=hv)
    label_ink = g.f(TEXTBLOCK + "SetColorAndOpacity", target=g.v("Label%d" % i), InColorAndOpacity=g.slate_of(ink))
    # the shadow goes with the light: dark ink on orange needs none
    shade = g.k("MakeColor", R="0", G="0", B="0", A=g.fmul("0.85", g.fsub("1", hv)))
    label_shade = g.f(TEXTBLOCK + "SetShadowColorAndOpacity", target=g.v("Label%d" % i), InShadowColorAndOpacity=shade)
    steps += [h, petal, fade, fill, edge, bar, label, label_fade, label_ink, label_shade, digit, digit_fade,
              digit_ink]


def g_wheel_events():
    """Tick (only while shown): time, pointer, petals, centre; the closing fade collapses the wheel at its end."""
    g = G()
    g.node("tick", "event", name="Tick", **{"class": USERWIDGET})
    steps = [g.put("Dt", g.fmin("@tick.InDeltaTime", num(DT_MAX))), g.put("T", g.fadd(g.v("T"), g.v("Dt")))]
    steer_br = g.br(g.not_(g.v("Closing")))
    steer = g.f("Steer")
    after_steer = g.put("PagePulse", g.k("FInterpTo", Current=g.v("PagePulse"), Target="0", DeltaTime=g.v("Dt"),
                                         InterpSpeed=num(PULSE_SPEED)))
    g.flow("tick", *steps, steer_br, steer, after_steer)
    g.flow(steer_br + ".else", after_steer)
    closing = [g.put("CloseAge", g.fadd(g.v("CloseAge"), g.v("Dt"))),
               g.put("Fade", g.fsub("1", g.fdiv(g.v("CloseAge"), num(CLOSE_T))))]
    is_closing = g.br(g.v("Closing"))
    g.flow(after_steer, is_closing, *closing)
    # the brightest petal of the last frame: the others dim against it
    top = g.v("H0")
    for i in range(1, N):
        top = g.fmax(top, g.v("H%d" % i))
    hmax = g.put("HMax", top)
    ring = g.clamp(g.fdiv(g.fsub(g.v("T"), num(HUB_OPEN)), num(PETALS_OPEN)), "0", "1")
    frame = [g.put("RingOpen", ease(g, ring))]
    for i in range(N):
        petal_frame(g, i, frame)
    g.flow(closing[-1], hmax)
    g.flow(is_closing + ".else", hmax)
    g.flow(hmax, frame[0])
    g.flow(*frame)
    centre = ease(g, g.clamp(g.fdiv(g.v("T"), num(HUB_OPEN)), "0", "1"))
    fade = g.pick(g.v("Closing"), g.fmax(g.v("Fade"), "0"), "1")
    deco = [g.fade("Centre", g.fmul(centre, fade))]
    deco.extend(g.fade(name, g.fmul(g.v("RingOpen"), fade)) for name in ("HintBox", "Arrow"))
    hub = g.fmul(g.fadd("0.8", g.fmul("0.2", centre)), g.fadd("1", g.fmul(g.v("PagePulse"), "0.1")))
    deco.append(g.f(WIDGET + "SetRenderScale", target=g.v("Centre"), Scale=g.vec(hub, hub)))
    tip = art.POINTER_SIZE / 2.0 - art.POINTER_TIP[0]
    deco.append(g.f(WIDGET + "SetRenderTranslation", target=g.v("Arrow"),
                    Translation=g.vadd(g.v("Pointer"), g.vec(num(tip), num(tip)))))
    g.flow(frame[-1], *deco)
    done = g.br(g.and_(g.v("Closing"), g.fge(g.v("CloseAge"), num(CLOSE_T))))
    hide = [g.put("Closing", "false"), g.put("Shown", "false"), g.set_vis_self("Collapsed")]
    g.flow(deco[-1], done, *hide)
    return g.data()


def wheel_asset():
    variables, functions = wheel_members()
    graphs = {"Prepare": g_wheel_prepare(), "Open": g_wheel_open(), "Close": g_wheel_close(),
              "SetPage": g_wheel_set_page(), "Steer": g_wheel_steer(),
              "EventGraph": g_wheel_events()}
    return {"kind": "widget", "path": WHEEL, "parent": USERWIDGET, "tree": wheel_tree(),
            "variables": variables, "functions": functions, "graphs": wired(graphs),
            "class_defaults": {"Visibility": "Collapsed"}}


# ============================================================================= UI/SW_Entry (editor button)

ENTRY_BG = (0.0, 0.0, 0.0, 0.55)


def entry_tree():
    label = text("Label", "", RIFT, 18, LIGHT_TEXT, var=True)
    label["slot"] = {"HorizontalAlignment": "HAlign_Fill", "VerticalAlignment": "VAlign_Center",
                     "Padding": margin(6, 0, 6, 2)}
    style = "(Normal=%s,Hovered=%s,Pressed=%s,Disabled=%s,NormalPadding=%s,PressedPadding=%s)" % (
        ui.btn_brush(ui.CLEAR), ui.btn_brush((1.0, 1.0, 1.0, 0.10)), ui.btn_brush((1.0, 0.33, 0.0, 0.35)),
        ui.btn_brush(ui.CLEAR), margin(), margin())
    compact = text("Compact", "", RIFT, 18, LIGHT_TEXT, var=True)
    compact["slot"] = {"HorizontalAlignment": "HAlign_Left", "VerticalAlignment": "VAlign_Center"}
    scale = w("ScaleBox", "CompactScale", True, {"Stretch": "ScaleToFit", "StretchDirection": "DownOnly"},
              oslot(pad=(5, 0, 3, 1)), [compact])
    label["slot"] = oslot(pad=(6, 0, 6, 2))
    names = w("Overlay", "Names", slot=oslot(), children=[label, scale])
    btn = w("Button", "Btn", True, {"WidgetStyle": style, "IsFocusable": "False", "Clipping": "ClipToBounds"}, oslot(), [names])
    fill = border("Fill", ENTRY_BG, var=True, slot=oslot())
    bar = image("Bar", ui.BTN_BAR_DIM, size=(3, 8), var=True, slot=oslot("HAlign_Left", "VAlign_Fill"))
    badge = text("Binding", "", CARBON, 10, LIGHT_TEXT, var=True, wrap=True, justify="Right")
    badge["slot"] = {"HorizontalAlignment": "HAlign_Right", "VerticalAlignment": "VAlign_Center", "Padding": margin(2, 0, 4, 0)}
    badge_box = box("BindingBox", None, None, child=badge, var=True, slot=ui.hslot())
    badge_box.setdefault("props", {}).update({"bOverride_MaxDesiredWidth": "True", "MaxDesiredWidth": "52"})
    icon = image("PlayIcon", ORANGE, size=(16, 16))
    icon["props"]["Brush"] = "(ImageSize=(X=16,Y=16),ResourceObject=Texture2D'%s')" % tex("Play")
    icon["slot"] = oslot("HAlign_Center", "VAlign_Center")
    preview = w("Button", "ListenBtn", True, {"WidgetStyle": style, "IsFocusable": "False"}, children=[icon])
    listen = box("ListenBtnWrap", 24, 28, child=preview, var=True, slot=ui.hslot())
    btn["slot"] = ui.hslot(fill=True, valign="VAlign_Fill")
    row = hbox("Row", [btn, listen, badge_box], slot=oslot())
    root = w("Overlay", "Root", children=[fill, bar, row])
    root["props"] = {"Clipping": "ClipToBounds"}
    return box("EntrySize", None, None, child=border("EntryMargin", ui.CLEAR, child=root, pad=(1, 2, 1, 2)), var=True)


def entry_decl():
    return {"kind": "widget", "path": ENTRY, "parent": USERWIDGET, "tree": entry_tree()}


def entry_members():
    return {"kind": "members", "path": ENTRY,
            "variables": [t("Owner", "object", cls(PICKER)), t("Kind", "int"), t("Index", "int"),
                          t("Selected", "bool")],
            "functions": [{"name": "Setup", "inputs": [t("NewOwner", "object", cls(PICKER)), t("NewKind", "int"),
                                                        t("NewIndex", "int"), t("Text", "string")]},
                          {"name": "SetBinding", "inputs": [t("Value", "string")]},
                          {"name": "SetLabel", "inputs": [t("Text", "string")]},
                          {"name": "SetSelected", "inputs": [t("On", "bool")]}]}


def g_entry_setup():
    g = G()
    end = g.set_text("Label", txt(g, "@entry.Text"))
    g.flow("entry", g.put("Owner", "@entry.NewOwner"), g.put("Kind", "@entry.NewKind"),
           g.put("Index", "@entry.NewIndex"), end)
    def visibility(after, widget, cond, shown):
        branch = g.br(cond)
        yes = g.f(WIDGET + "SetVisibility", target=g.v(widget), InVisibility=shown)
        no = g.f(WIDGET + "SetVisibility", target=g.v(widget), InVisibility="Collapsed")
        g.after(after, branch)
        g.flow(branch, yes)
        g.flow(branch + ".else", no)
        return [yes, no]
    show = g.ieq("@entry.NewKind", "2")
    is_group = g.br(g.ieq("@entry.NewKind", "2"))
    limit = g.f(UMG + "SizeBox:SetMaxDesiredWidth", target=g.v("EntrySize"), InMaxDesiredWidth="168")
    caption = "@entry.Text"
    long = g.igt(g.rv(KSTR + ":Len", S=caption), "20")
    compact = select_string(g, long, join(g, g.rv(KSTR + ":Left", SourceString=caption, Count="18"), "..."), caption)
    g.flow(end, is_group, g.set_text("Compact", txt(g, compact)),
           g.f(WIDGET + "SetVisibility", target=g.v("Label"), InVisibility="Collapsed"), limit)
    normal = g.f(WIDGET + "SetVisibility", target=g.v("CompactScale"), InVisibility="Collapsed")
    g.flow(is_group + ".else", normal)
    ends = visibility([normal, limit], "BindingBox", show, "HitTestInvisible")
    visibility(ends, "ListenBtnWrap", show, "Visible")
    return g.data()


def g_entry_label():
    g = G()
    g.flow("entry", g.set_text("Label", txt(g, "@entry.Text")))
    return g.data()


def g_entry_selected():
    """Selected: an orange card with black text (the game's chosen option); else dark with light text."""
    g = G()
    on = "@entry.On"
    g.flow("entry", g.put("Selected", on),
           g.f(BORDER + "SetBrushColor", target=g.v("Fill"),
               InBrushColor=g.k("SelectColor", A=colour(ORANGE), B=colour(ENTRY_BG), bPickA=on)),
           g.f(TEXTBLOCK + "SetColorAndOpacity", target=g.v("Label"), InColorAndOpacity=g.slate_of(
               g.k("SelectColor", A=colour(BLACK_TEXT), B=colour(LIGHT_TEXT), bPickA=on))),
           g.f(TEXTBLOCK + "SetColorAndOpacity", target=g.v("Compact"), InColorAndOpacity=g.slate_of(
               g.k("SelectColor", A=colour(BLACK_TEXT), B=colour(LIGHT_TEXT), bPickA=on))),
           g.f(TEXTBLOCK + "SetColorAndOpacity", target=g.v("Binding"), InColorAndOpacity=g.slate_of(
               g.k("SelectColor", A=colour(BLACK_TEXT), B=colour(LIGHT_TEXT), bPickA=on))),
           g.tint("Bar", g.k("SelectColor", A=colour(ORANGE_LIGHT), B=colour(ui.BTN_BAR_DIM), bPickA=on)))
    return g.data()


def g_entry_events():
    g = G()
    for widget, kind in [("Btn", g.v("Kind")), ("ListenBtn", "4")]:
        nid = g.uid("click")
        g.node(nid, "boundevent", widget=widget, name="OnClicked")
        owner = g.v("Owner")
        g.flow(nid, g.br(g.valid(owner)), g.f(cls(PICKER) + ":Clicked", target=owner, NewKind=kind, NewIndex=g.v("Index")))
    g.node("hover", "boundevent", widget="Btn", name="OnHovered")
    g.flow("hover", g.br(g.ieq(g.v("Kind"), "2")), g.br(g.valid(g.v("Owner"))),
           g.f(cls(PICKER) + ":ShowHint", target=g.v("Owner"), Cat=g.v("Index")))
    return g.data()


def g_entry_binding():
    g = G()
    empty = g.br(g.rv(KSTR + ":IsEmpty", InString="@entry.Value"))
    g.flow("entry", g.set_text("Binding", txt(g, "@entry.Value")), empty,
           g.f(WIDGET + "SetVisibility", target=g.v("BindingBox"), InVisibility="Collapsed"))
    g.flow(empty + ".else", g.f(WIDGET + "SetVisibility", target=g.v("BindingBox"), InVisibility="HitTestInvisible"))
    return g.data()


def entry_graphs():
    return {"kind": "graphs", "path": ENTRY,
            "graphs": wired({"Setup": g_entry_setup(), "SetBinding": g_entry_binding(), "SetLabel": g_entry_label(),
                               "SetSelected": g_entry_selected(), "EventGraph": g_entry_events()})}


# ============================================================================= UI/SW_Picker (editor window)

CATEGORIES = ("ALL", "LASER POINTER", "BAR", "BOSCO")
# Path parts of each category after ALL. A bare "Bar" also caught Barley, Barrel and Barrage (game pak, 2026-12-05).
CATEGORY_KEYS = (("Laserpoint",), ("/Bar/", "Shout_Bar", "Beer"), ("Bosco",))
PANEL_W, PANEL_H = 1120, 860


def grid(name, cols, cell_h, slot=None):
    return w("UniformGridPanel", name, True, {"SlotPadding": margin(3, 3, 3, 3),
                                             "MinDesiredSlotHeight": str(cell_h)}, slot)


def section(name, label):
    return text(name, label, CARBON, ui.F_LABEL, LABEL, slot=vslot(pad=(3, 10, 0, 2)))


def picker_tree():
    title = text("Title", MOD.name.upper(), RIFT, ui.F_WINDOW_TITLE, ORANGE, slot=ui.hslot(fill=True))
    close = ui.game_button("CloseBtn", "CLOSE", ui.F_BUTTON, primary=True, width=150, slot=ui.hslot())
    head = hbox("Head", [title, close], slot=vslot())
    sub = text("Sub", "Pick a slot, then click a shout to assign it. The play button previews it.", BODY, ui.F_SUBTITLE, LIGHT_TEXT, slot=vslot(pad=(0, 2, 0, 4)))
    pages = grid("PageGrid", PAGES, 44, slot=vslot())
    slots = grid("SlotGrid", 4, 44, slot=vslot())
    style = ("(BackgroundImageNormal=%s,BackgroundImageHovered=%s,BackgroundImageFocused=%s,"
             "Padding=%s,Font=%s,ForegroundColor=%s)" %
             (ui.brush(ENTRY_BG), ui.brush(DARK), ui.brush(DARK), margin(10, 1, 10, 1),
              font(BODY, 18), slate(LIGHT_TEXT)))
    search = w("EditableTextBox", "Search", True, {"HintText": "Search shouts", "WidgetStyle": style,
                                                    "Padding": margin(10, 1, 10, 1)})
    heading = text("GroupsHeading", "SHOUT", CARBON, ui.F_LABEL, LABEL, var=True, slot=ui.hslot(fill=True))
    search["slot"] = vslot(fill=True)
    search_rule = ui.rule("SearchRule")
    search_box = box("SearchBox", 220, 42, vbox("SearchField", [search_rule, search]),
                     slot=ui.hslot(pad=(3, 0, 7, 0)))
    toolbar = hbox("Tools", [heading, search_box], slot=vslot(pad=(3, 9, 3, 2)))
    categories = grid("CategoryGrid", len(CATEGORIES), 34, slot=vslot())
    divider = box("CategoryRule", None, 1, child=image("CategoryLine", (0.75, 0.48, 0.20, 0.52)),
                  slot=vslot(pad=(3, 3, 3, 4)))
    grids = [w("GridPanel", "Groups%d" % i, True, {"ColumnFill": "(1,1,1,1,1,1)"})
             for i in range(len(CATEGORIES) + 1)]
    switcher = w("WidgetSwitcher", "GroupPages", True, children=grids)
    browse = w("ScrollBox", "Browser", True, slot=vslot(fill=True), children=[switcher])
    note = text("Note", "", BODY, 16, MUTED, var=True, wrap=True, slot=ui.hslot(fill=True))
    reset = ui.game_button("ResetBtn", "RESET PAGE", 18, primary=False, width=145, slot=ui.hslot())
    foot = box("FootBox", None, 48, child=hbox("Foot", [note, reset]), slot=vslot(pad=(0, 8, 0, 0)))
    body = vbox("Body", [head, sub, section("PagesLabel", "PAGE"), pages,
                         section("SlotsLabel", "SLOT"), slots,
                         toolbar, categories, divider, browse, foot])
    panel = ui.panel("Panel", body, fill=ui.DIALOG_BG, pad=(24, 16, 24, 16))
    frame = box("Frame", PANEL_W, PANEL_H, child=panel)
    frame["slot"] = oslot("HAlign_Center", "VAlign_Center")
    dim = image("Backdrop", (ui.VERY_DARK[0], ui.VERY_DARK[1], ui.VERY_DARK[2], 0.6), slot=oslot())
    return w("Overlay", "Root", children=[dim, frame])


def picker_decl():
    return {"kind": "widget", "path": PICKER, "parent": WINDOWWIDGET, "tree": picker_tree(),
            "class_defaults": {"bIsFocusable": "True"}}


def picker_members():
    return {"kind": "members", "path": PICKER,
            "variables": [t("PreviewAudio", "object", "/Script/Engine.AudioComponent"),
                          t("PreviewChoices", "int", array=True), t("Core", "object", cls(CORE)), t("Page", "int"), t("SlotIdx", "int"), t("Built", "bool"),
                          t("PageEntries", "object", cls(ENTRY), array=True),
                          t("SlotEntries", "object", cls(ENTRY), array=True),
                          t("CategoryNames", "string", array=True), t("Categories", "object", cls(ENTRY), array=True), t("Groups", "object", UMG + "GridPanel"),
                          t("Revision", "int"), t("PageRevisions", "int", array=True), t("PageSelections", "int", array=True),
                          t("ActiveGrid", "int"), t("Category", "int"), t("FilteredCategory", "int", default="-1"),
                          t("Group", "int"), t("Candidates", "int", array=True), t("Matches", "int", array=True), t("Query", "string"), t("BatchEnd", "int"), t("SearchBlob", "string"), t("SearchLoaded", "bool"), t("TEntry", "object", cls(ENTRY)), t("TIndex", "int")],
            "functions": [{"name": "Start", "inputs": [t("NewCore", "object", cls(CORE)), t("NewPage", "int"),
                                                        t("NewSlot", "int")]},
                          {"name": "Preview", "inputs": [t("Cat", "int")]}, {"name": "StopPreview"},
                          {"name": "Build"}, {"name": "Refresh"}, {"name": "Filter"}, {"name": "SearchBatch"}, {"name": "StopCatalogTimers"},
                          {"name": "DrawGroups"}, {"name": "QueueGroups"}, {"name": "AppendGroups"}, {"name": "RefreshGroups"},
                          {"name": "RefreshSelection"}, {"name": "MarkGroup", "inputs": [t("Cat", "int"), t("Selected", "bool")]},
                          {"name": "MakeEntry", "inputs": [t("NewKind", "int"), t("NewIndex", "int"),
                                                           t("Text", "string")]},
                          {"name": "ShowHint", "inputs": [t("Cat", "int")]},
                          {"name": "Clicked", "inputs": [t("NewKind", "int"), t("NewIndex", "int")]},
                          
                          {"name": "Say", "inputs": [t("Message", "string"), t("Good", "bool")]}]}


def core_call(g, fn, **pins):
    return g.f(cls(CORE) + ":" + fn, target=g.v("Core"), **pins)


def g_picker_start():
    g = G()
    focus = g.f(UMG + "Widget:SetKeyboardFocus", target=g.me())
    g.flow("entry", g.put("Core", "@entry.NewCore"), g.put("Page", "@entry.NewPage"),
           g.put("SlotIdx", "@entry.NewSlot"), core_call(g, "Discover"), g.f("Build"), g.f("Refresh"), g.f("Filter"),
           focus)
    return g.data()


def g_picker_make_entry():
    """A new entry (TEntry), set up with its kind, index and label."""
    g = G()
    pc = g.rv(UMG + "Widget:GetOwningPlayer")
    make = g.f(WBL + ":Create", WidgetType=cls(ENTRY), OwningPlayer=pc)
    cast, e = g.cast_to(cls(ENTRY), "@%s.ReturnValue" % make)
    g.flow("entry", make, cast, g.put("TEntry", e),
           g.f(cls(ENTRY) + ":Setup", target=g.v("TEntry"), NewOwner=g.me(), NewKind="@entry.NewKind",
               NewIndex="@entry.NewIndex", Text="@entry.Text"))
    return g.data()


def g_picker_build():
    """Create the permanent page, slot and category rows once per window."""
    g = G()
    steps = [g.br(g.not_(g.v("Built"))), g.put("Built", "true"), g.put("Revision", "1"),
             g.f(KARR + ":Array_Resize", TargetArray=g.v("PageRevisions"), Size=str(len(CATEGORIES) + 1)),
             g.f(KARR + ":Array_Resize", TargetArray=g.v("PageSelections"), Size=str(len(CATEGORIES) + 1)),
             g.put("CategoryNames", make_strings(g, CATEGORIES))]
    for p, name in enumerate(catalog.PAGE_NAMES):
        steps += [g.f("MakeEntry", NewKind="0", NewIndex=str(p), Text=name),
                  g.f(KARR + ":Array_Add", TargetArray=g.v("PageEntries"), NewItem=g.v("TEntry")),
                  g.f(UMG + "UniformGridPanel:AddChildToUniformGrid", target=g.v("PageGrid"),
                      Content=g.v("TEntry"), InRow="0", InColumn=str(p))]
    for s in range(N):
        steps += [g.f("MakeEntry", NewKind="1", NewIndex=str(s), Text=""),
                  g.f(KARR + ":Array_Add", TargetArray=g.v("SlotEntries"), NewItem=g.v("TEntry")),
                  g.f(UMG + "UniformGridPanel:AddChildToUniformGrid", target=g.v("SlotGrid"),
                      Content=g.v("TEntry"), InRow=str(s // 4), InColumn=str(s % 4))]
    for i, label in enumerate(CATEGORIES):
        steps += [g.f("MakeEntry", NewKind="8", NewIndex=str(i), Text=label),
                  g.f(KARR + ":Array_Add", TargetArray=g.v("Categories"), NewItem=g.v("TEntry")),
                  g.f(UMG + "UniformGridPanel:AddChildToUniformGrid", target=g.v("CategoryGrid"),
                      Content=g.v("TEntry"), InRow="0", InColumn=str(i))]
    g.flow("entry", *steps)
    return g.data()


def g_picker_refresh():
    """Marks the page, the slot and the shout in that slot; slot entries show their shouts' labels."""
    g = G()
    steps = ["entry"]
    for p in range(PAGES):
        e = g.at(g.v("PageEntries"), str(p))
        steps.append(g.f(cls(ENTRY) + ":SetSelected", target=e, On=g.ieq(g.v("Page"), str(p))))
    base = g.k("Multiply_IntInt", A=g.v("Page"), B=str(N))
    for s in range(N):
        e = g.at(g.v("SlotEntries"), str(s))
        look = core_call(g, "SlotLabel", Index=g.k("Add_IntInt", A=base, B=str(s)))
        steps += [look, g.f(cls(ENTRY) + ":SetLabel", target=e,
                            Text=g.rv(KSTR + ":Concat_StrStr", A="%d   " % (s + 1), B="@%s.Label" % look))]
        steps.append(g.f(cls(ENTRY) + ":SetSelected", target=e, On=g.ieq(g.v("SlotIdx"), str(s))))
    # the catalog index of the shout in the chosen slot
    slot = g.k("Add_IntInt", A=base, B=g.v("SlotIdx"))
    look = core_call(g, "SlotCatalog", Index=slot)
    steps += [look, g.put("TIndex", "@%s.Cat" % look)]
    g.flow(*steps, g.put("Group", g.v("TIndex")), g.br(g.valid(g.v("Groups"))), g.f("RefreshSelection"))
    return g.data()


REG = "/Script/AssetRegistry."
REG_HELP = REG + "AssetRegistryHelpers"
GROUP_BATCH = 24
GROUP_COLS = 6
SEARCH_SCAN_BATCH = 16


def cat_field(g, field):
    return g.v(field, cls(CORE), g.v("Core"))


def string(g, number):
    return g.rv(KSTR + ":Conv_IntToString", InInt=number)


def join(g, *parts):
    value = parts[0]
    for part in parts[1:]:
        value = g.rv(KSTR + ":Concat_StrStr", A=value, B=part)
    return value


def select_string(g, condition, yes, no):
    node = g.uid("select")
    g.node(node, "select", index="bool", type={"type": "string"})
    g.pins(node, {"Index": condition, "Option 0": no, "Option 1": yes})
    return "@" + node + ".ReturnValue"


def loop_range(g, first, last):
    loop = g.uid("range")
    g.node(loop, "macro", name="ForLoop")
    g.pins(loop, {"FirstIndex": first, "LastIndex": last})
    return loop, "@" + loop + ".Index"


def g_discover():
    g = G()
    once = g.br(g.not_(g.v("Discovered")))
    reg = g.rv(REG_HELP + ":GetAssetRegistry")
    query = g.f(REG + "AssetRegistry:GetAssetsByPath", target=reg, PackagePath="/Game/Character/Shouts", bRecursive="true")
    each, data, _ = g.each("@" + query + ".OutAssetData")
    name = lambda field: g.rv(KSTR + ":Conv_NameToString", InName=g.brk("/Script/CoreUObject.AssetData", data, field))
    path = name("ObjectPath")
    valid = g.br(g.and_(g.rv(KSTR + ":EqualEqual_StrStr", A=name("AssetClass"), B="DialogDataAsset"),
                        g.not_(g.rv(KARR + ":Array_Contains", TargetArray=g.v("CatPaths"), ItemToFind=path))))
    label = asset_label(g, name("AssetName"))
    g.flow("entry", once, query, each + ".Exec")
    dwarf = g.br(g.not_(g.rv(KSTR + ":Contains", SearchIn=path, Substring="/MissionControl/")))
    g.flow(each + ".LoopBody", valid, dwarf, g.f(KARR + ":Array_Add", TargetArray=g.v("CatPaths"), NewItem=path),
           g.f(KARR + ":Array_Add", TargetArray=g.v("CatLabels"), NewItem=label))
    members, group_path, index = g.each(g.v("CatPaths"))
    add_all = g.f(KARR + ":Array_Add", TargetArray=g.v("Members0"), NewItem=index)
    g.flow(each + ".Completed", members + ".Exec")
    g.flow(members + ".LoopBody", add_all)
    tails = [add_all]
    for category, keywords in enumerate(CATEGORY_KEYS, 1):
        found = [g.rv(KSTR + ":Contains", SearchIn=group_path, Substring=k, bUseCase="false") for k in keywords]
        any_ = found[0]
        for other in found[1:]:
            any_ = g.or_(any_, other)
        hit = g.br(any_)
        add = g.f(KARR + ":Array_Add", TargetArray=g.v("Members%d" % category), NewItem=index)
        g.after(tails, hit)
        g.flow(hit, add)
        tails = [hit + ".else", add]
    g.flow(members + ".Completed", g.f(KARR + ":Array_Resize", TargetArray=g.v("SearchCache"), Size=g.length(g.v("CatPaths"))),
           g.f(KARR + ":Array_Resize", TargetArray=g.v("HintCache"), Size=g.length(g.v("CatPaths"))),
           g.f(KARR + ":Array_Resize", TargetArray=g.v("SearchOffsets"), Size=str(len(CATEGORIES))),
           g.put("Discovered", "true"))
    return g.data()


def asset_label(g, name):
    label = g.rv(KSTR + ":Replace", SourceString=name, From="Shout_", To="")
    return g.rv(KSTR + ":Replace", SourceString=label, From="_", To=" ")


def g_bindings():
    g = G()
    each, path, i = g.each(setting(g, "Shouts"))
    match = g.br(g.rv(KSTR + ":EqualEqual_StrStr", A=path, B=g.at(g.v("CatPaths"), "@entry.Cat")))
    page = string(g, g.k("Add_IntInt", A=g.k("Divide_IntInt", A=i, B=str(N)), B="1"))
    slot = string(g, g.k("Add_IntInt", A=g.k("Percent_IntInt", A=i, B=str(N)), B="1"))
    bound = g.rv(KARR + ":Array_Contains", TargetArray=setting(g, "Shouts"), ItemToFind=g.at(g.v("CatPaths"), "@entry.Cat"))
    g.flow("entry", g.put("Badge", ""), g.br(bound), each + ".Exec")
    g.flow(each + ".LoopBody", match, g.put("Badge", join(g, g.v("Badge"), "  P", page, ".", slot)))
    return g.data()


def single_line(g, text):
    value = g.rv(KTXT + ":Conv_TextToString", InText=text)
    value = g.rv(KSTR + ":Replace", SourceString=value, From="\r\n", To=" ")
    value = g.rv(KSTR + ":Replace", SourceString=value, From="\r", To=" ")
    return g.rv(KSTR + ":Replace", SourceString=value, From="\n", To=" ")


def g_filter():
    g = G()
    stop = g.f(KSL + ":K2_ClearTimer", Object=g.me(), FunctionName="SearchBatch")
    cat_loop, button, ci = g.each(g.v("Categories"))
    switch = g.uid("category")
    g.node(switch, "switchint", n=len(CATEGORIES), start=0)
    g.pins(switch, {"Selection": g.v("Category")})
    text = g.rv(UMG + "EditableTextBox:GetText", target=g.v("Search"))
    query = single_line(g, text)
    trimmed = g.rv(KSTR + ":Trim", SourceString=g.rv(KSTR + ":TrimTrailing", SourceString=query))
    same = g.br(g.and_(g.ieq(g.v("FilteredCategory"), g.v("Category")),
                       g.rv(KSTR + ":EqualEqual_StrStr", A=g.v("Query"), B=trimmed)))
    g.flow("entry", stop, g.f(KSL + ":K2_ClearTimer", Object=g.me(), FunctionName="Filter"), same)
    resumed = g.f("QueueGroups")
    g.flow(same, resumed)
    g.flow(same + ".else", g.f(KSL + ":K2_ClearTimer", Object=g.me(), FunctionName="AppendGroups"),
           g.put("FilteredCategory", g.v("Category")), g.put("Query", trimmed),
           g.f(UMG + "ScrollBox:ScrollToStart", target=g.v("Browser")), cat_loop + ".Exec")
    g.flow(cat_loop + ".LoopBody", g.f(cls(ENTRY) + ":SetSelected", target=button, On=g.ieq(ci, g.v("Category"))))
    g.flow(cat_loop + ".Completed", switch + ".execute")
    query = g.v("Query")
    search = g.br(g.not_(g.rv(KSTR + ":IsEmpty", InString=query)))
    for i in range(len(CATEGORIES)):
        g.flow(switch + "." + str(i), g.put("Matches", cat_field(g, "Members%d" % i)), search)
    show = g.f("DrawGroups")
    g.flow(search + ".else", show)
    # Show name and cached subtitle hits immediately.
    candidates = g.put("Candidates", g.v("Matches"))
    each, idx, _ = g.each(g.v("Candidates"))
    label = g.at(cat_field(g, "CatLabels"), idx)
    subtitle = g.at(cat_field(g, "SearchCache"), idx)
    hit = g.or_(g.rv(KSTR + ":Contains", SearchIn=label, Substring=query),
                g.rv(KSTR + ":Contains", SearchIn=subtitle, Substring=query))
    g.flow(search, candidates, g.f(KARR + ":Array_Clear", TargetArray=g.v("Matches")), each + ".Exec")
    g.flow(each + ".LoopBody", g.br(hit), g.f(KARR + ":Array_Add", TargetArray=g.v("Matches"), NewItem=idx))
    g.flow(each + ".Completed", show)
    offset = g.at(cat_field(g, "SearchOffsets"), g.v("Category"))
    needs_index = g.br(g.and_(g.not_(g.rv(KSTR + ":IsEmpty", InString=query)),
                              g.has_index(g.v("Candidates"), offset)))
    g.after([show, resumed], needs_index)
    g.flow(needs_index, g.f("Say", Message="Searching voice lines...", Good="false"),
           g.f(KSL + ":K2_SetTimer", Object=g.me(), FunctionName="SearchBatch", Time="0.025", bLooping="false"))
    g.flow(needs_index + ".else", g.f("Say", Message=join(g, string(g, g.length(g.v("Matches"))), " groups"), Good="false"))
    return g.data()


def g_search_batch():
    """Scan only the selected category and load at most one dialog per timer callback."""
    g = G()
    loop, _ = loop_range(g, "1", str(SEARCH_SCAN_BATCH))
    candidates = g.v("Candidates")
    offsets = cat_field(g, "SearchOffsets")
    category = g.v("Category")
    offset = g.at(offsets, category)
    i = g.at(candidates, offset)
    ready = g.br(g.and_(g.not_(g.v("SearchLoaded")), g.has_index(candidates, offset)))
    cache = cat_field(g, "SearchCache")
    cached = g.at(cache, i)
    missing = g.br(g.rv(KSTR + ":IsEmpty", InString=cached))
    load, cast, dlg = soft(g, g.at(cat_field(g, "CatPaths"), i), DIALOG)
    lines, entry, _ = g.each(g.v("Entries", DIALOG, dlg))
    line = single_line(g, g.brk(DIALOGSTRUCT, entry, "Text"))
    save = g.f(KARR + ":Array_Set", TargetArray=cache, Index=i, Item=g.v("SearchBlob"))
    advance = g.f(KARR + ":Array_Set", TargetArray=offsets, Index=category,
                  Item=g.k("Add_IntInt", A=offset, B="1"))
    g.flow("entry", g.put("SearchLoaded", "false"), loop + ".execute")
    g.flow(loop + ".LoopBody", ready, missing, g.put("SearchLoaded", "true"), g.put("SearchBlob", " "), load)
    g.flow(cast, lines + ".Exec")
    g.flow(lines + ".LoopBody", g.br(g.brk(DIALOGSTRUCT, entry, "Enabled")),
           g.put("SearchBlob", join(g, g.v("SearchBlob"), "\n", line)))
    g.after([lines + ".Completed", cast + ".CastFailed"], save)
    hit = g.br(g.rv(KSTR + ":Contains", SearchIn=g.v("SearchBlob"), Substring=g.v("Query")))
    add = g.f(KARR + ":Array_AddUnique", TargetArray=g.v("Matches"), NewItem=i)
    queue = g.f("QueueGroups")
    g.flow(save, hit, add, queue)
    g.after([queue, hit + ".else", missing + ".else"], advance)
    done = g.br(g.not_(g.has_index(candidates, offset)))
    g.flow(loop + ".Completed", done, g.f("Say", Message=join(g, string(g, g.length(g.v("Matches"))), " groups"), Good="false"))
    g.flow(done + ".else", g.f(KSL + ":K2_SetTimer", Object=g.me(), FunctionName="SearchBatch",
                              Time="0.025", bLooping="false"))
    return g.data()


def g_stop_catalog_timers():
    g = G()
    g.flow("entry", *(g.f(KSL + ":K2_ClearTimer", Object=g.me(), FunctionName=name)
                     for name in ("AppendGroups", "SearchBatch", "Filter")))
    return g.data()


def g_draw_groups():
    g = G()
    panel = g.v("Groups")
    category = g.at(g.v("CategoryNames"), g.v("Category"))
    title = select_string(g, g.ieq(g.v("Category"), "0"), "SHOUT", join(g, "SHOUT   /   ", category))
    search = g.not_(g.rv(KSTR + ":IsEmpty", InString=g.v("Query")))
    page = g.k("SelectInt", A=str(len(CATEGORIES)), B=g.v("Category"), bPickA=search)
    pick = g.f(UMG + "WidgetSwitcher:SetActiveWidgetIndex", target=g.v("GroupPages"), Index=page)
    panel_cast, selected = g.cast_to(UMG + "GridPanel", g.rv(UMG + "WidgetSwitcher:GetActiveWidget", target=g.v("GroupPages")))
    clear_search = g.br(search)
    g.flow("entry", g.put("ActiveGrid", page), pick, panel_cast, g.put("Groups", selected),
           g.set_text("GroupsHeading", txt(g, title)), clear_search)
    clear = g.f(UMG + "PanelWidget:ClearChildren", target=panel)
    g.flow(clear_search, clear)
    dirty = g.br(g.ine(g.at(g.v("PageRevisions"), page), g.v("Revision")))
    g.after([clear_search + ".else", clear], dirty)
    refresh = g.f("RefreshGroups")
    g.flow(dirty, refresh)
    pending = g.br(g.igt(g.length(g.v("Matches")), g.rv(UMG + "PanelWidget:GetChildrenCount", target=panel)))
    select = g.f("RefreshSelection")
    g.flow(dirty + ".else", select)
    g.after([refresh, select], pending)
    g.flow(pending, g.f("AppendGroups"))
    return g.data()


def g_queue_groups():
    g = G()
    count = g.rv(UMG + "PanelWidget:GetChildrenCount", target=g.v("Groups"))
    pending = g.br(g.igt(g.length(g.v("Matches")), count))
    active = g.rv(KSL + ":K2_IsTimerActive", Object=g.me(), FunctionName="AppendGroups")
    g.flow("entry", pending, g.br(g.not_(active)),
           g.f(KSL + ":K2_SetTimer", Object=g.me(), FunctionName="AppendGroups", Time="0.025", bLooping="false"))
    return g.data()


def g_append_groups():
    g = G()
    panel = g.v("Groups")
    count = g.rv(UMG + "PanelWidget:GetChildrenCount", target=panel)
    total = g.length(g.v("Matches"))
    end = g.k("Min", A=g.k("Add_IntInt", A=count, B=str(GROUP_BATCH - 1)), B=g.k("Subtract_IntInt", A=total, B="1"))
    loop, pos = loop_range(g, count, g.v("BatchEnd"))
    g.flow("entry", g.put("BatchEnd", end), loop + ".execute")
    g.flow(loop + ".Completed", g.f(KSL + ":K2_ClearTimer", Object=g.me(), FunctionName="AppendGroups"),
           g.f("QueueGroups"))
    row = g.k("Divide_IntInt", A=pos, B=str(GROUP_COLS))
    col = g.k("Percent_IntInt", A=pos, B=str(GROUP_COLS))
    i = g.at(g.v("Matches"), pos)
    add = g.f(UMG + "GridPanel:AddChildToGrid", target=panel, Content=g.v("TEntry"), InRow=row, InColumn=col)
    cell = "@" + add + ".ReturnValue"
    picked = g.ieq(i, g.v("Group"))
    label = g.at(cat_field(g, "CatLabels"), i)
    g.flow(loop + ".LoopBody", core_call(g, "Bindings", Cat=i), g.f("MakeEntry", NewKind="2", NewIndex=i, Text=label),
           add, g.f(UMG + "GridSlot:SetHorizontalAlignment", target=cell, InHorizontalAlignment="HAlign_Left"),
           g.f(UMG + "GridSlot:SetPadding", target=cell, InPadding=margin(2, 4, 2, 4)),
           g.f(cls(ENTRY) + ":SetBinding", target=g.v("TEntry"), Value=cat_field(g, "Badge")),
           g.f(cls(ENTRY) + ":SetSelected", target=g.v("TEntry"), On=picked))
    return g.data()


def g_refresh_groups():
    g = G()
    panel = g.v("Groups")
    count = g.rv(UMG + "PanelWidget:GetChildrenCount", target=panel)
    loop, pos = loop_range(g, "0", g.k("Subtract_IntInt", A=count, B="1"))
    cast, button = g.cast_to(cls(ENTRY), g.rv(UMG + "PanelWidget:GetChildAt", target=panel, Index=pos))
    i = g.v("Index", cls(ENTRY), button)
    g.flow("entry", g.f(KARR + ":Array_Set", TargetArray=g.v("PageRevisions"), Index=g.v("ActiveGrid"), Item=g.v("Revision")),
           g.f(KARR + ":Array_Set", TargetArray=g.v("PageSelections"), Index=g.v("ActiveGrid"), Item=g.v("Group")),
           loop + ".execute")
    g.flow(loop + ".LoopBody", cast, core_call(g, "Bindings", Cat=i),
           g.f(cls(ENTRY) + ":SetBinding", target=button, Value=cat_field(g, "Badge")),
           g.f(cls(ENTRY) + ":SetSelected", target=button, On=g.ieq(i, g.v("Group"))))
    return g.data()


def g_refresh_selection():
    g = G()
    selections = g.v("PageSelections")
    page = g.v("ActiveGrid")
    previous = g.at(selections, page)
    current = g.v("Group")
    g.flow("entry", g.br(g.ine(previous, current)), g.f("MarkGroup", Cat=previous, Selected="false"),
           g.f("MarkGroup", Cat=current, Selected="true"),
           g.f(KARR + ":Array_Set", TargetArray=selections, Index=page, Item=current))
    return g.data()


def g_mark_group():
    g = G()
    position = g.rv(KARR + ":Array_Find", TargetArray=g.v("Matches"), ItemToFind="@entry.Cat")
    panel = g.v("Groups")
    count = g.rv(UMG + "PanelWidget:GetChildrenCount", target=panel)
    valid = g.br(g.and_(g.igt(position, "-1"), g.k("Less_IntInt", A=position, B=count)))
    cast, button = g.cast_to(cls(ENTRY), g.rv(UMG + "PanelWidget:GetChildAt", target=panel, Index=position))
    g.flow("entry", valid, cast, g.f(cls(ENTRY) + ":SetSelected", target=button, On="@entry.Selected"))
    return g.data()


def g_picker_clicked():
    g = G()
    sw = g.uid("switch")
    g.node(sw, "switchint", n=9, start=0)
    idx = "@entry.NewIndex"
    g.pins(sw, {"Selection": "@entry.NewKind"})
    g.flow("entry", sw + ".execute")
    for kind, field in [(0, "Page"), (1, "SlotIdx")]:
        g.flow(sw + "." + str(kind), g.br(g.ine(g.v(field), idx)), g.put(field, idx), g.f("Refresh"))
    slot = g.k("Add_IntInt", A=g.k("Multiply_IntInt", A=g.v("Page"), B=str(N)), B=g.v("SlotIdx"))
    g.flow(sw + ".2", g.br(g.ine(g.v("Group"), idx)), core_call(g, "Assign", Slot=slot, Cat=idx),
           g.put("Revision", g.k("Add_IntInt", A=g.v("Revision"), B="1")), g.f("Refresh"), g.f("RefreshGroups"))
    g.flow(sw + ".4", g.f("Preview", Cat=idx))
    g.flow(sw + ".8", g.br(g.ine(g.v("Category"), idx)), g.put("Category", idx), g.f("Filter"))
    return g.data()


# Catalog browsing and voice selection graphs.
def g_stop_preview():
    g = G()
    component = g.v("PreviewAudio")
    active = g.br(g.valid(component))
    clear = g.put("PreviewAudio")
    g.flow("entry", active, g.f("/Script/Engine.AudioComponent:Stop", target=component), clear)
    g.flow(active + ".else", clear)
    return g.data()


def g_preview():
    g = G()
    choices = g.v("PreviewChoices")
    load, cast, dialog = soft(g, g.at(cat_field(g, "CatPaths"), "@entry.Cat"), DIALOG)
    entries = g.v("Entries", DIALOG, dialog)
    each, entry, index = g.each(entries)
    def clip(item):
        return g.brk(DIALOGSTRUCT, item, "audio")
    path = g.rv(KSL + ":Conv_SoftObjectReferenceToString", SoftObjectReference=clip(entry))
    audible = g.and_(g.brk(DIALOGSTRUCT, entry, "Enabled"), g.not_(g.rv(KSTR + ":IsEmpty", InString=path)))
    g.flow("entry", g.f("StopPreview"), g.f(KARR + ":Array_Clear", TargetArray=choices), load)
    g.flow(cast, each + ".Exec")
    g.flow(each + ".LoopBody", g.br(audible), g.f(KARR + ":Array_Add", TargetArray=choices, NewItem=index))
    available = g.br(g.igt(g.length(choices), "0"))
    pick = g.k("RandomInteger", Max=g.length(choices))
    sound = g.f(KSL + ":LoadAsset_Blocking", Asset=clip(g.at(entries, g.at(choices, pick))))
    as_sound, cue = g.cast_to(SOUND, "@" + sound + ".ReturnValue")
    play = g.f(GS + ":SpawnSound2D", Sound=cue, VolumeMultiplier="1", PitchMultiplier="1", bAutoDestroy="true")
    g.flow(each + ".Completed", available, sound, as_sound, play, g.put("PreviewAudio", "@" + play + ".ReturnValue"))
    missing = g.f("Say", Message="No playable audio for this shout.", Good="false")
    g.after([available + ".else", cast + ".CastFailed", as_sound + ".CastFailed"], missing)
    return g.data()


def g_show_hint():
    g = G()
    cat = "@entry.Cat"
    cache = cat_field(g, "HintCache")
    hint = g.at(cache, cat)
    missing = g.br(g.rv(KSTR + ":IsEmpty", InString=hint))
    load, cast, dialog = soft(g, g.at(cat_field(g, "CatPaths"), cat), DIALOG)
    entries = g.v("Entries", DIALOG, dialog)
    first = g.brk(DIALOGSTRUCT, g.at(entries, "0"), "Text")
    line = g.rv(KTXT + ":Conv_TextToString", InText=first)
    short = g.rv(KSTR + ":Left", SourceString=line, Count="72")
    suffix = select_string(g, g.igt(g.rv(KSTR + ":Len", S=line), "72"), "...", "")
    available = g.br(g.has_index(entries, "0"))
    summary = join(g, short, suffix, "    /    ", string(g, g.length(entries)), " voice lines")
    save = g.f(KARR + ":Array_Set", TargetArray=cache, Index=cat, Item=summary)
    save_empty = g.f(KARR + ":Array_Set", TargetArray=cache, Index=cat, Item="No voice lines.")
    show = g.f("Say", Good="false", Message=hint)
    g.flow("entry", g.br(g.has_index(cache, cat)), missing, load)
    g.flow(cast, available, save)
    g.after([available + ".else", cast + ".CastFailed"], save_empty)
    g.after([missing + ".else", save, save_empty], show)
    return g.data()


def g_picker_say():
    g = G()
    c = g.k("SelectColor", A=colour(ui.GOOD), B=colour(MUTED), bPickA="@entry.Good")
    g.flow("entry", g.set_text("Note", txt(g, "@entry.Message")),
           g.f(TEXTBLOCK + "SetColorAndOpacity", target=g.v("Note"), InColorAndOpacity=g.slate_of(c)))
    return g.data()


def g_picker_events():
    g = G()
    g.node("close", "boundevent", widget="CloseBtn", name="OnClicked")
    g.flow("close", g.f(WINDOWWIDGET + ":CloseThisWindow"))
    g.node("reset", "boundevent", widget="ResetBtn", name="OnClicked")
    ok = g.br(g.valid(g.v("Core")))
    g.flow("reset", ok, core_call(g, "ResetPage", Page=g.v("Page")),
           g.put("Revision", g.k("Add_IntInt", A=g.v("Revision"), B="1")), g.f("Refresh"), g.f("RefreshGroups"),
           g.f("Say", Message="The page has its default shouts again.", Good="true"))
    g.node("query", "boundevent", widget="Search", name="OnTextChanged")
    g.flow("query", g.br(g.valid(g.v("Core"))),
           g.f(KSL + ":K2_ClearTimer", Object=g.me(), FunctionName="SearchBatch"),
           g.f(KSL + ":K2_SetTimer", Object=g.me(), FunctionName="Filter", Time="0.18", bLooping="false"))
    g.node("closed", "event", name="OnClosed", **{"class": WINDOWWIDGET})
    g.flow("closed", g.f("StopPreview"), g.f("StopCatalogTimers"))
    g.node("destroy", "event", name="Destruct", **{"class": USERWIDGET})
    g.flow("destroy", g.f("StopPreview"), g.f("StopCatalogTimers"))
    ui.press_feedback(g, "ResetBtn")
    return g.data()


def picker_graphs():
    return {"kind": "graphs", "path": PICKER,
            "graphs": wired({"Start": g_picker_start(), "MakeEntry": g_picker_make_entry(),
                               "Build": g_picker_build(), "Refresh": g_picker_refresh(),
                               "Clicked": g_picker_clicked(), "ShowHint": g_show_hint(), "Preview": g_preview(), "StopPreview": g_stop_preview(),
                               "Filter": g_filter(), "SearchBatch": g_search_batch(), "StopCatalogTimers": g_stop_catalog_timers(),
                               "DrawGroups": g_draw_groups(), "QueueGroups": g_queue_groups(), "AppendGroups": g_append_groups(), "RefreshGroups": g_refresh_groups(),
                               "RefreshSelection": g_refresh_selection(), "MarkGroup": g_mark_group(),
                               "Say": g_picker_say(), "EventGraph": g_picker_events()})}


# ============================================================================= SW_Keys (input while open)

KEY_ACTIONS = [("MouseScrollUp", "Turn", {"Dir": "-1"}), ("MouseScrollDown", "Turn", {"Dir": "1"}),
               ("Q", "Turn", {"Dir": "-1"}), ("E", "Turn", {"Dir": "1"}),
               ("LeftMouseButton", "Click", {})] + \
              [(name, "Quick", {"Slot": str(i)}) for i, name in
               enumerate(["One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight"])]


def keys_decl():
    return {"kind": "blueprint", "path": KEYS, "parent": ACTOR, "class_defaults": {"InputPriority": "100"}}


def keys_members():
    return {"kind": "members", "path": KEYS, "variables": [t("Core", "object", cls(CORE))], "functions": []}


def keys_graphs():
    g = G()
    wheel = g.v("Wheel", cls(CORE), g.v("Core"))
    for axis in ("MouseX", "MouseY"):
        g.node(axis, "inputaxiskey", key=axis, consume=True)
        g.flow(axis + ".then", g.put(axis, g.fadd(g.v(axis, cls(WHEEL), wheel), "@" + axis + ".AxisValue"), cls(WHEEL), wheel))
    for n, (key, fn, pins) in enumerate(KEY_ACTIONS):
        k = "key%d" % n
        g.node(k, "inputkey", key=key, consume=True)
        ok = g.br(g.valid(g.v("Core")))
        g.flow(k + ".Pressed", ok, g.f(cls(CORE) + ":" + fn, target=g.v("Core"), **pins))
    # MenuBack also uses RMB: consume the press and open the editor on the release, so the window does not get
    # the release and close again.
    core = g.v("Core")
    g.node("editClick", "inputkey", key="RightMouseButton", consume=True)
    g.flow("editClick.Pressed", g.br(g.valid(core)), g.put("EditHeld", "true", cls(CORE), core))
    g.flow("editClick.Released", g.br(g.valid(core)), g.br(g.v("EditHeld", cls(CORE), core)),
           g.f(cls(CORE) + ":Edit", target=core))
    # Release on the component that consumes the wheel's shortcuts. A raw release also
    # works after a modifier is up or the player's binding has changed since the press.
    g.node("shout", "inputaction", action=SHOUT_ACTION, consume=False)
    g.node("key", "inputkey", key="AnyKey", consume=False)
    core = g.v("Core")
    for event in ("shout", "key"):
        g.flow(event + ".Released", g.br(g.valid(core)),
               g.f(cls(CORE) + ":Release", target=core, ReleasedKey="@" + event + ".Key"))
    return {"kind": "graphs", "path": KEYS, "graphs": wired({"EventGraph": g.data()})}


# ============================================================================= SW_Mod (core)

VOICE_LIMIT = "/Script/Engine.SoundConcurrency"
SET_LIB = "/Script/Engine.BlueprintSetLibrary:"


def core_members():
    return [
        t("VoiceLimit", "object", VOICE_LIMIT), t("LimitedGroupPaths", "string", array=True),
        t("LimitedSoundPaths", "string", array=True),
        t("LimitedSounds", "object", SOUND, array=True), t("Overrides", "object", SOUND, array=True),
        t("ModVersion", "string", default=MOD.full_version),
        t("Wheel", "object", cls(WHEEL)), t("PickerWindow", "object", cls(PICKER)), t("Keys", "object", cls(KEYS)), t("Ctrl", "object", PC),
        t("WheelKey", "struct", KEY), t("IsOpen", "bool"), t("EditHeld", "bool"),
        t("LookBlocked", "bool"), t("Page", "int"),
        t("CatPaths", "string", array=True), t("CatLabels", "string", array=True),
        t("PageNames", "string", array=True), t("Defaults", "string", array=True), t("TIdx", "int"),
        t("TLabels", "string", array=True), t("TSlotLabel", "string"), t("Discovered", "bool"), t("SearchOffsets", "int", array=True),
        *(t("Members%d" % i, "int", array=True) for i in range(len(CATEGORIES))), t("Badge", "string"),
        t("SearchCache", "string", array=True), t("HintCache", "string", array=True),
    ]


# Snapshot these values as function arguments before touching the shared game objects.
MANUAL_SHOUT_SETTINGS = (
    (DIALOG, "Dialog", "ShoutChance", "1"),
    (DIALOG, "Dialog", "ShoutDelay", "0"),
    (DIALOG, "Dialog", "ShoutCoolDown", "0"),
    (COMMS, "Comms", "MinShoutDelay", "0"),
)


def core_functions():
    return [
        {"name": "Bindings", "inputs": [t("Cat", "int")]}, {"name": "Discover"}, {"name": "ApplySettings"}, {"name": "BuildCatalog"}, {"name": "FixSlots"},
        {"name": "Hook"}, {"name": "Watch"}, {"name": "Press", "inputs": [t("PressedKey", "struct", KEY)]},
        {"name": "Release", "inputs": [t("ReleasedKey", "struct", KEY)]}, {"name": "TryOpen"}, {"name": "OpenWheel"},
        {"name": "CloseWheel", "inputs": [t("Said", "bool")]},
        {"name": "ShowPage", "inputs": [t("Dir", "int")]},
        {"name": "Turn", "inputs": [t("Dir", "int")]},
        {"name": "Quick", "inputs": [t("Slot", "int")]},
        {"name": "Commit"}, {"name": "Click"}, {"name": "Edit"},
        {"name": "Look", "inputs": [t("Block", "bool")]},
        {"name": "Say", "inputs": [t("Path", "string")]},
        {"name": "LimitGroup", "inputs": [t("Dialog", "object", DIALOG), t("Path", "string")]},
        {"name": "ReleaseVoiceLimits"},
        {"name": "SendManualShout", "inputs": [t("Dialog", "object", DIALOG), t("Comms", "object", COMMS),
                                               t("Path", "string")]
         + [t("Old" + field, "float") for _, _, field, _ in MANUAL_SHOUT_SETTINGS]},
        {"name": "Assign", "inputs": [t("Slot", "int"), t("Cat", "int")]},
        {"name": "ResetPage", "inputs": [t("Page", "int")]},
        {"name": "SlotLabel", "inputs": [t("Index", "int")], "outputs": [t("Label", "string")]},
        {"name": "SlotCatalog", "inputs": [t("Index", "int")], "outputs": [t("Cat", "int")]},
        {"name": "OpenPicker", "inputs": [t("NewPage", "int"), t("NewSlot", "int")]},
    ]


def setting(g, name):
    return g.v(name, SETTINGS_CLS, g.v("Settings"))


def slots(g):
    return g.v("Shouts", SETTINGS_CLS, g.v("Settings"))


def make_strings(g, values):
    nid = g.uid("arr")
    g.node(nid, "makearray", n=len(values))
    g.pins(nid, {"[%d]" % i: v for i, v in enumerate(values)})
    return "@%s.Array" % nid


def g_build_catalog():
    """The catalog, page names and default slots as arrays (shout_catalog.py)."""
    g = G()
    g.flow("entry", g.put("CatPaths", make_strings(g, [p for _, p in catalog.CATALOG])),
           g.put("CatLabels", make_strings(g, [label for label, _ in catalog.CATALOG])),
           g.put("PageNames", make_strings(g, catalog.PAGE_NAMES)),
           g.put("Defaults", make_strings(g, catalog.DEFAULT_SLOTS)))
    return g.data()


def g_fix_slots():
    """Keep saved assignments and fill empty or missing slots from the default pages."""
    g = G()
    ok = g.br(g.valid(g.v("Settings")))
    saved = slots(g)
    size = PAGES * N
    loop, i = loop_range(g, "0", str(size - 1))
    empty = g.br(g.rv(KSTR + ":IsEmpty", InString=g.at(saved, i)))
    g.flow("entry", ok, g.f(KARR + ":Array_Resize", TargetArray=saved, Size=str(size)), loop + ".execute")
    g.flow(loop + ".LoopBody", empty, g.f(KARR + ":Array_Set", TargetArray=saved, Index=i,
                                         Item=g.at(g.v("Defaults"), i)))
    return g.data()


def g_hook():
    """Bind to the controller possessing the local dwarf after travel. Reuse the key actor."""
    g = G()
    pc = g.rv(GS + ":GetPlayerController", PlayerIndex="0")
    dwarf = g.rv(GFL + ":GetLocalPlayerCharacter")
    pawn = g.rv(CONTROLLER + ":K2_GetPawn", target=pc)
    has = g.br(g.valid(pc))
    ready = g.br(g.and_(g.valid(dwarf), g.k("EqualEqual_ObjectObject", A=pawn, B=dwarf)))
    retry = g.f(KSL + ":K2_SetTimer", Object=g.me(), FunctionName="Hook", Time=num(HOOK_EVERY), bLooping="false")
    changed = g.br(g.k("NotEqual_ObjectObject", A=pc, B=g.v("Ctrl")))
    old = g.br(g.valid(g.v("Ctrl")))
    disable = g.f(ACTOR + ":DisableInput", target=g.me(), PlayerController=g.v("Ctrl"))
    opened = g.br(g.v("IsOpen"))
    close = g.f("CloseWheel", Said="false")
    widget = g.br(g.valid(g.v("Wheel")))
    remove = g.f(WIDGET + "RemoveFromParent", target=g.v("Wheel"))
    clear = g.put("Wheel")
    needs_keys = g.br(g.not_(g.valid(g.v("Keys"))))
    stop = g.f(KSL + ":K2_ClearTimer", Object=g.me(), FunctionName="Hook")
    keep = g.put("Ctrl", pc)
    listen = g.f(ACTOR + ":EnableInput", target=g.me(), PlayerController=g.v("Ctrl"))
    xform = g.rv(KML + ":MakeTransform")
    spawn = g.f(GS + ":BeginDeferredActorSpawnFromClass", ActorClass=cls(KEYS), SpawnTransform=xform,
                CollisionHandlingOverride="AlwaysSpawn", Owner=g.me())
    finish = g.f(GS + ":FinishSpawningActor", Actor="@%s.ReturnValue" % spawn, SpawnTransform=xform)
    cast, keys = g.cast_to(cls(KEYS), "@%s.ReturnValue" % finish)
    g.flow("entry", has, ready, stop, changed, old, opened, close, disable)
    g.after([has + ".else", ready + ".else", cast + ".CastFailed"], retry)
    g.flow(opened + ".else", disable)
    g.after([old + ".else", disable], widget)
    g.flow(widget, remove, clear)
    g.after([clear, widget + ".else"], keep)
    g.flow(keep, listen, needs_keys)
    g.flow(changed + ".else", needs_keys)
    g.flow(needs_keys, spawn, finish, cast, g.put("Keys", keys),
           g.put("Core", g.me(), cls(KEYS), g.v("Keys")))
    return g.data()


def g_press():
    g = G()
    on = g.br(g.and_(g.and_(g.valid(g.v("Settings")), setting(g, "Enabled")), g.not_(g.v("IsOpen"))))
    timer = g.f(KSL + ":K2_SetTimer", Object=g.me(), FunctionName="TryOpen",
                Time=g.fmax(setting(g, "HoldTime"), "0.05"), bLooping="false")
    g.flow("entry", on, g.put("WheelKey", "@entry.PressedKey"), timer)
    return g.data()


def g_release():
    g = G()
    same = g.rv(KINPUT + ":EqualEqual_KeyKey", A="@entry.ReleasedKey", B=g.v("WheelKey"))
    open_ = g.br(g.and_(g.v("IsOpen"), same))
    no_window = g.br(g.not_(g.valid(g.rv(GFL + ":GetTopWindow"))))
    g.flow("entry", open_, g.br(g.not_(g.v("EditHeld"))), no_window, g.f("Commit"))
    g.flow(no_window + ".else", g.f("CloseWheel", Said="false"))
    return g.data()


def g_try_open():
    """Still held, a dwarf of our own, no game window (terminal, menu, chat) in front: open."""
    g = G()
    held = g.rv(PC + ":IsInputKeyDown", target=g.v("Ctrl"), Key=g.v("WheelKey"))
    dwarf = g.valid(g.rv(GFL + ":GetLocalPlayerCharacter"))
    no_window = g.not_(g.valid(g.rv(GFL + ":GetTopWindow")))
    ok = g.br(g.and_(g.valid(g.v("Ctrl")), g.and_(g.and_(held, dwarf), no_window)))
    g.flow("entry", ok, g.f("OpenWheel"))
    return g.data()


def g_open_wheel():
    g = G()
    has = g.br(g.valid(g.v("Wheel")))
    make = g.f(WBL + ":Create", WidgetType=cls(WHEEL), OwningPlayer=g.v("Ctrl"))
    cast, wheel = g.cast_to(cls(WHEEL), "@%s.ReturnValue" % make)
    made = [make, cast, g.put("Wheel", wheel),
            g.f(UMG + "UserWidget:AddToViewport", target=g.v("Wheel"), ZOrder=str(ZORDER)),
            g.f(cls(WHEEL) + ":Prepare", target=g.v("Wheel")), g.f("ApplySettings")]
    ctrl = g.v("Ctrl")
    tags = g.v("Tags", ACTOR, ctrl)
    available = g.not_(g.rv(ACTOR + ":ActorHasTag", target=ctrl, Tag="DRGToolkit.DanceWheel.Open"))
    show = [g.f(KARR + ":Array_AddUnique", TargetArray=tags, NewItem="DRGToolkit.ShoutWheel.Open"), g.put("IsOpen", "true"), g.f(cls(WHEEL) + ":Open", target=g.v("Wheel")), g.f("ShowPage", Dir="0"),
            g.f("Look", Block="true"), g.f(KSL + ":K2_SetTimer", Object=g.me(), FunctionName="Watch",
                                           Time=num(WATCH_EVERY), bLooping="true")]
    keys = g.br(g.valid(g.v("Keys")))
    enable = g.f(ACTOR + ":EnableInput", target=g.v("Keys"), PlayerController=g.v("Ctrl"))
    g.flow("entry", g.br(g.valid(ctrl)), g.br(available), has, *show, keys, enable)
    g.flow(has + ".else", *made, show[0])
    return g.data()


def g_watch():
    """While open, WATCH_EVERY: a release that never reached us (a menu or window took the input) closes the
    wheel and gives the camera back."""
    g = G()
    held = g.rv(PC + ":IsInputKeyDown", target=g.v("Ctrl"), Key=g.v("WheelKey"))
    edit_down = g.rv(PC + ":IsInputKeyDown", target=g.v("Ctrl"), Key="RightMouseButton")
    held = g.or_(g.and_(g.v("EditHeld"), edit_down), g.and_(g.not_(g.v("EditHeld")), held))
    window = g.valid(g.rv(GFL + ":GetTopWindow"))
    lost = g.br(g.and_(g.v("IsOpen"), g.or_(g.not_(g.and_(g.valid(g.v("Ctrl")), held)), window)))
    g.flow("entry", lost, g.f("CloseWheel", Said="false"))
    return g.data()


def g_close_wheel():
    g = G()
    has = g.br(g.valid(g.v("Wheel")))
    keys = g.br(g.valid(g.v("Keys")))
    g.flow("entry", g.f(KARR + ":Array_RemoveItem", TargetArray=g.v("Tags", ACTOR, g.v("Ctrl")), Item="DRGToolkit.ShoutWheel.Open"), g.put("IsOpen", "false"), g.put("EditHeld", "false"), g.f(KSL + ":K2_ClearTimer", Object=g.me(), FunctionName="Watch"),
           g.f("Look", Block="false"), has,
           g.f(cls(WHEEL) + ":Close", target=g.v("Wheel"), Said="@entry.Said"), keys,
           g.f(ACTOR + ":DisableInput", target=g.v("Keys"), PlayerController=g.v("Ctrl")))
    g.flow(has + ".else", keys)
    return g.data()


def g_look():
    """The camera stands still while the wheel is open. SetIgnoreLookInput counts, so it is called once each way."""
    g = G()
    changed = g.br(g.and_(g.valid(g.v("Ctrl")), g.k("NotEqual_BoolBool", A="@entry.Block", B=g.v("LookBlocked"))))
    g.flow("entry", changed, g.f(CONTROLLER + ":SetIgnoreLookInput", target=g.v("Ctrl"),
                                 bNewLookInput="@entry.Block"), g.put("LookBlocked", "@entry.Block"))
    return g.data()


def g_show_page():
    g = G()
    base = g.k("Multiply_IntInt", A=g.v("Page"), B=str(N))
    steps = [g.f(KARR + ":Array_Clear", TargetArray=g.v("TLabels"))]
    for i in range(N):
        look = g.f("SlotLabel", Index=g.k("Add_IntInt", A=base, B=str(i)))
        steps += [look, g.f(KARR + ":Array_Add", TargetArray=g.v("TLabels"), NewItem="@%s.Label" % look)]
    has = g.br(g.valid(g.v("Wheel")))
    g.flow("entry", *steps, has, g.f(cls(WHEEL) + ":SetPage", target=g.v("Wheel"), NewPage=g.v("Page"),
                                     Labels=g.v("TLabels"),
                                     Dir="@entry.Dir"))
    return g.data()


def g_turn():
    g = G()
    ok = g.br(g.v("IsOpen"))
    page = g.k("Percent_IntInt", A=g.k("Add_IntInt", A=g.k("Add_IntInt", A=g.v("Page"), B="@entry.Dir"),
                                        B=str(PAGES)), B=str(PAGES))
    g.flow("entry", ok, g.put("Page", page), g.f("ShowPage", Dir="@entry.Dir"))
    return g.data()


def g_quick():
    """1-8 while the wheel is open: say that slot of the page at once (the wheel shows it as picked)."""
    g = G()
    ok = g.br(g.and_(g.v("IsOpen"), g.valid(g.v("Wheel"))))
    g.flow("entry", ok, g.put("Hover", "@entry.Slot", cls(WHEEL), g.v("Wheel")), g.f("Commit"))
    return g.data()


def g_commit():
    """Say the shout under the pointer (if any) and close."""
    g = G()
    ok = g.br(g.and_(g.v("IsOpen"), g.valid(g.v("Wheel"))))
    hover = g.v("Hover", cls(WHEEL), g.v("Wheel"))
    picked = g.br(g.igt(hover, "-1"))
    slot = g.k("Add_IntInt", A=g.k("Multiply_IntInt", A=g.v("Page"), B=str(N)), B=hover)
    say = g.f("Say", Path=g.at(slots(g), slot))
    close_said = g.f("CloseWheel", Said="true")
    close_none = g.f("CloseWheel", Said="false")
    g.flow("entry", ok, picked, say, close_said)
    g.flow(picked + ".else", close_none)
    return g.data()


def g_click():
    """Left click: say the shout under the pointer and close; over the centre nothing happens."""
    g = G()
    ok = g.br(g.and_(g.v("IsOpen"), g.valid(g.v("Wheel"))))
    picked = g.br(g.igt(g.v("Hover", cls(WHEEL), g.v("Wheel")), "-1"))
    menu = g.br(g.v("MenuHover", cls(WHEEL), g.v("Wheel")))
    g.flow("entry", ok, menu, g.f("Edit"))
    g.flow(menu + ".else", picked, g.f("Commit"))
    return g.data()


def g_edit():
    """Right click: the editor, on the shout under the pointer; over the centre, on slot 1."""
    g = G()
    ok = g.br(g.and_(g.v("IsOpen"), g.valid(g.v("Wheel"))))
    hover = g.v("Hover", cls(WHEEL), g.v("Wheel"))
    slot = g.k("Max", A=hover, B="0")
    page = g.v("Page")
    g.flow("entry", ok, g.f("CloseWheel", Said="false"), g.br(g.not_(g.valid(g.rv(GFL + ":GetTopWindow")))),
           g.f("OpenPicker", NewPage=page, NewSlot=slot))
    return g.data()


def g_open_picker():
    """Through the game's window manager: it shows the cursor, gives the window the input and closes it on
    Escape."""
    g = G()
    wm = g.rv(GFL + ":GetWindowManager")
    has = g.br(g.valid(wm))
    win = g.f(WINDOWMANAGER + ":OpenWindowFromClass", target=wm, WindowClass=cls(PICKER), ZOrder="60",
              ShowCursor="true")
    cast, picker = g.cast_to(cls(PICKER), "@%s.ReturnValue" % win)
    saved = g.v("PickerWindow")
    reuse = g.br(g.valid(saved))
    reopen = g.f(WINDOWMANAGER + ":OpenWindow", target=wm, Window=saved, PlayAudio="true", ShowCursor="true")
    start = g.f(cls(PICKER) + ":Start", target=saved, NewCore=g.me(), NewPage="@entry.NewPage", NewSlot="@entry.NewSlot")
    g.flow("entry", has, reuse, reopen, start)
    g.flow(reuse + ".else", win, cast, g.put("PickerWindow", picker), start)
    return g.data()


def g_say():
    """Send the vanilla team shout using its original dialog asset."""
    g = G()
    dwarf = g.rv(GFL + ":GetLocalPlayerCharacter")
    has = g.br(g.and_(g.valid(dwarf), g.not_(g.rv(KSTR + ":IsEmpty", InString="@entry.Path"))))
    p = g.rv(KSL + ":MakeSoftObjectPath", PathString="@entry.Path")
    r = g.rv(KSL + ":Conv_SoftObjPathToSoftObjRef", SoftObjectPath=p)
    load = g.f(KSL + ":LoadAsset_Blocking", Asset=r)
    cast, dlg = g.cast_to(DIALOG, "@%s.ReturnValue" % load)
    comms = g.rv(PLAYERCHAR + ":GetCommunicationComponent", target=g.rv(GFL + ":GetLocalPlayerCharacter"))
    has_comms = g.br(g.valid(comms))
    objects = {"Dialog": dlg, "Comms": comms}
    original = {"Old" + field: g.v(field, owner, objects[target])
                for owner, target, field, _ in MANUAL_SHOUT_SETTINGS}
    g.flow("entry", has, load, cast, has_comms, g.f("SendManualShout", Path="@entry.Path", **objects, **original))
    return g.data()


def g_limit_group():
    # The server chooses the entry. Any cue it can return must join the same mixer group.
    g = G()
    dialog = "@entry.Dialog"
    group_path = "@entry.Path"
    groups, paths, sounds, overrides = (g.v(k) for k in ("LimitedGroupPaths", "LimitedSoundPaths", "LimitedSounds", "Overrides"))

    def remember(array, item):
        return g.f(KARR + ":Array_Add", TargetArray=array, NewItem=item)

    def unseen(array, item):
        return g.not_(g.rv(KARR + ":Array_Contains", TargetArray=array, ItemToFind=item))

    timer = g.f(KSL + ":K2_SetTimer", Object=g.me(), FunctionName="ReleaseVoiceLimits", Time="8", bLooping="false")
    needed = g.br(unseen(groups, group_path))
    ready = g.br(g.valid(g.v("VoiceLimit")))
    load, cast, limit = soft(g, ART + "SW_WheelVoiceLimit.SW_WheelVoiceLimit", VOICE_LIMIT)
    keep = remember(groups, group_path)
    g.flow("entry", timer, needed, ready, keep)
    g.flow(ready + ".else", load)
    g.flow(cast, g.put("VoiceLimit", limit), keep)
    each, entry, _ = g.each(g.v("Entries", DIALOG, dialog))
    ref = g.brk(DIALOGSTRUCT, entry, "audio")
    cue_path = g.rv(KSL + ":Conv_SoftObjectReferenceToString", SoftObjectReference=ref)
    has_path = g.not_(g.rv(KSTR + ":IsEmpty", InString=cue_path))
    candidate = g.and_(g.brk(DIALOGSTRUCT, entry, "Enabled"), g.and_(has_path, unseen(paths, cue_path)))
    audio = g.f(KSL + ":LoadAsset_Blocking", Asset=ref)
    as_sound, cue = g.cast_to(SOUND, "@" + audio + ".ReturnValue")
    fresh = g.br(unseen(sounds, cue))
    override = g.br(g.v("bOverrideConcurrency", SOUND, cue))
    add = g.f(SET_LIB + "Set_Add", TargetSet=g.v("ConcurrencySet", SOUND, cue), NewItem=g.v("VoiceLimit"))
    g.flow(keep, each + ".Exec")
    g.flow(each + ".LoopBody", g.br(candidate), audio, as_sound, remember(paths, cue_path), fresh,
           remember(sounds, cue), override, remember(overrides, cue),
           g.put("bOverrideConcurrency", "false", SOUND, cue), add)
    g.flow(override + ".else", add)
    return g.data()


def g_release_voice_limits():
    g = G()
    each, cue, _ = g.each(g.v("LimitedSounds"))
    overrides, original, _ = g.each(g.v("Overrides"))
    g.flow("entry", each + ".Exec")
    g.flow(each + ".LoopBody", g.f(SET_LIB + "Set_Remove", TargetSet=g.v("ConcurrencySet", SOUND, cue), Item=g.v("VoiceLimit")))
    g.flow(each + ".Completed", overrides + ".Exec")
    g.flow(overrides + ".LoopBody", g.put("bOverrideConcurrency", "true", SOUND, original))
    g.flow(overrides + ".Completed", *(g.f(KARR + ":Array_Clear", TargetArray=g.v(k))
                                       for k in ("LimitedGroupPaths", "LimitedSoundPaths", "LimitedSounds", "Overrides")))
    return g.data()


def g_send_manual_shout():
    g = G()
    apply = []
    restore = []
    for owner, target, field, value in MANUAL_SHOUT_SETTINGS:
        apply.append(g.put(field, value, owner, "@entry." + target))
        restore.append(g.put(field, "@entry.Old" + field, owner, "@entry." + target))
    send = g.f(COMMS + ":ShoutCustom", target="@entry.Comms", NewShout="@entry.Dialog")
    g.flow("entry", g.f("LimitGroup", Dialog="@entry.Dialog", Path="@entry.Path"), *apply, send, *restore)
    return g.data()


def g_assign():
    g = G()
    ok = g.br(g.and_(g.valid(g.v("Settings")), g.rv(KARR + ":Array_IsValidIndex", TargetArray=g.v("CatPaths"),
                                                      IndexToTest="@entry.Cat")))
    path = g.at(g.v("CatPaths"), "@entry.Cat")
    g.flow("entry", ok, g.f(KARR + ":Array_Set", TargetArray=slots(g), Index="@entry.Slot", Item=path,
                            bSizeToFit="false"), g.f("SaveSettings"))
    return g.data()


def g_reset_page():
    g = G()
    ok = g.br(g.valid(g.v("Settings")))
    loop = g.uid("loop")
    g.node(loop, "macro", name="ForLoop")
    g.pins(loop, {"FirstIndex": "0", "LastIndex": str(N - 1)})
    i = g.k("Add_IntInt", A=g.k("Multiply_IntInt", A="@entry.Page", B=str(N)), B="@%s.Index" % loop)
    g.flow("entry", ok, loop + ".execute")
    g.flow(loop + ".LoopBody", g.f(KARR + ":Array_Set", TargetArray=slots(g), Index=i,
                                    Item=g.at(g.v("Defaults"), i), bSizeToFit="false"))
    g.flow(loop + ".Completed", g.f("SaveSettings"))
    return g.data()


def g_slot_catalog():
    """The catalog index of the shout in slot Index (-1: not in the catalog, or no settings)."""
    g = G()
    ok = g.br(g.and_(g.valid(g.v("Settings")), g.rv(KARR + ":Array_IsValidIndex", TargetArray=slots(g),
                                                      IndexToTest="@entry.Index")))
    find = g.rv(KARR + ":Array_Find", TargetArray=g.v("CatPaths"), ItemToFind=g.at(slots(g), "@entry.Index"))
    none, found = g.put("TIdx", "-1"), g.put("TIdx", find)
    g.flow("entry", none, ok, found, "result")
    g.flow(ok + ".else", "result")
    g.link(unref(g.v("TIdx")), "result.Cat")
    return g.data()


def g_slot_label():
    """Keep saved shouts readable before the editor discovers the full catalog."""
    g = G()
    look = g.f("SlotCatalog", Index="@entry.Index")
    idx = "@%s.Cat" % look
    known = g.igt(idx, "-1")
    valid = g.br(g.valid(g.v("Settings")))
    present = g.br(g.has_index(slots(g), "@entry.Index"))
    path = g.at(slots(g), "@entry.Index")
    suffix = g.rv(KSTR + ":FindSubstring", SearchIn=path, Substring=".", bSearchFromEnd="true")
    name = g.rv(KSTR + ":RightChop", SourceString=path, Count=g.k("Add_IntInt", A=suffix, B="1"))
    fallback = select_string(g, g.rv(KSTR + ":IsEmpty", InString=path), "-", asset_label(g, name))
    label = select_string(g, known, g.at(g.v("CatLabels"), g.k("Max", A=idx, B="0")), fallback)
    g.flow("entry", g.put("TSlotLabel", "-"), valid, present, look, g.put("TSlotLabel", label), "result")
    g.after([valid + ".else", present + ".else"], "result")
    g.link(unref(g.v("TSlotLabel")), "result.Label")
    return g.data()


def g_apply():
    g = G()
    ok = g.br(g.and_(g.valid(g.v("Wheel")), g.valid(g.v("Settings"))))
    g.flow("entry", ok, g.put("Sens", setting(g, "Sensitivity"), cls(WHEEL), g.v("Wheel")))
    return g.data()


def core_events():
    """BeginPlay: settings, catalog, Mod Hub, then the controller (Hook, until it exists).
    The Shout press also reaches the game.
    EndPlay: restore camera input and dispose of the input actor and widgets."""
    g = G()
    g.node("begin", "event", name="ReceiveBeginPlay", **{"class": ACTOR})
    gi = g.rv(GFL + ":GetFSDGameInstance")
    owner = FSD + "FSDGameInstance"
    event = "OnLocalPlayerCharacterSet"
    g.node("pawnChanged", "customevent", name="ShoutPawnChanged", signature=owner + ":" + event)
    g.flow("pawnChanged", g.f("Hook"))
    for name, kind in [("subscribePawn", "adddelegate"), ("unsubscribePawn", "removedelegate")]:
        g.node(name, kind, name=event, **{"class":owner})
        g.pins(name, {"self":gi})
        g.link("pawnChanged.OutputDelegate", name + ".Delegate")
    has_gi = g.br(g.valid(gi))
    g.flow("begin", has_gi, "subscribePawn")
    load = g.f("LoadSettings")
    g.after([has_gi + ".else", "subscribePawn"], load)
    g.flow(load, g.f("BuildCatalog"),
           g.f("FixSlots"),
           g.f("SpawnHub"), g.f("Hook"))

    g.node("shout", "inputaction", action=SHOUT_ACTION, consume=False)
    g.flow("shout.Pressed", g.f("Press", PressedKey="@shout.Key"))

    g.node("end", "event", name="ReceiveEndPlay", **{"class": ACTOR})
    keys, picker, wheel = (g.v(name) for name in ("Keys", "PickerWindow", "Wheel"))
    has_keys = g.br(g.valid(keys))
    destroy_keys = g.f(ACTOR + ":K2_DestroyActor", target=keys)
    has_picker = g.br(g.valid(picker))
    wm = g.rv(GFL + ":GetWindowManager")
    has_manager = g.br(g.valid(wm))
    open_picker = g.br(g.rv(WINDOWMANAGER + ":IsWindowOpen", target=wm, Window=picker))
    close_picker = g.f(WINDOWWIDGET + ":CloseThisWindow", target=picker)
    clear_picker = g.put("PickerWindow")
    has_wheel = g.br(g.valid(wheel))
    has_ctrl = g.br(g.valid(g.v("Ctrl")))
    release_tag = g.f(KARR + ":Array_RemoveItem", TargetArray=g.v("Tags", ACTOR, g.v("Ctrl")), Item="DRGToolkit.ShoutWheel.Open")
    has_instance = g.br(g.valid(gi))
    g.flow("end", has_instance, "unsubscribePawn")
    g.after([has_instance + ".else", "unsubscribePawn"], has_ctrl)
    g.flow(has_ctrl, release_tag)
    teardown = g.f(KSL + ":K2_ClearTimer", Object=g.me(), FunctionName="TryOpen")
    g.after([has_ctrl + ".else", release_tag], teardown)
    g.flow(teardown, g.f(KSL + ":K2_ClearTimer", Object=g.me(), FunctionName="ReleaseVoiceLimits"),
           g.f("ReleaseVoiceLimits"), g.f(KSL + ":K2_ClearTimer", Object=g.me(), FunctionName="Hook"),

           g.f(KSL + ":K2_ClearTimer", Object=g.me(), FunctionName="Watch"), g.f("Look", Block="false"),
           has_keys, destroy_keys)
    g.after([destroy_keys, has_keys + ".else"], has_picker)
    g.flow(has_picker, g.f(cls(PICKER) + ":StopPreview", target=picker),
           g.f(cls(PICKER) + ":StopCatalogTimers", target=picker), g.put("Core", None, cls(PICKER), picker),
           has_manager, open_picker, close_picker)
    g.after([has_picker + ".else", has_manager + ".else", open_picker + ".else", close_picker], clear_picker)
    g.flow(clear_picker, has_wheel, g.f(WIDGET + "RemoveFromParent", target=wheel))
    return g.data()


def core_decl():
    """SW_Mod with its members; its graphs come after the other assets have their members (phased)."""
    return {"kind": "blueprint", "path": CORE, "parent": ACTOR,
            "variables": core_members() + KIT["core_variables"],
            "functions": KIT["core_functions"] + core_functions()}


def core_graphs():
    graphs = {"EventGraph": core_events(), "ApplySettings": g_apply(), "BuildCatalog": g_build_catalog(), "Bindings": g_bindings(), "Discover": g_discover(),
              "FixSlots": g_fix_slots(), "Hook": g_hook(), "Watch": g_watch(), "Press": g_press(),
              "Release": g_release(), "TryOpen": g_try_open(), "OpenWheel": g_open_wheel(),
              "CloseWheel": g_close_wheel(), "Look": g_look(), "ShowPage": g_show_page(), "Turn": g_turn(),
              "Quick": g_quick(), "Commit": g_commit(), "Click": g_click(), "Edit": g_edit(), "OpenPicker": g_open_picker(),
              "Say": g_say(), "SendManualShout": g_send_manual_shout(), "LimitGroup": g_limit_group(), "ReleaseVoiceLimits": g_release_voice_limits(), "Assign": g_assign(), "ResetPage": g_reset_page(), "SlotCatalog": g_slot_catalog(),
              "SlotLabel": g_slot_label()}
    return {"kind": "graphs", "path": CORE, "graphs": dict(KIT["core_graphs"], **wired(graphs))}


def assets():
    """Declarations first (the wheel is complete: it needs nothing of the others), then members, then graphs;
    the loader children last, after their parent is complete."""
    return [KIT["settings"], wheel_asset(), keys_decl(), entry_decl(), picker_decl(), core_decl(),
            keys_members(), entry_members(), picker_members(),
            core_graphs(), keys_graphs(), entry_graphs(), picker_graphs(),
            KIT["page"], KIT["hub"],
            {"kind": "blueprint", "path": ROOT + "InitCave", "parent": cls(CORE)},
            {"kind": "blueprint", "path": ROOT + "InitSpacerig", "parent": cls(CORE)}]


if __name__ == "__main__":
    print("%s: %d assets" % (sys.argv[1], write_spec(assets(), sys.argv[1])))
