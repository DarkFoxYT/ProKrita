from .capture import AreaPicker, Video, file_key, read_profile, save_profile
from PyQt5.QtWidgets import QCheckBox, QApplication
import os
import hashlib
from datetime import datetime
from pathlib import Path

from krita import Krita
from PyQt5.QtCore import Qt, QTimer, QSize, QStandardPaths
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
                             QComboBox, QListWidget, QListWidgetItem, QMessageBox,
                             QSpinBox, QFileDialog, QWidget)

PALETTES = {
    "Apricot dusk": "241d38 523557 985467 d97967 f6a872 ffdaa1 82939c 395470",
    "Forest rain": "101f29 183d41 31605b 61836a a5b982 e2d6a5 d08b56 863f3f",
    "Moonlit snow": "16162f 292958 464984 687fc0 9cc8e7 e0f9ff f0bdd9 ab699b",
    "Desert studio": "392725 734138 ac5940 dc8950 eabe80 f9e8c6 86aaa0 335665",
    "Neon alley": "110f28 392061 7440a2 dd448d ff8676 ffe789 32e1cf 236e98",
    "Porcelain rose": "332238 72435d bc7181 e6a99f fce0c7 fff7e7 a5b9b1 526f76",
    "Sea glass": "112a46 185776 198c98 70c9b8 bce7cf f9efcb f2a18c b04b5c",
    "Autumn fur": "231c22 503135 874935 b96c42 e4a76b f6d9ac 908295 514861",
    "Gold": "291826 60311d a05c21 f1b339 fff3ac 8c4618 e99227 fffbdd",
    "Steel": "141c30 354363 7689a1 c7deed f7ffff 384357 8395a5 e2faff",
    "Copper": "341625 712e29 b15132 f79a5e ffdfb2 893621 d96a43 fff1d9",
    "Chrome": "111425 465578 94bad5 f5ffff 241f2b 735945 c6ab88 fefaf2",
}


def color_strip(layout, pick):
    row = QHBoxLayout()
    layout.addLayout(row)
    buttons = []
    for _ in range(8):
        button = QPushButton()
        button.setMinimumSize(32, 38)
        button.setFocusPolicy(Qt.NoFocus)
        button.clicked.connect(lambda _, b=button: pick(QColor(b.toolTip())))
        row.addWidget(button)
        buttons.append(button)
    return buttons


def paint_strip(buttons, colors):
    for button, color in zip(buttons, colors):
        button.setToolTip(color.name())
        button.setStyleSheet("background-color:" + color.name() + ";border-radius:4px;")


def add_colors(panel):
    page = QWidget()
    layout = QVBoxLayout(page)
    presets = QComboBox()
    presets.addItems(list(PALETTES))
    layout.addWidget(presets)
    palette = color_strip(layout, panel.pick)
    tip = QLabel()
    tip.setWordWrap(True)
    layout.addWidget(tip)

    def update():
        paint_strip(palette, [QColor("#" + c) for c in PALETTES[presets.currentText()].split()])
        tip.setText("Paint these bands in order across the form. Keep the brightest glint narrow beside a dark reflection."
                    if presets.currentIndex() >= 8 else "Tap a color to paint. Choose Gold, Steel, Copper or Chrome for reflection bands.")
    presets.currentIndexChanged.connect(update)
    update()
    light = QComboBox()
    light.addItems(["Warm light · cool shadows", "Cool light · warm shadows", "Violet shadow · pink rim"])
    layout.addWidget(light)
    ramp = color_strip(layout, panel.pick)
    layout.addWidget(QLabel("Deep shadow    •    Base (4)    •    Light    •    Rim"))
    sample = QPushButton("Build from current foreground")
    layout.addWidget(sample)
    base = QColor("#c07855")

    def rebuild():
        dark, bright = [("#241d50","#fff1ac"),("#4f1623","#beefff"),("#36165a","#ff9ed6")][light.currentIndex()]
        def mix(target, amount):
            end = QColor(target)
            return QColor(*(round(a+(b-a)*amount) for a,b in zip(base.getRgb()[:3],end.getRgb()[:3])))
        paint_strip(ramp, [mix(dark,.8).darker(155), mix(dark,.56).darker(120), mix(dark,.28),
                           base, mix(bright,.25), mix(bright,.55), mix(bright,.85), mix(bright,.95).lighter(117)])
    def capture():
        nonlocal base
        view = panel.active_view()
        foreground = view.foregroundColor() if view else None
        if foreground and view.canvas():
            base = foreground.colorForCanvas(view.canvas())
            rebuild()
    sample.clicked.connect(capture)
    light.currentIndexChanged.connect(rebuild)
    rebuild()
    layout.addStretch()
    panel.tabs.addTab(page, "Light")


