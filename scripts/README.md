# Developer scripts

| Script | Purpose |
|---|---|
| `check-links` | Verify that relative links in Markdown files resolve |
| `check-pkgsums` | Verify that local PKGBUILD sources match their `sha256sums` (run `updpkgsums` after changing a packaged file) |
| `ci-build-packages` | CI only: build all packages in clean chroots (third-party first, cached), run namcap |

Planned: `validate-registry` (settings registry schema check), `vm-test`
(QEMU/KVM test runs).
