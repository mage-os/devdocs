---
description: MageOS_Seo adds JSON-LD, Open Graph tags, robots meta, hreflang and an XML sitemap generator to Mage-OS 4.2.0. Settings, commands, tables and extension points.
keywords: Mage-OS, MageOS_Seo, SEO, JSON-LD, structured data, robots meta, hreflang, sitemap, canonical, Open Graph, seo:rebuild
---

# MageOS_Seo module

[TOC]

`MageOS_Seo` (package `mage-os/module-seo`, version 2.2.1 in Mage-OS 4.0.0 to 4.2.0) writes the SEO data of a
storefront page: JSON-LD structured data, Open Graph and X (Twitter) card tags, robots meta, canonical links for CMS
pages, hreflang links, and the XML sitemaps. It also owns the rebuild queue and the Organization record that
[MageOS_Aeo](/docs/{{version}}/mage-os-module-aeo) and [MageOS_Faq](/docs/{{version}}/mage-os-module-faq) build on. The
module's own documentation is in its repository, [mage-os/module-seo](https://github.com/mage-os/module-seo).

## Status after installation

The module is enabled on a fresh Mage-OS 4.1.0 installation:

```bash
bin/magento module:status MageOS_Seo
```

```text
MageOS_Seo : Module is enabled
```

It works without configuration, with two exceptions:

- **The Organization and WebSite JSON-LD nodes are not output until you save an Organization** under **Marketing > SEO >
  Organization**. Before that, the home page has a `WebPage` node only. After the first save, every page gets
  `Organization` and `WebSite` nodes, and the product and category nodes refer to them by `@id`.
- **No sitemap is generated until a Site Map entry exists** under **Marketing > SEO & Search > Site Map**. The generator
  setting already defaults to MageOS SEO, but `bin/magento seo:rebuild -g 'sitemap-*'` prints "No sitemap to rebuild"
  while the list is empty.

What a fresh store outputs (default configuration, one store view, no Organization saved):

| Page | Output |
|------|--------|
| Product | `BreadcrumbList` and `Product` (or `ProductGroup` for a configurable product) JSON-LD, Open Graph and X card tags |
| Category | `BreadcrumbList`, `CollectionPage` and `ItemList` JSON-LD, Open Graph and X card tags |
| Home and CMS pages | `WebPage` JSON-LD, Open Graph and X card tags, a canonical link |

Robots meta stays `INDEX,FOLLOW`, which comes from Magento's **Content > Design > Configuration > Search Engine Robots**
setting. The module's page defaults are empty on purpose, so installing it doesn't re-open a staging site set to
`NOINDEX,NOFOLLOW`. Search result pages are the exception: they ship as `NOINDEX,FOLLOW`.

## Configuration

Settings are in **Stores > Configuration**, tab **MageOS SEO**, sections **SEO** and **SEO Merchant Policies**
(`MageOS_Seo::config`). The sitemap generator is under **Catalog > XML Sitemap > Generation Settings**. Defaults come
from the module's `config.xml`. An empty default means the field has no value.

### Section SEO (`mageos_seo_general`)

| Path | Default | Scope |
|------|---------|-------|
| `mageos_seo_general/og_tags/enabled` | `1` | store view |
| `mageos_seo_general/structured_data/enabled` | `1` | store view |
| `mageos_seo_general/structured_data/default_product_template` | `GenericProduct` | store view |
| `mageos_seo_general/structured_data/category_item_list_enabled` | `1` | store view |
| `mageos_seo_general/structured_data/category_item_list_max` | `36` | website |
| `mageos_seo_general/structured_data/has_variant_max` | `50` | default only |
| `mageos_seo_general/structured_data/publish_zero_price` | `0` | store view |
| `mageos_seo_general/structured_data/aggregate_rating_enabled` | `1` | store view |
| `mageos_seo_general/structured_data/remove_theme_microdata` | `1` | store view |
| `mageos_seo_general/category_config/inheritance_strategy` | `category_first` | default only |
| `mageos_seo_general/canonical/cms_enabled` | `1` | store view |
| `mageos_seo_general/robots_meta/product_default` | empty | store view |
| `mageos_seo_general/robots_meta/category_default` | empty | store view |
| `mageos_seo_general/robots_meta/cms_page_default` | empty | store view |
| `mageos_seo_general/robots_meta/search_default` | `NOINDEX,FOLLOW` | store view |
| `mageos_seo_general/robots_meta/paginated_enabled` | `0` | store view |
| `mageos_seo_general/robots_meta/paginated_robots` | `NOINDEX,FOLLOW` | store view |
| `mageos_seo_general/hreflang/enabled` | `1` | store view |
| `mageos_seo_general/hreflang/language_only_enabled` | `1` | default only |
| `mageos_seo_general/hreflang/codes` | empty | store view only |
| `mageos_seo_general/hreflang/xdefault_store_id` | empty | website |
| `mageos_seo_general/hreflang/excluded_store_ids` | empty | default only |
| `mageos_seo_general/hreflang/sitemap_enabled` | `1` | default only |
| `mageos_seo_general/hreflang/same_website_only` | `1` | default only |
| `mageos_seo_general/aeo/speakable_enabled` | `0` | store view |
| `mageos_seo_general/aeo/speakable_css_selectors` | `.page-title`, `.product.attribute.overview`, `.category-description` (one per line) | store view |

