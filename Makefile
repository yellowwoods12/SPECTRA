# SPECTRA release helpers.  Run from the repository root after downloading the
# release assets into data/ (see README.md).

PY ?= python3

.PHONY: check checksums verify reassemble manifest quickstart help

help:
	@echo "make check      verify every downloaded asset against the manifest and SHA256SUMS.txt"
	@echo "make manifest   rewrite MANIFEST.json from the downloaded files"
	@echo "make reassemble join the two embedding parts into data/product_embeddings.npy"
	@echo "make quickstart print headline statistics from data/"

check: checksums verify

checksums:
	cd data && sha256sum -c SHA256SUMS.txt

verify:
	$(PY) scripts/verify_release.py

reassemble:
	$(PY) scripts/reassemble_embeddings.py

manifest:
	$(PY) scripts/make_manifest.py

quickstart:
	$(PY) scripts/quickstart.py --data data/
