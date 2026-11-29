-- The kit reads offers.outbox by subject: a legacy_id re-import (above_tombstone) looks up the highest version this
-- subject already sent. Without an index that is a scan of the whole outbox on every such import.
-- CREATE INDEX blocks outbox writes while it builds; give up rather than queue behind a long publisher batch.
SET LOCAL lock_timeout = '5s';
CREATE INDEX IF NOT EXISTS outbox_subject ON offers.outbox (subject);
