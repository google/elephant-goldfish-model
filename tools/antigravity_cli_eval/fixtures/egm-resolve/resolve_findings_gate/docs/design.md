# Inbound job queue
Accept each well-formed job and return its ID.

Workers poll the queue every second. A failed job remains available for retry.
