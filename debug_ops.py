from inode import TYPE_DIR, TYPE_FILE, load_inode
from directory import load_directory_block
from path_resolver import split_absolute_path, load_current_imap


def inode_type_name(file_type: int) -> str:
    if file_type == TYPE_DIR:
        return "directory"
    if file_type == TYPE_FILE:
        return "regular file"
    return f"unknown({file_type})"


def format_address(address) -> str:
    if address is None:
        return "None"
    return f"(segment={address.segment_id}, offset={address.offset})"


def describe_inode_metadata(inode_number: int, inode_address, inode, path: str) -> list[str]:
    lines = []
    lines.append(f"[inode {inode_number}] path='{path}'")
    lines.append(f"  location: segment={inode_address.segment_id}, offset={inode_address.offset}")
    lines.append(f"  type: {inode_type_name(inode.file_type)}")
    lines.append(f"  size: {inode.file_size}")

    for index, address in enumerate(inode.direct_blocks):
        lines.append(f"  direct[{index}]: {format_address(address)}")

    lines.append(f"  single_indirect: {format_address(inode.single_indirect)}")
    lines.append(f"  double_indirect: {format_address(inode.double_indirect)}")
    lines.append(f"  triple_indirect: {format_address(inode.triple_indirect)}")
    return lines


def describe_inode_path(store, path: str, verbose: bool = False) -> list[str]:
    components = split_absolute_path(path)
    imap_chunk = load_current_imap(store)

    lines: list[str] = []

    current_inode_number = 0
    current_inode_address = imap_chunk.get_entry(current_inode_number)
    if current_inode_address is None:
        raise FileNotFoundError("root inode not found in imap")

    current_inode = load_inode(store, current_inode_address)
    current_path = "/"

    if not components:
        if verbose:
            lines.extend(describe_inode_metadata(
                inode_number=current_inode_number,
                inode_address=current_inode_address,
                inode=current_inode,
                path=current_path,
            ))

        if current_inode.file_type != TYPE_DIR:
            raise ValueError("root inode is not a directory")

        dir_block_address = current_inode.direct_blocks[0]
        if dir_block_address is None:
            raise FileNotFoundError("root directory data block missing")

        dir_block = load_directory_block(store, dir_block_address)

        lines.append("directory '/':")
        for entry in dir_block.entries:
            if entry is not None:
                lines.append(f"'{entry.name}' {entry.inode_number}")

        return lines

    for index, component in enumerate(components):
        if verbose:
            lines.extend(describe_inode_metadata(
                inode_number=current_inode_number,
                inode_address=current_inode_address,
                inode=current_inode,
                path=current_path,
            ))

        if current_inode.file_type != TYPE_DIR:
            raise NotADirectoryError(
                f"component '{component}' cannot be resolved from a non-directory inode"
            )

        dir_block_address = current_inode.direct_blocks[0]
        if dir_block_address is None:
            raise FileNotFoundError(f"directory data block missing for '{current_path}'")

        dir_block = load_directory_block(store, dir_block_address)

        lines.append(f"directory '{current_path}':")
        for entry in dir_block.entries:
            if entry is not None:
                lines.append(f"'{entry.name}' {entry.inode_number}")

        target_entry = dir_block.find_entry(component)
        if target_entry is None:
            raise FileNotFoundError(f"path component not found: '{component}'")

        current_inode_number = target_entry.inode_number
        current_inode_address = imap_chunk.get_entry(current_inode_number)
        if current_inode_address is None:
            raise FileNotFoundError(f"inode {current_inode_number} not found in imap")

        current_inode = load_inode(store, current_inode_address)

        if current_path == "/":
            current_path = "/" + component
        else:
            current_path = current_path.rstrip("/") + "/" + component

        is_last = (index == len(components) - 1)
        if is_last:
            if verbose:
                lines.extend(describe_inode_metadata(
                    inode_number=current_inode_number,
                    inode_address=current_inode_address,
                    inode=current_inode,
                    path=current_path,
                ))

            if current_inode.file_type == TYPE_DIR:
                dir_block_address = current_inode.direct_blocks[0]
                if dir_block_address is None:
                    raise FileNotFoundError(f"directory data block missing for '{current_path}'")

                dir_block = load_directory_block(store, dir_block_address)

                lines.append(f"directory '{current_path}':")
                for entry in dir_block.entries:
                    if entry is not None:
                        lines.append(f"'{entry.name}' {entry.inode_number}")
            elif current_inode.file_type == TYPE_FILE:
                lines.append(f"regular file '{current_path}'")
            else:
                lines.append(f"unknown inode type at '{current_path}'")

    return lines
