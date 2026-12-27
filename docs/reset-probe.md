# Buffered LZMA2 reset probe

The experiment scans the largest packed block by default (block 22 in the current index).
Run Probe LZMA2 resets on the lzma2-reset-probe branch. Manual inputs select the block and chunk/reset limits. Push runs use limits of one million, effectively scanning the whole block.

The scanner reads 4 MiB buffers and skips payloads in memory, reporting each reset and progress every 10,000 chunks. It does not decompress or verify CRCs. The full block may require downloading nearly its entire packed size (about 3.50 GiB for block 22). HTTP overhead, index and volume-size probes are extra. Buffer requests count logical buffers, not individual HTTP requests. The timeout is 180 minutes. Results are printed in the log; no release or existing map is modified.
