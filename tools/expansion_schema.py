"""Phase 4 table inventory and reproducible catalog rendering."""

import argparse
from collections import Counter
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "contract"
VERSION = "1.2.0"
THROUGH = "2025-12-31"
TARGET = {"sales": 32, "customers": 24, "products": 30, "suppliers": 30,
          "inventory": 28, "fulfillment": 30, "finance": 26}
TYPES = {"t": "text", "i": "integer", "d": "date", "z": "timestamp", "m": "decimal", "b": "boolean"}

# name | business purpose | primary key | ordered typed columns | foreign keys
# A foreign key uses local fields>parent table>referenced fields.
GROUPS = (
("products", "merchandise", "2002-01-01", """
merchandise_department|Organizational department accountable for an assortment.|department_id|department_id:t department_name:t|
merchandise_category|Reporting category assigned within a merchandising department.|category_id|category_id:t department_id:t category_name:t|department_id>merchandise_department>department_id
merchandise_subcategory|Finer comparison group for articles within a category.|subcategory_id|subcategory_id:t category_id:t subcategory_name:t|category_id>merchandise_category>category_id
product_brand|Consumer-facing brand registered by merchandising.|brand_id|brand_id:t brand_name:t|
brand_market|Market in which the brand is sold.|brand_id market_code|brand_id:t market_code:t market_name:t|brand_id>product_brand>brand_id
product_collection|Named merchandise collection available in a selling season.|collection_id|collection_id:t collection_name:t launch_on:d|
product_style|Design shared by a set of sellable product variants.|style_id|style_id:t brand_id:t subcategory_id:t style_name:t|brand_id>product_brand>brand_id;subcategory_id>merchandise_subcategory>subcategory_id
product_variant|Sellable SKU assignment to a design and finish.|sku|sku:t style_id:t finish:t|sku>product>sku;style_id>product_style>style_id
product_collection_item|SKU listed in a named merchandise collection.|collection_id sku|collection_id:t sku:t listed_on:d|collection_id>product_collection>collection_id;sku>product>sku
product_market_listing|Merchandise approved for sale in a specific market.|sku market_code|sku:t market_code:t listed_on:d|sku>product>sku
product_unit|Unit of measure maintained for merchandising and purchasing.|unit_code|unit_code:t unit_name:t|
product_pack|Supplier or consumer pack with its unit conversion.|pack_id|pack_id:t sku:t units_per_pack:i unit_code:t|sku>product>sku;unit_code>product_unit>unit_code
product_pack_dimension|Labeled dimensions of a packaging configuration.|pack_id|pack_id:t length_mm:i width_mm:i height_mm:i|pack_id>product_pack>pack_id
product_pack_weight|Declared net and gross mass of a pack.|pack_id|pack_id:t net_g:i gross_g:i|pack_id>product_pack>pack_id
product_material|Material code used in product specifications.|material_code|material_code:t material_name:t|
product_material_component|Recorded component material and its share of a SKU.|sku component_no|sku:t component_no:i material_code:t mass_percent:i|sku>product>sku;material_code>product_material>material_code
product_origin_declaration|Country of origin declared for a given SKU.|sku declared_on|sku:t declared_on:d country_code:t|sku>product>sku
product_safety_review|Merchandising compliance review for a SKU.|review_id|review_id:t sku:t reviewed_on:d result:t|sku>product>sku
assortment|Store assortment published by the buyer for a trading period.|assortment_id|assortment_id:t location_id:i published_on:d assortment_name:t|location_id>location>location_id
assortment_item|Dated product membership in a store assortment.|assortment_id sku|assortment_id:t sku:t active_from:d|assortment_id>assortment>assortment_id;sku>product>sku
store_range_review|Buyer review of a listed item at a store.|review_id|review_id:t assortment_id:t sku:t reviewed_on:d decision:t|assortment_id sku>assortment_item>assortment_id sku
shelf_label|Printed store shelf label for a listed SKU.|label_id|label_id:t assortment_id:t sku:t printed_on:d display_name:t|assortment_id sku>assortment_item>assortment_id sku
product_catalog_listing|Merchandising copy published for an individual product.|listing_id|listing_id:t sku:t published_on:d title:t|sku>product>sku
product_lifecycle_event|Observed lifecycle milestone for a sellable SKU.|event_id|event_id:t sku:t occurred_on:d milestone:t|sku>product>sku
product_substitute|Merchandising-approved alternative to a SKU.|sku substitute_sku|sku:t substitute_sku:t approved_on:d substitution_reason:t|sku>product>sku;substitute_sku>product>sku
product_display_assignment|Placement of a listed item on a store merchandising display.|display_id|display_id:t assortment_id:t sku:t starts_on:d display_name:t|assortment_id sku>assortment_item>assortment_id sku
"""),
("suppliers", "supplier purchasing", "2002-01-01", """
supplier_site|Supplier ship-from site used for purchasing.|site_id|site_id:t supplier_id:i city:t country_code:t|supplier_id>supplier>supplier_id
supplier_contact|Dispatch contact maintained for a supplier site.|contact_id|contact_id:t site_id:t contact_role:t mailbox:t|site_id>supplier_site>site_id
supplier_qualification|Purchasing qualification decision for a supplier site.|qualification_id|qualification_id:t site_id:t decided_on:d outcome:t|site_id>supplier_site>site_id
supplier_agreement|Commercial supply agreement applicable to a supplier site.|agreement_id|agreement_id:t site_id:t effective_from:d currency:t|site_id>supplier_site>site_id
supplier_agreement_term|Commercial clause recorded under a supply agreement.|agreement_id term_code|agreement_id:t term_code:t days:i|agreement_id>supplier_agreement>agreement_id
supplier_lead_time|Promised transit and preparation days for a supplier route.|site_id location_id|site_id:t location_id:i lead_days:i|site_id>supplier_site>site_id;location_id>location>location_id
supplier_service_review|Purchasing service review recorded for a supplier route.|review_id|review_id:t site_id:t location_id:i reviewed_on:d service_rating:i|site_id location_id>supplier_lead_time>site_id location_id
supplier_item|Supplier's article identifier for a warehouse SKU.|supplier_item_id|supplier_item_id:t supplier_id:i sku:t supplier_item_code:t|supplier_id>supplier>supplier_id;sku>product>sku
supplier_item_pack|Supplier article pack quantity for ordering.|supplier_item_id pack_code|supplier_item_id:t pack_code:t units_per_pack:i|supplier_item_id>supplier_item>supplier_item_id
supplier_item_quote|Effective quoted base cost for a supplier article.|quote_id|quote_id:t supplier_item_id:t effective_from:d unit_cost:m currency:t|supplier_item_id>supplier_item>supplier_item_id
supplier_cost_break|Volume break recorded against an article quote.|quote_id threshold_units|quote_id:t threshold_units:i unit_cost:m|quote_id>supplier_item_quote>quote_id
supplier_item_approval|Buyer decision to approve a supplier article quote.|approval_id|approval_id:t quote_id:t approved_on:d approval_state:t|quote_id>supplier_item_quote>quote_id
purchase_order_release|Buyer release of a planned purchase order.|release_id|release_id:t order_id:t released_on:d buyer_role:t|order_id>purchase_order>order_id
purchase_order_confirmation|Supplier acknowledgment of the buyer's release.|confirmation_id|confirmation_id:t release_id:t confirmed_on:d promised_on:d|release_id>purchase_order_release>release_id
purchase_order_revision|Dated amendment issued for a purchase order.|revision_id|revision_id:t order_id:t revised_on:d revision_reason:t|order_id>purchase_order>order_id
purchase_order_revision_line|Amendment entry for a specific purchase order line.|revision_id order_line_no|revision_id:t order_id:t order_line_no:i revised_qty:i|revision_id>purchase_order_revision>revision_id;order_id order_line_no>purchase_order_line>order_id line_no
inbound_delivery_notice|Supplier notice of a delivery presented to receiving.|notice_id|notice_id:t order_id:t destination_id:i advised_at:z|order_id>purchase_order>order_id;destination_id>location>location_id
inbound_delivery_notice_line|Article quantity on an inbound delivery notice.|notice_id notice_line_no|notice_id:t notice_line_no:i order_id:t order_line_no:i announced_qty:i|notice_id>inbound_delivery_notice>notice_id;order_id order_line_no>purchase_order_line>order_id line_no
receiving_appointment|Booked appointment for a notice at its destination.|appointment_id|appointment_id:t notice_id:t booked_for:z door_code:t|notice_id>inbound_delivery_notice>notice_id
receiving_check_in|Destination recognition of a delivery at the receiving door.|check_in_id|check_in_id:t appointment_id:t receiving_id:t arrived_at:z|appointment_id>receiving_appointment>appointment_id;receiving_id>goods_receipt>receiving_id
receiving_inspection|Physical quantity checked during receiving inspection.|inspection_id|inspection_id:t receiving_id:t receipt_line_no:i inspected_qty:i inspected_at:z|receiving_id receipt_line_no>goods_receipt_line>receiving_id line_no
receiving_count_variance|Difference between an initial dock count and signed receipt.|variance_id|variance_id:t inspection_id:t first_count_qty:i accepted_qty:i|inspection_id>receiving_inspection>inspection_id
receiving_variance_resolution|Supervisor disposition of a dock-count variance.|resolution_id|resolution_id:t variance_id:t resolved_at:z disposition:t|variance_id>receiving_count_variance>variance_id
"""),
("inventory", "stock management", "2002-01-01", """
storage_zone|Physical storage zone operated at a location.|zone_id|zone_id:t location_id:i zone_name:t|location_id>location>location_id
storage_aisle|Aisle identifier within a storage zone.|aisle_id|aisle_id:t zone_id:t aisle_no:t|zone_id>storage_zone>zone_id
storage_bin|Pick or reserve bin within a storage aisle.|bin_id|bin_id:t aisle_id:t bin_code:t capacity_units:i|aisle_id>storage_aisle>aisle_id
storage_bin_profile|Handling characteristics assigned to a physical bin.|profile_id|profile_id:t bin_id:t handling_class:t max_stack:i|bin_id>storage_bin>bin_id
store_display_zone|Customer-facing display or collection area at a store.|display_zone_id|display_zone_id:t location_id:i zone_name:t|location_id>location>location_id
receiving_door|Receiving door registered at a stocking location.|door_id|door_id:t location_id:i door_code:t|location_id>location>location_id
lot_receiving_label|Supplier lot marking applied to a received warehouse lot.|label_id|label_id:t lot_id:t receiving_id:t supplier_lot_code:t|lot_id>stock_lot>lot_id;receiving_id>goods_receipt>receiving_id
stock_putaway|Putaway of a received lot into a named storage bin.|putaway_id|putaway_id:t lot_id:t bin_id:t receiving_id:t units:i put_away_at:z|lot_id>stock_lot>lot_id;bin_id>storage_bin>bin_id;receiving_id>goods_receipt>receiving_id
lot_condition_review|Condition observation recorded for a stored lot.|review_id|review_id:t lot_id:t observed_at:z condition_code:t|lot_id>stock_lot>lot_id
inventory_hold|Temporary restriction on a lot pending inspection.|hold_id|hold_id:t lot_id:t placed_at:z hold_reason:t|lot_id>stock_lot>lot_id
inventory_hold_release|Release of a lot restriction after disposition.|release_id|release_id:t hold_id:t released_at:z released_qty:i|hold_id>inventory_hold>hold_id
inventory_availability_observation|Available on-hand units observed at bin and lot grain.|bin_id lot_id observed_at|bin_id:t lot_id:t observed_at:z available_qty:i|bin_id>storage_bin>bin_id;lot_id>stock_lot>lot_id
stock_count_session|Count session opened at a stocking location.|session_id|session_id:t location_id:i counted_at:z count_reason:t|location_id>location>location_id
stock_count_task|Bin and lot assigned for physical counting in a session.|task_id|task_id:t session_id:t bin_id:t lot_id:t|session_id>stock_count_session>session_id;bin_id>storage_bin>bin_id;lot_id>stock_lot>lot_id
stock_count_observation|Counter's initial recorded units for an assigned count.|observation_id|observation_id:t task_id:t counted_units:i observed_at:z|task_id>stock_count_task>task_id
stock_count_recount|Independent recount for a count task requiring review.|recount_id|recount_id:t task_id:t recounted_units:i recounted_at:z|task_id>stock_count_task>task_id
stock_count_adjustment|Approved correction to a previously recorded count.|adjustment_id|adjustment_id:t observation_id:t recount_id:t corrected_units:i|observation_id>stock_count_observation>observation_id;recount_id>stock_count_recount>recount_id
stock_count_signoff|Supervisor approval of a corrected count observation.|signoff_id|signoff_id:t session_id:t adjustment_id:t signed_at:z|session_id>stock_count_session>session_id;adjustment_id>stock_count_adjustment>adjustment_id
replenishment_policy|Reorder parameters assigned to a listed store item.|policy_id|policy_id:t assortment_id:t sku:t reorder_units:i target_units:i|assortment_id sku>assortment_item>assortment_id sku
replenishment_review|Review of whether a listed item needs replenishment.|review_id|review_id:t policy_id:t reviewed_on:d requested_units:i|policy_id>replenishment_policy>policy_id
stock_transfer_request|Proposed replenishment transfer between stocking locations.|transfer_id|transfer_id:t from_location_id:i to_location_id:i requested_on:d|from_location_id>location>location_id;to_location_id>location>location_id
stock_transfer_request_line|SKU and requested units on a proposed transfer.|transfer_id line_no|transfer_id:t line_no:i sku:t requested_units:i|transfer_id>stock_transfer_request>transfer_id;sku>product>sku
stock_transfer_approval|Approval and scheduling decision for a proposed transfer.|approval_id|approval_id:t transfer_id:t approval_state:t scheduled_on:d|transfer_id>stock_transfer_request>transfer_id
"""),
("sales", "selling and merchandising", "2002-01-01", """
store_register|Physical or logical register operated by a selling location.|register_id|register_id:t store_id:i source_id:t till_no:t|store_id>location>location_id;source_id>source_system>source_id
register_session|Trading-day session on a store register.|session_id|session_id:t register_id:t trading_date:d opened_at:z|register_id>store_register>register_id
register_session_close|Register close recorded by a supervisor.|session_id|session_id:t closed_at:z close_status:t|session_id>register_session>session_id
register_receipt_issue|Issuance of a qualified receipt during a register session.|source_id store_id till_no trading_date receipt_no|source_id:t store_id:i till_no:t trading_date:d receipt_no:t session_id:t issued_at:z|source_id store_id till_no trading_date receipt_no>store_sale_receipt>source_id store_id till_no trading_date receipt_no;session_id>register_session>session_id
receipt_print_event|Paper or electronic copy produced for a store receipt.|print_id|print_id:t source_id:t store_id:i till_no:t trading_date:d receipt_no:t printed_at:z medium:t|source_id store_id till_no trading_date receipt_no>store_sale_receipt>source_id store_id till_no trading_date receipt_no
sale_service_area|Selling area responsible for a transaction at a store.|area_id|area_id:t location_id:i area_name:t|location_id>location>location_id
receipt_service_area_assignment|Assignment of a receipt to a store service area.|assignment_id|assignment_id:t area_id:t source_id:t store_id:i till_no:t trading_date:d receipt_no:t|area_id>sale_service_area>area_id;source_id store_id till_no trading_date receipt_no>store_sale_receipt>source_id store_id till_no trading_date receipt_no
price_book|Currency-specific set of merchandise prices for a selling location.|price_book_id|price_book_id:t location_id:i currency:t book_name:t|location_id>location>location_id
price_book_version|Effective edition of a location price book.|version_id|version_id:t price_book_id:t effective_from:d effective_to:d|price_book_id>price_book>price_book_id
price_book_item|Effective unit list price for a SKU in a price book version.|version_id sku|version_id:t sku:t list_price:m|version_id>price_book_version>version_id;sku>product>sku
store_sale_line_price|Price lookup used for an observed store sale line.|source_id store_id till_no trading_date receipt_no line_no|source_id:t store_id:i till_no:t trading_date:d receipt_no:t line_no:i version_id:t sku:t unit_price:m|source_id store_id till_no trading_date receipt_no line_no>store_sale_line>source_id store_id till_no trading_date receipt_no line_no;version_id sku>price_book_item>version_id sku
sales_campaign|Commercial campaign authorized for a store period.|campaign_id|campaign_id:t location_id:i starts_on:d ends_on:d campaign_name:t|location_id>location>location_id
sales_campaign_item|Product included in a store campaign and its offered unit discount.|campaign_id sku|campaign_id:t sku:t unit_discount:m|campaign_id>sales_campaign>campaign_id;sku>product>sku
sales_campaign_approval|Approval event for a commercial campaign.|approval_id|approval_id:t campaign_id:t approved_on:d approver_role:t|campaign_id>sales_campaign>campaign_id
sales_campaign_placement|Media placement communicating a store campaign.|placement_id|placement_id:t campaign_id:t area_id:t placed_on:d|campaign_id>sales_campaign>campaign_id;area_id>sale_service_area>area_id
"""),
("sales", "web checkout", "2011-01-01", """
web_checkout|Checkout session that produced a web order.|checkout_id|checkout_id:t web_order_id:t opened_at:z device_class:t|web_order_id>web_order>web_order_id
web_checkout_line|Selected article and units at web checkout.|checkout_id line_no|checkout_id:t line_no:i web_order_id:t sku:t selected_qty:i|checkout_id>web_checkout>checkout_id;web_order_id line_no>web_order_line>web_order_id line_no;sku>product>sku
web_checkout_contact|Delivery contact snapshot retained for a checkout.|checkout_id|checkout_id:t contact_country:t contact_region:t|checkout_id>web_checkout>checkout_id
web_checkout_delivery_option|Delivery or collection option chosen at checkout.|checkout_id option_no|checkout_id:t option_no:i option_code:t selected_at:z|checkout_id>web_checkout>checkout_id
web_order_confirmation|Confirmation delivered for an accepted web order.|confirmation_id|confirmation_id:t web_order_id:t confirmed_at:z medium:t|web_order_id>web_order>web_order_id
web_order_status_event|Observed order status transition after placement.|event_id|event_id:t web_order_id:t status_code:t occurred_at:z|web_order_id>web_order>web_order_id
"""),
("sales", "regional sales reporting", "2018-01-01", """
regional_pos_feed_file|File accepted from a regional till reporting feed.|file_id|file_id:t reporting_source_id:t loaded_at:z|reporting_source_id>source_system>source_id
regional_pos_feed_file_line|Receipt-line record carried in a regional feed file.|file_id record_no|file_id:t record_no:i source_id:t store_id:i till_no:t trading_date:d receipt_no:t line_no:i local_item_code:t quantity:i line_amount:m discount_amount:m?|file_id>regional_pos_feed_file>file_id;source_id store_id till_no trading_date receipt_no line_no>store_sale_line>source_id store_id till_no trading_date receipt_no line_no
regional_pos_stream_batch|Accepted checkpoint batch from regional till streaming.|stream_batch_id|stream_batch_id:t reporting_source_id:t loaded_at:z|reporting_source_id>source_system>source_id
regional_pos_stream_line|Receipt-line update carried at a stream offset.|stream_batch_id stream_offset|stream_batch_id:t stream_offset:i source_id:t store_id:i till_no:t trading_date:d receipt_no:t line_no:i local_item_code:t quantity:i line_amount:m discount_amount:m?|stream_batch_id>regional_pos_stream_batch>stream_batch_id;source_id store_id till_no trading_date receipt_no line_no>store_sale_line>source_id store_id till_no trading_date receipt_no line_no
"""),
("customers", "account and loyalty", "2009-01-01", """
customer_profile|Customer profile maintained separately from local account identifiers.|customer_id|customer_id:i preferred_language:t created_on:d|customer_id>customer>customer_id
customer_name|Versioned display name recorded for a customer profile.|name_id|name_id:t customer_id:i recorded_on:d given_name:t family_name:t|customer_id>customer_profile>customer_id
customer_contact|Recorded customer contact endpoint and channel.|contact_id|contact_id:t customer_id:i contact_channel:t contact_value:t|customer_id>customer_profile>customer_id
customer_contact_verification|Verification event for a customer contact endpoint.|verification_id|verification_id:t contact_id:t verified_at:z verification_method:t|contact_id>customer_contact>contact_id
customer_address|Postal locality attached to the identified customer profile.|address_id|address_id:t customer_id:i city:t region_code:t country_code:t|customer_id>customer_profile>customer_id
customer_address_usage|Business role assigned to an address since a date.|address_id usage_code|address_id:t usage_code:t effective_from:d|address_id>customer_address>address_id
customer_identity_review|Review of a local account's association to a customer.|review_id|review_id:t customer_id:i source_id:t customer_no:t reviewed_at:z review_state:t|customer_id>customer_profile>customer_id;source_id customer_no>customer_account>source_id customer_no
contact_permission_type|Recorded category of customer contact permission.|permission_code|permission_code:t permission_name:t|
customer_contact_preference|Customer preference for a permission category.|customer_id permission_code|customer_id:i permission_code:t preferred_channel:t|customer_id>customer_profile>customer_id;permission_code>contact_permission_type>permission_code
customer_consent_event|Dated customer decision about a contact permission.|consent_id|consent_id:t customer_id:i permission_code:t decided_at:z granted:b|customer_id>customer_profile>customer_id;permission_code>contact_permission_type>permission_code
contact_suppression|Customer-level suspension of a communication category.|suppression_id|suppression_id:t customer_id:i permission_code:t suppressed_at:z suppression_reason:t|customer_id>customer_profile>customer_id;permission_code>contact_permission_type>permission_code
loyalty_program|Named program operated by a loyalty source.|program_id|program_id:t source_id:t program_name:t|source_id>source_system>source_id
loyalty_membership|Local account membership in a particular loyalty program.|program_id source_id customer_no|program_id:t source_id:t customer_no:t joined_on:d|program_id>loyalty_program>program_id;source_id customer_no>customer_account>source_id customer_no
loyalty_tier_rule|Published threshold for reaching a program tier.|program_id tier_name effective_from|program_id:t tier_name:t effective_from:d qualifying_points:i|program_id>loyalty_program>program_id
loyalty_points_award|Points credited for a qualified store receipt.|award_id|award_id:t program_id:t account_source_id:t customer_no:t source_id:t store_id:i till_no:t trading_date:d receipt_no:t points:i|program_id account_source_id customer_no>loyalty_membership>program_id source_id customer_no;source_id store_id till_no trading_date receipt_no>store_sale_receipt>source_id store_id till_no trading_date receipt_no
loyalty_reward|Reward offered by a program for a points price.|reward_id|reward_id:t program_id:t reward_name:t points_cost:i|program_id>loyalty_program>program_id
loyalty_reward_redemption|Use of accumulated points to obtain a program reward.|redemption_id|redemption_id:t reward_id:t award_id:t redeemed_at:z points_spent:i|reward_id>loyalty_reward>reward_id;award_id>loyalty_points_award>award_id
loyalty_points_statement|Closing points activity summary for a membership period.|statement_id|statement_id:t program_id:t source_id:t customer_no:t through_on:d earned_points:i redeemed_points:i|program_id source_id customer_no>loyalty_membership>program_id source_id customer_no
loyalty_tier_assessment|Review of a membership against its effective tier rules.|assessment_id|assessment_id:t program_id:t source_id:t customer_no:t assessed_at:z observed_tier:t|program_id source_id customer_no>loyalty_membership>program_id source_id customer_no
loyalty_reward_delivery|Confirmation that a redeemed reward was delivered.|delivery_id|delivery_id:t redemption_id:t delivered_at:z delivery_channel:t|redemption_id>loyalty_reward_redemption>redemption_id
"""),
("fulfillment", "shipments and delivery", "2011-01-01", """
warehouse_pick_wave|Scheduled work wave allocating orders to warehouse pickers.|wave_id|wave_id:t location_id:i wave_at:z|location_id>location>location_id
warehouse_pick_task|Picking work for a shipment allocation in a wave.|task_id|task_id:t wave_id:t shipment_id:t shipment_line_no:i requested_units:i|wave_id>warehouse_pick_wave>wave_id;shipment_id shipment_line_no>outbound_shipment_line>shipment_id line_no
warehouse_pick_confirmation|Observed quantity confirmed by the picker for a task.|confirmation_id|confirmation_id:t task_id:t picked_units:i confirmed_at:z|task_id>warehouse_pick_task>task_id
warehouse_pack_station|Packing station operated within a shipping location.|station_id|station_id:t location_id:i station_code:t|location_id>location>location_id
shipment_package|Physical package associated with an outbound shipment.|package_id|package_id:t shipment_id:t station_id:t package_label:t packed_at:z|shipment_id>outbound_shipment>shipment_id;station_id>warehouse_pack_station>station_id
shipment_package_item|Product allocation packed into a physical shipment package.|package_id item_no|package_id:t item_no:i shipment_id:t shipment_line_no:i packed_qty:i|package_id>shipment_package>package_id;shipment_id shipment_line_no>outbound_shipment_line>shipment_id line_no
package_seal_event|Seal applied at the end of package assembly.|seal_id|seal_id:t package_id:t sealed_at:z seal_code:t|package_id>shipment_package>package_id
package_weight_observation|Scale reading recorded for a packed shipping unit.|observation_id|observation_id:t package_id:t weighed_at:z gross_g:i|package_id>shipment_package>package_id
fulfillment_allocation|Quantity allocated from a shipping site to a web order line.|allocation_id|allocation_id:t web_order_id:t order_line_no:i shipment_id:t shipment_line_no:i allocated_qty:i|web_order_id order_line_no>web_order_line>web_order_id line_no;shipment_id shipment_line_no>outbound_shipment_line>shipment_id line_no
fulfillment_allocation_status|Dated status of an order-line allocation.|event_id|event_id:t allocation_id:t status_code:t occurred_at:z|allocation_id>fulfillment_allocation>allocation_id
shipment_loading|Loading of a package for carrier handoff.|loading_id|loading_id:t package_id:t loaded_at:z loading_door:t|package_id>shipment_package>package_id
parcel_carrier|Carrier selected to transport packed orders.|carrier_id|carrier_id:t carrier_name:t|
parcel_service|Named parcel service offered by a carrier.|service_id|service_id:t carrier_id:t service_name:t promised_days:i|carrier_id>parcel_carrier>carrier_id
parcel_label|Carrier tracking label issued to a physical package.|parcel_id|parcel_id:t package_id:t service_id:t tracking_no:t|package_id>shipment_package>package_id;service_id>parcel_service>service_id
parcel_tracking_event|Carrier scan for an individual tracked parcel.|parcel_id event_no|parcel_id:t event_no:i scanned_at:z status_code:t|parcel_id>parcel_label>parcel_id
parcel_delivery_attempt|Recorded delivery attempt at the destination.|attempt_id|attempt_id:t parcel_id:t attempted_at:z outcome:t|parcel_id>parcel_label>parcel_id
parcel_delivery_proof|Proof of delivery associated with a successful attempt.|proof_id|proof_id:t attempt_id:t signed_at:z recipient_role:t|attempt_id>parcel_delivery_attempt>attempt_id
carrier_performance_review|Observed transit result reviewed against the parcel service.|review_id|review_id:t parcel_id:t reviewed_at:z elapsed_days:i|parcel_id>parcel_label>parcel_id
"""),
("fulfillment", "collection and returns", "2020-01-01", """
pickup_notification|Notification sent when a web reservation is ready for collection.|notification_id|notification_id:t reservation_id:t sent_at:z channel:t|reservation_id>web_order_reservation>reservation_id
pickup_hold_slot|Store hold slot assigned to reserved merchandise.|slot_id|slot_id:t reservation_id:t hold_code:t expires_at:z|reservation_id>web_order_reservation>reservation_id
pickup_counter_check|Counter identity check recorded at a completed pickup.|check_id|check_id:t pickup_id:t checked_at:z check_method:t|pickup_id>web_order_pickup>pickup_id
return_authorization|Store authorization for a merchandise return received at the counter.|authorization_id|authorization_id:t return_id:t authorized_at:z reason_code:t|return_id>return_header>return_id
return_condition_check|Physical condition of the returned units checked at intake.|check_id|check_id:t return_id:t line_no:i checked_at:z condition_code:t|return_id line_no>return_line>return_id line_no
return_disposition|Operational decision to restock or hold a returned line.|disposition_id|disposition_id:t check_id:t disposition_code:t decided_at:z|check_id>return_condition_check>check_id
return_restock_confirmation|Confirmation of a physical restock against a return disposition.|confirmation_id|confirmation_id:t disposition_id:t movement_id:t confirmed_at:z|disposition_id>return_disposition>disposition_id;movement_id>stock_movement>movement_id
return_counter_receipt|Acknowledgment issued by a store for a returned order line.|counter_receipt_id|counter_receipt_id:t return_id:t issued_at:z medium:t|return_id>return_header>return_id
"""),
("finance", "accounting and settlements", "2002-01-01", """
ledger_account|Account maintained in the warehouse chart of accounts.|account_code|account_code:t account_name:t account_class:t|
legal_entity|Reporting entity responsible for warehouse financial postings.|entity_id|entity_id:t legal_name:t base_currency:t|
currency_definition|Currency and minor-unit convention used by financial systems.|currency_code|currency_code:t minor_units:i currency_name:t|
accounting_close_event|Finance event recording a period's close for an entity.|close_id|close_id:t period_id:t entity_id:t closed_at:z|period_id>accounting_period>period_id;entity_id>legal_entity>entity_id
journal_approval|Approval recorded against a journal entry by finance.|approval_id|approval_id:t entry_id:t approved_at:z approver_role:t|entry_id>ledger_entry>entry_id
supplier_invoice|Supplier's payable invoice for goods billed to the retailer.|invoice_id|invoice_id:t supplier_id:i invoice_on:d currency:t|supplier_id>supplier>supplier_id;currency>currency_definition>currency_code
supplier_invoice_line|Billed quantity and charge for a purchase-order line.|invoice_id line_no|invoice_id:t line_no:i order_id:t order_line_no:i billed_qty:i unit_cost:m line_amount:m|invoice_id>supplier_invoice>invoice_id;order_id order_line_no>purchase_order_line>order_id line_no
supplier_invoice_receipt_match|Signed receiving line matched to a supplier invoice line.|match_id|match_id:t invoice_id:t invoice_line_no:i receiving_id:t receipt_line_no:i matched_qty:i|invoice_id invoice_line_no>supplier_invoice_line>invoice_id line_no;receiving_id receipt_line_no>goods_receipt_line>receiving_id line_no
payable_due_schedule|Scheduled due date and liability amount for an invoice.|schedule_id|schedule_id:t invoice_id:t due_on:d due_amount:m|invoice_id>supplier_invoice>invoice_id
invoice_approval|Approval to release an invoice liability for payment.|approval_id|approval_id:t invoice_id:t approved_on:d approver_role:t|invoice_id>supplier_invoice>invoice_id
supplier_remittance|Payment remittance referencing an invoice due schedule.|remittance_id|remittance_id:t schedule_id:t paid_on:d paid_amount:m|schedule_id>payable_due_schedule>schedule_id
payment_processor|Processor or clearing route assigned to a tender settlement.|processor_id|processor_id:t processor_name:t payment_channel:t|
tender_settlement_batch|Processor settlement batch submitted by a store for a day.|batch_id|batch_id:t processor_id:t location_id:i settled_on:d|processor_id>payment_processor>processor_id;location_id>location>location_id
tender_settlement_item|Independent clearing record linked to a receipt tender.|item_id|item_id:t batch_id:t source_id:t store_id:i till_no:t trading_date:d receipt_no:t tender_no:i cleared_amount:m|batch_id>tender_settlement_batch>batch_id;source_id store_id till_no trading_date receipt_no tender_no>store_receipt_tender>source_id store_id till_no trading_date receipt_no tender_no
refund_payment_instruction|Instruction sent to settle a recorded refund.|instruction_id|instruction_id:t refund_id:t instructed_at:z payment_amount:m|refund_id>refund>refund_id
refund_settlement|Clearing confirmation and amount for a refund instruction.|settlement_id|settlement_id:t instruction_id:t settled_at:z settled_amount:m|instruction_id>refund_payment_instruction>instruction_id
refund_journal_link|Finance reconciliation of a refund to its journal entry.|link_id|link_id:t refund_id:t entry_id:t reconciled_amount:m|refund_id>refund>refund_id;entry_id>ledger_entry>entry_id
bank_account|Bank account used for store and supplier settlement.|bank_account_id|bank_account_id:t entity_id:t currency:t account_name:t|entity_id>legal_entity>entity_id;currency>currency_definition>currency_code
bank_statement_line|Observed bank clearing record for a tender batch.|statement_line_id|statement_line_id:t bank_account_id:t batch_id:t posted_on:d cleared_amount:m|bank_account_id>bank_account>bank_account_id;batch_id>tender_settlement_batch>batch_id
cash_reconciliation|Finance comparison of a bank clearing and a tender batch.|reconciliation_id|reconciliation_id:t statement_line_id:t batch_id:t checked_on:d variance:m|statement_line_id>bank_statement_line>statement_line_id;batch_id>tender_settlement_batch>batch_id
"""),
)


