# File export limits

The export service allows 50 records per page by default. Invalid limits return
HTTP 400. The export worker retries transient failures twice.

Implementation: [export settings](../../src/export_settings.py).
