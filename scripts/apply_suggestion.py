"""Put an approved suggestion form into the lists.

The form text is written by strangers, so it is only ever treated as plain text.
Writes a reply for the suggestion to the file named on the command line.
"""
import json
import os
import re
import sys
from pathlib import Path

from common import ROOT, check, load, save

ADD_BRAND, ADD_SPOOL, CORRECT = "Add a new brand", "Add a spool size", "Correct something already listed"
SPOOL_LABELS = {
    "Outside diameter (mm)": "od_mm", "Hub hole diameter (mm)": "id_mm", "Width (mm)": "width_mm",
    "Empty spool weight (g)": "empty_g",
}
NUMBER = re.compile(r"~?\d{1,4}(\.\d{1,2})?([–-]\d{1,4}(\.\d{1,2})?)?")


class Problem(Exception):
    pass


def clean(text, limit=300):
    text = "".join(c if c.isprintable() else " " for c in text)
    text = " ".join(text.split())
    # A leading = + - @ could run as a formula when the file is opened in Excel.
    text = text.lstrip("=+-@ ")
    if len(text) > limit:
        raise Problem(f"One of the answers is longer than {limit} characters.")
    return text


def parse(body):
    parts = re.split(r"^### (.+?)\s*$", body.replace("\r\n", "\n"), flags=re.M)
    answers = {}
    for label, value in zip(parts[1::2], parts[2::2]):
        value = value.strip()
        # Keep the first copy, so text typed into a later box cannot replace an earlier answer.
        answers.setdefault(label.strip(), "" if value == "_No response_" else value)
    return answers


def apply(body, root=ROOT):
    a = parse(body)
    kind = a.get("What is this?", "")
    brand = clean(a.get("Brand", ""), 60)
    if not brand:
        raise Problem("The brand name is missing.")
    makers, spools = load("manufacturers", root), load("spools", root)
    countries = {c["country"].casefold(): c["country"] for c in load("countries", root)}
    maker = next((m for m in makers if m["brand"].casefold() == brand.casefold()), None)

    country = clean(a.get("Country", ""), 60)
    if country:
        if country.casefold() not in countries:
            raise Problem(f"'{country}' is not in countries.csv yet. Add the country there first, then approve again.")
        country = countries[country.casefold()]
    maker_notes = clean(a.get("About the brand", ""))
    product = clean(a.get("Filament or spool type", ""), 60)
    sizes = {}
    for label, key in SPOOL_LABELS.items():
        value = re.sub(r"\s*(mm|g)$", "", clean(a.get(label, ""), 20))
        if value and not NUMBER.fullmatch(value):
            raise Problem(f"'{label}' should be a number, such as 200 or ~200.")
        sizes[key] = value
    spool = {
        "brand": maker["brand"] if maker else brand, "product": product,
        "filament_weight": clean(a.get("Filament weight", ""), 20), **sizes,
        "spool_material": clean(a.get("Spool material", ""), 30),
        "source": {"I measured it": "CM", "Manufacturer's website or packaging": "MF"}.get(a.get("Where is this from?", ""), ""),
        "notes": clean(a.get("Spool notes", "")),
    }
    has_spool = any(v for k, v in spool.items() if k not in ("brand", "source"))
    old = next((s for s in spools if (s["brand"].casefold(), s["product"].casefold())
                == (brand.casefold(), product.casefold())), None)
    done = []

    if kind == ADD_BRAND:
        if maker:
            raise Problem(f"{maker['brand']} is already listed.")
        if not country:
            raise Problem("A new brand needs a country.")
        makers.append({"brand": brand, "country": country, "notes": maker_notes})
        done.append("added the brand")
    if kind == ADD_SPOOL or (kind == ADD_BRAND and has_spool):
        if not product or not sizes["od_mm"]:
            raise Problem("A spool needs at least a filament or spool type and an outside diameter.")
        if old:
            raise Problem("That spool is already listed. Use 'Correct something already listed' instead.")
        spools.append(spool)
        done.append("added the spool size")
    if kind == CORRECT:
        if country or maker_notes:
            if not maker:
                raise Problem(f"No brand called '{brand}' is listed. The name has to match the list.")
            maker["country"] = country or maker["country"]
            maker["notes"] = maker_notes or maker["notes"]
            done.append("corrected the brand")
        if has_spool:
            if not old:
                raise Problem("No spool with that brand and type is listed. Both have to match the list.")
            changes = {k: v for k, v in spool.items() if v and k not in ("brand", "product", "source")}
            if changes:
                old.update(changes)
                old["source"] = "/".join(dict.fromkeys(filter(None, [*old["source"].split("/"), spool["source"]])))
                done.append("corrected the spool size")
    if not done:
        raise Problem("There was nothing to change in this suggestion.")
    save("manufacturers", makers, root)
    save("spools", spools, root)
    check(root)
    return " and ".join(done)


if __name__ == "__main__":
    reply = Path(sys.argv[1])
    with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as f:
        issue = json.load(f)["issue"]
    try:
        result = apply(issue["body"] or "")
    except (Problem, ValueError) as e:
        # Quoted as code so nothing typed in the form is treated as formatting or a mention.
        reply.write_text("This could not be added automatically:\n\n```text\n" + str(e).replace("`", "'") +
                         "\n```\n\nFix the suggestion and add the **approved** label again, or edit the files in `data` by hand.\n",
                         encoding="utf-8")
        sys.exit(1)
    reply.write_text(f"Approved, thank you. I {result}. The page and PDFs are up to date.\n", encoding="utf-8")