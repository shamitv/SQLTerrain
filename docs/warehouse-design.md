# Warehouse design brief

SQLTerrain models one warehouse at Alder House, a fictional homewares retailer. It preserves how each system recorded business events from 2002 through 2025. For example, the original tills recorded a line’s amount before discounts. Their replacements recorded the amount after discounts in the same column.

In [release 1.2.0](../contract/v1.2/maintainer/release-handoff.md), you can trace a kettle from a supplier delivery to a store shelf, through a sale and a return, and into the monthly accounts. The [2.0.0 simulation](../contract/v2/maintainer/README.md) is in development. It models how demand, stock availability, and replenishment shape those transactions.

## How the warehouse grew

| Era | What changed in the business | What remains in the warehouse |
| --- | --- | --- |
| 2002–2008 | Stores sent till receipts after closing. Buyers ordered from suppliers and counted stock at month end. | Receipt lines, store and item lists, supplier purchase orders, receiving records, and monthly stock counts. A receipt number was unique only within a store, till, and trading day. |
| 2009–2014 | New stores introduced loyalty cards and nightly stock feeds. The web shop began taking orders fulfilled from a distribution center. | Effective-dated customer tiers, daily store inventory snapshots, web order lines, shipment lines, and links between orders and shipments. Nightly stock history begins on each store’s feed start date. |
| 2015–2019 | The original chain switched till software. Alder House then acquired a regional chain that kept its own customer numbers, item codes, and tills. | Store sales span two amount definitions. Acquired sales retain their source keys, and mapping tables link identified customers and products across systems. Finance keeps posting and reconciliation records alongside the sales detail. |
| 2020 onward | Customers began collecting web orders in stores and returning online purchases at the counter. One order could ship from several locations. | Reservations, pickup events, split shipments, return lines, refunds, and postings connect selling channel, fulfillment location, and accounting period. |

Release 1.2.0 has [200 business tables](../contract/v1.2/maintainer/expansion-handoff.md#portable-inputs) across sales, customers, products, suppliers, inventory, fulfillment, and finance. For example, a buyer can split a purchase order into several deliveries. Each delivery has its own receiving record and creates a stock movement for each item received. A buyer checking an open order and an accountant reconciling a supplier invoice both need that history.

## Three views of a store sale

Consider a loyalty member buying one kettle at store 17 on May 31, 2016.

| Record | What one row represents | How to read this sale |
| --- | --- | --- |
| Store sale line | One item line on a receipt, identified by source, store, till, trading day, receipt number, and line number. | Read the quantity, amount, and discount from the kettle line. A second item on the same receipt has its own line. |
| Customer tier history | One version of a customer for an effective period. A tier change creates a new row (a Type 2 slowly changing dimension). | Use the version effective at the sale timestamp. The member moves from Silver to Gold on June 1, so the May 31 sale belongs to Silver. Each version includes its start and excludes its end. |
| Daily store inventory | One on-hand quantity per store, SKU, and local trading date at close. | The closing balance already reflects the kettle sale as well as deliveries and other activity that day. Consecutive balances describe different points in time. |

## The till change on June 1, 2016

For the original chain’s stores, the till upgrade changed the meaning of `line_amount` on that trading date. Both systems record `discount_amount` as a positive line discount. The example uses USD, excludes sales tax, and covers sales before returns.

| Sale of the same $100 kettle | Stored `line_amount` | Stored `discount_amount` | Comparable net merchandise sales |
| --- | ---: | ---: | ---: |
| May 31, old till | $100 | $10 | $100 − $10 = $90 |
| June 1, new till | $90 | $10 | $90 |

A report that sums the stored amount sees a $10 decline across two identical sales. The [1.2.0 kettle tutorial](../contract/v1.2/tutorial/README.md) uses the source and local trading date to recover $90 in net sales on each day. The settled payment for each receipt, less change and tax, independently confirms that amount.

The web shop and acquired chain have their own rules. Check the records for each source and period before applying the original chain’s till rule elsewhere.

## What the records can establish

| Business event | Observable consequence |
| --- | --- |
| Both loyalty systems issued customer number 4817 to different people before the acquisition. | Joining on the bare number merges two purchase histories. The source and customer number identify the local account, and a cross-system match requires mapping evidence. |
| An older receipt lost the discount split between two items during import. | The payment and tax records establish the receipt’s net merchandise total. Two different discount splits fit every available record, so neither item’s exact net price can be recovered. |
| Store 17 missed its June 2 nightly stock transmission. | The kettle has a June 1 closing balance and a June 3 closing balance. Its June 2 quantity is unknown. A missing row cannot establish that the shelf was empty. |
| A customer returned a May purchase in June, after finance closed May. | A sales report attributing returns to the original sale revises May when refreshed. The ledger records the refund in June. The return links to the original sale, while its posting date explains the period difference. |

The [historical checks](../contract/v1.1/maintainer/history-handoff.md#results-to-preserve) document the evidence for these cases. The [1.2.0 release checks](../contract/v1.2/maintainer/release-handoff.md#acceptance) verified that SQLite and PostgreSQL support the same conclusions.
