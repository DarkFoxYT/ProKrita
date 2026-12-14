import json
from collections import defaultdict
from os.path import basename
from krita import Krita, ManagedColor
from PyQt5.QtCore import Qt, QSize, QTimer
from PyQt5.QtGui import QColor, QImageReader, QIcon, QPixmap
from PyQt5.QtWidgets import (QDialog, QFileDialog, QGridLayout, QTabWidget, QButtonGroup, QWidget, QLabel, QComboBox, QHBoxLayout, QScrollArea, QSpinBox,
                             QMessageBox, QPushButton, QVBoxLayout)


BRUSHES = {'Oils': [('Loaded hog', 'ProKrita_Loaded_hog.kpp'),
          ('Butter knife', 'ProKrita_Butter_knife.kpp'),
          ('Wet paint', 'ProKrita_Wet_paint.kpp'),
          ('Soft filbert', 'ProKrita_Soft_filbert.kpp'),
          ('Broken color', 'ProKrita_Broken_color.kpp'),
          ('Oil flecks', 'ProKrita_Oil_flecks.kpp'),
          ('Dry paint', 'ProKrita_Dry_paint.kpp'),
          ('Scumble', 'ProKrita_Scumble.kpp'),
          ('Oil sketch', 'ProKrita_Oil_sketch.kpp'),
          ('Thin glaze', 'ProKrita_Thin_glaze.kpp')],
 'Blend': [('Textured blend', 'k)_Blender_Textured_Soft.kpp'),
           ('Finger smear', 'k)_Blender_Smear.kpp'),
           ('Rake', 'k)_Blender_Rake.kpp'),
           ('Knife edge', 'k)_Blender_Knife_Edge.kpp'),
           ('Soft blend', 'k)_Blender_Basic.kpp'),
           ('Blur', 'k)_Blender_Blur.kpp')],
 'Draw': [('4B pencil', 'c)_Pencil-3_Large_4B.kpp'),
          ('Soft pencil', 'c)_Pencil-4_Soft.kpp'),
          ('Studio ink', 'd)_Ink-3_Gpen.kpp'),
          ('Rough ink', 'd)_Ink-7_Brush_Rough.kpp'),
          ('Fine liner', 'd)_Ink-2_Fineliner.kpp'),
          ('Sumi ink', 'd)_Ink-8_Sumi-e.kpp'),
          ('Hard round', 'b)_Basic-5_Size_Opacity.kpp'),
          ('Airbrush', 'b)_Airbrush_Soft.kpp'),
          ('Paper grain', 'h)_Chalk_Grainy.kpp'),
          ('Charcoal', 'f)_Charcoal_Rock_Soft.kpp')],
 'Texture': [('Flat brush', 'f)_Bristles-5_Flat.kpp'),
             ('Dry roller', 'f)_Dry_Roller.kpp'),
             ('Watercolor', 'j)_Watercolor_Texture.kpp'),
             ('Soft wash', 'j)_Waterpaint_Soft_Edges.kpp'),
             ('Splatter', 'y)_Texture_Splat.kpp'),
             ('Fine spray', 'y)_Texture_Spray.kpp'),
             ('Hair', 'y)_Texture_Hair.kpp'),
             ('Wood grain', 'y)_Texture_Wood_Fiber.kpp')],
 'Foliage': [('Leaf clusters', 'ProKrita_Leaf_clusters.kpp'),
             ('Bush shade', 'ProKrita_Bush_shade.kpp'),
             ('Wild herbs', 'z)_Stamp_Herbals.kpp'),
             ('Grass patch', 'z)_Stamp_Grass_Patch.kpp'),
             ('Grass', 'z)_Stamp_Grass.kpp'),
             ('Tree', 'z)_Stamp_Stylised_Tree.kpp')]}


