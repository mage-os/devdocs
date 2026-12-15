---
description: MageOS_ShoppingFeed builds product feeds for Google, Meta, Pinterest, TikTok and others in Mage-OS 4.2.0. Settings, commands, cron, tables, events and removal.
keywords: Mage-OS, MageOS_ShoppingFeed, shopping feed, Google Shopping, Meta catalog, product feed, mage-os:shopping-feed:generate, microdata
---

# MageOS_ShoppingFeed module

[TOC]

`MageOS_ShoppingFeed` (package `mage-os/module-shopping-feed`, version 1.2.5 in Mage-OS 4.0.0 to 4.2.0) turns the
catalog into product feed files for shopping channels. A merchant defines each feed in the Admin: its columns, filters,
category taxonomy, schedule and optional FTP or SFTP delivery. Cron or a command writes the file to
`pub/media/mageos-shopping-feed`. The code comes from Rocket Web's shopping feed modules. The module's repository is
[mage-os/module-shopping-feed](https://github.com/mage-os/module-shopping-feed), and its README links a wiki with one
guide for each preset.

## Status after installation

The module is enabled, and it does nothing until you create a feed:

```bash
bin/magento module:status MageOS_ShoppingFeed
```

```text
MageOS_ShoppingFeed : Module is enabled
```

The feed types ("presets") in this version are Generic, Google Shopping, Meta Catalog (Facebook and Instagram),
Pinterest Catalog, TikTok Catalog, Microsoft Merchant Center (TSV), OpenAI / ChatGPT (Google-compatible, beta) and
Google Local Inventory. The README says that the OpenAI preset hasn't been updated to OpenAI's current product feed
format. Whether a recipient accepts a feed isn't verified by the module or by this page.

## Configuration

There are two places: store-wide settings, and the settings of each feed.

### Store-wide settings

**Stores > Configuration > Mage-OS > Mage-OS Shopping Feed** (`mageos_shopping_feed`, ACL
`MageOS_ShoppingFeed::configuration`):

| Path | Default | Scope | What it does |
|------|---------|-------|--------------|
| `mageos_shopping_feed/general/cron_enabled` | `1` | default | With `0`, the module's cron jobs do nothing |
| `mageos_shopping_feed/log/level` | `250` (Notice) | default | Minimum level written to a feed's log |
| `mageos_shopping_feed/log/rotate` | `512` | default | Size in KB above which a feed's log is archived to `.gz` before a run |
| `mageos_shopping_feed/log/progress_every` | `30` | no field | Seconds between progress lines; set it in `config.php` or `env.php` |
| `mageos_shopping_feed/google/microdata_enabled` | empty (off) | store view | Adds Google product microdata to product pages from the feed marked **Use for microdata** |
| `mageos_shopping_feed/google/dynamic_remarketing_enabled` | `0` | store view | Sends a Google Ads `view_item` event when a variant is selected (Luma) |
| `mageos_shopping_feed/google/google_ads_destination_id` | empty | store view | Optional `send_to` value, such as `AW-123456789` |

### Feeds

Feeds are records, edited under **Catalog > Mage-OS Shopping Feed > Feeds Management**
(`mageos_shopping_feed/feed/index`). The grid has the columns ID, Name, Store View, Type, Run Schedule, Feed File,
Status and Actions. **Create New Feed** offers the eight presets above; a new feed opens at
`mageos_shopping_feed/feed/new/type/<preset>`, for example `type/google_shopping`. A feed has these settings, saved with
the feed in `mageos_shopping_feed_feed_config`:

- **General:** name, store view, currency, feed path (default `pub/media/mageos-shopping-feed`), delimiter, catalog
  price rules, stock handling and file name.
- **Columns Map:** the columns of the file, each with an attribute or a directive such as price, availability, URL or
  category.
- **Categories Map**, **Product Filters**, **Product Options**, **Configurable Products**, **Grouped Products**,
  **Bundle Products**, **Shipping**, **Schedule**, **Uploads** (SFTP needs a host key fingerprint) and, for Google
  Shopping, **Google Promotions**.

The defaults of each field are listed in the module's README. A new Google Shopping feed starts with one schedule row,
01:00. Saving a feed named "Docs Google feed" with the default settings on the test store created one row in
`mageos_shopping_feed_feed` (type `google_shopping`, status `1`, store view 1) and one schedule row with `start_at` 1.

ACL resources, under **Catalog > Mage-OS Shopping Feed**: `MageOS_ShoppingFeed::grid` (grid, log, export), `::save`,
`::generate` (Run Now and Test Feed), `::delete`, and `MageOS_ShoppingFeed::configuration` for the settings.

## CLI commands, cron jobs and tables

### Commands

```bash
bin/magento mage-os:shopping-feed:generate [<feed_id> [<test_sku>]]
bin/magento mage-os:shopping-feed:schedule
```

| Command | What it does |
|---------|--------------|
| `generate` | Processes the queue of feed runs |
| `generate <feed_id>` | Builds one feed and writes its file |
| `generate <feed_id> <sku>` | Prints the row for one SKU, for tests. It writes no file. |
| `schedule` | Queues the feeds whose schedule is due |

On the test store, `generate 1 product_dynamic_1` printed every column of the row and ended with
`Number of products listed: 1`. `generate 1` (816 products, 1,184 rows, tab-separated) took 14 seconds and printed:

```text
[17:11:39]: START GOOGLE_SHOPPING FEED #1
[17:11:53]: Processed 816 products (816/816) | Added 1184 rows, 0 skipped | in file pub/media/mageos-shopping-feed/mageos_shopping_feed_1.txt(.tmp)
[17:11:53]: FINISHED | MEMORY USAGE: 78.00 Mb/228.75 Mb | TIME SPENT: 00:00:14
```

It wrote `pub/media/mageos-shopping-feed/mageos_shopping_feed_1.txt` (4 MB) and, for Google Shopping,
`mageos_shopping_feed_promotion_1.txt`. The log is `var/log/mageos_shopping_feed_1.log`. **The files are public:** the
store served the feed at `https://<host>/media/mageos-shopping-feed/mageos_shopping_feed_1.txt` with HTTP 200. Don't put
data in a feed that must not be public.

Check **Number of products listed** and the skip messages, even when the
test command ends with `Done!`. With one simple product on 4.2.0, Generic,
Google Shopping, Pinterest and Google Local Inventory each listed one
row. The inventory test used the default MSI source. Meta and TikTok
skipped the product without a brand. Microsoft reported missing
identifiers. OpenAI reported a missing brand and missing GTIN or MPN.
Check **Columns Map**. Set `identifier_exists` to false only for products
without assigned identifiers. Test a representative SKU before scheduling
the full feed.

For **Uploads**, check the remote file as well as the connection. In an
isolated test, the FTP and SFTP uploaders transferred the generated
Google Shopping file with the same SHA-256 checksum as the source.
Use SFTP with a verified host key fingerprint for credentials and data
that must be protected in transit.

### Cron

`etc/crontab.xml` defines the group `mageos_shopping_feed`:

| Job | Schedule | Class |
|-----|----------|-------|
| `mageos_shopping_feed_schedule` | `10 * * * *` | `MageOS\ShoppingFeed\Cron\Schedule` |
| `mageos_shopping_feed_process` | `* * * * *` | `MageOS\ShoppingFeed\Cron\Process` |

The group settings in `cron_groups.xml` use a separate process. With **Cron Enabled** at `0`, schedule and process stay
idle, and you run the two commands from your own crontab.

**Run Now** adds the feed to the queue. Check the process job and the
feed log before handing out the URL. On 4.2.0, running
`bin/magento cron:run --group=mageos_shopping_feed` with both jobs due
processed 816 products and wrote 1,184 rows without skips. The process
can finish after the CLI command returns.

### Database tables

| Table | Holds |
|-------|-------|
| `mageos_shopping_feed_feed` | One row per feed: `store_id`, `name`, `type`, `status`, `use_microdata`, `messages` |
| `mageos_shopping_feed_feed_config` | The settings of a feed, as `feed_id`, `path`, `value` |
| `mageos_shopping_feed_feed_schedule` | Schedule rows: `start_at` (hour), `batch_mode`, `batch_limit` |
| `mageos_shopping_feed_feed_upload` | Upload destinations: host, port, user, encrypted password, fingerprint, path, mode, gzip |
| `mageos_shopping_feed_feed_queue` | Queued runs: `feed_id`, `schedule_id`, `message`, `is_read` |
| `mageos_shopping_feed_process` | Progress per product (`item_id`, `parent_item_id`, `status`) while a run is going |
| `mageos_shopping_feed_shipping` | Shipping values per product, store view and feed |

The module has no web API route and no GraphQL schema.

## How to extend it

The module has no `Api/` directory and no `@api` interface. The documented extension points are events, the feed type
definition and the Admin form. The module's UI component editor guide is in its repository under
`docs/ui-component-editor.md`, which Composer doesn't install.

Events (from the code):

| Event | Dispatched |
|-------|------------|
| `mageos_shopping_feed_before_generate_<type>` | Before a feed of that type is generated. Data: `generator`, `feed`. The type is `generic`, `google_shopping`, `meta_catalog`, `pinterest_catalog`, `tiktok_catalog`, `microsoft_merchant_center`, `openai_google_compatible` or `google_local_inventory`. |
| `mageos_shopping_feed_upload_after` | After an upload. Data: `generator`, `uploader`, `upload`, `result`. |
| `mageos_shopping_feed_feed_prepare_save` | Before a feed is saved. Data: `feed`, `request`. |
| `mageos_shopping_feed_feed_new_action` | When the new-feed form opens. Data: `feed`. |
| `mageos_shopping_feed_feed_edit_tab_<tab>_prepare_form_<type>` | When an editor tab is built, for example `..._tab_general_prepare_form_google_shopping` and `..._tab_columns_prepare_form_<type>`. Data: `form`, `feed`, `is_element_disabled`. |

The feed types and their directives are declared in `etc/mageos_shopping_feed.xml` and validated against
`urn:magento:module:MageOS_ShoppingFeed:etc/mageos_shopping_feed.xsd`. The reader extends Magento's filesystem config
reader, so another module can supply its own `mageos_shopping_feed.xml`.
[mageos_shopping_feed.xml](/docs/{{version}}/mageos_shopping_feed_xml) has a tested custom directive.

### Example: an observer that runs before a Google Shopping feed

A throwaway module `Docs_FeedExample` (sequence: `MageOS_ShoppingFeed`) held this observer:

```php
<?php

declare(strict_types=1);

namespace Docs\FeedExample\Observer;

use Magento\Framework\Event\Observer;
use Magento\Framework\Event\ObserverInterface;
use Psr\Log\LoggerInterface;

class LogGeneration implements ObserverInterface
{
    public function __construct(private readonly LoggerInterface $logger)
    {
    }

    public function execute(Observer $observer): void
    {
        $feed = $observer->getEvent()->getData('feed');
        $this->logger->info('Google Shopping feed starts: ' . $feed->getData('name'));
    }
}
```

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Event/etc/events.xsd">
    <event name="mageos_shopping_feed_before_generate_google_shopping">
        <observer name="docs_feed_example_before_generate" instance="Docs\FeedExample\Observer\LogGeneration"/>
    </event>
</config>
```

After `module:enable`, `setup:upgrade` and `cache:flush`, `bin/magento mage-os:shopping-feed:generate 1
product_dynamic_1` wrote `Google Shopping feed starts: Docs Google feed` to `var/log/system.log`. The event fires for a
test-SKU run as well. The module's own observer on this event is the Google Promotions generator, so keep that one in
place.

ACL resources are in the list above. The Admin routes use the front name `mageos_shopping_feed`.

## Luma and Hyvä

The storefront parts are microdata on product pages, deep links that preselect configurable options, and the optional
Google Ads event. The module's README states these, and they weren't all run here:

| Theme | According to the README |
|-------|-------------------------|
| Luma | Microdata, configurable and custom option deep links, `view_item` events |
| Hyvä | Microdata and deep links. The Google Ads event needs RequireJS and isn't provided. |

The feed files don't depend on a theme. The following checks used Luma.

- With `mageos_shopping_feed/google/microdata_enabled` at `1` and the feed marked **Use for microdata**, the product
  page had **no** `itemprop` or `itemscope` attribute
  ([module-seo#65](https://github.com/mage-os/module-seo/issues/65)).
  `mageos_seo_general/structured_data/remove_theme_microdata` (default `1`) from
  [MageOS_Seo](/docs/{{version}}/mage-os-module-seo) removes all microdata from the page when the product has JSON-LD,
  and that included the microdata of this module.
- With `remove_theme_microdata` at `0`, the page had 10 microdata attributes, against 8 from the Luma template alone
  with the Shopping Feed setting off.

On Hyvä Default 1.5.7, a Google Shopping feed assigned to that store
view with **Use for microdata** enabled also rendered the product and
offer markup with removal off. Check `priceCurrency` in the offer. An
empty feed currency left it blank. Setting the feed currency to `USD`
populated it on the next uncached request.

To use the Google microdata of this module, set `remove_theme_microdata` to `0` (and accept two sets of product data on
the page), or leave the Shopping Feed microdata off and rely on the JSON-LD of MageOS_Seo.

## Turn it off or remove it

Nothing depends on the module:

```bash
bin/magento module:disable MageOS_ShoppingFeed
bin/magento setup:upgrade
bin/magento cache:flush
```

**Warning:** on the test store, `setup:upgrade` with the module disabled dropped all `mageos_shopping_feed_*` tables, so
every feed definition and schedule was gone, and enabling the module again started with no feeds. Export the tables
first, or note the feed settings. The generated files in `pub/media/mageos-shopping-feed/` stayed in place and the store
kept serving them (HTTP 200), so delete them by hand. Without disabling the module, you can stop the cron jobs with
`mageos_shopping_feed/general/cron_enabled` at `0`, or disable single feeds with the mass action **Disable** in the
grid.

## Known problems

- **Conflict with MageOS_Seo microdata removal.** See the Luma and Hyvä section above.
- **Disabling the module drops the feed tables.** See above.
- **Public feed files.** Feed files are served from `pub/media` without authentication.
- **Boolean attributes in your own feed file.** `allow_output_limit="false"` and `filter="false"` are read as true
  ([module-shopping-feed#39](https://github.com/mage-os/module-shopping-feed/issues/39)); see
  [mageos_shopping_feed.xml](/docs/{{version}}/mageos_shopping_feed_xml#content-known-problems).
- **Not tested:** promotions, configurable deep links, the Google Ads
  event and acceptance of feed files by the external platforms.
- The README names Mage-OS 3.5.0, 3.6.0 and Magento 2.4.8-p5 and 2.4.9 as CI targets, with a separate profile for
  Magento 2.4.7-p10. Mage-OS 4.0.0 to 4.2.0 aren't in that list. The commands above ran on 4.0.0 and 4.2.0.
- **Advisories in dependencies.** A green CI run on the module's `main` branch doesn't mean that your store has no
  advisories. The CI accepts
  [known advisories](https://github.com/mage-os/module-shopping-feed/blob/main/docs/wiki/Development-and-CI.md#dependency-audits)
  without a fix for an older platform, such as the one in `laminas-session` on PHP 8.1. Run `composer audit` on your own
  project. On December 15, 2026, a new Mage-OS 4.2.0 project had no advisories.
