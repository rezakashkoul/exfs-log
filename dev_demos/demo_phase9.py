from pathlib import Path

from storage import SegmentStore
from fs_ops import create_fresh_filesystem, ensure_directory_path
from list_ops import list_tree


def main() -> None:
    base_dir = Path(".")
    store = SegmentStore(base_dir)

    create_fresh_filesystem(store, imap_entry_count=16)

    ensure_directory_path(store, "/a/b/c")
    ensure_directory_path(store, "/d")
    ensure_directory_path(store, "/e/f")

    lines = list_tree(store, "/")

    print("filesystem tree:")
    for line in lines:
        print(line)

    expected = [
        "/",
        "\ta/",
        "\t\tb/",
        "\t\t\tc/",
        "\td/",
        "\te/",
        "\t\tf/",
    ]

    print()
    print(f"tree output correct: {lines == expected}")


if __name__ == "__main__":
    main()
