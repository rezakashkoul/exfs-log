from pathlib import Path

from storage import SegmentStore, LogAddress, block_offset, BLOCK_SIZE_BYTES
from checkpoint import Checkpoint, save_checkpoint, load_checkpoint
from imap import ImapChunk, save_imap_chunk, load_imap_chunk
from inode import Inode, TYPE_DIR, save_inode, load_inode
from directory import DirectoryBlock, save_directory_block, load_directory_block, ENTRY_SIZE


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

    checkpoint = load_checkpoint(store.checkpoint_path())
    imap = load_imap_chunk(store, checkpoint.imap_locations[0])

    root_inode_address = imap.get_entry(0)
    child_inode_address = imap.get_entry(1)

    root_inode = load_inode(store, root_inode_address)
    child_inode = load_inode(store, child_inode_address)

    root_dir_address = root_inode.direct_blocks[0]
    root_dir = load_directory_block(store, root_dir_address)

    entry_a = root_dir.find_entry("a")

    print("checkpoint:")
    print(f"  active_segment_id: {checkpoint.active_segment_id}")
    print(f"  write_head_offset: {checkpoint.write_head_offset}")
    print(f"  imap location: segment_id={checkpoint.imap_locations[0].segment_id}, offset={checkpoint.imap_locations[0].offset}")
    print()

    print("imap:")
    print(f"  inode 0 -> segment_id={root_inode_address.segment_id}, offset={root_inode_address.offset}")
    print(f"  inode 1 -> segment_id={child_inode_address.segment_id}, offset={child_inode_address.offset}")
    print()

    print("root inode:")
    print(f"  type: {inode_type_name(root_inode.file_type)}")
    print(f"  size: {root_inode.file_size}")
    print(f"  direct[0]: segment_id={root_dir_address.segment_id}, offset={root_dir_address.offset}")
    print()

    print("root directory entries:")
    used_entries = 0
    for entry in root_dir.entries:
        if entry is not None:
            used_entries += 1
            print(f"  name='{entry.name}', inode_number={entry.inode_number}")

    print(f"  used_entries={used_entries}")
    print()

    print("child inode:")
    print(f"  type: {inode_type_name(child_inode.file_type)}")
    print(f"  size: {child_inode.file_size}")
    print(f"  child direct[0]: segment_id={child_inode.direct_blocks[0].segment_id}, offset={child_inode.direct_blocks[0].offset}")
    print()

    print(f"entry 'a' found in root: {entry_a is not None}")
    if entry_a is not None:
        print(f"entry 'a' inode number: {entry_a.inode_number}")


if __name__ == "__main__":
    main()