def identity(node):
    return node.uniqueId().toString()


def layers(parent, depth=0):
    for node in reversed(parent.childNodes()):
        yield node, depth
        yield from layers(node, depth+1)


def filter_copy(source, copy, allowed):
    originals, copies = source.childNodes(), copy.childNodes()
    if len(originals) != len(copies):
        raise RuntimeError("Layer structure changed. Refresh the recording list.")
    for node, other in zip(originals, copies):
        if node.type() != other.type() or node.name() != other.name():
            raise RuntimeError("Layer order changed. Refresh the recording list.")
        if node.type() in ("referencelayer", "referenceimages", "referenceimageslayer"):
            other.setVisible(False)
        elif node.type().endswith("mask"):
            continue
        elif identity(node) not in allowed or not node.visible():
            other.setVisible(False)
        elif node.type() == "grouplayer":
            filter_copy(node, other, allowed)


def frame(doc, allowed):
    # Avoid duplicating an entire document when its projection is already safe.
    source = doc
    for node, depth in layers(doc.rootNode()):
        if not node.visible() or node.type().endswith("mask"):
            continue
        if identity(node) not in allowed or "reference" in node.type().lower():
            source = doc.clone()
            if not source:
                raise RuntimeError("Could not copy this canvas.")
            source.setBatchmode(True)
            filter_copy(doc.rootNode(), source.rootNode(), allowed)
            source.refreshProjection()
            source.waitForDone()
            break
    size = QSize(doc.width(), doc.height())
    if max(size.width(), size.height()) > 1280:
        size.scale(1280, 1280, Qt.KeepAspectRatio)
    return source.thumbnail(size.width(), size.height()).copy()


