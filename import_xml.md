---
description: import.xml reference for Mage-OS. Add import entities to System > Data Transfer > Import, product type importers, and indexers to invalidate.
keywords: Mage-OS, import.xml, import entity, entityType, relatedIndexer, behaviorModel, Data Transfer, product import, ImportExport
---

# import.xml

[TOC]

`etc/import.xml` declares what **System > Data Transfer > Import** can import: the entities, such as products and
customers, the importer of each product type, and the indexers that an import invalidates.
`Magento\ImportExport\Model\Import\Config` reads the files. The export side is
[export.xml](/docs/{{version}}/export_xml).

## Location and merging

- Path: `<module>/etc/import.xml`. There are no area-specific variants.
- Files merge by entity `name`, by `entity` and `name` of an entity type, and by `entity` and `name` of a related
  indexer.
- The merged file is cached in the `config` cache. Run `bin/magento cache:clean config` after a change.
- Schema: `urn:magento:module:Magento_ImportExport:etc/import.xsd`.

## Example

A module with an FAQ question entity and the custom product type `vendor_service` from
[product_types.xml](/docs/{{version}}/product_types_xml). `etc/import.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_ImportExport:etc/import.xsd">
    <entity name="vendor_faq_question" label="FAQ Questions" model="Vendor\Module\Model\Import\Question"
            behaviorModel="Magento\ImportExport\Model\Source\Import\Behavior\Basic"/>
    <entityType entity="catalog_product" name="vendor_service"
                model="Magento\CatalogImportExport\Model\Import\Product\Type\Virtual"/>
    <relatedIndexer entity="vendor_faq_question" name="vendor_faq_product"/>
</config>
```

On the test store:

- **Entity Type** of the import form listed "FAQ Questions" after the core entities. The importer class
  `Vendor\Module\Model\Import\Question` isn't shown here; it extends
  `Magento\ImportExport\Model\Import\Entity\AbstractEntity`.
- Before the `entityType` line, a product CSV with `product_type` `vendor_service` failed validation with
  "Product Type is invalid or not supported". With it, the row validated and imported, price included.
- After an import of `vendor_faq_question`, the indexer `vendor_faq_product` showed "Reindex required" in "Update on
  Save" mode, and stayed valid in "Update by Schedule" mode.

The product CSV:

```text
sku,product_type,attribute_set_code,name,price,product_websites,qty,is_in_stock
service-2,vendor_service,Default,Assembly Service,39,base,5,1
```

## Reference

### config

The root element. Contains `entity`, `entityType` and `relatedIndexer` elements in any order.

### entity

An entity in the **Entity Type** list of the import form.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Entity code, unique. Core codes: `catalog_product`, `customer`, `customer_address`, `customer_composite`, `advanced_pricing`, `stock_sources`. |
| `label` | no | Name in the list. |
| `model` | no | Importer class, needed for the import to run. It extends `Magento\ImportExport\Model\Import\Entity\AbstractEntity` or `Magento\ImportExport\Model\Import\AbstractEntity`; any other class stops the import with "The entity adapter object must be an instance of ...". |
| `behaviorModel` | no | Class that lists the **Import Behavior** options. Every core entity sets one: `Magento\ImportExport\Model\Source\Import\Behavior\Basic` (Add/Update, Replace, Delete) or `Magento\ImportExport\Model\Source\Import\Behavior\Custom` (Add/Update Complex Data, Delete Entities, Custom Action). |

### entityType

The importer of one type of an entity. Core uses it for product types.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `entity` | yes | Entity code, such as `catalog_product`. |
| `name` | yes | Type code, such as a product type. |
| `model` | yes | Type importer. For product types, a class extending `Magento\CatalogImportExport\Model\Import\Product\Type\AbstractType`; the core `Simple` and `Virtual` importers fit types that behave like them. |

### relatedIndexer

An indexer that an import of the entity invalidates. Indexers in "Update by Schedule" mode are left alone, because
their triggers record the changes.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `entity` | yes | Entity code. |
| `name` | yes | Indexer ID from [indexer.xml](/docs/{{version}}/indexer_xml). |

Everything on this page was run on Mage-OS 4.0.0 in developer mode, with imports started from PHP through
`Magento\ImportExport\Model\Import`. Mage-OS 4.1.0 changes `CatalogImportExport/Model/Import`, but not the code that
reads `import.xml`. Mage-OS 4.2.0 changes neither.

## Related pages

- [export.xml](/docs/{{version}}/export_xml)
- [product_types.xml](/docs/{{version}}/product_types_xml)
- [indexer.xml](/docs/{{version}}/indexer_xml)
- [Import and export data](/docs/{{version}}/import-and-export-data)
