# SubsceneAPI

Search the Subscene V2 subtitle archive and extract individual subtitles using HTTP Range requests, without downloading the entire archive. Experimental Python API and CLI.

## Installation

```bash
pip install git+https://github.com/Soebb/SubsceneAPI.git
```

## CLI

```bash
subsceneapi search "blade-runner" --language nl
subsceneapi search "interstellar" --language fa,en
subsceneapi languages
subsceneapi extract "Subscene V2/Subscene Files DB/blade-runner/blade-runner_dutch-24772.srt" -o subtitle.srt
```

Search uses case-insensitive substring matching on archive paths. Use the exact returned name for extraction. Language names or ISO codes are accepted; comma-separated languages are ORed. Without a filter all languages are returned. Language detection uses filename suffixes, not subtitle content; unrecognized suffixes may be reported as unknown. Use `languages` to see detected languages and counts. Existing files are protected unless `--overwrite` is supplied.

## Python API

```python
from subsceneapi import Archive

archive = Archive()
print(archive.languages())
matches = archive.search("blade-runner", language="nl")
if matches:
    data = archive.extract(matches[0]["name"])
    with open("subtitle.srt", "wb") as f:
        f.write(data)
```

`search(query="", language=None)` accepts a language name, code, comma-separated string or iterable. `extract(name)` returns bytes verified against the archive CRC32. `detect_language(path)` and `normalize_language(value)` are also available.

## How it works

The package downloads a published subtitle index and reset map. On first extraction it reads the archive header for LZMA2 dictionary properties and CRC32. Only single-coder LZMA2 blocks are supported. The reset map covers only scanned portions; elsewhere extraction may require a larger range. The default compressed download budget is 512 MiB per extraction (header and index downloads are additional). Set `Archive(max_decode_bytes=...)` to change it, or None for unlimited. CRC mismatch or missing CRC raises an error. Remote assets must remain consistent.

The index is hosted in this repository's releases; the reset map is currently hosted in the companion soheybb6-deb/For-test release. Custom URLs can be supplied with `Archive(index_url=..., map_url=...)`.

## Download size and bandwidth

- **Index:** approximately 2.45 MB (2,450,510 bytes), downloaded when creating an `Archive` instance.
- **Reset map:** approximately 28 KB (28,107 bytes), downloaded on first extraction.
- **Archive header:** additional HTTP Range downloads on first extraction per instance; size depends on the archive header.
- **Each subtitle:** the subtitle itself may be small, but 7z uses solid LZMA2 blocks. The package must download compressed data from the nearest known dictionary reset to the target, not just the subtitle's size. Consumption varies greatly by file and reset-map coverage; there is no reliable fixed per-subtitle estimate yet. The default limit is **512 MiB of compressed data per extraction**, excluding the index, reset map and header. Extraction can fail if this budget is insufficient. A cached `Archive` instance reuses its index, map and parsed header, but does not cache extracted compressed ranges.

To measure archive bytes transferred for a successful extraction, after calling `extract`, inspect `archive._remote.downloaded` before and after the call (the first call includes header reads). This counter excludes index/map downloads and HTTP overhead. It is an internal diagnostic, not a stable public API.

## Preflight bandwidth estimate

```python
estimate = archive.estimate(matches[0]["name"])
print(estimate["upper_bound_bytes"])
```

This is a conservative upper bound for compressed archive payload, from the
nearest known reset to the end of the block, not a prediction of actual usage.
It excludes index, reset map, archive header and HTTP overhead. A missing reset
map entry means the block start is used. A large bound does not prove that the
target needs that much data. The extraction budget still applies.

The manual **Measure subtitle bandwidth** workflow samples the index with a
fixed seed. Failed attempts count toward total traffic but are excluded from
successful-extraction statistics; a high failure rate makes those statistics
unrepresentative. Reports measure response payload bytes, not total network
traffic. Reset map coverage is incomplete; full coverage requires scanning
additional compressed archive data.
