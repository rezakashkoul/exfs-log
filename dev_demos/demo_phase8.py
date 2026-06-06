from pathlib import Path

from storage import SegmentStore
from inode import TYPE_DIR
from directory import load_directory_block
from path_resolver import resolve_path
from fs_ops import create_fresh_filesystem, ensure_directory_path


def inode_type_name(file_type: int) -> str:
    if file_type == TYPE_DIR:
        return "directory"
    return "file"


def print_directory_entries(store: SegmentStore, path: str) -> None:
    resolved = resolve_path(store, path)
    dir_block_address = resolved.inode.direct_blocks[0]
    dir_block = load_directory_block(store, dir_block_address)

    print(f"entries for '{path}':")
    used = 0
    for entry in dir_block.entries:
        if entry is not None:
            used += 1
            print(f"  name='{entry.name}', inode_number={entry.inode_number}")
    print(f"  used_entries={used}")
    print()


def main() -> None:
    base_dir = Path(".")
    store = SegmentStore(base_dir)

    create_fresh_filesystem(store, imap_entry_count=16)

    ensure_directory_path(store, "/a/b/c")

    resolved_root = resolve_path(store, "/")
    resolved_a = resolve_path(store, "/a")
    resolved_b = resolve_path(store, "/a/b")
    resolved_c = resolve_path(store, "/a/b/c")

    print("resolved paths:")
    print(f"  '/'     -> inode {resolved_root.inode_number}, type={inode_type_name(resolved_root.inode.file_type)}")
    print(f"  '/a'    -> inode {resolved_a.inode_number}, type={inode_type_name(resolved_a.inode.file_type)}")
    print(f"  '/a/b'  -> inode {resolved_b.inode_number}, type={inode_type_name(resolved_b.inode.file_type)}")
    print(f"  '/a/b/c'-> inode {resolved_c.inode_number}, type={inode_type_name(resolved_c.inode.file_type)}")
    print()

    print_directory_entries(store, "/")
    print_directory_entries(store, "/a")
    print_directory_entries(store, "/a/b")
    print_directory_entries(store, "/a/b/c")

    ok = (
        resolved_root.inode_number == 0
        and resolved_a.inode_number == 1
        and resolved_b.inode_number == 2
        and resolved_c.inode_number == 3
    )

    print(f"path creation and resolution correct: {ok}")


if __name__ == "__main__":
    main()
