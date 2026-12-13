# Code signing policy

Free code signing provided by [SignPath.io](https://about.signpath.io/),
certificate by [SignPath Foundation](https://signpath.org/).

*Bu metin SignPath Foundation programına başvuru kabul edildikten sonra
geçerli olur. Kabul gelene kadar sürümler imzasızdır ve sürüm notlarında
böyle belirtilir.*

## Team roles

| Role | Members |
|---|---|
| Committers and reviewers | [FatihAltay](https://github.com/FatihAltay) |
| Approvers | [FatihAltay](https://github.com/FatihAltay) |

## What is signed

Only Windows installers and executables built by this repository's GitHub
Actions release workflow from a tagged commit are submitted for signing. Each
signing request is approved manually by an approver. Third-party binaries that
ship with the app (FFmpeg, VLC, Python runtime, Deno) are distributed as built
by their projects and are not re-signed with this certificate.

## Privacy

This program will not transfer any information to other networked systems
unless specifically requested by the user or the person installing or
operating it. See [PRIVACY.md](../PRIVACY.md) for the requests the app makes
when the user opens a link, checks for updates or uses SponsorBlock.

## Security

All team members use multi-factor authentication for GitHub and SignPath.
Report vulnerabilities as described in [SECURITY.md](../SECURITY.md).
