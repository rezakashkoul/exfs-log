from pathlib import Path

from storage import SegmentStore, LogAddress, block_offset
from checkpoint import Checkpoint, save_checkpoint, load_checkpoint
from imap import ImapChunk, save_imap_chunk, load_imap_chunk
from inode import Inode, TYPE_DIR, save_inode, load_inode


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
    root_inode_address = LogAddress(segment_id=0, offset=block_offset(1))

    chunk = ImapChunk(
        start_inode=0,
        entries=[None, None, None, None],
    )
    save_imap_chunk(store, imap_address, chunk)

    root_inode = Inode(
        file_type=TYPE_DIR,
        file_size=0,
        direct_blocks=[None] * 10,
        single_indirect=None,
        double_indirect=None,
        triple_indirect=None,
    )
    save_inode(store, root_inode_address, root_inode)

    chunk.set_entry(0, root_inode_address)
    save_imap_chunk(store, imap_address, chunk)

    checkpoint = Checkpoint(
        active_segment_id=0,
        write_head_offset=block_offset(2),
        imap_locations=[imap_address],
    )
    save_checkpoint(store.checkpoint_path(), checkpoint)

    loaded_checkpoint = load_checkpoint(store.checkpoint_path())
    loaded_chunk = load_imap_chunk(store, loaded_checkpoint.imap_locations[0])

    resolved_root_address = loaded_chunk.get_entry(0)
    loaded_root_inode = load_inode(store, resolved_root_address)

    print(f"checkpoint active segment: {loaded_checkpoint.active_segment_id}")
    print(f"checkpoint write head offset: {loaded_checkpoint.write_head_offset}")
    print()

    print("imap entries:")
    for inode_number in range(
        loaded_chunk.start_inode,
        loaded_chunk.start_inode + len(loaded_chunk.entries),
    ):
        entry = loaded_chunk.get_entry(inode_number)
        if entry is None:
            print(f"  inode {inode_number}: None")
        else:
            print(
                f"  inode {inode_number}: "
                f"segment_id={entry.segment_id}, offset={entry.offset}"
            )

    print()
    print("resolved root inode:")
    print(f"  location: segment_id={resolved_root_address.segment_id}, offset={resolved_root_address.offset}")
    print(f"  type: {inode_type_name(loaded_root_inode.file_type)}")
    print(f"  size: {loaded_root_inode.file_size}")
    print(f"  direct block count: {len(loaded_root_inode.direct_blocks)}")
    print(f"  all direct blocks empty: {all(x is None for x in loaded_root_inode.direct_blocks)}")

    same_inode = (
        root_inode.file_type == loaded_root_inode.file_type
        and root_inode.file_size == loaded_root_inode.file_size
        and root_inode.direct_blocks == loaded_root_inode.direct_blocks
        and root_inode.single_indirect == loaded_root_inode.single_indirect
        and root_inode.double_indirect == loaded_root_inode.double_indirect
        and root_inode.triple_indirect == loaded_root_inode.triple_indirect
    )

    print()
    print(f"inode round-trip correct: {same_inode}")


if __name__ == "__main__":
    main()
