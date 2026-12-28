---
description: Move products, prices, customers and stock in and out of Mage-OS with the import/export framework, the APIs or a database dump, with the CSV formats.
keywords: Mage-OS, import, export, Data Transfer, CSV, product import, customer import, advanced pricing, stock sources, importexport_importdata, exportProcessor, additional_attributes, __EMPTY__VALUE__, async bulk API, n98-magerun2 db:dump
---

# Import and export data

[TOC]

Mage-OS moves catalog and customer data in and out with the import/export framework of `Magento_ImportExport` and
the `*ImportExport` modules: CSV files that an Admin user uploads in **System > Data Transfer**, or that your own code
processes. This page helps you choose between the framework, the APIs and a database dump, explains how import and
export work in the code, documents the CSV formats with samples exported from a test store, and lists what to watch
for so that an import doesn't damage data. It then builds `Vendor_Module` with two commands that import and export
from the command line.

To add your own entity to the framework, see [import.xml](/docs/{{version}}/import_xml) and
[export.xml](/docs/{{version}}/export_xml).

Every sample on this page was run on Mage-OS 4.0.0 in developer mode with 1,200 products, RabbitMQ and Varnish. Mage-OS
4.1.0 changes two details of the code involved: the product import treats a blank `new_from_date` or `new_to_date` as
empty, and file paths with tab or line break characters are rejected. The storefront theme plays no part; storefront
checks used Luma and GraphQL. Mage-OS 4.2.0 doesn't change the import and export code.

## Choose a method

