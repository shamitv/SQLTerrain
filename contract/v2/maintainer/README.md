# Alder House retail simulation

**Development version 2.0.0** generates a retail history from January 2002 through December 2025. Release 1.2.0 remains the verified benchmark release. The [roadmap](../../../docs/plans/warehouse-implementation/README.md#simulation-roadmap) tracks the remaining verification work. The [release procedure](release.md) distinguishes a pipeline rehearsal from an accepted release.

The business has Northeast stores, an acquired regional chain and a distribution center. Its web shop opens in 2011 and reaches all 50 states and Washington, DC in 2013. A shopper can visit several times, move, buy a gift for a different household, collect a web order at one branch and return it at another. Products have suppliers, regular prices, campaigns and periods of availability. Each purchase consumes units that first had to arrive.

## Run the pilot

Run these commands from the repository root with Python 3.11 or later, SQLite 3.37 or later and America/New_York time zone data. Each command writes to a new path. Keep the working directory for inspection.

```sh
work=$(mktemp -d)
python3 -m tools.generate_warehouse --catalog-version 2.0.0 --preset pilot \
  --profile small --seed 2002 --variant v01 --output-dir "$work/bundle"
python3 -m tools.load_warehouse load --bundle "$work/bundle" \
  --sqlite "$work/store.sqlite" --report "$work/load.json"
python3 -m tools.simulation.audit --bundle "$work/bundle" \
  --sqlite "$work/store.sqlite" --report "$work/audit.json"
```

Look for `audit.purchase`. A customer ordered two Indigo Harbor Stripe cotton tea towels on May 25, 2023. Store 1000 handed over both the next day. May web merchandise was $20. The June 5 return at store 1001 put one unit back into stock and reversed $10 after the May close. A separate clearing record supports the refund. An older uncollected order illustrates why a reservation alone does not establish a sale.

The pilot runs two selling sites in May and June 2023. It also includes the historical regression observations, master data, distribution center and accounting periods. Its statistical checks intentionally report insufficient samples. Use the [kettle tutorial](../tutorial/README.md) for the earlier till transition.

## Select the size

Use the same commands with the desired preset and profile in a fresh directory. The older catalog default remains unchanged, so specify `--catalog-version 2.0.0`. The [settings file](profiles.json) lists cohort counts, product and customer counts, suppliers, local range size and baseline sales inputs.

| Preset and profile | Stores at end | Catalog SKUs | Suppliers | Customer records | Baseline per store per month |
| --- | ---: | ---: | ---: | ---: | ---: |
| smoke small | 6 | 51 | 8 | 240 | $420 |
| smoke full | 7 | 75 | 10 | 480 | $610 |
| standard small | 9 | 180 | 24 | 12,000 | $36,000 |
| standard full | 120 | 6,000 | 240 | 150,000 | $48,000 |

These are simulation parameters. The monthly amount provides a nominal 2002 demand baseline before store, seasonal and market factors. Actual transaction counts and revenue vary. Small and full standard are candidate operating sizes. Use smoke for routine integration. A standard full history can require substantial disk, memory and processing time.

- `--scale 150` sets forecast demand to 150% of the selected baseline. Holds, replenishment, supply constraints and returns still apply. The percentage must be a positive integer. Lowering demand can remove evidence in short windows and make a sample statistically inconclusive.
- `--seed` controls stable entity and event draws. The reference seed is 2002. The variants `v01` and `v02` share the same ordinary population at any given seed. Count that population once in statistical tests.
- The input manifest includes the seed, generator version, variant, resolved settings, time zone data and content digests. Generation runs offline. The private event queue uses the disposable SQLite sort database and reads 256 events at a time in local-day, instant and sequence order. An interrupted build restarts from its seed. Publication follows validation of sorted keys, hashes and references.
- Use `python3 -m tools.simulation.schema --check` to compare the checked-in catalog to its renderer. Run `python3 -m unittest discover -s tests` for local tests. Set `WAREHOUSE_TEST_POSTGRES=1` with libpq pointing at a dedicated PostgreSQL test database for both engines.

## Measure the business

The [calibration guide](calibration.md) defines comparable-store growth, monthly mix, December prices and online share. The source series approximate a wider national market. A trial runs the same decisions and writes the subset of records needed to measure the targets. This avoids staging a complete warehouse while tuning inputs. The release gate repeats the calculations against each loaded database and every restore.

```sh
python3 -m tools.simulation.trial --profile small --seed 2002 --output "$work/calibration.json"
```

In a loaded audit, inspect `distributions`, `customers`, `inventory`, `finance` and `calibration.diagnostics`. A verified build must meet each sample floor and each tolerance. The [rehearsal notes](verification.md) distinguish measured results from open work.

## How transactions arise

1. Each store follows Eastern local hours, holidays, openings and temporary closures. Market demand varies by year and month. Daily weights include weekday effects, campaign seasons and gamma variation. Poisson visits use the store's prior basket estimate and remaining forecast. A daily limit bounds positive carryover. Closed days have no store receipts. The web shop can take orders on closed days.
2. A buyer reviews stock, open quantities, case packs and recent consumption. Supplier promises precede the actual delay draw. Partial receipts create separate lots, invoice matches and payments. Counts sometimes require a hold and recount. Branches with no free units can request transfers. Sales, parcel fulfillment and collection consume lots in receipt order.
3. The local range, departmental affinity, promotions, popularity, price and stock influence a basket. A missing item can be replaced or the visit can end without a receipt. The stock ledger records physical movements. A hold reduces sellable units. Availability never includes a future delivery.
4. Store receipts use the original source's amount convention. Cash, change, split tenders and grouped bank deposits are independent of merchandise. A web order can ship from several sites or be held for pickup. Charges occur after complete handover. Merchandise posts per shipment or collection. Settlement can still be pending at the cutoff.
5. A return points back to the original line. Receiving location and selling channel can differ. Condition determines whether the unit reenters stock. Refund instruction, journal, bank confirmation and closed period each have a distinct meaning.

Alder House uses a simplified 8% store tax and merchandise-only web charges. It models single-line web baskets, local service bands, a lead-time model and synthetic carrier schedules. These choices support reconciliation and are unsuitable for jurisdictional tax calculations or precise route planning. The model does not record every abandoned visit. The largest real-time queues and final archive sizes still need measurement on the standard full profile.

## Creative content and privacy

The [approved files](content/approved.json) identify the creative model, prompt and content digests. The model supplied fictional names, product copy, brands, campaigns and streets. Family rules determine allowable materials, dimensions, finishes, prices, introduction dates and supplier capabilities. The generator alone assigns identifiers, dates, quantities and amounts.

Use `python3 -m tools.simulation.content --prompt` to print the request for new candidates. Use `python3 -m tools.simulation.content --check path/to/candidate.json` for structural review, then inspect each family and era before approving a new version. Never send order histories or worked answers to the creative model. A candidate file does not replace approved content.

The [people source notes](people/README.md) describe aggregate names, the postal subset and its attribution. The [HUD–USPS crosswalk](https://www.huduser.gov/portal/datasets/usps_crosswalk.html) maps ZIPs to Census geographies and changes geographic bases over time. For printable city, state and ZIP combinations, this version uses an attributed GeoNames snapshot. No identified customer data was imported. A fictional address can coincide with a real one.

Keep scenario observations, prompts, input manifests and these [maintainer checks](discovery.md) separate from [analyst documentation](../analyst/README.md). Benchmark teams control their own questions, runs and scoring.
