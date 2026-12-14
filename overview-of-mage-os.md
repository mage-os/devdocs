---
description: What Mage-OS is, how it relates to Magento Open Source and Adobe Commerce, how releases track upstream, and how websites, stores and store views fit.
keywords: Mage-OS, Magento Open Source, Adobe Commerce, distribution, compatibility, releases, website, store, store view, multistore
---

# Overview of Mage-OS

[TOC]

Mage-OS is a community-driven distribution of Magento Open Source. It runs existing Magento 2 extensions and themes,
and adds its own fixes, modules and tooling on top. The Mage-OS Association, a non-profit, runs the project, and the
code is licensed under OSL 3.0 and AFL 3.0, like Magento Open Source.

## Mage-OS, Magento Open Source and Adobe Commerce

| Product | What it is |
| --- | --- |
| Magento Open Source | Adobe's open-source e-commerce platform. Mage-OS 4.1.0 is based on Magento Open Source 2.4.9. |
| Mage-OS | Magento Open Source plus community fixes, extra modules and tooling. Mage-OS is not affiliated with Adobe. |
| Adobe Commerce | Adobe's paid edition. Its extra features, such as B2B, content staging, reward points and gift cards, are not part of Magento Open Source or Mage-OS. |

[Core features](/docs/{{version}}/core-features) lists what ships with Mage-OS and what Mage-OS adds.

## Compatibility with Magento 2 code

Mage-OS keeps the Magento code base, so your code and your extensions work without changes in most cases.
[Mage-OS for Magento developers](/docs/{{version}}/mage-os-for-magento-developers) lists what behaves differently, such
as the upstream modules that Mage-OS doesn't install.

- PHP namespaces and module names stay the same (`Magento\Catalog\...`, `Magento_Catalog`), and the CLI is still
  `bin/magento`.
- [The Mage-OS repository](https://repo.mage-os.org/) publishes packages under
  `mage-os/*`. For shared code, check the `replace` entry in the package's
  `composer.json`. For example, `mage-os/module-catalog` 4.1.0 replaces
  `magento/module-catalog` 104.0.9. An extension that requires
  `magento/module-catalog` `^104.0` can install on both products. Modules added
  by Mage-OS can have
  [their own versions](/docs/{{version}}/versions-and-updates#content-version-numbers).
- Modules that Mage-OS adds use the `MageOS_` prefix, for example `MageOS_RMA`. Name your own modules after your
  vendor, for example `Vendor_Module`.
- Extensions that need Adobe Commerce-only modules don't work on Mage-OS, just as they don't work on Magento Open
  Source.

To see which version you run, use `bin/magento --version`. It prints the Mage-OS version and the Magento Open Source
version it is based on:

```bash
bin/magento --version
```

```text
Mage-OS CLI 4.1.0 (based on Magento 2.4.9)
```

## How releases track upstream

- Each Mage-OS release is built on a Magento Open Source release. Mage-OS 4.1.0 is built on 2.4.9.
- When Adobe publishes a security patch for Magento Open Source, Mage-OS publishes a release that includes it.
- Only the latest Mage-OS release receives fixes, so keep your store up to date. See
  [Supported versions](/docs/{{version}}/versions-and-updates#content-supported-versions).

[Versions and updates](/docs/{{version}}/versions-and-updates) lists every release with its Magento Open Source base,
and explains the version numbers and how to upgrade. The release notes for every version are on
[mage-os.org](https://mage-os.org/product/releases/).

## Websites, stores and store views

One Mage-OS installation can run several shops. They are organized in three levels, from the top down:

| Level | Belongs to | What you typically set at this level |
| --- | --- | --- |
| Website | The installation | Customer accounts (when **Share Customer Accounts** is **Per Website**, the default), base currency and prices (when **Catalog Price Scope** is **Website**) |
| Store | One website | The root category, which decides which catalog the store shows |
| Store view | One store | Language (locale), display currency, theme, and store-view values of attributes such as the product name |

A website can have several stores, and a store can have several store views. A common setup is one website per
country and one store view per language. Manage all three under **Stores > Settings > All Stores**.

Configuration has three scopes: default (global), website and store view. A value set at a lower scope overrides the
value above it. Product and category attributes have their own scope: an attribute with store view scope, such as the
product name, can have a different value in each store view.

> **Note**
> Code and database use other names. Websites are stored in `store_website`, stores in `store_group` and store views
> in `store`. So a "store" in code, such as `store_id` or `StoreManagerInterface::getStore()`, is a store view.

For configuration and code at each level, see
[Scopes: websites, stores and store views](/docs/{{version}}/scopes-websites-stores-and-store-views).

## Related pages

- [Core features](/docs/{{version}}/core-features): what ships with Mage-OS.
- [Mage-OS for Magento developers](/docs/{{version}}/mage-os-for-magento-developers): what behaves differently from
  Magento Open Source, and the known issues of 4.0.0 and 4.1.0.
- [Installation guide](/docs/{{version}}/installation-guide): install Mage-OS with Composer.
- [Basic configuration](/docs/{{version}}/basic-configuration): where configuration is stored and which command sets it.
- [Migrate a Magento Open Source project to Mage-OS](/docs/{{version}}/migrate-magento-open-source-to-mage-os): move an
  existing Magento project to Mage-OS.
- [Mage-OS modules](/docs/{{version}}/mage-os-modules): the modules Mage-OS adds, one page each.
- [Directory structure](/docs/{{version}}/directory-structure): where the code lives.
- [Module development](/docs/{{version}}/module-development): build your first module.
- [Glossary of terms](/docs/{{version}}/glossary-of-terms): short definitions of the terms these docs use.
- [Get help and support](/docs/{{version}}/how-to-get-help-and-support): where to ask questions and report bugs.
- [Contributing to Mage-OS](/docs/{{version}}/contributing-to-mage-os): fix a bug or improve
  these docs.
