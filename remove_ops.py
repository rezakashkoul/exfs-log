from directory import DirectoryBlock, ENTRY_SIZE, load_directory_block
from inode import TYPE_FILE, TYPE_DIR, Inode
from path_resolver import split_absolute_path, resolve_path
from fs_ops import (
    append_block,
    load_current_state,
    persist_imap_and_checkpoint,
)
from imap import ImapChunk


def split_target_path(path: str) -> tuple[str, str]:
    components = split_absolute_path(path)

    if not components:
        raise ValueError("target path cannot be '/' in this phase")

    target_name = components[-1]
    parent_components = components[:-1]

    if parent_components:
        parent_path = "/" + "/".join(parent_components)
    else:
        parent_path = "/"

    return parent_path, target_name


def remove_entry_from_parent(store, parent_path: str, target_name: str, target_inode_number: int) -> None:
    checkpoint, imap_chunk = load_current_state(store)
    resolved_parent = resolve_path(store, parent_path)

    parent_dir_block_address = resolved_parent.inode.direct_blocks[0]
    if parent_dir_block_address is None:
        raise FileNotFoundError("parent directory has no data block")

    parent_dir_block = load_directory_block(store, parent_dir_block_address)

    found = False
    new_entries = []
    for entry in parent_dir_block.entries:
        if entry is None:
            new_entries.append(None)
            continue

        if entry.name == target_name and entry.inode_number == target_inode_number:
            found = True
            new_entries.append(None)
        else:
            new_entries.append(entry)

    if not found:
        raise FileNotFoundError("target entry not found in parent directory")

    updated_parent_dir_block = DirectoryBlock(entries=new_entries)
    updated_parent_dir_block_address = append_block(
        store, checkpoint, updated_parent_dir_block.to_bytes()
    )

    new_parent_size = resolved_parent.inode.file_size - ENTRY_SIZE
    if new_parent_size < 0:
        new_parent_size = 0

    updated_parent_inode = Inode(
        file_type=resolved_parent.inode.file_type,
        file_size=new_parent_size,
        direct_blocks=[updated_parent_dir_block_address] + resolved_parent.inode.direct_blocks[1:],
        single_indirect=resolved_parent.inode.single_indirect,
        double_indirect=resolved_parent.inode.double_indirect,
        triple_indirect=resolved_parent.inode.triple_indirect,
    )
    updated_parent_inode_address = append_block(
        store, checkpoint, updated_parent_inode.to_bytes()
    )

    imap_entries = list(imap_chunk.entries)
    imap_entries[resolved_parent.inode_number] = updated_parent_inode_address

    imap_chunk_new = ImapChunk(
        start_inode=imap_chunk.start_inode,
        entries=imap_entries,
    )
    persist_imap_and_checkpoint(store, checkpoint, imap_chunk_new)


def remove_regular_file(store, file_path: str) -> None:
    parent_path, target_name = split_target_path(file_path)
    resolved_target = resolve_path(store, file_path)

    if resolved_target.inode.file_type != TYPE_FILE:
        raise IsADirectoryError(
            f"current phase only removes regular files: {file_path}"
        )

    remove_entry_from_parent(
        store=store,
        parent_path=parent_path,
        target_name=target_name,
        target_inode_number=resolved_target.inode_number,
    )


def remove_path_recursive(store, path: str) -> None:
    resolved_target = resolve_path(store, path)

    if resolved_target.inode.file_type == TYPE_FILE:
        remove_regular_file(store, path)
        return

    if resolved_target.inode.file_type != TYPE_DIR:
        raise ValueError(f"unsupported inode type at path: {path}")

    dir_block_address = resolved_target.inode.direct_blocks[0]
    if dir_block_address is None:
        raise FileNotFoundError("directory inode has no data block")

    dir_block = load_directory_block(store, dir_block_address)

    child_names = []
    for entry in dir_block.entries:
        if entry is not None:
            child_names.append(entry.name)

    for child_name in child_names:
        if path == "/":
            child_path = "/" + child_name
        else:
            child_path = path.rstrip("/") + "/" + child_name
        remove_path_recursive(store, child_path)

    parent_path, target_name = split_target_path(path)
    remove_entry_from_parent(
        store=store,
        parent_path=parent_path,
        target_name=target_name,
        target_inode_number=resolved_target.inode_number,
    )
