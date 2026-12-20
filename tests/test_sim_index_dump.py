"""Check the PostgreSQL archive boundary without opening a database."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.release_evidence import dump_metadata
from tools.warehouse_contract import ContractError


def index_block(table, columns):
    name = f"idx_{table}_{'_'.join(columns)}"
    return (f"-- Name: {name}; Type: INDEX; Schema: warehouse; Owner: -\n--\n\n"
            f"CREATE INDEX {name} ON warehouse.{table} USING btree ({', '.join(columns)});\n\n")


class IndexDumpTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "warehouse.sql"
        self.orders = index_block("web_order", ("placed_at", "web_order_id"))
        self.others = (
            index_block("outbound_shipment_line", ("web_order_id", "order_line_no"))
            + index_block("goods_receipt_line", ("order_id", "order_line_no"))
            + index_block("store_sale_line", ("trading_date",))
            + index_block("store_sale_receipt", ("trading_date",))
            + index_block("store_inventory_daily", ("store_id", "trading_date"))
        )

    def test_requires_all_six_indexes_and_skips_copy_data(self):
        copy = "COPY warehouse.web_order (web_order_id) FROM stdin;\n"
        data = "CREATE INDEX example\n-- Name: example; Type: INDEX; Schema: warehouse; Owner: -\n\\.\n"
        ddl = self.others + self.orders
        self.path.write_text("\\restrict key\n" + copy + data + ddl + "\\unrestrict key\n")
        self.assertEqual(dump_metadata(self.path, "2.0.0"), ((copy + ddl).encode(), ["web_order"]))
        with self.assertRaises(ContractError):
            dump_metadata(self.path)
        self.path.write_text(copy + data)
        self.assertEqual(dump_metadata(self.path), (copy.encode(), ["web_order"]))
        with self.assertRaisesRegex(ContractError, "missing index"):
            dump_metadata(self.path, "2.0.0")

    def test_rejects_missing_duplicate_extra_or_modified_indexes(self):
        header, statement = self.orders.split("\n\n", 1)
        for problem, replacement in (
            ("missing", ""),
            ("duplicate", self.orders * 2),
            ("extra", self.orders + index_block("web_order", ("placed_at",))),
            ("missing header", statement),
            ("missing statement", header + "\n"),
            ("extra statement", self.orders + statement),
            ("name", self.orders.replace("CREATE INDEX idx_", "CREATE INDEX other_")),
            ("table", self.orders.replace("ON warehouse.web_order", "ON warehouse.web_order_line")),
            ("schema", self.orders.replace("Schema: warehouse", "Schema: -")),
            ("order", self.orders.replace("placed_at, web_order_id", "web_order_id, placed_at")),
            ("unique", self.orders.replace("CREATE INDEX", "CREATE UNIQUE INDEX")),
            ("predicate", self.orders.replace(");", ") WHERE placed_at IS NOT NULL;")),
            ("method", self.orders.replace("btree", "hash")),
        ):
            with self.subTest(problem=problem):
                self.path.write_text(self.others + replacement)
                with self.assertRaises(ContractError):
                    dump_metadata(self.path, "2.0.0")
