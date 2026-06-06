from pathlib import Path

from storage import (
    SegmentStore,
    LogAddress,
    BLOCK_SIZE_BYTES,
    block_offset,
)


def main() -> None:
    base_dir = Path(".")
    store = SegmentStore(base_dir)

    segment_path = store.create_empty_segment(0)
    checkpoint_path = store.create_empty_checkpoint()

    write_buffer = bytes([0xAB]) * BLOCK_SIZE_BYTES

    store.write_block(segment_id=0, block_index=7, data=write_buffer)
    read_buffer = store.read_block(segment_id=0, block_index=7)

    address = LogAddress(segment_id=0, offset=block_offset(7))
    read_buffer_via_address = store.read_at(address, BLOCK_SIZE_BYTES)

    print(f"segment file: {segment_path}")
    print(f"checkpoint file: {checkpoint_path}")
    print(f"block 7 offset: {block_offset(7)}")
    print(f"block round-trip correct: {read_buffer == write_buffer}")
    print(f"address round-trip correct: {read_buffer_via_address == write_buffer}")


if __name__ == "__main__":
    main()