def extract(image):
    bins = defaultdict(lambda: [0, 0, 0, 0])
    for y in range(image.height()):
        for x in range(image.width()):
            c = image.pixelColor(x, y)
            r, g, b, a = c.getRgb()
            if a < 24:
                continue
            entry = bins[r // 24, g // 24, b // 24]
            for i, value in enumerate((1, r, g, b)):
                entry[i] += a * value
    pool = [(n, tuple(round(v / n) for v in (r, g, b)))
            for n, r, g, b in bins.values()]
    chosen = []
    while pool and len(chosen) < 10:
        def score(item):
            n, rgb = item
            distance = min((sum((a-b)**2 for a,b in zip(rgb, old))
                            for old in chosen), default=10000)
            accent = len(chosen) >= 7
            return n ** (0.35 if accent else 0.85) * min(distance, 12000) * (
                1 + (max(rgb)-min(rgb))/80 if accent else 1)
        item = max(pool, key=score)
        chosen.append(item[1])
        pool = [pair for pair in pool if sum((a-b)**2 for a,b in
                zip(pair[1], item[1])) > 26**2]
    return chosen


BRUSHES["Sky"] = [("Cotton", "PK_Cotton.kpp"), ("Thunderhead", "PK_Thunderhead.kpp"),
                  ("Cloudbank", "PK_Cloudbank.kpp"), ("Sunlit edge", "PK_Sun_edge.kpp"),
                  ("Cirrus", "PK_Cirrus.kpp"), ("Haze", "PK_Haze.kpp")]
BRUSHES["Glow"] = [("Soft bloom", "PK_Bloom.kpp"), ("Neon core", "PK_Neon.kpp"),
                   ("Star glint", "PK_Star.kpp")]
BRUSHES["Clouds"] = [('Binah Fluff', '01 Fluff - Binah Fluff.kpp'),
 ('Cherub Cloud', '01 Fluff - Cherub Cloud.kpp'),
 ('Chesed Fluff', '01 Fluff - Chesed Fluff.kpp'),
 ('Gabriel Fluff', '01 Fluff - Gabriel Fluff .kpp'),
 ('Libra Fluff', '01 Fluff - Libra Fluff.kpp'),
 ('Remph Fluff', '01 Fluff - Remph Fluff.kpp'),
 ('Sahaqiel Fluff', '01 Fluff - Sahaqiel Fluff.kpp'),
 ('Zachriel Fluff', '01 Fluff - Zachriel Fluff.kpp'),
 ('Gabriel Crumble', '02 Crumble - Gabriel Crumble.kpp'),
 ('Sagittarius Crumble', '02 Crumble - Sagittarius Crumble.kpp'),
 ('Virgo Crumbles', '02 Crumbles - Virgo Crumbles.kpp'),
 ('Ananiel Mist', '03 Mist - Ananiel Mist.kpp'),
 ('Body Mist', '03 Mist - Body Mist .kpp'),
 ('Breath Mist', '03 Mist - Breath Mist.kpp'),
 ('Chazaqiel Mist', '03 Mist - Chazaqiel Mist .kpp'),
 ('Gadreel Mist', '03 Mist - Gadreel Mist.kpp'),
 ('Hasmed Mist', '03 Mist - Hasmed Mist.kpp'),
 ('Mind Mist', '03 Mist - Mind Mist.kpp'),
 ('Sagittarius Mist', '03 Mist - Sagittarius Mist .kpp'),
 ('Soul Mist', '03 Mist - Soul Mist.kpp'),
 ('Aquarius Flat', '04 Streaks - Aquarius Flat.kpp'),
 ('Aquarius Streaks', '04 Streaks - Aquarius Streaks.kpp'),
 ('Phanuel Streaks', '04 Streaks - Phanuel Streaks.kpp'),
 ('Cloud Blocker', '05 Painting - Cloud Blocker.kpp'),
 ('Cloud Chunk 1', '05 Painting - Cloud Chunk 1.kpp'),
 ('Cloud Chunk 2', '05 Painting - Cloud Chunk 2.kpp'),
 ('Fade 1', '05 Painting - Fade 1.kpp'),
 ('Fade Rough', '05 Painting - Fade Rough.kpp'),
 ('Daat Edge', '06 Edge - Daat Edge.kpp'),
 ('Sandalphon Edge', '06 Edge - Sandalphon Edge.kpp')]
BRUSHES["Scenery"] = [('Mountains', 'z)_Stamp_Mountains_Distant.kpp'),
 ('Water', 'z)_Stamp_Water.kpp'),
 ('Snow', 'y)_Texture_Snow_Pile.kpp'),
 ('Stars', 'y)_Texture_Starfield.kpp'),
 ('Sparkles', 'z)_Stamp_Sparkles.kpp'),
 ('Bokeh', 'z)_Stamp_Bokeh.kpp')]

INK = "d)_ink-4_pen_rough.kpp"
BRUSHES["Draw"].append(("Ink-4 Pen Rough", "d)_Ink-4_Pen_Rough.kpp"))
for category, names in {
    "Trees": ("Fir", "Pine grove", "Oak", "Bare branches"),
    "Rocks": ("Crag", "Cliff", "Boulders", "Shingle"),
    "Mountains": ("Alpine", "Snowcap", "Far peaks", "Mesa"),
    "Water": ("Ripple", "Swell", "Foam", "Sun glitter"),
}.items():
    BRUSHES[category] = [(name, "PK_" + name.replace(" ", "_") + ".kpp") for name in names]


TOOLS = {
    "Draw": [
        ("Brush", "KritaShape/KisToolBrush"), ("Multi-brush", "KritaShape/KisToolMultiBrush"),
        ("Mirror left/right", "hmirror_action"), ("Mirror up/down", "vmirror_action"),
        ("Stabilizer", "set_stabilizer_brush_smoothing"), ("Simple smoothing", "set_simple_brush_smoothing"),
        ("Drawing guides", "KisAssistantTool"), ("Snap to guides", "toggle_assistant"),
        ("Liquify", "KisToolTransformLiquify"), ("Reference tool", "ToolReferenceImages")],
    "Color": [
        ("Enclose and fill", "KisToolEncloseAndFill"), ("Gradient", "KritaFill/KisToolGradient"),
        ("Lasso", "KisToolSelectOutline"), ("Magic wand", "KisToolSelectContiguous"),
        ("Select painted", "selectopaque"), ("Invert selection", "invert_selection"),
        ("Fill selection", "fill_selection_foreground_color"), ("Deselect", "deselect"),
        ("Copy to layer", "copy_selection_to_new_layer"), ("Colorize mask", "add_new_colorize_mask")],
    "Layers": [
        ("New paint layer", "add_new_paint_layer"), ("Alpha lock", "toggle_layer_alpha_lock"),
        ("Clipping group", "create_quick_clipping_group"), ("Inherit alpha", "toggle_layer_inherit_alpha"),
        ("Isolate layer", "isolate_active_layer"), ("Layer as reference", "create_reference_image_from_active_layer"),
        ("Canvas as reference", "create_reference_image_from_visible_canvas"), ("Show references", "view_toggle_reference_images"),
        ("Flip view", "mirror_canvas"), ("Fit canvas", "zoom_to_fit")]
}


class Painter(QDialog):
    def __init__(self, window):
        super().__init__(window.qwindow(), Qt.Tool)
        self.setWindowTitle("Painterly brushes and palette")
        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        self.sections = QComboBox()
        self.sections.setMinimumHeight(34)
        layout.addWidget(self.sections)
        self.tabs.tabBar().hide()
        layout.addWidget(self.tabs)
        self.saved = QScrollArea()
        self.saved.setWidgetResizable(True)
        self.saved.setMinimumHeight(230)
        self.active_label = QLabel()
        layout.addWidget(self.active_label)
        controls = QHBoxLayout()
        layout.addLayout(controls)
        self.star = QPushButton("☆ Favorite")
        self.default = QPushButton("Set default")
        for button in (self.star, self.default):
            button.setMinimumHeight(34)
            controls.addWidget(button)
        self.star.clicked.connect(self.toggle_favorite)
        self.default.clicked.connect(self.set_default)
        self.presets = {}
        self.default_timer = QTimer(self)
        self.default_timer.setInterval(350)
        self.default_timer.timeout.connect(self.startup_brush)
        self.default_timer.start()
        self.buttons = QButtonGroup(self)
        self.choices = {}
        for category, entries in BRUSHES.items():
            page = QWidget()
            grid = QGridLayout(page)
            grid.setAlignment(Qt.AlignTop)
            for index, (label, filename) in enumerate(entries):
                button = QPushButton(label)
                button.setCheckable(True)
                button.setMinimumHeight(42)
                button.setIconSize(QSize(34, 34))
                button.setStyleSheet("QPushButton {text-align:left; padding:4px;}"
                                     "QPushButton:checked {border:2px solid palette(highlight);}")
                self.buttons.addButton(button)
                self.choices[filename.lower()] = button
                button.clicked.connect(lambda _, f=filename: self.brush(f))
                grid.addWidget(button, index // 2, index % 2)
            if category == "Glow":
                layer = QPushButton("New additive glow layer")
                layer.setMinimumHeight(36)
                layer.clicked.connect(lambda: self.glow_layer(False))
                grid.addWidget(layer, 2, 0, 1, 2)
                self.radius = QSpinBox()
                self.radius.setRange(1, 120)
                self.radius.setValue(18)
                self.radius.setSuffix(" px")
                grid.addWidget(QLabel("Bloom radius"), 3, 0)
                grid.addWidget(self.radius, 3, 1)
                bloom = QPushButton("Bloom from current paint layer")
                bloom.setMinimumHeight(36)
                bloom.clicked.connect(lambda: self.glow_layer(True))
                grid.addWidget(bloom, 4, 0, 1, 2)
            if category == "Sky":
                tip = QLabel("Tap for a cloud, drag for a bank. Layer a pale sunlit edge over a darker base. More tips in Clouds.")
                tip.setWordWrap(True)
                grid.addWidget(tip, 3, 0, 1, 2)
            if category in ("Clouds", "Draw"):
                scroll = QScrollArea()
                scroll.setWidgetResizable(True)
                scroll.setWidget(page)
                scroll.setMinimumHeight(240)
                page = scroll
            self.tabs.addTab(page, category)
        self.tools = QWidget()
        tool_layout = QVBoxLayout(self.tools)
        self.category = QComboBox()
        self.category.addItems(TOOLS.keys())
        tool_layout.addWidget(self.category)
        grid = QGridLayout()
        tool_layout.addLayout(grid)
        self.tool_buttons = []
        for i in range(10):
            button = QPushButton()
            button.setMinimumHeight(34)
            button.setFocusPolicy(Qt.NoFocus)
            button.clicked.connect(lambda _, index=i: self.run_tool(index))
            grid.addWidget(button, i // 2, i % 2)
            self.tool_buttons.append(button)
        self.category.currentIndexChanged.connect(self.update_tools)
        self.tabs.insertTab(0, self.tools, "Tools")
        self.tabs.setCurrentIndex(1)
        self.history = []
        self.rows = []
        for title in ("Shades · tints · complement · split complements", "Recent colors"):
            layout.addWidget(QLabel(title))
            strip = QGridLayout()
            layout.addLayout(strip)
            buttons = []
            for i in range(8):
                swatch = QPushButton()
                swatch.setMinimumSize(26, 24)
                swatch.setFocusPolicy(Qt.NoFocus)
                swatch.clicked.connect(lambda _, b=swatch: self.pick(QColor(b.toolTip())))
                strip.addWidget(swatch, 0, i)
                buttons.append(swatch)
            self.rows.append(buttons)
        self.timer = QTimer(self)
        self.timer.setInterval(300)
        self.timer.timeout.connect(self.sync_panel)
        load = QPushButton("Pick colors from image…")
        layout.addWidget(load)
        load.clicked.connect(self.load)
        self.grid = QGridLayout()
        layout.addLayout(self.grid)
        self.save = QPushButton("Save palette…")
        layout.addWidget(self.save)
        self.save.setEnabled(False)
        self.save.clicked.connect(self.export)

    def setup_sections(self):
        self.tabs.addTab(self.saved, "★ Favorites")
        self.sections.addItems([self.tabs.tabText(i) for i in range(self.tabs.count())])
        self.sections.currentIndexChanged.connect(self.tabs.setCurrentIndex)
        self.tabs.currentChanged.connect(self.sections.setCurrentIndex)
        self.tabs.setCurrentWidget(self.saved)

    def startup_brush(self):
        view = self.active_view()
        if not view:
            return
        self.default_timer.stop()
        key = Krita.instance().readSetting("ProKrita", "startupBrush", INK)
        for preset in Krita.instance().resources("preset").values():
            if basename(preset.filename()).lower() == key:
                view.setCurrentBrushPreset(preset)
                return

    def current_key(self):
        view = self.active_view()
        preset = view.currentBrushPreset() if view else None
        return basename(preset.filename()).lower() if preset else ""

    def favorites(self):
        try:
            values = json.loads(Krita.instance().readSetting("ProKrita", "favoriteBrushes", json.dumps([INK])))
            if isinstance(values, list) and all(isinstance(v, str) for v in values):
                return values
        except ValueError:
            pass
        return [INK]

    def render_favorites(self):
        page = QWidget()
        grid = QVBoxLayout(page)
        grid.setAlignment(Qt.AlignTop)
        for key in self.favorites():
            preset = self.presets.get(key)
            if not preset:
                continue
            button = QPushButton(QIcon(QPixmap.fromImage(preset.image())), preset.name())
            button.setMinimumHeight(44)
            button.setIconSize(QSize(36,36))
            button.setStyleSheet("text-align:left;padding-left:8px;")
            button.clicked.connect(lambda _, k=key: self.brush(k))
            grid.addWidget(button)
        if not grid.count():
            grid.addWidget(QLabel("Choose a brush and tap ☆ Favorite."))
        self.saved.setWidget(page)
        self.sync_favorite()

    def sync_favorite(self):
        key = self.current_key()
        current = self.presets.get(key)
        self.active_label.setText(current.name() if current else "Choose a brush on a canvas")
        self.star.setEnabled(bool(current))
        self.star.setText("★ Favorited" if key in self.favorites() else "☆ Favorite")
        default = Krita.instance().readSetting("ProKrita", "startupBrush", INK) == key
        self.default.setText("✓ Default" if default else "Set default")
        self.default.setEnabled(bool(current) and not default)

    def toggle_favorite(self):
        key = self.current_key()
        if not key:
            return
        saved = self.favorites()
        if key in saved:
            saved.remove(key)
        else:
            saved.append(key)
        Krita.instance().writeSetting("ProKrita", "favoriteBrushes", json.dumps(saved))
        self.render_favorites()

    def set_default(self):
        key = self.current_key()
        if key:
            Krita.instance().writeSetting("ProKrita", "startupBrush", key)
            self.sync_favorite()

    def showEvent(self, event):
        super().showEvent(event)
        self.sync_panel()
        self.timer.start()

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def update_tools(self):
        view = self.active_view()
        doc = view.document() if view else None
        for button, (label, key) in zip(self.tool_buttons, TOOLS[self.category.currentText()]):
            action = Krita.instance().action(key)
            button.setText(label)
            available = bool(doc and action and action.isEnabled())
            if key == "fill_selection_foreground_color":
                available = available and bool(doc.selection())
            button.setEnabled(available)
            button.setCheckable(bool(action and action.isCheckable()))
            button.setChecked(bool(action and action.isChecked()))
            if key == "toggle_layer_alpha_lock":
                node = doc.activeNode() if doc else None
                paint = bool(node and node.type() == "paintlayer")
                button.setEnabled(paint and not node.locked())
                button.setCheckable(True)
                button.setChecked(paint and node.alphaLocked())
            if action:
                button.setIcon(action.icon())
                button.setToolTip(action.toolTip() or label)

    def run_tool(self, index):
        self.update_tools()
        if self.tool_buttons[index].isEnabled():
            key = TOOLS[self.category.currentText()][index][1]
            if key == "toggle_layer_alpha_lock":
                node = self.active_view().document().activeNode()
                node.setAlphaLocked(not node.alphaLocked())
            else:
                Krita.instance().action(key).trigger()
            self.update_tools()

    def sync_panel(self):
        self.sync_favorite()
        if self.tabs.currentWidget() == self.tools:
            self.update_tools()
        view = self.active_view()
        colors = []
        foreground = view.foregroundColor() if view else None
        canvas = view.canvas() if foreground else None
        if canvas:
            color = foreground.colorForCanvas(canvas)
            name = color.name()
            if self.history[:1] != [name]:
                self.history = [name] + [c for c in self.history if c != name][:7]
            h, s, v, _ = color.getHsv()
            colors = [color.darker(200), color.darker(135), color,
                      color.lighter(130), color.lighter(170)]
            colors.extend(QColor.fromHsv((h + offset) % 360, s, v)
                          for offset in (180, 150, 210))
        for buttons, row in zip(self.rows, (colors, [QColor(c) for c in self.history])):
            for i, button in enumerate(buttons):
                button.setEnabled(bool(view and i < len(row)))
                name = row[i].name() if i < len(row) else ""
                if button.toolTip() != name:
                    button.setToolTip(name)
                    button.setStyleSheet("background-color:" + name if name else "")

    def active_view(self):
        for window in Krita.instance().windows():
            if window.qwindow() == self.parentWidget():
                view = window.activeView()
                return view if view and view.document() and view.canvas() else None
        return None

    def refresh_brushes(self):
        self.presets = {basename(p.filename()).lower(): p
                        for p in Krita.instance().resources("preset").values()}
        self.render_favorites()
        for key, button in self.choices.items():
            preset = self.presets.get(key)
            button.setEnabled(preset is not None)
            if preset is not None:
                button.setIcon(QIcon(QPixmap.fromImage(preset.image())))
                button.setToolTip(preset.name())
            else:
                button.setToolTip("Enable the Angel Clouds or Krita 4 Default Resources bundle.")

    def brush(self, filename):
        view = self.active_view()
        if not view:
            return QMessageBox.information(self, "Brush", "Open a canvas first.")
        preset = self.presets.get(filename.lower())
        if preset is None:
            return
        Krita.instance().action("KritaShape/KisToolBrush").trigger()
        view.setCurrentBrushPreset(preset)
        self.sync_favorite()
        if view.eraserMode():
            view.setEraserMode(False)

    def glow_layer(self, bloom):
        view = self.active_view()
        if not view:
            return QMessageBox.information(self, "Glow", "Open a canvas first.")
        doc = view.document()
        source = doc.activeNode()
        if not source or not source.parentNode():
            return
        if bloom and (source.type() != "paintlayer" or source.bounds().isEmpty()):
            return QMessageBox.information(self, "Glow", "Choose a paint layer with visible marks.")
        if bloom:
            blur = Krita.instance().filter("gaussian blur")
            if not blur:
                return QMessageBox.warning(self, "Glow", "Gaussian blur is unavailable.")
            node = source.duplicate()
            node.setName("Bloom • " + source.name())
            node.setLocked(False)
            node.setAlphaLocked(False)
            node.setInheritAlpha(False)
            node.setVisible(True)
            node.setOpacity(155)
        else:
            node = doc.createNode("Glow", "paintlayer")
        node.setBlendingMode("addition")
        if not source.parentNode().addChildNode(node, source):
            return QMessageBox.warning(self, "Glow", "Could not insert a glow layer here.")
        doc.waitForDone()
        if bloom:
            radius = self.radius.value()
            config = blur.configuration()
            config.setProperty("horizRadius", float(radius))
            config.setProperty("vertRadius", float(radius))
            blur.setConfiguration(config)
            bounds = source.bounds().adjusted(-3*radius, -3*radius, 3*radius, 3*radius)
            area = bounds.intersected(doc.bounds())
            if area.isEmpty() or blur.apply(node, area.x(), area.y(), area.width(), area.height()) is False:
                node.remove()
                doc.refreshProjection()
                return QMessageBox.warning(self, "Glow", "Could not blur the selected layer.")
        doc.setActiveNode(node)
        doc.refreshProjection()

    def load(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose a reference image", "",
                                              "Images (*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff)")
        if not path:
            return
        reader = QImageReader(path)
        size = reader.size()
        if size.isValid():
            reader.setScaledSize(size.scaled(QSize(160, 160), Qt.KeepAspectRatio))
        image = reader.read()
        if image.isNull():
            return QMessageBox.warning(self, "Image", reader.errorString())
        colors = extract(image.scaled(160, 160, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        if not colors:
            return QMessageBox.information(self, "Palette", "The image has no visible colors.")
        self.colors = colors
        while self.grid.count():
            self.grid.takeAt(0).widget().deleteLater()
        for i, rgb in enumerate(colors):
            color = QColor(*rgb)
            button = QPushButton()
            button.setStyleSheet("background-color: " + color.name())
            button.setMinimumSize(38, 30)
            button.setToolTip(color.name())
            button.clicked.connect(lambda _, c=color: self.pick(c))
            self.grid.addWidget(button, i//5, i%5)
        self.save.setEnabled(True)

    def pick(self, color):
        view = self.active_view()
        if view:
            view.setForeGroundColor(ManagedColor.fromQColor(color, view.canvas()))

    def export(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save palette", "Reference.gpl", "GIMP palette (*.gpl)")
        if path:
            try:
                with open(path, "w", encoding="utf-8") as out:
                    out.write("GIMP Palette\nName: Reference\nColumns: 5\n#\n")
                    for rgb in self.colors:
                        out.write("%3d %3d %3d" % rgb + "   " + QColor(*rgb).name() + "\n")
            except OSError as error:
                QMessageBox.warning(self, "Save palette", str(error))


def register(window):
    action = window.createAction("prokrita_painter", "Painterly Brushes and Palette…", "tools/scripts/ProKrita")
    from .studio_extra import add_colors, register_recorder
    panel = Painter(window)
    add_colors(panel)
    panel.setup_sections()
    panel.setObjectName("prokrita_painter_panel")
    recorder = register_recorder(window, panel)
    def show():
        recorder.hide()
        panel.refresh_brushes()
        panel.show()
        panel.raise_()
    def brushes():
        if panel.isVisible():
            panel.hide()
        else:
            show()
    action.triggered.connect(brushes)
    tools = window.createAction("prokrita_studio", "Studio Tools", "tools/scripts/ProKrita")
    def studio():
        panel.tabs.setCurrentWidget(panel.tools)
        show()
    tools.triggered.connect(studio)
    def open_category(name):
        for i in range(panel.tabs.count()):
            if panel.tabs.tabText(i) == name:
                panel.tabs.setCurrentIndex(i)
                show()
                return
    for name, label in (("Sky", "Cloud Stamps"), ("Glow", "Glow Tools")):
        entry = window.createAction("prokrita_" + name.lower(), label, "tools/scripts/ProKrita")
        entry.triggered.connect(lambda checked=False, category=name: open_category(category))
