#!/usr/bin/env python3
"""
Append a scraped Passau property listing to passau_properties.csv, computing all
Mietspiegel-derived fields (zone lookup, basismiete lookup, zuschlag sum, vergleichsmiete,
bruttorendite) deterministically per the formula in README.md.

Usage:
    python3 add_property.py '<json>'
    python3 add_property.py --file listing.json

Input JSON schema (required keys marked *):
    strasse*            str   - street name, must match mietspiegel_lagezonen_strassen_2026.csv
    hausnummer          int   - house number, required unless `lagezone` is given directly
    lagezone            str   - "A"/"B"/"C", use when hausnummer is unknown but the zone was
                                confirmed some other way (e.g. by the agent). Skips the
                                hausnummer lookup. If both are given, hausnummer wins.
    price*              float - Kaufpreis EUR
    size*               float - Wohnflaeche m^2 (25-150, Mietspiegel scope)
    year_built*         int   - Baujahr
    additional_costs    float - Kaufnebenkosten EUR (default 0, will warn if omitted)
    condition           str   - free text
    financing_per_month float - optional
    actual_rent_eur_monat float - optional, Ist-Kaltmiete EUR/Monat. Used only when `size` is
                                outside the 25-150 m^2 Mietspiegel scope, to fill
                                bruttorendite_estimate (Ist-Miete-basiert) instead of the
                                Mietspiegel-derived bruttorendite_longterm, which is left
                                blank in that case.
    vollmodernisiert_seit2013  bool
    teilmodernisiert_seit2013  bool
    sanitaer_gehoben           bool
    einbaukueche               bool
    terrasse                   bool
    aufzug                     bool
    hochwertiger_boden         bool
    energieklasse_schlecht     bool  (F/G/H or >=200 kWh/m2a)
    teppich_unmodernisiert     bool
    rent_price_str_nightly    float - optional, informational only
    distance_altstadt_km      float - optional
    near_university           bool  - optional
    near_cruise_port          bool  - optional
    furnished                 bool  - optional
    parking                   bool  - optional
    balcony_or_garden         bool  - optional
    rentable_as_str           bool  - optional, informational only (not a legal determination)

Anything the script cannot determine (e.g. bruttorendite_str, which needs STR occupancy
data not yet sourced in str_market_reference.csv) is left blank rather than guessed.

Out-of-scope size (< 25 or > 150 m^2): the row is still appended. All Mietspiegel-derived
fields (mietspiegel_basismiete_eur_m2, mietspiegel_zuschlag_pct,
mietspiegel_vergleichsmiete_eur_monat, bruttorendite_longterm) are left blank rather than
extrapolated, per README ("Do not apply Mietspiegel to this property"). If
actual_rent_eur_monat was supplied, bruttorendite_estimate is computed from it instead —
this is an Ist-Miete-based figure, not a Mietspiegel estimate, and the two should not be
averaged together.
"""
import csv
import json
import re
import sys
from pathlib import Path

DIR = Path(__file__).parent
PROPERTIES_CSV = DIR / "passau_properties.csv"
BASISMIETE_CSV = DIR / "mietspiegel_basismiete_2026.csv"
ZUSCHLAEGE_CSV = DIR / "mietspiegel_zuschlaege_2026.csv"
LAGEZONEN_CSV = DIR / "mietspiegel_lagezonen_strassen_2026.csv"

FEATURE_TO_MERKMAL = {
    "vollmodernisiert_seit2013": "Vollsanierung Wohnung oder Gebaeude Baujahr vor 1990 seit 2013",
    "teilmodernisiert_seit2013": "Teilmodernisierung seit 2013 (mind. 3 Massnahmen)",
    "sanitaer_gehoben": "Sanitaerausstattung gehoben (mind. 3 Kriterien)",
    "einbaukueche": "Einbaukueche mind. 3 Elektrogeraete ohne Mietzuschlag",
    "terrasse": "Terrasse oder Dachterrasse",
    "aufzug": "Aufzug in Gebaeude mit weniger als 5 Stockwerken",
    "hochwertiger_boden": "Hochwertiger Boden Parkett/Dielen/Stein ueberwiegend",
    "energieklasse_schlecht": "Energiebedarfsklasse F/G/H oder >=200 kWh/m2a",
    "teppich_unmodernisiert": "Teppich/PVC/Linoleum-Boden unmodernisiert seit 2013",
}


def warn(msg):
    print(f"WARNING: {msg}", file=sys.stderr)


