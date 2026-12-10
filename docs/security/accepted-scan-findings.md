# Accepted Coolify scan findings

Scan: Coolify LHG, app `ipakb7oy7okq1abaest4lcli`, image `afb3865`, checked 2026-12-10.

## Fixed in this image

Audiveris 5.11.0 (latest upstream) bundles vulnerable libraries and a JRE.
The Dockerfile now swaps in patched builds (the Audiveris launcher `.cfg` is updated to match):

- OpenJDK/Zulu 25.0.3 -> 25.0.5.1 (all High CVEs)
- jackson-core/databind 2.20.0 -> 2.21.7, jackson-annotations 2.20 -> 2.21
- commons-io 2.16.1 -> 2.20.0 (scanner reported 2.4 from the embedded jar metadata)
- itextpdf 5.5.13.2 -> 5.5.13.3 (Critical GHSA-gv87-q66h-4277)
- Pillow 12.3.0 -> 13.0.0 (11 Critical)
- pip, setuptools, wheel removed from the runtime image

The next Coolify scan must confirm the Critical/High findings are gone; re-check this file then.

## Accepted until 2027-01-09 (30 days, Medium, no upstream fix)

143 Medium findings with `no_fix` in Ubuntu 24.04 packages: python3.12 family, libc6/libc-bin, libgcc/libstdc++,
libgnutls30t64, libcups2t64, libxml2, libssl3t64/openssl, libexpat1, libglib2.0, avahi, libxi6, and a few others.

Scope: no user-reachable path. The service only parses uploaded PNG/JPEG/WEBP/PDF with Pillow and Audiveris in batch mode.
Re-evaluate when Ubuntu publishes fixes (rebuild picks them up through `apt-get`) or when any finding becomes High/KEV.
Remaining Medium `fixed` findings are OpenJDK 25.0.3 and Java libraries, resolved by the upgrades above.
