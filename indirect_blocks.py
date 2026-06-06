from dataclasses import dataclass
import struct

from storage import BLOCK_SIZE_BYTES, LogAddress, SegmentStore


INVALID_U32 = 0xFFFFFFFF
ADDR_FORMAT = "<II"
ADDR_SIZE = struct.calcsize(ADDR_FORMAT)
ADDRS_PER_INDIRECT_BLOCK = BLOCK_SIZE_BYTES // ADDR_SIZE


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
class IndirectBlock:
    entries: list[LogAddress | None]

    def __post_init__(self) -> None:
        if len(self.entries) != ADDRS_PER_INDIRECT_BLOCK:
            raise ValueError(
                f"indirect block must contain exactly {ADDRS_PER_INDIRECT_BLOCK} entries"
            )

    def to_bytes(self) -> bytes:
        parts = [pack_optional_address(entry) for entry in self.entries]
        raw = b"".join(parts)

        if len(raw) != BLOCK_SIZE_BYTES:
            raise ValueError("indirect block must be exactly one block in size")

        return raw

    @classmethod
    def from_bytes(cls, data: bytes) -> "IndirectBlock":
        if len(data) != BLOCK_SIZE_BYTES:
            raise ValueError("indirect block must be exactly 4096 bytes")

        entries = []
        cursor = 0
        for _ in range(ADDRS_PER_INDIRECT_BLOCK):
            entry = unpack_optional_address(data[cursor:cursor + ADDR_SIZE])
            entries.append(entry)
            cursor += ADDR_SIZE

        return cls(entries=entries)


def save_indirect_block(
    store: SegmentStore,
    address: LogAddress,
    indirect_block: IndirectBlock,
) -> None:
    if address.offset % BLOCK_SIZE_BYTES != 0:
        raise ValueError("indirect block must be written at a block-aligned offset")

    store.write_at(address, indirect_block.to_bytes())


def load_indirect_block(store: SegmentStore, address: LogAddress) -> IndirectBlock:
    if address.offset % BLOCK_SIZE_BYTES != 0:
        raise ValueError("indirect block must be read from a block-aligned offset")

    data = store.read_at(address, BLOCK_SIZE_BYTES)
    return IndirectBlock.from_bytes(data)


def build_indirect_block(entries: list[LogAddress | None]) -> IndirectBlock:
    if len(entries) > ADDRS_PER_INDIRECT_BLOCK:
        raise ValueError("too many entries for one indirect block")

    padded_entries = list(entries) + ([None] * (ADDRS_PER_INDIRECT_BLOCK - len(entries)))
    return IndirectBlock(entries=padded_entries)
