---
description: Manage Mage-OS indexers with bin/magento (modes, reindex, status, reset) and build a custom indexer with indexer.xml, mview.xml and an action class.
keywords: Mage-OS, indexers, indexer:reindex, indexer:set-mode, Update by Schedule, Update on Save, mview.xml, indexer.xml, changelog
---

# Indexers

[TOC]

Indexers copy data from the tables where it is maintained (EAV attributes, prices, stock, category assignments,
URL keys) into tables and search documents that the storefront can read fast. When the source data changes, the
matching index has to be updated; until then the storefront shows the old data. **System > Tools > Index
Management** in the Admin and the `bin/magento indexer:*` commands show and control all indexers.

## Update on Save and Update by Schedule

Each indexer runs in one of two modes:

| Mode | CLI value | How changes reach the index |
|------|-----------|-----------------------------|
| Update on Save | `realtime` | The code that saves the data updates the index in the same request. |
| Update by Schedule | `schedule` | Database triggers write the IDs of changed rows into a changelog table. A cron job processes the changelog every minute. |

Use Update by Schedule in production. Saves in the Admin stay fast, and imports don't update the index row by
row. When `bin/magento setup:upgrade` registers a new indexer, it starts in Update by Schedule mode. This is new
since Mage-OS 1.1.0 (Magento Open Source 2.4.8): before, new indexers started in Update on Save. Indexers that already
exist keep their mode, so a store upgraded from an older release may still have indexers in Update on Save; check with
`bin/magento indexer:show-mode`.

Update by Schedule only works with a running cron, see [Cron jobs](/docs/{{version}}/cron-jobs). In Update on
Save mode, changes written with plain SQL or by other code that bypasses the models don't reach the index at
all; reindex after such imports.

## Manage indexers on the command line

All commands below accept a space-separated list of indexer codes. Without a list, they apply to every indexer.

```bash
# Codes and titles of all indexers
bin/magento indexer:info

# Status, mode and changelog backlog
bin/magento indexer:status
bin/magento indexer:status catalog_product_price catalogsearch_fulltext

# Show or change the mode: the mode comes first, then the indexers
bin/magento indexer:show-mode
bin/magento indexer:set-mode schedule
bin/magento indexer:set-mode realtime catalogsearch_fulltext

# Rebuild indexes completely
bin/magento indexer:reindex
bin/magento indexer:reindex catalog_product_price

# Mark indexes as invalid, so cron rebuilds them within a minute
bin/magento indexer:reset catalog_product_price

# Set the status directly: invalid, suspended or valid
bin/magento indexer:set-status suspended catalogsearch_fulltext
bin/magento indexer:set-status valid catalogsearch_fulltext
```

The full syntax of the mode and status commands:

```text
bin/magento indexer:set-mode {realtime|schedule} [<indexer>...]
bin/magento indexer:set-status {invalid|suspended|valid} [<indexer>...]
```

`update` is not a mode. A command that names the mode after the indexer codes fails with "Accepted values for
mode are 'realtime' or 'schedule'", because the first argument is always read as the mode.

Switching an indexer to `realtime` drops its changelog and marks it `invalid`, so it needs a full reindex.
`indexer:reindex` with codes also rebuilds the indexers that depend on them, for example
`indexer:reindex catalog_product_price` rebuilds `catalogsearch_fulltext` too.

`indexer:status` prints one row per indexer: the status, the mode (`Update On`) and, for indexers on schedule,
how many changelog entries are still waiting, for example `idle (12 in backlog)`.

Two more commands control the dimensions of the product price index, which can be split into one table per
website, per customer group or both. That only pays off for large catalogs with many websites or customer
groups:

```bash
bin/magento indexer:show-dimensions-mode
bin/magento indexer:set-dimensions-mode catalog_product_price website
```

The modes are `none` (default), `website`, `customer_group` and `website_and_customer_group`. Changing the mode
marks the price index `invalid`; the next reindex fills the new tables, such as `catalog_product_index_price_ws1`
for website 1.

## Indexer status

| Status | Admin label | Meaning |
|--------|-------------|---------|
| `valid` | Ready | The index is up to date, apart from the backlog of a scheduled indexer. |
| `invalid` | Reindex required | The index needs a full rebuild. Cron does it, or run `indexer:reindex`. |
| `working` | Processing | A reindex is running. |
| `suspended` | Suspended | Cron doesn't process the indexer's changelog until you set another status, for example during a large import. |

While an indexer is suspended, its triggers keep writing changes to the changelog, and the cleanup job keeps them.
After `indexer:set-status valid`, the next `indexer_update_all_views` run processes the whole backlog; no full reindex
is needed. Indexers that share an index with a suspended one (`shared_index` in `indexer.xml`) are skipped too.

