import sys

from storage import (
    SegmentStore,
    BLOCK_SIZE_BYTES,
)
from inode import Inode, TYPE_FILE, TYPE_DIR, DIRECT_COUNT
from directory import DirectoryBlock, ENTRY_SIZE, load_directory_block
from path_resolver import split_absolute_path, resolve_path
from fs_ops import (
    append_block,
    load_current_state,
    find_next_free_inode_number,
    ensure_directory_path,
    persist_imap_and_checkpoint,
)
from imap import ImapChunk
from indirect_blocks import (
    ADDRS_PER_INDIRECT_BLOCK,
    build_indirect_block,
    load_indirect_block,
)


def split_file_path(path: str) -> tuple[str, str]:
    components = split_absolute_path(path)

    if not components:
        raise ValueError("file path cannot be '/'")

    file_name = components[-1]
    parent_components = components[:-1]

    if parent_components:
        parent_path = "/" + "/".join(parent_components)
    else:
        parent_path = "/"

    return parent_path, file_name


def chunk_bytes(data: bytes, chunk_size: int) -> list[bytes]:
    return [data[i:i + chunk_size] for i in range(0, len(data), chunk_size)]


def build_single_indirect_block(store: SegmentStore, checkpoint, data_addresses):
    indirect_block = build_indirect_block(data_addresses)
    return append_block(store, checkpoint, indirect_block.to_bytes())


def build_double_indirect_block(store: SegmentStore, checkpoint, data_addresses):
    single_block_addresses = []

    for i in range(0, len(data_addresses), ADDRS_PER_INDIRECT_BLOCK):
        group = data_addresses[i:i + ADDRS_PER_INDIRECT_BLOCK]
        single_block_address = build_single_indirect_block(store, checkpoint, group)
        single_block_addresses.append(single_block_address)

    double_block = build_indirect_block(single_block_addresses)
    return append_block(store, checkpoint, double_block.to_bytes())


def build_triple_indirect_block(store: SegmentStore, checkpoint, data_addresses):
    double_block_addresses = []

    double_group_capacity = ADDRS_PER_INDIRECT_BLOCK * ADDRS_PER_INDIRECT_BLOCK

    for i in range(0, len(data_addresses), double_group_capacity):
        group = data_addresses[i:i + double_group_capacity]
        double_block_address = build_double_indirect_block(store, checkpoint, group)
        double_block_addresses.append(double_block_address)

    triple_block = build_indirect_block(double_block_addresses)
    return append_block(store, checkpoint, triple_block.to_bytes())


def add_small_file_from_bytes(store: SegmentStore, file_path: str, file_data: bytes) -> int:
    max_supported_blocks = (
        DIRECT_COUNT
        + ADDRS_PER_INDIRECT_BLOCK
        + (ADDRS_PER_INDIRECT_BLOCK * ADDRS_PER_INDIRECT_BLOCK)
        + (ADDRS_PER_INDIRECT_BLOCK * ADDRS_PER_INDIRECT_BLOCK * ADDRS_PER_INDIRECT_BLOCK)
    )
    max_supported_size = max_supported_blocks * BLOCK_SIZE_BYTES

    if len(file_data) > max_supported_size:
        raise ValueError(
            f"current phase only supports files up to {max_supported_size} bytes"
        )

    parent_path, file_name = split_file_path(file_path)

    ensure_directory_path(store, parent_path)

    checkpoint, imap_chunk = load_current_state(store)
    resolved_parent = resolve_path(store, parent_path)

    if resolved_parent.inode.file_type != TYPE_DIR:
        raise NotADirectoryError(f"parent path is not a directory: {parent_path}")

    parent_dir_block_address = resolved_parent.inode.direct_blocks[0]
    if parent_dir_block_address is None:
        raise FileNotFoundError("parent directory has no data block")

    parent_dir_block = load_directory_block(store, parent_dir_block_address)

    existing_entry = parent_dir_block.find_entry(file_name)
    if existing_entry is not None:
        raise FileExistsError(f"path already exists: {file_path}")

    new_inode_number = find_next_free_inode_number(imap_chunk)

    chunks = chunk_bytes(file_data, BLOCK_SIZE_BYTES)
    if not chunks:
        chunks = [b""]

    data_block_addresses = []
    for chunk in chunks:
        padded_block = chunk + (b"\x00" * (BLOCK_SIZE_BYTES - len(chunk)))
        data_block_address = append_block(store, checkpoint, padded_block)
        data_block_addresses.append(data_block_address)

    direct_data_addresses = data_block_addresses[:DIRECT_COUNT]
    remaining = data_block_addresses[DIRECT_COUNT:]

    single_indirect_address = None
    double_indirect_address = None
    triple_indirect_address = None

    single_capacity = ADDRS_PER_INDIRECT_BLOCK
    double_capacity = ADDRS_PER_INDIRECT_BLOCK * ADDRS_PER_INDIRECT_BLOCK

    single_payload = remaining[:single_capacity]
    remaining = remaining[single_capacity:]

    double_payload = remaining[:double_capacity]
    remaining = remaining[double_capacity:]

    triple_payload = remaining

    if single_payload:
        single_indirect_address = build_single_indirect_block(
            store, checkpoint, single_payload
        )

    if double_payload:
        double_indirect_address = build_double_indirect_block(
            store, checkpoint, double_payload
        )

    if triple_payload:
        triple_indirect_address = build_triple_indirect_block(
            store, checkpoint, triple_payload
        )

    direct_blocks = direct_data_addresses + ([None] * (DIRECT_COUNT - len(direct_data_addresses)))

    file_inode = Inode(
        file_type=TYPE_FILE,
        file_size=len(file_data),
        direct_blocks=direct_blocks,
        single_indirect=single_indirect_address,
        double_indirect=double_indirect_address,
        triple_indirect=triple_indirect_address,
    )
    file_inode_address = append_block(store, checkpoint, file_inode.to_bytes())

    updated_parent_dir_block = DirectoryBlock(entries=list(parent_dir_block.entries))
    updated_parent_dir_block.add_entry(file_name, new_inode_number)
    updated_parent_dir_block_address = append_block(
        store, checkpoint, updated_parent_dir_block.to_bytes()
    )

    updated_parent_inode = Inode(
        file_type=resolved_parent.inode.file_type,
        file_size=resolved_parent.inode.file_size + ENTRY_SIZE,
        direct_blocks=[updated_parent_dir_block_address] + resolved_parent.inode.direct_blocks[1:],
        single_indirect=resolved_parent.inode.single_indirect,
        double_indirect=resolved_parent.inode.double_indirect,
        triple_indirect=resolved_parent.inode.triple_indirect,
    )
    updated_parent_inode_address = append_block(
        store, checkpoint, updated_parent_inode.to_bytes()
    )

    imap_entries = list(imap_chunk.entries)
    imap_entries[resolved_parent.inode_number] = updated_parent_inode_address
    imap_entries[new_inode_number] = file_inode_address

    imap_chunk_new = ImapChunk(
        start_inode=imap_chunk.start_inode,
        entries=imap_entries,
    )
    persist_imap_and_checkpoint(store, checkpoint, imap_chunk_new)

    return new_inode_number


