"""KNIME node for visual verification of the DVC-prepared partitions."""
from pathlib import Path

import knime.extension as knext
from audit_logic import split_audit


@knext.node(name="Dini Meak Split Audit", node_type=knext.NodeType.TRANSFORMER,
            icon_path="../icons/icon.png", category="/")
@knext.input_table(name="Trigger", description="The template Table Creator starts the audit")
@knext.output_table(name="Partition checks", description="Actual row counts, target and checksum checks")
class SplitAuditNode:
    """Check the three fixed NYC partitions produced by DVC without mixing them."""

    def configure(self, configure_context, input_schema):
        return knext.Schema.from_columns([
            knext.Column(knext.string(), "split"),
            knext.Column(knext.int64(), "rows"),
            knext.Column(knext.int64(), "expected_rows"),
            knext.Column(knext.bool_(), "row_count_matches"),
            knext.Column(knext.bool_(), "schema_ok"),
            knext.Column(knext.bool_(), "target_positive"),
            knext.Column(knext.bool_(), "sha256_matches"),
            knext.Column(knext.double(), "target_median_minutes"),
            knext.Column(knext.string(), "domain"),
        ])

    def execute(self, exec_context, input_table):
        if exec_context.is_canceled():
            raise RuntimeError("Execution canceled")
        result = split_audit(Path(__file__).resolve().parents[3])
        if not result[["row_count_matches", "schema_ok", "target_positive", "sha256_matches"]].all().all():
            exec_context.set_warning("One or more DVC partition checks failed")
        return knext.Table.from_pandas(result)


@knext.node(name="Dini Meak MENPS Audit", node_type=knext.NodeType.TRANSFORMER,
            icon_path="../icons/icon.png", category="/")
@knext.input_table(name="Trigger", description="Table Creator triggers the MENPS audit")
@knext.output_table(name="MENPS", description="Counts after checksum and split validation")
class MenpsAuditNode:
    """Check unique school addresses, classes and fixed split sizes for July 2026."""

    def configure(self, configure_context, input_schema):
        return knext.Schema.from_columns([knext.Column(knext.string(), "split")] + [
            knext.Column(knext.int64(), key) for key in ("addresses", "regions", "smallest_class")
        ])

    def execute(self, exec_context, input_table):
        from audit_logic import menps_audit
        return knext.Table.from_pandas(menps_audit(Path(__file__).resolve().parents[3]))
