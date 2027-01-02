"""Global venue processing: offline, read-only analysis of the existing destination catalogue.

Original catalogue tables are never written. Results go to an analytical schema of a disposable database and to a
private output directory. Nothing here merges, publishes, deactivates or deletes a destination.
"""