The robots meta fields offer `INDEX,FOLLOW`, `NOINDEX,FOLLOW`, `INDEX,NOFOLLOW`, `NOINDEX,NOFOLLOW`, the same four with
`noarchive`, `INDEX,FOLLOW,max-image-preview:large,max-snippet:-1`, and `NOINDEX,NOFOLLOW,noai,noimageai`. An empty
value leaves Magento's setting in charge. A product, category or CMS page can override the default in its own edit form.

#### Robots meta on filtered category pages

**Unreleased.** On the module's `main` branch,
[category pages with layered navigation filters](https://github.com/mage-os/module-seo/pull/74)
can have their own robots value. Two store view settings control it:

| Path | Default |
|------|---------|
| `mageos_seo_general/robots_meta/filtered_enabled` | `0` |
| `mageos_seo_general/robots_meta/filtered_robots` | `NOINDEX,FOLLOW` |

To turn it on, set **Override Robots on Filtered Pages** to **Yes** under
**Robots Meta Defaults**.

The module checks which filters layered navigation applied, not the URL
parameters. `?color=49`, `?price=40-50` and `?cat=23` count as filters on a
category whose **Anchor** setting is **Yes**. `?utm_source=newsletter`,
`?product_list_order=price` and `?p=2` don't.

The value is combined with the robots value of the category and, from page 2,
with the paginated value. Their restrictions, such as `NOFOLLOW` or
`noarchive`, are kept. As with the paginated value, restrictions that come
only from Magento's **Search Engine Robots** setting aren't kept.

Choose one way to handle filtered URLs:

- If `robots.txt` blocks them, for example with `Disallow: /*?`, crawlers
  never read the robots meta tag.
- If **Use Canonical Link Meta Tag For Categories** is on, filtered pages
  already name the unfiltered category as their canonical. Google
  [recommends `rel="canonical"` over `noindex`](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls)
  for choosing a canonical page within a site.

### Section SEO Merchant Policies (`mageos_seo_merchant`)

These settings add return and shipping data to every product offer. Fields marked "empty" have no default.

| Path | Default |
|------|---------|
| `mageos_seo_merchant/condition/default_condition` | `https://schema.org/NewCondition` |
| `mageos_seo_merchant/return/enabled` | `0` |
| `mageos_seo_merchant/return/worldwide` | `0` |
| `mageos_seo_merchant/return/policy_category` | `https://schema.org/MerchantReturnFiniteReturnWindow` |
| `mageos_seo_merchant/return/days` | `30` |
| `mageos_seo_merchant/return/fees` | `https://schema.org/FreeReturn` |
| `mageos_seo_merchant/return/refund_type` | `https://schema.org/FullRefund` |
| `mageos_seo_merchant/return/applicable_country`, `method`, `policy_url` | empty |
| `mageos_seo_merchant/shipping/enabled` | `0` |
| `mageos_seo_merchant/shipping/worldwide` | `0` |
| `mageos_seo_merchant/shipping/label`, `destination_country`, `rate`, `handling_min`, `handling_max`, `transit_min`, `transit_max` | empty |

### Sitemap generator

| Path | Default |
|------|---------|
| `sitemap/generate/mageos_seo_generator` | `mageos_seo` (the other value is Magento's own generator) |
| `sitemap/generate/mageos_seo_exclude_noindex` | `1` (leave NOINDEX pages out of the sitemap) |
| `sitemap/generate/mageos_seo_rebuild_on_change` | `1` (rebuild through the queue when content changes) |

### Organization

The Organization is not a configuration section. It is a record per scope, edited under **Marketing > SEO >
Organization** (`mageos_seo/organization/edit`, ACL `MageOS_Seo::organization`) and stored in `mageos_seo_organization`.
It has the name, canonical URL, description, type (Organization, Corporation, Local Business, NGO, Educational
Organization, Government Organization), logo (the theme logo or an upload), social profiles, contact point and, for a
local business, address, coordinates and price range. A website or store view can override the default record with the
scope switcher.

### Per-category, per-product and per-CMS-page settings

- **Category:** the fieldset **SEO (Structured Data)** in the category form holds the product schema template, optional
  fields, field overrides, the ItemList switch and a robots meta override.
- **Product:** the tab **Advanced SEO** holds field overrides per store view and a robots meta override.
- **CMS page:** the fieldset **Search Engine Optimization** gains **Robots Meta** and **Hreflang Translation Group**
  (from `cms_page_form.xml`; not opened in the browser during this check).

### Check hreflang across store views

Open the same product in two active store views and inspect the
`<link rel="alternate">` elements in each page's source. On Mage-OS
4.2.0, two views of one website used locales `en_US` and `de_DE` with
store codes in the URLs. Both product pages linked to the English and
German URLs with `en-US` and `de-DE`. With language-only links enabled,
`en` and `de` appeared too. Selecting the first view for `x-default`
added a fifth link. A CMS page available in both views had the same
five codes.

## CLI commands, cron jobs, queue and tables

### Commands

```bash
bin/magento seo:rebuild --help
```

| Command | What it does |
|---------|--------------|
| `bin/magento seo:rebuild` | Rebuilds every registered feed group for every active store view. With the stock modules these are `llms` and `jsonl`, both from MageOS_Aeo. |
| `bin/magento seo:rebuild -g llms` | Rebuilds one feed group. Repeat `-g` for several. |
| `bin/magento seo:rebuild -g sitemap-products` | Rebuilds one type of page (`sitemap-pages`, `sitemap-categories`, `sitemap-products`) in every sitemap that uses the MageOS SEO generator. |
| `bin/magento seo:rebuild -g 'sitemap-*'` | Rebuilds every sitemap type. |
| `bin/magento seo:rebuild -g sitemaps-missing` | Builds the sitemaps that have no file yet. |
| `bin/magento seo:import-legacy [--dry-run]` | Copies the settings of the old `MageOS_MetaRobotsTag` and `MageOS_Hreflang` modules, never replacing a value that is set. |

An unknown group exits with code 2 and lists the valid groups:

```text
Unknown feed group(s): bogus. Use: llms, jsonl, sitemap-pages, sitemap-categories, sitemap-products, sitemap-*, sitemaps-missing.
```

On the fresh store `seo:import-legacy` reports that the import already ran during installation (a data patch runs it)
and that there is nothing to import. After `-g 'sitemap-*'` with one Site Map entry for store view 1, the store has
these files in `pub/`:

```text
sitemap.xml                    the index
sitemap-1-pages-a-1.xml
sitemap-1-categories-a-1.xml
sitemap-1-products-a-1.xml
```

### Queue and cron

MageOS_Seo has no `crontab.xml`. Changes to products, categories, CMS pages, stores and configuration queue a rebuild:

| Item | Name |
|------|------|
| Queue topic and queue | `mageos.seo.feed.regenerate` |
| Consumer | `mageosSeoFeedRegenerate`, handler `MageOS\Seo\Model\Rebuild\RegenerateConsumer::process` |

A run of the consumer is needed for the sitemap to change after a save. Magento's `consumers_runner` cron job starts it;
without cron, start it by hand with `bin/magento queue:consumers:start mageosSeoFeedRegenerate`. On the test store
(RabbitMQ), saving a product with a changed name set the flag `mageos_seo_feed_pending_sitemap-products`, and the
consumer then rewrote `pub/sitemap.xml`. Magento's own cron job `sitemap_generate` (from `Magento_Sitemap`) still runs
the sitemaps on schedule. The daily llms rebuild is MageOS_Aeo's job.

A failed rebuild shows as the Admin system message **Some SEO files are out of date.** for admins whose role includes
**Marketing > SEO** (`MageOS_Seo::seo`).

### Database tables

| Table | Holds |
|-------|-------|
| `mageos_seo_organization` | The Organization record, per scope (`scope`, `scope_id`) |
| `mageos_seo_category_config` | Per-category schema settings and robots override, per store view |
| `mageos_seo_product_override` | Per-product field overrides and robots override, per store view |
| `mageos_seo_cms_page_config` | Per-CMS-page robots override and hreflang group |

There are no web API routes and no GraphQL schema.

## How to extend it

Every part of the output is a pool of providers that a module extends from its own `di.xml`. The interfaces under
`MageOS\Seo\Api` are marked `@api`. Type your constructors against them, and don't rely on classes outside `Api/`.

| To add | Implement | Register in `di.xml` |
|--------|-----------|----------------------|
| A JSON-LD node | `MageOS\Seo\Api\StructuredDataProviderInterface` | `MageOS\Seo\Model\StructuredData\Compositor`, argument `providers` |
| Meta tags | `MageOS\Seo\Api\MetaTagProviderInterface` | `MageOS\Seo\Model\MetaTag\Compositor`, argument `providers` |
| A page title | `MageOS\Seo\Api\PageTitleProviderInterface` | `MageOS\Seo\Model\PageTitle\Compositor`, argument `providers` |
| A robots value | `MageOS\Seo\Api\RobotsMetaProviderInterface` | `MageOS\Seo\Model\RobotsMeta\Resolver`, argument `providers` |
| A product schema template | `MageOS\Seo\Api\ProductSchemaBuilderInterface` | `MageOS\Seo\Model\Product\SchemaBuilderPool`, argument `builders` |
| Hreflang alternates | `MageOS\Seo\Api\HreflangResolverInterface` | `MageOS\Seo\Model\Hreflang\ResolverPool` |
| Offer data | `MageOS\Seo\Api\OfferEnricherInterface` | see the module's `structured-data.md` |
| A rebuild group | `MageOS\Seo\Api\Rebuild\GroupHandlerInterface` | `MageOS\Seo\Api\Rebuild\HandlerPoolInterface`, argument `handlers` |
| A sitemap page type | `MageOS\Seo\Api\Sitemap\ItemProviderInterface` | see the module's `sitemap.md` |

Events:

- `mageos_seo_hreflang_alternates_after` passes a `transport` data object with the `alternates` array, which an observer
  can change.
- The record models dispatch the usual `_save_after` and `_delete_after` events with the prefixes
  `mageos_seo_organization`, `mageos_seo_category_config`, `mageos_seo_product_override` and
  `mageos_seo_cms_page_config`.
- The module observes `layout_generate_blocks_after` (frontend) to set robots meta, page title, canonical and hreflang.

Layout: the blocks `mageos_seo.json_ld` and `mageos_seo.meta_tags` are added to `head.additional` in `default.xml`, and
`mageos_seo.item_list_json_ld` to `before.body.end` in `catalog_category_view.xml`. ACL resources are `MageOS_Seo::seo`
(Marketing > SEO), `MageOS_Seo::organization` and `MageOS_Seo::config`.

The `OrganizationInterface` accepts extension attributes (`etc/extension_attributes.xml`).

### Example: a JSON-LD node on the home page

A throwaway module `Docs_SeoExample` with this class and registration was installed on the test store.

```php
<?php

declare(strict_types=1);

namespace Docs\SeoExample\Model;

use MageOS\Seo\Api\StructuredDataProviderInterface;

class BrandProvider implements StructuredDataProviderInterface
{
    public function getHandles(): array
    {
        return ['cms_index_index'];
    }

    public function getSchemas(): array
    {
        return [
            [
                '@context' => 'https://schema.org',
                '@type' => 'Brand',
                'name' => 'Example Brand',
            ],
        ];
    }
}
```

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="MageOS\Seo\Model\StructuredData\Compositor">
        <arguments>
            <argument name="providers" xsi:type="array">
                <item name="docs_brand" xsi:type="object">Docs\SeoExample\Model\BrandProvider</item>
            </argument>
        </arguments>
    </type>
</config>
```

The module's `module.xml` lists `MageOS_Seo` in its `<sequence>`. After `bin/magento module:enable Docs_SeoExample`,
`setup:upgrade` and `cache:flush`, the home page's JSON-LD contained `Organization`, `WebSite`, `WebPage` and `Brand`.
`['*']` in `getHandles()` outputs the node on every page. Return `[]` from `getSchemas()` to output nothing.

### Example: a robots meta provider

This class sets `NOINDEX,FOLLOW` on category pages. The highest `getSortOrder()` with a non-null value wins. The
built-in providers use 100, and the pagination provider uses 200.

**Unreleased.** On the module's `main` branch, the provider for
[filtered category pages](#content-robots-meta-on-filtered-category-pages)
uses 300. When that setting is on, a custom provider needs a higher sort
order to decide the value on those pages.

```php
<?php

declare(strict_types=1);

namespace Docs\SeoExample\Model;

use MageOS\Seo\Api\RobotsMetaProviderInterface;

class NoIndexCategoryProvider implements RobotsMetaProviderInterface
{
    public function getHandles(): array
    {
        return ['catalog_category_view'];
    }

    public function getRobots(int $storeId): ?string
    {
        return 'NOINDEX,FOLLOW';
    }

    public function getSortOrder(): int
    {
        return 200;
    }
}
```

```xml
<type name="MageOS\Seo\Model\RobotsMeta\Resolver">
    <arguments>
        <argument name="providers" xsi:type="array">
            <item name="docs_category" xsi:type="object">Docs\SeoExample\Model\NoIndexCategoryProvider</item>
        </argument>
    </arguments>
</type>
```

With it, `category-1.html` returned `<meta name="robots" content="NOINDEX,FOLLOW"/>` and the home page kept
`INDEX,FOLLOW`.

### Example: a rebuild group

A handler adds a group to `seo:rebuild` and to the queue. `rebuild()` returns an array of store ID to error message, and
an empty array means success.

```php
<?php

declare(strict_types=1);

namespace Docs\SeoExample\Model;

use MageOS\Seo\Api\Rebuild\GroupHandlerInterface;

class ExampleFeedHandler implements GroupHandlerInterface
{
    public function getGroups(): array
    {
        return ['example-feed'];
    }

    public function isEnabled(string $group): bool
    {
        return true;
    }

    public function rebuild(?string $group): array
    {
        file_put_contents(BP . '/var/example-feed.txt', date('c') . "\n");

        return [];
    }
}
```

```xml
<type name="MageOS\Seo\Api\Rebuild\HandlerPoolInterface">
    <arguments>
        <argument name="handlers" xsi:type="array">
            <item name="docs_example" xsi:type="object">Docs\SeoExample\Model\ExampleFeedHandler</item>
        </argument>
    </arguments>
</type>
```

`bin/magento seo:rebuild --help` then listed `Feed groups: llms, jsonl, example-feed.`, and
`bin/magento seo:rebuild -g example-feed` wrote the file. A handler should be cheap to construct: inject an expensive
builder as a `\Proxy`. Call `MageOS\Seo\Api\Rebuild\InvalidatorInterface::invalidate('example-feed')` from an observer
to queue a rebuild when your data changes.

After you change `di.xml`, delete the generated code and flush the cache. See [Plugins](/docs/{{version}}/plugins) and
[Dependency injection in practice](/docs/{{version}}/dependency-injection-in-practice).

## Luma and Hyvä

The module outputs three blocks in `head.additional` and `before.body.end` with plain PHP templates and inline
`<script type="application/ld+json">` tags (with a CSP nonce when one exists). It adds no JavaScript, RequireJS or
Knockout to the storefront. On Mage-OS 4.1.0 with Hyvä 1.5.7 and structured data enabled, the simple product
page contained a `Product` entry in the JSON-LD. The Admin parts are UI components, which Hyvä doesn't change.
With `remove_theme_microdata` on (the default), the module removes the theme's `itemscope` and
`itemprop` product microdata from the rendered page, so the product page has one set of product data. The Luma product
page of the test store had no `itemscope` or `itemprop` attribute left.

## Turn it off or remove it

`MageOS_Faq` and `MageOS_Aeo` depend on this module:

```bash
bin/magento module:disable MageOS_Seo
```

```text
Cannot disable MageOS_Seo because modules depend on it:
MageOS_Faq: MageOS_Faq->MageOS_Seo
MageOS_Aeo: MageOS_Aeo->MageOS_Seo
```

Disable all three together, run `setup:upgrade` and flush the cache:

```bash
bin/magento module:disable MageOS_Seo MageOS_Faq MageOS_Aeo
bin/magento setup:upgrade
bin/magento cache:flush
```

After that the storefront and Admin worked, the JSON-LD tags were gone and `/llms.txt` returned 404.

**Warning:** on the test store, `setup:upgrade` with the modules disabled dropped all `mageos_seo_*` tables, and
re-enabling the modules created them empty. The saved Organization was gone. Export the Organization and the per-product
and per-category overrides first (`mysqldump` of the four tables) if you want to turn the module off temporarily.

## Known problems

- **Organization nodes are missing, not empty.** ([module-seo#64](https://github.com/mage-os/module-seo/issues/64)) The
  module's README says the Organization node renders with empty values until you fill in the Organization. On Mage-OS
  4.0.0 to 4.2.0 the node and the WebSite node are not output at all until one Organization is saved.
- **`config:show` doesn't list the module's defaults.** `bin/magento config:show
  mageos_seo_general/robots_meta/search_default` prints nothing while the value is only in `config.xml`. Read defaults
  from the Admin or from `config.xml`.
- **Variant URLs, the 16 product schema templates, the logo upload and MSI availability** weren't exercised.
