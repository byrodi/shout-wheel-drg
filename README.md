# Shout Wheel

[![Latest release](https://img.shields.io/github/v/release/byrodi/shout-wheel-drg)](https://github.com/byrodi/shout-wheel-drg/releases/latest)
[![License](https://img.shields.io/github/license/byrodi/shout-wheel-drg?cacheSeconds=3600)](LICENSE)

Deep Rock Galactic mod: the dwarves' own voice lines on a wheel, on the Shout key.

![On the Space Rig: the wheel opens, pages turn, a shout is picked, then the editor assigns new shouts](.github/images/demo.gif)

Hold the Shout key, point at a shout and let go: your dwarf says it, and every player hears it. The wheel has
4 pages of 8 shouts, and any slot can hold any of the game's shouts: Rock and Stone, Mactera Fart, Mushroom!,
bar orders, laser pointer lines, Bosco calls and many more.

## How to use

- **Hold the Shout key** (X by default; the mod uses your own binding). After 0.2 s the wheel opens: 8 numbered
  petals round the page number (1 / 4). A short press is the game's shout, as before.
- **Move the mouse**: a pointer follows it over the wheel. The petal under it grows and lights up. The camera
  stands still while the wheel is open.
- **Let go of the key** or **left-click** over a petal: your dwarf says it. Let go over the centre to say nothing.
- **1-8** say that slot at once.
- **Q / E** or the **mouse wheel** turn the pages.

The game picks one of the shout's voice lines each time, as it does for its own shouts.

![The first page: Mactera Fart, Mushroom!, We're Rich!, Goo Sack, Mega Burp, Barrel Armor, Leaf Lover and Smart Stout](.github/images/wheel.jpg)

## Default pages

| Page | Shouts |
| --- | --- |
| 1 | Mactera Fart, Mushroom!, We're Rich!, Goo Sack, Mega Burp, Barrel Armor, Leaf Lover, Smart Stout |
| 2 | Rock and Stone, Follow Me, Over Here, Resupply, Save Me, Thanks, To the Pod, Call Molly |
| 3 | Look Up, Grenade, Reloading, Out of Ammo, Careful, Die, Monsters, Dreadnought, Need a Hand |
| 4 | Light Up, Platform Up, Zipline Ready, Sentry Up, Shield Up, Grabbing Ammo, Bag Full, Follow Molly |

## Choose your shouts

**Right-click** a petal, or click **MENU** under the wheel, to open the editor.

- Pick a page and a slot, then click a shout to put it there. The change is saved at once.
- The **play** button next to a shout plays one of its lines for you only.
- **ALL**, **LASER POINTER**, **BAR** and **BOSCO** narrow the list.
- **Search shouts** finds a shout by its name or by what the dwarf says (the subtitles).
- Each shout shows where it sits: **P1.2** means page 1, slot 2.
- Hover a shout to see its first line and how many lines it has.
- **RESET PAGE** puts the page's default shouts back.

The list comes from the game's own shouts, so shouts a game update adds show up by themselves.

![The editor: page 1, slot 1 picked; every shout with a play button and the page and slot it sits in](.github/images/editor.jpg)

## Settings

With [Mod Hub](https://mod.io/g/drg/m/mod-hub), the Shout Wheel page has:

| Setting | What it does | Default |
| --- | --- | --- |
| Enabled | Off: the Shout key works as in the game only | on |
| Hold time | How long to hold the Shout key before the wheel opens (0.1 to 0.5 s) | 0.2 s |
| Pointer speed | How fast the pointer follows the mouse (0.5 to 2.0) | 1.0 |

Without Mod Hub the defaults apply.

## Multiplayer

Each shout goes through the game's own team shout, so every player hears it, also players without the mod. Only you need the mod. It works as host and as client.

## Performance

Nothing runs while the wheel is closed: the mod waits for the Shout key. The wheel draws itself only while it is
on screen. The editor reads subtitles in small batches only while you search. Nothing scans the level, so joining
a mission late does not hitch. The only network traffic is the game's own shout.

## Installation

Subscribe on mod.io (the link follows with the first release), or by hand:

1. Download `shout-wheel-0.1.0.zip` from the [latest release](https://github.com/byrodi/shout-wheel-drg/releases/latest)
   and unzip `shout-wheel.pak`.
2. Add it to [mint](https://github.com/trumank/mint) as a local mod and install the profile.
3. Start the game. With [Mod Hub](https://mod.io/g/drg/m/mod-hub) installed, the settings are on the
   "Shout Wheel" page.

## Compatibility

- [Mod Hub](https://mod.io/g/drg/m/mod-hub) for the settings page (optional).
- Shout Wheel does not need Shout Framework; it plays the game's own shouts.
- [Dance Wheel](https://github.com/byrodi/dance-wheel-drg) uses the same wheel on its own key. Only one wheel
  opens at a time.

## Build from source

The mod is built with the drg-toolkit workspace (an Unreal Engine 4.27 project with the BPForge plugin):

```
drg build shout-wheel --save   # textures (Tools/shout_wheel_art.py) and Blueprints into Content/_ShoutWheel
drg test shout-wheel           # headless test (Tools/shout_wheel_test.py)
drg pack shout-wheel           # cook and pack shout-wheel.pak
drg install shout-wheel        # local test with mint
```

`Tools/shout_catalog.py` holds the default pages: the game's shout assets with a short label each.

## License

[MIT](LICENSE)
