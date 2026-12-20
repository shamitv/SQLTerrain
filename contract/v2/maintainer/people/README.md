# People and postal inputs

These files contain aggregate name frequencies and public localities. No record of a person, customer, street address or purchase was imported. The generator combines names independently and uses the reserved `.example` domain. A coincidental match with a real person or address is possible. Do not treat the addresses as deliverable.

## Postal localities

The 239 rows in `localities.csv` are a hand-selected subset of the [GeoNames US postal export](https://download.geonames.org/export/zip/US.zip) by [GeoNames](https://www.geonames.org/), dated December 19, 2026. The source carries the [CC BY 4.0 license](https://creativecommons.org/licenses/by/4.0/). Preserve attribution in distributed data guides. The subset contains postal code, place name and state abbreviation from columns 2, 3 and 5 of `US.txt`. The exact ZIP archive has SHA-256 `60149dd314d24266293947aca3d9a10138e474b35e9206599bee1e2cd23b214a`. GeoNames refreshes the public URL. Use the checked-in extract for rebuilds.

The list includes the 50 states and Washington, DC. It favors Northeast store markets. Sales to other states reflect the selected destinations and Alder House's rollout assumptions. This snapshot approximates the entire history. It cannot establish that a ZIP was in use in a given year or verify an individual address. Keep ZIPs as five characters. Street names come from the approved fictional catalog. Numbers, apartment units and moves depend on the household and seed.

## Name weights

The [US Census Bureau's name files](https://www.census.gov/topics/population/genealogy/data.html) report aggregate frequencies. The following SHA-256 values identify the input downloads.

| Source | SHA-256 |
| --- | --- |
| [1990 female first names](https://www2.census.gov/topics/genealogy/1990surnames/dist.female.first) | `bd2f310fc4e5d5e5ea122c9d4342c9821145823118eb20db1647f305ec77b358` |
| [1990 male first names](https://www2.census.gov/topics/genealogy/1990surnames/dist.male.first) | `0a5078ef6effe3b483d15b0f7f95047662126c9bfb624ecd5e5b978fc0f2470b` |
| [2010 surname frequencies](https://www2.census.gov/topics/genealogy/2010surnames/names.zip) | `117c41cb4668727b7627b2845b6df3f83eb2a22a1813f42c0ff4bdcab86de135` |

For `given.csv`, sum the reported percentages for the same alphabetic given name across both files using thousandths of a percent. The resulting 5,163 names are sorted alphabetically. Each source contributes its published frequencies. The generator assigns no gender to the shopper.

For `family.csv`, use the first 8,192 surnames in `Names_2010Census.csv` in source order, retaining name and count. Omit Sample and Null to avoid confusion with placeholder values. Render names in title case with capitalization for Mc and selected apostrophes for O' surnames. The resulting 8,190 surname weights are the reported counts. Both draws normalize within their retained lists. The lists favor common spellings and provide a broad pool of less common ones. They approximate the retailer's customers without claiming to reproduce a specific year's demographics.

## First names over time

The standard profiles also use [SSA national first-name counts](https://www.ssa.gov/oact/babynames/limits.html) from Hadley Wickham's [babynames 1.0.1](https://cran.r-project.org/package=babynames) under [CC0](https://creativecommons.org/publicdomain/zero/1.0/). The [CRAN source archive](https://cran.r-project.org/src/contrib/babynames_1.0.1.tar.gz) has SHA-256 `70d8841a8dcd6e05ca9bd4935404352661c418342aa3f40bf8926366a96997bd`. It supplies the historical snapshot used here. The [SSA source notes](https://www.ssa.gov/oact/babynames/background.html) explain the coverage of US births with recorded Social Security applications. The counts combine names that differ only in spaces or hyphens, retain distinct spellings, and omit very rare name and year combinations.

To reconstruct `standard/given_history.csv`, take the `babynames` table from that archive. Group 1940–2004 by five-year blocks and given name, summing `n` across years and both sex categories. Order each block by descending count and then alphabetically. Keep the first 384 names and combine the remainder into one final row with a blank name. All retained names were reviewed for placeholder entries. The named rows cover about 61–84% of published counts per block. If the draw lands on the blank row, select a Census name outside the block's 384 named entries. This retains less common names.

For an ordinary standard enrollment, subtract a uniformly drawn 22–69 years from the enrollment year and round down to the start of a five-year block. Even the latest year in that block is at least 18 calendar years before enrollment. This assumption shifts the mix toward later birth cohorts as enrollment advances. The model stores no birth date, age or sex. The pilot, smoke and two retained customer accounts continue to use the Census first-name list alone.

The 32 pairs in `standard/spellings.csv` are reviewed fictional spelling choices. For names in this list one draw in four selects the accented form. This share is a simulation assumption independent of region, language and ancestry. Display names retain accents and email handles use the plain form. Only standard manifests include these two extra input files.

## Operating assumptions

Each original or regional account maps to a customer from its opening. The fixed histories stay outside ordinary selection. Some customers share a household and its dated moves, and can enroll on different days. A name or address applies from its date until its replacement. Store shoppers usually live in the same postal locality, with occasional travel across the region. Repeat visit rates vary by member. Each ordinary member can make one visit per channel and day. During the loyalty launch, shoppers without an available membership buy as guests.

The web network first serves the Northeast in 2011, expands beyond it in 2012, then reaches the West, Alaska and Hawaii in 2013. Checkouts keep a state. Starting in 2013 shipped orders also keep a street destination, including guest and gift purchases. Collections use the pickup store. Services take two to seven days from the Northeast before carrier delays.

A qualifying identified store purchase earns one point per whole merchandise dollar. A customer may redeem forty points for a bag on a qualifying purchase. The two programs assess lifetime earned points at day close, so a customer who reaches 500 on Monday first receives the higher tier on Tuesday. Statements summarize days with awards. The two original customer accounts keep their recorded tiers from the earlier contract.
