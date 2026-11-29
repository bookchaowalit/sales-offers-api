"""The kit reads the outbox by subject (a legacy_id re-import moves the row above its tombstone): keep it indexed."""


def test_outbox_is_indexed_by_subject(harness):
    rows = harness.superuser(
        "SELECT indexdef FROM pg_indexes"
        " WHERE schemaname = %s AND tablename = 'outbox' AND indexname = 'outbox_subject'",
        (harness.cell.schema,),
    )
    assert len(rows) == 1
    assert rows[0][0].endswith("USING btree (subject)")
