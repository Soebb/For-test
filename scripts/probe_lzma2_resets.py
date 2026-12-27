"""Walk LZMA2 chunk headers without downloading compressed payloads."""
import argparse
import json
from subsceneapi.core import Remote, INDEX, load_json

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--block", type=int)
    p.add_argument("--max-chunks", type=int, default=3000)
    p.add_argument("--max-resets", type=int, default=3)
    a = p.parse_args()
    rows = load_json(INDEX)
    if a.block is None:
        row = max(rows, key=lambda r: r["block_packed"])
    else:
        row = next(r for r in rows if r["block"] == a.block)
    start, size = row["block_start"], row["block_packed"]
    f = Remote()
    pos = unpacked = chunks = 0
    resets = []
    def take(n):
        nonlocal pos
        if pos+n > size:
            raise ValueError("Header outside block")
        f.seek(start+pos)
        b = f.read(n)
        pos += n
        return b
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
        pos += packed
        unpacked += length
        chunks += 1
        if pos > size:
            raise ValueError("Payload outside block")
        if len(resets) >= a.max_resets:
            reason = "reset limit"
            break
    print(json.dumps({"block": row["block"], "block_start": start,
        "block_packed": size, "chunks": chunks, "resets": resets,
        "scanned_packed": pos, "scanned_unpacked": unpacked,
        "downloaded_bytes": f.downloaded, "stop": reason}, indent=2))

if __name__ == "__main__":
    main()
