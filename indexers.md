---
description: Run, build and debug Mage-OS indexers. Modes and commands, the core indexers, a custom indexer with a test, stuck indexers, missing triggers and tuning.
keywords: Mage-OS, indexers, indexer:reindex, indexer:set-mode, indexer:reset, Update by Schedule, Update on Save, mview.xml, indexer.xml, changelog, indexer_state, mview_state, triggers, MAGE_INDEXER_THREADS_COUNT, use_application_lock, batch_size
---

# Indexers

[TOC]

Indexers copy data from the tables where it is maintained (EAV attributes, prices, stock, category assignments,
URL keys) into tables and search documents that the storefront can read fast. When the source data changes, the
matching index has to be updated; until then the storefront shows the old data. **System > Tools > Index
Management** in the Admin and the `bin/magento indexer:*` commands show and control all indexers.

This page covers running the indexers, the core indexers, building and testing your own, and what to do when an index
doesn't update. The examples were run on Mage-OS 4.0.0 in Warden (MariaDB 11.8,
OpenSearch 3.4, Valkey cache, one store view, 1,200 products, Luma). Mage-OS 4.1.0
and 4.2.0 don't change the indexer code.

## Update on Save and Update by Schedule

Each indexer runs in one of two modes:

| Mode | CLI value | How changes reach the index |
|------|-----------|-----------------------------|
| Update on Save | `realtime` | The code that saves the data updates the index in the same request. |
| Update by Schedule | `schedule` | Database triggers write the IDs of changed rows into a changelog table. A cron job processes the changelog every minute. |

```text diagram=index-timing
On save       save → update index → return
By schedule   save → trigger records IDs → return
                              ↓
                       cron reads changelog → update index
```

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

