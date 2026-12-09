---
description: Where to ask Mage-OS questions, how to report bugs and security issues, and where to find paid support from Mage-OS partners.
keywords: Mage-OS help, Mage-OS support, Discord, GitHub issues, bug report, Magento Stack Exchange, security, partners
---

# Get help and support

[TOC]

Mage-OS is a community project, and the Mage-OS Association doesn't sell support. Ask the community for help, report
bugs on GitHub, and hire a partner when you need someone to take responsibility for your store.

## Ask the community

### Mage-OS Discord

The Mage-OS Discord server is the fastest way to get help. Join it with the
[invite link](https://mage-os.org/discord-channel/) and read the [Code of Conduct](https://mage-os.org/code-of-conduct/)
first.

- Ask your question in #help. Development topics go to #tech, everything else to #general.
- Contributors meet on Discord for a technical meeting every Tuesday at 3:00 PM CET. Newcomers are welcome to listen
  in. The [Mage-OS contributing guide](https://mage-os.org/community/contributing/) has the current meeting times.
- Several countries have a local Mage-OS community. The [community page](https://mage-os.org/community/) links to
  them.

### Magento Stack Exchange

[Magento Stack Exchange](https://magento.stackexchange.com) is a question-and-answer site for Magento developers.
Mage-OS runs the Magento Open Source code base, so most answers there apply to Mage-OS too. Say in your question that
you run Mage-OS, and which version.

### Ask a question people can answer

Before you ask, check
[Troubleshooting installation issues](/docs/{{version}}/troubleshooting-common-installation-issues) and the
[known issues](/docs/{{version}}/mage-os-for-magento-developers#content-known-issues-in-400-and-410) of the current
release. Include:

- The output of `bin/magento --version`. It shows your Mage-OS version and the Magento Open Source version it is based
  on.
- Your PHP version and the services you use: database, search engine, cache.
- The exact error message, and the matching entries from `var/log/exception.log` or `var/log/system.log`. If the
  page says "Error log record number: <number>", the details are in the file `var/report/<number>`. In developer mode,
  Mage-OS shows the error on the page instead.
- What you did, what you expected, and what happened instead.
- The extensions or customizations involved, and whether the problem still happens without them.

## Report a bug

1. Search the [Mage-OS issues](https://github.com/mage-os/mageos-magento2/issues), open and closed, for the same
   problem, and check the [release notes](https://mage-os.org/product/releases/) of newer releases. A bug that also
   happens on Magento Open Source may already be fixed in the
   [Magento Open Source issues](https://github.com/magento/magento2/issues).
2. If you find none, open a new issue with the **Bug report** template. It asks for your Mage-OS version and
   environment, the steps to reproduce, the expected result and the actual result.
3. If the bug also happens on Magento Open Source without Mage-OS, mention it in the issue.

Other problems go elsewhere:

- To propose a larger change to existing code, open an issue first, as described in
  [Contributing to Mage-OS](/docs/{{version}}/contributing-to-mage-os#content-discuss-before-you-code). An idea for a
  new module goes to the [Mage-OS Lab discussions](https://github.com/orgs/mage-os-lab/discussions).
- Problems in a third-party extension or theme, including Hyvä, go to its vendor. Check first whether the problem
  remains with the extension disabled or with Luma.
- For a mistake in this documentation, open an issue in the
  [devdocs repository](https://github.com/mage-os/devdocs/issues), or fix the page yourself as described in
  [Contributing to Mage-OS](/docs/{{version}}/contributing-to-mage-os).

## Report a security issue

Never report a vulnerability in a public issue, on Discord or on Stack Exchange. Email `security@mage-os.org` instead.
Issues that also affect Magento Open Source go to Adobe.
[Reporting security issues](/docs/{{version}}/reporting-security-issues) explains which channel to use and what to
include.

## Paid support

Agencies, hosting companies and independent consultants in the Mage-OS partner network offer development,
maintenance and support contracts. Find them on the [Mage-OS partners page](https://mage-os.org/community/partners/).

## Documentation and release notes

- [Release notes](https://mage-os.org/product/releases/) for every Mage-OS version, with upgrade notes.
- [Core features](/docs/{{version}}/core-features) lists the modules that ship with Mage-OS. Most modules that Mage-OS
  adds have a README in their package, for example `vendor/mage-os/module-rma/README.md`.
- Mage-OS is based on Magento Open Source, so the
  [Magento Open Source developer documentation](https://docs.magento-opensource.com/developer/) applies in most cases
  too.
