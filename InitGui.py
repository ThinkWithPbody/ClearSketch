# ClearSketch: five changes to FreeCAD's sketch mode.
# 1. A plain click selects only what you click. Hold Shift (or Ctrl) to add. Drawing and constraint tools work as before.
# 2. A selected constraint symbol gets a black box, see-through at first, because a thin orange dash is easy to miss. The boxes lie on top of the
#    lines and under all symbols, so a box never hides another symbol.
# 3. Constraint symbols are drawn thinner and sharper, without the black outline and without the numbers. A name you typed stays, a bit smaller.
#    Their size: Preferences > Sketcher > Display > "Constraint symbol size", rounded so that every stroke is a whole number of pixels wide.
#    FreeCAD uses a new size the next time you open a sketch.
# 4. Symmetry symbols can be clicked. FreeCAD's own cannot. Where one sits on a point, the middle is the point and the rest is the symbol.
# 5. Hovering lights up what belongs together: over a symbol or a dimension its lines and points, over a line or a point its symbols and dimensions.
# Each can be switched off: Preferences > Sketcher > ClearSketch, which is settings.ui. 3 is read at the start, 4 when a sketch opens.
# It changes nothing in your files. FreeCAD runs this at every start. Off: delete the ClearSketch folder. Tests: tests/sketch_tests.ps1.
def clear_sketch():                                                   # everything sits inside: FreeCAD throws this file's own names away
    import math, os, re
    import numpy as np
    import FreeCAD as App, FreeCADGui as Gui
    from PySide import QtCore, QtGui, QtSvg, QtWidgets
    from pivy import coin
    view = App.ParamGet("User parameter:BaseApp/Preferences/View"); mine = App.ParamGet("User parameter:BaseApp/Preferences/Mod/ClearSketch")
    Gui.addPreferencePage(os.path.join(os.path.dirname((lambda: 0).__code__.co_filename), "settings.ui"), "Sketcher")
    now = {"thin": mine.GetBool("Symbols", True), "sketch": None, "group": None, "sensor": None, "drawn": {}, "press": None, "cleared": False, "icons": {}, "shapes": {}, "boxed": {}, "layer": None, "symmetry": [], "viewer": None, "lit": None, "over": set(), "moved": True, "busy": False, "watch": None}
    LIT, BOX, SYMBOL, CHOSEN = .0145, .015, .016, .017                            # mm over the sketch. FreeCAD's lines and points reach up to .014, its symbols lie under them at .004

    def selected(): return {n for s in Gui.Selection.getSelectionEx() if s.Object == now["sketch"] for n in s.SubElementNames}

    # ---- the symbols
    # FreeCAD shrinks its toolbar icons and fills them with one color, black outline included. It looks for a ready picture
    # called "<icon><size setting>" first, so that is where the thin ones go. The toolbar keeps its own.
    KINDS = "Horizontal Vertical PointOnObject Tangent Parallel Perpendicular EqualLength Symmetric Block SnellsLaw".split()
    EQUAL = '<svg xmlns="http://www.w3.org/2000/svg"><rect x="16" y="24" width="32" height="4"/><rect x="16" y="36" width="32" height="4"/></svg>'    # FreeCAD's falls between pixels

    def pixels_for(size):
        """The strokes are 1/16 of an icon, so only multiples of 16 pixels are sharp."""
        return 16 * max(1, round(size * max(s.devicePixelRatio() for s in QtWidgets.QApplication.screens()) / 16))

    def load_icons():
        """Once, before the first sketch is drawn: FreeCAD keeps the first picture it gets."""
        files = {}
        for kind in KINDS:
            file = QtCore.QFile(f"icons:Constraint_{kind}.svg")
            if not file.open(QtCore.QIODevice.ReadOnly): continue     # FreeCAD then draws its own
            svg = EQUAL if kind == "EqualLength" else re.sub("(fill|stroke):#280000", r"\1:none", bytes(file.readAll()).decode("utf8"))
            now["icons"][kind] = QtSvg.QSvgRenderer(QtCore.QByteArray(re.sub(r"<svg([^>]*)>", lambda m: "<svg" + re.sub(r'\s(width|height|viewBox)="[^"]*"', "", m[1]) + ' width="64" height="64" viewBox="0 0 64 64">', svg, count=1).encode("utf8")))
            for size in range(6, 97):                                 # what the setting allows
                px = pixels_for(size)
                if (kind, px) not in files:
                    picture = drawing(kind, px, px, px); now["shapes"][kind, px] = solid(picture)
                    data = QtCore.QByteArray(); buffer = QtCore.QBuffer(data); buffer.open(QtCore.QIODevice.WriteOnly); picture.save(buffer, "PNG"); files[kind, px] = data.data()
                Gui.addIcon(f"Constraint_{kind}{size}", files[kind, px], "PNG")

    def drawing(kind, px, w, h, angle=0, x=None):
        image = QtGui.QImage(w, h, QtGui.QImage.Format_RGBA8888); image.fill(0); p = QtGui.QPainter(image); p.setRenderHint(QtGui.QPainter.Antialiasing)
        odd = .5 if px % 32 and kind != "EqualLength" else 0          # a middle stroke 1 or 3 pixels wide sits beside the middle, or it blurs
        p.translate((w / 2 if x is None else x) + odd, h / 2 + odd); p.rotate(angle); now["icons"][kind].render(p, QtCore.QRectF(-px / 2, -px / 2, px, px)); p.end(); return image

    def solid(picture): return np.frombuffer(picture.constBits(), np.uint8).reshape(picture.height(), picture.width(), 4)[::-1, :, 3].copy()    # bottom row first, like FreeCAD's

    def redraw(*_):
        """After FreeCAD has drawn symbols: drop the numbers, smooth the tilted ones, put a box behind the selected ones."""
        if not now["group"]: return
        now["busy"] = True
        try: draw()
        finally: now["busy"] = False

    def draw():
        ids = {int(n[10:]) - 1 for n in selected() if re.fullmatch(r"Constraint\d+", n)}; drawn = {}; boxed = {}; constraints = None; now["symmetry"] = []; related = light(ids); solid_box = mine.GetInt("BoxOpacity", 20) * mine.GetBool("Boxes", True)
        for i in range(now["group"].getNumChildren()):
            part = now["group"].getChild(i)
            if part.getNumChildren() == 4 and part.getChild(0).isOfType(coin.SoType.fromName("SoDatumLabel")) and now["repair"]: now["symmetry"].append(clickable(part))
            kids = [part.getChild(k) for k in range(part.getNumChildren())]
            for k, (image, info) in enumerate(zip(kids, kids[1:])):
                if not (image.isOfType(coin.SoImage.getClassTypeId()) and info.isOfType(coin.SoInfo.getClassTypeId())): continue
                held = [int(n) for n in info.string.getValue().getString().split(",") if n.strip().isdigit()]; state = lambda: (image.getNodeId(), ids & set(held), related & set(held), solid_box)
                if now["drawn"].get((i, k)) == state():
                    if (i, k) in now["boxed"]: boxed[i, k] = now["boxed"][i, k]
                elif (a := read(image)) is not None:
                    if constraints is None: constraints = now["sketch"].Constraints
                    these = [constraints[n] for n in held if n < len(constraints)]; before = a
                    if not now["thin"]: pass                          # FreeCAD's own symbols, numbers included
                    elif len(these) == 1 and these[0].Type == "Symmetric" and "Symmetric" in now["icons"] and not these[0].Name: a = smooth(a, these[0])
                    elif len(these) == 1 and these[0].Name: a = named(a, these[0])
                    elif not any(c.Name for c in these): a = without_numbers(a, rows=len({c.Type for c in these}))
                    if ids & set(held) and solid_box: boxed[i, k] = as_text(solid_box / 100 * boxes(a, len(these) == 1, bool(these[0].Name) or not now["thin"]))
                    if related & set(held): a = lit(a, these, [n in related for n in held if n < len(constraints)])
                    if a is not before: image.image.set(as_text(a))
                drawn[i, k] = state(); lift(kids[k - 1], CHOSEN if ids & set(held) else SYMBOL)
        now.update(drawn=drawn, boxed=boxed); draw_boxes()

    def draw_boxes():
        """In a layer of their own, each at the place of its symbol."""
        shown = now["group"].getField("enable").get().getString().strip("[ ]").split(","); now["layer"].removeAllChildren()
        for (i, k), picture in now["boxed"].items():
            if i < len(shown) and "FALSE" in shown[i]: continue
            part = now["group"].getChild(i); one = coin.SoSeparator(); image = coin.SoImage(); image.image.set(picture); image.vertAlignment = coin.SoImage.HALF; image.horAlignment = coin.SoImage.CENTER
            for n in range(1, k, 3):                                  # the second symbol of a pair counts from the first
                place = marker(); at = spot(part.getChild(n)); x, y, z = at.get().getString().split(); z = float(z)
                place.getField("abPos").set(f"{x} {y} {math.copysign(BOX, z) if z else 0}"); place.getField("translation").set(part.getChild(n).getField("translation").get().getString() if part.getChild(n).getField("abPos") else "0 0 0"); one.addChild(place)
            one.addChild(image); now["layer"].addChild(one)

    # ---- hovering
    def touched(*_):
        """At once when FreeCAD draws something. It does so for each new thing under the mouse, but forgets to say when there is nothing: then the mouse moved and no name came."""
        if now["moved"] and not now["busy"]: now["over"] = set(); left.start()

    def forget():
        """FreeCAD still remembers what was under the mouse, and would not report the same thing again."""
        if now["sketch"] and not now["over"] and not QtWidgets.QApplication.mouseButtons(): Gui.Selection.clearPreselection()
    left = QtCore.QTimer(); left.setSingleShot(True); left.timeout.connect(forget)

    def light(chosen):
        """Lights up the lines and points of a symbol or a dimension. For a line or a point, gives the numbers of its constraints and lights up the dimensions among them."""
        now["lit"].removeAllChildren(); related = set(); names = now["over"] if mine.GetBool("Hover", True) else ()
        if not names: return related
        sketch = now["sketch"]; constraints = sketch.Constraints; ends = lambda c: [(g, int(p)) for g, p in ((c.First, c.FirstPos), (c.Second, c.SecondPos), (c.Third, c.ThirdPos)) if g > -2000]    # -2000: nothing
        own = {int(n[10:]) - 1 for n in names if re.fullmatch(r"Constraint\d+", n)}
        if own: show([e for n in own if n < len(constraints) for e in ends(constraints[n])]); return related
        for n in names:
            number = int("0" + re.sub(r"\D", "", n)); axis = {"H_Axis": -1, "V_Axis": -2}.get(n)
            if n == "RootPoint" or n.startswith("Vertex"): at = (-1, 1) if n == "RootPoint" else sketch.getGeoVertexIndex(number - 1); related |= {i for i, c in enumerate(constraints) if (at[0], int(at[1])) in ends(c)}
            elif axis or number: geo = axis or (-2 - number if n.startswith("External") else number - 1); related |= {i for i, c in enumerate(constraints) if geo in [g for g, _ in ends(c)]}
        shade = color("HighlightColor", 0x0AC8FFFF) / 255
        for i in related - chosen:
            part = now["group"].getChild(i) if i < now["group"].getNumChildren() else None
            if part is not None and part.getNumChildren() and part.getChild(0).isOfType(coin.SoType.fromName("SoDatumLabel")):    # a dimension
                field = part.getChild(0).getField("textColor")
                if not np.allclose([float(v) for v in field.get().getString().split()], shade, atol=.002): field.set(" ".join(map(str, shade)))   # FreeCAD sets its own colors again at the next hover
        return related

    def show(ends):
        def points(kind, places): node = coin.SoCoordinate3(); node.point.setValues(0, len(places), [(p.x, p.y, LIT) for p in places]); now["lit"].addChild(node); now["lit"].addChild(kind)
        paint = coin.SoBaseColor(); paint.rgb.setValue(*(color("HighlightColor", 0x0AC8FFFF) / 255)); style = coin.SoDrawStyle(); now["lit"].addChild(paint); now["lit"].addChild(style)
        style.lineWidth = coin.SoNode.getByName("CurvesDrawStyle").lineWidth.getValue() + 1; dots = []
        for g, p in ends:
            if p: dots.append(now["sketch"].getPoint(g, p)); continue
            geo = now["sketch"].Geometry[g] if g >= 0 else now["sketch"].ExternalGeo[-g - 1]
            if geo.TypeId == "Part::GeomPoint": dots.append(App.Vector(geo.X, geo.Y, 0))
            else: points(coin.SoLineSet(), geo.discretize(2 if geo.TypeId == "Part::GeomLineSegment" else 200))
        if dots: marks = coin.SoMarkerSet(); marks.markerIndex.setValues(0, len(dots), [coin.SoNode.getByName("PointSet0").markerIndex[0]] * len(dots)); points(marks, dots)

    def lit(a, these, on):
        """The picture with the symbols that belong to the line in the hover color. A stack has a row for each type, in the order of its constraints."""
        kinds = list(dict.fromkeys(c.Type for c in these)); wanted = {c.Type for c, o in zip(these, on) if o}; rows = []; top = 0; a = a.copy()
        for kind in kinds:                                            # from the top. The first row is the last one in the picture
            shapes = [s for (k, px), s in now["shapes"].items() if k == {"Equal": "EqualLength"}.get(kind, kind) and px <= min(a.shape[:2])]
            at = next(((y, len(s)) for y in range(top, a.shape[0]) for s in shapes if y + len(s) <= a.shape[0] and (a[a.shape[0] - y - len(s):a.shape[0] - y, :len(s), 3] == s).all()), None)
            if at is None:                                            # FreeCAD's own symbols, or one with a name: look for the gaps
                ink = np.flatnonzero((a[..., 3] > 25).any(1)); parts = np.split(ink, np.flatnonzero(np.diff(ink) > 3) + 1)[::-1]; parts = parts if len(parts) == len(kinds) else [ink] * len(kinds)    # not clear: all of it
                rows = [(p[0], p[-1] + 1 - p[0]) for k, p in zip(kinds, parts) if k in wanted and len(p)]; break
            top = sum(at); rows += [(a.shape[0] - top, top - at[0])] * (kind in wanted)
        for y, h in rows:
            part = a[y:y + h]; part[abs(part[..., :3] - color("SelectionColor", 0x00ABFFFF)).sum(-1) >= 60, :3] = color("HighlightColor", 0x0AC8FFFF)
        return a

    def marker(): source = coin.SoInput(); source.setBuffer("#Inventor V2.1 ascii\nSoZoomTranslation { }"); return coin.SoDB.readAll(source).getChild(0)    # FreeCAD's own kind of node

    def spot(place): return place.getField("abPos") or place.getField("translation")    # the plain kind, under symmetry symbols, has only the second

    def clickable(part):
        """FreeCAD's click test only knows the kind of marker that the other symbols stand on. Symmetry symbols stand on a plain one: give them the usual kind."""
        place = part.getChild(1)
        if not place.getField("abPos"): new = marker(); new.getField("translation").set(place.getField("translation").get().getString()); part.replaceChild(1, new); place = new
        at = place.getField("translation").get().getString()
        if float(at.split()[2]): place.getField("abPos").set(at); place.getField("translation").set("0 0 0")    # FreeCAD writes the place where the plain kind keeps it
        return place

    def lift(place, height):
        """Symbols go on top of the boxes, and with that on top of everything in the sketch. The selected ones go highest: two can share one spot."""
        place = spot(place); x, y, z = place.get().getString().split(); want = math.copysign(height, float(z))
        if float(z) and abs(float(z) - want) > 1e-6: place.set(f"{x} {y} {want}")

    def read(image):
        """The picture's colors, or None when FreeCAD left it empty: hidden, or drawn as part of a neighbour."""
        w, h, parts, *pixels = image.image.get().getString().split()  # as text: Coin's Python bridge cannot hand over the bytes
        if parts == "4": pixels = np.array([int(p, 16) for p in pixels]).reshape(int(h), int(w)); return np.stack([pixels >> s & 255 for s in (24, 16, 8, 0)], -1).astype(float)

    def as_text(a):
        a = a.round().astype(int); a = a[..., 0] << 24 | a[..., 1] << 16 | a[..., 2] << 8 | a[..., 3]
        return f"{a.shape[1]} {a.shape[0]} 4 " + " ".join(f"0x{p:x}" for p in a.flat)

    def without_numbers(a, rows):
        """Finds our own symbol at the top left and cuts off what stands to the right. FreeCAD measures clicks from that corner, so it has to stay."""
        for (_, px), shape in now["shapes"].items():
            if a.shape[0] >= px < a.shape[1] and (a[-px:, :px - 2, 3] == shape[:, :-2]).all():    # a number can reach 2 pixels into the symbol
                a = a[-px if rows == 1 else 0:, :px].copy(); a[-px:, :, 3] = shape; return a
        return a

    def tilt(c): p, q = (now["sketch"].getPoint(*at) for at in ((c.First, c.FirstPos), (c.Second, c.SecondPos))); return -math.atan2(q.y - p.y, q.x - p.x)

    def named(a, c):
        """Symbol and name side by side. FreeCAD hangs the name, as tall as the symbol, from the bottom edge."""
        kind = {"Equal": "EqualLength"}.get(c.Type, c.Type); px = pixels_for(view.GetInt("ConstraintSymbolSize", 15))
        if kind not in now["icons"]: return a
        turn = tilt(c) if kind == "Symmetric" else 0; cell = 2 * math.ceil(px * (abs(math.cos(turn)) + abs(math.sin(turn))) / 2)
        font = QtWidgets.QApplication.font(); font.setPixelSize(round(px * .56)); image = drawing(kind, px, cell + QtGui.QFontMetrics(font).horizontalAdvance(c.Name) + px // 4, cell, math.degrees(turn), cell / 2)
        p = QtGui.QPainter(image); p.setRenderHint(QtGui.QPainter.TextAntialiasing); p.setFont(font); p.setPen(QtCore.Qt.black); p.drawText(QtCore.QRect(cell, 0, image.width(), cell), int(QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter), c.Name); p.end()
        out = np.empty((cell, image.width(), 4)); out[:] = a[np.unravel_index(a[..., 3].argmax(), a.shape[:2])]; out[..., 3] = solid(image); return out

    def smooth(a, c):
        """The symmetry symbol follows its two points. FreeCAD turns the finished picture, which leaves it ragged: draw it turned instead."""
        turn = tilt(c); h, w = a.shape[:2]
        px = 16 * round(w / (abs(math.cos(turn)) + abs(math.sin(turn))) / 16); out = np.empty_like(a); out[:] = a[np.unravel_index(a[..., 3].argmax(), (h, w))]
        out[..., 3] = solid(drawing("Symmetric", px, w, h, math.degrees(turn))); return out

    def color(name, default): v = view.GetUnsigned(name, default); return np.array([v >> 24 & 255, v >> 16 & 255, v >> 8 & 255])

    def boxes(a, single, name):
        """The black boxes for one picture, which can hold several symbols: only the selected ones get one."""
        px = pixels_for(view.GetInt("ConstraintSymbolSize", 15)); room = px // 32; a = np.pad(a, ((room, room), (room, room), (0, 0)))
        near = np.minimum(*(abs(a[..., :3] - color(*c)).sum(-1) for c in (("SelectionColor", 0x00ABFFFF), ("HighlightColor", 0x0AC8FFFF)))) < 60; ys, xs = np.nonzero(near & (a[..., 3] > 25)); h, w = near.shape; out = np.zeros_like(a)
        if not len(ys): return out
        size = h if single and not now["thin"] else px + 2 * room; left, right = ((w - size) / 2, (w + size) / 2) if single and not name else (0, w) if single else (0, max(size, min(w, xs.max() + px / 4)))
        rows = np.unique(ys); middles = [h / 2] if single else [(r[0] + r[-1] + 1) / 2 for r in np.split(rows, np.flatnonzero(np.diff(rows) > px / 4) + 1)]    # in a stack, a box for each selected symbol
        r = 7 * px / 32; yy, xx = np.mgrid[:h, :w] + .5; edge = np.min([np.hypot(np.maximum(abs(xx - (left + right) / 2) - ((right - left) / 2 - r), 0), np.maximum(abs(yy - m) - (size / 2 - r), 0)) - r for m in middles], 0)
        out[..., 3] = np.clip(.5 - edge, 0, 1) * 255; return out

    # ---- the click
    def picked(): return {(s.DocumentName, s.ObjectName, n) for s in Gui.Selection.getSelectionEx("", 0) for n in s.SubElementNames}

    def clicked(before, before_raw):
        """FreeCAD has just added or removed what was clicked: keep only that."""
        if not now["sketch"] or now["cleared"]: return                # FreeCAD cleared everything: the click was on nothing
        hit = [n for n in selected() ^ before if n.startswith("Constraint")]; panel = Gui.getMainWindow().findChild(QtWidgets.QListWidget, "listWidgetConstraints")
        if hit and panel:                                             # picked in the panel's list: its filter then keeps showing the neighbours
            panel.blockSignals(True); panel.clearSelection()
            for n in hit: panel.item(int(n[10:]) - 1).setSelected(True)
            panel.blockSignals(False); panel.itemSelectionChanged.emit()
        else:
            hit = picked() ^ before_raw                               # FreeCAD's own names, or it cannot deselect them later
            if hit and picked() != hit:
                Gui.Selection.clearSelection()
                for item in hit: Gui.Selection.addSelection(*item)

    def reach(w, at, tool):
        """Around a point FreeCAD gives the point every click, up to "Pick radius" away. On a symmetry symbol, keep that to the middle."""
        if not now["symmetry"]: return
        r = w.devicePixelRatioF(); half = pixels_for(view.GetInt("ConstraintSymbolSize", 15)) / 2; x, y = at.x() * r, (w.height() - 1 - at.y()) * r; shown = Gui.ActiveDocument.ActiveView; place = Gui.ActiveDocument.EditingTransform; on = False
        for p in now["symmetry"] if not tool else ():                 # tools want the points
            sx, sy, _ = p.getField("abPos").get().getString().split(); a, b = shown.getPointOnViewport(place.multVec(App.Vector(float(sx), float(sy), 0)))
            if abs(a - x) <= half and abs(b - y) <= half: on = True; break
        now["viewer"] = shown.getViewer(); now["viewer"].setPickRadius(1. if on else view.GetFloat("PickRadius", 5.))

    class Mouse(QtCore.QObject):
        def eventFilter(self, w, e):
            kind = e.type()
            if kind in (QtCore.QEvent.MouseMove, QtCore.QEvent.MouseButtonPress): now["moved"] = True
            if now["sketch"] and kind == QtCore.QEvent.MouseMove and not e.buttons() and w.inherits("QOpenGLWidget"): reach(w, e.position(), w.cursor().shape() == QtCore.Qt.BitmapCursor)
            if now["sketch"] and kind in (QtCore.QEvent.MouseButtonPress, QtCore.QEvent.MouseButtonRelease) and e.button() == QtCore.Qt.LeftButton and w.inherits("QOpenGLWidget"):
                if not mine.GetBool("Click", True): now["press"] = None
                elif kind == QtCore.QEvent.MouseButtonPress:
                    tool = w.cursor().shape() == QtCore.Qt.BitmapCursor  # drawing and constraint tools have their own cursor
                    now["press"] = None if tool or e.modifiers() & (QtCore.Qt.ShiftModifier | QtCore.Qt.ControlModifier) else e.position(); now["cleared"] = False
                elif now["press"]:
                    still = (e.position() - now["press"]).manhattanLength() < QtWidgets.QApplication.startDragDistance(); now["press"] = None
                    if still: before = selected(), picked(); QtCore.QTimer.singleShot(0, lambda: clicked(*before))
            return False

    def opened(sketch):
        group = coin.SoNode.getByName("ConstraintGroup")
        if Gui.ActiveDocument is None or Gui.ActiveDocument.getInEdit() is None or group is None: return
        find = coin.SoSearchAction(); find.setNode(group); find.setSearchingAll(True); find.apply(Gui.ActiveDocument.ActiveView.getSceneGraph()); layer = coin.SoSeparator(); hands_off = coin.SoPickStyle(); hands_off.style = coin.SoPickStyle.UNPICKABLE; layer.addChild(hands_off); inner, lit_up = coin.SoSeparator(), coin.SoSeparator(); layer.addChild(lit_up); layer.addChild(inner)
        if not find.getPath(): return
        home = find.getPath().getNodeFromTail(1); home.insertChild(layer, home.findChild(group))
        now.update(repair=mine.GetBool("Symmetry", True), sketch=sketch, group=group, drawn={}, boxed={}, layer=inner, lit=lit_up, symmetry=[], sensor=coin.SoNodeSensor(redraw, None)); now["sensor"].attach(group); redraw()
        now["watch"] = coin.SoNodeSensor(touched, None); now["watch"].setPriority(0); now["watch"].attach(group)

    def closed():
        if now["sensor"]: now["sensor"].detach(); now["watch"].detach()
        if now["viewer"]: now["viewer"].setPickRadius(view.GetFloat("PickRadius", 5.))
        now.update(sketch=None, group=None, sensor=None, watch=None, over=set(), drawn={}, boxed={}, layer=None, lit=None, symmetry=[], viewer=None, press=None)

    class Edits:
        def slotCreatedObject(self, vp):                              # FreeCAD's icons are there from the first sketch on
            if now["thin"] and not now["icons"] and vp.Object.isDerivedFrom("Sketcher::SketchObject"): load_icons()
        def slotInEdit(self, vp):
            if vp.Object.isDerivedFrom("Sketcher::SketchObject"): closed(); QtCore.QTimer.singleShot(0, lambda: opened(vp.Object))
        def slotResetEdit(self, vp): closed()

    class Cleared:                                                    # FreeCAD clears only for a click on nothing; a click on an item adds or removes just that item
        def clearSelection(self, doc): now["cleared"] = True
        def setPreselection(self, doc, obj, name):
            if not now["sketch"] or (doc, obj) != (now["sketch"].Document.Name, now["sketch"].Name): return
            if now["moved"]: now.update(moved=False, over=set())
            now["over"].add(name.split(".")[-1])                      # one symbol can stand for several constraints, which come one by one

    keep = Gui.clear_sketch = (Edits(), Mouse(), now, Cleared())                # FreeCAD does not hold on to these itself
    Gui.addDocumentObserver(keep[0]); QtWidgets.QApplication.instance().installEventFilter(keep[1]); Gui.Selection.addObserver(keep[3])

clear_sketch()