The dimensions of the product price index have commands of their own; see
[Price index dimensions](#content-price-index-dimensions).

## Indexer status

| Status | Admin label | Meaning |
|--------|-------------|---------|
| `valid` | Ready | The index is up to date, apart from the backlog of a scheduled indexer. |
| `invalid` | Reindex required | The index needs a full rebuild. Cron does it, or run `indexer:reindex`. |
| `working` | Processing | A reindex is running, or one was killed; see [An indexer stuck in Processing](#content-an-indexer-stuck-in-processing). |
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

A Mage-OS 4.2 installation has these indexers. Mage-OS adds none to the Magento Open Source set; `inventory` comes from
the inventory modules. The table lists the tables each one builds and what the storefront shows while the index is
stale, that is, until the changed rows are reindexed.

| Indexer | Title, what it builds, and what a stale index shows |
|---------|-----------------------------------------------------|
| `design_config_grid` | **Design Config Grid**. Builds `design_config_grid_flat`. The grid under **Content > Design > Configuration** shows old values. The storefront reads the theme from the configuration, not from this table. |
| `customer_grid` | **Customer Grid**. Builds `customer_grid_flat`. The customer grid in the Admin misses new customers or shows old data. The storefront doesn't read it. |
| `catalog_category_product` | **Category Products**. Builds `catalog_category_product_index_store<store_id>`. Category pages list products in old categories and positions: the search index takes category IDs and positions from this table. |
| `catalog_product_category` | **Product Categories**. Builds the same tables (`shared_index="category_product"`). Stale effects as for `catalog_category_product`; the two indexers watch the same assignments from the category and the product side. |
| `catalogrule_rule` | **Catalog Rule Product**. Builds `catalogrule_product`, `catalogrule_product_price`, `catalogrule_group_website`. Prices don't include new or changed catalog price rules. |
| `catalogrule_product` | **Catalog Product Rule**. Builds the same tables (`shared_index="catalogrule"`). Stale effects as for `catalogrule_rule`, for changed products instead of changed rules. |
| `catalog_product_attribute` | **Product EAV**. Builds `catalog_product_index_eav`, `catalog_product_index_eav_decimal`. Nothing that the core storefront shows: layered navigation reads its options from the search engine. Extensions that filter products in MySQL read these tables. |
| `inventory` | **Inventory**. Builds `inventory_stock_<stock_id>` for every stock except the default stock, whose `inventory_stock_1` is a view on `cataloginventory_stock_status`. Products of additional stocks show an old salable status. |
| `catalog_product_price` | **Product Price**. Builds `catalog_product_index_price`, or one table per dimension such as `catalog_product_index_price_cg1`. Category pages and search results show old prices. A product without a row in the index disappears from them, because the product collection joins the index with an inner join. |
| `cataloginventory_stock` | **Stock**. Builds `cataloginventory_stock_status`. Product pages show the old stock status, and listings hide or show products by it. |
| `catalogsearch_fulltext` | **Catalog Search**. Builds the search index `<prefix>_product_<store_id>_v<n>` in OpenSearch, reached through the alias `<prefix>_product_<store_id>`. Search results and category pages, including the layered navigation, miss new products and show old names and attribute values. |
| `catalog_product_flat` | **Product Flat Data**. Builds `catalog_product_flat_<store_id>`. Only used with **Use Flat Catalog Product** enabled: product collections read old attribute values. |
| `catalog_category_flat` | **Category Flat Data**. Builds `catalog_category_flat_store_<store_id>`. Only used with **Use Flat Catalog Category** enabled: categories show old data. |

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

The example module `Vendor_Module` in `app/code/Vendor/Module` keeps product labels such as "New" or "Sale" in the
table `vendor_module_label_product` and builds the index `vendor_module_product_label_index`, which category pages read.
It's the same module as on [indexer.xml](/docs/{{version}}/indexer_xml) and [mview.xml](/docs/{{version}}/mview_xml),
which describe every element of the two files. The module has these files:

```text
app/code/Vendor/Module/
├── Model/
│   ├── Indexer/
│   │   ├── ProductLabel.php
│   │   └── ProductLabelProcessor.php
│   ├── ProductLabelWriter.php
│   └── ResourceModel/
│       └── ProductLabelIndex.php
├── Observer/
│   └── AddProductLabel.php
├── Test/
│   └── Integration/
│       └── Model/
│           └── Indexer/
│               └── ProductLabelTest.php
├── etc/
│   ├── db_schema.xml
│   ├── db_schema_whitelist.json
│   ├── frontend/
│   │   └── events.xml
│   ├── indexer.xml
│   ├── module.xml
│   └── mview.xml
└── registration.php
```

### Register the module

`registration.php`:

```php
<?php

declare(strict_types=1);

use Magento\Framework\Component\ComponentRegistrar;

ComponentRegistrar::register(ComponentRegistrar::MODULE, 'Vendor_Module', __DIR__);
```

The index uses `ActiveTableSwitcher` from `Magento_Catalog`, so the module loads after it. `etc/module.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Vendor_Module">
        <sequence>
            <module name="Magento_Catalog"/>
            <module name="Magento_Indexer"/>
        </sequence>
    </module>
</config>
```

### Declare the tables

The module needs the source table, the index table and a replica of the index table with the same structure, in which
a full rebuild writes the new index. `etc/db_schema.xml`:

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

Generate `etc/db_schema_whitelist.json` with
`bin/magento setup:db-declaration:generate-whitelist --module-name=Vendor_Module`; see
[db_schema.xml](/docs/{{version}}/db_schema_xml).

### Declare the indexer and its view

`etc/indexer.xml` gives the indexer its ID, the class that builds the index and the view that tracks changes:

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

`etc/mview.xml` subscribes the view to the tables whose changes affect the index. Both deliver product IDs through their
`entity_column`. Keep `group="indexer"`: the cron jobs only process views of that group.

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

### Write the index

The indexer class implements `Magento\Framework\Indexer\ActionInterface` for full and partial reindexing and
`Magento\Framework\Mview\ActionInterface` for Update by Schedule. The untyped `$id` and `$ids` parameters follow the
interfaces. The `CacheContext` calls make the full page cache drop the pages of the changed products; see
[Clean the cache after an index update](/docs/{{version}}/indexer_xml#content-clean-the-cache-after-an-index-update).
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

The resource model does the database work. For a list of products, it deletes their index rows and inserts them again
from the source, so a label or product that was deleted also disappears from the index. Without IDs, it fills the
replica table and swaps it with the index table in one `RENAME TABLE`, so the storefront never reads a half-built
index; [Build a large index table safely](/docs/{{version}}/indexer_xml#content-build-a-large-index-table-safely)
explains the replica. `Model/ResourceModel/ProductLabelIndex.php`:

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

`INSERT ... SELECT` runs in the database, so the memory of the PHP process doesn't grow with the catalog. An index whose
rows you compute in PHP has to read the source in batches instead, as the core price indexer does with
`Magento\Framework\DB\Query\Generator::generate()`. Cron passes changelog IDs to `execute()` in batches of 1,000 and
passes the same IDs again after an error, so `execute()` must be safe to run twice; see
[Batch size and memory](/docs/{{version}}/indexer_xml#content-batch-size-and-memory).

### Update the index on save

In Update on Save mode, nothing calls `executeRow()` or `executeList()` by itself: the code that saves your data has to.
A processor class gives that code one call that does the right thing in both modes.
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

`reindexList()` and `reindexRow()` update the index in Update on Save mode and do nothing in Update by Schedule mode,
where the triggers have already recorded the change. The class that saves labels calls it after the write.
`Model/ProductLabelWriter.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\App\ResourceConnection;
use Vendor\Module\Model\Indexer\ProductLabelProcessor;

class ProductLabelWriter
{
    public function __construct(
        private readonly ResourceConnection $resource,
        private readonly ProductLabelProcessor $processor
    ) {
    }

    /**
     * @param array<int, string> $labels Labels by product ID
     */
    public function save(array $labels): void
    {
        $rows = [];
        foreach ($labels as $productId => $label) {
            $rows[] = ['product_id' => (int) $productId, 'label' => $label];
        }
        $this->resource->getConnection()->insertOnDuplicate(
            $this->resource->getTableName('vendor_module_label_product'),
            $rows,
            ['label']
        );
        $this->processor->reindexList(array_keys($labels));
    }
}
```

Labels written by other code, such as an import with plain SQL, reach the index only in Update by Schedule mode or with
the next full reindex.

### Install and run the indexer

```bash
bin/magento module:enable Vendor_Module
bin/magento setup:upgrade
bin/magento indexer:status vendor_module_product_label
```

`setup:upgrade` registers the indexer in Update by Schedule mode, creates the changelog table
`vendor_module_product_label_cl` and the triggers on both subscribed tables, and marks the indexer invalid:

```text
+-----------------------------+----------------+------------------+-----------+---------------------+---------------------+
| ID                          | Title          | Status           | Update On | Schedule Status     | Schedule Updated    |
+-----------------------------+----------------+------------------+-----------+---------------------+---------------------+
| vendor_module_product_label | Product Labels | Reindex required | Schedule  | idle (0 in backlog) | 2026-12-10 16:57:45 |
+-----------------------------+----------------+------------------+-----------+---------------------+---------------------+
```

Add two labels and build the index:

```sql
INSERT INTO vendor_module_label_product (product_id, label) VALUES (21, 'New'), (51, 'Sale');
```

```bash
bin/magento indexer:reindex vendor_module_product_label
```

```text
Product Labels index has been rebuilt successfully in 00:00:00
```

`vendor_module_product_label_index` now holds the rows of products 21 and 51, and the status is `Ready`. The full
rebuild also moved `mview_state.version_id` to the end of the changelog, so the two inserts aren't processed again.

In Update by Schedule mode, change the source data:

```sql
INSERT INTO vendor_module_label_product (product_id, label) VALUES (81, 'Bestseller');
UPDATE vendor_module_label_product SET label = 'Back in stock' WHERE product_id = 21;
```

`indexer:status` shows the schedule status `idle (2 in backlog)` until the cron job `indexer_update_all_views` runs.
`bin/magento cron:run --group=index` starts the group in a separate process, so the backlog drops to 0 a few seconds
after the command returns. Then the index holds:

```text
product_id  label
21          Back in stock
51          Sale
81          Bestseller
```

Switch to Update on Save and rebuild:

```bash
bin/magento indexer:set-mode realtime vendor_module_product_label
bin/magento indexer:reindex vendor_module_product_label
```

```text
Index mode for Indexer Product Labels was changed from 'Update by Schedule' to 'Update on Save'
Product Labels index has been rebuilt successfully in 00:00:00
```

Now a call of `ProductLabelWriter::save([111 => 'Limited', 51 => 'Clearance'])` updates the index in the same request,
without cron:

```text
product_id  label
21          Back in stock
51          Clearance
81          Bestseller
111         Limited
```

After `bin/magento indexer:set-mode schedule vendor_module_product_label`, a call for product 141 left the index
unchanged and wrote the product ID to the changelog instead (`idle (1 in backlog)`).

### Read the index on the storefront

Read an index table with a join, so the indexed values arrive with the products in one query. This observer adds the
label to the product collection of category and search result pages. The event `catalog_block_product_list_collection`
is dispatched by `Magento\Catalog\Block\Product\ListProduct` before the collection is loaded, in Luma and in Hyvä.
`etc/frontend/events.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Event/etc/events.xsd">
    <event name="catalog_block_product_list_collection">
        <observer name="vendor_module_add_product_label" instance="Vendor\Module\Observer\AddProductLabel"/>
    </event>
</config>
```

`Observer/AddProductLabel.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Observer;

use Magento\Catalog\Model\ResourceModel\Product\Collection;
use Magento\Framework\Event\Observer;
use Magento\Framework\Event\ObserverInterface;

class AddProductLabel implements ObserverInterface
{
    public function execute(Observer $observer): void
    {
        /** @var Collection $collection */
        $collection = $observer->getEvent()->getData('collection');
        $collection->getSelect()->joinLeft(
            ['product_label' => $collection->getTable('vendor_module_product_label_index')],
            'product_label.product_id = e.entity_id',
            ['product_label' => 'product_label.label']
        );
    }
}
```

The left join keeps products without a label. Every product of the list then carries the label as
`$product->getData('product_label')`. Print it in your theme's copy of the list template: in Luma,
`Magento_Catalog::product/list.phtml` with the loop variable `$_product`; in Hyvä,
`Magento_Catalog::product/list/item.phtml` with `$product`:

```php
<?php if ($_product->getData('product_label')): ?>
    <span class="product-label"><?= $escaper->escapeHtml($_product->getData('product_label')) ?></span>
<?php endif; ?>
```

On the test store with Luma, the category page showed "Limited" under product 111 and "Gift idea" under product 141,
and the toolbar count and paging didn't change. The core indexes are read the same ways:

- The price index is joined by `Magento\Catalog\Model\ResourceModel\Product\Collection::addPriceData()`, which resolves
  the table of the current website and customer group with
  `Magento\Catalog\Model\Indexer\Product\Price\PriceTableResolver`.
- `catalogsearch_fulltext` is never joined. Category and search pages load their products with
  `Magento\CatalogSearch\Model\ResourceModel\Fulltext\Collection`, which asks the search engine for the matching product
  IDs, sort order and layered navigation counts (`Magento\OpenSearch\SearchAdapter\Adapter`) and then loads these
  products from MySQL.

### Test the indexer

An integration test checks the indexer against a real database: create products with a fixture, write source rows,
reindex, and read the index table. The test setup is described on
[Integration testing](/docs/{{version}}/integration-testing). After the test installation, the framework switches every
indexer to Update on Save (`Magento\TestFramework\Application::setIndexerToRealtime()`), so the processor in
`ProductLabelWriter` reindexes immediately. `Test/Integration/Model/Indexer/ProductLabelTest.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Test\Integration\Model\Indexer;

use Magento\Catalog\Test\Fixture\Product as ProductFixture;
use Magento\Framework\App\ResourceConnection;
use Magento\Framework\Indexer\IndexerInterface;
use Magento\Framework\Indexer\IndexerRegistry;
use Magento\TestFramework\Fixture\DataFixture;
use Magento\TestFramework\Fixture\DataFixtureStorageManager;
use Magento\TestFramework\Fixture\DbIsolation;
use Magento\TestFramework\Helper\Bootstrap;
use PHPUnit\Framework\TestCase;
use Vendor\Module\Model\ProductLabelWriter;

#[DbIsolation(true)]
class ProductLabelTest extends TestCase
{
    private ResourceConnection $resource;
    private IndexerInterface $indexer;

    protected function setUp(): void
    {
        $objectManager = Bootstrap::getObjectManager();
        $this->resource = $objectManager->get(ResourceConnection::class);
        $this->indexer = $objectManager->get(IndexerRegistry::class)->get('vendor_module_product_label');
    }

    #[DataFixture(ProductFixture::class, count: 2, as: 'product')]
    public function testReindexListWritesTheLabelsOfTheGivenProducts(): void
    {
        $first = $this->getProductId('product1');
        $second = $this->getProductId('product2');
        $this->saveLabels([$first => 'New', $second => 'Sale']);

        $this->indexer->reindexList([$first, $second]);

        self::assertSame([$first => 'New', $second => 'Sale'], $this->getIndexedLabels([$first, $second]));
    }

    #[DataFixture(ProductFixture::class, as: 'product')]
    public function testReindexRowRemovesADeletedLabel(): void
    {
        $productId = $this->getProductId('product');
        $this->saveLabels([$productId => 'New']);
        $this->indexer->reindexRow($productId);

        $this->resource->getConnection()->delete(
            $this->resource->getTableName('vendor_module_label_product'),
            ['product_id = ?' => $productId]
        );
        $this->indexer->reindexRow($productId);

        self::assertSame([], $this->getIndexedLabels([$productId]));
    }

    #[DataFixture(ProductFixture::class, as: 'product')]
    public function testWriterUpdatesTheIndexInUpdateOnSaveMode(): void
    {
        self::assertFalse($this->indexer->isScheduled());
        $productId = $this->getProductId('product');

        Bootstrap::getObjectManager()->get(ProductLabelWriter::class)->save([$productId => 'Sale']);

        self::assertSame([$productId => 'Sale'], $this->getIndexedLabels([$productId]));
    }

    private function getProductId(string $fixture): int
    {
        return (int) DataFixtureStorageManager::getStorage()->get($fixture)->getId();
    }

    /**
     * @param array<int, string> $labels
     */
    private function saveLabels(array $labels): void
    {
        foreach ($labels as $productId => $label) {
            $this->resource->getConnection()->insertOnDuplicate(
                $this->resource->getTableName('vendor_module_label_product'),
                ['product_id' => $productId, 'label' => $label]
            );
        }
    }

    /**
     * @param int[] $productIds
     * @return array<int, string>
     */
    private function getIndexedLabels(array $productIds): array
    {
        $connection = $this->resource->getConnection();

        return $connection->fetchPairs(
            $connection->select()
                ->from($this->resource->getTableName('vendor_module_product_label_index'), ['product_id', 'label'])
                ->where('product_id IN (?)', $productIds)
                ->order('product_id')
        );
    }
}
```

Run it from `dev/tests/integration`:

```bash
cd dev/tests/integration
../../../vendor/bin/phpunit ../../../app/code/Vendor/Module/Test/Integration
```

```text
...                                                                 3 / 3 (100%)

Time: 00:00.391, Memory: 111.00 MB

OK (3 tests, 4 assertions)
```

`DbIsolation(true)` rolls each test back, which rules out DDL statements: `executeFull()` truncates and renames tables,
so the adapter refuses it inside the test transaction ("DDL statements are not allowed in transactions"). Test the
full rebuild in a test with `DbIsolation(false)` that deletes its own rows afterwards, or on a store with
`bin/magento indexer:reindex`. `setScheduled()` creates and drops triggers, so the same applies to tests that switch the
mode.

## Diagnose indexer problems

### Where the state is kept

`bin/magento indexer:status` reads two tables:

- `indexer_state` has one row per indexer. `status` is `valid`, `invalid`, `working` or `suspended` and becomes the
  Status column. `hash_config` is a hash of the indexer's declaration: `setup:upgrade` marks the indexer `invalid` when
  it no longer matches.
- `mview_state` has one row per view. `mode` is `enabled` in Update by Schedule mode, when the triggers and the
  changelog exist, and `disabled` in Update on Save mode. `status` (`idle`, `working` or `suspended`) becomes the
  Schedule Status column. `version_id` is the last changelog row that was processed.

The view ID is the indexer's `view_id`, which equals the indexer ID except for `customer_grid` (`customer_dummy`) and
`design_config_grid` (`design_config_dummy`).

```sql
SELECT indexer_id, status, updated FROM indexer_state WHERE indexer_id = 'vendor_module_product_label';
SELECT view_id, mode, status, version_id FROM mview_state WHERE view_id = 'vendor_module_product_label';
```

```text
indexer_id                   status  updated
vendor_module_product_label  valid   2026-12-10 17:06:49

view_id                      mode     status  version_id
vendor_module_product_label  enabled  idle    4
```

Every changelog row with a `version_id` above `mview_state.version_id` is waiting; that's the backlog.
[Inspect the backlog](/docs/{{version}}/indexer_xml#content-inspect-the-backlog) has the SQL that counts it.

### An indexer stuck in Processing

When the process of a full reindex is killed, for example by a deployment timeout or the out-of-memory killer, nothing
resets the status: `indexer_state.status` stays `working`, and `indexer:status` shows `Processing` long after the run
ended. The cron job `indexer_reindex_all_invalid` only rebuilds `invalid` indexers, so it never rebuilds this one, and
a manual reindex refuses to start:

```bash
bin/magento indexer:reindex catalogsearch_fulltext
```

```text
process error during indexation process:
Catalog Search index is locked by another reindex process. Skipping.
```

Check that no reindex is running anymore, then find the stuck indexers:

```sql
SELECT indexer_id, status, updated FROM indexer_state WHERE status = 'working';
```

```text
indexer_id              status   updated
catalogsearch_fulltext  working  2026-12-10 17:01:46
```

Mark the indexer invalid and rebuild it, or let cron rebuild it within a minute:

```bash
bin/magento indexer:reset catalogsearch_fulltext
bin/magento indexer:reindex catalogsearch_fulltext
```

```text
Catalog Search indexer has been invalidated.
Catalog Search index has been rebuilt successfully in 00:00:01
```

`indexer:reset` only sets the status to `invalid`. It doesn't change the view, the changelog or the triggers.

The same can happen to a view: when the cron job `indexer_update_all_views` dies while it processes a changelog,
`mview_state.status` stays `working`. The Schedule Status then shows, for example, `working (2 in backlog)` forever,
because the job skips views that aren't `idle`. A full `bin/magento indexer:reindex` of the indexer sets the view back
to `idle` and moves its `version_id` to the end of the changelog.

With `indexer/use_application_lock` in `app/etc/env.php`, Mage-OS detects both cases by itself; see
[Release the status of a dead process](#content-release-the-status-of-a-dead-process).

### Scheduled changes don't reach the index

An indexer is in Update by Schedule mode, its status is `Ready` and its backlog stays at 0, but changes don't show on
the storefront. The triggers that write to the changelog are missing. A database imported from a dump made with
`mysqldump --skip-triggers` or `mariadb-dump --skip-triggers` has none, while `mview_state.mode` still says `enabled`,
so Mage-OS doesn't notice. Both tools include triggers unless you pass that option.

List the triggers of the database:

```sql
SELECT EVENT_OBJECT_TABLE, COUNT(*) AS triggers
FROM information_schema.TRIGGERS
WHERE TRIGGER_SCHEMA = DATABASE()
GROUP BY EVENT_OBJECT_TABLE;
```

After the import, the result was empty. Every table that a view in Update by Schedule mode subscribes to should have
three triggers, one each for insert, update and delete:

```text
EVENT_OBJECT_TABLE                 triggers
catalogrule_product_price          3
catalog_product_entity             3
catalog_product_entity_datetime    3
catalog_product_entity_decimal     3
catalog_product_entity_int         3
catalog_product_entity_tier_price  3
catalog_product_link               3
catalog_product_website            3
customer_address_entity            3
customer_entity                    3
customer_entity_datetime           3
customer_entity_decimal            3
customer_entity_int                3
inventory_source_item              3
vendor_module_label_product        3
```

`bin/magento indexer:set-mode schedule` doesn't help: the view is already enabled, so the command prints "Index mode
for Indexer Product Labels has not been changed" and creates nothing. Recreate the triggers, then rebuild the
indexers in Update by Schedule mode, because the changes made without triggers are in no changelog:

```bash
bin/magento setup:db-schema:upgrade
bin/magento indexer:reindex vendor_module_product_label catalog_product_price
```

`setup:db-schema:upgrade`, like `setup:upgrade`, runs `Magento\Indexer\Setup\Recurring`, which drops and creates the
triggers of every view in Update by Schedule mode and keeps the changelog tables. On the test store it restored all 45
triggers in under three seconds. On `main`, it rebuilds only triggers that are missing, whose statements changed or
whose `DEFINER` isn't the database user of the store ([#626](https://github.com/mage-os/mageos-magento2/pull/626),
unreleased). See [An upgrade waits for table locks](#content-an-upgrade-waits-for-table-locks).

### An upgrade waits for table locks

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, `setup:upgrade` and `setup:db-schema:upgrade` drop and create the triggers of every
> indexer in Update by Schedule mode, even when nothing changed
> ([magento2#33386](https://github.com/magento/magento2/issues/33386)). The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/626) is unreleased.

Dropping or creating a trigger needs an exclusive lock on its table. If a transaction that has read
`catalog_product_entity` is still open, for example in an export or a backup, the upgrade stops at "Running schema
recurring..." and waits. New queries on that table then wait behind it, so product pages can hang too. When
`lock_wait_timeout` runs out, the upgrade fails:

```text
SQLSTATE[HY000]: General error: 1205 Lock wait timeout exceeded; try restarting transaction, query was: DROP TRIGGER IF EXISTS `trg_catalog_product_entity_after_insert`
```

By default, that takes a day on MariaDB and a year on MySQL. Look for the waiting statements from another connection:

```sql
SELECT id, time, state, LEFT(info, 60) AS query
FROM information_schema.PROCESSLIST
WHERE state = 'Waiting for table metadata lock';
```

End the transaction that holds the lock, then run the upgrade again if it failed. In releases without the fix, run
`setup:upgrade` in maintenance mode, with cron, exports and backups stopped.

With the fix, an upgrade keeps every trigger whose statements and `DEFINER` are current. On the test store, two
upgrades in a row rebuilt all 66 triggers each time before the fix and none after it. An upgrade still rebuilds a
trigger, and needs the lock for it, when:

- it's missing, or its statements changed, for example because a module added or removed a subscription;
- its `DEFINER` isn't the account Mage-OS connects with, for example after importing a dump from another server;
- the order of its statements changed, which can happen once after you switch indexer modes.

### A growing backlog

The Schedule Status shows a backlog that keeps growing, for example `idle (100 in backlog)` after a price import, and
the storefront shows the old data: on the test store, the category page showed the old prices of 100 products changed
with SQL until the next cron run. The cron job `indexer_update_all_views` doesn't run. Check when the indexer jobs last
finished:

```sql
SELECT job_code, MAX(finished_at) AS last_success
FROM cron_schedule
WHERE job_code LIKE 'indexer%' AND status = 'success'
GROUP BY job_code;
```

```text
job_code                     last_success
indexer_reindex_all_invalid  2026-12-10 17:07:08
indexer_update_all_views     2026-12-10 17:07:08
```

If the time isn't from the last minute or two, cron or its `index` group isn't running; see
[Cron jobs](/docs/{{version}}/cron-jobs#content-check-what-ran). `bin/magento cron:run --group=index` processes the
backlog once, and a full `indexer:reindex` of the indexer also clears it. A Schedule Status of `working` that doesn't
change points to a view stuck in `working`, described above. The processed rows stay in the `_cl` table until the
job `indexer_clean_all_changelogs` deletes them.

## Tune indexing

The settings in this section mainly affect full reindexes.
[Batch size and memory](/docs/{{version}}/indexer_xml#content-batch-size-and-memory) covers the changelog batches of
Update by Schedule.

### Catalog price rules

Even a partial catalog rule reindex for one product rebuilds
`catalogrule_group_website`. It lists each active combination of rule,
customer group and website once. In Mage-OS 4.2, finding those combinations
can scan all of `catalogrule_product`, which has a row for each matching
product in each combination.

The [query on `main`](https://github.com/mage-os/mageos-magento2/pull/748)
first selects distinct combinations of rule, start time, end time, website
and customer group. Those are the first five columns of an existing unique
index, so MySQL and MariaDB can skip repeated entries. The date filter and
the rows written to `catalogrule_group_website` stay the same. This change
is unreleased and needs no configuration or schema change.

### Reindex in parallel

The environment variable `MAGE_INDEXER_THREADS_COUNT` lets `Magento\Indexer\Model\ProcessManager` fork child
processes during a full reindex. It works only on the command line, with the PHP extension `pcntl`, and not during
`setup:install` and `setup:upgrade`. Set it for `bin/magento indexer:reindex` or in the environment of the cron process:

```bash
MAGE_INDEXER_THREADS_COUNT=4 bin/magento indexer:reindex catalog_product_price
```

Four indexers split their work into units and run up to that many units at the same time:

| Indexer | One process per |
|---------|-----------------|
| `catalogsearch_fulltext` | Store view |
| `catalog_category_product`, `catalog_product_category` | Store view |
| `catalog_product_price` | Price dimension, see [Price index dimensions](#content-price-index-dimensions) |
| `inventory` | Stock other than the default stock, when there are two or more |

All other indexers ignore the variable, and a store with one store view gains nothing for search and categories. On
the test store, with the price index split by customer group, the command above forked four child processes.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, a reindex with `MAGE_INDEXER_THREADS_COUNT` above 1 fails with "Fail in child process"
> when the cache uses Redis or Valkey, because the child processes share the parent's cache connection
> ([mageos-magento2#516](https://github.com/mage-os/mageos-magento2/issues/516)). Leave the variable unset on such
> stores. A failed run can leave the indexer in `Processing`; reset it as described in
> [An indexer stuck in Processing](#content-an-indexer-stuck-in-processing).

On the test store, every parallel price reindex failed with the Valkey cache and succeeded with the file cache.

### Price index dimensions

The price index can be split into one table per website, per customer group or both:

```bash
bin/magento indexer:show-dimensions-mode
bin/magento indexer:set-dimensions-mode catalog_product_price customer_group
```

```text
Dimensions mode for indexer "Product Price" was changed from 'none' to 'customer_group'
```

The modes are `none` (the default), `website`, `customer_group` and `website_and_customer_group`. Changing the mode
marks the price index `invalid`. The next reindex fills one table per dimension, `catalog_product_index_price_cg0` to
`catalog_product_index_price_cg3` for the four customer groups of the test store, and leaves
`catalog_product_index_price` empty; the storefront reads the table of the visitor's website and customer group. The
split gives `MAGE_INDEXER_THREADS_COUNT` one unit per table and makes each table smaller. It pays off for large
catalogs with many websites or customer groups.

### Batch sizes

The full reindex of the core catalog indexers works in batches. The keys below `indexer/batch_size` in
`app/etc/env.php` override the defaults, which come from `di.xml` arguments and class constants:

| Key below `indexer/batch_size` | What one batch is | Default |
|--------------------------------|-------------------|---------|
| `catalog_product_price/default`, `catalog_product_price/<product_type>` | Products per batch of the price reindex | 5000 |
| `catalog_category_product` | Rows per batch of the category product reindex | 100000 |
| `cataloginventory_stock/default`, `cataloginventory_stock/<product_type>` | Products per batch of the stock reindex | 200 |
| `catalogsearch_fulltext/mysql_get` | Products read from MySQL per query | 1000 |
| `catalogsearch_fulltext/partial_reindex` | Product IDs per batch when the search index is updated for changed products | 1000 |
| `catalogsearch_fulltext/elastic_save` | Documents per request to the search engine | 500 |
| `inventory/default` | Rows per insert into an inventory stock index | 100 |

`<product_type>` is a product type such as `simple` or `configurable`; without it, `default` applies. The setting is
read with `Magento\Framework\App\DeploymentConfig`, so add it to the array in `app/etc/env.php`:

```php
'indexer' => [
    'batch_size' => [
        'catalogsearch_fulltext' => [
            'mysql_get' => 200
        ]
    ]
],
```

With this setting, the test store's search reindex read its products with `LIMIT 200` instead of `LIMIT 1000`. For the
price, category product and stock indexers, Mage-OS raises the session's `tmp_table_size` and `max_heap_table_size` to
fit one batch and logs a warning when a batch needs more than 20% of `innodb_buffer_pool_size`. Lower a batch size when
a reindex runs out of memory or hits that warning; raise it only when the database has memory to spare.

### Release the status of a dead process

`indexer/use_application_lock` ties the `working` status to a lock held by the process that set it. The lock comes
from the lock provider in `app/etc/env.php` (`db` by default, a MySQL lock that ends with the connection).
`app/etc/env.php`:

```php
'indexer' => [
    'use_application_lock' => true
],
```

Merge it with the `batch_size` key if you use both. When the process is gone, Mage-OS reads an indexer in `working` as
`invalid` and a view in `working` as `idle`. On the test store, a reindex killed with `SIGKILL` showed
`Reindex required` instead of `Processing`, and the next `indexer_reindex_all_invalid` run rebuilt it; a killed
changelog update showed `idle (2 in backlog)` and the next run processed the backlog. `indexer_state` still contains
`working` in these cases, so SQL queries show a different status than `indexer:status`.

## Related pages

- [indexer.xml](/docs/{{version}}/indexer_xml)
- [mview.xml](/docs/{{version}}/mview_xml)
- [Cache management](/docs/{{version}}/cache-management)
- [Cron jobs](/docs/{{version}}/cron-jobs)
- [cron_groups.xml](/docs/{{version}}/cron_groups_xml)
- [db_schema.xml](/docs/{{version}}/db_schema_xml)
- [CLI commands](/docs/{{version}}/cli-commands)
- [Integration testing](/docs/{{version}}/integration-testing)
- [Add a custom search engine](/docs/{{version}}/add-a-custom-search-engine)

## Frequently asked questions

### Do I need a full reindex after switching an indexer to Update by Schedule?

No. `bin/magento indexer:set-mode schedule` creates the changelog table and the triggers and keeps the status, so an
indexer that was `Ready` stays `Ready`. The other direction is different: `indexer:set-mode realtime` drops the
changelog and marks the indexer `invalid`, so it needs a full reindex.

### Why does indexer:reindex say that an index is locked by another reindex process?

The indexer's status in `indexer_state` is `working`, either because a reindex runs at this moment or because one was
killed. Make sure that none runs, then run `bin/magento indexer:reset` with the indexer ID and reindex it. With
`indexer/use_application_lock` enabled, Mage-OS treats the status of a killed process as `invalid` by itself.

### Why don't changes show although the indexer runs on schedule and its backlog is 0?

The triggers that record changes are probably missing, typically after importing a database dump made with
`--skip-triggers`. `bin/magento setup:db-schema:upgrade` restores them for every indexer in Update by Schedule mode;
reindex these indexers afterwards, because the changes made in between are in no changelog.

### Does the storefront see a half-built index during a full reindex?

Not with an index built like the example on this page: it fills a replica table and swaps it in at the end. The search
index works the same way, because a full rebuild of `catalogsearch_fulltext` writes a new index and moves the alias to
it when it's complete.
[Build a large index table safely](/docs/{{version}}/indexer_xml#content-build-a-large-index-table-safely) names the
core indexers that use a replica table.
