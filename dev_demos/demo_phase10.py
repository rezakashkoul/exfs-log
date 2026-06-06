from pathlib import Path

from storage import SegmentStore
from inode import TYPE_FILE, TYPE_DIR
from path_resolver import resolve_path
from list_ops import list_tree
from fs_ops import create_fresh_filesystem, ensure_directory_path
from file_ops import add_small_file_from_bytes, extract_small_file_to_bytes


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

    original_bytes = bytes([0x41, 0x42, 0x43, 0x00, 0x10, 0xFF, 0x7A])

    new_inode_number = add_small_file_from_bytes(
        store=store,
        file_path="/a/b/hello.bin",
        file_data=original_bytes,
    )

    resolved_file = resolve_path(store, "/a/b/hello.bin")
    extracted_bytes = extract_small_file_to_bytes(store, "/a/b/hello.bin")
    tree_lines = list_tree(store, "/")

    print("resolved file:")
    print(f"  inode_number: {resolved_file.inode_number}")
    print(
        f"  inode_address: segment_id={resolved_file.inode_address.segment_id}, "
        f"offset={resolved_file.inode_address.offset}"
    )
    print(f"  type: {inode_type_name(resolved_file.inode.file_type)}")
    print(f"  size: {resolved_file.inode.file_size}")
    print()

    print("original bytes (hex):")
    print(f"  {original_bytes.hex()}")
    print("extracted bytes (hex):")
    print(f"  {extracted_bytes.hex()}")
    print()

    print("filesystem tree:")
    for line in tree_lines:
        print(line)

    print()
    print(f"new inode number correct: {new_inode_number == 3}")
    print(f"file type correct: {resolved_file.inode.file_type == TYPE_FILE}")
    print(f"file size correct: {resolved_file.inode.file_size == len(original_bytes)}")
    print(f"extracted bytes match original: {extracted_bytes == original_bytes}")


if __name__ == "__main__":
    main()
