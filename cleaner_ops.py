from pathlib import Path

from checkpoint import Checkpoint
from imap import ImapChunk
from inode import TYPE_DIR, TYPE_FILE, Inode
from directory import DirectoryBlock, load_directory_block
from path_resolver import resolve_path
from fs_ops import append_block, persist_imap_and_checkpoint, ensure_directory_path
from file_ops import add_small_file_from_bytes, extract_small_file_to_bytes


def collect_live_paths_and_files(store, start_path: str = "/"):
    directory_paths: list[str] = []
    file_entries: list[tuple[str, bytes]] = []

    def walk(path: str) -> None:
        resolved = resolve_path(store, path)

        if resolved.inode.file_type == TYPE_FILE:
            file_entries.append((path, extract_small_file_to_bytes(store, path)))
            return

        if resolved.inode.file_type != TYPE_DIR:
            raise ValueError(f"unsupported inode type at path: {path}")

        if path != "/":
            directory_paths.append(path)

        dir_block_address = resolved.inode.direct_blocks[0]
        if dir_block_address is None:
            return

        dir_block = load_directory_block(store, dir_block_address)

        for entry in dir_block.entries:
            if entry is None:
                continue

            if path == "/":
                child_path = "/" + entry.name
            else:
                child_path = path.rstrip("/") + "/" + entry.name

            walk(child_path)

    walk(start_path)

    directory_paths.sort(key=lambda p: (p.count("/"), p))
    file_entries.sort(key=lambda item: item[0])

    return directory_paths, file_entries


def list_existing_segment_paths(base_dir: Path) -> list[Path]:
    return sorted(base_dir.glob("segment_*.bin"))


def create_clean_filesystem_at_tail(store, start_segment_id: int, imap_entry_count: int = 16) -> None:
    if imap_entry_count <= 0:
        raise ValueError("imap_entry_count must be positive")

    checkpoint = Checkpoint(
        active_segment_id=start_segment_id,
        write_head_offset=0,
        imap_locations=[],
    )

    store.create_empty_segment(start_segment_id)

    root_dir_block = DirectoryBlock(entries=[None] * 16)
    root_dir_address = append_block(store, checkpoint, root_dir_block.to_bytes())

    root_inode = Inode(
        file_type=TYPE_DIR,
        file_size=0,
        direct_blocks=[root_dir_address] + ([None] * 9),
        single_indirect=None,
        double_indirect=None,
        triple_indirect=None,
    )
    root_inode_address = append_block(store, checkpoint, root_inode.to_bytes())

    imap_entries = [None] * imap_entry_count
    imap_entries[0] = root_inode_address

    imap_chunk = ImapChunk(
        start_inode=0,
        entries=imap_entries,
    )

    persist_imap_and_checkpoint(store, checkpoint, imap_chunk)


def clean_filesystem(store, imap_entry_count: int = 16) -> tuple[list[str], list[str]]:
    base_dir = Path(store.base_dir)

    old_segment_paths = list_existing_segment_paths(base_dir)
    directory_paths, file_entries = collect_live_paths_and_files(store, "/")

    live_file_paths = [path for path, _data in file_entries]

    if old_segment_paths:
        highest_old_segment_id = max(
            int(path.stem.split("_")[1]) for path in old_segment_paths
        )
        new_start_segment_id = highest_old_segment_id + 1
    else:
        new_start_segment_id = 0

    create_clean_filesystem_at_tail(
        store=store,
        start_segment_id=new_start_segment_id,
        imap_entry_count=imap_entry_count,
    )

    for directory_path in directory_paths:
        ensure_directory_path(store, directory_path)

    for file_path, file_data in file_entries:
        add_small_file_from_bytes(store, file_path, file_data)

    for old_segment_path in old_segment_paths:
        if old_segment_path.exists():
            old_segment_path.unlink()

    return directory_paths, live_file_paths
