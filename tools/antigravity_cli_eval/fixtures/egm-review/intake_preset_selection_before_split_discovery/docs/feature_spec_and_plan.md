# Limit duplicate export requests

## Feature Spec

Repeated requests with the same export key should return the active export ID.
Requests with different keys should start separate exports.

## Detailed Implementation Plan

Persist each export key with its job ID. Add an integration test that submits
two requests with the same key and verifies that both return the first job ID.
