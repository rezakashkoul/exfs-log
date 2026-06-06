from pathlib import Path

from storage import SegmentStore, LogAddress, block_offset
from checkpoint import Checkpoint, save_checkpoint, load_checkpoint
from imap import ImapChunk, save_imap_chunk, load_imap_chunk
from inode import Inode, TYPE_DIR, save_inode, load_inode
from directory import DirectoryBlock, save_directory_block, load_directory_block


def inode_type_name(file_type: int) -> str:
    if file_type == TYPE_DIR:
        return "directory"
    return "file"


def main() -> None:
    base_dir = Path(".")
    store = SegmentStore(base_dir)

    store.create_empty_segment(0)
    store.create_empty_checkpoint()

    imap_address = LogAddress(segment_id=0, offset=block_offset(0))
    root_dir_block_address = LogAddress(segment_id=0, offset=block_offset(1))
    root_inode_address = LogAddress(segment_id=0, offset=block_offset(2))

    root_dir_block = DirectoryBlock(entries=[None] * 16)
    save_directory_block(store, root_dir_block_address, root_dir_block)

    root_inode = Inode(
        file_type=TYPE_DIR,
        file_size=0,
        direct_blocks=[root_dir_block_address] + ([None] * 9),
        single_indirect=None,
        double_indirect=None,
        triple_indirect=None,
    )
    save_inode(store, root_inode_address, root_inode)

    chunk = ImapChunk(
        start_inode=0,
        entries=[root_inode_address, None, None, None],
    )
    save_imap_chunk(store, imap_address, chunk)

    checkpoint = Checkpoint(
        active_segment_id=0,
        write_head_offset=block_offset(3),
        imap_locations=[imap_address],
    )
    save_checkpoint(store.checkpoint_path(), checkpoint)

    loaded_checkpoint = load_checkpoint(store.checkpoint_path())
    loaded_chunk = load_imap_chunk(store, loaded_checkpoint.imap_locations[0])

    resolved_root_inode_address = loaded_chunk.get_entry(0)
    loaded_root_inode = load_inode(store, resolved_root_inode_address)

    resolved_root_dir_block_address = loaded_root_inode.direct_blocks[0]
    loaded_root_dir_block = load_directory_block(store, resolved_root_dir_block_address)

    used_entries = sum(1 for entry in loaded_root_dir_block.entries if entry is not None)

    print(f"checkpoint active segment: {loaded_checkpoint.active_segment_id}")
    print(f"checkpoint write head offset: {loaded_checkpoint.write_head_offset}")
    print()

    print("root inode:")
    print(
        f"  location: segment_id={resolved_root_inode_address.segment_id}, "
        f"offset={resolved_root_inode_address.offset}"
    )
    print(f"  type: {inode_type_name(loaded_root_inode.file_type)}")
    print(f"  size: {loaded_root_inode.file_size}")
    print("  direct[0]: "
          f"segment_id={resolved_root_dir_block_address.segment_id}, "
          f"offset={resolved_root_dir_block_address.offset}")

    print()
    print("root directory block:")
    print(f"  used entries: {used_entries}")
    print(f"  total entry slots: {len(loaded_root_dir_block.entries)}")
    print(f"  block is empty: {used_entries == 0}")

    same_root_inode = (
        root_inode.file_type == loaded_root_inode.file_type
        and root_inode.file_size == loaded_root_inode.file_size
        and root_inode.direct_blocks == loaded_root_inode.direct_blocks
        and root_inode.single_indirect == loaded_root_inode.single_indirect
        and root_inode.double_indirect == loaded_root_inode.double_indirect
        and root_inode.triple_indirect == loaded_root_inode.triple_indirect
    )

    same_root_dir_block = (used_entries == 0)

    print()
    print(f"root inode round-trip correct: {same_root_inode}")
    print(f"root directory block round-trip correct: {same_root_dir_block}")


if __name__ == "__main__":
    main()
