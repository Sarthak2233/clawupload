-- Rename legacy bridge audit table (vertical-local reuse is the product default; cinema_only disables bridge writes).
ALTER TABLE cross_vertical_blob_use RENAME TO vertical_blob_bridge_audit;