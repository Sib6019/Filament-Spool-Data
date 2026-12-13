"""Shared helpers for reading and writing the lists in data/."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIELDS = {
    "manufacturers": ["brand", "country", "notes"],
    "spools": ["brand", "product", "filament_weight", "od_mm", "id_mm",
               "width_mm", "empty_g", "spool_material", "source", "notes"],
    "countries": ["country", "iso", "estimated_brands", "facts"],
    "fit_limits": ["system", "od_mm", "width_mm", "id_notes", "cardboard_spools"],
    "quick_reference": ["category", "od", "id", "notes"],
}


def load(name, root=ROOT):
    path = Path(root) / "data" / f"{name}.csv"
    # utf-8-sig: Excel adds a marker at the start of files it saves.
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != FIELDS[name]:
            raise ValueError(f"{path.name}: the column headings changed. Expected {FIELDS[name]}")
        rows = []
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"{path.name}, line {reader.line_num}: wrong number of columns")
            rows.append({k: v.strip() for k, v in row.items()})
    return rows


def save(name, rows, root=ROOT):
    if name in ("manufacturers", "spools"):
        rows = sorted(rows, key=lambda r: r["brand"].casefold())
    with open(Path(root) / "data" / f"{name}.csv", "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, FIELDS[name], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def check(root=ROOT):
    """Load every list and return them, or raise ValueError describing the problems."""
    data = {name: load(name, root) for name in FIELDS}
    problems = []
    countries = {c["country"] for c in data["countries"]}
    seen = set()
    for m in data["manufacturers"]:
        key = m["brand"].casefold()
        if not key:
            problems.append("manufacturers.csv: a row has no brand name")
        elif key in seen:
            problems.append(f"manufacturers.csv: {m['brand']} is listed twice")
        seen.add(key)
        if m["country"] not in countries:
            problems.append(f"manufacturers.csv: {m['brand']}: country '{m['country']}' is not in countries.csv")
    seen = set()
    for s in data["spools"]:
        key = (s["brand"].casefold(), s["product"].casefold())
        if not all(key):
            problems.append("spools.csv: a row has no brand or product")
        elif key in seen:
            problems.append(f"spools.csv: {s['brand']} / {s['product']} is listed twice")
        seen.add(key)
    if problems:
        raise ValueError("\n".join(problems))
    return data