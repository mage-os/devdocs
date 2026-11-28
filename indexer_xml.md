---
description: indexer.xml and mview.xml reference for Mage-OS. Declare an indexer, its dependencies and changelog subscriptions, and manage it with bin/magento.
keywords: Mage-OS, indexer.xml, mview.xml, indexer, changelog, Update by Schedule, indexer:reindex, indexer:set-mode, subscriptions
---

# indexer.xml

[TOC]

`indexer.xml` declares an indexer: its code, the class that builds the index, and the title shown in System > Tools > Index Management and in `bin/magento indexer:info`. `Magento\Framework\Indexer\Config\Reader` reads it. A matching `mview.xml` declares which database tables the indexer watches when it runs in "Update by Schedule" mode. After you add or change either file, run `bin/magento setup:upgrade`: it registers new indexers, marks indexers whose declaration changed as invalid and recreates the database triggers of indexers that run on schedule.

## Location and merging

- Paths: `<module>/etc/indexer.xml` and `<module>/etc/mview.xml`. Both are global; themes can't declare indexers.
- `indexer.xml` files merge by `indexer` `id`, `fieldset` `name`, `field` `name` and `dependencies/indexer` `id`. A module can extend another module's indexer by repeating its `id` without `view_id` and `class`. `Magento_CatalogRule` does this to add a dependency to `catalog_product_price`. After merging, every indexer must have `view_id` and `class`.
- `mview.xml` files merge by `view` `id` and `table` `name`.
- Schemas: `urn:magento:framework:Indexer/etc/indexer.xsd` and `urn:magento:framework:Mview/etc/mview.xsd`.

## Example

An indexer that builds a product label table. It reads stock data, so it declares a dependency on the `cataloginventory_stock` indexer. `etc/indexer.xml`:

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

`etc/mview.xml` subscribes the view to the tables whose changes affect the index:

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

The class implements `Magento\Framework\Indexer\ActionInterface` for full and partial reindexing and `Magento\Framework\Mview\ActionInterface` for "Update by Schedule". The untyped `$id` and `$ids` parameters follow the interfaces. `ProductLabelIndex` stands for your own resource model that writes the index table.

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
     * Rebuilds the whole index, for example on bin/magento indexer:reindex.
     */
    public function executeFull(): void
    {
        $this->index->rebuild();
    }

    /**
     * @param int[] $ids
     */
    public function executeList(array $ids): void
    {
        $this->index->rebuild(array_map('intval', $ids));
    }

    /**
     * @param int $id
     */
    public function executeRow($id): void
    {
        $this->index->rebuild([(int) $id]);
    }

    /**
     * Called by cron with the entity IDs from the changelog table.
     *
     * @param int[] $ids
     */
    public function execute($ids): void
    {
        $this->index->rebuild(array_map('intval', $ids));
    }
}
```

## Reference

### config (indexer.xml)

The root element. Contains one or more `indexer` elements.

### indexer

Child of `config`. Contains `title`, `description`, `fieldset`, `saveHandler` and `structure` in any order, then an optional `dependencies` element.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `id` | yes | Indexer code, used by `bin/magento indexer:*` commands and stored in the `indexer_state` table. Unique. |
| `view_id` | yes, after merging | `id` of the `mview.xml` view that tracks changes for "Update by Schedule". Allowed characters: `[a-zA-Z0-9_]`. Unique. |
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

Mage-OS sorts indexers so that the listed ones run first, invalidates this indexer whenever one of them is invalidated, and, when a listed indexer updates rows on save, updates the same rows in this indexer, unless this indexer runs on schedule.

### fieldset, field, reference, saveHandler, structure

These elements describe declarative indexers built on `Magento\Framework\Indexer\Action\Entity`, such as the Admin customer grid (`customer_grid` in `Magento_Customer`). An indexer with its own `class`, like the example, doesn't need them.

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

`saveHandler` and `structure` each have one required attribute, `class`: the class that writes the index (core: `Magento\Framework\Indexer\SaveHandler\Grid`) and the class that creates the index table (core: `Magento\Framework\Indexer\GridStructure`).

### config (mview.xml)

The root element. Contains one or more `view` elements.

### view

| Attribute | Required | Description |
|-----------|----------|-------------|
| `id` | yes | Equals the indexer's `view_id`. The changelog table is named `<id>_cl`. |
| `class` | yes | Class implementing `Magento\Framework\Mview\ActionInterface`; usually the indexer class. |
| `group` | yes | Group of the view. Core views use `indexer`. |
| `walker` | no | Class that reads the changelog in batches. Default: `Magento\Framework\Mview\View\ChangelogBatchWalker`. |

### subscriptions and table

`subscriptions` is an optional child of `view` and contains one or more `table` elements.

| Attribute (of `table`) | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Table to watch. Allowed characters: `[a-z_]`, so table names with digits can't be subscribed. |
| `entity_column` | yes | Column whose value is written to the changelog. Allowed characters: `[a-z_]`. All tables of one view must deliver the same kind of ID, because they all feed the same `execute($ids)` call. |
| `processor` | no | Class that handles `additionalColumns`. Default: `Magento\Framework\Mview\View\AdditionalColumnsProcessor\DefaultProcessor`. |
| `subscription_model` | no | Deprecated in the schema. |

A `table` can contain `additionalColumns` with `column` elements (`name`, `cl_name`, `constant`) to declare extra changelog columns. No core `mview.xml` uses them.

## How Update by Schedule works

1. `bin/magento indexer:set-mode schedule <indexer>` creates the changelog table `<view_id>_cl` (columns `version_id` and `entity_id`) and MySQL triggers on every subscribed table. The triggers write the `entity_column` value of each inserted, updated or deleted row to the changelog. An update is recorded only if a column other than `updated_at` changes.
2. The cron job `indexer_update_all_views` (group `index`, every minute) passes the new IDs to `execute()` of the view class.
3. `indexer_clean_all_changelogs` (every 5 minutes) removes processed changelog rows except the newest one, and `indexer_reindex_all_invalid` (every minute) fully rebuilds invalid indexers.

`bin/magento indexer:set-mode realtime <indexer>` removes the triggers, drops the changelog table and marks the indexer invalid ("Reindex required"); the indexer then updates on save through `executeRow()` and `executeList()`, if the code that saves your data calls them (for example through a processor based on `Magento\Framework\Indexer\AbstractProcessor`). Cron must run for scheduled indexers; see [crontab.xml](/docs/{{version}}/crontab_xml).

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

All of these commands except `indexer:info` take a space-separated list of indexer codes; without a list they apply to every indexer. `setup:upgrade` creates new indexers in "Update by Schedule" mode and marks them invalid until the first full reindex.

## Related pages

- [Indexers](/docs/{{version}}/indexers)
- [crontab.xml](/docs/{{version}}/crontab_xml) and [cron_groups.xml](/docs/{{version}}/cron_groups_xml)
- [db_schema.xml](/docs/{{version}}/db_schema_xml): declare the index table.
- [CLI commands](/docs/{{version}}/cli-commands)
- [Cache management](/docs/{{version}}/cache-management)
