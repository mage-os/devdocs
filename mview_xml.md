---
description: mview.xml reference for Mage-OS. Subscribe an indexer to database tables, so triggers write changed IDs to a changelog for Update by Schedule.
keywords: Mage-OS, mview.xml, materialized view, changelog, subscriptions, triggers, Update by Schedule, indexer, entity_column, mview_state
---

# mview.xml

[TOC]

`etc/mview.xml` declares a view: the tables whose changes an indexer must process when it runs in "Update by Schedule"
mode. For each subscribed table, Mage-OS creates database triggers that write the ID of every inserted, updated or
deleted row to the changelog table of the view, and a cron job passes the new IDs to the indexer.
`Magento\Framework\Mview\Config\Reader` reads the files.

The indexer itself is declared in [indexer.xml](/docs/{{version}}/indexer_xml); its `view_id` names the view. How
indexers and their modes work is explained on [Indexers](/docs/{{version}}/indexers).

## Location and merging

- Path: `<module>/etc/mview.xml`. There are no area-specific variants.
- Files merge by view `id` and table `name`. A module can subscribe a view of another module to one more table by
  repeating the view with its `id`, `class` and `group` and only the new `table`.
- The configuration is cached in the `config` cache. Triggers are created by `bin/magento setup:upgrade` and
  `bin/magento indexer:set-mode schedule`, not by a cache flush.
- Schema: `urn:magento:framework:Mview/etc/mview.xsd`.

## Example

An indexer that must be updated when a product or one of its integer attributes changes. `etc/indexer.xml` declares
the indexer with the view ID `vendor_faq_product`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Indexer/etc/indexer.xsd">
    <indexer id="vendor_faq_product" view_id="vendor_faq_product"
             class="Vendor\Module\Model\Indexer\FaqProduct">
        <title translate="true">FAQ Products</title>
        <description translate="true">Links FAQ questions to products</description>
    </indexer>
</config>
```

`etc/mview.xml` subscribes the view to two tables:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Mview/etc/mview.xsd">
    <view id="vendor_faq_product" class="Vendor\Module\Model\Indexer\FaqProduct" group="indexer">
        <subscriptions>
            <table name="catalog_product_entity" entity_column="entity_id"/>
            <table name="catalog_product_entity_int" entity_column="entity_id"/>
        </subscriptions>
    </view>
</config>
```