def _group_tables(domain, process, first, raw):
    for line in raw.strip().splitlines():
        name, purpose, key, declaration, relations = (part.strip() for part in line.split("|"))
        columns = []
        for token in declaration.split():
            field, kind = token.split(":")
            column = {"name": field, "type": TYPES[kind[0]], "nullable": kind.endswith("?")}
            if kind.startswith("m"):
                column.update(precision=14, scale=2)
            columns.append(column)
        foreign = []
        for relation in filter(None, relations.split(";")):
            local, table, target = relation.split(">")
            foreign.append({"columns": local.split(), "table": table, "references": target.split()})
        yield process, {"name": name, "domain": domain, "description": purpose,
                        "grain": f"One {name.replace('_', ' ')} record per {', '.join(key.split())}.",
                        "coverage": {"from": first, "through": THROUGH}, "columns": columns,
                        "primary_key": key.split(), "unique_keys": [], "foreign_keys": foreign}


def catalogs():
    legacy = json.loads((ROOT / "v1.1/analyst/catalog.json").read_text())
    added = [pair for group in GROUPS for pair in _group_tables(*group)]
    catalog = {"catalog_version": VERSION, "tables": [*legacy["tables"], *(table for _, table in added)]}
    counts = Counter(table["domain"] for table in catalog["tables"] if table["domain"] != "reference")
    if counts != TARGET or len({table["name"] for table in catalog["tables"]}) != 201:
        raise ValueError(f"expansion inventory has incorrect counts: {dict(counts)}")
    return legacy, catalog, dict((table["name"], process) for process, table in added)


