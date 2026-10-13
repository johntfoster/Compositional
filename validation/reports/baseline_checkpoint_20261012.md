# Baseline preservation audit

The approved extension begins from master ae51da21b52ffc2ec382dcc286f7a1b2bfdf9c92.
Sixteen tracked files and seventeen untracked status entries contain carried-over
MOOSE reference-balance, local mineral/Biot, Mandel-deck, validation and figure work.
The initial SHA256 inventory records every nonignored dirty file before edits.

Ownership inspection found no live process with the repository working directory
and a Codex, LaTeX, Python or MOOSE command, no active simulation/build command,
and no SPE acceptance marker. The empty moose_build.lock carries no live owner.
No destructive cleanup or history rewrite is used. Remote state is not refreshed.

Authoritative additions include ReferenceBalance and ADReferenceBalanceState,
the conservative initial-state deck/verifier and field extraction/plotting scripts.
CSV histories, JSON provenance and the deliberately cited report/site contour
assets are intentional historical evidence/publication assets. Ignored solver
logs and runtime/build output remain local and are not staged.

Checks performed now: git diff --check; Python AST parsing of the three added
scripts; JSON parsing; initial-to-prestage file hash comparison. No numerical
simulation, MOOSE build, Jacobian validation or scientific acceptance is claimed.

The saved Mandel accepted_20260921 record and contour snapshots predate the
pending reference-balance/deck changes. Their historical acceptance does not
verify this pending source. ReferenceFluidMass uses a hard-coded first-order
backward difference, and the pending test specification replaces a BDF2 test;
these are preserved existing choices, not approved new general integrator
claims. The original report's source/evidence assertions must be interpreted
with this provenance limitation. No source fix is included in the checkpoint.

Relevant Codex session stores were searched for canonical repository matches
with messages after the prior commit timestamp; no originating development
messages for this carried-over work were recoverable. Models and rationale for
those missing sessions are not inferred. The current checkpoint writer is
verified gpt-6.1-sol, thread 01a1331d-1022-78f1-8cad-65a033404df8.

Staged whitespace validation exposed native SVG path-line trailing spaces and
PGF trailing blank lines. These presentation-only spaces were normalized after
preserving original assets in ignored runtime backup; SVG element tags and
whitespace-normalized attributes were checked unchanged. Historical CSV CRLF
bytes and hashes are preserved with scoped cr-at-eol whitespace attributes.
No evidence data changed.
