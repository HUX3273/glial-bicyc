# GitHub mirror note

The server artifact set contains 54 checksummed files. This GitHub mirror carries
the report, protocol, code, logs, figures, identity manifest, and all result
tables. The extraction metadata file `runtime_identity.json` is omitted here
because it differs from `RUNTIME_IDENTITY.json` only by case, and this repository
is checked out on a case-insensitive Windows filesystem. `SHA256SUMS` is the
server-side canonical checksum list and therefore references that omitted file.

The scientific decision does not depend on this file. `RUNTIME_IDENTITY.json`
contains the full identity audit and the final DSD provenance.
