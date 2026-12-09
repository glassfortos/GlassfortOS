# 08 – Release, licensing, legal, community

## Licensing (Decided)

| What | Licence |
|---|---|
| Source code | **GPL-3.0-or-later** (fits the KDE ecosystem) |
| Documentation, wallpapers, other artwork | **CC BY-SA 4.0** |
| Name "Glassfort" and the Glassfort logo | **Excluded** from both licences; governed by `TRADEMARKS.md` (like Arch and Fedora) |

Every source file carries an SPDX header, e.g. `# SPDX-License-Identifier: GPL-3.0-or-later`. Third-party packages in `components/third-party/` keep their upstream licences.

## Trademarks

- Glassfort's own trademark policy (`TRADEMARKS.md`): allowed uses (news, reviews, unmodified redistribution), forbidden uses (modified builds under the Glassfort name, implying endorsement).
- Arch Linux: never use the Arch name or logo in our branding. "Based on Arch Linux" in descriptions is fine. In doubt: trademarks@archlinux.org.
- Arch-based distributions are not supported by the Arch community → Glassfort runs its own support channel.
- Never use Apple or Microsoft assets or marks in branding.
- Before launch: check trademark registers (USPTO, EUIPO, DPMA; classes 9 and 42).

## Domains and handles

- Planned: `glassfort.org` (primary), `glassfortos.com` (redirect). `glassfort.com` is taken.
- GitHub organisation: `glassfortos` (secured 2026-11-25; `glassfort` belongs to an unrelated user account).
- Secure: Flathub app IDs, social media handles.

## Hosting

- Code, issues, CI: GitHub
- Website: static page in `website/`, GitHub Pages until `glassfort.org` exists (D-43, Proposed). No trackers, no cookies, no third-party requests. The ISO download link comes from `website/release.json`.
- ISO: SourceForge and/or own mirror (GitHub Releases has a 2 GiB per-file limit)
- `[glassfort]` repository: primary server + mirrors

## Versioning (Decided, D-25)

- ISO releases dated `YYYY.MM` like Arch (e.g. `2027.03`), optional codenames for marketing. CI development builds carry the full date (`YYYY.MM.DD`).
- Roadmap milestones are git tags and GitHub releases (`v0.1`, …); their ISO keeps the dated name (`glassfort-2026.12-x86_64.iso`); a second release in the same month carries the day (`glassfort-2026.12.09-x86_64.iso`, D-25). Developer previews are marked as pre-releases (D-29, D-51). Release notes live in [`releases/`](releases/), a summary in [`CHANGELOG.md`](../CHANGELOG.md). First release: v0.1, 2026-12-01; v0.2, 2026-12-09.
- Packages follow their own semantic versions.

## Signing key (Decided)

- The repository signing key is the most valuable asset of the project. It is created once with `repo/create-signing-key` and lives only as a secret of the GitHub environment `signing`, which only workflow runs on `main` can use (D-26). CI signs packages and the repository database for every push to `main`.
- The maintainer keeps an offline backup of the key and a revocation certificate (e.g. two USB sticks); no copy stays on an online machine.
- Because whoever controls the GitHub account or the CI workflows can sign packages: two-factor authentication on the maintainer account, and changes to `.github/workflows/` are reviewed like code that runs as root on every Glassfort system.
- If the key leaks: publish the revocation certificate, create a new key, ship it in a new `glassfort-keyring` (listing the old key in `glassfort-revoked`).
- VM tests that build their own repository inside the VM use a throwaway key generated there; it is never committed or published.

## Telemetry and privacy (Decided, D-27)

- No telemetry: Glassfort sends no usage or hardware data. Bug reports only when the user files them.
- Privacy policy covering the assistant's cloud mode and the website.

## Community *(Open)*

- Support channel: GitHub Discussions for now (Q&A, Ideas; D-46); a chat (Matrix or Discord) may follow
- `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md` (vulnerability reporting)

## Legal, Germany *(Open – not legal advice)*

- Website: imprint (Impressum, usually required under § 5 DDG) and privacy policy (GDPR).
- If the maintainer's employment contract regulates side activities, check whether the project needs to be reported, especially once donations or income are involved.
