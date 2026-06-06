PYTHON=python3
MAIN=exfs_log.py

.PHONY: help list cleanfs debug debugv clean demo-clean sanity

help:
	@echo "Available targets:"
	@echo "  make help        - show this help message"
	@echo "  make list        - list the file system tree"
	@echo "  make cleanfs     - remove runtime file system artifacts"
	@echo "  make debug       - debug FILE=/path"
	@echo "  make debugv      - verbose debug FILE=/path"
	@echo "  make clean       - remove runtime artifacts and Python cache"
	@echo "  make demo-clean  - remove runtime artifacts, cache, and extracted/sample files"
	@echo "  make sanity      - run Python syntax checks on core project files"

list:
	$(PYTHON) $(MAIN) -l

debug:
	@if [ -z "$(FILE)" ]; then \
		echo "Usage: make debug FILE=/path/in/exfs"; \
		exit 1; \
	fi
	$(PYTHON) $(MAIN) -D $(FILE)

debugv:
	@if [ -z "$(FILE)" ]; then \
		echo "Usage: make debugv FILE=/path/in/exfs"; \
		exit 1; \
	fi
	$(PYTHON) $(MAIN) -D $(FILE) -v

cleanfs:
	rm -f checkpoint.bin segment_*.bin

clean:
	rm -f checkpoint.bin segment_*.bin
	rm -rf __pycache__

demo-clean:
	rm -f checkpoint.bin segment_*.bin
	rm -f sample*.bin extracted*.bin expected_file3.bin
	rm -rf __pycache__

sanity:
	$(PYTHON) -m py_compile \
		exfs_log.py \
		storage.py \
		checkpoint.py \
		imap.py \
		inode.py \
		directory.py \
		indirect_blocks.py \
		path_resolver.py \
		list_ops.py \
		fs_ops.py \
		file_ops.py \
		remove_ops.py \
		cleaner_ops.py \
		debug_ops.py
