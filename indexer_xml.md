---
description: indexer.xml reference for Mage-OS. Declare an indexer, its class, title and dependencies, and manage it with bin/magento.
keywords: Mage-OS, indexer.xml, mview.xml, indexer, changelog, Update by Schedule, indexer:reindex, indexer:set-mode, subscriptions
---

# indexer.xml

[TOC]

`indexer.xml` declares an indexer: its code, the class that builds the index, and the title shown in System > Tools >
Index Management and in `bin/magento indexer:info`. `Magento\Framework\Indexer\Config\Reader` reads it. A matching
[mview.xml](/docs/{{version}}/mview_xml) declares which database tables the indexer watches when it runs in "Update by
Schedule" mode. After you add or change either file, run `bin/magento setup:upgrade`: it registers new indexers, marks
indexers whose declaration changed as invalid and recreates the database triggers of indexers that run on schedule. On
`main`, it recreates only missing or changed triggers
([mageos-magento2#626](https://github.com/mage-os/mageos-magento2/pull/626), unreleased).

## Location and merging

- Path: `<module>/etc/indexer.xml`. It's global; themes can't declare indexers.
- `indexer.xml` files merge by `indexer` `id`, `fieldset` `name`, `field` `name` and `dependencies/indexer`
  `id`. A module can extend another module's indexer by repeating its `id` without `view_id` and `class`.
  `Magento_CatalogRule` does this to add a dependency to `catalog_product_price`. After merging, every indexer must have
  `view_id` and `class`.
- Schema: `urn:magento:framework:Indexer/etc/indexer.xsd`.

## Example

An indexer that builds a product label table. The `dependencies` element is only needed when the index reads the
tables of another index; a label index limited to products in stock reads `cataloginventory_stock_status`, so it
declares the `cataloginventory_stock` indexer, as below. `etc/indexer.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Indexer/etc/indexer.xsd">
    <indexer id="vendor_module_product_label" view_id="vendor_module_product_label"
             class="Vendor\Module\Model\Indexer\ProductLabel">
        <title translate="true">Product Labels</title>
        <description translate="true">Builds the product label index used on category pages</description>
        <dependencies>
            <indexer id="cataloginventory_stock"/>
        </dependencies>
    </indexer>
</config>
```

The `view_id` names the view in `etc/mview.xml` that subscribes the indexer to the tables whose changes affect the
index; [mview.xml](/docs/{{version}}/mview_xml) describes that file.

The class implements `Magento\Framework\Indexer\ActionInterface` for full and partial reindexing and
`Magento\Framework\Mview\ActionInterface` for "Update by Schedule". The untyped `$id` and `$ids` parameters follow the
interfaces. `ProductLabelIndex` is the resource model that writes the index table; it's shown in
[Build a large index table safely](#content-build-a-large-index-table-safely). The `CacheContext` calls clean the
cached pages of the changed products; see
[Clean the cache after an index update](#content-clean-the-cache-after-an-index-update).
`Model/Indexer/ProductLabel.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Indexer;

use Magento\Catalog\Model\Product;
use Magento\Framework\Indexer\ActionInterface as IndexerActionInterface;
use Magento\Framework\Indexer\CacheContext;
use Magento\Framework\Mview\ActionInterface as MviewActionInterface;
use Vendor\Module\Model\ResourceModel\ProductLabelIndex;

class ProductLabel implements IndexerActionInterface, MviewActionInterface
{
    public function __construct(
        private readonly ProductLabelIndex $index,
        private readonly CacheContext $cacheContext
    ) {
    }

    /**
     * Rebuilds the whole index, for example on bin/magento indexer:reindex.
     */
    public function executeFull(): void
    {
        $this->index->rebuild();
        $this->cacheContext->registerTags([Product::CACHE_TAG]);
    }

    /**
     * @param int[] $ids
     */
    public function executeList(array $ids): void
    {
        $this->reindex(array_map('intval', $ids));
    }

    /**
     * @param int $id
     */
    public function executeRow($id): void
    {
        $this->reindex([(int) $id]);
    }

    /**
     * Called by cron with the entity IDs from the changelog table.
     *
     * @param int[] $ids
     */
    public function execute($ids): void
    {
        $this->reindex(array_map('intval', $ids));
    }

    /**
     * @param int[] $productIds
     */
    private function reindex(array $productIds): void
    {
        $this->index->rebuild($productIds);
        $this->cacheContext->registerEntities(Product::CACHE_TAG, $productIds);
    }
}
```

After `bin/magento setup:upgrade`, `bin/magento indexer:status vendor_module_product_label` shows the indexer with the
status `Reindex required`, `Update On` `Schedule` and the schedule status `idle (0 in backlog)`. After
`bin/magento indexer:reindex vendor_module_product_label`, the status is `Ready`.

## Reference

### config (indexer.xml)

The root element. Contains one or more `indexer` elements.

### indexer

Child of `config`. Contains `title`, `description`, `fieldset`, `saveHandler` and `structure` in any order, then an
optional `dependencies` element.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `id` | yes | Indexer code, used by `bin/magento indexer:*` commands and stored in the `indexer_state` table. Unique. |
| `view_id` | yes, after merging | `id` of the [mview.xml](/docs/{{version}}/mview_xml) view that tracks changes for "Update by Schedule". Allowed characters: `[a-zA-Z0-9_]`. Unique. |
| `class` | yes, after merging | Class implementing `Magento\Framework\Indexer\ActionInterface`. |
| `shared_index` | no | Indexers with the same value write the same index; `bin/magento indexer:reindex` rebuilds a shared index only once per run. Core example: `catalog_category_product` and `catalog_product_category` share `category_product`. |
| `primary` | no | Name of the main `fieldset` of a declarative indexer, for example `customer` in `customer_grid`. |

### title and description

Children of `indexer`. Text shown in Index Management and by `bin/magento indexer:info`.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `translate` | no | Only `true`: translate the text. |

### dependencies

Last child of `indexer`. Contains `indexer` elements.

| Attribute (of `dependencies/indexer`) | Required | Description |
|-----------|----------|-------------|
| `id` | yes | Indexer this one depends on. |

Mage-OS sorts indexers so that the listed ones run first, invalidates this indexer whenever one of them is invalidated,
and, when a listed indexer updates rows on save, updates the same rows in this indexer, unless this indexer runs on
schedule.

### fieldset, field, reference, saveHandler, structure

These elements describe declarative grid indexers; see [Declarative grid indexers](#content-declarative-grid-indexers).

### mview.xml

The elements of `mview.xml` (`view`, `subscriptions`, `table`) are on [mview.xml](/docs/{{version}}/mview_xml).

## Clean the cache after an index update

An index that changes what the storefront shows must also clean the cached pages of the changed entities, or the full
page cache keeps the old output. The example registers the rebuilt products with the shared
`Magento\Framework\Indexer\CacheContext`: `registerEntities(Product::CACHE_TAG, $ids)` after a partial update and
`registerTags([Product::CACHE_TAG])` after a full rebuild. You don't dispatch an event. `Magento_Indexer` collects the
registrations and, when the run ends, dispatches `clean_cache_by_tags` with the `CacheContext`, which makes the page
cache and Varnish drop the pages tagged `cat_p_<id>`:

- the plugin `Magento\Indexer\Model\Indexer\CacheCleaner` on `Magento\Framework\Indexer\ActionInterface` does it after
  `executeFull()`, `executeList()` and `executeRow()`: `bin/magento indexer:reindex` and Update on Save through a
  processor.
- the plugin `Magento\Indexer\Model\Processor\CleanCache` does it after `Magento\Indexer\Model\Processor::updateMview()`
  and `reindexAllInvalid()`, which the cron jobs `indexer_update_all_views` and `indexer_reindex_all_invalid` run. This
  covers `execute()`.

On a Mage-OS 4.0.0 test store with Varnish, the pages of products 5 and 7 were cached (`X-Cache: HIT`). After a label
change of product 5 and a run of `indexer_update_all_views`, the next request for product 5 was a `MISS`, and product 7
was still a `HIT`. A `processor->reindexList([6])` in Update on Save mode had the same effect for product 6, and
`indexer:reindex` cleaned every product page through the tag `cat_p`. For changes outside an indexer, see
[Purge pages by tag](/docs/{{version}}/cache-management#content-purge-pages-by-tag).

## Build a large index table safely

A full rebuild that empties the index table and fills it again leaves the storefront with a missing or half-filled
index while it runs. The core price, EAV, stock, category product and catalog rule indexers build the full index in a
replica table instead and swap the tables when it's complete.
`Magento\Catalog\Model\ResourceModel\Indexer\ActiveTableSwitcher::switchTable()` renames `<table>` to
`<table>_outdated`, `<table>_replica` to `<table>` and `<table>_outdated` to `<table>_replica` in one `RENAME TABLE`
statement, so readers see either the old or the new index. Partial updates write to the main table.

Declare the replica with the same structure as the index table, next to the source table of the labels.
`etc/db_schema.xml`:

```xml
<?xml version="1.0"?>
<schema xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Setup/Declaration/Schema/etc/schema.xsd">
    <table name="vendor_module_label_product" resource="default" engine="innodb" comment="Label of a product">
        <column xsi:type="int" name="product_id" unsigned="true" nullable="false" comment="Product ID"/>
        <column xsi:type="varchar" name="label" length="64" nullable="false" comment="Label"/>
        <constraint xsi:type="primary" referenceId="PRIMARY">
            <column name="product_id"/>
        </constraint>
    </table>
    <table name="vendor_module_product_label_index" resource="default" engine="innodb" comment="Product label index">
        <column xsi:type="int" name="product_id" unsigned="true" nullable="false" comment="Product ID"/>
        <column xsi:type="varchar" name="label" length="64" nullable="false" comment="Label"/>
        <constraint xsi:type="primary" referenceId="PRIMARY">
            <column name="product_id"/>
        </constraint>
    </table>
    <table name="vendor_module_product_label_index_replica" resource="default" engine="innodb"
           comment="Product label index">
        <column xsi:type="int" name="product_id" unsigned="true" nullable="false" comment="Product ID"/>
        <column xsi:type="varchar" name="label" length="64" nullable="false" comment="Label"/>
        <constraint xsi:type="primary" referenceId="PRIMARY">
            <column name="product_id"/>
        </constraint>
    </table>
</schema>
```

`Model/ResourceModel/ProductLabelIndex.php` rebuilds everything in the replica when it gets no IDs, and the given
products in the main table otherwise:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\ResourceModel;

use Magento\Catalog\Model\ResourceModel\Indexer\ActiveTableSwitcher;
use Magento\Framework\App\ResourceConnection;
use Magento\Framework\DB\Select;

class ProductLabelIndex
{
    private const INDEX_TABLE = 'vendor_module_product_label_index';
    private const SOURCE_TABLE = 'vendor_module_label_product';

    public function __construct(
        private readonly ResourceConnection $resource,
        private readonly ActiveTableSwitcher $tableSwitcher
    ) {
    }

    /**
     * Without IDs, rebuilds the whole index in the replica table and swaps the tables.
     *
     * @param int[]|null $productIds
     */
    public function rebuild(?array $productIds = null): void
    {
        $connection = $this->resource->getConnection();
        $indexTable = $this->resource->getTableName(self::INDEX_TABLE);
        $select = $this->getSourceSelect();

        if ($productIds === null) {
            $replicaTable = $this->tableSwitcher->getAdditionalTableName($indexTable);
            $connection->truncateTable($replicaTable);
            $connection->query($connection->insertFromSelect($select, $replicaTable, ['product_id', 'label']));
            $this->tableSwitcher->switchTable($connection, [$indexTable]);

            return;
        }

        $connection->delete($indexTable, ['product_id IN (?)' => $productIds]);
        $select->where('product.entity_id IN (?)', $productIds);
        $connection->query($connection->insertFromSelect($select, $indexTable, ['product_id', 'label']));
    }

    private function getSourceSelect(): Select
    {
        return $this->resource->getConnection()->select()
            ->from(['product' => $this->resource->getTableName('catalog_product_entity')], ['entity_id'])
            ->join(
                ['label' => $this->resource->getTableName(self::SOURCE_TABLE)],
                'label.product_id = product.entity_id',
                ['label']
            );
    }
}
```

After `bin/magento indexer:reindex vendor_module_product_label`, the index table held the new rows and the replica the
previous ones, and `bin/magento setup:db:status` still reported the declarative schema as up to date.
`ActiveTableSwitcher` belongs to `Magento_Catalog`, so the module depends on it.

## How Update by Schedule works

1. `bin/magento indexer:set-mode schedule <indexer>` creates the changelog table `<view_id>_cl` (columns `version_id`
   and `entity_id`) and MySQL triggers on every subscribed table. The triggers write the `entity_column` value of each
   inserted, updated or deleted row to the changelog. An update is recorded only if a column other than `updated_at`
   changes.
2. The cron job `indexer_update_all_views` (group `index`, every minute) passes the new IDs to `execute()` of the view
   class.
3. `indexer_clean_all_changelogs` (every 5 minutes) removes processed changelog rows except the newest one, and
   `indexer_reindex_all_invalid` (every minute) fully rebuilds invalid indexers.

`bin/magento indexer:set-mode realtime <indexer>` removes the triggers, drops the changelog table and marks the indexer
invalid ("Reindex required"); the indexer then updates on save through `executeRow()` and `executeList()`, but only if
the code that saves your data calls them. Nothing calls them automatically: inject a processor based on
`Magento\Framework\Indexer\AbstractProcessor` and call its `reindexRow()` or `reindexList()` after the save. It does
nothing while the indexer runs on schedule.
[Create a custom indexer](/docs/{{version}}/indexers#content-create-a-custom-indexer) shows the processor. Cron must
run for scheduled indexers; see [crontab.xml](/docs/{{version}}/crontab_xml).

### Batch size and memory

`Magento\Framework\Mview\View::update()` reads the changelog with `Magento\Framework\Mview\View\ChangelogBatchWalker`,
the default `walker` of [mview.xml](/docs/{{version}}/mview_xml). It copies the distinct entity IDs between
`mview_state.version_id` and the newest changelog row into a temporary table `<view_id>_cl_tmp...`, and passes them to
`execute()` in batches of 1,000 IDs (`View::DEFAULT_BATCH_SIZE`). One batch is what a single `execute()` call has to
hold in memory. Set another size per view with the `changelogBatchSize` argument of `Magento\Framework\Mview\View`; no
core module sets it. `etc/di.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Framework\Mview\View">
        <arguments>
            <argument name="changelogBatchSize" xsi:type="array">
                <item name="vendor_module_product_label" xsi:type="number">200</item>
            </argument>
        </arguments>
    </type>
</config>
```

With a size of 2 on the test store, five changed products arrived as `execute([10, 11])`, `execute([12, 13])` and
`execute([14])` in one cron run. `mview_state.version_id` moves only after the last batch. When the second batch threw
an exception, the first batch was already in the index, the version stayed, and the next run passed all five products
again, so `execute()` must be safe to repeat. A smaller batch lowers the memory of one call, not the length of the run.

The cleanup job `indexer_clean_all_changelogs` deletes processed rows in chunks of 10,000 (the `batchSize` argument of
`Magento\Framework\Mview\View\Changelog`). The full reindex of the core price, EAV, stock and category product indexers
has batch settings of its own, such as the `batchRowsCount` argument (5,000) of
`Magento\Catalog\Model\ResourceModel\Product\Indexer\Price\BatchSizeCalculator`.

### Inspect the backlog

`bin/magento indexer:status` shows the backlog in the column Schedule Status:

```bash
bin/magento indexer:status vendor_module_product_label
```

```text
+-----------------------------+----------------+--------+-----------+---------------------+---------------------+
| ID                          | Title          | Status | Update On | Schedule Status     | Schedule Updated    |
+-----------------------------+----------------+--------+-----------+---------------------+---------------------+
| vendor_module_product_label | Product Labels | Ready  | Schedule  | idle (5 in backlog) | 2026-12-10 15:13:31 |
+-----------------------------+----------------+--------+-----------+---------------------+---------------------+
```

The backlog is the number of distinct entity IDs in the changelog after `mview_state.version_id`, the last processed
version. `indexer:status` loads all these IDs to count them, which takes a while for a large backlog. The same numbers
in SQL:

```sql
SELECT s.version_id AS processed,
       (SELECT MAX(version_id) FROM vendor_module_product_label_cl) AS latest,
       (SELECT COUNT(DISTINCT entity_id) FROM vendor_module_product_label_cl
         WHERE version_id > IFNULL(s.version_id, 0)) AS pending_ids
FROM mview_state AS s
WHERE s.view_id = 'vendor_module_product_label';
```

```text
processed  latest  pending_ids
0          6       5
```

Here five products had changed, one of them twice: six changelog rows, five IDs. After the cron run, `processed` was 6
and the backlog 0. The processed rows stay in `vendor_module_product_label_cl` until `indexer_clean_all_changelogs`
removes them. A schedule status of `working` means a run is in progress; `suspended` is described on
[Indexers](/docs/{{version}}/indexers#content-indexer-status).

## Declarative grid indexers

The `indexer` elements `fieldset`, `field`, `reference`, `saveHandler` and `structure` describe declarative indexers
built on `Magento\Framework\Indexer\Action\Entity`, such as the Admin customer grid (`customer_grid` in
`Magento_Customer`). An indexer with its own `class`, like the example, doesn't need them.

`fieldset` contains `reference` elements, then `field` elements.

| Attribute (of `fieldset`) | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Fieldset name, unique per indexer. `primary` on `indexer` refers to it. |
| `source` | yes, after merging | Class that provides the rows, for example a collection. |
| `provider` | no | Class that provides the fields, for example a list of EAV attributes. |

| Attribute (of `reference`) | Required | Description |
|-----------|----------|-------------|
| `fieldset` | yes | Fieldset to join. |
| `from` | yes, after merging | Field in this fieldset. |
| `to` | yes, after merging | Field in the referenced fieldset. |

| Attribute (of `field`) | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Field name, unique in the fieldset. Allowed characters: `[a-zA-Z0-9_]`. |
| `xsi:type` | no | `searchable` or `filterable`. Core grid indexers set one of them on every field. |
| `dataType` | no | `int`, `float`, `varchar`, `text`, `mediumtext`, `timestamp`, `datetime` or `date`. |
| `handler` | no | Class or virtual type that computes the value. |
| `origin` | no | Source field to read. Default: `name`. |

A `field` can contain one `filter` element with a required `class` attribute.

`saveHandler` and `structure` each have one required attribute,
`class`: the class that writes the index (core: `Magento\Framework\Indexer\SaveHandler\Grid`) and the class that creates
the index table (core: `Magento\Framework\Indexer\GridStructure`).

## Manage indexers with bin/magento

```bash
# List indexer codes and titles
bin/magento indexer:info

# Status and mode of all indexers, or of the ones you name
bin/magento indexer:status
bin/magento indexer:show-mode vendor_module_product_label

# Switch the mode: realtime = "Update on Save", schedule = "Update by Schedule"
bin/magento indexer:set-mode schedule vendor_module_product_label
bin/magento indexer:set-mode realtime vendor_module_product_label

# Rebuild one index, or all of them when you omit the code
bin/magento indexer:reindex vendor_module_product_label
```

All of these commands except `indexer:info` take a space-separated list of indexer codes; without a list they apply to
every indexer. `setup:upgrade` creates new indexers in "Update by Schedule" mode and marks them invalid until the first
full reindex. For an indexer stuck in "Processing" or "Suspended", `indexer:reset` marks it invalid and
`indexer:set-status` sets the status directly.
[Indexers](/docs/{{version}}/indexers#content-manage-indexers-on-the-command-line) describes these commands and the
status values,
[An indexer stuck in Processing](/docs/{{version}}/indexers#content-an-indexer-stuck-in-processing) the fix for a killed
reindex, and [Price index dimensions](/docs/{{version}}/indexers#content-price-index-dimensions) the dimension modes.

## Related pages

- [Indexers](/docs/{{version}}/indexers)
- [mview.xml](/docs/{{version}}/mview_xml)
- [crontab.xml](/docs/{{version}}/crontab_xml) and [cron_groups.xml](/docs/{{version}}/cron_groups_xml)
- [db_schema.xml](/docs/{{version}}/db_schema_xml): declare the index table.
- [CLI commands](/docs/{{version}}/cli-commands)
- [Cache management](/docs/{{version}}/cache-management)
