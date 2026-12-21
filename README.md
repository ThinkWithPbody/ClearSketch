# ClearSketch for FreeCAD

Makes FreeCAD's Sketcher easier to read and to select in.

The same things are selected in every picture: the symmetry symbol on the left, the two stacked symbols at the bottom, a line, and a constraint that was given the name "holes".

**With FreeCAD's own theme**

| Without ClearSketch | With ClearSketch |
|---|---|
| ![FreeCAD's theme: selected symbols only change color](images/freecad-without.png) | ![FreeCAD's theme with ClearSketch: selected symbols have a box](images/freecad-with.png) |

**With the [CalmDark](https://github.com/ThinkWithPbody/CalmDark) theme**

| Without ClearSketch | With ClearSketch |
|---|---|
| ![CalmDark: selected symbols only change color](images/calmdark-without.png) | ![CalmDark with ClearSketch: selected symbols have a box](images/calmdark-with.png) |

![A whole sketch with ClearSketch and CalmDark](images/window.png)

**Hovering shows what belongs together**

| Over a line, circle or point: its constraints | Over a constraint: its lines and points |
|---|---|
| ![The mouse is over a circle: its symbols and dimensions light up](images/hover-line.png) | ![The mouse is over a parallel symbol: both of its lines light up](images/hover-symbol.png) |

## What it fixes

| In FreeCAD | With ClearSketch |
|---|---|
| Hard to see which constraint is selected | Selected symbols get a box |
| Thick, blurry symbols with numbers beside them | Thin, sharp symbols without numbers |
| Names in small, bold, lowered text | Names in line with the symbol, and inside the box when selected |
| Every click adds to the selection | A click selects only what you clicked. Hold **Shift** or **Ctrl** to add. |
| Hard to see which lines a constraint belongs to | Hovering lights up everything that belongs together |
| Symmetry symbols can't be clicked: you get the line behind them (likely a bug, see below) | Symmetry symbols can be clicked |

It adds no buttons and changes nothing in your files. Each change can be switched off (see [Options](#options)).

### The symmetry symbol

In FreeCAD 26.3, hovering over or clicking a symmetry symbol does nothing, although other symbols work. You can only select it from the constraint list. This is most likely a bug and not a choice: the code that finds the symbol under the mouse doesn't recognize how symmetry symbols are placed. ClearSketch works around it. If a later FreeCAD version fixes it, you can switch off just this part.

## Install

1. In FreeCAD, open **Edit → Preferences → Addon Manager** and add this custom repository, branch `main`:
   `https://github.com/ThinkWithPbody/ClearSketch`
2. Open **Tools → Addon manager**, find it in the list and press **Install**.
3. Restart FreeCAD.

By hand: download the ZIP, unpack it, and put the folder in the `Mod` folder of your FreeCAD user data (Windows: `%APPDATA%\FreeCAD\v26-3\Mod`).

## Options

Open **Edit → Preferences**, and in the list on the left **Sketcher → ClearSketch**. Everything is on at first.

![The ClearSketch page in FreeCAD's preferences](images/settings.png)

| Option | What it does | When off | A change works |
|---|---|---|---|
| **A click selects only what you click** | Hold **Shift** or **Ctrl** to select more | Every click adds to the selection | right away |
| **Hovering lights up what belongs together** | Over a constraint: its lines and points. Over a line or point: its constraints. | Only the thing under the mouse lights up | right away |
| **Box behind selected symbols** | Makes selected constraints easy to spot | Selected symbols only change color | right away |
| **Opacity of the box** | 20 % at first. Higher makes selected symbols stand out more: in a dark theme such as CalmDark, try 80 to 100 %. | | right away |
| **Thin symbols without numbers** | Draws sharper symbols, without outline or numbers | FreeCAD's own symbols | after a restart |
| **Symmetry symbols can be clicked** | Works around FreeCAD 26.3 (see [above](#the-symmetry-symbol)). Switch it off if a later version can do this itself. | ClearSketch leaves symmetry symbols alone | in the next sketch you open |

Colors come from your theme: **Edit → Preferences → General → Selection**, "Enable preselection" for hovering and "Enable selection" for selected things.

Symbol size: **Edit → Preferences → Sketcher → Display → Constraint symbol size**, then open the sketch again. The size is rounded so that thin symbols stay sharp. On a 4K screen, 24 works well.

To turn ClearSketch off completely, uninstall it and restart FreeCAD.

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