The class implements `Magento\Framework\Mview\ActionInterface`; its `execute()` receives the IDs from the changelog.
The full indexer class is shown on [indexer.xml](/docs/{{version}}/indexer_xml#content-example).

`bin/magento setup:upgrade` registered the new indexer in "Update by Schedule" mode, created the changelog table
`vendor_faq_product_cl` and these triggers:

```text
trg_catalog_product_entity_after_delete        DELETE  catalog_product_entity
trg_catalog_product_entity_after_insert        INSERT  catalog_product_entity
trg_catalog_product_entity_after_update        UPDATE  catalog_product_entity
trg_catalog_product_entity_int_after_delete    DELETE  catalog_product_entity_int
trg_catalog_product_entity_int_after_insert    INSERT  catalog_product_entity_int
trg_catalog_product_entity_int_after_update    UPDATE  catalog_product_entity_int
```

The update trigger of `catalog_product_entity_int` writes to the changelog only if a column changed:

```sql
BEGIN
IF (NOT(NEW.`value_id` <=> OLD.`value_id`) OR NOT(NEW.`attribute_id` <=> OLD.`attribute_id`)
    OR NOT(NEW.`store_id` <=> OLD.`store_id`) OR NOT(NEW.`entity_id` <=> OLD.`entity_id`)
    OR NOT(NEW.`value` <=> OLD.`value`))
THEN INSERT INTO `vendor_faq_product_cl` (`entity_id`) VALUES (NEW.`entity_id`); END IF;
END
```

The statement is wrapped here; the database stores it on one line. Four updates on the test store gave this result:

| Update | Changelog row |
|--------|---------------|
| `value = value` on an attribute of product 5 | none |
| `status` of product 6 changed | `6` |
| Only `updated_at` of product 7 changed | none |
| `has_options` of product 8 changed | `8` |

After two more changes, to products 9 and 10, `Magento\Indexer\Model\Processor::updateMview()`, which the cron job
`indexer_update_all_views` runs every minute, called `execute()` with the IDs `9` and `10`, and
`mview_state.version_id` moved to the last processed changelog row. See
[How Update by Schedule works](/docs/{{version}}/indexer_xml#content-how-update-by-schedule-works).

## Reference

### config

The root element. Contains one or more `view` elements.

### view

| Attribute | Required | Description |
|-----------|----------|-------------|
| `id` | yes | View ID, unique. Equals the `view_id` of the indexer. The changelog table is `<id>_cl`. |
| `class` | yes | Class implementing `Magento\Framework\Mview\ActionInterface`, usually the indexer class. |
| `group` | yes | View group. The core cron jobs process only the group `indexer`, which every core view uses. A view in another group is never updated unless your own code processes the group. |
| `walker` | no | Class that reads the changelog in batches. Default: `Magento\Framework\Mview\View\ChangelogBatchWalker`. |

Contains an optional `subscriptions` element.

### subscriptions

Contains one or more `table` elements. Each combination of `name` and `entity_column` may appear once.

### table

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Table to watch. Allowed characters: `[a-z_]`, so a table name with digits can't be subscribed. |
| `entity_column` | yes | Column whose value the triggers write to the changelog. Allowed characters: `[a-z_]`. All tables of a view must deliver the same kind of ID, because they feed the same `execute()` call. |
| `processor` | no | Class that handles `additionalColumns`. Default: `Magento\Framework\Mview\View\AdditionalColumnsProcessor\DefaultProcessor`. |
| `subscription_model` | no | Deprecated in the schema, but still used: a class implementing `Magento\Framework\Mview\View\SubscriptionInterface` that creates the triggers instead of `Magento\Framework\Mview\View\Subscription`. |

A `table` can contain one `additionalColumns` element with `column` elements, which write more values to extra
changelog columns. No core `mview.xml` uses them.

| Attribute (of `column`) | Required | Description |
|-----------|----------|-------------|
| `name` | no | Column of the subscribed table. |
| `cl_name` | no | Column of the changelog table that receives the value. |
| `constant` | no | Constant value to write instead of a column value. |

## Triggers

- There is one trigger per table and event (`trg_<table>_after_insert`, `_after_update`, `_after_delete`). When several
  views subscribe to the same table, the trigger contains one statement per view in "Update by Schedule" mode.
- The update trigger ignores changes to `updated_at`. More columns can be ignored with the `ignoredUpdateColumns` and
  `ignoredUpdateColumnsBySubscription` arguments of `Magento\Framework\Mview\View\Subscription` in
  [di.xml](/docs/{{version}}/di_xml).
- `bin/magento indexer:set-mode realtime <indexer>` removes the triggers of the subscribed tables and drops the
  changelog table; `indexer:set-mode schedule` creates both again.
- After you add a `table`, `setup:upgrade` created its triggers for an indexer in "Update by Schedule" mode.
- Views on the same table share its triggers. The `subscription_model` of one of these views writes the statements of
  all of them, so a custom `subscription_model` that changes the statements doesn't always win:
  `indexer:set-mode schedule` writes the triggers with the view you switch, `setup:upgrade` possibly with another one.
  With the unreleased [mageos-magento2#626](https://github.com/mage-os/mageos-magento2/pull/626), `setup:upgrade` uses
  the last enabled view on the table. Compare `ACTION_STATEMENT` in `information_schema.TRIGGERS` before and after the
  upgrade.
- An upgrade that rebuilds triggers needs an exclusive lock on their tables. See
  [An upgrade waits for table locks](/docs/{{version}}/indexers#content-an-upgrade-waits-for-table-locks).

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, neither `setup:upgrade` nor `indexer:set-mode realtime` removes the triggers of a table
> that was removed from `mview.xml` ([mageos-magento2#518](https://github.com/mage-os/mageos-magento2/issues/518)). In
> realtime mode the changelog table is gone, so every insert into the table then fails with
> `Table 'magento.vendor_faq_product_cl' doesn't exist`. Remove a subscription in the order below.

Remove a subscription in this order:

```bash
bin/magento indexer:set-mode realtime vendor_faq_product
# remove the <table> from etc/mview.xml
bin/magento cache:clean config
bin/magento indexer:set-mode schedule vendor_faq_product
```

The first command still knows the table and removes its triggers. Deploy the same steps to every environment. If a
deployment already left such triggers, find them with
`SELECT TRIGGER_NAME, ACTION_STATEMENT FROM information_schema.TRIGGERS` and drop the ones that write to your
changelog, or switch the indexer to realtime and back after you put the table back temporarily.

The same applies to a whole module: after `module:disable` or removing a module with an `mview.xml`, its triggers and
changelog table stayed, and the triggers kept writing to the changelog. Switch its indexers to realtime before you
disable or remove it.

Except for the parts on the unreleased fix, everything on this page was run on Mage-OS 4.0.0 in developer mode with
MariaDB. Mage-OS 4.1.0 and 4.2.0 don't change the `Mview` framework.

## Related pages

- [indexer.xml](/docs/{{version}}/indexer_xml)
- [Indexers](/docs/{{version}}/indexers)
- [crontab.xml](/docs/{{version}}/crontab_xml)
- [db_schema.xml](/docs/{{version}}/db_schema_xml)
