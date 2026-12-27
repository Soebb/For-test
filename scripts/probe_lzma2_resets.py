"""Walk LZMA2 chunk headers without downloading compressed payloads."""
import argparse
import json
import time
from subsceneapi.core import Remote, INDEX, load_json

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--block", type=int)
    p.add_argument("--max-chunks", type=int, default=3000)
    p.add_argument("--max-resets", type=int, default=3)
    p.add_argument("--buffer-mib", type=int, default=4)
    a = p.parse_args()
    if a.buffer_mib < 1: raise ValueError("buffer must be positive")
    rows = load_json(INDEX)
    if a.block is None:
        row = max(rows, key=lambda r: r["block_packed"])
    else:
        row = next(r for r in rows if r["block"] == a.block)
    start, size = row["block_start"], row["block_packed"]
    f = Remote()
    pos = unpacked = chunks = 0
    resets = []
    cache = b""
    cache_start = -1
    requests = 0
    started = time.monotonic()
    print("Scanning block {}, packed bytes={}".format(row["block"], size), flush=True)
    def take(n):
        nonlocal pos, cache, cache_start, requests
        if pos+n > size:
            raise ValueError("Header outside block")
        out = bytearray()
        while len(out) < n:
            if not (cache_start <= pos < cache_start + len(cache)):
                cache_start = pos
                f.seek(start+pos)
                cache = f.read(min(a.buffer_mib*1024**2, size-pos))
                requests += 1
            offset = pos-cache_start
            k = min(n-len(out), len(cache)-offset)
            out.extend(cache[offset:offset+k])
            pos += k
        return bytes(out)
    reason = "chunk limit"
    while chunks < a.max_chunks and pos < size:
        offset = pos
        control = take(1)[0]
        if control == 0:
            reason = "end marker"
            break
        if control in (1, 2):
            length = int.from_bytes(take(2), "big")+1
            packed = length
        elif control >= 128:
            length = ((control & 31) << 16 | int.from_bytes(take(2), "big"))+1
            packed = int.from_bytes(take(2), "big")+1
            if control >= 192:
                take(1)
        else:
            raise ValueError(f"Invalid control {control} at {offset}")
        if control == 1 or control >= 224:
            resets.append({"packed": offset, "unpacked": unpacked})
            print(f"RESET packed={offset} unpacked={unpacked}", flush=True)
        pos += packed
        unpacked += length
        chunks += 1
        if chunks % 10000 == 0:
            print(f"Progress {pos}/{size} bytes, chunks={chunks}, requests={requests}, downloaded={f.downloaded}", flush=True)
        if pos > size:
            raise ValueError("Payload outside block")
        if len(resets) >= a.max_resets:
            reason = "reset limit"
            break
    print(json.dumps({"block": row["block"], "block_start": start,
        "block_packed": size, "chunks": chunks, "resets": resets,
        "scanned_packed": pos, "scanned_unpacked": unpacked,
        "downloaded_bytes": f.downloaded, "buffer_requests": requests, "seconds": round(time.monotonic()-started, 2), "stop": reason}, indent=2))

if __name__ == "__main__":
    main()