class Recorder(QDialog):
    def __init__(self, panel):
        super().__init__(panel.parentWidget(), Qt.Tool)
        self.panel = panel
        self.setWindowTitle("ProKrita • Layers and timelapse")
        self.pin_id = self.pin_doc = self.doc = None
        self.key = ""
        self.region = [.15, .12, .65, .75]
        self.video = None
        self.manual = False
        self.loading = False
        self.blocked = None
        self.folder = None
        self.count = 0
        self.last = None
        self.busy = False
        self.poll = QTimer(self)
        self.poll.timeout.connect(self.check_export)
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        layout = QVBoxLayout(self)
        self.toggle = QPushButton("Pin a layer first")
        self.toggle.setMinimumHeight(44)
        self.toggle.clicked.connect(self.flip)
        layout.addWidget(self.toggle)
        self.small = QPushButton("Compact mode")
        self.small.clicked.connect(self.compact)
        layout.addWidget(self.small)
        self.body = QWidget()
        layout.addWidget(self.body)
        box = QVBoxLayout(self.body)
        def button(label, slot):
            b = QPushButton(label)
            b.setMinimumHeight(32)
            b.clicked.connect(slot)
            box.addWidget(b)
            return b
        self.pin = button("Pin current layer", self.bind)
        self.mode = QComboBox()
        self.mode.addItems(["Artwork timelapse • filtered layers", "Krita window • live video", "Custom area • live video"])
        box.addWidget(self.mode)
        self.note = QLabel()
        self.note.setWordWrap(True)
        box.addWidget(self.note)
        self.area_button = button("Move or resize recording area…", self.choose_area)
        self.fps = QComboBox()
        self.fps.addItems(["10 fps", "15 fps", "24 fps", "30 fps"])
        self.fps.setCurrentIndex(1)
        box.addWidget(self.fps)
        self.list = QListWidget()
        self.list.setMinimumHeight(150)
        box.addWidget(self.list)
        self.refresh = button("Refresh layers", self.populate)
        self.interval = QSpinBox()
        self.interval.setRange(2, 120)
        self.interval.setValue(8)
        self.interval.setSuffix(" seconds between samples")
        box.addWidget(self.interval)
        self.auto = QCheckBox("Auto-record when this drawing reopens")
        self.auto.setChecked(True)
        self.auto.setToolTip("Press Record once to set up this file. Uncheck to disable automatic recording.")
        box.addWidget(self.auto)
        self.record = button("Record…", self.start)
        self.pause = button("Pause", self.pause_resume)
        self.stop = button("Stop and export MP4", lambda: self.finish(True))
        self.status = QLabel("Recording off")
        layout.addWidget(self.status)
        self.badge = QPushButton("● REC", self.parentWidget())
        self.badge.setStyleSheet("background:#a12636;color:white;padding:5px;font-weight:bold")
        self.badge.clicked.connect(self.reveal)
        self.parentWidget().statusBar().addPermanentWidget(self.badge)
        self.badge.hide()
        self.mode.currentIndexChanged.connect(self.sync)
        self.auto.toggled.connect(self.change_auto)
        self.list.itemChanged.connect(self.save_layers)
        self.monitor = QTimer(self)
        self.monitor.timeout.connect(self.watch)
        self.monitor.start(600)
        QApplication.instance().aboutToQuit.connect(self.shutdown)
        self.sync()

    def reveal(self):
        self.show()
        self.raise_()

    def choose_area(self):
        self.hide()
        picker = AreaPicker(self.parentWidget(), self.region)
        if picker.exec_():
            self.region = picker.region()
            if self.folder and self.key:
                profile = read_profile(self.key)
                if profile:
                    profile["region"] = self.region
                    self.store(profile)
        picker.deleteLater()
        self.reveal()

    def save_layers(self, *args):
        if not self.loading and self.key and not self.timer.isActive():
            profile = read_profile(self.key)
            if profile:
                profile["allowed"] = sorted(self.checked())
                self.store(profile)

    def store(self, profile):
        try:
            save_profile(self.key, profile)
        except OSError as error:
            self.status.setText("Could not save preferences: " + str(error))

    def change_auto(self, enabled):
        if self.loading or not self.key:
            return
        profile = read_profile(self.key)
        if profile:
            profile["auto"] = enabled
            self.store(profile)

    def watch(self):
        if self.busy or self.loading:
            return
        doc = self.current()
        key = file_key(doc)
        if self.folder and (doc != self.doc or key != self.key):
            self.finish(False)
        if self.folder or self.video:
            return
        if self.doc is not None and doc == self.doc and key == self.key and self.blocked == doc:
            return
        if not doc:
            if self.doc is None and not self.key and self.list.count() == 0:
                return
            self.blocked = self.doc = None
            self.key = ""
            self.list.clear()
            self.sync()
            return
        self.populate()
        self.blocked = doc
        profile = read_profile(key)
        if profile.get("auto") and profile.get("parent"):
            if not self.mode.currentIndex() and not self.checked():
                self.status.setText("No matching layers • review recording list")
                return
            self.begin(profile["parent"], False)

    def shutdown(self):
        self.monitor.stop()
        if self.folder:
            self.finish(False)
        if self.video:
            self.video.worker.join(timeout=3)


    def current(self):
        view = self.panel.active_view()
        return view.document() if view else None

    def pinned(self):
        doc = self.current()
        if doc and doc == self.pin_doc:
            return next((n for n,d in layers(doc.rootNode()) if identity(n)==self.pin_id), None)

    def bind(self):
        doc = self.current()
        if doc and doc.activeNode():
            self.pin_doc, self.pin_id = doc, identity(doc.activeNode())
            self.sync()

    def flip(self):
        node = self.pinned()
        if node:
            node.setVisible(not node.visible())
            self.current().refreshProjection()
        self.sync()

    def compact(self):
        small = self.body.isVisible()
        self.body.setVisible(not small)
        self.small.setText("Expand" if small else "Compact mode")
        QTimer.singleShot(0, self.adjustSize)

    def sync(self):
        node = self.pinned()
        self.toggle.setEnabled(bool(node))
        self.toggle.setText((("Hide " if node.visible() else "Show ") + node.name()) if node else "Pin a layer first")
        active = self.folder is not None
        self.stop.setEnabled(active)
        self.pause.setEnabled(active)
        live = self.mode.currentIndex() != 0
        self.mode.setEnabled(not active)
        self.auto.setEnabled(bool(self.key))
        self.fps.setVisible(live)
        self.fps.setEnabled(not active)
        self.area_button.setVisible(self.mode.currentIndex()==2)
        self.area_button.setEnabled(not self.timer.isActive())
        self.list.setVisible(not live)
        self.refresh.setVisible(not live)
        self.interval.setVisible(not live)
        self.note.setText("Live video includes all visible layers, references and interface inside the area. No audio."
                          if live else "Only checked, visible layers. Groups control their children. References stay out.")
        self.record.setEnabled(not active and self.video is None)
        self.badge.setVisible(active)
        self.badge.setText("● REC  •  Controls" if self.timer.isActive() else "Paused  •  Controls")
        self.refresh.setEnabled(not self.timer.isActive())
        self.interval.setEnabled(not self.timer.isActive())
        self.list.setEnabled(not self.timer.isActive())

    def checked(self):
        return {self.list.item(i).data(Qt.UserRole) for i in range(self.list.count())
                if self.list.item(i).checkState()==Qt.Checked}

    def populate(self):
        doc = self.current()
        if self.folder and doc != self.doc:
            return
        self.loading = True
        key = file_key(doc)
        preserve = bool(doc and doc == self.doc and key == self.key)
        previous = self.checked()
        if not preserve:
            self.key = key
            profile = read_profile(key)
            self.mode.setCurrentIndex(profile.get("mode", 0))
            self.interval.setValue(profile.get("seconds", 8))
            self.fps.setCurrentIndex(profile.get("fps", 1))
            self.auto.setChecked(bool(key and profile.get("auto", True)))
            self.region = profile.get("region", [.15,.12,.65,.75])
            if "allowed" in profile:
                previous = set(profile["allowed"])
                preserve = True
        self.doc = doc
        self.list.clear()
        if doc:
            for node,depth in layers(doc.rootNode()):
                if node.type().endswith("mask") or "reference" in node.type().lower():
                    continue
                item = QListWidgetItem("    "*depth + node.name(), self.list)
                key = identity(node)
                item.setData(Qt.UserRole,key)
                item.setCheckState(Qt.Checked if not preserve or key in previous else Qt.Unchecked)
        self.loading = False
        self.sync()

    def start(self):
        if self.folder:
            return
        if not self.doc or self.current()!=self.doc or (not self.mode.currentIndex() and not self.checked()):
            self.populate()
            return QMessageBox.information(self,"Recording","Check the layers for this canvas first.")
        parent = QFileDialog.getExistingDirectory(self,"Save timelapse in",QStandardPaths.writableLocation(QStandardPaths.MoviesLocation))
        if not parent:
            return
        if self.current() != self.doc or file_key(self.doc) != self.key:
            return
        self.begin(parent, True)

    def begin(self, parent, manual):
        self.manual = manual
        self.blocked = self.doc
        stamp = datetime.now().strftime("ProKrita-%Y%m%d-%H%M%S-%f")
        if self.key:
            suffix = hashlib.sha256(self.key.encode()).hexdigest()[:10]
            stamp = "ProKrita-" + Path(self.key).stem[:56] + "-" + suffix
        folder = Path(parent)/stamp
        try:
            folder.mkdir(exist_ok=True)
        except OSError as error:
            self.status.setText(str(error))
            return
        mode = self.mode.currentIndex()
        fps = int(self.fps.currentText().split()[0]) if mode else 12
        self.policy_changed = False
        self.policy = sorted(self.checked()) if not mode else (list(self.region) if mode==2 else [])
        try:
            self.video = Video(folder, fps, artwork=not mode)
        except (OSError, StopIteration):
            self.status.setText("Video encoder unavailable")
            return
        self.folder = folder
        if manual and self.key:
            self.store(dict(auto=self.auto.isChecked(), parent=str(parent), mode=self.mode.currentIndex(),
                            seconds=self.interval.value(), fps=self.fps.currentIndex(), region=self.region,
                            allowed=sorted(self.checked())))
        self.count = 0
        self.last = None
        self.pause_resume()

    def pause_resume(self):
        if not self.folder:
            return
        if self.timer.isActive():
            self.timer.stop()
            if self.video:
                self.video.cut = True
            self.pause.setText("Resume")
            self.status.setText(f"Paused • {self.count} frames")
        elif self.current()==self.doc and (self.mode.currentIndex() or self.checked()):
            self.allowed = self.checked()
            if self.video.artwork and sorted(self.allowed) != self.policy:
                self.policy_changed = True
            if self.mode.currentIndex()==2 and self.region != self.policy:
                self.policy_changed = True
            self.timer.start(round(1000/self.video.fps) if not self.video.artwork else self.interval.value()*1000)
            self.pause.setText("Pause")
            self.tick()
        else:
            return QMessageBox.information(self,"Recording","Return to the recorded canvas and check at least one layer.")
        self.sync()

    def tick(self):
        if self.busy or not self.timer.isActive():
            return
        if self.current()!=self.doc or (self.video.artwork and file_key(self.doc)!=self.key):
            self.finish(False)
            return
        self.busy = True
        try:
            if not self.video.artwork:
                region = self.region if self.mode.currentIndex()==2 else None
                if self.video.capture(self.parentWidget(),region):
                    self.count += 1
                self.status.setText(f"● Live video • {self.count} frames")
                return
            if self.video.error:
                raise RuntimeError(self.video.error)
            if self.video.queue.full():
                return
            image = frame(self.doc,self.allowed)
            if image.isNull():
                raise RuntimeError("Empty frame")
            if image != self.last and self.video.submit(image):
                self.last = image
                self.count += 1
            self.status.setText(f"● Recording • {self.count} frames")
        except Exception as error:
            self.pause_resume()
            QMessageBox.warning(self,"Recording paused",str(error))
        finally:
            self.busy = False

    def finish(self, explicit=True):
        if self.busy or not self.folder:
            return
        if explicit and self.timer.isActive() and self.current()==self.doc and file_key(self.doc)==self.key:
            self.tick()
        self.manual = explicit
        self.timer.stop()
        folder, self.folder = self.folder, None
        self.last = None
        self.pause.setText("Pause")
        self.sync()
        self.status.setText("Recording off")
        mode = self.mode.currentIndex()
        final_policy = sorted(self.allowed) if not mode else (list(self.region) if mode==2 else [])
        if self.key and self.policy == final_policy and not self.policy_changed:
            label = ("Timelapse", "Window", "Area")[mode]
            digest = hashlib.sha256(repr(self.policy).encode()).hexdigest()[:10]
            self.video.group = label + "-" + digest
        self.video.done.set()
        self.status.setText("Finishing video…")
        self.poll.start(300)

    def check_export(self):
        if self.video.worker.is_alive():
            return
        output = self.video.output
        error = self.video.error
        self.video = None
        self.poll.stop()
        self.sync()
        if error or not output.exists():
            self.status.setText(error or "No frames recorded")
        else:
            self.status.setText("Saved • " + output.name)
            if self.manual:
                os.startfile(str(output.parent))

    def closeEvent(self,event):
        super().closeEvent(event)


def register_recorder(window, panel):
    recorder = Recorder(panel)
    recorder.setObjectName("prokrita_record_panel")
    def show():
        if recorder.isVisible():
            recorder.hide()
            return
        panel.hide()
        if not recorder.folder:
            recorder.populate()
        recorder.sync()
        recorder.show()
        recorder.raise_()
    action = window.createAction("prokrita_recorder","Layers and Timelapse…","tools/scripts/ProKrita")
    action.triggered.connect(show)
    shortcut = window.createAction("prokrita_toggle_pin","Toggle Pinned Layer","tools/scripts/ProKrita")
    shortcut.triggered.connect(recorder.flip)
    return recorder
