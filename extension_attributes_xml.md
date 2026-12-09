---
description: Reference for extension_attributes.xml in Mage-OS. Add fields to service contract data interfaces, restrict them by ACL and join them from a table.
keywords: Mage-OS, extension_attributes.xml, extension attributes, ExtensibleDataInterface, service contracts, join, ACL resources, getExtensionAttributes
---

# extension_attributes.xml

[TOC]

`etc/extension_attributes.xml` adds fields to a data interface of a service contract, such as
`Magento\Catalog\Api\Data\ProductInterface`, without changing the interface. For every extended interface
Mage-OS generates an extension interface and class in `generated/code/` (for `ProductInterface`:
`ProductExtensionInterface` and `ProductExtension`) with a getter and a setter per attribute. REST and SOAP
include the values under `extension_attributes`. GraphQL doesn't: add a field to the module's `schema.graphqls` and a
resolver for it. The files are read by `Magento\Framework\Api\ExtensionAttribute\Config\Reader`. After a change, run
`bin/magento setup:upgrade`, which clears `generated/code/`, or delete the generated `*Extension*` files of the
extended interface and run `bin/magento cache:flush`. In production mode, run `bin/magento setup:di:compile`. Until
the classes are generated again, code that uses a new attribute fails with
`Call to undefined method Magento\Catalog\Api\Data\ProductExtension::setWarrantyMonths()`.

## Location and merging

- Path: `<module>/etc/extension_attributes.xml`. There are no area-specific variants.
- Files are merged by the `for` attribute and by attribute `code`, so several modules can extend the same
  interface.
- Schema: `urn:magento:framework:Api/etc/extension_attributes.xsd`.

## Example

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Api/etc/extension_attributes.xsd">
    <extension_attributes for="Magento\Catalog\Api\Data\ProductInterface">
        <attribute code="warranty_months" type="int"/>
    </extension_attributes>
    <extension_attributes for="Magento\Sales\Api\Data\OrderInterface">
        <attribute code="erp_reference" type="string">
            <resources>
                <resource ref="Magento_Sales::actions_view"/>
            </resources>
            <join reference_table="vendor_module_order_erp" join_on_field="entity_id" reference_field="order_id">
                <field column="erp_reference">erp_reference</field>
            </join>
        </attribute>
    </extension_attributes>
</config>
```

The code `warranty_months` becomes `getWarrantyMonths()` and `setWarrantyMonths()` on
`Magento\Catalog\Api\Data\ProductExtensionInterface`, and `warranty_months` in API payloads.
`vendor_module_order_erp` is a table of the module, declared in its `db_schema.xml`, with the columns `order_id`
and `erp_reference`.

## Reference

### config

Root element. Contains one or more `<extension_attributes>` elements.

### extension_attributes

| Attribute | Required | Description |
|-----------|----------|-------------|
| `for` | yes | Fully qualified name of the data interface to extend. It must extend `Magento\Framework\Api\ExtensibleDataInterface`; see [Make your own interface extensible](#content-make-your-own-interface-extensible). |

Contains any number of `<attribute>` elements.

### attribute

| Attribute | Required | Description |
|-----------|----------|-------------|
| `code` | yes | Attribute code in snake_case. It's the field name in API payloads; the getter and setter use it in camel case. |
| `type` | yes | A scalar type (`string`, `int`, `float`, `bool`), a data interface such as `Vendor\Module\Api\Data\WarrantyInterface`, or an array of either with `[]`, such as `string[]`. |

Child elements, both optional, in this order: `<resources>` and `<join>`.

### resources and resource

`<resources>` contains one or more `<resource>` elements.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `ref` | yes | ACL resource id from an [acl.xml](/docs/{{version}}/acl_xml). REST and SOAP responses include the attribute only when the caller is allowed every listed resource. PHP code sees the attribute regardless. |

### join

Fills the attribute from another table with a `LEFT JOIN` when a repository loads a list. It works when the
repository's `getList()` passes its collection to
`Magento\Framework\Api\ExtensionAttribute\JoinProcessorInterface::process()`, as for example
`Magento\Sales\Model\OrderRepository` does. `get()` doesn't join: `GET /V1/orders` returns `erp_reference`,
`GET /V1/orders/:id` doesn't. Fill single entities with a plugin as described below. A join only reads; saving
the value is up to you. Join directives don't support array types.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `reference_table` | yes | Table to join. |
| `join_on_field` | yes | Column of the collection's main table. |
| `reference_field` | yes | Column of `reference_table` that must equal `join_on_field`. |

Contains one or more `<field>` elements. The text of `<field>` is the field to fill: for a scalar type use the
attribute code; for a data interface, the property whose setter receives the value. The optional `column`
attribute names the column in `reference_table` when it differs from the text. The joined table gets the alias
`extension_attribute_<code>`, and search criteria can filter on the attribute code.

## Load and save the values

Extension attributes are not stored automatically. Without a `<join>`, add them with plugins on the
repository of the extended interface: fill them after `get()`, `getById()` and `getList()`, and store them
after `save()`. `WarrantyStorage` stands for your own resource model or repository; its
`getMonthsByProductIds()` reads the values of a whole list with one query and returns them keyed by product ID.
`Plugin/ProductWarrantyPlugin.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Plugin;

