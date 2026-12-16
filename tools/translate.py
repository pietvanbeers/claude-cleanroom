#!/usr/bin/env python3
"""
Name:    translate.py
Purpose: Replace real values (IPs, host names, etc.) with dummy values and put
         them back later. Runs on the host, never inside a container.
How:     private/translate.csv has two columns: real,dummy.
         scan    finds IPv4 addresses in private/raw/ and adds them to the table.
                 Each real /24 becomes a dummy /24 in 198.18.0.0/15, the last
                 number stays. Masks, 0.x, 127.x and multicast are left alone.
         encode  private/raw/  -> work/data/       (real becomes dummy)
         decode  work/output/  -> private/report/  (dummy becomes real)
         One pass, longest value first, whole values only (10.0.0.1 does not
         touch 10.0.0.10). File names are translated too. Case sensitive.
         decode also translates new addresses inside a known dummy /24.
         Everything is checked before anything is written. encode refuses when a
         real value (in any casing) or an untranslated address would remain in
         work/data/, decode when a dummy address would remain. --force writes
         anyway. encode removes the files of an earlier run that no longer have
         a source; it lists them in private/encoded.json.
         Binary and non UTF-8 files are reported and skipped, not copied.
         Refuses to write through a symlink, because work/ is writable from the
         container. Never prints values, only counts and file names.
Usage:   python3 tools/translate.py scan|encode|decode projects/<name> [--force]
Own rules: add lines to translate.csv, e.g. fw-customer-01,fw-a
Input:   private/translate.csv and private/raw/ or work/output/.
Output:  private/translate.csv, work/data/ or private/report/.
"""
import csv
import ipaddress
import json
import re
import sys
from pathlib import Path

IPV4 = re.compile(r"(?<![0-9])(?<![0-9]\.)(?:\d{1,3}\.){3}\d{1,3}(?![0-9])(?!\.[0-9])")
DUMMY_NET = ipaddress.ip_network("198.18.0.0/15")


def load(table: Path) -> dict[str, str]:
    pairs: dict[str, str] = {}
    with table.open(newline="", encoding="utf-8-sig") as handle:
        for number, row in enumerate(csv.reader(handle), 1):
            if not row or row == ["real", "dummy"]:
                continue
            if len(row) != 2 or not row[0] or not row[1]:
                sys.exit(f"translate.csv line {number}: expected 'real,dummy'")
            if row[0] in pairs or row[1] in pairs.values():
                sys.exit(f"translate.csv line {number}: duplicate value")
            pairs[row[0]] = row[1]
    if set(pairs) & set(pairs.values()):
        sys.exit("translate.csv: a value is listed both as real and as dummy")
    return pairs


def pattern(values, flags: int = 0) -> re.Pattern:
    """Whole values only. An address is bounded by digits, a name by letters and digits."""
    parts = []
    for value in sorted(values, key=len, reverse=True):
        edge = "0-9" if IPV4.fullmatch(value) else "A-Za-z0-9"
        parts.append(rf"(?<![{edge}]){re.escape(value)}(?![{edge}])")
    return re.compile(rf"(?<![0-9]\.)(?:{'|'.join(parts)})(?!\.[0-9])", flags)


def files(folder: Path):
    for path in sorted(folder.rglob("*")):
        ignored = path.name in (".gitkeep", ".DS_Store") or path.suffix == ".example"
        if path.is_file() and not path.is_symlink() and not ignored:
            yield path


def read_text(path: Path) -> str | None:
    data = path.read_bytes()
    if b"\0" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def addresses(text: str):
    for match in IPV4.findall(text):
        try:
            ip = ipaddress.ip_address(match)
        except ValueError:
            continue
        # Skip 0.x, loopback, multicast, masks (240+) and broadcast
        if not (match.startswith("0.") or ip.is_loopback or int(ip) >= int(ipaddress.ip_address("224.0.0.0"))):
            yield match


def scan(project: Path, table: Path) -> None:
    pairs = load(table)
    found = set()
    for path in files(project / "private" / "raw"):
        text = read_text(path)
        if text is None:
            print(f"Skipped (not text): {path.relative_to(project)}")
            continue
        found.update(addresses(text + " " + path.name))
    if any(ipaddress.ip_address(ip) in DUMMY_NET for ip in found - set(pairs.values())):
        sys.exit("raw/ already has addresses in 198.18.0.0/15, edit the table by hand.")

    # Existing lines decide which real /24 maps to which dummy /24
    nets = {}
    for real, dummy in pairs.items():
        if IPV4.fullmatch(real) and IPV4.fullmatch(dummy):
            nets[real.rsplit(".", 1)[0]] = dummy.rsplit(".", 1)[0]
    free = (f"198.{a}.{b}" for a in (18, 19) for b in range(256))
    free = (net for net in free if net not in {d.rsplit(".", 1)[0] for d in pairs.values()})

    new = []
    for ip in sorted(found - set(pairs) - set(pairs.values()), key=ipaddress.ip_address):
        net, host = ip.rsplit(".", 1)
        if net not in nets:
            nets[net] = next(free, None) or sys.exit("No free dummy subnets left.")
        new.append((ip, f"{nets[net]}.{host}"))

    with table.open("a", newline="", encoding="utf-8") as handle:
        if table.stat().st_size and not table.read_bytes().endswith(b"\n"):
            handle.write("\n")
        csv.writer(handle, lineterminator="\n").writerows(new)
    print(f"{len(new)} new addresses added to translate.csv")


