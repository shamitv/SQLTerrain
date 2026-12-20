# Historical calibration

Alder House is fictional. Its Northeast stores and nationwide web shop use national series as proxies for demand, seasonality, price changes and the transition to online shopping. Compare **rates and shares**. The simulated retailer's dollar totals depend on its size, openings, acquisition and traffic setting.

## Frozen observations

The [market snapshot](market.csv) contains unadjusted observations from January 2002 through December 2025, retrieved from FRED at the Federal Reserve Bank of St. Louis on December 20, 2026. The build manifest pins the file digest. Generating or auditing a database requires no downloads. Revised source data would need a new snapshot and recalibration.

| Series and source | Frequency and units | Use |
| --- | --- | --- |
| U.S. Census Bureau, [MRTSSM442USN](https://fred.stlouisfed.org/series/MRTSSM442USN) | 288 monthly observations, millions of nominal US dollars | Furniture and home furnishings retail sales growth and monthly mix |
| U.S. Bureau of Labor Statistics, [CUUR0000SAH3](https://fred.stlouisfed.org/series/CUUR0000SAH3) | 287 monthly observations, index with 1982–84 equal to 100 | Urban household furnishings and operations prices, December to December |
| U.S. Census Bureau, [ECOMPCTNSA](https://fred.stlouisfed.org/series/ECOMPCTNSA) | 96 quarterly observations, percent of US retail sales | Online share of sales |

October 2025 CPI is missing. Its cell remains empty. The price benchmark uses December observations only, with no need to interpolate that month. Online observations appear in the first month of each quarter. The two trailing blanks represent quarterly frequency.

These series cover different populations. The sales series includes furniture and changes in the national store population. CPI includes household operations. The web series covers retail broadly and defines e-commerce by how the purchase was arranged. The simulation recognizes sales when goods leave stock. Timing near quarter boundaries can therefore differ. A passing audit establishes agreement with selected aggregate targets, with no claim of representing an individual retailer or the distribution of shopping behavior within a market.

## Reconstruct revenue

The [audit](../../../tools/simulation/calibration.py) reads loaded business tables in one snapshot. SQLite stores cents and PostgreSQL stores decimals. The audit converts both to integer cents before aggregation. It groups store sales by the local trading date and converts fulfillment and refund timestamps to America/New_York.

- **Stores.** Sum settled tenders less change. Subtract sales tax once. Aggregate tender and tax streams separately to avoid multiplying amounts on split receipts. Count purchases from receipt headers. This measure works across the June 2016 till change and when a discount allocation is missing.
- **Web.** Allocate each order line's net merchandise amount by units shipped or collected. A reservation alone contributes nothing. For split fulfillment, calculate cumulative value in cents at each month end, dropping fractional cents, then take differences. The last fulfilled unit absorbs any rounding remainder. Count the order once, in the quarter of first fulfillment.
- **Returns.** Deduct each refund's linked sales returns journal debit net of credits in the refund month. The original store or web order determines the channel, including for web purchases returned in a store. The journal separates merchandise from refunded tax. A refund with missing journal evidence or multiple original channels or stores fails the audit because a refund-level amount cannot establish the allocation.

## Evaluate the standard profiles

The 2002 records provide the base year. The audit compares every eligible period individually. Tolerances are inclusive, in **percentage points**, before rounding the report to six decimal places. A missing denominator or a sample below the stated floor cannot pass. Both standard profiles use the same limits. Smoke and pilot runs exercise the records and checks at lower volume and do not establish calibration.

| Measure | Calculation | Minimum sample | Tolerance |
| --- | --- | --- | --- |
| Comparable store growth, 2003–25 | Change in annual net sales as a percent of prior-year net sales for the same stores, compared with the change in annual sums of MRTSSM442USN | 20,000 receipts in each year of the pair | ±2 |
| Monthly share, 2003–25 | Each month's net sales divided by that year's net sales for the same comparable cohort, compared with that month's share of annual MRTSSM442USN | Same annual pair | ±1 |
| Matched basket, 2003–25 | Prior-year spend-weighted change in regular December prices, compared with December growth in CUUR0000SAH3 | 80% of prior-year gross store spend covered | ±2 |
| Web dollar share, 2012–25 | Net web merchandise divided by combined net merchandise from all stores and web, compared with ECOMPCTNSA for each quarter | 5,000 purchases across both channels in the quarter | ±1.5 |

**Comparable stores.** Include stores open by January 1 of the prior year and still operating through December 31 of the current year. Each store must have a calendar record for every day of both years. Scheduled closures and temporary disruptions remain in scope. This keeps the 2018 acquisition out of the 2017–18 comparison. The acquired stores enter the 2018–19 pair if present throughout both years.

**Growth bridge.** In `diagnostics.growth_bridge`, the change in consolidated net cents equals the sum of five contributions. These are comparable stores, new openings, acquired stores identified by regional registers, exits or other partial-year comparisons, and web. Each group contributes current sales less prior sales. A midyear opening contributes to new stores in its first year and to partial years the next year. Web includes the 2011 launch, which is excluded from quarterly share testing. The residual must be zero. The annual chain growth rate uses prior consolidated sales as its denominator and has no target.

**Matched prices.** Use one distinct regular list price per SKU from store price books effective at each December 31. End dates are exclusive. Exclude retired products and flag conflicting prices across stores. For gross spend before discounts, take the original chain's recorded line amount before June 1, 2016. For later and regional records, add the observed discount back to the net amount. Match source articles to SKUs at the sale date. Unmapped items and items missing either December price remain in total spend but receive no weight in the price comparison. Weight each matched SKU's percentage price change by its prior-year gross store spend divided by total matched spend. Reset weights for each annual comparison. This avoids counting a widely listed product once per price book.

## Inspect evidence

The [release procedure](release.md) describes how to produce reports. Under `audit.calibration`, inspect `metrics` for each observed value, target, signed error and sample sufficiency. The diagnostics distinguish inadequate volume, missing calendar days, ambiguous prices and unallocated refunds. A failed point can reflect an insufficient sample even if its observed percentage is close to the target.

The separate `observed_inventory` helper reports units per observed store-day and per observed SKU-day. It includes explicit zero balances and excludes absent snapshots. Coverage widens through time. Comparing levels without inspecting both denominators can confuse a broader feed with higher inventory.
