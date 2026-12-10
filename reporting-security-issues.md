---
description: How to report a security vulnerability in Mage-OS or in Magento Open Source code that Mage-OS shares, and how fixes reach Mage-OS releases.
keywords: Mage-OS, security, vulnerability, responsible disclosure, bug bounty, Intigriti, security@mage-os.org
---

# Reporting security issues

[TOC]

Report security vulnerabilities privately. Don't open a public GitHub issue or pull request, and don't share details on
Discord or in other public channels before a fix is released.

## Where to report

Where you report depends on which code is affected:

| The issue affects | Report it to |
|---|---|
| Only Mage-OS, or a module from [Mage-OS Lab](https://github.com/mage-os-lab), where new modules are developed | `security@mage-os.org` |
| Code that Mage-OS shares with Magento Open Source | Adobe's bug bounty program on [Intigriti](https://app.intigriti.com/programs/adobe/adobepublic/detail) (since 1 September 2026, Adobe no longer takes new reports on HackerOne), or `psirt@adobe.com` if you prefer not to use Intigriti |

Mage-OS doesn't run a paid bug bounty program. Adobe runs a paid program for Magento Open Source and Adobe Commerce.
Issues fixed through Adobe's program are released as Magento security patches and incorporated into Mage-OS as soon as
possible afterwards.

If you can reproduce the issue on a plain Magento Open Source installation, it belongs to Adobe's program.

This page follows the [Mage-OS security policy](https://github.com/mage-os/mageos-magento2/security/policy).

## What to include

- The Mage-OS version you tested. `bin/magento --version` prints it with the Magento version it's based on, for example
  `Mage-OS CLI 4.1.0 (based on Magento 2.4.9)`.
- The affected module, file or URL, and the type of vulnerability.
- Steps to reproduce, ideally with a proof of concept.
- The impact: what an attacker can do, and what they need first, for example a customer account or admin access.

## How fixes are released

Only the latest Mage-OS release receives security fixes. Fixes for code shared with Magento Open Source arrive with
Adobe's security patches and ship in the next Mage-OS security release. See
[Versions and updates](/docs/{{version}}/versions-and-updates) for the release types and how to upgrade.

To follow new releases and security bulletins:

- [Mage-OS releases](https://mage-os.org/product/releases)
- [Mage-OS security advisories](https://github.com/mage-os/mageos-magento2/security/advisories) on GitHub, which list
  the affected releases, the fixed release and the CVE ID of each published vulnerability
- [Adobe security bulletins for Adobe Commerce and Magento Open Source](https://helpx.adobe.com/security/products/magento.html)
