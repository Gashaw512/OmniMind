import os
from pathlib import Path
from uuid import UUID

from packages.core.config import get_settings


class LocalObjectStore:
    """Local development object store with tenant-scoped, opaque object paths."""

    def __init__(self, root: str | None = None) -> None:
        self.root = Path(root or get_settings().storage_path).resolve()

    def put(self, organization_id: UUID, object_id: UUID, content: bytes) -> str:
        key = f"{organization_id.hex}/{object_id.hex}"
        target = (self.root / key).resolve()
        if not target.is_relative_to(self.root):
            raise ValueError("Invalid object path")
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f"{target.name}.tmp")
        try:
            with temporary.open("xb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
        return key

    def get(self, key: str) -> bytes:
        target = (self.root / key).resolve()
        if not target.is_relative_to(self.root):
            raise ValueError("Invalid object path")
        return target.read_bytes()

    def delete(self, key: str) -> None:
        target = (self.root / key).resolve()
        if not target.is_relative_to(self.root):
            raise ValueError("Invalid object path")
        target.unlink(missing_ok=True)
