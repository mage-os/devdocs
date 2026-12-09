---
description: Reference for db_schema.xml in Mage-OS. Tables, column types, constraints and indexes, the whitelist, renaming, and the setup:upgrade options.
keywords: Mage-OS, db_schema.xml, declarative schema, db_schema_whitelist.json, setup:upgrade, dry-run, safe-mode, foreign key, column types
---

# db_schema.xml

[TOC]

`etc/db_schema.xml` declares the tables of a module as the target state of the database (declarative
schema). `bin/magento setup:upgrade` merges the files of all enabled modules, compares the result with the
live database and runs the SQL needed to get there: it creates and alters tables, columns, constraints and
indexes, and drops the ones that were removed, if they are whitelisted. Run `bin/magento setup:upgrade` after
every change, and regenerate `db_schema_whitelist.json` when you add, rename or remove something.

## Location and merging

- Path: `<module>/etc/db_schema.xml`, with `<module>/etc/db_schema_whitelist.json` next to it.
- Files are read in module load order and merged by table `name`, by column `name` and by the `referenceId`
  of constraints and indexes. A module can therefore add columns to another module's table, or change or
  remove (`disabled="true"`) elements it doesn't own, by declaring the same table.
- An element that disappears from the merged declaration is dropped only if a `db_schema_whitelist.json`
  lists it. This protects tables and columns that weren't created by declarative schema.
- Schema: `urn:magento:framework:Setup/Declaration/Schema/etc/schema.xsd`.

> **Warning**
> `setup:upgrade` reads the `db_schema.xml` files of enabled modules only, but the whitelists of all installed modules.
> After `bin/magento module:disable Vendor_Module`, the next `setup:upgrade` therefore drops the tables and columns
> that `Vendor_Module` declared and whitelisted, with their data. Back up the database, or run
> `setup:upgrade --safe-mode=1` (see below), before you disable a module that has tables of its own.

## Example

`etc/db_schema.xml` with one table, a primary key, a unique key, a foreign key to the core `store` table and
two indexes:

```xml
<?xml version="1.0"?>
<schema xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Setup/Declaration/Schema/etc/schema.xsd">
    <table name="vendor_module_item" resource="default" engine="innodb" comment="Vendor Module Items">
        <column xsi:type="int" name="item_id" unsigned="true" nullable="false" identity="true" comment="Item ID"/>
        <column xsi:type="smallint" name="store_id" unsigned="true" nullable="false" default="0"
                comment="Store ID"/>
        <column xsi:type="varchar" name="sku" length="64" nullable="false" comment="SKU"/>
        <column xsi:type="varchar" name="title" length="255" nullable="true" comment="Title"/>
        <column xsi:type="text" name="description" nullable="true" comment="Description"/>
        <column xsi:type="decimal" name="price" precision="20" scale="6" nullable="false" default="0"
                comment="Price"/>
        <column xsi:type="boolean" name="is_active" nullable="false" default="true" comment="Is Active"/>
        <column xsi:type="timestamp" name="created_at" on_update="false" nullable="false"
                default="CURRENT_TIMESTAMP" comment="Created At"/>
        <column xsi:type="timestamp" name="updated_at" on_update="true" nullable="false"
                default="CURRENT_TIMESTAMP" comment="Updated At"/>
        <constraint xsi:type="primary" referenceId="PRIMARY">
            <column name="item_id"/>
        </constraint>
        <constraint xsi:type="unique" referenceId="VENDOR_MODULE_ITEM_SKU_STORE_ID">
            <column name="sku"/>
            <column name="store_id"/>
        </constraint>
        <constraint xsi:type="foreign" referenceId="VENDOR_MODULE_ITEM_STORE_ID_STORE_STORE_ID"
                    table="vendor_module_item" column="store_id"
                    referenceTable="store" referenceColumn="store_id" onDelete="CASCADE"/>
        <index referenceId="VENDOR_MODULE_ITEM_IS_ACTIVE" indexType="btree">
            <column name="is_active"/>
        </index>
        <index referenceId="VENDOR_MODULE_ITEM_TITLE_DESCRIPTION" indexType="fulltext">
            <column name="title"/>
            <column name="description"/>
        </index>
    </table>
</schema>
```

`store_id` is `smallint unsigned` because the referenced `store.store_id` is: both columns of a foreign key
need the same type and sign.

## Reference

### schema

Root element. Contains any number of `<table>` elements. Table names must be unique per file.

### table

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Table name without the installation's table prefix. |
| `resource` | no | Database connection: `default`, `checkout` or `sales`. Use `default`; core uses `checkout` for quote tables and `sales` for order tables. |
| `engine` | no | `innodb` (default) or `memory`. |
| `comment` | no | Table comment. |
| `charset` | no | Character set. On the supported database versions the default is `utf8mb4`. |
| `collation` | no | Collation. On the supported database versions the default is `utf8mb4_general_ci`. |
| `onCreate` | no | `migrateDataFromAnotherTable(old_table)`: copy all rows of `old_table` into this table, by column position, when it's created. See [Rename a table or column](#content-rename-a-table-or-column). |
| `disabled` | no | `true` drops a table declared by another module. |