def check_no_symlink(project: Path, destination: Path) -> None:
    for path in (destination, *destination.parents):
        if path == project:
            return
        if path.is_symlink():
            sys.exit(f"Refusing to use a symlink: {path.relative_to(project)}")


def new_dummies(pairs: dict[str, str], text: str) -> dict[str, str]:
    """dummy -> real for addresses that are not in the table but whose /24 is."""
    nets: dict[str, set[str]] = {}
    for dummy, real in pairs.items():
        if IPV4.fullmatch(dummy) and IPV4.fullmatch(real):
            nets.setdefault(dummy.rsplit(".", 1)[0], set()).add(real.rsplit(".", 1)[0])
    found = {}
    for ip in addresses(text):
        net, host = ip.rsplit(".", 1)
        # A dummy /24 that maps to two real ones is ambiguous, leave it
        if ip not in pairs and ipaddress.ip_address(ip) in DUMMY_NET and len(nets.get(net, ())) == 1:
            found[ip] = f"{next(iter(nets[net]))}.{host}"
    return found


def read_manifest(path: Path) -> list[str]:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []


def translate(project: Path, table: Path, direction: str, force: bool = False) -> None:
    pairs = load(table)
    if not pairs:
        sys.exit("translate.csv is empty, run scan first or add lines.")
    encode = direction == "encode"
    if encode:
        source, target = project / "private" / "raw", project / "work" / "data"
    else:
        pairs = {dummy: real for real, dummy in pairs.items()}
        source, target = project / "work" / "output", project / "private" / "report"
    check_no_symlink(project, source)
    check_no_symlink(project, target)

    sources, skipped = [], []
    for path in files(source):
        text = read_text(path)
        if text is None:
            skipped.append(path.relative_to(project))
            continue
        # A dummy value already in the source would make decoding unreliable
        if encode and pattern(pairs.values()).search(text):
            sys.exit(f"{path.relative_to(project)} already contains a dummy value, edit translate.csv.")
        sources.append((path.relative_to(source), text))

    if not encode:
        everything = "\n".join(f"{name.as_posix()}\n{text}" for name, text in sources)
        pairs |= new_dummies(pairs, everything)
    find = pattern(pairs)

    def swap(match):
        return pairs[match.group(0)]

    jobs, total = [], 0
    for relative, text in sources:
        name = Path(*(find.sub(swap, part) for part in relative.parts))
        text, count = find.subn(swap, text)
        jobs.append((target / name, text))
        total += count
    if len({destination for destination, _ in jobs}) != len(jobs):
        sys.exit("Two source files would get the same name, rename one.")

    manifest = project / "private" / "encoded.json"
    stale = []
    if encode:
        written = {destination for destination, _ in jobs}
        stale = [target / name for name in read_manifest(manifest) if target / name not in written]

    for destination in [*(d for d, _ in jobs), *stale]:
        check_no_symlink(project, destination.parent)
        check_no_symlink(project, destination)

    problems = []
    if encode:
        real = pattern(pairs, re.IGNORECASE)
        dummies = set(pairs.values())
        # What work/data/ will hold: the new files plus whatever else is there
        keep = {d for d, _ in jobs} | set(stale)
        others = [(path, read_text(path) or "") for path in files(target) if path not in keep]
        for destination, text in jobs + others:
            shown = destination.relative_to(project)
            whole = f"{destination.relative_to(target).as_posix()}\n{text}"
            if real.search(whole):
                problems.append(f"{shown}: a real value remains (check upper and lower case)")
            elif any(ip not in dummies for ip in addresses(whole)):
                problems.append(f"{shown}: an untranslated IP address remains, run scan first")
    else:
        for destination, text in jobs:
            if any(ipaddress.ip_address(ip) in DUMMY_NET for ip in addresses(text)):
                problems.append(f"{destination.relative_to(project)}: a dummy address has no real value")

    for path in skipped:
        print(f"Skipped (not text): {path}")
    for problem in problems:
        print(f"{'WARNING' if force else 'Problem'}: {problem}")
    if problems and not force:
        sys.exit("Nothing written. Fix this, or repeat with --force.")

    for path in stale:
        path.unlink(missing_ok=True)
    for destination, text in jobs:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(text.encode("utf-8"))
    if encode:
        names = sorted(d.relative_to(target).as_posix() for d, _ in jobs)
        manifest.write_text(json.dumps(names, indent=2) + "\n", encoding="utf-8")
        if stale:
            print(f"{len(stale)} files of an earlier run removed")

    print(f"{len(jobs)} files, {total} replacements -> {target.relative_to(project)}/")


def main() -> None:
    arguments = [a for a in sys.argv[1:] if a != "--force"]
    force = len(arguments) != len(sys.argv) - 1
    if len(arguments) not in (1, 2) or arguments[0] not in ("scan", "encode", "decode"):
        sys.exit("Usage: translate.py scan|encode|decode [project folder] [--force]")
    project = Path(arguments[1] if len(arguments) == 2 else ".").resolve()
    table = project / "private" / "translate.csv"
    if not table.is_file():
        sys.exit(f"No private/translate.csv in {project}")
    if arguments[0] == "scan":
        scan(project, table)
    else:
        translate(project, table, arguments[0], force)


if __name__ == "__main__":
    main()
