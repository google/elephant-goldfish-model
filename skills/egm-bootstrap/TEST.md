# Verification and Evaluation Commands for `egm-bootstrap`

Frontmatter and link checks run in `pytest tests/unit` (see [TESTING.md](../../TESTING.md)).

## Manual Verification Scenarios

1. **Small Tree Execution (Sequential)**:
   - Target a directory with 2-5 subdirectories.
   - Verify that the root processes directories sequentially; read-only scouts may still be delegated.
   - Verify generated `README.md` files contain Interface, Invariants, Side Effects, and relative links.
2. **Safety Gate Threshold (>15 Subdirectories)**:
   - Target a directory with 16+ subdirectories.
   - Verify that discovery pauses upon reaching >15 directories and requests user confirmation in chat before proceeding.
   - Verify that the question states the cost: up to 5 parallel workers and at least one scout per code directory.
3. **Inline Scout Fallback**:
   - Run in an environment without task delegation tools.
   - Verify that the agent reads source files and performs the scout steps inline, then generates and checks the contracts.
   - Repeat with more than 15 directories and verify that the user confirmation gate still applies.
4. **Unrecognized Extension Warning and Follow-Up Inclusion**:
   - Target a tree containing non-test `.jl`, `.css`, `.adoc`, binary `.parquet`, an extensionless `Makefile`, an existing `README.md` contract, and a `tests/fixture.xyz` file.
   - Verify the default run emits a concise non-blocking warning for omitted extensions and `<no-extension>` only in directories that pruning drops (excluding `tests/` and `README.md`), notes follow-up `included_extensions`, and proceeds without prompting to select extensions.
   - Re-run or follow up with `included_extensions` containing `.jl`, `.css`, `.parquet`, `<no-extension>`, and `.md`, and verify workers receive `included_extensions`, scouts read `.jl`, `.css`, and `Makefile` in `files_read`, `README.md` stays excluded from source, and binary `.parquet` is warned about without being assigned to scouts or triggering `Documentation incomplete`.
