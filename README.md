# Shout Wheel

Assign a group of dwarf shouts or a particular recording to any of 32 wheel slots.
The mod reads vanilla dialog assets from Deep Rock Galactic. It works independently of Shout Framework.

## How to use

- **Hold the Shout key** (X by default; the mod uses your own binding). After 0.2 s the wheel opens: 8 numbered
  petals round the page number (1 / 4) and four page diamonds. A short press is the normal game shout, as before.
- **Move the mouse**: a pointer follows it over the wheel. The petal under it grows and lights up.
- **Release the key** or **left click** over a petal: your dwarf says it. Release over the centre to say nothing.
- **1-8** say that slot at once (each petal shows its number).
- **Q / E** or the **mouse wheel** turn the pages. Page 1 opens with Mactera Fart, Mushroom and We're Rich. Pages 2 to 4 cover team calls, combat and gear.
- **Right-click** a petal to edit its slot, or click **MENU** to open the editor for the current page. Click a shout in the six-column grid to open its voice lines in a floating panel beside the selected shout. Click **RANDOM**
  or a subtitle to assign it. **LISTEN** plays a local preview. Assignments save immediately.
- Search by group name or subtitle. The editor discovers groups in the game's asset registry and indexes subtitles
  in small batches while a search is active. Select a category above the grid to narrow the results. Click the same shout again to fold its list.
- Each group row lists every assigned page and slot. For example, **P1.2** means page 1, slot 2.
  Each voice row lists only slots assigned to that recording. **RESET PAGE** restores the eight defaults.
- Mod Hub settings (optional) include hold time, pointer speed and an on/off switch.

### Multiplayer

Random groups use the game's team shout. For a fixed recording, the host sends the original dialog and its line
index to each player. A guest with Shout Wheel can request a fixed line when the host also runs the mod.
With a vanilla host, fixed lines play locally and random groups still use team voice. The editor displays this
limitation when the host's relay is unavailable. Saved fixed lines use the audio asset path, so changing the order
of recordings in a game update preserves the selection.

## Install

Subscribe on mod.io (link follows with the first release), or put the `.pak` from a GitHub release into
your mod manager.

## Build from source

The mod is built with the drg-toolkit workspace (Unreal Engine 4.27 project with the BPForge plugin):

```
drg build shout-wheel --save   # textures (Tools/shout_wheel_art.py) and Blueprints into Content/_ShoutWheel
drg pack shout-wheel           # cook and pack shout-wheel.pak
drg install shout-wheel        # local test with mint
```

## License

Not chosen yet: add a LICENSE file before the repository goes public.
