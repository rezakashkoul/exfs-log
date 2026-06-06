from dataclasses import dataclass
import struct

from storage import BLOCK_SIZE_BYTES, LogAddress, SegmentStore


INVALID_U32 = 0xFFFFFFFF

NAME_BYTES = 252
ENTRY_FORMAT = f"<I{NAME_BYTES}s"
ENTRY_SIZE = struct.calcsize(ENTRY_FORMAT)
ENTRIES_PER_BLOCK = BLOCK_SIZE_BYTES // ENTRY_SIZE


@dataclass
class DirectoryEntry:
    inode_number: int
    name: str

    def __post_init__(self) -> None:
        if self.inode_number < 0:
            raise ValueError("inode_number must be non-negative")

        encoded = self.name.encode("utf-8")
        if len(encoded) > NAME_BYTES:
            raise ValueError(f"name is too long; max is {NAME_BYTES} bytes")


@dataclass
class DirectoryBlock:
    entries: list[DirectoryEntry | None]

    def __post_init__(self) -> None:
        if len(self.entries) != ENTRIES_PER_BLOCK:
            raise ValueError(
                f"directory block must contain exactly {ENTRIES_PER_BLOCK} slots"
            )

    def add_entry(self, name: str, inode_number: int) -> None:
        for i, entry in enumerate(self.entries):
            if entry is None:
                self.entries[i] = DirectoryEntry(inode_number=inode_number, name=name)
                return
        raise ValueError("directory block is full")

    def find_entry(self, name: str) -> DirectoryEntry | None:
        for entry in self.entries:
            if entry is not None and entry.name == name:
                return entry
        return None

    def to_bytes(self) -> bytes:
        parts = []

        for entry in self.entries:
            if entry is None:
                parts.append(struct.pack(ENTRY_FORMAT, INVALID_U32, b"\x00" * NAME_BYTES))
            else:
                encoded_name = entry.name.encode("utf-8")
                padded_name = encoded_name + (b"\x00" * (NAME_BYTES - len(encoded_name)))
                parts.append(struct.pack(ENTRY_FORMAT, entry.inode_number, padded_name))

        raw = b"".join(parts)

        if len(raw) != BLOCK_SIZE_BYTES:
            raise ValueError("directory block must be exactly one block in size")

        return raw

    @classmethod
    def from_bytes(cls, data: bytes) -> "DirectoryBlock":
        if len(data) != BLOCK_SIZE_BYTES:
            raise ValueError("directory block must be exactly 4096 bytes")

        entries: list[DirectoryEntry | None] = []

        cursor = 0
        for _ in range(ENTRIES_PER_BLOCK):
            inode_number, raw_name = struct.unpack(
                ENTRY_FORMAT, data[cursor:cursor + ENTRY_SIZE]
            )
            cursor += ENTRY_SIZE

            if inode_number == INVALID_U32:
                entries.append(None)
            else:
                name = raw_name.split(b"\x00", 1)[0].decode("utf-8")
                entries.append(DirectoryEntry(inode_number=inode_number, name=name))

        return cls(entries=entries)


def save_directory_block(
    store: SegmentStore,
    address: LogAddress,
    directory_block: DirectoryBlock,
) -> None:
    if address.offset % BLOCK_SIZE_BYTES != 0:
        raise ValueError("directory block must be written at a block-aligned offset")

    store.write_at(address, directory_block.to_bytes())


def load_directory_block(store: SegmentStore, address: LogAddress) -> DirectoryBlock:
    if address.offset % BLOCK_SIZE_BYTES != 0:
        raise ValueError("directory block must be read from a block-aligned offset")

    data = store.read_at(address, BLOCK_SIZE_BYTES)
    return DirectoryBlock.from_bytes(data)
