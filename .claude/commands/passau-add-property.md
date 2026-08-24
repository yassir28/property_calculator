---
description: Parse a scraped Passau listing and append it to passau_properties.csv with Mietspiegel calcs
---

The user will paste raw scraped text for one or more Passau property listings (from
Immoscout24, Immowelt, Kleinanzeigen, etc.) after this command.

## Your job

1. **Extract, don't compute.** Pull these fields from the pasted text into a JSON object per
   listing. Do NOT calculate zone, basismiete, zuschlag, vergleichsmiete, or rendite yourself —
   the script does that deterministically.

   Required: `strasse`, `hausnummer`, `price`, `size`, `year_built`
   Optional: `additional_costs`, `condition`, `financing_per_month`,
   `vollmodernisiert_seit2013`, `teilmodernisiert_seit2013`, `sanitaer_gehoben`,
   `einbaukueche`, `terrasse`, `aufzug`, `hochwertiger_boden`, `energieklasse_schlecht`,
   `teppich_unmodernisiert`, `rent_price_str_nightly`, `distance_altstadt_km`,
   `near_university`, `near_cruise_port`, `furnished`, `parking`, `balcony_or_garden`,
   `rentable_as_str`

   If a field is genuinely absent from the text, omit the key — don't guess a value.
   If `strasse` doesn't match the listing text exactly (abbreviations, missing umlauts),
   normalize it to match `mietspiegel_lagezonen_strassen_2026.csv` spelling before calling
   the script; if you can't find a plausible match, flag it to the user instead of guessing.

2. **Call the script per listing**, from `data-analysis-passau/`:
   ```
   python3 add_property.py '<json>'
   ```

3. **Report** the script's output line per listing (it already shows zone, size, price/m²,
   Vergleichsmiete, Bruttorendite). If the script errors (ambiguous zone, size out of
   25-150m² scope, unknown street), show the error and ask the user to resolve it — don't
   route around it.

4. If multiple listings were pasted, process each independently; one bad listing shouldn't
   block the others.

Read `data-analysis-passau/README.md` first if you need the formula/scope refresher.
