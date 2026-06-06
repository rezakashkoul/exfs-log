from dataclasses import dataclass, field
from pathlib import Path
import json

from storage import (
    CHECKPOINT_SIZE_BYTES,
    SEGMENT_SIZE_BYTES,
    BLOCK_SIZE_BYTES,
    LogAddress,
)


@dataclass
class Checkpoint:
    active_segment_id: int
    write_head_offset: int
    imap_locations: list[LogAddress] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.active_segment_id < 0:
            raise ValueError("active_segment_id must be non-negative")

        if self.write_head_offset < 0 or self.write_head_offset >= SEGMENT_SIZE_BYTES:
            raise ValueError("write_head_offset out of bounds")

        if self.write_head_offset % BLOCK_SIZE_BYTES != 0:
            raise ValueError("write_head_offset must be block-aligned")

    def to_bytes(self) -> bytes:
        payload = {
            "active_segment_id": self.active_segment_id,
            "write_head_offset": self.write_head_offset,
            "imap_locations": [
                {"segment_id": addr.segment_id, "offset": addr.offset}
                for addr in self.imap_locations
            ],
        }

        raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")

        if len(raw) > CHECKPOINT_SIZE_BYTES:
            raise ValueError("checkpoint payload does not fit in 4096 bytes")

        padded = raw + (b"\x00" * (CHECKPOINT_SIZE_BYTES - len(raw)))
        return padded

    @classmethod
    def from_bytes(cls, data: bytes) -> "Checkpoint":
        if len(data) != CHECKPOINT_SIZE_BYTES:
            raise ValueError("checkpoint must be exactly 4096 bytes")

        raw = data.rstrip(b"\x00")

        if not raw:
            return cls(active_segment_id=0, write_head_offset=0, imap_locations=[])

        payload = json.loads(raw.decode("utf-8"))

        imap_locations = [
            LogAddress(segment_id=item["segment_id"], offset=item["offset"])
            for item in payload["imap_locations"]
        ]

        return cls(
            active_segment_id=payload["active_segment_id"],
            write_head_offset=payload["write_head_offset"],
            imap_locations=imap_locations,
        )


def save_checkpoint(checkpoint_path: str | Path, checkpoint: Checkpoint) -> None:
    checkpoint_path = Path(checkpoint_path)

    data = checkpoint.to_bytes()

    with open(checkpoint_path, "wb") as f:
        f.write(data)
        f.flush()


def load_checkpoint(checkpoint_path: str | Path) -> Checkpoint:
    checkpoint_path = Path(checkpoint_path)

    with open(checkpoint_path, "rb") as f:
        data = f.read()

    return Checkpoint.from_bytes(data)
