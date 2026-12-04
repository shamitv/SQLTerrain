# Alder House business history and first catalog slice

The release covers January 1, 2002 through December 31, 2025. Dates below are generation coverage. An individual store, account, or feed can start later. See the [design brief](../../docs/warehouse-design.md) for the business events behind the eras.

## Coverage by domain

| Domain | 2002–2008 | 2009–2014 | 2015–2019 | 2020–2025 |
| --- | --- | --- | --- | --- |
| Sales | Original tills import one record per receipt item after close. | Store lines continue and the web shop starts in 2011 with one record per order line. | Original tills change on June 1, 2016. The 2018 acquisition adds a second till source and its local item codes. | Store and web sales coexist. Return lines can reference an original sale in either channel. |
| Customers | Store sales can be anonymous. | Original loyalty starts in 2009. Versions are effective per source account. The regional account extract begins in 2013. | Both account number spaces are retained. Account matches to identified customers have their own validity dates. | Both loyalty histories remain queryable. Store and web receipts can reference the selling system's known account. |
| Products | Merchandise maintains one row per SKU, with store item codes. | The web shop sells the same catalog. | Acquired tills retain local item codes and map them to SKUs as mappings become available. | Item mappings continue. Reservations and shipments use the SKU or original order line. |
| Suppliers | Purchasing records one line per purchase order and receiving records one line per goods receipt. | Orders and receipts continue for stores and the distribution center. | Acquired locations join the purchasing and receiving network. | Partner messages report updates on a purchase order line. Warehouse receipts remain a separate record of what arrived. |
| Inventory | Stores record stock movements and month-end counts. | Daily closing balances start separately for each store when its feed goes live. | Original and acquired locations retain distinct feed histories. | Stock can move through several locations. The first slice retains lot-linked movements and observed balances. |
| Fulfillment | Stores receive supplier deliveries. | The distribution center ships web orders from 2011. A shipment line can fulfill part of an order line. | Multiple receipt and shipment lines can reference the same order line. | Pickup and multi-location fulfillment are introduced. Web shipments and cross-channel returns are in the first slice. |
| Finance | The accounts use accounting periods; till settlements and basket taxes support reconciliation. | Web sales add a separate channel and settlement path. | Finance keeps original receipts, refunds, postings, and reconciliation records through the till change and acquisition. | A posting period can differ from the original sale period. Journal lines retain debits and credits. |

## First catalog slice

| Records | Row grain and connected keys |
| --- | --- |
| Source systems and locations | One source system or physical location per ID. Locations carry local time zones and dates of activation and nightly stock feed coverage. |
| Products and source item mappings | One product per SKU, one item code per source, one mapping version per source code and start date. Use a mapping effective on the trading date to resolve a till code. |
| Customer accounts, mappings, and tiers | One account per source and local number, one identified customer per warehouse ID, and dated identity and tier versions per account. Match tiers as of the sale timestamp. |
| Suppliers, purchase orders, and receiving | One order per procurement ID and one line per order and line number. Supplier messages are ordered within a source and purchase order line. Each independent warehouse receipt line references the purchase order line and its stock lot. |
| Stock | One movement of a lot at a location per movement ID. A movement can link to its receipt, sale, or return line. Daily balances are per store, SKU, and trading date. Monthly counts are per store, SKU, and count date. |
| Store receipts, item lines, tenders, and taxes | A receipt uses source, store, till, trading date, and receipt number. Each item, tender, or tax record adds its own sequence number. Compare line and settlement totals at receipt grain after separately aggregating each set. |
| Web orders and shipments | An order and a shipment have distinct IDs. Their item lines add a line number. Several shipment lines can fulfill one web order line. Sum units at order-line grain before joining line revenue. |
| Returns and refunds | One line per return and line number, referencing an original receipt or web order line. A refund belongs to a return and can post after the originating sale period closes. |
| Accounts | One period per period ID, one journal entry per entry ID and one posting line per entry and line number. An entry can refer to the sale receipt or refund. |

The tutorial order line receives a kettle into a lot. Receiving a unit increases that lot's stock, and selling it creates a movement back to the sale line. The return points to the May 31, 2016 sale line and adds a movement for the returned unit. The refund points to the return and its journal entry records a June posting. The same receipt links to an independent tender and to basket tax. Daily balances record observed stock at close and can be compared with movements without treating a missed feed as zero stock.

Partner reports and warehouse receipts join independently to the purchase order line. Multiple messages and receipt lines can sit on either side of the join. Aggregate each side to the order line before comparing units. Customer account joins use source and local number even when both sources issued the same number.

Phase 4 expands the foundations into purchase revisions, supplier items and invoices, assortment and price histories, promotions, reservations, packages, pickup events, inter-location transfers, web settlements, and detailed reconciliation records. These processes have their own grains and can use the common keys above.