`setup:upgrade` marks an indexer `invalid` when its declaration in `indexer.xml` changed.

## Cron jobs that keep indexes current

`Magento_Indexer` runs three jobs in the cron group `index`, which runs in its own process:

| Job | Schedule | What it does |
|-----|----------|--------------|
| `indexer_reindex_all_invalid` | Every minute | Fully rebuilds every `invalid` indexer. |
| `indexer_update_all_views` | Every minute | Passes the new changelog entries of every scheduled indexer to its `execute()` method. |
| `indexer_clean_all_changelogs` | Every 5 minutes | Deletes changelog entries that are already processed. |

Without cron, scheduled indexers never catch up, and indexes marked `invalid` stay invalid.

## Core indexers

A Mage-OS 4.1 installation has these indexers. Mage-OS adds none to the Magento Open Source set; `inventory` comes from
the inventory modules. The table lists the tables each one builds and what the storefront shows while the index is
stale, that is, until the changed rows are reindexed.

| ID | Title | Builds | When the index is stale |
|----|-------|--------|-------------------------|
| `design_config_grid` | Design Config Grid | `design_config_grid_flat` | The grid under **Content > Design > Configuration** shows old values. The storefront reads the theme from the configuration, not from this table. |
| `customer_grid` | Customer Grid | `customer_grid_flat` | The customer grid in the Admin misses new customers or shows old data. The storefront doesn't read it. |
| `catalog_category_product` | Category Products | `catalog_category_product_index_store<store_id>` | Category pages list products in old categories and positions: the search index takes category IDs and positions from this table. |
| `catalog_product_category` | Product Categories | The same tables (`shared_index="category_product"`) | As `catalog_category_product`. The two indexers watch the same assignments from the category and the product side. |
| `catalogrule_rule` | Catalog Rule Product | `catalogrule_product`, `catalogrule_product_price`, `catalogrule_group_website` | Catalog price rules are missing from prices, or ended rules still apply. |
| `catalogrule_product` | Catalog Product Rule | The same tables (`shared_index="catalogrule"`) | As `catalogrule_rule`, for changed products instead of changed rules. |
| `catalog_product_attribute` | Product EAV | `catalog_product_index_eav`, `catalog_product_index_eav_decimal` | Nothing that the core storefront shows: layered navigation reads its options from the search engine. Extensions that filter products in MySQL read these tables. |
| `inventory` | Inventory | `inventory_stock_<stock_id>` for every stock except the default stock, whose `inventory_stock_1` is a view on `cataloginventory_stock_status` | Products of additional stocks show an old salable status. |
| `catalog_product_price` | Product Price | `catalog_product_index_price`, or one table per dimension such as `catalog_product_index_price_cg1` | Category pages and search results show old prices. A product without a row in the index disappears from them, because the product collection joins the index with an inner join. |
| `cataloginventory_stock` | Stock | `cataloginventory_stock_status` | Product pages show the old stock status, and listings hide or show products by it. |
| `catalogsearch_fulltext` | Catalog Search | The search index `<prefix>_product_<store_id>_v<n>` in OpenSearch, reached through the alias `<prefix>_product_<store_id>` | Search results and category pages, including the layered navigation, miss new products and show old names and attribute values. |
| `catalog_product_flat` | Product Flat Data | `catalog_product_flat_<store_id>` | Only used with **Use Flat Catalog Product** enabled: product collections read old attribute values. |
| `catalog_category_flat` | Category Flat Data | `catalog_category_flat_store_<store_id>` | Only used with **Use Flat Catalog Category** enabled: categories show old data. |

`bin/magento indexer:info` lists only the first eleven. The plugins
`Magento\Catalog\Model\Indexer\Product\Flat\Plugin\IndexerConfigData` and its category counterpart hide the flat
indexers until you enable the flat catalog under **Stores > Configuration > Catalog > Catalog > Storefront**.
`<prefix>` is the index prefix of the search engine configuration, `magento2` by default. A full rebuild of
`catalogsearch_fulltext` writes a new `_v<n>` index and then moves the alias to it, so search keeps working while it
runs.

On the test store, the stale states were reproduced directly in the database: a product whose document was deleted from
the search index disappeared from its category page, as did a product without a price index row, and a product with
`stock_status = 0` in `cataloginventory_stock_status` showed "Out of stock" on its page although its source had stock.
With `catalog_product_index_eav` emptied, the layered navigation was unchanged.

## Create a custom indexer

A custom indexer has three parts: `etc/indexer.xml` declares it, `etc/mview.xml` declares the tables it watches in
Update by Schedule mode, and one class does the work. The example builds a product label index from the table
`vendor_module_label_product`. [indexer.xml](/docs/{{version}}/indexer_xml) and [mview.xml](/docs/{{version}}/mview_xml)
describe every element, including dependencies between indexers.

