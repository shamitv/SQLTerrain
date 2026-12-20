# Local resource check on 2026-12-20

For **14.4 and 15.1–15.4**, the standard full profile has 120 shops, 6,000 SKUs and 150,000 customer histories. The local machine reported 834 GiB free after verification of eight previews. The standard release process retains all portable inputs, initial databases, exports and fresh restores. Its predicted working set exceeds available space at the reference basket assumption.

## Cost sensitivity

The estimates below cover **selected point-of-sale and web facts only**. They exclude stock, suppliers, finance outside order payments, identity histories, archives, temporary sorts, validation files, working memory and server write-ahead logs. They are planning estimates. They cannot serve as measured full-release costs.

| Mean store basket | Mean web basket | Small, both variants | Full, both variants | Combined estimate |
| ---: | ---: | ---: | ---: | ---: |
| $40 | $26.00 | 68 GiB | 1,022 GiB | 1,090 GiB |
| $50 | $32.50 | 54 GiB | 818 GiB | 872 GiB |
| $60 | $39.00 | 45 GiB | 681 GiB | 726 GiB |

At seed 2002 the standard-small 2003 comparable-store trial recorded $1,726,297.15 net across 45,504 receipts, roughly $38 each. The estimate uses a $40 store basket and 65% of the store value for single-line web orders. Forecasts sum the nominal monthly base times the monthly market index, store size and open fraction. Multiply each store forecast by the quarterly web share divided by one minus that share for the web component. The resulting store and web totals over 24 years are $77.55 million and $8.19 million for small, $1,119.86 million and $135.80 million for full. Return frequency, discounts and actual demand affect realized counts.

The sizing calculation divided measured file or relation sizes by store receipt or web order counts in the two v01 previews and used the smaller bytes per transaction for each format. Store facts cover receipts, lines, prices, taxes, tenders, settlement items, register issues, print events and service area assignments. Web facts cover checkout, orders, fulfillment, physical shipment links, payment, package and delivery evidence. SQLite sizes use `dbstat`. PostgreSQL sizes use `pg_total_relation_size` for the loaded tables. Dump sizes count the corresponding COPY sections. Portable sizes count canonical JSON lines.

| Transaction | Portable | SQLite | SQL dump | PostgreSQL |
| --- | ---: | ---: | ---: | ---: |
| Store | 2,084 B | 950 B | 834 B | 1,941 B |
| Web | 4,186 B | 2,599 B | 2,128 B | 4,806 B |
| Copies per profile across variants | 6 | 4 | 4 | 4 |

The [preview measurements](../../../../contract/v2/maintainer/verification.md) cover real loads. The complete release needs a larger destination or separate storage for portable builds and restored databases. Recalculate against the first complete standard input before scheduling the remaining pairs. Lowering the traffic percentage changes the benchmark sample and must be qualified separately.

## Check customer history

For **10.4**, small smoke v01 has original till 03 receipt 20250807-00002 on August 7, 2025 at store 1000. The same receipt number appears at another branch that day. Qualify the receipt by source, site, till, trading date and number. The customer has two names and two homes, with a name change in June 2024 and a move from New York to Pennsylvania in December 2025.

On the clean SQLite and PostgreSQL restores the unrestricted join reported four rows and $239.92. Using the effective name and address at sale time produced one row for Schenectady and $59.98. An independent constant $60 test on those same joins produced $240 and $60 respectively. Effective intervals begin on the recorded date and end immediately before the next version. Keep the customer account mapping qualified by loyalty source and effective instant. The independently recorded card tender establishes the amount. A destination in a different state can also represent a gift. An order alone cannot establish that a customer moved.

## Measured development run on 2026-12-20

For **14.3–14.4 and 15.1–15.4**, the [200 GB validation](validation-200gb.md) retained complete small packages and only the historical measures from three full trials. The largest observed filesystem change was 128.51 GB. This different retention strategy leaves the full-release estimate above untested.
