from dataclasses import dataclass
from pathlib import Path


SEGMENT_SIZE_BYTES = 1024 * 1024
BLOCK_SIZE_BYTES = 4096
CHECKPOINT_SIZE_BYTES = 4096
BLOCKS_PER_SEGMENT = SEGMENT_SIZE_BYTES // BLOCK_SIZE_BYTES


@dataclass(frozen=True)
class LogAddress:
    segment_id: int
    offset: int


def block_offset(block_index: int) -> int:
    if block_index < 0 or block_index >= BLOCKS_PER_SEGMENT:
        raise ValueError(f"block_index must be between 0 and {BLOCKS_PER_SEGMENT - 1}")
    return block_index * BLOCK_SIZE_BYTES


class SegmentStore:
    def __init__(self, base_dir: str | Path):
        self.base_dir = Path(base_dir)

    def segment_path(self, segment_id: int) -> Path:
        if segment_id < 0:
            raise ValueError("segment_id must be non-negative")
        return self.base_dir / f"segment_{segment_id:06d}.bin"

    def checkpoint_path(self) -> Path:
        return self.base_dir / "checkpoint.bin"

    def create_empty_segment(self, segment_id: int) -> Path:
        path = self.segment_path(segment_id)
        with open(path, "wb") as f:
            f.seek(SEGMENT_SIZE_BYTES - 1)
            f.write(b"\x00")
        return path

    def create_empty_checkpoint(self) -> Path:
        path = self.checkpoint_path()
        with open(path, "wb") as f:
            f.seek(CHECKPOINT_SIZE_BYTES - 1)
            f.write(b"\x00")
        return path

    def write_block(self, segment_id: int, block_index: int, data: bytes) -> None:
        if len(data) != BLOCK_SIZE_BYTES:
            raise ValueError(f"data must be exactly {BLOCK_SIZE_BYTES} bytes")

        path = self.segment_path(segment_id)
        if not path.exists():
            raise FileNotFoundError(f"segment file does not exist: {path}")

        offset = block_offset(block_index)
        with open(path, "r+b") as f:
            f.seek(offset)
            f.write(data)
            f.flush()

    def read_block(self, segment_id: int, block_index: int) -> bytes:
        path = self.segment_path(segment_id)
        if not path.exists():
            raise FileNotFoundError(f"segment file does not exist: {path}")

        offset = block_offset(block_index)
        with open(path, "rb") as f:
            f.seek(offset)
            data = f.read(BLOCK_SIZE_BYTES)

        if len(data) != BLOCK_SIZE_BYTES:
            raise IOError("failed to read a full block")
        return data

    def write_at(self, address: LogAddress, data: bytes) -> None:
        path = self.segment_path(address.segment_id)
        if not path.exists():
            raise FileNotFoundError(f"segment file does not exist: {path}")

        if address.offset < 0 or address.offset + len(data) > SEGMENT_SIZE_BYTES:
            raise ValueError("write would go outside segment bounds")

        with open(path, "r+b") as f:
            f.seek(address.offset)
            f.write(data)
            f.flush()

    def read_at(self, address: LogAddress, size: int) -> bytes:
        path = self.segment_path(address.segment_id)
        if not path.exists():
            raise FileNotFoundError(f"segment file does not exist: {path}")

        if size < 0:
            raise ValueError("size must be non-negative")
        if address.offset < 0 or address.offset + size > SEGMENT_SIZE_BYTES:
            raise ValueError("read would go outside segment bounds")

        with open(path, "rb") as f:
            f.seek(address.offset)
            data = f.read(size)

        if len(data) != size:
            raise IOError("failed to read requested number of bytes")
        return data