| Method | Use it for | Keep in mind |
|--------|------------|--------------|
| **System > Data Transfer > Import** and **Export** | One-off imports and exports of products, advanced pricing, customers, addresses and stock sources | The upload is limited by PHP's `upload_max_filesize` and `post_max_size`. Exports run in the `exportProcessor` queue consumer. |
| The import/export framework from code | Recurring files, such as a nightly product file from an ERP | Same CSV format, adapters and validation as the Admin. Mage-OS has no command for it; write one as in [Run an import from code](#content-run-an-import-from-code). |
| REST API, one by one or as asynchronous bulk requests | Incremental sync of changes from another system | One service call per entity. See [Sync changes through the REST API](#content-sync-changes-through-the-rest-api). |
| Service contracts in PHP | Small amounts of data in your own module, such as a data patch | Each call saves one entity with all plugins and observers. See [Service contracts](/docs/{{version}}/service-contracts). |
| Database dump | Copying a whole store, for example production to a developer machine | Copies everything, including configuration secrets. Not a way to merge data into another store. See [Copy a whole store with a database dump](#content-copy-a-whole-store-with-a-database-dump). |

Two kinds of data have their own tools: tax rates are imported and exported as CSV in **System > Data Transfer >
Import/Export Tax Rates** (`Magento_TaxImportExport`), and Page Builder templates move between stores with the
[Page Builder Template Import/Export module](/docs/{{version}}/mage-os-module-page-builder-widget-and-template-import-export).

Mage-OS 4.2 has no `bin/magento` command that imports or exports products or customers. On the test store, the import
and export commands in `bin/magento list` were for other data: `app:config:import` (configuration files),
`mage-os:pagebuilder_template:import` and `export`, `seo:import-legacy` and `inventory-geonames:import`. n98-magerun2
adds `db:dump`, `db:import` and `media:dump`, which copy the database and the media directory without the framework.

## How import works

An import is two steps, in the Admin and in code: validation writes the valid rows of the file to the database, and
the import reads them from there and saves them.

1. **Check Data.** The controller `Magento\ImportExport\Controller\Adminhtml\Import\Validate` saves the upload as
   `var/importexport/<entity>.csv` (only `.csv` and `.zip` with one CSV file are accepted, and a UTF-8 byte order mark
   is removed), copies it to `var/import_history/` and calls `Magento\ImportExport\Model\Import::validateSource()`. The
   entity adapter checks the header (column names must match `^[a-z][a-z0-9_]*$`, and required columns such as `sku`
   must exist), validates every row, and saves the valid rows in bunches to the table `importexport_importdata`. The
   IDs of those bunches go back to the form.
2. **Import.** The controller `Start` sends the bunch IDs back, and `Import::importSource()` lets the adapter read
   those bunches and write the data. Then `Import::invalidateIndex()` marks the related indexers invalid.

### Entities and adapters

`etc/import.xml` maps each entity code to its adapter and behavior model; `Magento\ImportExport\Model\Import\Config`
merges the files. Mage-OS 4.2 ships these entities:

| Entity code | Admin label | Adapter | Behaviors |
|-------------|-------------|---------|-----------|
| `catalog_product` | Products | `Magento\CatalogImportExport\Model\Import\Product` | Basic |
| `advanced_pricing` | Advanced Pricing | `Magento\AdvancedPricingImportExport\Model\Import\AdvancedPricing` | Basic |
| `customer` | Customers Main File | `Magento\CustomerImportExport\Model\Import\Customer` | Custom |
| `customer_address` | Customer Addresses | `Magento\CustomerImportExport\Model\Import\Address` | Custom |
| `customer_composite` | Customers and Addresses (single file) | `Magento\CustomerImportExport\Model\Import\CustomerComposite` | Basic |
| `stock_sources` | Stock Sources | `Magento\InventoryImportExport\Model\Import\Sources` | Basic |

The product adapter hands each product type to a type importer from `import.xml`: `simple` and `virtual` from
`Magento_CatalogImportExport`, `configurable`, `bundle`, `grouped` and `downloadable` from the modules
`Magento_ConfigurableImportExport`, `Magento_BundleImportExport`, `Magento_GroupedImportExport` and
`Magento_DownloadableImportExport`.

Adapters extend one of two base classes. Products, advanced pricing and stock sources extend
`Magento\ImportExport\Model\Import\Entity\AbstractEntity`, which puts up to `general/file/bunch_size` rows (100) in a
bunch. The customer adapters extend `Magento\ImportExport\Model\Import\AbstractEntity`, which uses
`import/format_v2/bunch_size` (also 100). Both also keep a bunch below the database's `max_allowed_packet`.

### Behaviors

The behavior model of an entity decides which **Import Behavior** options the form offers, and the `behavior` value
the adapter gets:

| Behavior model | Option | `behavior` value |
|----------------|--------|------------------|
| `Magento\ImportExport\Model\Source\Import\Behavior\Basic` | Add/Update | `append` |
| | Replace | `replace` |
| | Delete | `delete` |
| `Magento\ImportExport\Model\Source\Import\Behavior\Custom` | Add/Update Complex Data | `add_update` |
| | Delete Entities | `delete` |
| | Custom Action | `custom` |

What they did on the test store:

- **Add/Update** creates the products that don't exist and updates only the columns in the file for those that do.
  Empty cells leave the value unchanged.
- **Replace** deletes every product in the file and creates it again with a new entity ID. Everything the file
  doesn't contain is gone; see [Import cleanly](#content-import-cleanly).
- **Delete** for products needs only the `sku` column and deletes the products with their URL rewrites. An unknown SKU
  is an error: "Product with specified SKU not found".
- **Delete** for advanced pricing deletes all tier prices of each SKU in the file, not only the rows listed.
- **Custom Action** for customers and addresses reads the column `_action` of each row: `delete` deletes the entity,
  any other value adds or updates it.

### Validation strategy and allowed errors

Two settings decide when validation fails. Both go to
`Magento\ImportExport\Model\Import\ErrorProcessing\ProcessingErrorAggregator`:

- `validation_strategy`: `validation-stop-on-errors` (**Stop on Error**) or `validation-skip-errors` (**Skip error
  entries**).
- `allowed_error_count` (**Allowed Errors Count**, 10 in the Admin form): with Stop on Error, validation fails when the
  file has more errors than this. With Skip error entries the count doesn't matter.

A file that passes is imported without its invalid rows, because only valid rows go into the bunches. On the test
store, a product file with three rows and two errors (a URL key conflict and an unknown option of `vendor_color`)
showed "Checked rows: 3, checked entities: 3, invalid rows: 2, total errors: 2" and "File is valid! To start import
process press "Import" button". The import then reported "Created: 0, Updated: 1, Deleted: 0".

Errors can also happen during the import, for example when an image file is missing. They count against the same
limit: once it is exceeded, the product adapter skips all remaining rows. Rows saved before stay saved, because the
import isn't one transaction. On the test store, an export of 1,200 products whose 49th product named a missing image
file, imported again with no allowed errors, updated products 1 to 49 and skipped the other 1,151.

The Admin writes the file with an extra `errors` column to `var/import_history/<timestamp>_<file>_error_report.csv`
and links it as **Download full report**:

```text
sku,attribute_set_code,product_type,product_websites,name,price,qty,is_in_stock,additional_attributes,errors
IE-SCARF,Default,simple,base,"Wool Scarf",27.00,20,1,vendor_color=Red,
IE-BEANIE,Default,simple,base,"Simple Product 1",15.00,20,1,,"Url key: 'simple-product-1.html' was already generated for an item with the SKU: 'product_dynamic_1'. You need to specify the unique URL key manually"
IE-GLOVES,Default,simple,base,"Wool Gloves",19.00,20,1,vendor_color=Green,"Value for 'vendor_color' attribute contains incorrect value, see acceptable values on settings specified for Admin"
```

### Bunches in importexport_importdata

| Column | Content |
|--------|---------|
| `id` | Bunch ID, the value the form passes as `_import_ids` |
| `entity`, `behavior` | Entity code and behavior of the import |
| `data` | JSON object of up to 100 rows, keyed by row number |
| `is_processed` | `0` after validation, `1` after the import |
| `updated_at` | Time of the last change |

`Magento\ImportExport\Model\ResourceModel\Import\Data::cleanProcessedBunches()` deletes the bunches that are
processed or older than one day. It runs at the start of every validation and in the cron job `import_data_cleanup`
(`Magento\ImportExport\Cron\ImportDataTableCleanup`, daily at 0:00). Until then the table holds the raw rows of the
last imports, including the plain-text `password` column of a customer file. On the test store, a customer file that
was validated but not imported stayed in the table with its password.

### Separators, enclosure and empty values

| Form field | Parameter | Default | Effect |
|------------|-----------|---------|--------|
| Field separator | `_import_field_separator` | `,` | The CSV delimiter. The enclosure is always `"`. |
| Multiple value separator | `_import_multiple_value_separator` | `,` | Separates values in one cell, such as `categories`, `product_websites`, `additional_images` and the pairs of `additional_attributes`. |
| Empty attribute value constant | `_import_empty_attribute_value_constant` | `__EMPTY__VALUE__` | A cell with this value empties the attribute. An empty cell leaves it unchanged. |
| Fields enclosure | `fields_enclosure` | off | `additional_attributes` values are wrapped in double quotes, as `code="value"`, so that they can contain the separator. The export has the same option. |

Values of a multi-select attribute inside `additional_attributes` are separated by `|`
(`Magento\CatalogImportExport\Model\Import\Product::PSEUDO_MULTI_LINE_SEPARATOR`).

### Images

The product adapter copies images to `pub/media/catalog/product/<x>/<y>/` with
`Magento\CatalogImportExport\Model\Import\Uploader`, which accepts `jpg`, `jpeg`, `gif`, `png`, `webp` and `avif`. A
value in an image column is one of:

- A file name relative to the images directory, such as `socks-front.jpg`. In the Admin, **Images File Directory** is
  relative to `var/import/images` (`general/file/import_images_base_dir`). `Import::importSource()` resolves it inside
  that directory and stops with "Images file directory is outside required directory" for a path such as
  `../../../app/etc`. Without a directory, the Admin reads `var/import/images` itself.
- An `http://` or `https://` URL. The uploader downloads it only from hosts in the `downloadable_domains` list of
  `app/etc/env.php`, which `bin/magento downloadable:domains:add <host>` extends. The download is saved in the images
  directory with a random suffix, such as `socks-back_jz8GrdErv3ruCazW.jpg`, and stays there.
- A path in `pub/media/catalog/product`, such as `/s/o/socks-front.jpg`, which is what the export writes. The file must
  exist there.

A file that can't be read, a host that isn't in the list and a missing path all give the same error during the
import, not during validation: "Imported resource (image: socks-front.jpg) at row 0 could not be downloaded from
external resource due to timeout or access permissions".

Code that calls `Import::importSource()` without the parameter `images_base_directory`, as the Admin sets it, uses
`import_images_file_dir` as given, and `pub/media/import` when that is empty (`Product::getImportDir()`).

### Files and import history

| Path | Content |
|------|---------|
| `var/importexport/<entity>.csv` | The last uploaded file of each entity |
| `var/import_history/<timestamp>_<file>` | A copy of each uploaded file |
| `var/import_history/<timestamp>_<file>_error_report.csv` | The file with an `errors` column, if validation found errors |
| `var/import/images/` | Images directory of Admin imports |
| `var/export/` | Export files |

The table `import_history` stores who imported which file, the duration and the summary, such as "Created: 0,
Updated: 1, Deleted: 0". **System > Data Transfer > Import History** lists it with download links. An import from
code doesn't upload a file, so it gets no copy, and `importSource()` updates the newest history entry of user ID 0
(creating one the first time) instead of adding one.

### Indexers and cache

- `Import::invalidateIndex()` marks the indexers in the `relatedIndexer` elements of `import.xml` invalid, unless they
  are in "Update by Schedule" mode: `catalog_product_flat` for products, `customer_grid` for the customer entities.
  The Admin calls it after the import; your code has to call it too.
- The plugin `Magento\CatalogImportExport\Model\Indexer\Product\Eav\Plugin\Import` marks Product EAV
  (`catalog_product_attribute`) invalid after every `importSource()` of any entity, unless it is in "Update by
  Schedule" mode.
- The product adapter reindexes the imported products in `catalog_product_category` and `catalog_product_price`, and
  changed stock in `cataloginventory_stock`, when these indexers are in "Update on Save" mode. Indexers that depend on
  them follow, such as `catalogsearch_fulltext`. On the test store, a new product was found by the storefront search
  right after the import, and a price change removed the product page from Varnish.
- The customer adapters mark `customer_grid` invalid in either mode, so imported customers appear in the Admin grid
  only after a reindex.
- In "Update by Schedule" mode, the database triggers record the changed rows and the cron job
  `indexer_update_all_views` processes them.

The cron job `indexer_reindex_all_invalid` rebuilds invalid indexes; on the command line, run
`bin/magento indexer:reindex`. [Indexers](/docs/{{version}}/indexers) explains the modes.

## How export works

**System > Data Transfer > Export** lists the entities of `export.xml`: Advanced Pricing, Customers Main File,
Customer Addresses, Products and Stock Sources. There is no export of the composite customer file. The only file
format in Mage-OS 4.2 is CSV.

Below the form, the **Entity Attributes** grid sets what goes into the file:

- **Exclude** leaves an attribute's column out (`skip_attr[]`, the attribute IDs).
- **Filter** limits the rows (`export_filter[<attribute code>]`). Select attributes filter by one option, multi-select
  attributes by all chosen options, text attributes with `LIKE '%<value>%'`, so `IE-` matches every SKU that contains
  it, and price, number and date attributes by a from/to range.

When you select **Continue**, nothing is exported yet:

1. `Magento\ImportExport\Controller\Adminhtml\Export\Export` creates the export job with
   `Magento\ImportExport\Model\Export\Entity\ExportInfoFactory::create()`. It names the file
   `<entity>_<YYYYMMDD_HHMMSS>.csv` in UTC, such as `catalog_product_20261209_222704.csv`.
2. It publishes the job to the topic `import_export.export` and shows "Message is added to queue, wait to get your file
   soon. Make sure your cron job is running to export the file".
3. The consumer `exportProcessor` reads the queue `export` and calls
   `Magento\ImportExport\Model\Export\Consumer::process()`. It writes `var/export/<file>.tmp` and renames it when the
   export is complete, then adds the Admin notification "Your export file is ready".
4. The grid on the export page lists the files in `var/export/` with **Download** and **Delete**. It shows the time in
   the file name in the Admin's time zone, so `catalog_product_20261209_222704.csv` appeared as
   `catalog_product_20261209_232704.csv` on a store in Europe/Berlin.

If no consumer runs, the job waits in the queue and no file appears. On the test store, which had no cron, the
`export` queue held the message until this command processed it:

```bash
bin/magento queue:consumers:start exportProcessor --max-messages=1
```

In production, cron starts the consumers through the `consumers_runner` job; see
[Message queues](/docs/{{version}}/message-queues). If the filter matches nothing, no file is written, the Admin gets
the notification "Error during export process occurred", and `var/log/system.log` shows "Something went wrong while
export process. There is no data for the export."

The product export writes one row per product with the values of the default scope, and one more row for each store
view where a value differs, with `store_view_code` set. On the test store a product file had 89 columns:

```text
sku, store_view_code, attribute_set_code, product_type, categories, product_websites, name, description,
short_description, weight, product_online, tax_class_name, visibility, price, special_price,
special_price_from_date, special_price_to_date, url_key, meta_title, meta_keywords, meta_description,
base_image, base_image_label, small_image, small_image_label, thumbnail_image, thumbnail_image_label,
swatch_image, swatch_image_label, created_at, updated_at, new_from_date, new_to_date,
display_product_options_in, map_price, msrp_price, map_enabled, gift_message_available, custom_design,
custom_design_from, custom_design_to, custom_layout_update, page_layout, product_options_container,
msrp_display_actual_price_type, country_of_manufacture, additional_attributes, qty, out_of_stock_qty,
use_config_min_qty, is_qty_decimal, allow_backorders, use_config_backorders, min_cart_qty,
use_config_min_sale_qty, max_cart_qty, use_config_max_sale_qty, is_in_stock, notify_on_stock_below,
use_config_notify_stock_qty, manage_stock, use_config_manage_stock, use_config_qty_increments,
qty_increments, use_config_enable_qty_inc, enable_qty_increments, is_decimal_divided, website_id,
related_skus, related_position, crosssell_skus, crosssell_position, upsell_skus, upsell_position,
additional_images, additional_image_labels, hide_from_product_page, custom_options, bundle_price_type,
bundle_sku_type, bundle_price_view, bundle_weight_type, bundle_values, bundle_shipment_type,
associated_skus, downloadable_links, downloadable_samples, configurable_variations,
configurable_variation_labels
```

Attributes without a column of their own, including your custom attributes, go into `additional_attributes`.

The customer export contains `password_hash` and `rp_token`. Treat the file like the database.

## Data formats

The samples below were imported with Add/Update on the test store, and the product and advanced pricing samples were
exported again and compared. The **Download Sample File** link next to **Entity Type** in the import form gives a
sample file for each entity.

### Product columns

The importer needs only `sku`. A new product also needs `attribute_set_code`, `product_type` and, to be visible,
`product_websites`, `name` and `price`. Values are the labels and codes you see in the Admin, not database IDs.

| Column | Value |
|--------|-------|
| `sku` | The key. Rows with the same SKU belong to the same product. |
| `store_view_code` | Empty for the default values, a store view code for a store view row. |
| `attribute_set_code`, `product_type` | Attribute set name, such as `Default`, and type code: `simple`, `virtual`, `configurable`, `bundle`, `grouped` or `downloadable`. |
| `product_websites` | Website codes, such as `base`, separated by the multiple value separator. |
| `categories` | Category paths from the root category name, such as `Default Category/Socks`, separated by the multiple value separator. Missing categories are created. |
| `product_online` | `1` enables the product, any other value disables it. |
| `visibility` | `Not Visible Individually`, `Catalog`, `Search` or `Catalog, Search`. |
| `tax_class_name` | Tax class name, such as `Taxable Goods`. |
| `url_key` | Generated from `name` when missing. |
| `additional_attributes` | All other attributes as `code=value` pairs, separated by the multiple value separator. |
| `qty`, `is_in_stock`, `out_of_stock_qty`, `allow_backorders`, `min_cart_qty`, `max_cart_qty`, `manage_stock` and their `use_config_*` columns | Stock settings, see [Stock and sources](#content-stock-and-sources). |
| `related_skus`, `crosssell_skus`, `upsell_skus` and their `*_position` columns | Linked products by SKU. A custom link type needs its own columns; see [Add a custom product link type](/docs/{{version}}/add-a-custom-product-link-type#content-step-6-import-and-export-accessories). |

### A simple product with a store view row

`simple.csv` creates a product with a German store view name, two images, a select and a multi-select value:

```text
sku,store_view_code,attribute_set_code,product_type,categories,product_websites,name,price,url_key,visibility,product_online,tax_class_name,qty,is_in_stock,base_image,small_image,thumbnail_image,additional_images,additional_attributes
IE-SOCKS,,Default,simple,Default Category/Socks,base,Wool Socks,12.50,wool-socks,"Catalog, Search",1,Taxable Goods,100,1,socks-front.jpg,socks-front.jpg,socks-front.jpg,socks-back.jpg,"vendor_material=Cotton|Wool,vendor_color=Red"
IE-SOCKS,de,Default,simple,,,Wollsocken,,wollsocken,,,,,,,,,,
```

- The second row sets values for the store view `de` only. It repeats `attribute_set_code` and `product_type`, because
  the product is new: without them, the row failed with "Product Type is invalid or not supported". A store view row
  for an existing product needs only `sku`, `store_view_code` and the values.
- `vendor_color` is a select attribute and takes the option label. `vendor_material` is a multi-select attribute; its
  values are separated by `|`. An unknown label fails validation with "Value for 'vendor_color' attribute contains
  incorrect value, see acceptable values on settings specified for Admin".
- The images were in `var/import/images/batch1/`, imported with the images directory `batch1`.

The import created the category "Socks", the URL rewrites `wool-socks.html` and `wollsocken.html`, and the gallery
images `/s/o/socks-front.jpg` and `/s/o/socks-back.jpg`. The export of the product had these values, shortened:

```text
sku => IE-SOCKS
categories => Default Category/Socks
additional_attributes => mageos_shopping_feed_skip_submit=No,vendor_color=Red,vendor_material=Cotton|Wool
base_image => /s/o/socks-front.jpg
additional_images => /s/o/socks-front.jpg,/s/o/socks-back.jpg
qty => 100.0000

sku => IE-SOCKS
store_view_code => de
name => Wollsocken
url_key => wollsocken
```

`additional_attributes` also lists attributes with a default value, such as `mageos_shopping_feed_skip_submit` from
[Shopping Feed](/docs/{{version}}/mage-os-module-shopping-feed), and `additional_images` repeats the base image. With
**Fields Enclosure**, the export wrote `vendor_color="Red",vendor_material="Cotton"|"Wool"`; import such a file with
**Fields enclosure** on.

### Image columns

| Column | Content |
|--------|---------|
| `base_image`, `small_image`, `thumbnail_image`, `swatch_image` | The image for each role |
| `base_image_label` and the other `*_label` columns | Alt text of the role images |
| `additional_images` | More gallery images, separated by the multiple value separator |
| `additional_image_labels` | Their labels, in the same order |
| `hide_from_product_page` | Images to hide from the gallery on the product page |

An image used in a role column is added to the gallery too. [Images](#content-images) explains where the files come
from.

### Stock and sources

The stock columns write the legacy stock item (`cataloginventory_stock_item`) and, through the plugin
`Magento\InventoryImportExport\Plugin\Import\SourceItemImporter`, the source item of the default source. In a store
with more sources, the plugin updates the default source only when the row has a `qty` or the product is already
assigned to it. Quantities of other sources go into a [stock sources file](#content-stock-sources).

A new downloadable or virtual product without `qty` was exported with `is_in_stock` 0. Set `qty` and `is_in_stock`
for every new product that should be salable.

### Configurable products

The simple products come first in the file. The configurable product lists them in `configurable_variations`, each
with its SKU and the values of the configurable attributes, separated by `|`:

```text
sku,attribute_set_code,product_type,product_websites,name,price,visibility,qty,is_in_stock,additional_attributes,configurable_variations,configurable_variation_labels
IE-TEE-RED,Default,simple,base,T-Shirt Red,19.00,Not Visible Individually,10,1,vendor_color=Red,,
IE-TEE-BLUE,Default,simple,base,T-Shirt Blue,19.00,Not Visible Individually,5,1,vendor_color=Blue,,
IE-TEE,Default,configurable,base,T-Shirt,19.00,"Catalog, Search",,1,,"sku=IE-TEE-RED,vendor_color=Red|sku=IE-TEE-BLUE,vendor_color=Blue",vendor_color=Color
```

The configurable attribute must be a select attribute with the global scope, in the attribute set of the products.
`configurable_variation_labels` sets the option label of the attribute for this product.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, the export writes the attribute's default label to `configurable_variation_labels`
> (`vendor_color=Vendor Color`), not the label of the product (`Color`)
> ([mageos-magento2#515](https://github.com/mage-os/mageos-magento2/issues/515)). Correct the labels in the file before
> you import it into another store. The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/620) is
> unreleased.

### Grouped products

`associated_skus` lists the simple products with their default quantity:

```text
sku,attribute_set_code,product_type,product_websites,name,visibility,associated_skus
IE-SOCKS-SET,Default,grouped,base,Socks Set,"Catalog, Search","IE-SOCKS=2,IE-TEE-RED=1"
```

The export wrote the quantities as `IE-SOCKS=2.000000,IE-TEE-RED=1.000000`.

### Bundle products

The `bundle_*` columns hold the bundle settings, and `bundle_values` one entry per selection, separated by `|`.
Selections with the same `name` form one option:

```text
sku,attribute_set_code,product_type,product_websites,name,visibility,price,bundle_price_type,bundle_sku_type,bundle_price_view,bundle_weight_type,bundle_shipment_type,bundle_values
IE-OUTFIT,Default,bundle,base,Outfit,"Catalog, Search",,dynamic,dynamic,Price range,dynamic,together,"name=Shirt,type=radio,required=1,sku=IE-TEE-RED,price=0.0000,default=1,default_qty=1.0000,price_type=fixed,can_change_qty=0|name=Shirt,type=radio,required=1,sku=IE-TEE-BLUE,price=0.0000,default=0,default_qty=1.0000,price_type=fixed,can_change_qty=0|name=Socks,type=checkbox,required=0,sku=IE-SOCKS,price=0.0000,default=0,default_qty=2.0000,price_type=fixed,can_change_qty=1"
```

`bundle_price_type`, `bundle_sku_type` and `bundle_weight_type` are `dynamic` or `fixed`, `bundle_price_view` is
`Price range` or `As low as`, and `bundle_shipment_type` is `together` or `separately`. The export wrote the same
`bundle_values`.

### Downloadable products

`downloadable_links` and `downloadable_samples` hold one entry per link or sample, separated by `|`:

```text
sku,attribute_set_code,product_type,product_websites,name,visibility,price,downloadable_links,downloadable_samples
IE-GUIDE,Default,downloadable,base,Care Guide,"Catalog, Search",5.00,"group_title=Downloads,title=Care Guide PDF,price=0,number_of_downloads=0,is_shareable=0,link_type=url,link_url=https://downloads.example.com/care-guide.pdf,sortorder=1","group_title=Samples,title=First Page,sample_type=url,sample_url=https://downloads.example.com/care-guide-sample.pdf,sortorder=1"
```

With `link_type=url` and `sample_type=url`, the host must be in `downloadable_domains`. Before
`bin/magento downloadable:domains:add downloads.example.com`, validation failed with "Sample URL's domain is not in
list of downloadable_domains in env.php." The importer doesn't fetch the URLs. Files for links of the type `file` are
read from the images directory and copied to `pub/media/downloadable/files/`.

The export writes another form, which imports again: `link_id=1,id=1,title=Care Guide PDF,sort_order=1,...` without
`group_title`, and the group titles in `additional_attributes` as `links_title=Downloads,samples_title=Samples`.

### Clear a value

An empty cell keeps the current value. To empty an attribute, write the empty attribute value constant:

```text
sku,store_view_code,product_type,name,short_description,additional_attributes
IE-SOCKS,,simple,Wool Socks,,vendor_color=__EMPTY__VALUE__
IE-SOCKS,de,simple,__EMPTY__VALUE__,__EMPTY__VALUE__,
```

The first row set `vendor_color` to `NULL` and left `short_description` as it was. The second row didn't restore "Use
Default Value" for the store view: it saved `NULL` as the store view value, and GraphQL with the header `Store: de`
returned `"name": null`. The importer can't remove a store view value; use the Admin for that.

The file has a `product_type` column because of a bug:

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, a product file with a value in `additional_attributes` but no `product_type` column fails
> validation with `Undefined array key "product_type"` in the Admin and "Warning: Undefined array key "product_type""
> from code ([mageos-magento2#514](https://github.com/mage-os/mageos-magento2/issues/514)). Add a `product_type` column
> to every file that uses `additional_attributes`; an empty value is enough.

### Advanced pricing

The entity `advanced_pricing` imports tier prices:

```text
sku,tier_price_website,tier_price_customer_group,tier_price_qty,tier_price,tier_price_value_type
IE-SOCKS,All Websites [USD],ALL GROUPS,5,11.00,Fixed
IE-SOCKS,base,Wholesale,10,20,Discount
```

- `tier_price_website` is `All Websites [<base currency>]` or a website code; `tier_price_customer_group` is
  `ALL GROUPS` or a group name.
- `tier_price_value_type` is `Fixed` (a price) or `Discount` (a percentage of the price).
- With the default price scope (global), both rows were saved for all websites, and the export wrote
  `All Websites [USD]` for both.

### Customers

The entity `customer` (Customers Main File) imports customers; `email` and `_website` identify them:

```text
email,_website,_store,firstname,lastname,group_id,dob,gender,password
erika.muster@example.com,base,default,Erika,Muster,1,1990-04-01,Female,CHANGE_ME
```

- `gender` and other select attributes take the option label. The value `2` instead of `Female` was dropped without
  an error.
- `password` is hashed on import. The importer doesn't apply the password rules of the storefront: `CHANGE_ME` has
  only two of the three required character classes, and the customer could sign in with it. To keep existing
  passwords, use `password_hash` from an export instead.
- The export adds `website_id`, `store_id`, `created_in`, `password_hash`, `rp_token`, `created_at`, `updated_at` and
  more.

The entity `customer_address` (Customer Addresses) imports addresses; `_website` and `_email` find the customer, and
`_entity_id` the address. An empty `_entity_id` adds an address:

```text
_website,_email,_entity_id,firstname,lastname,street,city,postcode,country_id,region,telephone,_address_default_billing_,_address_default_shipping_
base,erika.muster@example.com,,Erika,Muster,Hauptstrasse 1,Wuerzburg,10115,DE,Bayern,0931123456,1,1
```

The entity `customer_composite` (Customers and Addresses (single file)) combines both: the customer columns, and the
address columns with the prefix `_address_`. A row with an empty `email` adds another address to the customer above
it:

```text
email,_website,_store,firstname,lastname,group_id,gender,password,_address_firstname,_address_lastname,_address_street,_address_city,_address_postcode,_address_country_id,_address_region,_address_telephone,_address_default_billing_,_address_default_shipping_
max.mustermann@example.com,base,default,Max,Mustermann,1,Male,CHANGE_ME,Max,Mustermann,Domstrasse 5,Wuerzburg,10115,DE,Bayern,0931654321,1,1
,,,,,,,,Max,Mustermann,Lagerweg 2,Kitzingen,97318,DE,Bayern,0931654322,0,0
```

There is no export of the composite file; export customers and addresses separately.

### Stock sources

The entity `stock_sources` from `Magento_InventoryImportExport` sets the quantity per source:

```text
source_code,sku,status,quantity
default,IE-SCARF,1,12
warehouse_wue,IE-SCARF,1,30
```

`status` is `1` for in stock and `0` for out of stock. The row of the default source also updated the legacy stock
item (`qty` 12). The export of the entity has the same four columns.

## Import cleanly

Each point below was checked on the test store.

- **Validation doesn't check everything.** Images are read only during the import, so a file can pass **Check Data**
  and still stop halfway. Try a new file on a staging copy of the store first.
- **The import isn't one transaction.** When it stops, the rows before the error are saved. Fix the file and run it
  again: re-running the same file updated the products again, without duplicate images or gallery entries.
- **URL keys must be unique.** A new product named "Simple Product 1" got the URL key of an existing product and
  failed with "Url key: 'simple-product-1.html' was already generated for an item with the SKU: 'product_dynamic_1'.
  You need to specify the unique URL key manually". Put a `url_key` in the file for new products.
- **Store view rows of new products** need `attribute_set_code` and `product_type`, see
  [A simple product with a store view row](#content-a-simple-product-with-a-store-view-row). `__EMPTY__VALUE__` in a
  store view row stores an empty value instead of restoring the default.
- **Replace deletes.** Replace gave `IE-SOCKS` a new entity ID. The product was removed from the grouped and the bundle
  product that contained it, and lost its tier prices, images, store view values and category. The old image files
  stayed in `pub/media/catalog/product`. Use Add/Update, and Delete for products that should go.
- **Delete in advanced pricing** removes all tier prices of each SKU in the file.
- **Images move separately.** An export names images by their path in `pub/media/catalog/product`; copy that
  directory to the target store first. A changed image with the same file name is added as a new gallery image
  (`socks-front_2.jpg`), and the old one stays in the gallery.
- **Use labels, not IDs.** Select and multi-select values are option labels. The product import rejects an unknown
  label; the customer import dropped `gender` `2` without an error.
- **Large files.** The Admin upload is limited by PHP's `upload_max_filesize` and `post_max_size`; the import page shows
  the limit, such as "Make sure your file isn't more than 25M." Upload a `.zip` with the CSV file, or import from code.
  Validation reads the file row by row and the import works through it bunch by bunch: the test store imported 1,200
  products from code in 11 seconds with `memory_limit` 256M.
- **Indexers and cache.** After an import, Product EAV is invalid, and after a customer import the customer grid. If
  cron doesn't run `indexer_reindex_all_invalid`, run `bin/magento indexer:reindex`. See
  [Indexers and cache](#content-indexers-and-cache).
- **Clean up.** The uploaded files stay in `var/import_history/` and the exports in `var/export/`; Mage-OS doesn't
  delete them. Writing the error report in the Admin also left a copy of it as `var/importexport_<id>`. These files
  can contain customer data and passwords, as can the table `importexport_importdata` until the cleanup job runs.

## Run an import from code

`Vendor_Module` adds two commands: `vendor:import` validates a CSV file in `var/import/` and imports it, the same way
the Admin does, and `vendor:export` queues an export like the Admin's **Continue** button. Put the module in
`app/code/Vendor/Module/`:

```text
app/code/Vendor/Module/
├── Console/
│   └── Command/
│       ├── ExportCommand.php
│       └── ImportCommand.php
├── etc/
│   ├── di.xml
│   └── module.xml
└── registration.php
```

`registration.php` is the usual one, see [Module development](/docs/{{version}}/module-development).
`etc/module.xml` loads the module after `Magento_ImportExport`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Vendor_Module">
        <sequence>
            <module name="Magento_ImportExport"/>
        </sequence>
    </module>
</config>
```

### The import command

`Console/Command/ImportCommand.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Console\Command;

use Magento\Framework\App\Area;
use Magento\Framework\App\Filesystem\DirectoryList;
use Magento\Framework\App\State;
use Magento\Framework\Filesystem;
use Magento\ImportExport\Model\Import;
use Magento\ImportExport\Model\Import\ErrorProcessing\ProcessingErrorAggregatorInterface;
use Magento\ImportExport\Model\Import\ImageDirectoryBaseProvider;
use Magento\ImportExport\Model\Import\Source\CsvFactory;
use Magento\ImportExport\Model\ImportFactory;
use Symfony\Component\Console\Command\Command;
use Symfony\Component\Console\Input\InputArgument;
use Symfony\Component\Console\Input\InputInterface;
use Symfony\Component\Console\Input\InputOption;
use Symfony\Component\Console\Output\OutputInterface;

class ImportCommand extends Command
{
    public function __construct(
        private readonly ImportFactory $importFactory,
        private readonly CsvFactory $csvFactory,
        private readonly Filesystem $filesystem,
        private readonly ImageDirectoryBaseProvider $imageDirectoryProvider,
        private readonly State $appState
    ) {
        parent::__construct();
    }

    protected function configure(): void
    {
        $this->setName('vendor:import')
            ->setDescription('Validates a CSV file in var/import/ and imports it')
            ->addArgument('file', InputArgument::REQUIRED, 'File name, relative to var/import/')
            ->addOption('entity', null, InputOption::VALUE_REQUIRED, 'Entity code', 'catalog_product')
            ->addOption(
                'behavior',
                null,
                InputOption::VALUE_REQUIRED,
                'append, replace or delete; add_update, delete or custom for customers and addresses',
                Import::BEHAVIOR_APPEND
            )
            ->addOption('allowed-errors', null, InputOption::VALUE_REQUIRED, 'Errors to accept', '0')
            ->addOption('images-dir', null, InputOption::VALUE_REQUIRED, 'Image directory in var/import/images/')
            ->addOption('validate-only', null, InputOption::VALUE_NONE, 'Validate without importing');
    }

    protected function execute(InputInterface $input, OutputInterface $output): int
    {
        return $this->appState->emulateAreaCode(
            Area::AREA_ADMINHTML,
            fn (): int => $this->import($input, $output)
        );
    }

    private function import(InputInterface $input, OutputInterface $output): int
    {
        $import = $this->importFactory->create();
        $import->setData([
            'entity' => $input->getOption('entity'),
            'behavior' => $input->getOption('behavior'),
            Import::FIELD_NAME_VALIDATION_STRATEGY =>
                ProcessingErrorAggregatorInterface::VALIDATION_STRATEGY_STOP_ON_ERROR,
            Import::FIELD_NAME_ALLOWED_ERROR_COUNT => (int)$input->getOption('allowed-errors'),
            Import::FIELD_FIELD_SEPARATOR => ',',
            Import::FIELD_FIELD_MULTIPLE_VALUE_SEPARATOR => Import::DEFAULT_GLOBAL_MULTI_VALUE_SEPARATOR,
            Import::FIELD_EMPTY_ATTRIBUTE_VALUE_CONSTANT => Import::DEFAULT_EMPTY_ATTRIBUTE_VALUE_CONSTANT,
            Import::FIELD_NAME_IMG_FILE_DIR => (string)$input->getOption('images-dir'),
            'images_base_directory' => $this->imageDirectoryProvider->getDirectory(),
        ]);

        $source = $this->csvFactory->create([
            'file' => 'import/' . $input->getArgument('file'),
            'directory' => $this->filesystem->getDirectoryWrite(DirectoryList::VAR_DIR),
        ]);

        $isValid = $import->validateSource($source);
        $errors = $import->getErrorAggregator();
        $this->writeErrors($errors, $output);
        $output->writeln(sprintf(
            'Checked rows: %d, invalid rows: %d, errors: %d',
            $import->getProcessedRowsCount(),
            $errors->getInvalidRowsCount(),
            $errors->getErrorsCount()
        ));

        if (!$isValid) {
            $output->writeln('<error>Validation failed, nothing was imported.</error>');

            return Command::FAILURE;
        }
        if ($input->getOption('validate-only')) {
            return Command::SUCCESS;
        }

        $errors->clear();
        $import->importSource();
        $import->invalidateIndex();
        $this->writeErrors($errors, $output);
        if ($errors->hasToBeTerminated()) {
            $output->writeln('<error>The import stopped. Rows before the error were saved.</error>');

            return Command::FAILURE;
        }

        $output->writeln(sprintf(
            '<info>Created: %d, updated: %d, deleted: %d</info>',
            $import->getCreatedItemsCount(),
            $import->getUpdatedItemsCount(),
            $import->getDeletedItemsCount()
        ));

        return Command::SUCCESS;
    }

    private function writeErrors(ProcessingErrorAggregatorInterface $errors, OutputInterface $output): void
    {
        foreach ($errors->getAllErrors() as $error) {
            $output->writeln(sprintf(
                '<comment>Row %s: %s</comment>',
                $error->getRowNumber() === null ? '-' : $error->getRowNumber() + 1,
                $error->getErrorMessage()
            ));
        }
    }
}
```

- **Area.** `Import::validateSource()` and `importSource()` switch the locale and load translations, which needs an
  application area. Without `emulateAreaCode()`, the command failed with "Area code is not set".
- **Parameters.** `setData()` takes the same fields as the Admin form. `images_base_directory` restricts images to
  `var/import/images`, as in the Admin, and `--images-dir` is relative to it.
- **Source.** `Magento\ImportExport\Model\Import\Source\Csv` reads the file line by line; the factory is generated.
- **Validation.** `validateSource()` saves the valid rows as bunches and remembers their IDs in the adapter, so the
  same `Import` object imports them.
- **`$errors->clear()`.** The error aggregator still holds the validation errors. Without clearing it, the product
  adapter skipped every row as soon as the file had one invalid row, even when the errors were allowed.
- **`invalidateIndex()`.** The Admin calls it after the import; code has to call it too.

### The export command

`Console/Command/ExportCommand.php` creates the same job as the Admin and publishes it to the queue:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Console\Command;

use Magento\Framework\MessageQueue\PublisherInterface;
use Magento\ImportExport\Model\Export\Entity\ExportInfoFactory;
use Symfony\Component\Console\Command\Command;
use Symfony\Component\Console\Input\InputArgument;
use Symfony\Component\Console\Input\InputInterface;
use Symfony\Component\Console\Input\InputOption;
use Symfony\Component\Console\Output\OutputInterface;

class ExportCommand extends Command
{
    public function __construct(
        private readonly ExportInfoFactory $exportInfoFactory,
        private readonly PublisherInterface $publisher
    ) {
        parent::__construct();
    }

    protected function configure(): void
    {
        $this->setName('vendor:export')
            ->setDescription('Queues an export to var/export/')
            ->addArgument('entity', InputArgument::OPTIONAL, 'Entity code', 'catalog_product')
            ->addOption(
                'filter',
                null,
                InputOption::VALUE_REQUIRED | InputOption::VALUE_IS_ARRAY,
                'Attribute filter as <code>=<value>, or <code>=<from>..<to> for numbers and dates'
            );
    }

    protected function execute(InputInterface $input, OutputInterface $output): int
    {
        $filters = [];
        foreach ($input->getOption('filter') as $filter) {
            [$code, $value] = explode('=', $filter, 2);
            $filters[$code] = str_contains($value, '..') ? explode('..', $value, 2) : $value;
        }

        $exportInfo = $this->exportInfoFactory->create('csv', $input->getArgument('entity'), $filters);
        $this->publisher->publish('import_export.export', $exportInfo);
        $output->writeln('Queued var/export/' . $exportInfo->getFileName());

        return Command::SUCCESS;
    }
}
```

`ExportInfoFactory::create()` takes the file format, the entity code, the filters in the format of `export_filter`, and
optionally the attribute IDs to skip, a locale and the fields enclosure flag.

### Register the commands

`etc/di.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Framework\Console\CommandListInterface">
        <arguments>
            <argument name="commands" xsi:type="array">
                <item name="vendor_import" xsi:type="object">Vendor\Module\Console\Command\ImportCommand</item>
                <item name="vendor_export" xsi:type="object">Vendor\Module\Console\Command\ExportCommand</item>
            </argument>
        </arguments>
    </type>
</config>
```

### Run it

Enable the module, then import the [sample product file](#content-a-simple-product-with-a-store-view-row) from
`var/import/simple.csv` with its images in `var/import/images/batch1/`:

```bash
bin/magento module:enable Vendor_Module
bin/magento setup:upgrade
bin/magento vendor:import simple.csv --images-dir=batch1
```

```text
Checked rows: 2, invalid rows: 0, errors: 0
Created: 1, updated: 0, deleted: 0
```

Running the same command again printed "Created: 0, updated: 2, deleted: 0". A file with an error fails validation
and exits with code 1. `var/import/urlkey.csv` has a new product whose name gives an existing URL key:

```text
sku,attribute_set_code,product_type,product_websites,name,price,qty,is_in_stock
IE-SCARF,Default,simple,base,Wool Scarf,29.00,20,1
IE-SIMPLE-1,Default,simple,base,Simple Product 1,9.99,20,1
```

```bash
bin/magento vendor:import urlkey.csv
```

```text
Row 2: Url key: 'simple-product-1.html' was already generated for an item with the SKU: 'product_dynamic_1'. You need to specify the unique URL key manually
Checked rows: 2, invalid rows: 1, errors: 1
Validation failed, nothing was imported.
```

With `--allowed-errors=1`, validation passed, and the import saved `IE-SCARF` and skipped `IE-SIMPLE-1`. An image that
isn't in the images directory stops the import after validation, here `scarf.jpg` in the first of two rows:

```text
Checked rows: 2, invalid rows: 0, errors: 0
Row 1: Imported resource (image: scarf.jpg) at row 0 could not be downloaded from external resource due to timeout or access permissions
The import stopped. Rows before the error were saved.
```

Other entities take `--entity` and, for customers and addresses, `--behavior=add_update`:

```bash
bin/magento vendor:import customers.csv --entity=customer --behavior=add_update
bin/magento vendor:import advanced_pricing.csv --entity=advanced_pricing
bin/magento vendor:import stock_sources.csv --entity=stock_sources
```

To export, queue the job and let the consumer write the file:

```bash
bin/magento vendor:export --filter sku=IE-TEE
bin/magento queue:consumers:start exportProcessor --max-messages=1
```

```text
Queued var/export/catalog_product_20261209_223747.csv
```

`--filter price=20..30` exported the 18 products with a price between 20 and 30. The file name has a resolution of one
second: two exports of the same entity in the same second wrote the same file, and the second replaced the first.

## Sync changes through the REST API

For changes that arrive all day, such as prices and stock from an ERP, send them to the REST API instead of building
files. [Web API overview](/docs/{{version}}/web-api-overview) explains authentication and the asynchronous endpoints. A
bulk request queues one operation per array entry and returns at once:

```bash
curl -X POST "https://shop.example.com/rest/all/async/bulk/V1/products" \
  -H "Authorization: Bearer <admin-token>" \
  -H "Content-Type: application/json" \
  -d '[{"product":{"sku":"IE-SCARF","price":22.5}},{"product":{"sku":"IE-MITTENS","price":21}}]'
```

```text
{"bulk_uuid":"7f48d1a5-923f-4268-8c2e-03906e8ea8eb","request_items":[{"id":0,"data_hash":"3ee37f9b...","status":"accepted"},{"id":1,"data_hash":"46d5d3fb...","status":"accepted"}],"errors":false}
```

Quantities per source go to `POST /rest/all/async/bulk/V1/inventory/source-items` with the body
`[{"sourceItems":[{"sku":"IE-SCARF","source_code":"default","quantity":8,"status":1}]}]`. The consumer
`async.operations.all` runs the operations; then `GET /rest/all/V1/bulk/<bulk_uuid>/status` shows the result:

```text
{"operations_list":[{"id":0,"status":1,"result_message":"Service execution success Magento\\Catalog\\Model\\ProductRepository\\Interceptor::save","error_code":null},...],"bulk_id":"7f48d1a5-923f-4268-8c2e-03906e8ea8eb","operation_count":2}
```

Each operation calls the service contract, here `ProductRepositoryInterface::save()`, with all plugins, observers and
indexers of a normal save. The same is true when your own PHP code calls repositories, which suits small amounts of
data; see [Service contracts](/docs/{{version}}/service-contracts). Until the consumer has processed an operation, the
table `magento_operation` holds its request body.

## Copy a whole store with a database dump

To copy a store, for example production to a developer machine, dump the database instead of exporting entities.
n98-magerun2 ships with Mage-OS. `db:dump --strip` keeps the structure of the given tables and leaves out their rows;
names starting with `@` are table groups. The groups of n98-magerun2 10.1.0, the version on the test store:

| Group | Tables without rows |
|-------|---------------------|
| `@admin` | `admin*` (Admin users, sessions, notifications, activity log), `authorization_role`, `authorization_rule`, `ui_bookmark` |
| `@oauth` | `oauth_*`, the tokens of integrations |
| `@log` | `log_*` visitor tables, `report_event`, `report_viewed_*`, `report_compared_product_index` |
| `@sessions` | `session`, `persistent_session` |
| `@sales` | Orders, invoices, shipments and credit memos with their grids and `sequence_*` tables, `inventory_reservation`, PayPal tables |
| `@quotes` | `quote`, `quote_*` |
| `@customers` | `customer_entity*`, `customer_address*`, `customer_grid_flat`, `newsletter_subscriber`, `product_alert*`, `vault_payment_token*`, `wishlist*` |
| `@trade` | `@customers`, `@sales`, `@quotes`, Klarna and Mailchimp tables |
| `@search` | `catalogsearch_*`, `search_query`, `search_synonyms` |
| `@aggregated` | Report tables ending in `_aggregated`, `_aggregated_daily` and similar |
| `@stripped` | `@log`, `@sessions`, the indexer changelogs `*_cl`, temporary indexer tables, `system_config_snapshot` and some extension tables |
| `@2fa` | `msp_tfa_user_config`, `msp_tfa_trusted` |
| `@development` | `@admin`, `@oauth`, `@trade`, `@stripped`, `@search`, `@2fa`, `@aggregated` |

`vendor/bin/n98-magerun2 db:dump --help` lists all groups. `@development` keeps the catalog, CMS content and
configuration, but not the two tables that can hold data of an import or API sync. On the test store, the password of
a validated customer file was in a `@development` dump, and wasn't with this command:

```bash
vendor/bin/n98-magerun2 db:dump --strip="@development importexport_importdata magento_operation" --compression=gzip var/dev.sql.gz
```

`@2fa` matches the table names of an older two-factor module. Mage-OS keeps the secrets of `Magento_TwoFactorAuth` in
`tfa_user_config` and the passkeys of `MageOS_PasskeyAuth` in `passkey_credential`, which no group matches; add them to
`--strip` if the source store uses them. The dump also keeps `core_config_data` with the production values of payment
and API settings.
[Work with production-like data](/docs/{{version}}/recommended-development-workflows#content-work-with-production-like-data)
shows how to import the dump on your machine. Copy `pub/media` separately:
`vendor/bin/n98-magerun2 media:dump --strip var/media.zip` packs it into a ZIP file without the image cache.

## Related pages

- [import.xml](/docs/{{version}}/import_xml): add your own import entity or product type importer
- [export.xml](/docs/{{version}}/export_xml): add your own export entity or file format
- [Message queues](/docs/{{version}}/message-queues): run the `exportProcessor` and `async.operations.all` consumers
- [Indexers](/docs/{{version}}/indexers)
- [Web API overview](/docs/{{version}}/web-api-overview)
- [CLI commands](/docs/{{version}}/cli-commands)
- [Development workflows](/docs/{{version}}/recommended-development-workflows): import a database dump on your machine
- [Page Builder Widget and Template Import/Export modules](/docs/{{version}}/mage-os-module-page-builder-widget-and-template-import-export)

## Frequently asked questions

### Does Mage-OS have a bin/magento command to import products or customers?

No. Mage-OS 4.2 imports and exports products and customers only through **System > Data Transfer** and the framework
classes. Write a command of your own, such as `vendor:import` in
[Run an import from code](#content-run-an-import-from-code).

### Why does my export never appear in System > Data Transfer > Export?

The Admin only queues the export. The consumer `exportProcessor` writes the file to `var/export/`, so it appears only
after cron starts the consumers or you run `bin/magento queue:consumers:start exportProcessor`. If the filter matches
no rows, no file is written and the Admin gets the notification "Error during export process occurred".

### Why did my import stop halfway although Check Data said the file was valid?

Validation doesn't read images. A missing image file, or an image URL whose host isn't in `downloadable_domains`,
fails during the import, and once the errors exceed **Allowed Errors Count** the remaining rows are skipped. The rows
before the error stay saved, so fix the file and import it again.

### How do I make a store view use the default value again with an import?

You can't. `__EMPTY__VALUE__` in a store view row saves an empty value for that store view, which overrides the
default; on the test store the product had no name in that store view. In the Admin, **Use Default Value** in the
store view scope deleted the store view value again.

### Does Replace keep the product's ID and relations?

No. Replace deletes each product in the file and creates it again with a new entity ID. On the test store the product
lost its images, tier prices, store view values and category, and was removed from the grouped and bundle products
that contained it. Use Add/Update to change products.
