---
description: The features of Mage-OS 4.2, from the Magento Open Source 2.4.9 base to the modules Mage-OS adds, such as returns, passkeys and SEO, and the module behind each.
keywords: Mage-OS features, Magento Open Source, Page Builder, OpenSearch, Multi-Source Inventory, GraphQL, REST, RMA, passkeys, admin activity log
---

# Core features

[TOC]

Mage-OS 4.2 is built on Magento Open Source 2.4.9 and adds modules and tools from the Mage-OS community. This page
lists both, with the module behind each feature, so you can find its code and configuration. Mage-OS leaves out the
upstream modules that depend on Adobe services: Adobe IMS, Adobe Stock, Advanced Reporting (`Magento_Analytics`) and
`Magento_Marketplace`. Adobe Commerce-only features, such as B2B, content staging, reward points, gift cards and
customer segments, are not part of Mage-OS either.
[Migrate from Magento Open Source](/docs/{{version}}/migrate-magento-open-source-to-mage-os#content-packages-mage-os-does-not-install)
lists the packages Mage-OS doesn't install and what happens when an extension requires one.

## What Magento Open Source provides

### Catalog and inventory

- Product types: simple, virtual, configurable, grouped, bundle and downloadable (`Magento_Catalog`,
  `Magento_ConfigurableProduct`, `Magento_GroupedProduct`, `Magento_Bundle`, `Magento_Downloadable`).
- Categories, attribute sets, and swatches for configurable options (`Magento_Swatches`).
- Catalog price rules (`Magento_CatalogRule`).
- Multi-Source Inventory: stock per source and per sales channel (the `Magento_Inventory*` modules).
- Import and export of products, customers and other data (`Magento_ImportExport`).

### Checkout, payment and shipping

- Cart, one-page checkout with guest checkout, and checkout with multiple addresses (`Magento_Checkout`,
  `Magento_Multishipping`).
- Offline payment methods: check/money order, bank transfer, cash on delivery and purchase order
  (`Magento_OfflinePayments`), plus PayPal (`Magento_Paypal`).
- Flat rate, table rates and free shipping (`Magento_OfflineShipping`), and carrier integrations for UPS, USPS, FedEx
  and DHL.
- Tax rules (`Magento_Tax`) and cart price rules with coupons (`Magento_SalesRule`).
- Orders, invoices, shipments and credit memos, managed in the Admin (`Magento_Sales`).

### Content

- CMS pages and blocks (`Magento_Cms`) and widgets (`Magento_Widget`).
- Page Builder, the drag-and-drop editor for CMS pages, blocks, and product and category descriptions
  (`Magento_PageBuilder`). Page Builder is part of Magento Open Source, not an Adobe Commerce-only feature.
- The media gallery for the images used in CMS content and the catalog (the `Magento_MediaGallery*` modules).

### Search

- OpenSearch is the search engine (`Magento_OpenSearch`, `--search-engine=opensearch`). Elasticsearch 8 still works
  as the deprecated `elasticsearch8` engine; Elasticsearch 7 doesn't. See [Search](/docs/{{version}}/search).
- Search terms and synonym groups (`Magento_Search`).

### Customers and marketing

- Customer accounts and customer groups (`Magento_Customer`), with an address book and order history.
- Wishlists (`Magento_Wishlist`), product reviews and ratings (`Magento_Review`) and newsletters
  (`Magento_Newsletter`).
- Login as Customer, so admins can sign in to the storefront as a customer (`Magento_LoginAsCustomer`).
- Search-engine-friendly URLs (`Magento_UrlRewrite`) and an XML sitemap (`Magento_Sitemap`).

### Multistore and international

- Several websites, stores and store views in one installation. The
  [overview](/docs/{{version}}/overview-of-mage-os) explains the hierarchy.
- Locales per store view, multiple currencies with currency rates (`Magento_Directory`), and tax rates per country and
  region.

### Security

- Two-factor authentication for admin users, on by default (`Magento_TwoFactorAuth`).
- reCAPTCHA (the `Magento_ReCaptcha*` modules) and CAPTCHA (`Magento_Captcha`) for storefront and admin forms.
- Admin roles with fine-grained permissions (ACL).
- A Content Security Policy header on storefront and Admin responses (`Magento_Csp`). See
  [Content Security Policy](/docs/{{version}}/content-security-policy).

### APIs

- REST and SOAP (`Magento_Webapi`), and asynchronous and bulk REST endpoints (`Magento_WebapiAsync`).
- GraphQL (`Magento_GraphQl` and a `*GraphQl` module per feature).

See [REST APIs](/docs/{{version}}/rest-apis), [GraphQL APIs](/docs/{{version}}/graphql-apis) and
[Create a web API endpoint](/docs/{{version}}/create-a-web-api-endpoint).

### Developer platform

- Composer packages and modules, dependency injection, [plugins](/docs/{{version}}/plugins) and events.
- Declarative database schema, the `bin/magento` CLI, cron jobs and indexers.
- Message queues on MySQL, RabbitMQ (AMQP) or a STOMP broker (`Magento_MysqlMq`, `Magento_Amqp`, `Magento_Stomp`).
- Full-page cache, built in or with Varnish (`Magento_PageCache`), and Redis or Valkey for cache and sessions.
- Remote storage of media and import/export files in an S3 bucket (`Magento_RemoteStorage`, `Magento_AwsS3`). See
  [Scalability options and recommendations](/docs/{{version}}/scalability-options-and-recommendations).
- Luma and Blank storefront themes. The `bin/magento install` wizard can install Hyvä instead. See
  [Choosing a frontend stack](/docs/{{version}}/choosing-a-frontend-stack).

## What Mage-OS adds

All of the following ship with Mage-OS 4.2. Features marked "off by default" are installed but stay inactive until you
enable them in the configuration. The module links to the page with its settings, and the **Added in** column links to
the release post that describes the feature. Each Mage-OS module has its own page under
[Mage-OS modules](/docs/{{version}}/mage-os-modules), the bundled third-party modules are on
[one page](/docs/{{version}}/mage-os-bundled-third-party-modules), and the AI assistant is described in
[Mago AI assistant](/docs/{{version}}/mago-ai-assistant).

### Storefront and catalog

| Feature | Module | Added in |
| --- | --- | --- |
| Returns (RMA): customers request a return from their account, admins review and approve it. Off by default. | [`MageOS_RMA`](/docs/{{version}}/mage-os-module-rma) | [3.0][r30] |
| Passkey (WebAuthn) login for customers, off by default and HTTPS only, plus a passkey provider for admin two-factor authentication | [`MageOS_PasskeyAuth`](/docs/{{version}}/mage-os-module-passkey-auth) | [4.0][r40] |
| Structured data (JSON-LD), Open Graph and X (Twitter) cards, robots and canonical tags, hreflang | [`MageOS_Seo`](/docs/{{version}}/mage-os-module-seo) | [4.0][r40] |
| `/llms.txt`, `/llms-full.txt` and `/llms.jsonl` for AI assistants, and AI crawler rules in `robots.txt`. Off by default. | [`MageOS_Aeo`](/docs/{{version}}/mage-os-module-aeo) | [4.0][r40] |
| FAQ manager with a widget, a Page Builder content type and FAQPage structured data | [`MageOS_Faq`](/docs/{{version}}/mage-os-module-faq) | [4.0][r40] |
| Product feeds for Google Shopping, Meta, Pinterest, TikTok and Microsoft Merchant Center | [`MageOS_ShoppingFeed`](/docs/{{version}}/mage-os-module-shopping-feed) | [4.0][r40] |
| AI translation of products, categories, CMS pages and blocks with DeepL, OpenAI or Google Gemini. Off by default. | [`MageOS_AutomaticTranslation`](/docs/{{version}}/mage-os-module-ai-base-and-automatic-translation) | [2.0][r20] |
| A "CMS Widget" content type for Page Builder | [`MageOS_PageBuilderWidget`](/docs/{{version}}/mage-os-module-page-builder-widget-and-template-import-export) | [2.0][r20] |
| Import and export of Page Builder templates between installations | [`MageOS_PageBuilderTemplateImportExport`](/docs/{{version}}/mage-os-module-page-builder-widget-and-template-import-export) | [2.0][r20] |
| Back/forward cache support, speculative preloading of links and page transitions | [`MageOS_ThemeOptimization`](/docs/{{version}}/mage-os-module-theme-optimization) | [2.0][r20] |
| A storefront stock indicator for Multi-Source Inventory. Off by default: `cataloginventory/stock_visualizer/enabled`, under **Stores > Configuration > Catalog > Inventory > Storefront Stock Visualizer**. | `Magento_InventoryStockVisualizer` | [4.0][r40] |
| An admin grid of inventory reservations | [`MageOS_InventoryReservationsGrid`](/docs/{{version}}/mage-os-module-inventory-reservations-grid-and-extension-directory) | [2.0][r20] |

### Admin

| Feature | Module | Added in |
| --- | --- | --- |
| The M137 admin theme, active by default. Switch themes under **Stores > Configuration > Advanced > Admin > Admin Design**. | `mage-os/theme-adminhtml-m137`, [`MageOS_ThemeAdminhtmlSwitcher`](/docs/{{version}}/mage-os-module-theme-adminhtml-switcher) | [1.1][r11] |
| Admin activity log: admin actions, logins and, if you enable it, page visits | [`MageOS_AdminActivityLog`](/docs/{{version}}/mage-os-module-admin-activity-log) | [3.0][r30] |
| Mago, an AI assistant in the Admin, built on the shared AI provider configuration of `MageOS_AiBase`. Off by default. | [`MagoAssistant_Mago`](/docs/{{version}}/mago-configuration-and-permissions), [`MageOS_AiBase`](/docs/{{version}}/mage-os-module-ai-base-and-automatic-translation) | [4.0][r40] |
| Extension Directory: browse open-source extensions from the Admin. It doesn't install anything. | [`MageOS_ExtensionDirectory`](/docs/{{version}}/mage-os-module-inventory-reservations-grid-and-extension-directory) | [4.0][r40] |
| Hints next to configuration fields whose value is overridden at website or store view scope | [`AvS_ScopeHint`](/docs/{{version}}/mage-os-bundled-third-party-modules#content-avsscopehint) | [4.0][r40] |
| Your own logo for the Admin and login screen | [`Element119_CustomAdminLogo`](/docs/{{version}}/mage-os-bundled-third-party-modules#content-element119customadminlogo) | [3.0][r30] |
| PCI DSS 4.0 defaults for admin passwords, sessions and inactive accounts | [`Aligent_Pci4Compatibility`](/docs/{{version}}/mage-os-bundled-third-party-modules#content-aligentpci4compatibility) | [2.0][r20] |
| Currency rates from the European Central Bank: **Stores > Configuration > General > Currency Setup > Scheduled Import Settings > Service**, no API key needed | `Magento_Directory` | [4.2][r42] |

### Developer and operations tools

| Tool | Package or module | Added in |
| --- | --- | --- |
| Interactive installer: `bin/magento install` (`setup:install` still works) | `mage-os/magento2-base` | [3.0][r30] |
| n98-magerun2, run as `vendor/bin/n98-magerun2` | [`n98/magerun2-dist`](/docs/{{version}}/mage-os-bundled-third-party-modules#content-n98magerun2-dist) | [3.0][r30] |
| Ignition error pages in developer mode | [`Swissup_Ignition`](/docs/{{version}}/mage-os-bundled-third-party-modules#content-swissupignition) | [3.0][r30] |
| Compiled interceptors, which make plugins faster. After you add, change or remove a plugin, `cache:flush` alone isn't enough; see [Plugins](/docs/{{version}}/plugins). | [`Creatuity_Interception`](/docs/{{version}}/mage-os-bundled-third-party-modules#content-creatuityinterception) | [1.1][r11] |
| Sessions in Valkey with `--session-save=valkey` and the `--session-save-valkey-*` options | `mage-os/framework` | [4.2][r42] |
| **Local Domain** for the SMTP `EHLO` greeting (`system/smtp/local_domain`), see [Email templates](/docs/{{version}}/email-templates#content-mail-transport) | `Magento_Email` | [4.2][r42] |
| Extended Varnish support and configuration | [`Elgentos_VarnishExtended`](/docs/{{version}}/mage-os-bundled-third-party-modules#content-elgentosvarnishextended) | [3.0][r30] |

To see every module installed in your store and whether it's enabled, run `bin/magento module:status`.

[r11]: https://mage-os.org/releases/2025-04-15-mage-os-1-1-a-new-admin-experience-and-so-much-more/
[r20]: https://mage-os.org/releases/2025-10-16-mage-os-2-0-innovation-takes-flight/
[r30]: https://mage-os.org/releases/2026-05-18-mage-os-3-0-0-release/
[r40]: https://mage-os.org/releases/2026-10-30-mage-os-4-0-0-release/
[r42]: https://mage-os.org/releases/2026-12-14-mage-os-4-2-0-release/