def read_data_from_single_indirect(store, indirect_address, bytes_remaining, parts):
    indirect_block = load_indirect_block(store, indirect_address)

    for address in indirect_block.entries:
        if bytes_remaining <= 0:
            break

        if address is None:
            raise IOError("single indirect block ended before file data was complete")

        raw_block = store.read_at(address, BLOCK_SIZE_BYTES)
        take = min(bytes_remaining, BLOCK_SIZE_BYTES)
        parts.append(raw_block[:take])
        bytes_remaining -= take

    return bytes_remaining


def read_data_from_double_indirect(store, double_indirect_address, bytes_remaining, parts):
    double_indirect_block = load_indirect_block(store, double_indirect_address)

    for single_block_address in double_indirect_block.entries:
        if bytes_remaining <= 0:
            break

        if single_block_address is None:
            raise IOError("double indirect block ended before file data was complete")

        bytes_remaining = read_data_from_single_indirect(
            store, single_block_address, bytes_remaining, parts
        )

    return bytes_remaining


def read_data_from_triple_indirect(store, triple_indirect_address, bytes_remaining, parts):
    triple_indirect_block = load_indirect_block(store, triple_indirect_address)

    for double_block_address in triple_indirect_block.entries:
        if bytes_remaining <= 0:
            break

        if double_block_address is None:
            raise IOError("triple indirect block ended before file data was complete")

        bytes_remaining = read_data_from_double_indirect(
            store, double_block_address, bytes_remaining, parts
        )

    return bytes_remaining


def extract_small_file_to_bytes(store: SegmentStore, file_path: str) -> bytes:
    resolved = resolve_path(store, file_path)

    if resolved.inode.file_type != TYPE_FILE:
        raise IsADirectoryError(f"path is not a regular file: {file_path}")

    bytes_remaining = resolved.inode.file_size
    parts: list[bytes] = []

    for address in resolved.inode.direct_blocks:
        if bytes_remaining <= 0:
            break

        if address is None:
            raise FileNotFoundError("file inode is missing a required direct block")

        raw_block = store.read_at(address, BLOCK_SIZE_BYTES)
        take = min(bytes_remaining, BLOCK_SIZE_BYTES)
        parts.append(raw_block[:take])
        bytes_remaining -= take

    if bytes_remaining > 0:
        indirect_address = resolved.inode.single_indirect
        if indirect_address is None:
            raise IOError("file needs single indirect blocks but inode has no single indirect pointer")

        bytes_remaining = read_data_from_single_indirect(
            store, indirect_address, bytes_remaining, parts
        )

    if bytes_remaining > 0:
        double_indirect_address = resolved.inode.double_indirect
        if double_indirect_address is None:
            raise IOError("file needs double indirect blocks but inode has no double indirect pointer")

        bytes_remaining = read_data_from_double_indirect(
            store, double_indirect_address, bytes_remaining, parts
        )

    if bytes_remaining > 0:
        triple_indirect_address = resolved.inode.triple_indirect
        if triple_indirect_address is None:
            raise IOError("file needs triple indirect blocks but inode has no triple indirect pointer")

        bytes_remaining = read_data_from_triple_indirect(
            store, triple_indirect_address, bytes_remaining, parts
        )

    if bytes_remaining != 0:
        raise IOError("file size indicates more data than available blocks")

    return b"".join(parts)


def extract_small_file_to_stdout(store: SegmentStore, file_path: str) -> None:
    data = extract_small_file_to_bytes(store, file_path)
    sys.stdout.buffer.write(data)
