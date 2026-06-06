from dataclasses import dataclass

from storage import SegmentStore, LogAddress
from checkpoint import load_checkpoint
from imap import load_imap_chunk
from inode import Inode, TYPE_DIR, load_inode
from directory import load_directory_block


@dataclass
class ResolvedPath:
    inode_number: int
    inode_address: LogAddress
    inode: Inode


def split_absolute_path(path: str) -> list[str]:
    if not path.startswith("/"):
        raise ValueError("path must be absolute")

    if path == "/":
        return []

    components = [part for part in path.split("/") if part]
    return components


def load_current_imap(store: SegmentStore):
    checkpoint = load_checkpoint(store.checkpoint_path())

    if not checkpoint.imap_locations:
        raise ValueError("checkpoint does not contain any imap locations")

    imap_address = checkpoint.imap_locations[0]
    imap_chunk = load_imap_chunk(store, imap_address)
    return imap_chunk


def resolve_path(store: SegmentStore, path: str) -> ResolvedPath:
    components = split_absolute_path(path)
    imap_chunk = load_current_imap(store)

    current_inode_number = 0
    current_inode_address = imap_chunk.get_entry(current_inode_number)
    if current_inode_address is None:
        raise FileNotFoundError("root inode not found in imap")

    current_inode = load_inode(store, current_inode_address)

    if not components:
        return ResolvedPath(
            inode_number=current_inode_number,
            inode_address=current_inode_address,
            inode=current_inode,
        )

    for component in components:
        if current_inode.file_type != TYPE_DIR:
            raise NotADirectoryError(f"component '{component}' cannot be resolved from a non-directory inode")

        first_dir_block_address = current_inode.direct_blocks[0]
        if first_dir_block_address is None:
            raise FileNotFoundError(f"directory data block missing while resolving '{component}'")

        directory_block = load_directory_block(store, first_dir_block_address)
        entry = directory_block.find_entry(component)

        if entry is None:
            raise FileNotFoundError(f"path component not found: '{component}'")

        current_inode_number = entry.inode_number
        current_inode_address = imap_chunk.get_entry(current_inode_number)
        if current_inode_address is None:
            raise FileNotFoundError(f"inode {current_inode_number} not found in imap")

        current_inode = load_inode(store, current_inode_address)

    return ResolvedPath(
        inode_number=current_inode_number,
        inode_address=current_inode_address,
        inode=current_inode,
    )
