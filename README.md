# ExFS-Log

A prototype log-structured file system for CS514 Spring 2026.

## Group Members

- Reza Kashkoul — 800847137 — rkashko@siue.edu
- Bhuvaneswari Kasturi — 800826663 — bkastur@siue.edu
- Nii Anang — 800802620 — nanang@siue.edu

## Overview

ExFS-Log is a log-structured file system implemented in Python. Instead of overwriting data in place, all updates are appended to the end of a log stored across 1MB segment files.

The file system uses:

- 1MB unified segment files
- 4096-byte blocks
- 4096-byte inodes
- inode map chunks (imap)
- a 4096-byte checkpoint file on the host machine

The checkpoint file stores:

- the current active segment id
- the current write-head offset
- pointers to the latest imap chunks

## Main Features

The implementation currently supports:

- listing the file system tree
- adding files into a destination directory inside ExFS-Log
- automatically creating missing directories in the destination path
- extracting files to stdout
- removing regular files
- removing directories recursively
- cleaning the file system by relocating live data into a new tail region and reclaiming old segments
- direct block references
- single indirect blocks
- double indirect blocks
- triple indirect blocks
- automatic creation of new segments when the current segment fills
- debugging path traversal with inode-number output
- verbose debugging with inode location and pointer information

## File System Structure

The system stores data inside 1MB segment files named like:

- `segment_000000.bin`
- `segment_000001.bin`
- etc.

Each segment may contain a mixture of:

- file data blocks
- directory data blocks
- inodes
- imap chunks
- indirect blocks

There are no fixed inode-only or data-only regions.

## Checkpoint and IMAP

The implementation uses a host-side checkpoint file:

- `checkpoint.bin`

The checkpoint points to the latest imap chunks and to the current write location.

The imap maps:

- inode number -> latest physical location of that inode in the log

This allows inode updates to be append-only without requiring fixed inode locations.

## Path Resolution

Path resolution works by:

1. reading the checkpoint
2. locating the latest imap chunk
3. finding inode 0 (the root inode)
4. traversing directory entries component by component
5. resolving each component name to an inode number
6. resolving each inode number to its latest physical location through the imap

## Command Line Interface

The main program is:

    python3 exfs_log.py

### List the file system tree

    python3 exfs_log.py -l

### Add a file into a destination directory

    python3 exfs_log.py -a /a/b/c -f /local/path/to/example

This creates `/a`, `/a/b`, and `/a/b/c` if needed, then stores the host file inside `/a/b/c` using the host file's basename.

Example:

    python3 exfs_log.py -a /a/b/c -f sample1.bin

This stores the file as:

    /a/b/c/sample1.bin

### Extract a file to stdout

    python3 exfs_log.py -e /a/b/c/sample1.bin > extracted.bin

### Remove a file or directory recursively

    python3 exfs_log.py -r /a

### Clean the file system

    python3 exfs_log.py -c

### Debug a path

    python3 exfs_log.py -D /a/b/c/sample1.bin

### Debug a path with verbose inode metadata

    python3 exfs_log.py -D /a/b/c/sample1.bin -v

## Makefile Usage

The project includes a `Makefile` to standardize common development and validation tasks.

Important targets:

- `make help` — show available targets
- `make list` — run file system tree listing
- `make debug FILE=/path` — run standard debug mode
- `make debugv FILE=/path` — run verbose debug mode
- `make cleanfs` — remove runtime file system artifacts
- `make clean` — remove runtime artifacts and Python cache
- `make demo-clean` — remove runtime/test artifacts
- `make sanity` — run Python syntax checks on the core source files

These targets make common tasks shorter, more repeatable, and less error-prone.

## Removal Semantics

Removal is append-only.

When a file or directory is removed:

- the parent directory block is rewritten as a new block
- the parent inode is rewritten as a new inode
- the imap is updated to point to the newest inode version
- old data becomes dead data
- dead data remains in old segments until cleaner reclaim happens

## Cleaner Design

The cleaner is implemented as a live-data relocation cleaner.

Its behavior is:

1. traverse the reachable namespace from the root
2. collect live directories and live files
3. create a new tail region in segment files with higher segment ids
4. write a new root / imap / checkpoint into that new tail region
5. append live directories and live files into the new tail region
6. reclaim old segment files after the live state has been rebuilt successfully

This preserves live data while moving the active file system state into a new log tail and reclaiming obsolete segment files.

## Debugging Support

The implementation supports two debug modes:

### Standard debug

    python3 exfs_log.py -D /path

This prints the directory traversal path and directory entries in the format:

- directory path
- entry name
- inode number

### Verbose debug

    python3 exfs_log.py -D /path -v

This additionally prints:

- inode number
- physical inode location (segment id and offset)
- inode type
- inode size
- all direct block pointers
- single indirect pointer
- double indirect pointer
- triple indirect pointer

## Core Project Files

The core implementation files are:

- `exfs_log.py`
- `storage.py`
- `checkpoint.py`
- `imap.py`
- `inode.py`
- `directory.py`
- `indirect_blocks.py`
- `path_resolver.py`
- `list_ops.py`
- `fs_ops.py`
- `file_ops.py`
- `remove_ops.py`
- `cleaner_ops.py`
- `debug_ops.py`

Development demo files were moved into:

- `dev_demos/`

## Testing Performed

The implementation was tested for:

- nested directory creation
- binary-safe file storage and extraction
- extraction matching original files with `cmp`
- files that fit in direct blocks only
- files that require single indirect blocks
- files that require double indirect blocks
- files that require triple indirect blocks
- removal of regular files
- recursive removal of directories
- cleaner preserving the live namespace
- cleaner relocating live data into a new segment region
- old segment reclamation after cleaning
- debug path traversal
- verbose debug output for direct, double indirect, and triple indirect files

## Limitations / Notes

- The implementation is written in Python.
- The cleaner is implemented as a live-data relocation cleaner that rebuilds the active namespace into a new tail region and then removes old segment files.
- The development demos are not required for normal CLI usage.

## Running on the Course Server

The project should be run with Python 3 on the OS course server.

Typical usage examples:

    python3 exfs_log.py -a /a/b/c -f sample.bin
    python3 exfs_log.py -l
    python3 exfs_log.py -e /a/b/c/sample.bin > extracted.bin
    python3 exfs_log.py -r /a
    python3 exfs_log.py -c
    python3 exfs_log.py -D /x/y/file3.bin -v
    make help
    make sanity

## What Works

The following parts are implemented and working:

- tree listing
- add
- extract
- remove
- cleaner
- standard debug
- verbose debug
- direct block handling
- single indirect block handling
- double indirect block handling
- triple indirect block handling
- segment growth

## What Does Not Work / Simplifications

- The system is a prototype implementation intended for the course project.
- The implementation is written in Python rather than C.
- The cleaner is implemented as a live-data relocation cleaner rather than a lower-level partial in-place segment compaction design.
- The design prioritizes correctness, clarity, and debuggability over performance optimization.

## Submission Notes

For final submission:

- include the source files
- include the README
- include the Makefile
- exclude `segment_*.bin` and other runtime-generated artifacts from the final `.tgz`
- make sure the project runs correctly on `os.cs.siue.edu`
