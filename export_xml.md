---
description: export.xml reference for Mage-OS. Add export entities and file formats to System > Data Transfer > Export, and exporters for product types.
keywords: Mage-OS, export.xml, export entity, fileFormat, entityType, entityAttributeFilterType, Data Transfer, product export, ImportExport
---

# export.xml

[TOC]

`etc/export.xml` declares what **System > Data Transfer > Export** can export: the entities, the exporter of each
product type, and the file formats. `Magento\ImportExport\Model\Export\Config` reads the files. The import side is
[import.xml](/docs/{{version}}/import_xml).

## Location and merging

- Path: `<module>/etc/export.xml`. There are no area-specific variants.
- Files merge by entity `name`, by `entity` and `name` of an entity type, and by file format `name`.
- The merged file is cached in the `config` cache. Run `bin/magento cache:clean config` after a change.
- Schema: `urn:magento:module:Magento_ImportExport:etc/export.xsd`.

## Example

A module with an FAQ question entity, a JSON Lines file format and the custom product type `vendor_service` from
[product_types.xml](/docs/{{version}}/product_types_xml). `etc/export.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_ImportExport:etc/export.xsd">
    <entity name="vendor_faq_question" label="FAQ Questions" model="Vendor\Module\Model\Export\Question"
            entityAttributeFilterType="vendor_faq_question"/>
    <entityType entity="catalog_product" name="vendor_service"
                model="Magento\CatalogImportExport\Model\Export\Product\Type\Simple"/>
    <fileFormat name="vendor_jsonl" label="JSON Lines" model="Vendor\Module\Model\Export\Adapter\JsonLines"/>
</config>
```

On the test store, the **Entity Type** list of the export form showed "FAQ Questions" after the core entities, and
**Export File Format** offered "CSV" and "JSON Lines". The classes `Vendor\Module\Model\Export\Question` and
`Vendor\Module\Model\Export\Adapter\JsonLines` aren't shown here; they extend
`Magento\ImportExport\Model\Export\Entity\AbstractEntity` and
`Magento\ImportExport\Model\Export\Adapter\AbstractAdapter`.

Products of `vendor_service` were exported with their price and quantity also before the `entityType` line. The type
exporter decides how the attributes of the type are exported.

## Reference

### config

The root element. Contains `entity`, `entityType` and `fileFormat` elements in any order.

### entity

An entity in the **Entity Type** list of the export form.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Entity code, unique. Core codes: `catalog_product`, `customer`, `customer_address`, `advanced_pricing`, `stock_sources`. |
| `label` | no | Name in the list. |
| `model` | no | Exporter class, needed for the export to run, extending `Magento\ImportExport\Model\Export\Entity\AbstractEntity` or `Magento\ImportExport\Model\Export\AbstractEntity`. |
| `entityAttributeFilterType` | yes | Type of the attribute filter grid below the form: the EAV entity type code for EAV entities, such as `catalog_product` or `customer`, otherwise the entity code. |

### entityType

The exporter of one type of an entity. Core uses it for product types.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `entity` | yes | Entity code, such as `catalog_product`. |
| `name` | yes | Type code, such as a product type. |
| `model` | yes | Type exporter, such as `Magento\CatalogImportExport\Model\Export\Product\Type\Simple`, which core uses for `simple` and `virtual`. |

### fileFormat

A format in the **Export File Format** list. Core declares `csv`.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Format code, unique. |
| `label` | no | Name in the list. |
| `model` | no | Writer class, needed for the format to work, extending `Magento\ImportExport\Model\Export\Adapter\AbstractAdapter`. |

Everything on this page was run on Mage-OS 4.0.0 in developer mode, with exports started from PHP through
`Magento\ImportExport\Model\Export`. Mage-OS 4.1.0 and 4.2.0 don't change the code that reads `export.xml`.

## Related pages

- [import.xml](/docs/{{version}}/import_xml)
- [product_types.xml](/docs/{{version}}/product_types_xml)
- [Import and export data](/docs/{{version}}/import-and-export-data)
