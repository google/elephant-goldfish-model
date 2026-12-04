# Concepts Brief

## Problem

One tenant can exhaust the ingress API's shared request capacity.

## Goals

- Give each tenant a separate request budget.
- Return HTTP 429 when a tenant reaches its limit.

## Alternatives Considered

- Per-node counters are easy to deploy but let limits vary with traffic distribution.
- A shared counter keeps the limit consistent across nodes.

## Open Questions

- How long should a request budget window last?
