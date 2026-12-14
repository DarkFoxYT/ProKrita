"""Per-file recording preferences and Krita client-area video."""
import hashlib
import json
import os
import subprocess
import threading
import shutil
import uuid
import time
from pathlib import Path
from queue import Queue, Full, Empty

from PyQt5.QtCore import Qt, QRect, QSaveFile, QIODevice
from PyQt5.QtGui import QImage, QPainter, QColor, QPen
from PyQt5.QtWidgets import QDialog, QPushButton, QLabel


def file_key(doc):
    if not doc or not doc.fileName():
        return ""
    return os.path.normcase(os.path.realpath(doc.fileName()))


def profile_path(key):
    digest = hashlib.sha256(key.encode("utf8")).hexdigest()
    return Path(os.environ.get("LOCALAPPDATA", Path.home()/".local/share"))/"ProKrita"/"recordings"/(digest+".json")


def read_profile(key):
    if key:
        try:
            data = json.loads(profile_path(key).read_text(encoding="utf8"))
            if isinstance(data, dict) and data.get("file") == key:
                return data
        except (OSError, ValueError):
            pass
    return {}


def save_profile(key, data):
    if not key:
        return
    path = profile_path(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    out = QSaveFile(str(path))
    raw = json.dumps(dict(data, file=key)).encode("utf8")
    if not out.open(QIODevice.WriteOnly) or out.write(raw) != len(raw) or not out.commit():
        raise OSError(out.errorString())


def encoder():
    directory = Path(os.environ.get("LOCALAPPDATA", Path.home()/".local/share"))/"ProKrita/encoder/imageio_ffmpeg/binaries"
    return shutil.which("ffmpeg") or next(directory.glob("ffmpeg*.exe"))


def region_rect(region, size):
    x, y, w, h = region
    return QRect(round(x*size.width()), round(y*size.height()),
                 round(w*size.width()), round(h*size.height())).intersected(
                     QRect(0, 0, size.width(), size.height()))


class AreaPicker(QDialog):
    def __init__(self, window, region):
        super().__init__(window, Qt.Dialog | Qt.FramelessWindowHint)
        self.preview = window.grab()
        self.setGeometry(window.mapToGlobal(window.rect().topLeft()).x(),
                         window.mapToGlobal(window.rect().topLeft()).y(), window.width(), window.height())
        self.area = region_rect(region, self.size())
        self.drag = None
        hint = QLabel("Drag inside to move • Drag outside to redraw • Drag the corner to resize • Esc to cancel", self)
        hint.setStyleSheet("background:#20232b;color:white;padding:8px;")
        hint.adjustSize()
        hint.move(12, 12)
        accept = QPushButton("Use area", self)
        accept.setGeometry(self.width()-134, 12, 120, 40)
        accept.clicked.connect(self.accept)

    def paintEvent(self, event):
        p = QPainter(self)
        p.drawPixmap(self.rect(), self.preview)
        p.save()
        p.setClipRegion(self.visibleRegion().subtracted(self.visibleRegion().intersected(self.area)))
        p.fillRect(self.rect(), QColor(0, 0, 0, 155))
        p.restore()
        p.setPen(QPen(QColor("#5eeade"), 3))
        p.drawRect(self.area)
        p.fillRect(self.handle(), QColor("#5eeade"))

    def handle(self):
        return QRect(self.area.right()-17, self.area.bottom()-17, 22, 22)

    def mousePressEvent(self, event):
        self.origin = event.pos()
        self.start_rect = QRect(self.area)
        self.drag = "size" if self.handle().contains(self.origin) else (
            "move" if self.area.contains(self.origin) else "new")

    def mouseMoveEvent(self, event):
        if not self.drag:
            return
        if self.drag == "move":
            box = self.start_rect.translated(event.pos()-self.origin)
            box.moveLeft(max(0, min(box.x(), self.width()-box.width())))
            box.moveTop(max(0, min(box.y(), self.height()-box.height())))
        else:
            anchor = self.start_rect.topLeft() if self.drag == "size" else self.origin
            box = QRect(anchor, event.pos()).normalized().intersected(self.rect())
        if min(box.width(), box.height()) >= 48:
            self.area = box
            self.update()

    def mouseReleaseEvent(self, event):
        self.drag = None

    def region(self):
        r = self.area
        return [r.x()/self.width(), r.y()/self.height(), r.width()/self.width(), r.height()/self.height()]


class Video:
    # Feed only accepted frames to the encoder. It has no desktop capture input.
    def __init__(self, folder, fps, artwork=False, group=""):
        self.folder = folder
        self.fps = fps
        self.artwork = artwork
        self.group = group
        self.clip = folder / ("clip-" + uuid.uuid4().hex + ".mp4")
        self.output = self.clip
        self.frames = 0
        self.exe = encoder()
        self.size = None
        self.cut = True
        self.queue = Queue(3)
        self.done = threading.Event()
        self.error = None
        self.worker = threading.Thread(target=self.write, daemon=True)
        self.worker.start()

    def capture(self, window, region):
        if self.error:
            raise RuntimeError(self.error)
        if self.queue.full() or window.isMinimized() or not window.isVisible():
            return False
        if region:
            rect = region_rect(region, window.size())
            if rect.isEmpty():
                raise RuntimeError("Choose a larger recording area.")
            image = window.grab(rect).toImage()
        else:
            image = window.grab().toImage()
        if image.isNull():
            raise RuntimeError("Krita window capture is unavailable.")
        return self.submit(image)

    def submit(self, image):
        if self.error:
            raise RuntimeError(self.error)
        if self.queue.full():
            return False
        if self.size is None:
            self.size = image.size()
            if max(self.size.width(), self.size.height()) > 1920:
                self.size.scale(1920, 1920, Qt.KeepAspectRatio)
        if image.size() != self.size:
            image = image.scaled(self.size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        image = image.convertToFormat(QImage.Format_RGB32)
        try:
            self.queue.put_nowait((time.monotonic(), self.cut, image.constBits().asstring(image.byteCount())))
            self.cut = False
        except Full:
            return False
        return True

    def write(self):
        process = None
        try:
            while not self.done.is_set() or not self.queue.empty():
                try:
                    stamp, cut, data = self.queue.get(timeout=.1)
                except Empty:
                    continue
                if process is None:
                    args = [str(self.exe), "-nostdin", "-loglevel", "error", "-f", "rawvideo",
                            "-pix_fmt", "bgra", "-s", f"{self.size.width()}x{self.size.height()}",
                            "-framerate", str(self.fps), "-i", "pipe:0", "-an", "-vf",
                            "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:v", "libx264", "-preset", "veryfast",
                            "-threads", "3", "-crf", "22" if self.artwork else "24",
                            "-tune", "zerolatency", "-pix_fmt", "yuv420p",
                            "-movflags", "+empty_moov+default_base_moof+" + ("frag_every_frame" if self.artwork else "frag_keyframe"),
                            "-flush_packets", "1", "-g", str(self.fps*2), "-n", self.clip.name]
                    process = subprocess.Popen(args, cwd=str(self.folder), stdin=subprocess.PIPE,
                                               stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
                if self.frames % 120 == 0 and shutil.disk_usage(self.folder).free < 1024**3:
                    raise RuntimeError("Recording stopped to preserve 1 GB of free space.")
                if self.artwork:
                    process.stdin.write(data)
                    self.frames += 1
                    continue
                if cut:
                    start = stamp
                    written = 0
                    last = data
                target = round((stamp-start)*self.fps) + 1
                if target <= written:
                    continue
                copies = min(self.fps, target-written)
                for _ in range(copies-1):
                    process.stdin.write(last)
                process.stdin.write(data)
                self.frames += copies
                written = target
                last = data
        except Exception as error:
            self.error = str(error)
        finally:
            if process:
                try:
                    process.stdin.close()
                except OSError:
                    pass
                if process.wait():
                    self.error = "Video export failed. Check free disk space."
                if not self.error and self.frames and self.group:
                    try:
                        self.combine()
                    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
                        # A complete standalone clip is the fallback if consolidation fails.
                        pass

    def combine(self):
        # Only append sessions with matching dimensions, frame rate and capture policy.
        signature = f"{self.group}-{self.size.width()}x{self.size.height()}-{self.fps}"
        target = self.folder / (signature + ".mp4")
        info = target.with_suffix(".json")
        lock = target.with_suffix(".lock")
        with lock.open("x") as handle:
            handle.write(self.clip.name)
        try:
            if not target.exists():
                self.clip.rename(target)
                self.output = target
                total = self.frames
            else:
                meta = json.loads(info.read_text(encoding="utf8"))
                stat = target.stat()
                if meta["size"] != stat.st_size or meta["mtime"] != stat.st_mtime_ns:
                    return
                if shutil.disk_usage(self.folder).free < stat.st_size + self.clip.stat().st_size + 1024**3:
                    return
                total = meta["frames"] + self.frames
                listing = self.clip.with_suffix(".txt")
                merged = self.clip.with_suffix(".joining.mp4")
                listing.write_text(f"file '{target.name}'\nfile '{self.clip.name}'\n", encoding="ascii")
                try:
                    args = [str(self.exe), "-nostdin", "-v", "error", "-xerror", "-f", "concat",
                            "-safe", "1", "-i", listing.name, "-map", "0:v", "-c", "copy",
                            "-progress", "pipe:1", "-n", merged.name]
                    result = subprocess.run(args, cwd=str(self.folder), capture_output=True, check=True,
                                            creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
                    counts = [int(line[6:]) for line in result.stdout.splitlines() if line.startswith(b"frame=")]
                    if not counts or counts[-1] != total or target.stat().st_mtime_ns != stat.st_mtime_ns:
                        return
                    os.replace(merged, target)
                    self.output = target
                    self.clip.unlink()
                finally:
                    listing.unlink(missing_ok=True)
                    merged.unlink(missing_ok=True)
            stat = target.stat()
            info.write_text(json.dumps(dict(size=stat.st_size, mtime=stat.st_mtime_ns, frames=total)), encoding="utf8")
        finally:
            lock.unlink(missing_ok=True)
