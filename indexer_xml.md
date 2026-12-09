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
indexers whose declaration changed as invalid and recreates the database triggers of indexers that run on schedule.

## Location and merging

- Path: `<module>/etc/indexer.xml`. It's global; themes can't declare indexers.
- `indexer.xml` files merge by `indexer` `id`, `fieldset` `name`, `field` `name` and `dependencies/indexer`
  `id`. A module can extend another module's indexer by repeating its `id` without `view_id` and `class`.
  `Magento_CatalogRule` does this to add a dependency to `catalog_product_price`. After merging, every indexer must have
  `view_id` and `class`.
- Schema: `urn:magento:framework:Indexer/etc/indexer.xsd`.

## Example

An indexer that builds a product label table. It reads stock data, so it declares a dependency on the
`cataloginventory_stock` indexer. `etc/indexer.xml`:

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
interfaces. `ProductLabelIndex` stands for your own resource model that writes the index table.
`Model/Indexer/ProductLabel.php`:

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

These elements describe declarative indexers built on
`Magento\Framework\Indexer\Action\Entity`, such as the Admin customer grid (`customer_grid` in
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

### mview.xml

The elements of `mview.xml` (`view`, `subscriptions`, `table`) are on [mview.xml](/docs/{{version}}/mview_xml).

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
`indexer:set-status` sets the status directly; these commands, the dimension modes of the price index and the status
values are described on [Indexers](/docs/{{version}}/indexers#content-manage-indexers-on-the-command-line).

## Related pages

- [Indexers](/docs/{{version}}/indexers)
- [mview.xml](/docs/{{version}}/mview_xml)
- [crontab.xml](/docs/{{version}}/crontab_xml) and [cron_groups.xml](/docs/{{version}}/cron_groups_xml)
- [db_schema.xml](/docs/{{version}}/db_schema_xml): declare the index table.
- [CLI commands](/docs/{{version}}/cli-commands)
- [Cache management](/docs/{{version}}/cache-management)
