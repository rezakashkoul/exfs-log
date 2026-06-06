from pathlib import Path

from storage import SegmentStore, LogAddress, block_offset
from checkpoint import Checkpoint, save_checkpoint, load_checkpoint
from imap import ImapChunk, save_imap_chunk, load_imap_chunk


def main() -> None:
    base_dir = Path(".")
    store = SegmentStore(base_dir)

    segment0 = store.segment_path(0)
    if not segment0.exists():
        store.create_empty_segment(0)

    imap_address = LogAddress(segment_id=0, offset=block_offset(0))

    chunk = ImapChunk(
        start_inode=0,
        entries=[
            LogAddress(segment_id=0, offset=block_offset(5)),
            LogAddress(segment_id=0, offset=block_offset(6)),
            None,
            None,
        ],
    )

    save_imap_chunk(store, imap_address, chunk)
    loaded_chunk = load_imap_chunk(store, imap_address)

    checkpoint = Checkpoint(
        active_segment_id=0,
        write_head_offset=block_offset(1),
        imap_locations=[imap_address],
    )
    save_checkpoint(store.checkpoint_path(), checkpoint)
    loaded_checkpoint = load_checkpoint(store.checkpoint_path())

    print("loaded imap entries:")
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
    print(f"checkpoint active segment: {loaded_checkpoint.active_segment_id}")
    print(f"checkpoint write head offset: {loaded_checkpoint.write_head_offset}")
    print("checkpoint imap locations:")
    for i, addr in enumerate(loaded_checkpoint.imap_locations):
        print(f"  [{i}] segment_id={addr.segment_id}, offset={addr.offset}")

    same_entries = (chunk.start_inode == loaded_chunk.start_inode
                    and chunk.entries == loaded_chunk.entries)

    same_checkpoint = (
        checkpoint.active_segment_id == loaded_checkpoint.active_segment_id
        and checkpoint.write_head_offset == loaded_checkpoint.write_head_offset
        and checkpoint.imap_locations == loaded_checkpoint.imap_locations
    )

    print()
    print(f"imap round-trip correct: {same_entries}")
    print(f"checkpoint round-trip correct: {same_checkpoint}")


if __name__ == "__main__":
    main()