def load_zuschlaege():
    rows = []
    with open(ZUSCHLAEGE_CSV, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rows.append(row)
    return rows


def baujahr_bracket_pct(year_built, zuschlaege):
    brackets = [r for r in zuschlaege if r["kategorie"] == "Baujahr"]
    if year_built <= 1918:
        key = "bis 1918"
    elif year_built <= 1945:
        key = "1919-1945"
    elif year_built <= 1977:
        key = "1946-1977"
    elif year_built <= 1984:
        key = "1978-1984"
    elif year_built <= 1995:
        key = "1985-1995"
    elif year_built <= 2004:
        key = "1996-2004"
    elif year_built <= 2012:
        key = "2005-2012"
    elif year_built <= 2018:
        key = "2013-2018"
    elif year_built <= 2023:
        key = "2019-2023"
    else:
        warn(f"Baujahr {year_built} is newer than 2023, the newest Mietspiegel bracket. "
             "Using 2019-2023 (+24%) as a floor — verify manually.")
        key = "2019-2023"
    for r in brackets:
        if r["merkmal"] == key:
            return float(r["zu_abschlag_pct"])
    raise ValueError(f"Baujahr bracket '{key}' not found in {ZUSCHLAEGE_CSV.name}")


def zone_pct(zone, zuschlaege):
    for r in zuschlaege:
        if r["kategorie"] == "Lage" and r["merkmal"] == f"Zone {zone}":
            return float(r["zu_abschlag_pct"])
    raise ValueError(f"Zone '{zone}' not found in {ZUSCHLAEGE_CSV.name}")


def feature_pct(flags, zuschlaege):
    total = 0.0
    for key, merkmal in FEATURE_TO_MERKMAL.items():
        if flags.get(key):
            match = next((r for r in zuschlaege if r["merkmal"] == merkmal), None)
            if not match:
                raise ValueError(f"Merkmal '{merkmal}' not found in {ZUSCHLAEGE_CSV.name}")
            total += float(match["zu_abschlag_pct"])
    return total


def basismiete_for_size(size):
    if not (25 <= size <= 150):
        raise ValueError(
            f"size={size} m^2 is outside Mietspiegel scope (25-150 m^2). "
            "Do not apply Mietspiegel to this property."
        )
    with open(BASISMIETE_CSV, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if float(row["wohnflaeche_von"]) <= size <= float(row["wohnflaeche_bis"]):
                return float(row["mietwert_eur_m2"])
    raise ValueError(f"No basismiete row matched size={size}")


def parse_hausnummer_range(spec, hausnummer):
    """spec examples: '2-69', '1-11, 6-64', '1-77 (ungerade)', '2-34 (gerade)', '16'"""
    parity = None
    if "(ungerade)" in spec:
        parity = "odd"
        spec = spec.replace("(ungerade)", "")
    elif "(gerade)" in spec:
        parity = "even"
        spec = spec.replace("(gerade)", "")
    if parity == "odd" and hausnummer % 2 == 0:
        return False
    if parity == "even" and hausnummer % 2 == 1:
        return False
    for chunk in spec.split(","):
        chunk = chunk.strip()
        m = re.match(r"^(\d+)\s*-\s*(\d+)$", chunk)
        if m:
            lo, hi = int(m.group(1)), int(m.group(2))
            if lo <= hausnummer <= hi:
                return True
        elif chunk.isdigit():
            if int(chunk) == hausnummer:
                return True
    return False


def lookup_zone(strasse, hausnummer):
    matches = []
    with open(LAGEZONEN_CSV, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["strasse"].strip().lower() == strasse.strip().lower():
                if parse_hausnummer_range(row["hausnummern"], hausnummer):
                    matches.append(row["zone"])
    if not matches:
        raise ValueError(
            f"No zone match for '{strasse}' {hausnummer} in {LAGEZONEN_CSV.name}. "
            "Check spelling / house number range manually."
        )
    if len(set(matches)) > 1:
        raise ValueError(f"Ambiguous zone matches for '{strasse}' {hausnummer}: {matches}")
    return matches[0]


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    if sys.argv[1] == "--file":
        data = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    else:
        data = json.loads(sys.argv[1])

    required = ["strasse", "price", "size", "year_built"]
    missing = [k for k in required if k not in data]
    if missing:
        print(f"ERROR: missing required fields: {missing}", file=sys.stderr)
        sys.exit(1)
    if "hausnummer" not in data and "lagezone" not in data:
        print("ERROR: need either hausnummer (for zone lookup) or lagezone (direct)",
              file=sys.stderr)
        sys.exit(1)

    zuschlaege = load_zuschlaege()

    strasse = data["strasse"]
    hausnummer = int(data["hausnummer"]) if "hausnummer" in data else None
    price = float(data["price"])
    size = float(data["size"])
    year_built = int(data["year_built"])
    additional_costs = float(data.get("additional_costs", 0) or 0)
    if "additional_costs" not in data:
        warn("additional_costs not provided, defaulting to 0 — Bruttorendite will be "
             "optimistic. Bavaria Kaufnebenkosten typically ~10-11% of price.")

    if hausnummer is not None:
        zone = lookup_zone(strasse, hausnummer)
    else:
        zone = data["lagezone"]
        warn(f"hausnummer not provided — using lagezone '{zone}' as given, unverified "
             "against mietspiegel_lagezonen_strassen_2026.csv.")

    total_costs = round(price + additional_costs, 2)
    additional_costs_percentage = (
        round(additional_costs / price * 100, 2) if price else 0
    )
    price_per_m2 = round(price / size, 2)

    basismiete = ""
    zuschlag_pct = ""
    vergleichsmiete_eur_monat = ""
    bruttorendite_longterm = ""
    bruttorendite_estimate = ""
    try:
        basismiete = basismiete_for_size(size)
        zuschlag_pct = (
            baujahr_bracket_pct(year_built, zuschlaege)
            + zone_pct(zone, zuschlaege)
            + feature_pct(data, zuschlaege)
        )
        vergleichsmiete_eur_m2 = round(basismiete * (1 + zuschlag_pct / 100), 2)
        vergleichsmiete_eur_monat = round(vergleichsmiete_eur_m2 * size, 2)
        bruttorendite_longterm = round(
            vergleichsmiete_eur_monat * 12 / total_costs * 100, 2
        )
    except ValueError as e:
        if "outside Mietspiegel scope" not in str(e):
            raise
        warn(f"{e} Mietspiegel fields left blank.")
        actual_rent = data.get("actual_rent_eur_monat")
        if actual_rent:
            bruttorendite_estimate = round(
                float(actual_rent) * 12 / total_costs * 100, 2
            )
        else:
            warn("No actual_rent_eur_monat given either — bruttorendite_estimate left "
                 "blank too. Provide it once the Ist-Miete is known.")

    if year_built <= 1918:
        baujahresklasse = "bis 1918"
    elif year_built <= 1945:
        baujahresklasse = "1919-1945"
    elif year_built <= 1977:
        baujahresklasse = "1946-1977"
    elif year_built <= 1984:
        baujahresklasse = "1978-1984"
    elif year_built <= 1995:
        baujahresklasse = "1985-1995"
    elif year_built <= 2004:
        baujahresklasse = "1996-2004"
    elif year_built <= 2012:
        baujahresklasse = "2005-2012"
    elif year_built <= 2018:
        baujahresklasse = "2013-2018"
    else:
        baujahresklasse = "2019-2023"

    row = {
        "strasse": strasse,
        "hausnummer": hausnummer,
        "lagezone": zone,
        "price": price,
        "additional_costs": additional_costs,
        "total_costs": total_costs,
        "additional_costs_percentage": additional_costs_percentage,
        "size": size,
        "price_per_m2": price_per_m2,
        "year_built": year_built,
        "baujahresklasse": baujahresklasse,
        "condition": data.get("condition", ""),
        "vollmodernisiert_seit2013": data.get("vollmodernisiert_seit2013", False),
        "teilmodernisiert_seit2013": data.get("teilmodernisiert_seit2013", False),
        "financing_per_month": data.get("financing_per_month", ""),
        "mietspiegel_basismiete_eur_m2": basismiete,
        "mietspiegel_zuschlag_pct": zuschlag_pct,
        "mietspiegel_vergleichsmiete_eur_monat": vergleichsmiete_eur_monat,
        "rent_price_str_nightly": data.get("rent_price_str_nightly", ""),
        "distance_altstadt_km": data.get("distance_altstadt_km", ""),
        "near_university": data.get("near_university", ""),
        "near_cruise_port": data.get("near_cruise_port", ""),
        "furnished": data.get("furnished", ""),
        "parking": data.get("parking", ""),
        "balcony_or_garden": data.get("balcony_or_garden", ""),
        "rentable_as_str": data.get("rentable_as_str", ""),
        "bruttorendite_longterm": bruttorendite_longterm,
        "bruttorendite_str": "",  # needs STR occupancy data not yet sourced
        "bruttorendite_estimate": bruttorendite_estimate,
    }

    with open(PROPERTIES_CSV, encoding="utf-8") as f:
        fieldnames = next(csv.reader(f))

    file_exists_with_rows = PROPERTIES_CSV.stat().st_size > len(",".join(fieldnames)) + 2
    with open(PROPERTIES_CSV, "a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writerow(row)

    rendite_str = (
        f"Bruttorendite {bruttorendite_longterm}%" if bruttorendite_longterm != ""
        else f"Bruttorendite estimate (Ist-Miete) {bruttorendite_estimate}%" if bruttorendite_estimate != ""
        else "Bruttorendite n/a (no Mietspiegel, no actual_rent_eur_monat)"
    )
    print(f"Appended: {strasse} {hausnummer or '?'} | zone {zone} | "
          f"{size}m2 @ {price_per_m2}EUR/m2 | Vergleichsmiete {vergleichsmiete_eur_monat or 'n/a'}EUR/mo | "
          f"{rendite_str}")


if __name__ == "__main__":
    main()
