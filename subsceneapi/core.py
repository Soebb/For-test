import bisect
import hashlib
import io
import json
import lzma
import re
import struct
import urllib.request
import zlib

BASE = "https://huggingface.co/datasets/alpindale/subscene/resolve/main/Subscene%20V2.7z."
RELEASE = "https://github.com/Soebb/SubsceneAPI/releases/download"
INDEX = RELEASE + "/subscene-index/subscene-index.json"
META = RELEASE + "/subscene-metadata-compact/subscene-dictionaries.json"
CRC = RELEASE + "/subscene-metadata-compact/subscene-crc32.bin"
MAP = "https://github.com/Soebb/SubsceneAPI/releases/download/subscene-reset-map/subscene-reset-map.json"

def load_json(url):
    with urllib.request.urlopen(url, timeout=90) as r:
        return json.load(r)

class Remote(io.RawIOBase):
    def __init__(self):
        self.pos = 0
        self.downloaded = 0
        self.sizes = []
        for i in range(1, 13):
            _, size = self.get(i, 0, 0)
            self.sizes.append(size)
        self.ends = []
        n = 0
        for size in self.sizes:
            n += size
            self.ends.append(n)

    def get(self, volume, start, end):
        req = urllib.request.Request(BASE + f"{volume:03}", headers={
            "Range": f"bytes={start}-{end}", "Accept-Encoding": "identity",
            "User-Agent": "SubsceneAPI/0.2"})
        with urllib.request.urlopen(req, timeout=120) as r:
            m = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", r.headers.get("Content-Range", ""))
            if r.status != 206 or not m or (int(m[1]), int(m[2])) != (start, end):
                raise IOError("Server did not honor requested byte range")
            data = r.read(end-start+2)
            if len(data) != end-start+1:
                raise IOError("Short range response")
            self.downloaded += len(data)
            return data, int(m[3])

    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.pos
    def seek(self, offset, whence=0):
        if whence not in (0, 1, 2): raise ValueError("Invalid whence")
        pos = offset if whence == 0 else self.pos+offset if whence == 1 else self.ends[-1]+offset
        if pos < 0: raise ValueError("Negative seek")
        self.pos = pos
        return pos

    def read(self, n=-1):
        remaining = max(0, self.ends[-1]-self.pos)
        n = remaining if n < 0 else min(n, remaining)
        out = bytearray()
        while n:
            i = bisect.bisect_right(self.ends, self.pos)
            off = self.pos - (self.ends[i-1] if i else 0)
            k = min(n, self.sizes[i]-off, 1024*1024)
            data, size = self.get(i+1, off, off+k-1)
            if size != self.sizes[i]: raise IOError("Volume size changed")
            out.extend(data)
            self.pos += k
            n -= k
        return bytes(out)

LANGUAGES = {
    "persian": ("fa", "fas", "farsi", "per"),
    "english": ("en", "eng"),
    "arabic": ("ar", "ara"),
    "french": ("fr", "fra", "fre"),
    "dutch": ("nl", "nld", "dut"),
    "spanish": ("es", "spa"),
    "portuguese": ("pt", "por"),
    "brazilian-portuguese": ("pt-br", "brazilian", "brazillian-portuguese"),
    "german": ("de", "deu", "ger"),
    "italian": ("it", "ita"),
    "turkish": ("tr", "tur"),
    "russian": ("ru", "rus"),
    "chinese": ("zh", "zho", "chi"),
    "japanese": ("ja", "jpn"),
    "korean": ("ko", "kor"),
    "hindi": ("hi", "hin"),
    "hebrew": ("he", "heb"),
    "polish": ("pl", "pol"),
    "swedish": ("sv", "swe"),
    "norwegian": ("no", "nor"),
    "danish": ("da", "dan"),
    "finnish": ("fi", "fin"),
    "greek": ("el", "ell", "gre"),
    "indonesian": ("id", "ind"),
    "vietnamese": ("vi", "vie"),
    "thai": ("th", "tha"),
    "ukrainian": ("uk", "ukr"),
    "kurdish": ("ku", "kur"),
}
def normalize_language(value):
    v = value.strip().casefold().replace("_", "-")
    for name, aliases in LANGUAGES.items():
        if v == name or v in aliases:
            return name
    return v

def detect_language(path):
    base = path.rsplit("/", 1)[-1].casefold()
    m = re.search(r"_([^_]+?)-\d+\.[^.]+$", base)
    return normalize_language(m.group(1)) if m else "unknown"

