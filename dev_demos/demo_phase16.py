from pathlib import Path

from storage import SegmentStore, BLOCK_SIZE_BYTES
from inode import TYPE_FILE, TYPE_DIR, DIRECT_COUNT
from path_resolver import resolve_path
from list_ops import list_tree
from fs_ops import create_fresh_filesystem, ensure_directory_path
from file_ops import add_small_file_from_bytes, extract_small_file_to_bytes
from indirect_blocks import ADDRS_PER_INDIRECT_BLOCK


def inode_type_name(file_type: int) -> str:
    if file_type == TYPE_DIR:
        return "directory"
    if file_type == TYPE_FILE:
        return "file"
    return f"unknown({file_type})"


def main() -> None:
    base_dir = Path(".")
    store = SegmentStore(base_dir)

    create_fresh_filesystem(store, imap_entry_count=16)
    ensure_directory_path(store, "/a/b")

    block_count = DIRECT_COUNT + ADDRS_PER_INDIRECT_BLOCK + (ADDRS_PER_INDIRECT_BLOCK * ADDRS_PER_INDIRECT_BLOCK) + 2
    original_bytes = bytes((i % 256 for i in range(block_count * BLOCK_SIZE_BYTES)))

    new_inode_number = add_small_file_from_bytes(
        store=store,
        file_path="/a/b/triple_indirect.bin",
        file_data=original_bytes,
    )

    resolved_file = resolve_path(store, "/a/b/triple_indirect.bin")
    extracted_bytes = extract_small_file_to_bytes(store, "/a/b/triple_indirect.bin")
    tree_lines = list_tree(store, "/")

    used_direct_blocks = sum(1 for x in resolved_file.inode.direct_blocks if x is not None)
    uses_single_indirect = (resolved_file.inode.single_indirect is not None)
    uses_double_indirect = (resolved_file.inode.double_indirect is not None)
    uses_triple_indirect = (resolved_file.inode.triple_indirect is not None)

    print("resolved file:")
    print(f"  inode_number: {resolved_file.inode_number}")
    print(
        f"  inode_address: segment_id={resolved_file.inode_address.segment_id}, "
        f"offset={resolved_file.inode_address.offset}"
    )
    print(f"  type: {inode_type_name(resolved_file.inode.file_type)}")
    print(f"  size: {resolved_file.inode.file_size}")
    print(f"  used direct blocks: {used_direct_blocks}")
    print(f"  uses single indirect: {uses_single_indirect}")
    print(f"  uses double indirect: {uses_double_indirect}")
    print(f"  uses triple indirect: {uses_triple_indirect}")
    print()

    print("filesystem tree:")
    for line in tree_lines:
        print(line)
    print()

    print(f"new inode number correct: {new_inode_number == 3}")
    print(f"file type correct: {resolved_file.inode.file_type == TYPE_FILE}")
    print(f"file size correct: {resolved_file.inode.file_size == len(original_bytes)}")
    print(f"used direct blocks correct: {used_direct_blocks == DIRECT_COUNT}")
    print(f"single indirect used correctly: {uses_single_indirect}")
    print(f"double indirect used correctly: {uses_double_indirect}")
    print(f"triple indirect used correctly: {uses_triple_indirect}")
    print(f"extracted bytes match original: {extracted_bytes == original_bytes}")


if __name__ == "__main__":
    main()
