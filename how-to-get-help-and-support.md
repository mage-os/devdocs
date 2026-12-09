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
[invite link](https://discord.gg/8ARDbfhqwG) and read the [Code of Conduct](https://mage-os.org/code-of-conduct/)
first.

- Ask your question in #help. Development topics go to #tech, everything else to #general.
- Contributors meet on Discord for a technical meeting every Tuesday at 3:00 PM CET. Newcomers are welcome to listen
  in.
- Several countries have a local Mage-OS community. The [community page](https://mage-os.org/community/) links to
  them.

### Magento Stack Exchange

[Magento Stack Exchange](https://magento.stackexchange.com) is a question-and-answer site for Magento developers.
Mage-OS runs the Magento Open Source code base, so most answers there apply to Mage-OS too. Say in your question that
you run Mage-OS, and which version.

### Ask a question people can answer

Include:

- The output of `bin/magento --version`. It shows your Mage-OS version and the Magento Open Source version it is based
  on.
- Your PHP version and the services you use: database, search engine, cache.
- The exact error message, and the matching entries from `var/log/exception.log` or `var/log/system.log`.
- What you did, what you expected, and what happened instead.
- The extensions or customizations involved, and whether the problem still happens without them.

## Report a bug

1. Search the [Mage-OS issues](https://github.com/mage-os/mageos-magento2/issues), open and closed, for the same
   problem.
2. If you find none, open a new issue with the **Bug report** template. It asks for your Mage-OS version and
   environment, the steps to reproduce, the expected result and the actual result.
3. If the bug also happens on Magento Open Source without Mage-OS, mention it in the issue.

Other problems go elsewhere:

- To propose a new feature, start a discussion in the
  [Mage-OS Lab discussions](https://github.com/orgs/mage-os-lab/discussions).
- For a mistake in this documentation, open an issue in the [devdocs repository](https://github.com/mage-os/devdocs/issues),
  or fix the page yourself as described in
  [Contributing to Mage-OS](/docs/{{version}}/how-to-contribute-to-the-magento-2-community).
- Report bugs in PHP itself in the [PHP issue tracker](https://github.com/php/php-src/issues).

## Report a security issue

Never report a vulnerability in a public issue, on Discord or on Stack Exchange. Email `security@mage-os.org` instead.
Issues that also affect Magento Open Source go to Adobe. [Reporting security issues](/docs/{{version}}/reporting-security-issues)
explains which channel to use and what to include.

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