class Archive:
    """Search indexed subtitles and extract one by exact archive name."""
    def __init__(self, index_url=INDEX, map_url=MAP, max_decode_bytes=512*1024**2, metadata_url=META, crc_url=CRC):
        self.rows = load_json(index_url)
        self.map_url = map_url
        self.metadata_url = metadata_url
        self.crc_url = crc_url
        self.max_decode_bytes = max_decode_bytes
        self._map = None
        self._remote = None
        self._metadata = None

    def search(self, query="", language=None, *, subscene_id=None, filename=None,
               exact=False, fuzzy=False, limit=None, offset=0):
        """Search movie folder titles; filters are combined with AND.

        exact matches the normalized movie title; fuzzy ranks approximate
        title matches. filename is an exact basename (including extension).
        subscene_id is the numeric suffix of the subtitle filename.
        """
        from difflib import SequenceMatcher
        if exact and fuzzy:
            raise ValueError("Choose exact or fuzzy, not both")
        if not isinstance(offset, int) or offset < 0:
            raise ValueError("offset must be a non-negative integer")
        if limit is not None and (not isinstance(limit, int) or limit < 0):
            raise ValueError("limit must be a non-negative integer")
        langs = None if not language else {normalize_language(v) for v in (language.split(",") if isinstance(language, str) else language)}
        def norm(value):
            return " ".join(re.sub(r"[^\w]+|_", " ", value.casefold()).split())
        q = norm(query)
        wanted_id = None if subscene_id is None else str(subscene_id)
        matches = []
        for row in self.rows:
            name = row["name"]
            parts = name.replace("\\", "/").split("/")
            base = parts[-1]
            title = norm(parts[-2] if len(parts) > 1 else base.rsplit(".", 1)[0])
            if langs is not None and detect_language(name) not in langs:
                continue
            if filename is not None and base.casefold() != str(filename).casefold():
                continue
            if wanted_id is not None:
                m = re.search(r"-(\d+)\.[^.]+$", base)
                if not m or m.group(1) != wanted_id:
                    continue
            if not q:
                score = 1.0
            elif exact:
                if title != q: continue
                score = 1.0
            elif fuzzy:
                score = 1.0 if q in title else SequenceMatcher(None, q, title).ratio()
                if score < 0.6: continue
            else:
                if q not in title and query.casefold() not in name.casefold(): continue
                score = 1.0
            matches.append((score, row))
        if fuzzy:
            matches.sort(key=lambda item: -item[0])
        return [row for _, row in matches[offset:None if limit is None else offset + limit]]

    def languages(self):
        from collections import Counter
        return dict(sorted(Counter(detect_language(r["name"]) for r in self.rows).items()))

    def _init(self):
        if self._metadata is not None: return
        meta = load_json(self.metadata_url)
        if meta.get("format") != 2 or meta.get("count") != len(self.rows):
            raise ValueError("Metadata format or index count mismatch")
        digest = hashlib.sha256()
        for row in self.rows:
            digest.update(row["name"].encode("utf-8") + bytes([92, 48]))
        if digest.hexdigest() != meta["index_names_sha256"]:
            raise ValueError("Metadata index order mismatch")
        with urllib.request.urlopen(self.crc_url, timeout=90) as r:
            data = r.read(4 * len(self.rows) + 1)
        if len(data) != 4 * len(self.rows):
            raise ValueError("CRC metadata size mismatch")
        dictionaries = {int(k): v for k, v in meta["dictionaries"].items()}
        crcs = {row["name"]: struct.unpack_from("<I", data, 4*i)[0]
                for i, row in enumerate(self.rows)}
        self._remote, self._metadata = Remote(), (dictionaries, crcs)

    def estimate(self, name):
        """Conservative compressed-byte upper bound from known reset to block end.
        Excludes index, map, header and HTTP overhead; not an exact prediction.
        """
        row = next((r for r in self.rows if r["name"] == name), None)
        if row is None: raise KeyError(name)
        if self._map is None:
            self._map = {b["block"]: b for b in load_json(self.map_url)["blocks"]}
        b = self._map.get(row["block"])
        anchor = 0
        if b:
            if b["block_start"] != row["block_start"] or b["block_packed"] != row["block_packed"]:
                raise ValueError("Reset map does not match index")
            for reset in b["resets"]:
                if reset["unpacked"] <= row["offset_uncompressed"]:
                    anchor = max(anchor, reset["packed"])
        return {"upper_bound_bytes": row["block_packed"] - anchor,
                "reset_packed": anchor, "has_reset_map": bool(b),
                "subtitle_bytes": row["size"]}

    def save(self, name, output=None, overwrite=False):
        """Extract to a file, defaulting to the subtitle basename without its ID."""
        from pathlib import Path
        path = Path(output) if output is not None else Path(subtitle_filename(name))
        if path.exists() and not overwrite:
            raise FileExistsError(str(path))
        data = self.extract(name)
        with path.open("wb" if overwrite else "xb") as f:
            f.write(data)
        return path

    def extract(self, name):
        """Return verified subtitle bytes. Never writes archive paths to disk."""
        return self.extract_many([name])[name]

    def extract_many(self, names, *, max_total_bytes=None):
        """Extract exact names, sharing downloads within each reset interval.

        Returns a name-to-bytes dictionary. Duplicate names are processed once.
        The decode budget applies independently to each shared interval.
        """
        if max_total_bytes is not None and (not isinstance(max_total_bytes, int) or max_total_bytes < 0):
            raise ValueError("max_total_bytes must be a non-negative integer")
        names = list(dict.fromkeys(names))
        if not names:
            return {}
        rows = {r["name"]: r for r in self.rows}
        for name in names:
            if name not in rows:
                raise KeyError(name)
        self._init()
        if self._map is None:
            self._map = {b["block"]: b for b in load_json(self.map_url)["blocks"]}
        dictionaries, crcs = self._metadata
        groups = {}
        for name in names:
            row = rows[name]
            block = row["block"]
            if block not in dictionaries:
                raise ValueError("Unsupported coder chain")
            if name not in crcs:
                raise ValueError("No archive CRC32 for this file")
            b = self._map.get(block)
            anchor = {"packed": 0, "unpacked": 0}
            if b:
                if b["block_start"] != row["block_start"] or b["block_packed"] != row["block_packed"]:
                    raise ValueError("Reset map does not match index")
                for reset in b["resets"]:
                    if anchor["unpacked"] <= reset["unpacked"] <= row["offset_uncompressed"]:
                        anchor = reset
            key = (block, anchor["packed"], anchor["unpacked"])
            groups.setdefault(key, []).append(row)
        result = {}
        f = self._remote
        download_start = f.downloaded
        for (block, packed, unpacked), targets in groups.items():
            first = targets[0]
            start = first["block_start"] + packed
            end = first["block_start"] + first["block_packed"]
            ranges = [(r["offset_uncompressed"] - unpacked,
                       r["offset_uncompressed"] - unpacked + r["size"], r["name"])
                      for r in targets]
            need = max(stop for _, stop, _ in ranges)
            buffers = {name: bytearray() for _, _, name in ranges}
            f.seek(start)
            dec = lzma.LZMADecompressor(format=lzma.FORMAT_RAW,
                filters=[{"id": lzma.FILTER_LZMA2, "dict_size": dictionaries[block]}])
            produced = 0
            initial = True
            while produced < need:
                data = b""
                if dec.needs_input:
                    n = min(1024*1024, end-f.tell())
                    if self.max_decode_bytes is not None:
                        n = min(n, self.max_decode_bytes - (f.tell()-start))
                    if max_total_bytes is not None:
                        n = min(n, max_total_bytes - (f.downloaded - download_start))
                    if n <= 0:
                        raise IOError("Decode download budget exceeded or unexpected end of block")
                    data = f.read(n)
                    if initial:
                        if not data or not (data[0] == 1 or data[0] >= 224):
                            raise ValueError("Invalid dictionary reset")
                        initial = False
                chunk = dec.decompress(data, max_length=min(1024*1024, need-produced))
                stop = produced + len(chunk)
                for lo, hi, name in ranges:
                    left, right = max(lo, produced), min(hi, stop)
                    if left < right:
                        buffers[name].extend(chunk[left-produced:right-produced])
                produced = stop
                if dec.eof and produced < need:
                    raise IOError("Early end of stream")
            for row in targets:
                name = row["name"]
                data = buffers[name]
                if len(data) != row["size"] or zlib.crc32(data) != crcs[name]:
                    raise IOError("CRC32 mismatch: " + name)
                result[name] = bytes(data)
        return {name: result[name] for name in names}

    def save_all(self, query="", language=None, output=".", *,
                 max_total_bytes=512*1024**2, **search_options):
        """Search and save matching subtitles into a directory.

        Search options (exact, fuzzy, limit, offset, subscene_id, filename)
        are forwarded to search. Returns archive-name-to-Path mapping.
        The total compressed archive budget and collision handling are
        identical to save_many.
        """
        matches = self.search(query, language=language, **search_options)
        return self.save_many(matches, directory=output,
                              max_total_bytes=max_total_bytes)

    def save_many(self, matches, directory=".", *, max_total_bytes=512*1024**2):
        """Save search rows or exact names, without overwriting existing files.

        The total budget counts compressed archive bytes, not metadata/HTTP
        overhead. On budget or CRC failure no subtitle files are written.
        Returns a mapping of archive names to local paths.
        """
        from pathlib import Path
        names = list(dict.fromkeys(r["name"] if isinstance(r, dict) else r for r in matches))
        data = self.extract_many(names, max_total_bytes=max_total_bytes)
        folder = Path(directory)
        folder.mkdir(parents=True, exist_ok=True)
        paths = {}
        for name, content in data.items():
            base = Path(subtitle_filename(name))
            candidate = folder / base
            full = Path(name.replace("\\", "/").rsplit("/", 1)[-1])
            count = 0
            while True:
                try:
                    with candidate.open("xb") as out:
                        out.write(content)
                    break
                except FileExistsError:
                    count += 1
                    candidate = folder / (full if count == 1 else Path(f"{full.stem}_{count}{full.suffix}"))
            paths[name] = candidate
        return paths


def subtitle_filename(name):
    """Return a local basename without the trailing Subscene ID."""
    base = name.replace("\\", "/").rsplit("/", 1)[-1]
    if base in ("", ".", ".."):
        raise ValueError("Invalid subtitle filename")
    return re.sub(r"-\d+(?=\.[^.]+$)", "", base)
