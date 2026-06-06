from inode import TYPE_DIR, load_inode
from directory import load_directory_block
from path_resolver import resolve_path, load_current_imap


def format_display_name(name: str, file_type: int) -> str:
    if name == "/":
        return "/"
    if file_type == TYPE_DIR:
        return f"{name}/"
    return name


def _collect_tree_lines(store, inode_number, inode, name, depth, imap_chunk, lines) -> None:
    indent = "\t" * depth
    lines.append(f"{indent}{format_display_name(name, inode.file_type)}")

    if inode.file_type != TYPE_DIR:
        return

    dir_block_address = inode.direct_blocks[0]
    if dir_block_address is None:
        return

    dir_block = load_directory_block(store, dir_block_address)

    for entry in dir_block.entries:
        if entry is None:
            continue

        child_inode_address = imap_chunk.get_entry(entry.inode_number)
        if child_inode_address is None:
            raise FileNotFoundError(
                f"inode {entry.inode_number} referenced by '{entry.name}' not found in imap"
            )

        child_inode = load_inode(store, child_inode_address)

        _collect_tree_lines(
            store=store,
            inode_number=entry.inode_number,
            inode=child_inode,
            name=entry.name,
            depth=depth + 1,
            imap_chunk=imap_chunk,
            lines=lines,
        )


def list_tree(store, start_path: str = "/") -> list[str]:
    resolved = resolve_path(store, start_path)
    imap_chunk = load_current_imap(store)

    if start_path == "/":
        root_name = "/"
    else:
        root_name = start_path.rstrip("/").split("/")[-1]

    lines: list[str] = []

    _collect_tree_lines(
        store=store,
        inode_number=resolved.inode_number,
        inode=resolved.inode,
        name=root_name,
        depth=0,
        imap_chunk=imap_chunk,
        lines=lines,
    )

    return lines
