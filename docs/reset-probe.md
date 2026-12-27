# LZMA2 reset probe

Run **Probe LZMA2 resets** from Actions on the `lzma2-reset-probe` branch.
Leave block empty to select the largest packed block. Defaults: 3000 chunk
headers and 3 resets (including the initial reset).

The probe follows actual chunk boundaries, skipping compressed payloads.
It reports exact packed/unpacked reset offsets for the scanned prefix.
It does not decompress or verify subtitle CRCs. The byte counter measures
response bodies only, excluding HTTP headers, redirects and index download.
Many small HTTP requests may be slow. The workflow has a 60-minute timeout.
A reset count or chunk limit can stop the scan before the end of the block.
This is an experiment, not a complete reset map; no release is modified.
