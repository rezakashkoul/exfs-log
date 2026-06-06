from pathlib import Path

from storage import SegmentStore
from list_ops import list_tree
from fs_ops import create_fresh_filesystem, ensure_directory_path
from file_ops import add_small_file_from_bytes
from remove_ops import remove_path_recursive
from path_resolver import resolve_path


def main() -> None:
    base_dir = Path(".")
    store = SegmentStore(base_dir)

    create_fresh_filesystem(store, imap_entry_count=16)

    ensure_directory_path(store, "/a/b/c")
    ensure_directory_path(store, "/x/y")

    add_small_file_from_bytes(
        store=store,
        file_path="/a/b/file1.bin",
        file_data=b"file-one",
    )

    add_small_file_from_bytes(
        store=store,
        file_path="/a/b/c/file2.bin",
        file_data=b"file-two",
    )

    add_small_file_from_bytes(
        store=store,
        file_path="/x/y/file3.bin",
        file_data=b"file-three",
    )

    lines_before = list_tree(store, "/")

    remove_path_recursive(store, "/a")

    lines_after = list_tree(store, "/")

    try:
        resolve_path(store, "/a")
        a_missing = False
    except FileNotFoundError:
        a_missing = True

    try:
        resolve_path(store, "/a/b/file1.bin")
        file1_missing = False
    except FileNotFoundError:
        file1_missing = True

    try:
        resolve_path(store, "/a/b/c/file2.bin")
        file2_missing = False
    except FileNotFoundError:
        file2_missing = True

    x_still_exists = (resolve_path(store, "/x").inode_number >= 0)
    y_still_exists = (resolve_path(store, "/x/y").inode_number >= 0)
    file3_still_exists = (resolve_path(store, "/x/y/file3.bin").inode_number >= 0)

    print("tree before recursive remove:")
    for line in lines_before:
        print(line)

    print()
    print("tree after recursive remove of '/a':")
    for line in lines_after:
        print(line)

    print()
    print(f"'/a' removed: {a_missing}")
    print(f"'/a/b/file1.bin' removed: {file1_missing}")
    print(f"'/a/b/c/file2.bin' removed: {file2_missing}")
    print(f"'/x' still exists: {x_still_exists}")
    print(f"'/x/y' still exists: {y_still_exists}")
    print(f"'/x/y/file3.bin' still exists: {file3_still_exists}")


if __name__ == "__main__":
    main()
