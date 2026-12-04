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
4. **Unrecognized Extension Selection**:
   - Target a tree with a non-test `.jl` or `.adoc` file, a selected `.css` file, and a selected binary `.parquet` file.
   - Verify the inventory excludes test-only paths, offers `None (keep default recognized extensions)`, and records counts and representative paths.
   - Select the extensions, then verify workers receive `included_extensions`, scouts read selected text files, and report unreadable binary files without reading their contents.