def inventory_markdown(legacy, catalog, processes):
    base = {table["name"] for table in legacy["tables"]}
    lines = ["# Alder House expansion inventory", "",
             "Count each populated business relation once by primary domain. The source system directory is shared reference data.",
             "The new records use ordinary linked cohorts up to eight examples per eligible era in small and 64 in full, plus fixed controls.",
             "Reference and status relations follow the number of distinct parent entities. The regional extracts cover their actual feed windows.",
             "",
             "| Domain | Table | Business purpose and fixed-seed witness | Grain | Coverage from | Volume basis | Consuming relationship |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for table in sorted(catalog["tables"], key=lambda row: (row["domain"], row["name"])):
        name = table["name"]
        related = ", ".join(fk["table"] for fk in table["foreign_keys"])
        if not related:
            related = ", ".join(sorted(other["name"] for other in catalog["tables"] if any(
                fk["table"] == name for fk in other["foreign_keys"])))
        if name == "ledger_account":
            related = "ledger_line by account code"
        witness = "Phase 3 baseline" if name in base else f"{processes[name]} cohort, seed 2002"
        volume = "Profile recipe" if name in base else "Regional feed coverage" if processes[name] == "regional sales reporting" else "Eligible distinct cohort keys"
        lines.append(f"| {table['domain']} | `{name}` | {table['description']} {witness}. | "
                     f"{', '.join(table['primary_key'])} | {table['coverage']['from']} | {volume} | {related or 'Business reference lookup'} |")
    return "\n".join(lines) + "\n"


def catalog_text(catalog):
    tables = []
    for table in catalog["tables"]:
        fields = []
        for key, value in table.items():
            if isinstance(value, list) and value and isinstance(value[0], dict):
                formatted = "[\n" + ",\n".join("        " + json.dumps(item, ensure_ascii=False) for item in value) + "\n      ]"
            else:
                formatted = json.dumps(value, ensure_ascii=False)
            fields.append(f'      "{key}": {formatted}')
        tables.append("    {\n" + ",\n".join(fields) + "\n    }")
    return '{"catalog_version": "' + catalog["catalog_version"] + '", "tables": [\n' + ",\n".join(tables) + "\n]}\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    legacy, catalog, processes = catalogs()
    files = {
        ROOT / "v1.2/analyst/catalog.json": catalog_text(catalog),
        ROOT / "v1.2/maintainer/inventory.md": inventory_markdown(legacy, catalog, processes),
    }
    for path, contents in files.items():
        if args.check:
            if path.read_text(encoding="utf-8") != contents:
                parser.error(f"stale generated file {path}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(contents, encoding="utf-8")


if __name__ == "__main__":
    main()
