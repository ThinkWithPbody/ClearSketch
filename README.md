# ClearSketch for FreeCAD

Makes FreeCAD's Sketcher easier to read and to select in.

The same things are selected in every picture: the symmetry symbol on the left, the two stacked symbols at the bottom, a line, and a constraint that was given the name "holes".

**With FreeCAD's own theme**

| Without ClearSketch | With ClearSketch |
|---|---|
| ![FreeCAD's theme: selected symbols only change color](images/freecad-without.png) | ![FreeCAD's theme with ClearSketch: selected symbols have a black box](images/freecad-with.png) |

**With the [CalmDark](https://github.com/ThinkWithPbody/CalmDark) theme**

| Without ClearSketch | With ClearSketch |
|---|---|
| ![CalmDark: selected symbols only change color](images/calmdark-without.png) | ![CalmDark with ClearSketch: selected symbols have a black box](images/calmdark-with.png) |

![A whole sketch with ClearSketch and CalmDark](images/window.png)

## What it fixes

| In FreeCAD | With ClearSketch |
|---|---|
| Hard to see which constraint is selected | Selected symbols get a black box |
| Thick, blurry symbols with numbers beside them | Thin, sharp symbols without numbers |
| Names in small, bold, lowered text | Names in line with the symbol, and inside the box when selected |
| Every click adds to the selection | A click selects only what you clicked. Hold **Shift** or **Ctrl** to add. |
| Symmetry symbols can't be clicked: you get the line behind them (likely a bug, see below) | Symmetry symbols can be clicked |

It adds no buttons and changes nothing in your files.

### The symmetry symbol

In FreeCAD 26.3, hovering over or clicking a symmetry symbol does nothing, although other symbols work. You can only select it from the constraint list. This is most likely a bug and not a choice: the code that finds the symbol under the mouse doesn't recognize how symmetry symbols are placed. ClearSketch works around it. If a later FreeCAD version fixes it, ClearSketch still does the rest.

## Install

1. In FreeCAD, open **Edit → Preferences → Addon Manager** and add this custom repository, branch `main`:
   `https://github.com/ThinkWithPbody/ClearSketch`
2. Open **Tools → Addon manager**, find it in the list and press **Install**.
3. Restart FreeCAD.

By hand: download the ZIP, unpack it, and put the folder in the `Mod` folder of your FreeCAD user data (Windows: `%APPDATA%\FreeCAD\v26-3\Mod`).

## Settings

Symbol size: **Edit → Preferences → Sketcher → Display → Constraint symbol size**, then open the sketch again. The size is rounded so that strokes stay sharp. On a 4K screen, 24 works well.

To turn ClearSketch off, uninstall it and restart FreeCAD.

## Good to know

- Where a symmetry symbol sits on a point, its middle selects the point. Click its outer edge for the symbol.
- Of two symbols in exactly the same spot, a click always picks the same one. Use the constraint list for the other.
- When FreeCAD puts several constraints on one symbol, such as `25, holes`, and one has a name, that text stays as FreeCAD draws it.
- Where two stacked symbols touch, one click selects both. That is FreeCAD's own margin.

## Goes well with

Each works on its own.

- [CalmDark](https://github.com/ThinkWithPbody/CalmDark): a dark, Blender-inspired look for all of FreeCAD
- [FastTooltips](https://github.com/ThinkWithPbody/FastTooltips): tooltips without the wait

Also by me, for a different job: [PhotoToModel](https://github.com/ThinkWithPbody/PhotoToModel) puts photos into your model, straightened and to scale.

## Tests

`tests/sketch_tests.ps1` clicks through sketches in hidden FreeCAD windows, using a copy of your settings.

Tested on Windows with FreeCAD 26.3 only. Written with the help of AI (Claude).

## License

[LGPL-2.1-or-later](LICENSE), like FreeCAD itself. Use it, change it, share it.
