# Deduplicate inbound jobs

For each customer, the service stores a job ID for every request key for one day.
When a request repeats a key during that day, return the existing job ID.

## Plan

1. Add a unique key for the customer and request key.
2. Return the existing job ID on a duplicate insert.
3. Verify two concurrent requests for the same key create one job.