use Magento\Catalog\Api\Data\ProductInterface;
use Magento\Catalog\Api\Data\ProductSearchResultsInterface;
use Magento\Catalog\Api\ProductRepositoryInterface;
use Vendor\Module\Model\WarrantyStorage;

class ProductWarrantyPlugin
{
    public function __construct(
        private readonly WarrantyStorage $warrantyStorage
    ) {
    }

    public function afterGet(ProductRepositoryInterface $subject, ProductInterface $result): ProductInterface
    {
        $result->getExtensionAttributes()?->setWarrantyMonths(
            $this->warrantyStorage->getMonths((int) $result->getId())
        );

        return $result;
    }

    public function afterGetById(ProductRepositoryInterface $subject, ProductInterface $result): ProductInterface
    {
        return $this->afterGet($subject, $result);
    }

    public function afterGetList(
        ProductRepositoryInterface $subject,
        ProductSearchResultsInterface $result
    ): ProductSearchResultsInterface {
        $products = $result->getItems();
        $months = $this->warrantyStorage->getMonthsByProductIds(
            array_map(static fn (ProductInterface $product): int => (int) $product->getId(), $products)
        );
        foreach ($products as $product) {
            $product->getExtensionAttributes()?->setWarrantyMonths($months[(int) $product->getId()] ?? null);
        }

        return $result;
    }

    public function afterSave(
        ProductRepositoryInterface $subject,
        ProductInterface $result,
        ProductInterface $product
    ): ProductInterface {
        $months = $product->getExtensionAttributes()?->getWarrantyMonths();
        if ($months !== null) {
            $this->warrantyStorage->save((int) $result->getId(), $months);
            $result->getExtensionAttributes()?->setWarrantyMonths($months);
        }

        return $result;
    }
}
```

`save()` returns the product reloaded with `get()`, before `afterSave()` has stored the value, so `afterSave()`
also sets it on the result. Don't load the value per product in `afterGetList()`: a list of 100 products would run
100 queries. Register the plugin in `etc/di.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Catalog\Api\ProductRepositoryInterface">
        <plugin name="vendor_module_product_warranty" type="Vendor\Module\Plugin\ProductWarrantyPlugin"/>
    </type>
</config>
```

API clients send the value in the `extension_attributes` object of the request body, for example
`{"product": {"sku": "TEST-001", "extension_attributes": {"warranty_months": 24}}}` for `PUT /V1/products/TEST-001`.
The web API puts it into the extension object, and `afterSave()` stores it. Validate the value in a `beforeSave()`
plugin, before the product is saved, and throw a `Magento\Framework\Exception\InputException` to reject it.

Use extension attributes for data that lives outside the entity, such as a value from your own table or an
external system. Data that belongs to an EAV entity, such as a product attribute that merchants edit, is a
custom attribute instead.

## Make your own interface extensible

`for` only works with an interface that extends `Magento\Framework\Api\ExtensibleDataInterface` and overrides
`getExtensionAttributes()`. The `@return` tag must name the generated extension interface with its fully
qualified name, including the leading backslash; Mage-OS checks this tag when it creates the extension
object. The generated names are the interface name with `Interface` replaced by `ExtensionInterface` and by
`Extension`.

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Api\Data;

use Magento\Framework\Api\ExtensibleDataInterface;

interface ItemInterface extends ExtensibleDataInterface
{
    /**
     * @return \Vendor\Module\Api\Data\ItemExtensionInterface|null
     */
    public function getExtensionAttributes(): ?ItemExtensionInterface;

    /**
     * @param \Vendor\Module\Api\Data\ItemExtensionInterface $extensionAttributes
     * @return $this
     */
    public function setExtensionAttributes(ItemExtensionInterface $extensionAttributes): static;
}
```

The model that implements the interface usually extends `Magento\Framework\Model\AbstractExtensibleModel`
and returns `$this->_getExtensionAttributes()` and `$this->_setExtensionAttributes($extensionAttributes)`.

## Related pages

- [Service contracts](/docs/{{version}}/service-contracts)
- [Data interfaces and models](/docs/{{version}}/data-interfaces-and-models)
- [di.xml](/docs/{{version}}/di_xml)
- [webapi.xml](/docs/{{version}}/webapi_xml)
- [acl.xml](/docs/{{version}}/acl_xml)
- [Plugins](/docs/{{version}}/plugins)
- [fieldset.xml](/docs/{{version}}/fieldset_xml): copy a field from one object to another, for example from the quote to
  the order
