# Python Standard Library
from dataclasses import dataclass, field


@dataclass
class StorageFileObject:
    file_path: str
    file_hash: str
    file_mtime: int | None = field(default=None, compare=False)

    def __hash__(self) -> int:
        return hash((self.file_path, self.file_hash))
