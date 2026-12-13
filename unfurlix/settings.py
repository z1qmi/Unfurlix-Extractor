"""Only paths and preferences belong in settings."""

import json
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from tempfile import NamedTemporaryFile


@dataclass
class Options:
    tool: str = ""
    keys: str = ""
    titles: str = ""
    base: str = ""
    update: str = ""
    dlc: list[str] = field(default_factory=list)
    output: str = ""
    romfs: bool = True
    exefs: bool = True
    cleanup: bool = True
    dark: bool = True

    @classmethod
    def load(cls, path: Path):
        opts = cls()
        try:
            data = json.loads(path.read_text(encoding="utf8"))
        except (OSError, ValueError, RecursionError):
            return opts
        if isinstance(data, dict):
            for f in fields(opts):
                value = data.get(f.name)
                if type(value) is type(getattr(opts, f.name)):
                    if isinstance(value, list):
                        value = [s for s in value if isinstance(s, str)]
                    setattr(opts, f.name, value)
        return opts

    def save(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile("w", encoding="utf8", dir=path.parent, delete=False) as tmp:
            json.dump(asdict(self), tmp, indent=2)
        Path(tmp.name).replace(path)
