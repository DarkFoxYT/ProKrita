"""Install missing bundled resources from a Krita Python plug-in import."""
from pathlib import Path
import shutil
import tempfile


def install_resources():
    module = Path(__file__).resolve().parent
    package = module / "resources"
    if not package.is_dir() or module.parent.name.lower() != "pykrita":
        return False
    root = module.parent.parent
    added = False
    for directory, extensions in (("brushes", {".gih", ".gbr"}),
                                  ("paintoppresets", {".kpp"}), ("", {".bundle"})):
        target = root / directory
        target.mkdir(exist_ok=True)
        for source in (package / directory).iterdir():
            if source.suffix.lower() not in extensions or not source.is_file():
                continue
            destination = target / source.name
            if destination.exists():
                continue
            # Stage on the same filesystem so a failed copy never leaves a partial brush.
            with tempfile.TemporaryDirectory(dir=target) as scratch:
                staged = Path(scratch) / source.name
                shutil.copyfile(source, staged)
                if not destination.exists():
                    staged.rename(destination)
                    added = True
    return added
