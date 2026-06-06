from pathlib import Path

from storage import SegmentStore
from path_resolver import resolve_path
from list_ops import list_tree
from fs_ops import create_fresh_filesystem, ensure_directory_path
from file_ops import add_small_file_from_bytes, extract_small_file_to_bytes
from remove_ops import remove_regular_file


def main() -> None:
    base_dir = Path(".")
    store = SegmentStore(base_dir)

    create_fresh_filesystem(store, imap_entry_count=16)
    ensure_directory_path(store, "/a/b")

    original_bytes = b"hello-delete-test"

    add_small_file_from_bytes(
        store=store,
        file_path="/a/b/hello.bin",
        file_data=original_bytes,
    )

    lines_before = list_tree(store, "/")
    extracted_before = extract_small_file_to_bytes(store, "/a/b/hello.bin")

    remove_regular_file(store, "/a/b/hello.bin")

    lines_after = list_tree(store, "/")

    try:
        resolve_path(store, "/a/b/hello.bin")
        missing_ok = False
    except FileNotFoundError:
        missing_ok = True

    print("tree before remove:")
    for line in lines_before:
        print(line)

    print()
    print("extracted before remove:")
    print(f"  {extracted_before!r}")

    print()
    print("tree after remove:")
    for line in lines_after:
        print(line)

    print()
    print(f"file existed before remove: {extracted_before == original_bytes}")
    print(f"file missing after remove: {missing_ok}")
    print(f"'/a/b' still exists after remove: {resolve_path(store, '/a/b').inode_number == 2}")


if __name__ == "__main__":
    main()
