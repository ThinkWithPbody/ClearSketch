# The checks behind sketch_tests.ps1. Runs inside a hidden FreeCAD and clicks with a simulated mouse on a sketch it draws itself.
import os, sys, time, traceback
import numpy as np
import FreeCAD as App, FreeCADGui as Gui, Part, Sketcher
from PySide import QtCore, QtGui, QtWidgets
from pivy import coin
W = os.path.dirname(os.path.abspath(__file__)); L = open(W + "/log.txt", "w", encoding="utf8"); bad = 0; Q = QtCore.Qt; E = QtCore.QEvent
PLAIN, SHIFT, CTRL = Q.NoModifier, Q.ShiftModifier, Q.ControlModifier

def log(*a): print(*a, file=L, flush=True)
def wait(s=.15): l = QtCore.QEventLoop(); QtCore.QTimer.singleShot(int(s * 1000), l.quit); l.exec_()
def check(what, got, want):
    global bad
    ok = got == want; bad += not ok; log("ok  " if ok else "FAIL", what, "" if ok else f"\n       got  {got}\n       want {want}")
def sel(): return sorted(n for s in Gui.Selection.getSelectionEx() for n in s.SubElementNames)
def shown(): return {i + 1 for i, v in enumerate(coin.SoNode.getByName("ConstraintGroup").getField("enable").get().getString().strip("[ ]").split(",")) if "TRUE" in v}

class Pointer:
    def __init__(self): self.gl = max((w for w in Gui.getMainWindow().findChildren(QtWidgets.QWidget) if w.inherits("QOpenGLWidget")), key=lambda w: w.width()); self.view = Gui.ActiveDocument.ActiveView
    def send(self, kind, at, button, down, keys):
        # FreeCAD asks the keyboard itself for Shift and Ctrl in places, which a simulated click cannot press; the add-on reads the click
        QtWidgets.QApplication.sendEvent(self.gl, QtGui.QMouseEvent(kind, at, self.gl.mapToGlobal(at), button, down, keys)); wait(.04)
    def at(self, p):
        if isinstance(p, QtCore.QPointF): return p
        x, y = self.view.getPointOnViewport(p); r = self.gl.devicePixelRatioF(); return QtCore.QPointF(x / r, self.gl.height() - 1 - y / r)
    def click(self, p, keys=PLAIN, to=None):
        a = self.at(p); b = self.at(to) if to else a; wait(.5)        # slow enough not to be a double click
        self.send(E.MouseMove, a + QtCore.QPointF(1, 0), Q.NoButton, Q.NoButton, keys); self.send(E.MouseMove, a, Q.NoButton, Q.NoButton, keys); self.send(E.MouseButtonPress, a, Q.LeftButton, Q.LeftButton, keys)
        if to: [self.send(E.MouseMove, a + (b - a) * f, Q.NoButton, Q.LeftButton, keys) for f in (.2, .5, .8, 1)]
        self.send(E.MouseButtonRelease, b, Q.LeftButton, Q.NoButton, keys); wait()

def fill_of(): return App.ParamGet("User parameter:BaseApp/Preferences/View").GetUnsigned("SelectionColor") | 255

def picture(number):
    """Size of the picture that holds this symbol, how many of its pixels are in the selection color, and the black box behind it: how solid each pixel is."""
    g = coin.SoNode.getByName("ConstraintGroup"); boxed = Gui.clear_sketch[2]["boxed"]
    for i in range(g.getNumChildren()):
        kids = [g.getChild(i).getChild(k) for k in range(g.getChild(i).getNumChildren())]
        for k, (image, info) in enumerate(zip(kids, kids[1:])):
            if not (image.isOfType(coin.SoImage.getClassTypeId()) and info.isOfType(coin.SoInfo.getClassTypeId()) and str(number - 1) in info.string.getValue().getString().replace(" ", "").split(",")): continue
            w, h, n, *px = image.image.get().getString().split(); orange = sum(int(p, 16) == fill_of() for p in px)
            if n != "4": continue
            if (i, k) not in boxed: return int(w), int(h), orange, None
            bw, bh, _, *px = boxed[i, k].split(); px = np.array([int(p, 16) for p in px]).reshape(int(bh), int(bw)); assert not (px >> 8).any(); return int(w), int(h), orange, px & 255

def layer():
    """Where the black boxes stand: x, y, height."""
    l = Gui.clear_sketch[2]["layer"]; return [[round(float(n), 3) for n in l.getChild(i).getChild(0).getField("abPos").get().getString().split()] for i in range(l.getNumChildren())]

def height(number):
    p = coin.SoNode.getByName("ConstraintGroup").getChild(number - 1).getChild(1); return round(float((p.getField("abPos") or p.getField("translation")).get().getString().split()[2]), 4)

