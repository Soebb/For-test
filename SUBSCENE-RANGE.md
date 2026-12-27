# subscene-range

Install from this repository:

```bash
pip install git+https://github.com/Soebb/For-test.git
subscene-range search "blade runner"
subscene-range extract "Subscene V2/Subscene Files DB/blade-runner/blade-runner_dutch-24772.srt" -o subtitle.srt
```

Search is a case-insensitive substring match on the archive path (often hyphenated, e.g. `blade-runner`). Use the exact name returned by search for extraction. Existing files are not overwritten unless `--overwrite` is given.

```python
from subscene_range import Archive

archive = Archive()
matches = archive.search("blade-runner")
if matches:
    data = archive.extract(matches[0]["name"])  # verified bytes
    with open("subtitle.srt", "wb") as f:
        f.write(data)
```

The package fetches the published index and reset map over HTTPS. On first extraction it reads the 7z header for dictionary properties and CRC32. Only LZMA2 single-coder blocks are supported. The map currently covers only scanned portions of the archive; outside those portions extraction starts at the latest known reset (or block start). By default the decode range budget is 512 MiB per extraction; header and index downloads are additional. Set `Archive(max_decode_bytes=...)` to change it, or None for unlimited. CRC mismatch raises IOError; missing CRC is an error. This is an experimental package; remote assets and archive must remain consistent. No full archive download is required.
