# glassfort-keyring

Public key of the `[glassfort]` package repository, installed to
`/usr/share/pacman/keyrings/` like `archlinux-keyring`. On install and
upgrade it runs `pacman-key --populate glassfort` (when pacman's keyring
is initialised), so pacman trusts packages and databases signed by the
key.

| File | Content |
|---|---|
| `glassfort.gpg` | Public key (armored) |
| `glassfort-trusted` | Fingerprint, full trust |
| `glassfort-revoked` | Revoked keys (one fingerprint per line) |

Fingerprint: `C1D0 0859 988D E160 E90E  501B 9495 319D 5253 6F9E`

The secret key lives only in the GitHub environment `signing`, where CI
signs the packages and the repository database for every push to `main`,
and in the maintainer's offline backup (D-26 in
[`docs/DECISIONS.md`](../../docs/DECISIONS.md),
[`docs/08-release-legal.md`](../../docs/08-release-legal.md)). The files
here were written by [`repo/create-signing-key`](../../repo/).

## New key

If the key is replaced: add the new key to `glassfort.gpg` and
`glassfort-trusted`, move the old fingerprint to `glassfort-revoked`,
bump `pkgver`. Release the new keyring signed with the old key while it
is still trusted, so installed systems accept it.
