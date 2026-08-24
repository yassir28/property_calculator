# Passau Mietspiegel data — usage notes

## Scope
Mietspiegel data applies to **long-term rentals only**, 25–150 m², non-price-bound housing.
It does **not** cover Ferienwohnungen/STR. Do not use it to justify Airbnb pricing.

## Formula
```
basismiete   = lookup(mietspiegel_basismiete_2026.csv, by size)          -> mietwert_eur_m2
zuschlag_pct = sum of all applicable rows in mietspiegel_zuschlaege_2026.csv
               (percentages are ADDITIVE, not compounded)
vergleichsmiete_eur_m2  = basismiete * (1 + zuschlag_pct / 100)
vergleichsmiete_eur_mo  = vergleichsmiete_eur_m2 * size
bruttorendite_pct       = vergleichsmiete_eur_mo * 12 / kaufpreis * 100
```
Treat the result as a range: apply ±17% (`mietspiegel_meta_2026.csv`, `zwei_drittel_spanne_pct`).

Worked example (84 m², Baujahr 1978, Vollsanierung 2018, Aufzug, Terrasse, Einbauküche, Zone B):
basismiete 7.76 → zuschlag +28% (Vollmod +11, Aufzug +7, Terrasse +6, Küche +4) −12% (Baujahr −5, Zone B −7)
→ net +16% → 9.00 €/m² → ×84 = **756 €/mo**.

## Zone lookup (mietspiegel_lagezonen_strassen_2026.csv)
Match `strasse` exactly, then check `hausnummer` falls in the listed range.
Some streets split by odd/even house number (`ungerade`/`gerade`) into different zones —
check the qualifier before assuming a match.

## Placeholder / incomplete files — how to fill
- `passau_properties.csv` — manual scrape (Immoscout24/Immowelt/Kleinanzeigen), one row per listing.
- `str_market_reference.csv` — key is `stadtteil` (Altstadt, Innstadt, etc.), NOT Mietspiegel zone
  A/B/C — tourist demand and legal rent zones don't map 1:1. Needs AirDNA/AllTheRooms or manual
  Airbnb listing sampling.
  **CAUTION:** AirDNA's default "Passau" market page can resolve to **Landkreis Passau** (the rural
  county) instead of **Stadt Passau** (the city) — check the selected market before logging a figure.
  Confirmed 2026-08-09: Stadt Passau scored higher on both axes (Market Score 86 vs. 69, Annual
  Revenue $20,060 vs. $15,783 despite fewer listings: 249 vs. 701) — city market looks stronger for
  STR than the surrounding county.
  **Also note:** AirDNA gates its trend charts (ADR, Occupancy, Booking Demand, Length of Stay,
  Supply Growth, RevPAR, Booking Lead Time) behind a "SAMPLE" watermark until upgrade — only the 4
  summary tiles (Market Score, Annual Revenue, Listings, YoY%) are real data. Don't extract
  seasonality/trend shape from the sample charts.
  **PRIMARY figure:** Annual Revenue ($20,060/yr for Stadt Passau) is a real market-wide average
  across all 249 listings, not paywalled. Divide by 365 for $/night ($54.96) — this already blends
  in occupancy, so it's the RevPAR-equivalent, not a fabricated ADR. Use this over the per-listing
  sample below unless/until the sample gets large enough to be more than a convenience sample.
  **Secondary/deprioritized:** individual listing pages show a real, unlocked "Average Daily Rate"
  tile. See `str_sample_listings_2026.csv` for raw per-listing samples (n=11 as of 2026-08-09) —
  keep adding rows if you want, but treat as supplementary color, not the reference figure, since
  it's whichever listings got opened, not a random sample.
- `seasonality_calendar.csv` — 12 rows (one per month): Uni Passau semester dates, Donau cruise
  season (Stadtwerke Passau), Europäische Wochen dates (ew-passau.de). Mechanical, no research needed
  beyond checking current-year dates.
- `regulatory_reference.csv` — Kurtaxe rate and Ferienwohnung registration need direct confirmation
  from Stadt Passau Tourismusamt/Ordnungsamt, not web search. Zweckentfremdung status (not enacted)
  is already confirmed but re-check periodically — it's a live political proposal.
- `gebaeude_due_diligence.csv` — per-building facts pulled from real documents (Sanierungsfahrplan,
  Energieausweis, Teilungserklärung, Eigentümerversammlung-Protokolle), keyed by `adresse` so it
  extends to future properties as their documents come in. This is where WEG decision history goes
  (rejected budgets, deferred votes, disclosed defects) — the kind of thing that changes a
  price-negotiation position but has no home in the Mietspiegel/STR files. Only add rows backed by
  an actual document; don't infer or extrapolate what a WEG "probably" decided.

Do not fill any of these with invented values — leave empty until sourced.
