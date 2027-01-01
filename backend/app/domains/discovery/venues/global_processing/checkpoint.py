"""Lane A (spec 11, 30, 32-07): durable run state in the output directory (07_RECOVERY).

A checkpoint records snapshot id, input checksums, code and rule version, chunk size, completed and failed
partitions, output location and record counts. Resume refuses a checkpoint whose snapshot, code, rule version or
chunk size differ. Writes are atomic (temporary file, fsync, rename).
"""
