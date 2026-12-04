# Shout Wheel

Assign a dwarf shout to any of 32 wheel slots. The game picks a voice line each time.
The mod reads vanilla dialog assets from Deep Rock Galactic. It works independently of Shout Framework.

## How to use

- **Hold the Shout key** (X by default; the mod uses your own binding). After 0.2 s the wheel opens: 8 numbered
  petals round the page number (1 / 4) and four page diamonds. A short press is the normal game shout, as before.
- **Move the mouse**: a pointer follows it over the wheel. The petal under it grows and lights up.
- **Release the key** or **left click** over a petal: your dwarf says it. Release over the centre to say nothing.
- **1-8** say that slot at once (each petal shows its number).
- **Q / E** or the **mouse wheel** turn the pages. Page 1 opens with Mactera Fart, Mushroom and We're Rich. Pages 2 to 4 cover team calls, combat and gear.
- **Right-click** a petal to edit its slot, or click **MENU** to open the editor for the current page. Click a shout to assign it. Click its play icon for a local preview.
- Search by group name or subtitle. The editor discovers groups in the game's asset registry and indexes subtitles
  in small batches while a search is active. Select a category above the grid to narrow the results.
- Each group row lists every assigned page and slot. For example, **P1.2** means page 1, slot 2.
  **RESET PAGE** restores the eight defaults.
- Mod Hub settings (optional) include hold time, pointer speed and an on/off switch.

### Multiplayer

Wheel slots use the game's built-in team shout. Only the player using the wheel needs the mod. Existing slots keep their shout group, including slots previously pinned to a single recording.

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
