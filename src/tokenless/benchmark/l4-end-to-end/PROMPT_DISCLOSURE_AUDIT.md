# Prompt disclosure audit: added-line metric

`assets/scripts/audit_prompt_disclosure.py` measures how much of each gold patch
the guided prompt hands to the model. The headline added-line field,
`added_line_hit_ratio`, is the share of the gold patch's added code lines that
appear verbatim (whitespace-normalised) in the prompt.

## Which diff lines count

Only lines inside a unified-diff hunk count as added lines:

- A `diff --git` line ends the previous file's hunk.
- The first `@@` line of a file starts its hunk.
- Inside a hunk, every line that begins with `+` is an added line; its leading
  `+` is removed and its whitespace collapsed before matching.
- The `+++ b/<path>` file header appears before the first `@@` of a file, so it
  is skipped by position rather than by prefix alone.

Position matters because a patch can add code whose first characters are `++`,
such as `++counter;` or `++ other();`. The diff line for that addition begins
with `+++`, exactly like a file header. Skipping every `+++`-prefixed line would
drop those additions from both `gold_added_lines` and
`gold_added_lines_in_prompt`, understating the disclosure rate for any instance
whose fix uses prefix increment operators.

## Trivia

Lines with fewer than four non-space characters after normalisation (closing
braces, lone keywords) are dropped: they match by coincidence rather than by
disclosure and would inflate the hit ratio. Deleted lines (`-`) and context
lines (` `) never count.

## Reading the output

`gold_added_lines_total` and `gold_added_lines_in_prompt_total` are the sums over
instances with at least one added line, and `disclosed_pct_overall` is their
ratio; `hit_ratio_buckets` distributes the per-instance ratios into fixed bands.
The metric is independent of `gold_files_named`, which counts full file paths
from real diff headers.
