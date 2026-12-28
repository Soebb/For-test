import argparse
from pathlib import Path
from .core import Archive

def main():
    p = argparse.ArgumentParser(description="Search and extract Subscene subtitles")
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("search")
    s.add_argument("query", nargs="?", default="")
    s.add_argument("-l", "--language", help="Language name or code, comma-separated")
    sub.add_parser("languages")
    e = sub.add_parser("extract")
    e.add_argument("name", help="Exact archive name from search")
    e.add_argument("-o", "--output", help="Output path (default: subtitle basename without Subscene ID)")
    e.add_argument("--overwrite", action="store_true")
    args = p.parse_args()
    try:
        archive = Archive()
        if args.command == "search":
            for row in archive.search(args.query, language=args.language):
                print(row["name"])
        elif args.command == "languages":
            for name, count in archive.languages().items():
                print(f"{name}: {count}")
        else:
            from .core import subtitle_filename
            path = Path(args.output) if args.output else Path(subtitle_filename(args.name))
            if path.exists() and not args.overwrite:
                p.error("Output exists; use --overwrite")
            data = archive.extract(args.name)
            with path.open("wb" if args.overwrite else "xb") as f:
                f.write(data)
            print(f"Verified CRC32; wrote {len(data)} bytes to {path}")
    except (OSError, ValueError, KeyError) as exc:
        p.exit(1, f"Error: {exc}\n")

if __name__ == "__main__":
    main()