A table contains `<column>`, `<constraint>` and `<index>` elements in any order. Column names, constraint
`referenceId`s and index `referenceId`s must each be unique within the table.

### column

Attributes of every column type:

| Attribute | Required | Description |
|-----------|----------|-------------|
| `xsi:type` | yes | Column type, see the next table. |
| `name` | yes | Column name, at most 64 characters. |
| `nullable` | no | `true` (default) or `false`. Note the default: declare `nullable="false"` for required columns. |
| `comment` | no | Column comment. |
| `onCreate` | no | `migrateDataFrom(old_column)`: fill the new column from `old_column` when it's created. A simple SQL expression is allowed too, for example `migrateDataFrom(price * 100)`. |
| `disabled` | no | `true` removes a column declared by another module. |

Column types and their extra attributes:

| `xsi:type` | Extra attributes |
|------------|------------------|
| `int`, `smallint`, `tinyint`, `bigint` | `unsigned` (default `false`), `identity` for auto-increment (default `false`; an identity column is never nullable), `default` (non-negative integer or `null`), `padding` (deprecated, ignored). |
| `decimal` | `precision` (0 to 65, default 10), `scale` (0 to 30, default 0), `unsigned`, `default`. Use it for prices and quantities. |
| `float`, `double` | `precision` (0 to 255), `scale` (0 to 253), `unsigned`, `default`. Approximate values only. |
| `boolean` | `default` (`true` or `false`). |
| `varchar` | `length` (at most 1024, default 255), `default`. |
| `char`, `varbinary` | `length` (at most 255, default 255), `default`. |
| `text`, `mediumtext`, `longtext` | None; no `default`. |
| `blob`, `mediumblob`, `longblob` | None. |
| `json` | None. |
| `date` | None. |
| `timestamp`, `datetime` | `default` (`CURRENT_TIMESTAMP`, `NULL` or `0`; without it the column has no default), `on_update` (`true` adds `ON UPDATE CURRENT_TIMESTAMP`). |

### constraint

`<constraint xsi:type="primary|unique|foreign">`. Attributes of all three:

| Attribute | Required | Description |
|-----------|----------|-------------|
| `xsi:type` | yes | `primary`, `unique` or `foreign`. |
| `referenceId` | yes | Id of the constraint in the declaration, at most 64 characters, unique per table. Other modules use it to reference the constraint. By convention it's the generated database name: `PRIMARY` for the primary key, otherwise the uppercase table and column names. |
| `disabled` | no | `true` drops a constraint declared by another module. |

`primary` and `unique` contain one `<column name="..."/>` per column of the key.

A `foreign` constraint has no children and these attributes. The XSD doesn't enforce the first four, but the
installer can't build the key without them:

| Attribute | Required | Description |
|-----------|----------|-------------|
| `table` | yes | The table that holds the key, the current table. |
| `column` | yes | Column in `table`. |
| `referenceTable` | yes | Referenced table. |
| `referenceColumn` | yes | Referenced column, with the same type and sign as `column`. |
| `onDelete` | no | `CASCADE` (default), `SET NULL` or `NO ACTION`. There is no `onUpdate`. |

### index

| Attribute | Required | Description |
|-----------|----------|-------------|
| `referenceId` | yes | Id of the index in the declaration, at most 64 characters, unique per table. |
| `indexType` | no | `btree` (default), `fulltext` or `hash`. |
| `disabled` | no | `true` drops an index declared by another module. |

Contains one `<column name="..."/>` per indexed column. The database names of indexes and constraints are
generated from the table and column names; long names are shortened to a hash.

## db_schema_whitelist.json

The whitelist lists every table, column, index and constraint a module has declared. `setup:upgrade` only
drops elements that a whitelist lists. Generate it after each change to `db_schema.xml`, while new elements are
still declared, and commit it with the module. An element that was never whitelisted is never dropped.
The module must be enabled (`bin/magento module:enable Vendor_Module`): for a module that isn't, the command
writes nothing and reports no error.

```bash
bin/magento setup:db-declaration:generate-whitelist --module-name=Vendor_Module
```

- Always pass `--module-name`. The default, `all`, rewrites the whitelist of every enabled module with a
  `db_schema.xml`, including the ones in `vendor/`.
- The command adds entries to an existing file and never removes them, so old names stay listed after a
  rename. That's what allows `setup:upgrade` to drop the old element.
- It refuses to run on an installation that uses a table prefix.

For the example table the generated file looks like this. Index and constraint keys are the generated
database names, not the `referenceId`:

```json
{
    "vendor_module_item": {
        "column": {
            "item_id": true,
            "store_id": true,
            "sku": true,
            "title": true,
            "description": true,
            "price": true,
            "is_active": true,
            "created_at": true,
            "updated_at": true
        },
        "index": {
            "VENDOR_MODULE_ITEM_IS_ACTIVE": true,
            "VENDOR_MODULE_ITEM_TITLE_DESCRIPTION": true
        },
        "constraint": {
            "PRIMARY": true,
            "VENDOR_MODULE_ITEM_SKU_STORE_ID": true,
            "VENDOR_MODULE_ITEM_STORE_ID_STORE_STORE_ID": true
        }
    }
}
```

