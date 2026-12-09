---
description: fieldset.xml reference for Mage-OS. Declare the fields that DataObject\Copy copies between objects, for example from quote to order.
keywords: Mage-OS, fieldset.xml, DataObject Copy, copyFieldsetToTarget, getDataFromFieldset, quote to order, aspect, targetField
---

# fieldset.xml

[TOC]

`fieldset.xml` lists which fields Mage-OS copies from one object to another, for example from the quote to the order
when a customer places an order. `Magento\Framework\DataObject\Copy` reads the merged file through
`Magento\Framework\DataObject\Copy\Config` and copies the listed fields in `copyFieldsetToTarget()` and
`getDataFromFieldset()`. The merged configuration is cached in the `config` cache, so run
`bin/magento cache:clean config` after you change the file.

> **Note**
> `fieldset.xml` has nothing to do with the `<fieldset>` of UI component forms or the `<fieldset>` element of
> [indexer.xml](/docs/{{version}}/indexer_xml).

## Location and merging

- Path: `<module>/etc/fieldset.xml`. The file is global: there are no area-specific variants, and themes can't contain
  it.
- Mage-OS merges the files of all enabled modules. Elements merge by `scope` `id`, `fieldset` `id`, `field` `name` and
  `aspect` `name`, so your module can add fields to a core fieldset such as `sales_convert_quote` without copying it.
- Schema: `urn:magento:framework:DataObject/etc/fieldset.xsd`. In developer mode, Mage-OS validates each file against
  `fieldset_file.xsd` and the merged result against `fieldset.xsd`.

## Example

