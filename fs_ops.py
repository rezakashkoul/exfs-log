from storage import (
    SegmentStore,
    LogAddress,
    BLOCK_SIZE_BYTES,
    SEGMENT_SIZE_BYTES,
)
from checkpoint import Checkpoint, save_checkpoint, load_checkpoint
from imap import ImapChunk, save_imap_chunk, load_imap_chunk
from inode import Inode, TYPE_DIR, save_inode, load_inode
from directory import DirectoryBlock, ENTRY_SIZE, save_directory_block, load_directory_block
from path_resolver import split_absolute_path


def append_block(store: SegmentStore, checkpoint: Checkpoint, block_data: bytes) -> LogAddress:
    if len(block_data) != BLOCK_SIZE_BYTES:
        raise ValueError(f"block_data must be exactly {BLOCK_SIZE_BYTES} bytes")

    segment_id = checkpoint.active_segment_id
    offset = checkpoint.write_head_offset

    if offset % BLOCK_SIZE_BYTES != 0:
        raise ValueError("write head must be block-aligned")

    if offset + BLOCK_SIZE_BYTES > SEGMENT_SIZE_BYTES:
        segment_id += 1
        store.create_empty_segment(segment_id)
        checkpoint.active_segment_id = segment_id
        checkpoint.write_head_offset = 0
        offset = 0

    segment_path = store.segment_path(segment_id)
    if not segment_path.exists():
        store.create_empty_segment(segment_id)

    address = LogAddress(segment_id=segment_id, offset=offset)
    store.write_at(address, block_data)

    new_offset = offset + BLOCK_SIZE_BYTES
    if new_offset == SEGMENT_SIZE_BYTES:
        next_segment_id = segment_id + 1
        if not store.segment_path(next_segment_id).exists():
            store.create_empty_segment(next_segment_id)
        checkpoint.active_segment_id = next_segment_id
        checkpoint.write_head_offset = 0
    else:
        checkpoint.active_segment_id = segment_id
        checkpoint.write_head_offset = new_offset

    return address


def persist_imap_and_checkpoint(
    store: SegmentStore,
    checkpoint: Checkpoint,
    imap_chunk: ImapChunk,
) -> LogAddress:
    imap_address = append_block(store, checkpoint, imap_chunk.to_bytes())
    checkpoint.imap_locations = [imap_address]
    save_checkpoint(store.checkpoint_path(), checkpoint)
    return imap_address


def load_current_state(store: SegmentStore) -> tuple[Checkpoint, ImapChunk]:
    checkpoint = load_checkpoint(store.checkpoint_path())
    if not checkpoint.imap_locations:
        raise ValueError("checkpoint does not contain any imap locations")

    imap_chunk = load_imap_chunk(store, checkpoint.imap_locations[0])
    return checkpoint, imap_chunk


def find_next_free_inode_number(imap_chunk: ImapChunk) -> int:
    for index, entry in enumerate(imap_chunk.entries):
        if entry is None:
            return imap_chunk.start_inode + index
    raise ValueError("no free inode numbers available in current imap chunk")


def create_fresh_filesystem(store: SegmentStore, imap_entry_count: int = 16) -> None:
    if imap_entry_count <= 0:
        raise ValueError("imap_entry_count must be positive")

    checkpoint = Checkpoint(
        active_segment_id=0,
        write_head_offset=0,
        imap_locations=[],
    )

    store.create_empty_segment(0)
    store.create_empty_checkpoint()

    root_dir_block = DirectoryBlock(entries=[None] * 16)
    root_dir_address = append_block(store, checkpoint, root_dir_block.to_bytes())

    root_inode = Inode(
        file_type=TYPE_DIR,
        file_size=0,
        direct_blocks=[root_dir_address] + ([None] * 9),
        single_indirect=None,
        double_indirect=None,
        triple_indirect=None,
    )
    root_inode_address = append_block(store, checkpoint, root_inode.to_bytes())

    imap_entries = [None] * imap_entry_count
    imap_entries[0] = root_inode_address

    imap_chunk = ImapChunk(
        start_inode=0,
        entries=imap_entries,
    )
    persist_imap_and_checkpoint(store, checkpoint, imap_chunk)


def ensure_directory_path(store: SegmentStore, path: str) -> None:
    components = split_absolute_path(path)

    if not components:
        return

    checkpoint, imap_chunk = load_current_state(store)

    current_inode_number = 0
    current_inode_address = imap_chunk.get_entry(current_inode_number)
    if current_inode_address is None:
        raise FileNotFoundError("root inode missing")

    current_inode = load_inode(store, current_inode_address)

    for component in components:
        if current_inode.file_type != TYPE_DIR:
            raise NotADirectoryError(f"'{component}' cannot be created under a non-directory")

        current_dir_block_address = current_inode.direct_blocks[0]
        if current_dir_block_address is None:
            raise FileNotFoundError("directory inode has no data block")

        current_dir_block = load_directory_block(store, current_dir_block_address)
        existing_entry = current_dir_block.find_entry(component)

        if existing_entry is not None:
            current_inode_number = existing_entry.inode_number
            current_inode_address = imap_chunk.get_entry(current_inode_number)
            if current_inode_address is None:
                raise FileNotFoundError(f"inode {current_inode_number} missing from imap")

            current_inode = load_inode(store, current_inode_address)
            if current_inode.file_type != TYPE_DIR:
                raise NotADirectoryError(f"'{component}' exists but is not a directory")
            continue

        new_inode_number = find_next_free_inode_number(imap_chunk)

        child_dir_block = DirectoryBlock(entries=[None] * 16)
        child_dir_block_address = append_block(store, checkpoint, child_dir_block.to_bytes())

        child_inode = Inode(
            file_type=TYPE_DIR,
            file_size=0,
            direct_blocks=[child_dir_block_address] + ([None] * 9),
            single_indirect=None,
            double_indirect=None,
            triple_indirect=None,
        )
        child_inode_address = append_block(store, checkpoint, child_inode.to_bytes())

        updated_parent_dir_block = DirectoryBlock(entries=list(current_dir_block.entries))
        updated_parent_dir_block.add_entry(component, new_inode_number)
        updated_parent_dir_block_address = append_block(
            store, checkpoint, updated_parent_dir_block.to_bytes()
        )

        updated_parent_inode = Inode(
            file_type=current_inode.file_type,
            file_size=current_inode.file_size + ENTRY_SIZE,
            direct_blocks=[updated_parent_dir_block_address] + current_inode.direct_blocks[1:],
            single_indirect=current_inode.single_indirect,
            double_indirect=current_inode.double_indirect,
            triple_indirect=current_inode.triple_indirect,
        )
        updated_parent_inode_address = append_block(store, checkpoint, updated_parent_inode.to_bytes())

        imap_entries = list(imap_chunk.entries)
        imap_entries[current_inode_number] = updated_parent_inode_address
        imap_entries[new_inode_number] = child_inode_address

        imap_chunk = ImapChunk(
            start_inode=imap_chunk.start_inode,
            entries=imap_entries,
        )
        persist_imap_and_checkpoint(store, checkpoint, imap_chunk)

        current_inode_number = new_inode_number
        current_inode_address = child_inode_address
        current_inode = child_inode
