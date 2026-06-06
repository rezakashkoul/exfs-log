from dataclasses import dataclass
import struct

from storage import BLOCK_SIZE_BYTES, LogAddress, SegmentStore


INVALID_U32 = 0xFFFFFFFF

HEADER_FORMAT = "<II"   # start_inode, entry_count
ENTRY_FORMAT = "<II"    # segment_id, offset

HEADER_SIZE = struct.calcsize(HEADER_FORMAT)
ENTRY_SIZE = struct.calcsize(ENTRY_FORMAT)

MAX_IMAP_ENTRIES = (BLOCK_SIZE_BYTES - HEADER_SIZE) // ENTRY_SIZE


@dataclass
class ImapChunk:
    start_inode: int
    entries: list[LogAddress | None]

    def __post_init__(self) -> None:
        if self.start_inode < 0:
            raise ValueError("start_inode must be non-negative")
        if len(self.entries) > MAX_IMAP_ENTRIES:
            raise ValueError(f"imap chunk can hold at most {MAX_IMAP_ENTRIES} entries")

    def set_entry(self, inode_number: int, address: LogAddress | None) -> None:
        index = inode_number - self.start_inode
        if index < 0 or index >= len(self.entries):
            raise IndexError("inode_number not covered by this imap chunk")
        self.entries[index] = address

    def get_entry(self, inode_number: int) -> LogAddress | None:
        index = inode_number - self.start_inode
        if index < 0 or index >= len(self.entries):
            raise IndexError("inode_number not covered by this imap chunk")
        return self.entries[index]

    def to_bytes(self) -> bytes:
        if len(self.entries) > MAX_IMAP_ENTRIES:
            raise ValueError("too many imap entries")

        parts = []
        parts.append(struct.pack(HEADER_FORMAT, self.start_inode, len(self.entries)))

        for entry in self.entries:
            if entry is None:
                parts.append(struct.pack(ENTRY_FORMAT, INVALID_U32, INVALID_U32))
            else:
                parts.append(struct.pack(ENTRY_FORMAT, entry.segment_id, entry.offset))

        raw = b"".join(parts)

        if len(raw) > BLOCK_SIZE_BYTES:
            raise ValueError("imap chunk does not fit in one block")

        raw += b"\x00" * (BLOCK_SIZE_BYTES - len(raw))
        return raw

    @classmethod
    def from_bytes(cls, data: bytes) -> "ImapChunk":
        if len(data) != BLOCK_SIZE_BYTES:
            raise ValueError("imap chunk must be exactly one block")

        start_inode, entry_count = struct.unpack(
            HEADER_FORMAT, data[:HEADER_SIZE]
        )

        if entry_count > MAX_IMAP_ENTRIES:
            raise ValueError("invalid entry_count in imap chunk")

        entries: list[LogAddress | None] = []
        cursor = HEADER_SIZE

        for _ in range(entry_count):
            segment_id, offset = struct.unpack(
                ENTRY_FORMAT, data[cursor:cursor + ENTRY_SIZE]
            )
            cursor += ENTRY_SIZE

            if segment_id == INVALID_U32 and offset == INVALID_U32:
                entries.append(None)
            else:
                entries.append(LogAddress(segment_id=segment_id, offset=offset))

        return cls(start_inode=start_inode, entries=entries)


def save_imap_chunk(store: SegmentStore, address: LogAddress, chunk: ImapChunk) -> None:
    if address.offset % BLOCK_SIZE_BYTES != 0:
        raise ValueError("imap chunk must be written at a block-aligned offset")

    data = chunk.to_bytes()
    store.write_at(address, data)


def load_imap_chunk(store: SegmentStore, address: LogAddress) -> ImapChunk:
    if address.offset % BLOCK_SIZE_BYTES != 0:
        raise ValueError("imap chunk must be read from a block-aligned offset")

    data = store.read_at(address, BLOCK_SIZE_BYTES)
    return ImapChunk.from_bytes(data)