A module stores a delivery note in a `delivery_note` column on both the `quote` and the `sales_order` table, declared
as in [Add a column to a core table](/docs/{{version}}/db_schema_xml#content-add-a-column-to-a-core-table). How a value
gets onto the quote during checkout is shown in
[Customize the Luma checkout](/docs/{{version}}/customize-the-luma-checkout#content-accept-and-store-the-value). The
module also maps customer data for an ERP export. `etc/fieldset.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:DataObject/etc/fieldset.xsd">
    <scope id="global">
        <fieldset id="vendor_module_quote_to_order">
            <field name="delivery_note">
                <aspect name="to_order"/>
            </field>
        </fieldset>
        <fieldset id="vendor_module_customer">
            <field name="email">
                <aspect name="to_erp" targetField="mail"/>
            </field>
            <field name="firstname">
                <aspect name="to_erp" targetField="first_name"/>
            </field>
            <field name="lastname">
                <aspect name="to_erp" targetField="last_name"/>
            </field>
        </fieldset>
    </scope>
</config>
```

- The first fieldset lists the field to copy from the quote to the order. Adding `delivery_note` to the core
  fieldset `sales_convert_quote` instead wouldn't be enough:
  `Magento\Quote\Model\Quote\Address\ToOrder::convert()` copies that fieldset onto a temporary order, and
  `Magento\Quote\Model\QuoteManagement::submitQuote()` then takes over only the fields that `OrderInterface` has getters
  for. The module copies its own fieldset onto the order that is saved, as shown below.
- The second fieldset is your own. The code that uses it is shown in
  [Copy data in your own code](#content-copy-data-in-your-own-code).

`etc/events.xml` observes `sales_model_service_quote_submit_before`, which receives the quote and the order right before
the order is saved:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Event/etc/events.xsd">
    <event name="sales_model_service_quote_submit_before">
        <observer name="vendor_module_copy_quote_fields" instance="Vendor\Module\Observer\CopyQuoteFieldsToOrder"/>
    </event>
</config>
```

`Observer/CopyQuoteFieldsToOrder.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Observer;

use Magento\Framework\DataObject\Copy;
use Magento\Framework\Event\Observer;
use Magento\Framework\Event\ObserverInterface;

class CopyQuoteFieldsToOrder implements ObserverInterface
{
    public function __construct(
        private readonly Copy $objectCopyService
    ) {
    }

    public function execute(Observer $observer): void
    {
        $event = $observer->getEvent();
        $this->objectCopyService->copyFieldsetToTarget(
            'vendor_module_quote_to_order',
            'to_order',
            $event->getData('quote'),
            $event->getData('order')
        );
    }
}
```

Only `delivery_note` is copied; the core fields of the order are left as `submitQuote()` set them.

The order grid in the Admin doesn't read `sales_order` but `sales_order_grid`, which Mage-OS fills from the columns
listed in the `columns` argument of the virtual type `Magento\Sales\Model\ResourceModel\Order\Grid` (`di.xml` of
`Magento_Sales`). A copied column appears in the grid only if you add it to `sales_order_grid`, to that argument and to
the `sales_order_grid` UI component.

## Reference

### config

The root element. Contains any number of `scope` elements.

### scope

Child of `config`. Contains one or more `fieldset` elements.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `id` | yes | Scope of the fieldsets. Core files only use `global`, and `copyFieldsetToTarget()` and `getDataFromFieldset()` read `global` unless the caller passes another `$root` argument. Type `xs:ID`: a valid XML name, unique in the file. |

### fieldset

Child of `scope`. Contains one or more `field` elements.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `id` | yes | Name that PHP code passes as the first argument (`$fieldset`), for example `sales_convert_quote`. Type `xs:ID`: a valid XML name, unique in the file. |

### field

Child of `fieldset`. Contains one or more `aspect` elements.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Key to read from the source, for example `delivery_note`. |

### aspect

Child of `field`. Has no content.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Name that PHP code passes as the second argument (`$aspect`), for example `to_order`. One field can have several aspects, one per copy direction. |
| `targetField` | no | Key to write on the target. Default: the field `name`. |

### How values are read and written

The source and the target can be arrays, `DataObject` instances or data interfaces (`ExtensibleDataInterface`,
`AbstractSimpleObject`). For a data interface, `Copy` calls the getter or setter
(`getDeliveryNote()`, `setDeliveryNote()`) if it exists, then an extension attribute with that name, and otherwise falls
back to `getData()`/`setData()`.

## Fieldsets that core code copies

Where core code copies a fieldset straight onto the object it saves, adding a `field` is enough to copy your own column
along with the core data. Where it builds the target from an array or a temporary object, it keeps only the fields that
the target has getters or setters for, so a plain column such as `delivery_note` is dropped.

| Fieldset | Aspect | Copies | Called in | A field you add arrives |
|----------|--------|--------|-----------|-------------------------|
| `sales_convert_quote` | `to_order` | quote → order | `Magento\Quote\Model\Quote\Address\ToOrder` | no, copy it in an observer ([Example](#content-example)) |
| `sales_convert_quote_address` | `to_order` | quote address → order | `Magento\Quote\Model\Quote\Address\ToOrder` | no, same as above |
| `quote_convert_item` | `to_order_item` | quote item → order item | `Magento\Quote\Model\Quote\Item\ToOrderItem` | no, copy it in an `afterConvert()` plugin on `ToOrderItem` |
| `sales_convert_order` | `to_invoice`, `to_shipment`, `to_cm` | order → invoice, shipment, credit memo | `Magento\Sales\Model\Convert\Order` | yes |
| `sales_copy_order` | `to_edit` | order → quote when an admin edits an order | `Magento\Sales\Model\AdminOrder\Create` | yes |
| `customer_account` | `to_quote` | customer → quote | `Magento\Quote\Model\Quote` | yes |

To see every fieldset, search the `etc/fieldset.xml` files in `vendor/mage-os/module-*`.

## Copy data in your own code

Inject `Magento\Framework\DataObject\Copy` and pass the fieldset and aspect names:

- `copyFieldsetToTarget($fieldset, $aspect, $source, $target)` writes the fields onto
  `$target` and returns it. Afterwards it dispatches the event `core_copy_fieldset_<fieldset>_<aspect>` (for example
  `core_copy_fieldset_sales_convert_order_to_invoice`) with `source`, `target` and `root`, so an observer can add values
  that can't be copied one to one. If `$target` is an array, observers receive it wrapped in a `DataObject`. If the
  fieldset doesn't exist, `$target` is returned unchanged.
- `getDataFromFieldset($fieldset, $aspect, $source)` returns the fields as an array, keyed by
  `targetField`, and dispatches no event. It returns `null` if the fieldset doesn't exist.

The mapper for the `vendor_module_customer` fieldset from the example:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Customer\Api\CustomerRepositoryInterface;
use Magento\Framework\DataObject\Copy;

class ErpCustomerMapper
{
    public function __construct(
        private readonly CustomerRepositoryInterface $customerRepository,
        private readonly Copy $objectCopyService
    ) {
    }

    /**
     * Returns ['mail' => ..., 'first_name' => ..., 'last_name' => ...].
     *
     * @return array<string, mixed>
     */
    public function map(int $customerId): array
    {
        $customer = $this->customerRepository->getById($customerId);

        return $this->objectCopyService->getDataFromFieldset('vendor_module_customer', 'to_erp', $customer) ?? [];
    }
}
```

## Related pages

- [db_schema.xml](/docs/{{version}}/db_schema_xml): add the columns that the fieldset copies.
- [extension_attributes.xml](/docs/{{version}}/extension_attributes_xml): extension attributes are copied too when the
  target has a matching setter.
- [events.xml](/docs/{{version}}/events_xml): observe
  `sales_model_service_quote_submit_before` or `core_copy_fieldset_<fieldset>_<aspect>`.
- [di.xml](/docs/{{version}}/di_xml)
- [Data interfaces and models](/docs/{{version}}/data-interfaces-and-models)