## Add a column to a core table

Declare the core table again in your module with only the elements you add. This module adds a column and an index to
`sales_order`. `etc/db_schema.xml`:

```xml
<?xml version="1.0"?>
<schema xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Setup/Declaration/Schema/etc/schema.xsd">
    <table name="sales_order" resource="sales" comment="Sales Flat Order">
        <column xsi:type="varchar" name="vendor_delivery_note" length="255" nullable="true" comment="Delivery Note"/>
        <index referenceId="SALES_ORDER_VENDOR_DELIVERY_NOTE" indexType="btree">
            <column name="vendor_delivery_note"/>
        </index>
    </table>
</schema>
```

- Add `Magento_Sales` to the `<sequence>` in your `etc/module.xml`, so your declaration is merged after the core one.
- Run `bin/magento setup:db-declaration:generate-whitelist --module-name=Vendor_Module`. Your module's whitelist then
  lists the column and the index under `sales_order`, so `setup:upgrade` can drop them when you remove them from your
  file.
- Prefix the column with your vendor name, so it can't collide with a column that a later release adds.

## Apply changes with setup:upgrade

> **Warning**
> `--dry-run`, `--safe-mode` and `--data-restore` need a value. Without one (`--dry-run` alone) the option is ignored
> and the upgrade runs for real.

| Command | Effect |
|---------|--------|
| `bin/magento setup:upgrade --dry-run=1` | Changes nothing. Writes the DDL it would run to `var/log/dry-run-installation.log` (no file if there's nothing to change) and skips schema and data patches. The data copies of `onCreate` aren't logged. |
| `bin/magento setup:upgrade --safe-mode=1` | Before a table or column is dropped, dumps its data to CSV files in `var/declarative_dumps_csv/`, for a column `<table>_column_<column>.csv` with the primary key and the value. |
| `bin/magento setup:upgrade --data-restore=1` | When a dropped table or column is created again, restores its data from those dumps. |
| `bin/magento setup:db:status` | Reports whether the database is up to date with the code: `All modules are up to date.`, or `Run 'setup:upgrade' to update your DB schema and data.` |

To check the result in the database, compare `SHOW CREATE TABLE vendor_module_item;` with your declaration.

Data that a schema can't express, such as default rows or data migrations, goes into data patches.
`bin/magento setup:db-declaration:generate-patch Vendor_Module AddDefaultItems` creates the skeleton of a data
patch in `Setup/Patch/Data/AddDefaultItems.php`. Schema changes that `db_schema.xml` can't express, such as triggers,
go into schema patches in `Setup/Patch/Schema/`. A `Setup\Recurring` (schema) or `Setup\RecurringData` (data) class
in your module runs on every `setup:upgrade`, not only once.

## Rename a table or column

To rename a column, replace its declaration with one under the new name and copy the data with `onCreate`,
which runs `UPDATE <table> SET product_sku = sku` after the column is added:

```xml
<column xsi:type="varchar" name="product_sku" length="64" nullable="false"
        onCreate="migrateDataFrom(sku)" comment="SKU"/>
```

Rename the column in every constraint and index that lists it, here the unique key. Otherwise
`setup:upgrade` and `setup:db-declaration:generate-whitelist` fail with
`Table vendor_module_item do not have column with name sku`.

To rename a table, declare it completely under the new name, remove the old declaration and copy the rows:

```xml
<table name="vendor_module_entry" resource="default" engine="innodb" comment="Vendor Module Entries"
       onCreate="migrateDataFromAnotherTable(vendor_module_item)">
    <!-- the same columns, constraints and indexes as vendor_module_item -->
</table>
```

> **Warning**
> In Mage-OS 4.0.0 and 4.1.0, the rows are copied with `INSERT INTO vendor_module_entry SELECT * FROM
> vendor_module_item`: columns are matched by position, not by name
> ([mageos-magento2#442](https://github.com/mage-os/mageos-magento2/issues/442)). Declare the columns in the order that
> `SHOW CREATE TABLE vendor_module_item` lists them (columns added by a later `setup:upgrade` come last). Otherwise the
> values end up in the wrong columns without an error, and the old table is dropped.

In both cases, regenerate the whitelist so that it lists the old and the new name, check the SQL with
`bin/magento setup:upgrade --dry-run=1`, back up the database and then run `bin/magento setup:upgrade`.

## Remove an element of another module

Declare the same table in your module and set `disabled="true"` on the element. The attribute survives the
merge, so the module load order doesn't matter:

```xml
<table name="vendor_other_item">
    <column name="legacy_flag" disabled="true"/>
</table>
```

The element is dropped only if it's whitelisted, which is the case when the owning module created it with
declarative schema. `<table name="vendor_other_item" disabled="true"/>` drops the whole table.

## Related pages

- [Database access and ORM](/docs/{{version}}/database-access-and-orm)
- [Module development](/docs/{{version}}/module-development)
- [extension_attributes.xml](/docs/{{version}}/extension_attributes_xml)
- [CLI commands](/docs/{{version}}/cli-commands)
