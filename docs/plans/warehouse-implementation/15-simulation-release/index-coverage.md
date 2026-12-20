# SQLTerrain 2.0 index coverage by table

[Read the recommendations](index-review.md) · [Catalog](../../../../contract/v2/analyst/catalog.json) · [Standard small validation](../14-calibration-and-scale/validation-200gb.md)

This maintainer inventory covers all 209 tables on 2026-12-20. Select a table name to see its columns and relationships. **Rows** counts one standard small database at seed 2002. The four saved restore reports agree on those counts. Table size gives context for the review. It does not say how many rows a predicate will match.

- **Key order** lists the primary key first. U marks a separate unique constraint. I marks a [nonunique index](../../../../contract/v2/database-types.md#secondary-indexes).
- **FKs** counts complete matches on the child table divided by its total foreign keys. A match means that the child columns start an existing key or index in the same order. A plus sign marks a further partial match on `source_id`. A dash means no foreign keys.
- **Examples** lists each published query that reads the table directly. For example, [9.1](../../../examples/difficulty_9.md#1-validate-web-sales-on-the-dispatch-dashboard) is the first SQL block in level 9. Each query counts once per table, even for a self-join.
- **Other SQL** identifies files that use the table for a business query. It excludes generic load, metadata and readback operations. A dash in both query columns flags limited evidence for any added index.

| Code | Source | Code | Source |
| --- | --- | --- | --- |
| A | [Simulation audit](../../../../tools/simulation/audit.py) | B | [Receipt reference search](../../../../tools/release_queries.py#L113) |
| C | [Calibration](../../../../tools/simulation/calibration.py) | D | [Diagnostics](../../../../tools/simulation/diagnostics.py) |
| F | [Finance](../../../../tools/simulation/financial_checks.py) | H | [Historical coverage](../../../../tools/simulation/coverage.py) |
| K | [Kettle tutorial](../../../../contract/v2/tutorial/kettle.sql) | P | [Customer checks](../../../../tools/simulation/customer_checks.py) |
| Q | [Quick start](../../../../contract/v2/analyst-quick-start.md) | R | [Shared case queries called by 2.0](../../../../tools/release_queries.py) |

## Coverage by domain

| Domain | Tables | Small rows | FK matches | In examples | In other SQL | In neither |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Customers](#customers) | 26 | 3,149,708 | 10/32 | 10 | 10 | 10 |
| [Finance](#finance) | 28 | 8,838,422 | 4/37 | 17 | 17 | 6 |
| [Fulfillment](#fulfillment) | 31 | 7,581,704 | 6/40 | 19 | 8 | 10 |
| [Inventory](#inventory) | 30 | 5,296,358 | 6/45 | 13 | 7 | 15 |
| [Products](#products) | 30 | 6,557 | 13/33 | 9 | 2 | 20 |
| [Reference](#reference) | 1 | 10 | — | 1 | 1 | 0 |
| [Sales](#sales) | 33 | 17,705,906 | 16/52 | 19 | 23 | 6 |
| [Suppliers](#suppliers) | 30 | 1,118,394 | 10/40 | 14 | 6 | 14 |
| **Total** | 209 | 43,697,059 | 65/279 | 102 | 74 | 81 |

The two query columns overlap. The 100 examples contain 234 distinct query and table pairs. Of the 102 tables they name, 51 appear only once. The other SQL covers 26 additional tables, including all eight added in 2.0.

To reproduce the classifications, take the ten fenced SQL blocks per level in [the example reader](../../../../tools/simulation/examples.py#L32) and match catalog names after `FROM` or `JOIN`. Do the same for the files above. Include the explicit table lists for [intervals](../../../../tools/simulation/audit.py#L107), [monthly totals](../../../../tools/simulation/calibration.py#L89) and [migration](../../../../tools/release_queries.py#L170). For B, follow the incoming foreign keys of the [four expected receipt tables](../../../../tools/verify_release_cases.py#L95). B identifies a lookup even if it finds no rows.

## Customers

| Table | Rows | Key order | FKs | Examples | Other SQL |
| --- | ---: | --- | ---: | --- | --- |
| [`contact_permission_type`](../../../../contract/v2/analyst/catalog.json#L2672) | 1 | `permission_code` | — | — | — |
| [`contact_suppression`](../../../../contract/v2/analyst/catalog.json#L2724) | 3,581 | `suppression_id` | 0/2 | — | — |
| [`customer`](../../../../contract/v2/analyst/catalog.json#L89) | 12,000 | `customer_id` | — | 3.1 | P |
| [`customer_account`](../../../../contract/v2/analyst/catalog.json#L102) | 12,000 | `source_id, customer_no` | 1/1 | 3.2, 5.4 | — |
| [`customer_account_mapping`](../../../../contract/v2/analyst/catalog.json#L119) | 12,000 | `source_id, customer_no, valid_from` | 1/2 | 8.9, 9.2 | A D P R |
| [`customer_address`](../../../../contract/v2/analyst/catalog.json#L2615) | 15,340 | `address_id` | 0/1 | — | P |
| [`customer_address_detail`](../../../../contract/v2/analyst/catalog.json#L3821) | 15,340 | `address_id` | 1/1 | — | P |
| [`customer_address_usage`](../../../../contract/v2/analyst/catalog.json#L2634) | 15,340 | `address_id, usage_code` | 1/1 | — | P |
| [`customer_consent_event`](../../../../contract/v2/analyst/catalog.json#L2704) | 12,000 | `consent_id` | 0/2 | — | — |
| [`customer_contact`](../../../../contract/v2/analyst/catalog.json#L2579) | 12,000 | `contact_id` | 0/1 | — | — |
| [`customer_contact_preference`](../../../../contract/v2/analyst/catalog.json#L2686) | 12,000 | `customer_id, permission_code` | 1/2 | — | — |
| [`customer_contact_verification`](../../../../contract/v2/analyst/catalog.json#L2597) | 12,000 | `verification_id` | 0/1 | — | — |
| [`customer_household`](../../../../contract/v2/analyst/catalog.json#L3804) | 12,000 | `customer_id, effective_from` | 1/1 | — | P |
| [`customer_identity_review`](../../../../contract/v2/analyst/catalog.json#L2651) | 12,000 | `review_id` | 0/2 | — | — |
| [`customer_name`](../../../../contract/v2/analyst/catalog.json#L2560) | 13,118 | `name_id` | 0/1 | — | P |
| [`customer_profile`](../../../../contract/v2/analyst/catalog.json#L2543) | 12,000 | `customer_id` | 1/1 | — | P |
| [`customer_tier_history`](../../../../contract/v2/analyst/catalog.json#L139) | 20,051 | `source_id, customer_no, valid_from` | 1/1 | 6.2, 8.1, 8.9, 8.10 | A P R |
| [`loyalty_membership`](../../../../contract/v2/analyst/catalog.json#L2761) | 12,000 | `program_id, source_id, customer_no` | 1/2 | 5.4 | — |
| [`loyalty_points_award`](../../../../contract/v2/analyst/catalog.json#L2798) | 948,571 | `award_id` | 0/2 | 5.7 | B |
| [`loyalty_points_statement`](../../../../contract/v2/analyst/catalog.json#L2861) | 948,571 | `statement_id` | 0/1 | — | — |
| [`loyalty_program`](../../../../contract/v2/analyst/catalog.json#L2744) | 2 | `program_id` | 0/1 | 1.3, 4.8, 5.7 | — |
| [`loyalty_reward`](../../../../contract/v2/analyst/catalog.json#L2823) | 2 | `reward_id` | 0/1 | 4.8 | — |
| [`loyalty_reward_delivery`](../../../../contract/v2/analyst/catalog.json#L2902) | 44,608 | `delivery_id` | 0/1 | 4.8 | — |
| [`loyalty_reward_redemption`](../../../../contract/v2/analyst/catalog.json#L2841) | 44,608 | `redemption_id` | 0/2 | 4.8 | — |
| [`loyalty_tier_assessment`](../../../../contract/v2/analyst/catalog.json#L2882) | 948,571 | `assessment_id` | 0/1 | — | — |
| [`loyalty_tier_rule`](../../../../contract/v2/analyst/catalog.json#L2780) | 4 | `program_id, tier_name, effective_from` | 1/1 | — | — |

## Finance

| Table | Rows | Key order | FKs | Examples | Other SQL |
| --- | ---: | --- | ---: | --- | --- |
| [`accounting_close_event`](../../../../contract/v2/analyst/catalog.json#L3439) | 287 | `close_id` | 0/2 | — | — |
| [`accounting_period`](../../../../contract/v2/analyst/catalog.json#L599) | 288 | `period_id` | — | 7.7, 8.8, 9.7, 10.7 | A F R |
| [`bank_account`](../../../../contract/v2/analyst/catalog.json#L3705) | 1 | `bank_account_id` | 0/2 | 10.3 | — |
| [`bank_statement_line`](../../../../contract/v2/analyst/catalog.json#L3724) | 106,821 | `statement_line_id` | 0/2 | 10.3 | F |
| [`cash_reconciliation`](../../../../contract/v2/analyst/catalog.json#L3744) | 106,821 | `reconciliation_id` | 0/2 | — | F |
| [`currency_definition`](../../../../contract/v2/analyst/catalog.json#L3424) | 1 | `currency_code` | — | — | — |
| [`invoice_approval`](../../../../contract/v2/analyst/catalog.json#L3556) | 93,095 | `approval_id` | 0/1 | — | — |
| [`journal_approval`](../../../../contract/v2/analyst/catalog.json#L3458) | 148,793 | `approval_id` | 0/1 | — | — |
| [`ledger_account`](../../../../contract/v2/analyst/catalog.json#L3394) | 5 | `account_code` | — | 1.4, 6.4 | — |
| [`ledger_entry`](../../../../contract/v2/analyst/catalog.json#L615) | 165,813 | `entry_id` | 0/4 | 2.10, 6.4, 7.7, 9.7, 10.7, 10.8 | A B C F R |
| [`ledger_line`](../../../../contract/v2/analyst/catalog.json#L644) | 461,265 | `entry_id, line_no` | 1/1 | 6.4, 7.7, 9.7, 10.8 | A C F R |
| [`legal_entity`](../../../../contract/v2/analyst/catalog.json#L3409) | 1 | `entity_id` | — | — | — |
| [`payable_due_schedule`](../../../../contract/v2/analyst/catalog.json#L3538) | 93,115 | `schedule_id` | 0/1 | 4.4, 8.8, 10.2 | — |
| [`payment_processor`](../../../../contract/v2/analyst/catalog.json#L3592) | 3 | `processor_id` | — | — | — |
| [`refund`](../../../../contract/v2/analyst/catalog.json#L580) | 148,793 | `refund_id` | 0/1 | 3.4, 7.9, 10.7, 10.8 | A C F R |
| [`refund_journal_link`](../../../../contract/v2/analyst/catalog.json#L3686) | 148,793 | `link_id` | 0/2 | — | F |
| [`refund_payment_instruction`](../../../../contract/v2/analyst/catalog.json#L3650) | 148,793 | `instruction_id` | 0/1 | 10.8 | A F |
| [`refund_settlement`](../../../../contract/v2/analyst/catalog.json#L3668) | 148,667 | `settlement_id` | 0/1 | 10.8 | A F |
| [`store_receipt_tax`](../../../../contract/v2/analyst/catalog.json#L364) | 1,925,904 | `source_id, store_id, till_no, trading_date, receipt_no, tax_no` | 1/1 | 9.9 | B C F R |
| [`store_receipt_tender`](../../../../contract/v2/analyst/catalog.json#L340) | 1,958,590 | `source_id, store_id, till_no, trading_date, receipt_no, tender_no` | 1/1 | 1.9, 5.6, 6.1, 9.9, 10.3 | B C F R |
| [`supplier_invoice`](../../../../contract/v2/analyst/catalog.json#L3476) | 93,115 | `invoice_id` | 0/2 | 4.4, 5.10, 8.8, 10.2 | — |
| [`supplier_invoice_line`](../../../../contract/v2/analyst/catalog.json#L3495) | 93,115 | `invoice_id, line_no` | 1/2 | 10.1, 10.2 | A |
| [`supplier_invoice_receipt_match`](../../../../contract/v2/analyst/catalog.json#L3517) | 93,115 | `match_id` | 0/2 | 10.1 | A |
| [`supplier_remittance`](../../../../contract/v2/analyst/catalog.json#L3574) | 92,503 | `remittance_id` | 0/1 | 8.8, 10.2 | — |
| [`tender_settlement_batch`](../../../../contract/v2/analyst/catalog.json#L3607) | 106,821 | `batch_id` | 0/2 | — | F |
| [`tender_settlement_item`](../../../../contract/v2/analyst/catalog.json#L3626) | 1,958,149 | `item_id` | 0/2 | 10.3 | B F |
| [`web_payment_charge`](../../../../contract/v2/analyst/catalog.json#L3860) | 373,006 | `charge_id` | 0/2 | — | D F |
| [`web_payment_settlement`](../../../../contract/v2/analyst/catalog.json#L3880) | 372,749 | `settlement_id` | 0/1 | — | F |

## Fulfillment

| Table | Rows | Key order | FKs | Examples | Other SQL |
| --- | ---: | --- | ---: | --- | --- |
| [`carrier_performance_review`](../../../../contract/v2/analyst/catalog.json#L3230) | 326,338 | `review_id` | 0/1 | — | — |
| [`fulfillment_allocation`](../../../../contract/v2/analyst/catalog.json#L3068) | 326,855 | `allocation_id` | 0/2 | — | — |
| [`fulfillment_allocation_status`](../../../../contract/v2/analyst/catalog.json#L3089) | 326,855 | `event_id` | 0/1 | — | — |
| [`outbound_shipment`](../../../../contract/v2/analyst/catalog.json#L426) | 326,855 | `shipment_id` | 0/1 | 1.8, 3.7, 10.9 | C F R |
| [`outbound_shipment_line`](../../../../contract/v2/analyst/catalog.json#L443) | 326,855 | `shipment_id, line_no`<br>I `web_order_id, order_line_no` | 2/2 | 9.1, 10.9, 10.10 | A C F R |
| [`package_seal_event`](../../../../contract/v2/analyst/catalog.json#L3032) | 326,855 | `seal_id` | 0/1 | — | — |
| [`package_weight_observation`](../../../../contract/v2/analyst/catalog.json#L3050) | 326,855 | `observation_id` | 0/1 | — | — |
| [`parcel_carrier`](../../../../contract/v2/analyst/catalog.json#L3125) | 2 | `carrier_id` | — | 4.7 | — |
| [`parcel_delivery_attempt`](../../../../contract/v2/analyst/catalog.json#L3194) | 349,047 | `attempt_id` | 0/1 | 10.10 | — |
| [`parcel_delivery_proof`](../../../../contract/v2/analyst/catalog.json#L3212) | 254,700 | `proof_id` | 0/1 | 10.10 | — |
| [`parcel_label`](../../../../contract/v2/analyst/catalog.json#L3157) | 326,855 | `parcel_id` | 0/2 | 4.7, 10.10 | — |
| [`parcel_service`](../../../../contract/v2/analyst/catalog.json#L3139) | 10 | `service_id` | 0/1 | 4.7 | — |
| [`parcel_tracking_event`](../../../../contract/v2/analyst/catalog.json#L3176) | 1,480,889 | `parcel_id, event_no` | 1/1 | 2.9, 7.3 | D |
| [`pickup_counter_check`](../../../../contract/v2/analyst/catalog.json#L3284) | 50,446 | `check_id` | 0/1 | — | — |
| [`pickup_hold_slot`](../../../../contract/v2/analyst/catalog.json#L3266) | 53,754 | `slot_id` | 0/1 | — | F |
| [`pickup_notification`](../../../../contract/v2/analyst/catalog.json#L3248) | 53,753 | `notification_id` | 0/1 | — | — |
| [`return_authorization`](../../../../contract/v2/analyst/catalog.json#L3302) | 66,969 | `authorization_id` | 0/1 | — | — |
| [`return_condition_check`](../../../../contract/v2/analyst/catalog.json#L3320) | 66,969 | `check_id` | 0/1 | 4.9, 10.6 | H |
| [`return_counter_receipt`](../../../../contract/v2/analyst/catalog.json#L3376) | 66,969 | `counter_receipt_id` | 0/1 | — | — |
| [`return_disposition`](../../../../contract/v2/analyst/catalog.json#L3339) | 66,969 | `disposition_id` | 0/1 | 4.9, 10.6 | — |
| [`return_restock_confirmation`](../../../../contract/v2/analyst/catalog.json#L3357) | 59,982 | `confirmation_id` | 0/2 | 10.6 | — |
| [`shipment_loading`](../../../../contract/v2/analyst/catalog.json#L3107) | 326,855 | `loading_id` | 0/1 | — | — |
| [`shipment_package`](../../../../contract/v2/analyst/catalog.json#L2992) | 326,855 | `package_id` | 0/2 | 4.7, 10.9 | — |
| [`shipment_package_item`](../../../../contract/v2/analyst/catalog.json#L3012) | 326,855 | `package_id, item_no` | 1/2 | 10.9, 10.10 | — |
| [`shipment_stock_issue`](../../../../contract/v2/analyst/catalog.json#L3898) | 331,562 | `movement_id` | 1/2 | — | A |
| [`warehouse_pack_station`](../../../../contract/v2/analyst/catalog.json#L2975) | 30 | `station_id` | 0/1 | 10.9 | — |
| [`warehouse_pick_confirmation`](../../../../contract/v2/analyst/catalog.json#L2957) | 326,855 | `confirmation_id` | 0/1 | 10.9 | — |
| [`warehouse_pick_task`](../../../../contract/v2/analyst/catalog.json#L2937) | 326,855 | `task_id` | 0/2 | 4.6, 10.9 | — |
| [`warehouse_pick_wave`](../../../../contract/v2/analyst/catalog.json#L2920) | 326,855 | `wave_id` | 0/1 | 4.6, 10.9 | — |
| [`web_order_pickup`](../../../../contract/v2/analyst/catalog.json#L742) | 50,446 | `pickup_id`<br>U `stock_movement_id` | 1/2 | 10.10 | A C F |
| [`web_order_reservation`](../../../../contract/v2/analyst/catalog.json#L721) | 53,754 | `reservation_id` | 0/2 | 10.10 | A C F H P |

## Inventory

| Table | Rows | Key order | FKs | Examples | Other SQL |
| --- | ---: | --- | ---: | --- | --- |
| [`inventory_availability_observation`](../../../../contract/v2/analyst/catalog.json#L1832) | 93,115 | `bin_id, lot_id, observed_at` | 1/2 | 10.4 | — |
| [`inventory_hold`](../../../../contract/v2/analyst/catalog.json#L1796) | 4,903 | `hold_id` | 0/1 | — | — |
| [`inventory_hold_release`](../../../../contract/v2/analyst/catalog.json#L1814) | 4,903 | `release_id` | 0/1 | — | — |
| [`location`](../../../../contract/v2/analyst/catalog.json#L19) | 10 | `location_id` | — | 1.7, 2.1, 2.2, 4.2, 4.5, 4.6, 4.9, 4.10, 5.3, 6.3, 8.3, 9.4 | C H P |
| [`location_address`](../../../../contract/v2/analyst/catalog.json#L3764) | 10 | `location_id` | 1/1 | — | P |
| [`lot_condition_review`](../../../../contract/v2/analyst/catalog.json#L1778) | 93,115 | `review_id` | 0/1 | — | — |
| [`lot_receiving_label`](../../../../contract/v2/analyst/catalog.json#L1737) | 93,115 | `label_id` | 0/2 | — | — |
| [`receiving_door`](../../../../contract/v2/analyst/catalog.json#L1720) | 10 | `door_id` | 0/1 | — | — |
| [`replenishment_policy`](../../../../contract/v2/analyst/catalog.json#L1963) | 619 | `policy_id` | 0/1 | — | — |
| [`replenishment_review`](../../../../contract/v2/analyst/catalog.json#L1982) | 82,814 | `review_id` | 0/1 | — | — |
| [`stock_count_adjustment`](../../../../contract/v2/analyst/catalog.json#L1925) | 4,903 | `adjustment_id` | 0/2 | 10.4 | — |
| [`stock_count_observation`](../../../../contract/v2/analyst/catalog.json#L1889) | 4,903 | `observation_id` | 0/1 | 10.4 | — |
| [`stock_count_recount`](../../../../contract/v2/analyst/catalog.json#L1907) | 4,903 | `recount_id` | 0/1 | 10.4 | — |
| [`stock_count_session`](../../../../contract/v2/analyst/catalog.json#L1851) | 4,903 | `session_id` | 0/1 | — | — |
| [`stock_count_signoff`](../../../../contract/v2/analyst/catalog.json#L1944) | 4,903 | `signoff_id` | 0/2 | 10.4 | — |
| [`stock_count_task`](../../../../contract/v2/analyst/catalog.json#L1869) | 4,903 | `task_id` | 0/3 | 10.4 | — |
| [`stock_lot`](../../../../contract/v2/analyst/catalog.json#L235) | 93,135 | `lot_id` | 0/1 | 10.10 | A |
| [`stock_movement`](../../../../contract/v2/analyst/catalog.json#L509) | 3,680,693 | `movement_id` | 0/5 | 7.6, 10.6, 10.10 | A B |
| [`stock_putaway`](../../../../contract/v2/analyst/catalog.json#L1756) | 93,115 | `putaway_id` | 0/3 | 10.5 | — |
| [`stock_transfer_approval`](../../../../contract/v2/analyst/catalog.json#L2038) | 643 | `approval_id` | 0/1 | — | — |
| [`stock_transfer_request`](../../../../contract/v2/analyst/catalog.json#L2000) | 643 | `transfer_id` | 0/2 | 4.10 | — |
| [`stock_transfer_request_line`](../../../../contract/v2/analyst/catalog.json#L2019) | 643 | `transfer_id, line_no` | 1/2 | — | — |
| [`storage_aisle`](../../../../contract/v2/analyst/catalog.json#L1650) | 10 | `aisle_id` | 0/1 | — | — |
| [`storage_bin`](../../../../contract/v2/analyst/catalog.json#L1667) | 93,115 | `bin_id` | 0/1 | — | — |
| [`storage_bin_profile`](../../../../contract/v2/analyst/catalog.json#L1685) | 93,115 | `profile_id` | 0/1 | — | — |
| [`storage_zone`](../../../../contract/v2/analyst/catalog.json#L1633) | 10 | `zone_id` | 0/1 | — | — |
| [`store_calendar`](../../../../contract/v2/analyst/catalog.json#L3785) | 55,429 | `store_id, trading_date` | 1/1 | — | A C D F H |
| [`store_display_zone`](../../../../contract/v2/analyst/catalog.json#L1703) | 9 | `display_zone_id` | 0/1 | — | — |
| [`store_inventory_daily`](../../../../contract/v2/analyst/catalog.json#L542) | 696,309 | `store_id, sku, trading_date`<br>I `store_id, trading_date` | 1/2 | 2.5, 5.3, 7.5, 7.10, 8.2, 8.3, 9.4 | A C H R |
| [`store_inventory_monthly`](../../../../contract/v2/analyst/catalog.json#L561) | 87,457 | `store_id, sku, count_date` | 1/2 | 3.6, 8.3, 9.4 | A H |

## Products

| Table | Rows | Key order | FKs | Examples | Other SQL |
| --- | ---: | --- | ---: | --- | --- |
| [`assortment`](../../../../contract/v2/analyst/catalog.json#L1064) | 619 | `assortment_id` | 0/1 | — | — |
| [`assortment_item`](../../../../contract/v2/analyst/catalog.json#L1082) | 619 | `assortment_id, sku` | 1/2 | — | — |
| [`brand_market`](../../../../contract/v2/analyst/catalog.json#L824) | 12 | `brand_id, market_code` | 1/1 | — | — |
| [`merchandise_category`](../../../../contract/v2/analyst/catalog.json#L776) | 14 | `category_id` | 0/1 | 1.2 | — |
| [`merchandise_department`](../../../../contract/v2/analyst/catalog.json#L762) | 5 | `department_id` | — | — | — |
| [`merchandise_subcategory`](../../../../contract/v2/analyst/catalog.json#L793) | 30 | `subcategory_id` | 0/1 | — | — |
| [`product`](../../../../contract/v2/analyst/catalog.json#L38) | 180 | `sku` | — | 2.3, 5.2, 6.8 | — |
| [`product_brand`](../../../../contract/v2/analyst/catalog.json#L810) | 12 | `brand_id` | — | — | — |
| [`product_catalog_listing`](../../../../contract/v2/analyst/catalog.json#L1138) | 180 | `listing_id` | 0/1 | — | — |
| [`product_collection`](../../../../contract/v2/analyst/catalog.json#L841) | 41 | `collection_id` | — | 1.5, 6.9 | — |
| [`product_collection_item`](../../../../contract/v2/analyst/catalog.json#L893) | 180 | `collection_id, sku` | 1/2 | 6.9 | — |
| [`product_display_assignment`](../../../../contract/v2/analyst/catalog.json#L1194) | 505 | `display_id` | 0/1 | — | — |
| [`product_lifecycle_event`](../../../../contract/v2/analyst/catalog.json#L1157) | 282 | `event_id` | 0/1 | — | C |
| [`product_mapping`](../../../../contract/v2/analyst/catalog.json#L69) | 337 | `source_id, local_item_code, valid_from` | 1/2 | 8.2, 9.8, 9.10 | A C |
| [`product_market_listing`](../../../../contract/v2/analyst/catalog.json#L911) | 180 | `sku, market_code` | 1/1 | — | — |
| [`product_material`](../../../../contract/v2/analyst/catalog.json#L996) | 15 | `material_code` | — | — | — |
| [`product_material_component`](../../../../contract/v2/analyst/catalog.json#L1010) | 274 | `sku, component_no` | 1/2 | 5.2 | — |
| [`product_origin_declaration`](../../../../contract/v2/analyst/catalog.json#L1029) | 180 | `sku, declared_on` | 1/1 | — | — |
| [`product_pack`](../../../../contract/v2/analyst/catalog.json#L942) | 180 | `pack_id` | 0/2 | — | — |
| [`product_pack_dimension`](../../../../contract/v2/analyst/catalog.json#L961) | 180 | `pack_id` | 1/1 | — | — |
| [`product_pack_weight`](../../../../contract/v2/analyst/catalog.json#L979) | 180 | `pack_id` | 1/1 | 2.4 | — |
| [`product_safety_review`](../../../../contract/v2/analyst/catalog.json#L1046) | 180 | `review_id` | 0/1 | — | — |
| [`product_style`](../../../../contract/v2/analyst/catalog.json#L856) | 92 | `style_id` | 0/2 | 4.1 | — |
| [`product_substitute`](../../../../contract/v2/analyst/catalog.json#L1175) | 105 | `sku, substitute_sku` | 1/2 | — | — |
| [`product_unit`](../../../../contract/v2/analyst/catalog.json#L928) | 1 | `unit_code` | — | — | — |
| [`product_variant`](../../../../contract/v2/analyst/catalog.json#L875) | 180 | `sku` | 1/2 | 4.1 | — |
| [`shelf_label`](../../../../contract/v2/analyst/catalog.json#L1119) | 505 | `label_id` | 0/1 | — | — |
| [`source_item`](../../../../contract/v2/analyst/catalog.json#L53) | 337 | `source_id, local_item_code` | 1/1 | — | — |
| [`source_item_import`](../../../../contract/v2/analyst/catalog.json#L681) | 333 | `source_id, local_item_code, imported_at` | 1/2 | — | — |
| [`store_range_review`](../../../../contract/v2/analyst/catalog.json#L1100) | 619 | `review_id` | 0/1 | — | — |

## Reference

| Table | Rows | Key order | FKs | Examples | Other SQL |
| --- | ---: | --- | ---: | --- | --- |
| [`source_system`](../../../../contract/v2/analyst/catalog.json#L3) | 10 | `source_id` | — | 1.1 | Q |

## Sales

| Table | Rows | Key order | FKs | Examples | Other SQL |
| --- | ---: | --- | ---: | --- | --- |
| [`price_book`](../../../../contract/v2/analyst/catalog.json#L2193) | 10 | `price_book_id` | 0/1 | 5.5, 8.5 | C |
| [`price_book_item`](../../../../contract/v2/analyst/catalog.json#L2229) | 24,401 | `version_id, sku` | 1/2 | 5.5, 8.5 | A C D |
| [`price_book_version`](../../../../contract/v2/analyst/catalog.json#L2211) | 167 | `version_id` | 0/1 | 5.5, 8.5, 8.6 | A C |
| [`receipt_print_event`](../../../../contract/v2/analyst/catalog.json#L2132) | 1,925,886 | `print_id` | 0/1 | — | B |
| [`receipt_service_area_assignment`](../../../../contract/v2/analyst/catalog.json#L2171) | 1,925,886 | `assignment_id` | 0/2 | — | B |
| [`regional_pos_feed_file`](../../../../contract/v2/analyst/catalog.json#L2455) | 4 | `file_id` | 0/1 | — | — |
| [`regional_pos_feed_file_line`](../../../../contract/v2/analyst/catalog.json#L2472) | 1,617 | `file_id, record_no` | 1/2 | — | B R |
| [`regional_pos_stream_batch`](../../../../contract/v2/analyst/catalog.json#L2499) | 4 | `stream_batch_id` | 0/1 | — | — |
| [`regional_pos_stream_line`](../../../../contract/v2/analyst/catalog.json#L2516) | 1,588 | `stream_batch_id, stream_offset` | 1/2 | — | B R |
| [`register_receipt_issue`](../../../../contract/v2/analyst/catalog.json#L2110) | 1,925,886 | `source_id, store_id, till_no, trading_date, receipt_no` | 1/2 | 8.4 | B |
| [`register_session`](../../../../contract/v2/analyst/catalog.json#L2075) | 54,760 | `session_id` | 0/1 | 4.2, 8.4 | — |
| [`register_session_close`](../../../../contract/v2/analyst/catalog.json#L2093) | 54,760 | `session_id` | 1/1 | 8.4 | — |
| [`return_header`](../../../../contract/v2/analyst/catalog.json#L463) | 148,793 | `return_id` | 0/2 | 3.8, 4.9, 6.5, 10.6 | A D F H |
| [`return_line`](../../../../contract/v2/analyst/catalog.json#L482) | 148,793 | `return_id, line_no` | 1/3 | 2.8, 6.5, 9.10, 10.6, 10.7 | A B C D F R |
| [`sale_service_area`](../../../../contract/v2/analyst/catalog.json#L2154) | 10 | `area_id` | 0/1 | — | — |
| [`sales_campaign`](../../../../contract/v2/analyst/catalog.json#L2271) | 2,002 | `campaign_id` | 0/1 | 6.3 | — |
| [`sales_campaign_approval`](../../../../contract/v2/analyst/catalog.json#L2308) | 2,002 | `approval_id` | 0/1 | — | — |
| [`sales_campaign_item`](../../../../contract/v2/analyst/catalog.json#L2290) | 18,491 | `campaign_id, sku` | 1/2 | 6.3 | — |
| [`sales_campaign_placement`](../../../../contract/v2/analyst/catalog.json#L2326) | 2,002 | `placement_id` | 0/2 | — | — |
| [`store_register`](../../../../contract/v2/analyst/catalog.json#L2056) | 9 | `register_id` | 0/2 | 4.2, 8.4 | C |
| [`store_sale_line`](../../../../contract/v2/analyst/catalog.json#L315) | 3,042,657 | `source_id, store_id, till_no, trading_date, receipt_no, line_no`<br>I `trading_date` | 1/2 + | 3.10, 8.2, 9.3, 9.8, 9.9, 9.10 | A B C D F K R |
| [`store_sale_line_price`](../../../../contract/v2/analyst/catalog.json#L2247) | 3,042,637 | `source_id, store_id, till_no, trading_date, receipt_no, line_no` | 1/2 | 5.5, 8.5 | A B |
| [`store_sale_line_promotion`](../../../../contract/v2/analyst/catalog.json#L700) | 75,597 | `source_id, store_id, till_no, trading_date, receipt_no, line_no` | 1/1 | 9.3 | A B |
| [`store_sale_receipt`](../../../../contract/v2/analyst/catalog.json#L290) | 1,925,904 | `source_id, store_id, till_no, trading_date, receipt_no`<br>I `trading_date` | 1/3 | 2.7, 3.3, 5.6, 6.7, 7.2, 8.1, 9.2, 9.9, 10.3 | A C D F P R |
| [`web_checkout`](../../../../contract/v2/analyst/catalog.json#L2345) | 377,039 | `checkout_id` | 0/1 | 5.9, 9.6 | P |
| [`web_checkout_contact`](../../../../contract/v2/analyst/catalog.json#L2384) | 377,039 | `checkout_id` | 1/1 | — | P |
| [`web_checkout_delivery_option`](../../../../contract/v2/analyst/catalog.json#L2401) | 377,039 | `checkout_id, option_no` | 1/1 | — | P |
| [`web_checkout_line`](../../../../contract/v2/analyst/catalog.json#L2363) | 377,039 | `checkout_id, line_no` | 1/3 | 9.6 | P |
| [`web_delivery_address`](../../../../contract/v2/analyst/catalog.json#L3839) | 312,073 | `web_order_id` | 1/1 | — | H P |
| [`web_order`](../../../../contract/v2/analyst/catalog.json#L385) | 377,039 | `web_order_id`<br>I `placed_at, web_order_id` | 0/2 | 5.9, 6.6, 6.7, 6.8, 7.4, 7.8, 9.1, 9.2 | D F H P |
| [`web_order_confirmation`](../../../../contract/v2/analyst/catalog.json#L2419) | 377,039 | `confirmation_id` | 0/1 | — | — |
| [`web_order_line`](../../../../contract/v2/analyst/catalog.json#L406) | 377,039 | `web_order_id, line_no` | 1/2 | 3.5, 6.6, 6.8, 7.8, 9.1, 9.6, 10.10 | A C F P R |
| [`web_order_status_event`](../../../../contract/v2/analyst/catalog.json#L2437) | 430,694 | `event_id` | 0/1 | — | F |

## Suppliers

| Table | Rows | Key order | FKs | Examples | Other SQL |
| --- | ---: | --- | ---: | --- | --- |
| [`goods_receipt`](../../../../contract/v2/analyst/catalog.json#L251) | 93,135 | `receiving_id` | 0/1 | 9.5 | A R |
| [`goods_receipt_line`](../../../../contract/v2/analyst/catalog.json#L268) | 93,135 | `receiving_id, line_no`<br>I `order_id, order_line_no` | 2/3 | 9.5, 10.1, 10.5 | A R |
| [`inbound_delivery_notice`](../../../../contract/v2/analyst/catalog.json#L1502) | 93,115 | `notice_id` | 0/2 | 4.5 | — |
| [`inbound_delivery_notice_line`](../../../../contract/v2/analyst/catalog.json#L1521) | 93,115 | `notice_id, notice_line_no` | 1/2 | — | — |
| [`purchase_order`](../../../../contract/v2/analyst/catalog.json#L172) | 82,828 | `order_id` | 0/2 | 2.6, 3.9, 6.8, 6.10, 7.1, 8.7, 9.5 | A R |
| [`purchase_order_confirmation`](../../../../contract/v2/analyst/catalog.json#L1447) | 82,814 | `confirmation_id` | 0/1 | — | — |
| [`purchase_order_line`](../../../../contract/v2/analyst/catalog.json#L192) | 82,828 | `order_id, line_no` | 1/2 | 6.8, 7.1, 8.7, 9.5 | A R |
| [`purchase_order_release`](../../../../contract/v2/analyst/catalog.json#L1429) | 82,814 | `release_id` | 0/1 | — | — |
| [`purchase_order_revision`](../../../../contract/v2/analyst/catalog.json#L1465) | 10,392 | `revision_id` | 0/1 | — | — |
| [`purchase_order_revision_line`](../../../../contract/v2/analyst/catalog.json#L1483) | 10,392 | `revision_id, order_line_no` | 1/2 | — | — |
| [`receiving_appointment`](../../../../contract/v2/analyst/catalog.json#L1541) | 93,115 | `appointment_id` | 0/1 | 4.5 | — |
| [`receiving_check_in`](../../../../contract/v2/analyst/catalog.json#L1559) | 93,115 | `check_in_id` | 0/2 | — | — |
| [`receiving_count_variance`](../../../../contract/v2/analyst/catalog.json#L1597) | 4,903 | `variance_id` | 0/1 | 10.5 | — |
| [`receiving_inspection`](../../../../contract/v2/analyst/catalog.json#L1578) | 93,115 | `inspection_id` | 0/1 | 10.5 | — |
| [`receiving_variance_resolution`](../../../../contract/v2/analyst/catalog.json#L1615) | 4,903 | `resolution_id` | 0/1 | — | — |
| [`supplier`](../../../../contract/v2/analyst/catalog.json#L158) | 24 | `supplier_id` | — | 1.6, 4.3, 4.4, 5.1, 5.8, 6.10 | — |
| [`supplier_agreement`](../../../../contract/v2/analyst/catalog.json#L1267) | 24 | `agreement_id` | 0/1 | — | — |
| [`supplier_agreement_term`](../../../../contract/v2/analyst/catalog.json#L1285) | 24 | `agreement_id, term_code` | 1/1 | — | — |
| [`supplier_contact`](../../../../contract/v2/analyst/catalog.json#L1231) | 24 | `contact_id` | 0/1 | — | — |
| [`supplier_cost_break`](../../../../contract/v2/analyst/catalog.json#L1394) | 3,580 | `quote_id, threshold_units` | 1/1 | — | — |
| [`supplier_item`](../../../../contract/v2/analyst/catalog.json#L1339) | 222 | `supplier_item_id` | 0/2 | 4.3, 8.7 | — |
| [`supplier_item_approval`](../../../../contract/v2/analyst/catalog.json#L1411) | 3,580 | `approval_id` | 0/1 | 8.7 | — |
| [`supplier_item_pack`](../../../../contract/v2/analyst/catalog.json#L1358) | 225 | `supplier_item_id, pack_code` | 1/1 | — | — |
| [`supplier_item_quote`](../../../../contract/v2/analyst/catalog.json#L1375) | 3,580 | `quote_id` | 0/1 | 4.3, 8.7 | — |
| [`supplier_lead_time`](../../../../contract/v2/analyst/catalog.json#L1302) | 188 | `site_id, location_id` | 1/2 | — | — |
| [`supplier_qualification`](../../../../contract/v2/analyst/catalog.json#L1249) | 24 | `qualification_id` | 0/1 | 5.8 | — |
| [`supplier_service_review`](../../../../contract/v2/analyst/catalog.json#L1320) | 93,115 | `review_id` | 0/1 | — | — |
| [`supplier_shipment_update`](../../../../contract/v2/analyst/catalog.json#L213) | 20 | `source_id, message_id`<br>U `source_id, order_id, order_line_no, update_no` | 1/2 | — | R |
| [`supplier_shipment_update_arrival`](../../../../contract/v2/analyst/catalog.json#L663) | 21 | `source_id, arrival_id` | 0/1 + | — | R |
| [`supplier_site`](../../../../contract/v2/analyst/catalog.json#L1213) | 24 | `site_id` | 0/1 | 1.10, 5.1, 5.8 | — |