def alpha(number, side=0):
    """The symbol's shape: how solid each pixel is, as rows of numbers from 0 to 255, top row first."""
    p = coin.SoNode.getByName("ConstraintGroup").getChild(number - 1); image = [p.getChild(k) for k in range(p.getNumChildren()) if p.getChild(k).isOfType(coin.SoImage.getClassTypeId())][side]
    w, h, n, *px = image.image.get().getString().split(); return np.array([int(p, 16) & 255 for p in px]).reshape(int(h), int(w))[::-1]

def widths(ids):
    """How wide the pictures are that hold exactly these symbols."""
    g = coin.SoNode.getByName("ConstraintGroup"); out = []
    for part in (g.getChild(i) for i in range(g.getNumChildren())):
        kids = [part.getChild(k) for k in range(part.getNumChildren())]
        out += [int(a.image.get().getString().split()[0]) for a, b in zip(kids, kids[1:]) if b.isOfType(coin.SoInfo.getClassTypeId()) and a.isOfType(coin.SoImage.getClassTypeId()) and set(b.string.getValue().getString().split(",")) == ids]
    return [w for w in out if w]

def symbols():
    """How the symbols are drawn."""
    size = App.ParamGet("User parameter:BaseApp/Preferences/View"); size.SetInt("ConstraintSymbolSize", 24); App.ParamGet("User parameter:BaseApp/Preferences/Mod/Sketcher").SetBool("VisualisationTrackingFilter", False)
    doc = App.newDocument("symbols"); sk = doc.addObject("Sketcher::SketchObject", "Sketch"); v = lambda x, y: App.Vector(x, y); C = Sketcher.Constraint; line = lambda *p: sk.addGeometry(Part.LineSegment(v(*p[:2]), v(*p[2:])))
    a, b, c, d, e, f = line(0, 0, 10, 0), line(20, 0, 20, 10), line(30, 0, 40, 9), line(45, 0, 55, 9), line(0, 20, 10, 20), line(0, 30, 10, 30); m = line(60, 0, 72, 10); p, q = (sk.addGeometry(Part.Point(v(*at))) for at in ((60, 8), (68, 1)))
    g, h, k = line(20, 20, 30, 24), line(20, 30, 30, 34), line(20, 40, 30, 44)
    sk.addConstraint([C("Horizontal", a), C("Vertical", b), C("Parallel", c, d), C("Equal", e, f), C("Symmetric", p, 1, q, 1, m), C("Equal", g, h), C("Equal", g, k), C("Parallel", h, k), C("Parallel", line(80, 0, 90, 9), line(80, 20, 90, 29))]); sk.renameConstraint(7, "mine"); sk.renameConstraint(8, "Side")
    doc.recompute(); Gui.activateWorkbench("SketcherWorkbench"); Gui.getMainWindow().resize(1700, 1000); Gui.getMainWindow().show(); Gui.ActiveDocument.setEdit("Sketch"); wait(1); state = Gui.clear_sketch[2]
    solid = lambda n, axis: [int(x) for x in np.flatnonzero((alpha(n) > 250).sum(axis) >= 12)]; soft = lambda n, axis: int(((alpha(n) > 5) & (alpha(n) < 250)).sum(axis).max())
    check("a horizontal symbol is one sharp stroke of 2 pixels", (alpha(1).shape, solid(1, 1), soft(1, 1) <= 2), ((32, 32), [15, 16], True)); check("a vertical one too", (alpha(2).shape, solid(2, 0), soft(2, 0) <= 2), ((32, 32), [15, 16], True))
    check("an equal symbol: two sharp strokes and no number", (alpha(4).shape, solid(4, 1), soft(4, 1)), ((32, 32), [12, 13, 18, 19], 0)); check("a parallel symbol has no number", alpha(3).shape, (32, 32))
    check("two equal constraints on one line: one symbol, no numbers", widths({"5", "6"}), [32]); ink = lambda n: alpha(n) > 128; name = ink(9); rows, columns = np.flatnonzero(name[:, 32:].any(1)), np.flatnonzero(name[:, 32:].any(0)); check("a name you typed stays: beside its symbol, on the same middle, with room to its right", (name.shape[0], bool((name[:, :32] == ink(3)).all()), bool(abs(rows[0] + rows[-1] - 31) <= 4), bool(name.shape[1] - 32 - columns[-1] >= 7)), (32, True, True, True))
    Gui.Selection.addSelection(doc.Name, "Sketch", "Constraint9"); wait(.3); box = picture(9)[3]; check("its box goes around both", (box.shape[0], box.shape[1] - name.shape[1], bool((box[17, 1:-1] > 250).all())), (34, 2, True)); Gui.Selection.clearSelection(); wait(.3)
    sk.renameConstraint(4, "tilted"); sk.touch(); doc.recompute(); wait(.5); old = alpha(5); check("a tilted symbol with a name too", (old.shape[0] < 48, old.shape[1] > old.shape[0] + 30), (True, True)); Gui.Selection.addSelection(doc.Name, "Sketch", "Constraint5"); wait(.3); check("on top of the others when selected", height(5), .017); Gui.Selection.clearSelection(); wait(.3); check("and back among them", height(5), .016); sk.renameConstraint(4, ""); sk.touch(); doc.recompute(); wait(.5)
    icon = Gui.getIcon("Constraint_Parallel").pixmap(64, 64).toImage(); check("the toolbar icon keeps its outline", any(icon.pixelColor(x, y).name() == "#280000" for x in range(icon.width()) for y in range(icon.height())), True)
    mine = alpha(5); group = state["group"]; state["group"] = None; Gui.Selection.addSelection(doc.Name, "Sketch", "Constraint5"); wait(.3); theirs = alpha(5); Gui.Selection.clearSelection(); wait(.3); state["group"] = group; group.touch(); wait(.3)
    near = np.corrcoef(mine.ravel(), theirs.ravel())[0, 1]; check("the tilted symmetry symbol points the same way as FreeCAD's, but is drawn anew", (mine.shape == theirs.shape, near > .75, near < .995), (True, True, True)); log(f"       match {near:.2f}")
    def resize(n): size.SetInt("ConstraintSymbolSize", n); Gui.ActiveDocument.resetEdit(); wait(.3); Gui.ActiveDocument.setEdit("Sketch"); wait(.6)
    strokes = lambda n, axis: [int(x) for x in np.flatnonzero((alpha(n) > 250).sum(axis) >= alpha(n).shape[0] // 3)]
    resize(12); check("a smaller setting: 16 pixels, strokes of 1", (alpha(1).shape, strokes(1, 1), strokes(2, 0), alpha(4).shape, strokes(4, 1)), ((16, 16), [8], [8], (16, 16), [6, 9]))
    resize(38); check("a larger one: 48 pixels, strokes of 3", (alpha(1).shape, strokes(1, 1), strokes(2, 0), alpha(4).shape, strokes(4, 1)), ((48, 48), [23, 24, 25], [23, 24, 25], (48, 48), [18, 19, 20, 27, 28, 29])); resize(24)
    size.SetInt("ConstraintSymbolSize", 38); sk.touch(); doc.recompute(); wait(.3); check("changing the setting while a sketch is open cuts nothing off", (alpha(1).shape, alpha(4).shape), ((32, 32), (32, 32))); size.SetInt("ConstraintSymbolSize", 24)
    for i in range(30): x = line(100, i * 3, 110, i * 3 + 1); y = line(115, i * 3, 125, i * 3 + 1); sk.addConstraint(C("Parallel", x, y))
    doc.recompute(); wait(.5); t = time.perf_counter(); state["drawn"] = {}; state["group"].touch(); wait(.01);    # the group is new each time a sketch opens
    log(f"       redrawing 30 more parallel pairs took {(time.perf_counter() - t) * 1000:.0f} ms")

def symmetry():
    """Symmetry symbols can be clicked: across a line, on a point, and after something moved."""
    prefs = App.ParamGet("User parameter:BaseApp/Preferences/View"); prefs.SetInt("ConstraintSymbolSize", 24); prefs.SetFloat("PickRadius", 16); App.ParamGet("User parameter:BaseApp/Preferences/Mod/Sketcher").SetBool("VisualisationTrackingFilter", False)
    doc = App.newDocument("symmetry"); sk = doc.addObject("Sketcher::SketchObject", "Sketch"); sk.Placement = App.Placement(App.Vector(7, 3, 5), App.Rotation(App.Vector(0, 0, 1), 0)); v = App.Vector; C = Sketcher.Constraint
    axis = sk.addGeometry(Part.LineSegment(v(0, -20), v(0, 20)), True); a, b = (sk.addGeometry(Part.Point(v(x, 5))) for x in (-15, 15)); base = sk.addGeometry(Part.LineSegment(v(30, 0), v(60, 0))); mid = sk.addGeometry(Part.Point(v(45, 0)))
    sk.addConstraint([C("Symmetric", a, 1, b, 1, axis), C("Symmetric", base, 1, base, 2, mid, 1), C("Vertical", axis)]); doc.recompute(); Gui.activateWorkbench("SketcherWorkbench"); Gui.getMainWindow().resize(1700, 1000); Gui.getMainWindow().show(); Gui.ActiveDocument.setEdit("Sketch"); wait(1)
    def look():
        c = Gui.ActiveDocument.ActiveView.getCameraNode(); c.orientation.setValue(0, 0, 0, 1); c.height.setValue(70); c.position.setValue(37, 3, 500); wait(.4); return Pointer()
    m = look(); at = lambda x, y: m.at(v(x + 7, y + 3, 5)); side = QtCore.QPointF(10, 0); radius = lambda: Gui.ActiveDocument.ActiveView.getViewer().getPickRadius()
    m.click(at(0, 5)); check("a click on a symmetry symbol selects it, not the line behind it", sel(), ["Constraint1"]); check("its box stands behind it", layer(), [[0, 5, .015]])
    m.click(at(0, 15)); check("beside it the line still gets the click", sel(), ["Edge1"]); check("the pick radius is back to the setting", radius(), 16)
    m.click(at(45, 0) + side); check("on a point: the outside is the symbol", sel(), ["Constraint2"]); m.click(at(0, 15)); m.click(at(45, 0)); check("and the middle the point", [n[:6] for n in sel()], ["Vertex"])
    m.click(at(0, 15)); m.click(at(-15, 5), to=at(-15, -8)); wait(.4); y = sk.getPoint(a, 1).y; check("something moved: the symbol went along", (y < 0, height(1)), (True, .016)); m.click(at(0, y)); check("and can be clicked there", sel(), ["Constraint1"]); check("with its box", layer()[0][1], round(y, 3))
    sk.addConstraint([C("Symmetric", *q) for q in ((sk.addGeometry(Part.Point(v(-25, y))), 1, sk.addGeometry(Part.Point(v(25, y))), 1, axis),)]); doc.recompute(); wait(.5); Gui.Selection.clearSelection(); Gui.Selection.addSelection(doc.Name, "Sketch", "Constraint1"); wait(.3); check("of two in one spot, the selected one is on top", (height(1), height(4)), (.017, .016)); Gui.Selection.clearSelection()
    m.send(E.MouseMove, at(45, 0) + side, Q.NoButton, Q.NoButton, PLAIN); check("over the symbol it is small", radius(), 1); Gui.runCommand("Sketcher_CreateLine"); wait(.4); m.send(E.MouseMove, at(45, 0) + side * .9, Q.NoButton, Q.NoButton, PLAIN); check("not for tools, which want the point", radius(), 16); Gui.runCommand("Sketcher_StopOperation"); wait(.4)
    m.send(E.MouseMove, at(45, 0) + side, Q.NoButton, Q.NoButton, PLAIN); Gui.ActiveDocument.resetEdit(); wait(.5); check("nor after closing the sketch", radius(), 16)
    Gui.ActiveDocument.setEdit("Sketch"); wait(1); m = look(); m.click(at(45, 0) + side); check("still works in a sketch opened again", sel(), ["Constraint2"])

def hover():
    """What lights up under the mouse, that it goes off again, and the three settings."""
    prefs = App.ParamGet("User parameter:BaseApp/Preferences/View"); prefs.SetInt("ConstraintSymbolSize", 24); prefs.SetFloat("PickRadius", 8); prefs.SetUnsigned("HighlightColor", 0x0AC8FFFF); prefs.SetUnsigned("SelectionColor", 0xFF9900FF); App.ParamGet("User parameter:BaseApp/Preferences/Mod/Sketcher").SetBool("VisualisationTrackingFilter", False)
    mine = App.ParamGet("User parameter:BaseApp/Preferences/Mod/ClearSketch"); [mine.RemBool(n) for n in ("Click", "Hover", "Boxes")]
    doc = App.newDocument("hover"); v = lambda x, y: App.Vector(x, y); C = Sketcher.Constraint; other = doc.addObject("Sketcher::SketchObject", "Other"); other.addGeometry(Part.LineSegment(v(0, -20), v(40, -20))); doc.recompute()
    sk = doc.addObject("Sketcher::SketchObject", "Sketch"); line = lambda *p: sk.addGeometry(Part.LineSegment(v(*p[:2]), v(*p[2:])))
    a, b, c, d = line(0, 0, 40, 0), line(50, 5, 80, 5), line(0, 20, 40, 20), line(50, 20, 80, 26); e = line(50, -12, 80, -13); ring = sk.addGeometry(Part.Circle(v(20, 32), App.Vector(0, 0, 1), 4)); sk.addExternal("Other", "Edge1")
    sk.addConstraint([C("Horizontal", a), C("Horizontal", b), C("Parallel", a, b), C("Equal", c, a), C("Equal", c, d), C("Radius", ring, 4), C("DistanceX", a, 1, a, 2, 40), C("Parallel", e, -3)]); sk.setLabelDistance(6, -8); doc.recompute()
    Gui.activateWorkbench("SketcherWorkbench"); Gui.getMainWindow().resize(1700, 1000); Gui.getMainWindow().show(); Gui.ActiveDocument.setEdit("Sketch"); wait(1); c = Gui.ActiveDocument.ActiveView.getCameraNode(); c.orientation.setValue(0, 0, 0, 1); c.height.setValue(70); c.position.setValue(40, 12, 500); c.nearDistance.setValue(-500); c.farDistance.setValue(1000); Gui.ActiveDocument.ActiveView.saveImage(W + "/view.png", 800, 600, "Current"); wait(.5);    # a dimension can only be hit once it was drawn
    m = Pointer(); now = Gui.clear_sketch[2]
    def over(p, dx=0, dy=0): at = m.at(v(*p)) + QtCore.QPointF(dx, dy); m.send(E.MouseMove, at + QtCore.QPointF(1, 0), Q.NoButton, Q.NoButton, PLAIN); m.send(E.MouseMove, at, Q.NoButton, Q.NoButton, PLAIN); wait(.1); return tuple(n for n in Gui.Selection.getPreselection().SubElementNames if n)
    def blue():
        """The constraints drawn in the hover color, by number. Of a stack: every one it stands for, with how many rows are blue."""
        g = coin.SoNode.getByName("ConstraintGroup"); out = {}
        for i in range(g.getNumChildren()):
            part = g.getChild(i); kids = [part.getChild(k) for k in range(part.getNumChildren())]
            if kids and kids[0].isOfType(coin.SoType.fromName("SoDatumLabel")) and [round(float(x), 2) for x in kids[0].getField("textColor").get().getString().split()] == [.04, .78, 1]: out[str(i + 1)] = 1
            for one, info in zip(kids, kids[1:]):
                if not (one.isOfType(coin.SoImage.getClassTypeId()) and info.isOfType(coin.SoInfo.getClassTypeId())): continue
                w, h, n, *px = one.image.get().getString().split()
                if n != "4" or not px: continue
                rows = (np.array([int(p, 16) for p in px]).reshape(int(h), int(w)) >> 8 == 0x0AC8FF).any(1); rows = np.flatnonzero(rows)
                if len(rows): out[",".join(sorted(str(int(x) + 1) for x in info.string.getValue().getString().split(",")))] = int((rows[-1] - rows[0]) // 32 + 1)
        return out
    def lines(): return sorted((round(l.getChild(i).point[0].getValue()[0]), round(l.getChild(i).point[0].getValue()[1])) for l in [now["lit"]] for i in range(l.getNumChildren()) if l.getChild(i).isOfType(coin.SoCoordinate3.getClassTypeId()))
    nothing = (30, 10); over(nothing); check("nothing lights up over nothing", (blue(), lines()), ({}, []))
    got = over((8, 0)); lit_up = blue(); check("over a line: all its symbols and its dimension, at both ends, and of a stack only those", (got, lit_up), (("Edge1",), {"1,3,4": 4, "2,3": 1, "4,5": 1, "7": 1}))
    over(nothing); check("off again beside it", (blue(), lines()), ({}, [])); over((8, 20)); check("another line: only its own", sorted({int(n) for k in blue() for n in k.split(",")} & {2, 6, 7}), [])
    first = (over((8, 0)), blue())[1]; over(nothing); check("the same line again, right after nothing", (over((8, 0)), blue())[1], first); over(nothing); over(nothing); check("and a third time", (over((8, 0)), blue())[1], first)
    m.click(v(8, 0)); over(nothing); m.click(v(*nothing)); over(nothing); check("again after it was clicked", (over((8, 0)), blue())[1], first); at = m.at(v(8, 0)); QtWidgets.QApplication.sendEvent(m.gl, QtGui.QWheelEvent(at, m.gl.mapToGlobal(at), QtCore.QPoint(), QtCore.QPoint(0, 120), Q.NoButton, PLAIN, Q.NoScrollPhase, False)); wait(.3); check("zooming in on it keeps it lit", set(blue()), set(first))
    c.height.setValue(70); c.position.setValue(40, 12, 500); wait(.3); over(nothing)
    over((8, 0)); at = m.at(v(8, 0)); [m.send(E.MouseMove, at + QtCore.QPointF(0, -y), Q.NoButton, Q.NoButton, PLAIN) for y in range(1, 40, 3)]; wait(.2); check("also when the mouse leaves slowly", blue(), {}); check("over a point: what is attached to it", (over((40, 0))[0][:6], blue()), ("Vertex", {"7": 1})); over(nothing)
    spots = {}
    for x, y, *way in ((20, 0, -48, 0), (20, 20, -48, 0), (20, -8, -20, 21)):
        for dy in range(*way, 5): over((x, y), 0, dy) and spots.setdefault(tuple(sorted(now["over"])), (x, y, 0, dy))
    log("       found", {k: p for k, p in spots.items()}); on = lambda *names: over(spots[names][:2], *spots[names][2:])
    on("Constraint1"); before = lines(); over(nothing); on("Constraint1"); check("the same symbol again", (len(before), lines()), (1, before)); over(nothing)
    on("Constraint4", "Constraint5"); check("one symbol for two constraints: the lines of both", (len(lines()), {(0, 20), (0, 0), (50, 20)} <= set(lines())), (4, True)); on("Constraint7"); check("over a dimension: its two points", (now["lit"].getNumChildren(), now["lit"].getChild(3).isOfType(coin.SoMarkerSet.getClassTypeId())), (4, True)); over(nothing); check("off again", (blue(), lines()), ({}, []))
    m.click(v(8, 0)); check("after a click only the selection is lit", (sel(), blue()), (["Edge1"], {})); m.click(v(*nothing)); over((8, -20)); check("over a line from another sketch: its symbols", 8 in {int(n) for k in blue() for n in k.split(",")}, True); over(nothing)
    mine.SetBool("Hover", False); over((8, 0)); check("switched off", (blue(), lines()), ({}, [])); over(nothing); mine.SetBool("Hover", True)
    mine.SetBool("Boxes", False); Gui.Selection.addSelection(doc.Name, "Sketch", "Constraint2"); wait(.3); check("no boxes when switched off", layer(), []); Gui.Selection.clearSelection(); wait(.3); mine.SetBool("Boxes", True); Gui.Selection.addSelection(doc.Name, "Sketch", "Constraint2"); wait(.3); check("and back", len(layer()), 1); mine.SetInt("BoxOpacity", 40); now["group"].touch(); wait(.3); check("a lighter box, right away", int(picture(2)[3].max()), 102); mine.SetInt("BoxOpacity", 100); Gui.Selection.clearSelection(); wait(.3)
    mine.SetBool("Click", False); m.click(v(8, 0)); m.click(v(8, 20)); check("clicks add when that is switched off", sel(), ["Edge1", "Edge3"]); mine.SetBool("Click", True); m.click(v(8, 20)); m.click(v(8, 0)); check("and back to one", sel(), ["Edge1"]); m.click(v(*nothing))
    for i in range(40): x = line(100, i * 3, 110, i * 3 + 1); y = line(115, i * 3, 125, i * 3 + 1); sk.addConstraint(C("Parallel", x, y))
    doc.recompute(); wait(.5); t = time.perf_counter(); now["over"] = {"Edge1"}; from_here = now["moved"]; now["moved"] = False; now["group"].touch(); wait(.01); took = (time.perf_counter() - t) * 1000; now["moved"] = from_here; log(f"       lighting up a line in a sketch with 48 constraints took {took:.0f} ms")

def plain():
    """Thin symbols and the symmetry repair switched off: FreeCAD's own symbols, and everything else still works."""
    mine = App.ParamGet("User parameter:BaseApp/Preferences/Mod/ClearSketch"); prefs = App.ParamGet("User parameter:BaseApp/Preferences/View"); prefs.SetInt("ConstraintSymbolSize", 24); prefs.SetUnsigned("SelectionColor", 0xFF9900FF); prefs.SetUnsigned("HighlightColor", 0x0AC8FFFF); App.ParamGet("User parameter:BaseApp/Preferences/Mod/Sketcher").SetBool("VisualisationTrackingFilter", False)
    state = Gui.clear_sketch[2]; check("the switch is read at the start", state["thin"], False); mine.SetBool("Symmetry", False)
    doc = App.newDocument("plain"); sk = doc.addObject("Sketcher::SketchObject", "Sketch"); v = App.Vector; C = Sketcher.Constraint; line = lambda *p: sk.addGeometry(Part.LineSegment(v(*p[:2]), v(*p[2:])))
    a, b, c = line(0, 0, 40, 0), line(50, 5, 80, 8), line(0, 20, 40, 24); axis = sk.addGeometry(Part.LineSegment(v(100, -10), v(100, 30)), True); p, q = (sk.addGeometry(Part.Point(v(x, 5))) for x in (90, 110))
    sk.addConstraint([C("Horizontal", a), C("Parallel", a, b), C("Equal", a, c), C("Symmetric", p, 1, q, 1, axis), C("Vertical", axis)]); doc.recompute(); Gui.activateWorkbench("SketcherWorkbench"); Gui.getMainWindow().resize(1700, 1000); Gui.getMainWindow().show(); Gui.ActiveDocument.setEdit("Sketch"); wait(1)
    kind = lambda: coin.SoNode.getByName("ConstraintGroup").getChild(3).getChild(1).getTypeId().getName().getString(); check("FreeCAD's own marker stays under the symmetry symbol", (kind(), state["symmetry"]), ("Translation", [])); check("FreeCAD's numbers are back", max(widths({"1"})) > 40, True)
    image = Gui.ActiveDocument.ActiveView; cam = image.getCameraNode(); cam.orientation.setValue(0, 0, 0, 1); cam.height.setValue(80); cam.position.setValue(55, 8, 500); cam.nearDistance.setValue(-500); cam.farDistance.setValue(1000); wait(.3)
    for n in (4, 5): Gui.Selection.addSelection(doc.Name, "Sketch", f"Constraint{n}")
    wait(.3); check("a box behind each selected symbol, a symmetry one too", (len(layer()), [100, 5, .015] in layer()), (2, True)); w, h, orange, box = picture(5); check("as large as FreeCAD's symbol", (box.shape == (h + 2, w + 2), int((box > 250).sum()) > .8 * w * h), (True, True)); Gui.Selection.clearSelection(); wait(.3)
    m = Pointer(); at = m.at(v(8, 0)); m.send(E.MouseMove, at + QtCore.QPointF(1, 0), Q.NoButton, Q.NoButton, PLAIN); m.send(E.MouseMove, at, Q.NoButton, Q.NoButton, PLAIN); wait(.2); check("hovering still works", state["over"], {"Edge1"}); image.saveImage(W + "/plain.png", 1400, 900, "Current")
    mine.SetBool("Symmetry", True); Gui.ActiveDocument.resetEdit(); wait(.4); Gui.ActiveDocument.setEdit("Sketch"); wait(.8); check("the repair is back in the next sketch you open", (kind(), len(state["symmetry"])), ("SoZoomTranslation", 1))

def own_sketch():
    App.ParamGet("User parameter:BaseApp/Preferences/Mod/Sketcher").SetBool("VisualisationTrackingFilter", True); App.ParamGet("User parameter:BaseApp/Preferences/Mod/Sketcher/General").SetBool("ConstraintFilterEnabled", True); doc = App.newDocument("own"); sk = doc.addObject("Sketcher::SketchObject", "Sketch"); v = lambda x, y, z=0: App.Vector(x + 5, y + 5, z); P = [v(0, 0), v(40, 0), v(40, 30), v(0, 30)]; C = Sketcher.Constraint
    sk.addGeometry([Part.LineSegment(P[i], P[(i + 1) % 4]) for i in range(4)]); sk.addGeometry(Part.LineSegment(v(50, 2), v(80, 2)))
    sk.addConstraint([C("Coincident", 0, 2, 1, 1), C("Coincident", 1, 2, 2, 1), C("Coincident", 2, 2, 3, 1), C("Coincident", 3, 2, 0, 1), C("Horizontal", 0), C("Vertical", 1), C("Horizontal", 2), C("Vertical", 3), C("Horizontal", 4), C("Parallel", 0, 4)])
    doc.recompute(); Gui.activateWorkbench("SketcherWorkbench"); Gui.getMainWindow().resize(1700, 1000); Gui.getMainWindow().show(); Gui.ActiveDocument.setEdit("Sketch"); wait(1)
    c = Gui.ActiveDocument.ActiveView.getCameraNode(); c.orientation.setValue(0, 0, 0, 1); c.height.setValue(60); c.position.setValue(43, 20, 500); wait(.5); m = Pointer()
    App.ParamGet("User parameter:BaseApp/Preferences/View").SetInt("ConstraintSymbolSize", 24); App.ParamGet("User parameter:BaseApp/Preferences/View").SetUnsigned("SelectionColor", 0xFF9900FF); Gui.ActiveDocument.resetEdit(); wait(.3); Gui.ActiveDocument.setEdit("Sketch"); wait(.6); c = Gui.ActiveDocument.ActiveView.getCameraNode(); c.orientation.setValue(0, 0, 0, 1); c.height.setValue(60); c.position.setValue(43, 20, 500); wait(.4); m = Pointer()
    bottom, right, top, other = v(30, 0), v(40, 12), v(12, 30), v(60, 2); empty = v(20, 12)
    m.click(bottom); check("a click selects", sel(), ["Edge1"])
    m.click(top); check("a click on another line replaces", sel(), ["Edge3"])
    m.click(bottom, SHIFT); check("Shift adds", sel(), ["Edge1", "Edge3"])
    m.click(other, CTRL); check("Ctrl adds too", sel(), ["Edge1", "Edge3", "Edge5"])
    m.click(top, SHIFT); check("Shift on a selected one removes it", sel(), ["Edge1", "Edge5"])
    m.click(bottom); check("a plain click on one of several keeps only that one", sel(), ["Edge1"])
    m.click(empty); check("a click on nothing clears", sel(), [])
    m.click(bottom); m.click(empty); check("a click on nothing right after a click on a line clears", sel(), [])
    m.click(bottom); near = shown(); check("the filter shows what belongs to the line", {5, 10} <= near and not near & {6, 7, 8, 9}, True)
    spots = {}; mid = m.at(v(20, 0))                                  # find the symbols on screen, from the top: where two touch, FreeCAD gives both the click
    for dy in range(-42, 37, 6):
        for dx in (-12, 0, 12):
            a = mid + QtCore.QPointF(dx, dy); m.send(E.MouseMove, a, Q.NoButton, Q.NoButton, PLAIN)
            for n in Gui.Selection.getPreselection().SubElementNames: spots.setdefault(n, []).append(a)
    log("       found", {n: len(p) for n, p in spots.items()}); five, ten = spots["Constraint5"][0], spots["Constraint10"][0]
    m.click(five); check("a click on a symbol leaves only the symbol selected", sel(), ["Constraint5"]); wait(.3)
    check("its neighbours stay visible", shown(), near); away = lambda: (m.send(E.MouseMove, m.at(empty), Q.NoButton, Q.NoButton, PLAIN), wait(.3)); fill = App.ParamGet("User parameter:BaseApp/Preferences/View").GetUnsigned("SelectionColor") | 255
    m.click(five); check("a second click on it keeps it selected", sel(), ["Constraint5"]); m.click(bottom); m.click(bottom); check("the same for a line", sel(), ["Edge1"])
    m.click(right); away(); before = picture(6); Gui.Selection.addSelection(doc.Name, "Sketch", "Constraint6"); wait(.3); w, h, orange, box = picture(6)
    check("a selected symbol: orange, the same size, a slightly larger black box behind it", (before[3], (w, h) == before[:2], 20 < orange < 100, box.shape == (h + 2, w + 2), int((box > 250).sum()) > 1000), (None, True, True, True, True))
    check("lines and points < boxes < symbols < selected symbols", ([z for x, y, z in layer()], height(5), height(6)), ([.015], .016, .017))
    m.click(bottom); m.click(five); away(); one = picture(5); Gui.Selection.addSelection(doc.Name, "Sketch", "Constraint10"); wait(.3); both = picture(5); check("two symbols in one picture: a box for each selected one", (one[:2] == both[:2], 1.6 < (both[3] > 250).sum() / (one[3] > 250).sum() < 2.4), (True, True)); Gui.Selection.removeSelection(doc.Name, "Sketch", "Constraint10"); wait(.3); m.click(right); away()
    Gui.Selection.removeSelection(doc.Name, "Sketch", "Constraint6"); wait(.3); check("the box goes away again", (picture(6), layer()), (before, [])); m.click(bottom)
    m.click(ten); check("a click on a neighbouring symbol moves on to it", sel(), ["Constraint10"]);
    m.click(five, SHIFT); check("Shift adds a symbol", sel(), ["Constraint10", "Constraint5"]); m.click(five, SHIFT); check("Shift on it again removes it", sel(), ["Constraint10"])
    m.click(bottom); m.click(ten); Gui.runCommand("Std_Delete"); wait(.5); check("Delete removes the constraint and not the line", (sk.ConstraintCount, sk.GeometryCount), (9, 5)); doc.undo(); wait(.5)
    m.click(empty); m.click(bottom); m.click(right, SHIFT); m.click(other, to=v(60, 8)); check("dragging keeps the selection", (sel(), round(sk.Geometry[4].StartPoint.y) > 7), (["Edge1", "Edge2"], True))
    on = lambda i, f=.6: sk.Geometry[i].StartPoint + (sk.Geometry[i].EndPoint - sk.Geometry[i].StartPoint) * f    # the drag moved things
    m.click(empty); m.click(on(0)); m.click(on(0, 1)); check("a point replaces a line", [s[:6] for s in sel()], ["Vertex"])
    Gui.ActiveDocument.resetEdit(); wait(.4); Gui.ActiveDocument.setEdit("Sketch"); wait(.8); c = Gui.ActiveDocument.ActiveView.getCameraNode(); c.orientation.setValue(0, 0, 0, 1); c.height.setValue(60); c.position.setValue(43, 20, 500); wait(.4)
    m.click(empty); m.click(on(0)); m.click(on(2, .4)); check("after closing and reopening the sketch", sel(), ["Edge3"]); m.gl = Pointer().gl
    m.click(empty); n = sk.GeometryCount; Gui.runCommand("Sketcher_CreateLine"); wait(.4); m.click(v(5, 10)); m.click(v(20, 20)); Gui.runCommand("Sketcher_StopOperation"); wait(.4); check("the line tool still draws", sk.GeometryCount > n, True)
    sk.addGeometry([Part.LineSegment(v(50, 12), v(60, 20)), Part.LineSegment(v(65, 12), v(75, 24))]); doc.recompute(); wait(.4); one, two = v(52.5, 14), v(67.5, 15)
    for tool, points, kind in (("Sketcher_ConstrainVertical", (one,), "Vertical"), ("Sketcher_ConstrainParallel", (two, on(1)), "Parallel")):
        m.click(empty); n = sk.ConstraintCount; Gui.runCommand(tool); wait(.4)
        for p in points: m.click(p)
        check(f"the {kind} tool still works by clicking", (sk.ConstraintCount - n, sk.Constraints[-1].Type), (1, kind)); Gui.runCommand("Sketcher_StopOperation"); wait(.4)

def run():
    global bad
    class Errors:                                                     # an error inside the add-on only shows up here
        text = ""
        def write(self, t): Errors.text += t
        def flush(self): pass
    sys.stderr = Errors()
    try: check("the add-on is loaded", hasattr(Gui, "clear_sketch"), True); {"clicks": own_sketch, "symbols": symbols, "symmetry": symmetry, "hover": hover, "plain": plain}[os.path.basename(W).split("_")[0]]()
    except BaseException: bad += 1; log(traceback.format_exc())
    check("no hidden errors", Errors.text[-1500:], ""); log("ALL PASSED" if not bad else f"{bad} FAILED"); L.close(); os._exit(0)
QtCore.QTimer.singleShot(3000, run)