`etc/indexer.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Indexer/etc/indexer.xsd">
    <indexer id="vendor_module_product_label" view_id="vendor_module_product_label"
             class="Vendor\Module\Model\Indexer\ProductLabel">
        <title translate="true">Product Labels</title>
        <description translate="true">Builds the product label index used on category pages</description>
    </indexer>
</config>
```

`etc/mview.xml`. The view `id` equals the indexer's `view_id`, and every subscribed table delivers product IDs
through its `entity_column`. Keep `group="indexer"`: the cron jobs only process views of that group. The triggers
record inserts, updates and deletes, but not an update that only changes an `updated_at` column.

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Mview/etc/mview.xsd">
    <view id="vendor_module_product_label" class="Vendor\Module\Model\Indexer\ProductLabel" group="indexer">
        <subscriptions>
            <table name="catalog_product_entity" entity_column="entity_id"/>
            <table name="vendor_module_label_product" entity_column="product_id"/>
        </subscriptions>
    </view>
</config>
```

The class implements `Magento\Framework\Indexer\ActionInterface` for full and partial reindexing and
`Magento\Framework\Mview\ActionInterface` for Update by Schedule. The untyped `$id` and `$ids` parameters follow
the interfaces. `ProductLabelIndex` stands for your own resource model that writes the index table, which you
declare in [db_schema.xml](/docs/{{version}}/db_schema_xml). `Model/Indexer/ProductLabel.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Indexer;

use Magento\Framework\Indexer\ActionInterface as IndexerActionInterface;
use Magento\Framework\Mview\ActionInterface as MviewActionInterface;
use Vendor\Module\Model\ResourceModel\ProductLabelIndex;

class ProductLabel implements IndexerActionInterface, MviewActionInterface
{
    public function __construct(
        private readonly ProductLabelIndex $index
    ) {
    }

    /**
     * Rebuilds the whole index: indexer:reindex and the indexer_reindex_all_invalid cron job.
     */
    public function executeFull(): void
    {
        $this->index->rebuild();
    }

    /**
     * Update on Save, for several products.
     *
     * @param int[] $ids
     */
    public function executeList(array $ids): void
    {
        $this->index->rebuild(array_map('intval', $ids));
    }

    /**
     * Update on Save, for one product.
     *
     * @param int $id
     */
    public function executeRow($id): void
    {
        $this->index->rebuild([(int) $id]);
    }

    /**
     * Update by Schedule: the indexer_update_all_views cron job passes the IDs from the changelog.
     *
     * @param int[] $ids
     */
    public function execute($ids): void
    {
        $this->index->rebuild(array_map('intval', $ids));
    }
}
```

In Update on Save mode, nothing calls `executeRow()` or `executeList()` by itself: the code that saves your data
has to. A processor class gives that code one call that does the right thing in both modes.
`Model/Indexer/ProductLabelProcessor.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Indexer;

use Magento\Framework\Indexer\AbstractProcessor;

class ProductLabelProcessor extends AbstractProcessor
{
    public const INDEXER_ID = 'vendor_module_product_label';
}
```

Inject `ProductLabelProcessor` where label assignments are saved and call
`$this->productLabelProcessor->reindexList($productIds)` after the save. It updates the index in Update on Save
mode and does nothing in Update by Schedule mode, where the triggers have already recorded the change.

Register and build the index:

```bash
bin/magento setup:upgrade
bin/magento indexer:reindex vendor_module_product_label
bin/magento indexer:status vendor_module_product_label
```

`setup:upgrade` registers the indexer in Update by Schedule mode, creates the changelog table
`vendor_module_product_label_cl` with its triggers, and marks the indexer `invalid` until the first full reindex.

An index that changes what the storefront shows must also clean the cached pages of the changed entities, or the full
page cache keeps the old output. Register the IDs with `Magento\Framework\Indexer\CacheContext`; `Magento_Indexer`
dispatches `clean_cache_by_tags` itself when the run ends. See
[Clean the cache after an index update](/docs/{{version}}/indexer_xml#content-clean-the-cache-after-an-index-update).

## Related pages

- [indexer.xml](/docs/{{version}}/indexer_xml)
- [mview.xml](/docs/{{version}}/mview_xml)
- [Cache management](/docs/{{version}}/cache-management)
- [Cron jobs](/docs/{{version}}/cron-jobs)
- [cron_groups.xml](/docs/{{version}}/cron_groups_xml)
- [db_schema.xml](/docs/{{version}}/db_schema_xml)
- [CLI commands](/docs/{{version}}/cli-commands)
- [Add a custom search engine](/docs/{{version}}/add-a-custom-search-engine)
