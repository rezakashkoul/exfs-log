from pathlib import Path

from storage import SegmentStore, LogAddress, block_offset
from checkpoint import Checkpoint, save_checkpoint, load_checkpoint


def main() -> None:
    base_dir = Path(".")
    store = SegmentStore(base_dir)

    segment_path = store.segment_path(0)
    checkpoint_path = store.checkpoint_path()

    if not segment_path.exists():
        store.create_empty_segment(0)

    checkpoint = Checkpoint(
        active_segment_id=0,
        write_head_offset=block_offset(1),
        imap_locations=[
            LogAddress(segment_id=0, offset=block_offset(0))
        ],
    )

    save_checkpoint(checkpoint_path, checkpoint)
    loaded = load_checkpoint(checkpoint_path)

    print(f"checkpoint file: {checkpoint_path}")
    print(f"active segment id: {loaded.active_segment_id}")
    print(f"write head offset: {loaded.write_head_offset}")
    print("imap locations:")
    for i, addr in enumerate(loaded.imap_locations):
        print(f"  [{i}] segment_id={addr.segment_id}, offset={addr.offset}")

    same = (
        checkpoint.active_segment_id == loaded.active_segment_id
        and checkpoint.write_head_offset == loaded.write_head_offset
        and checkpoint.imap_locations == loaded.imap_locations
    )

    print(f"checkpoint round-trip correct: {same}")


if __name__ == "__main__":
    main()
