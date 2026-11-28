"""Write exported files without leaving a partially written destination."""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def write_atomic(path: str | Path, data: bytes) -> None:
    destination = Path(path)
    with NamedTemporaryFile(dir=destination.parent, prefix=".export-", delete=False) as stream:
        temporary = Path(stream.name)
        try:
            with stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
