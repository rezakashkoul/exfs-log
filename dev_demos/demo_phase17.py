from pathlib import Path

from storage import SegmentStore
from list_ops import list_tree
from fs_ops import create_fresh_filesystem, ensure_directory_path
from file_ops import add_small_file_from_bytes
from remove_ops import remove_path_recursive
from cleaner_ops import clean_filesystem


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

    lines_before_delete = list_tree(store, "/")

    remove_path_recursive(store, "/a")

    lines_before_clean = list_tree(store, "/")

    live_dirs, live_files = clean_filesystem(store, imap_entry_count=16)

    lines_after_clean = list_tree(store, "/")

    print("tree before delete:")
    for line in lines_before_delete:
        print(line)

    print()
    print("tree before cleaner:")
    for line in lines_before_clean:
        print(line)

    print()
    print("tree after cleaner:")
    for line in lines_after_clean:
        print(line)

    print()
    print(f"live directories rebuilt: {live_dirs}")
    print(f"live files rebuilt: {live_files}")
    print()
    print(f"cleaner preserved live tree correctly: {lines_before_clean == lines_after_clean}")

if __name__ == "__main__":
    main()
