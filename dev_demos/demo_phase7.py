from pathlib import Path

from storage import SegmentStore, LogAddress, block_offset, BLOCK_SIZE_BYTES
from checkpoint import Checkpoint, save_checkpoint
from imap import ImapChunk, save_imap_chunk
from inode import Inode, TYPE_DIR, save_inode
from directory import DirectoryBlock, save_directory_block, ENTRY_SIZE
from path_resolver import resolve_path


def inode_type_name(file_type: int) -> str:
    if file_type == TYPE_DIR:
        return "directory"
    return "file"


def build_initial_filesystem(store: SegmentStore) -> None:
    store.create_empty_segment(0)
    store.create_empty_checkpoint()

    imap_v1_address = LogAddress(segment_id=0, offset=block_offset(0))
    root_dir_v1_address = LogAddress(segment_id=0, offset=block_offset(1))
    root_inode_v1_address = LogAddress(segment_id=0, offset=block_offset(2))

    root_dir_v1 = DirectoryBlock(entries=[None] * 16)
    save_directory_block(store, root_dir_v1_address, root_dir_v1)

    root_inode_v1 = Inode(
        file_type=TYPE_DIR,
        file_size=0,
        direct_blocks=[root_dir_v1_address] + ([None] * 9),
        single_indirect=None,
        double_indirect=None,
        triple_indirect=None,
    )
    save_inode(store, root_inode_v1_address, root_inode_v1)

    imap_v1 = ImapChunk(
        start_inode=0,
        entries=[root_inode_v1_address, None, None, None],
    )
    save_imap_chunk(store, imap_v1_address, imap_v1)

    checkpoint_v1 = Checkpoint(
        active_segment_id=0,
        write_head_offset=block_offset(3),
        imap_locations=[imap_v1_address],
    )
    save_checkpoint(store.checkpoint_path(), checkpoint_v1)


def append_first_subdirectory(store: SegmentStore) -> None:
    from checkpoint import load_checkpoint
    from imap import load_imap_chunk
    from inode import load_inode
    from directory import load_directory_block

    checkpoint_old = load_checkpoint(store.checkpoint_path())
    imap_old = load_imap_chunk(store, checkpoint_old.imap_locations[0])

    root_inode_old_address = imap_old.get_entry(0)
    root_inode_old = load_inode(store, root_inode_old_address)

    root_dir_old_address = root_inode_old.direct_blocks[0]
    root_dir_old = load_directory_block(store, root_dir_old_address)

    next_offset = checkpoint_old.write_head_offset

    child_dir_block_address = LogAddress(segment_id=0, offset=next_offset)
    child_inode_address = LogAddress(segment_id=0, offset=next_offset + BLOCK_SIZE_BYTES)
    root_dir_new_address = LogAddress(segment_id=0, offset=next_offset + 2 * BLOCK_SIZE_BYTES)
    root_inode_new_address = LogAddress(segment_id=0, offset=next_offset + 3 * BLOCK_SIZE_BYTES)
    imap_new_address = LogAddress(segment_id=0, offset=next_offset + 4 * BLOCK_SIZE_BYTES)

    child_dir_block = DirectoryBlock(entries=[None] * 16)
    save_directory_block(store, child_dir_block_address, child_dir_block)

    child_inode = Inode(
        file_type=TYPE_DIR,
        file_size=0,
        direct_blocks=[child_dir_block_address] + ([None] * 9),
        single_indirect=None,
        double_indirect=None,
        triple_indirect=None,
    )
    save_inode(store, child_inode_address, child_inode)

    root_dir_new = DirectoryBlock(entries=list(root_dir_old.entries))
    root_dir_new.add_entry("a", 1)
    save_directory_block(store, root_dir_new_address, root_dir_new)

    root_inode_new = Inode(
        file_type=TYPE_DIR,
        file_size=ENTRY_SIZE,
        direct_blocks=[root_dir_new_address] + ([None] * 9),
        single_indirect=None,
        double_indirect=None,
        triple_indirect=None,
    )
    save_inode(store, root_inode_new_address, root_inode_new)

    imap_new_entries = list(imap_old.entries)
    imap_new_entries[0] = root_inode_new_address
    imap_new_entries[1] = child_inode_address

    imap_new = ImapChunk(
        start_inode=imap_old.start_inode,
        entries=imap_new_entries,
    )
    save_imap_chunk(store, imap_new_address, imap_new)

    checkpoint_new = Checkpoint(
        active_segment_id=0,
        write_head_offset=next_offset + 5 * BLOCK_SIZE_BYTES,
        imap_locations=[imap_new_address],
    )
    save_checkpoint(store.checkpoint_path(), checkpoint_new)


def main() -> None:
    base_dir = Path(".")
    store = SegmentStore(base_dir)

    build_initial_filesystem(store)
    append_first_subdirectory(store)

    resolved_root = resolve_path(store, "/")
    resolved_a = resolve_path(store, "/a")

    print("resolved '/':")
    print(f"  inode_number: {resolved_root.inode_number}")
    print(
        f"  inode_address: segment_id={resolved_root.inode_address.segment_id}, "
        f"offset={resolved_root.inode_address.offset}"
    )
    print(f"  type: {inode_type_name(resolved_root.inode.file_type)}")
    print(f"  size: {resolved_root.inode.file_size}")
    print()

    print("resolved '/a':")
    print(f"  inode_number: {resolved_a.inode_number}")
    print(
        f"  inode_address: segment_id={resolved_a.inode_address.segment_id}, "
        f"offset={resolved_a.inode_address.offset}"
    )
    print(f"  type: {inode_type_name(resolved_a.inode.file_type)}")
    print(f"  size: {resolved_a.inode.file_size}")
    print()

    try:
        resolve_path(store, "/missing")
        missing_ok = False
    except FileNotFoundError as e:
        missing_ok = True
        print("resolving '/missing':")
        print(f"  expected error: {e}")

    print()
    print(f"root resolved correctly: {resolved_root.inode_number == 0}")
    print(f"subdirectory 'a' resolved correctly: {resolved_a.inode_number == 1}")
    print(f"missing path handled correctly: {missing_ok}")


if __name__ == "__main__":
    main()
