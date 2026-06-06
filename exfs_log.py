import argparse
import sys
from pathlib import Path

from storage import SegmentStore
from fs_ops import create_fresh_filesystem
from list_ops import list_tree
from file_ops import add_small_file_from_bytes, extract_small_file_to_stdout
from remove_ops import remove_path_recursive
from cleaner_ops import clean_filesystem
from debug_ops import describe_inode_path


def ensure_filesystem_exists(store: SegmentStore) -> None:
    checkpoint_path = store.checkpoint_path()
    if checkpoint_path.exists():
        return
    create_fresh_filesystem(store, imap_entry_count=16)


def build_internal_file_path(internal_dir_path: str, host_file_path: str) -> str:
    if not internal_dir_path.startswith("/"):
        raise ValueError("internal destination path must be absolute")

    host_name = Path(host_file_path).name
    if not host_name:
        raise ValueError("host file path must have a file name")

    if internal_dir_path == "/":
        return "/" + host_name

    return internal_dir_path.rstrip("/") + "/" + host_name


def cmd_list(store: SegmentStore) -> int:
    lines = list_tree(store, "/")
    for line in lines:
        print(line)
    return 0


def cmd_add(store: SegmentStore, internal_dir_path: str, host_file_path: str) -> int:
    host_path = Path(host_file_path)

    if not host_path.exists():
        print(f"error: host file does not exist: {host_file_path}", file=sys.stderr)
        return 1

    if not host_path.is_file():
        print(f"error: host path is not a regular file: {host_file_path}", file=sys.stderr)
        return 1

    try:
        internal_file_path = build_internal_file_path(internal_dir_path, host_file_path)
    except Exception as e:
        print(f"error: invalid internal destination path: {e}", file=sys.stderr)
        return 1

    with open(host_path, "rb") as f:
        file_data = f.read()

    try:
        inode_number = add_small_file_from_bytes(
            store=store,
            file_path=internal_file_path,
            file_data=file_data,
        )
    except Exception as e:
        print(f"error: failed to add file: {e}", file=sys.stderr)
        return 1

    print(f"added '{internal_file_path}' as inode {inode_number}")
    return 0


def cmd_extract(store: SegmentStore, internal_path: str) -> int:
    try:
        extract_small_file_to_stdout(store, internal_path)
    except Exception as e:
        print(f"error: failed to extract file: {e}", file=sys.stderr)
        return 1
    return 0


def cmd_remove(store: SegmentStore, internal_path: str) -> int:
    try:
        remove_path_recursive(store, internal_path)
    except Exception as e:
        print(f"error: failed to remove path: {e}", file=sys.stderr)
        return 1

    print(f"removed '{internal_path}'")
    return 0


def cmd_clean(store: SegmentStore) -> int:
    try:
        live_dirs, live_files = clean_filesystem(store, imap_entry_count=16)
    except Exception as e:
        print(f"error: failed to clean filesystem: {e}", file=sys.stderr)
        return 1

    print("clean completed")
    print(f"rebuilt directories: {len(live_dirs)}")
    print(f"rebuilt files: {len(live_files)}")
    return 0


def cmd_debug(store: SegmentStore, internal_path: str, verbose: bool) -> int:
    try:
        lines = describe_inode_path(store, internal_path, verbose=verbose)
    except Exception as e:
        print(f"error: failed to debug path: {e}", file=sys.stderr)
        return 1

    for line in lines:
        print(line)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="ExFS-Log prototype")

    parser.add_argument("-l", action="store_true", help="list filesystem tree")
    parser.add_argument("-a", metavar="INTERNAL_DIR", help="directory path inside filesystem where host file will be placed")
    parser.add_argument("-f", metavar="HOST_FILE", help="host file path for -a")
    parser.add_argument("-e", metavar="INTERNAL_PATH", help="extract file to stdout")
    parser.add_argument("-r", metavar="INTERNAL_PATH", help="remove path from filesystem")
    parser.add_argument("-c", action="store_true", help="clean filesystem by rebuilding live data")
    parser.add_argument("-D", metavar="INTERNAL_PATH", help="debug a path by printing directories and inode numbers along the path")
    parser.add_argument("-v", action="store_true", help="verbose debug output (used with -D)")

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    selected_ops = sum([
        1 if args.l else 0,
        1 if args.a else 0,
        1 if args.e else 0,
        1 if args.r else 0,
        1 if args.c else 0,
        1 if args.D else 0,
    ])

    if selected_ops != 1:
        parser.error("choose exactly one of -l, -a, -e, -r, -c, or -D")

    if args.v and not args.D:
        parser.error("-v is only valid together with -D")

    store = SegmentStore(Path("."))

    ensure_filesystem_exists(store)

    if args.l:
        return cmd_list(store)

    if args.a:
        if not args.f:
            parser.error("-a requires -f HOST_FILE")
        return cmd_add(store, args.a, args.f)

    if args.e:
        return cmd_extract(store, args.e)

    if args.r:
        return cmd_remove(store, args.r)

    if args.c:
        return cmd_clean(store)

    if args.D:
        return cmd_debug(store, args.D, verbose=args.v)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
