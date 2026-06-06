from dataclasses import dataclass
import struct

from storage import BLOCK_SIZE_BYTES, LogAddress, SegmentStore


INVALID_U32 = 0xFFFFFFFF

TYPE_FILE = 1
TYPE_DIR = 2

DIRECT_COUNT = 10

HEADER_FORMAT = "<QII"   # file_size, file_type, reserved
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)

ADDR_FORMAT = "<II"      # segment_id, offset
ADDR_SIZE = struct.calcsize(ADDR_FORMAT)


def pack_optional_address(address: LogAddress | None) -> bytes:
    if address is None:
        return struct.pack(ADDR_FORMAT, INVALID_U32, INVALID_U32)
    return struct.pack(ADDR_FORMAT, address.segment_id, address.offset)


def unpack_optional_address(data: bytes) -> LogAddress | None:
    segment_id, offset = struct.unpack(ADDR_FORMAT, data)
    if segment_id == INVALID_U32 and offset == INVALID_U32:
        return None
    return LogAddress(segment_id=segment_id, offset=offset)


@dataclass
class Inode:
    file_type: int
    file_size: int
    direct_blocks: list[LogAddress | None]
    single_indirect: LogAddress | None = None
    double_indirect: LogAddress | None = None
    triple_indirect: LogAddress | None = None

    def __post_init__(self) -> None:
        if self.file_type not in (TYPE_FILE, TYPE_DIR):
            raise ValueError("file_type must be TYPE_FILE or TYPE_DIR")

        if self.file_size < 0:
            raise ValueError("file_size must be non-negative")

        if len(self.direct_blocks) != DIRECT_COUNT:
            raise ValueError(f"direct_blocks must contain exactly {DIRECT_COUNT} entries")

    def to_bytes(self) -> bytes:
        parts = []
        parts.append(struct.pack(HEADER_FORMAT, self.file_size, self.file_type, 0))

        for addr in self.direct_blocks:
            parts.append(pack_optional_address(addr))

        parts.append(pack_optional_address(self.single_indirect))
        parts.append(pack_optional_address(self.double_indirect))
        parts.append(pack_optional_address(self.triple_indirect))

        raw = b"".join(parts)

        if len(raw) > BLOCK_SIZE_BYTES:
            raise ValueError("inode does not fit in one block")

        raw += b"\x00" * (BLOCK_SIZE_BYTES - len(raw))
        return raw

    @classmethod
    def from_bytes(cls, data: bytes) -> "Inode":
        if len(data) != BLOCK_SIZE_BYTES:
            raise ValueError("inode must be exactly 4096 bytes")

        file_size, file_type, _reserved = struct.unpack(
            HEADER_FORMAT, data[:HEADER_SIZE]
        )

        cursor = HEADER_SIZE

        direct_blocks: list[LogAddress | None] = []
        for _ in range(DIRECT_COUNT):
            direct_blocks.append(
                unpack_optional_address(data[cursor:cursor + ADDR_SIZE])
            )
            cursor += ADDR_SIZE

        single_indirect = unpack_optional_address(data[cursor:cursor + ADDR_SIZE])
        cursor += ADDR_SIZE

        double_indirect = unpack_optional_address(data[cursor:cursor + ADDR_SIZE])
        cursor += ADDR_SIZE

        triple_indirect = unpack_optional_address(data[cursor:cursor + ADDR_SIZE])
        cursor += ADDR_SIZE

        return cls(
            file_type=file_type,
            file_size=file_size,
            direct_blocks=direct_blocks,
            single_indirect=single_indirect,
            double_indirect=double_indirect,
            triple_indirect=triple_indirect,
        )


def save_inode(store: SegmentStore, address: LogAddress, inode: Inode) -> None:
    if address.offset % BLOCK_SIZE_BYTES != 0:
        raise ValueError("inode must be written at a block-aligned offset")

    data = inode.to_bytes()
    store.write_at(address, data)


def load_inode(store: SegmentStore, address: LogAddress) -> Inode:
    if address.offset % BLOCK_SIZE_BYTES != 0:
        raise ValueError("inode must be read from a block-aligned offset")

    data = store.read_at(address, BLOCK_SIZE_BYTES)
    return Inode.from_bytes(data)
