---
description: fieldset.xml reference for Mage-OS. Declare the fields that DataObject\Copy copies between objects, for example from quote to order.
keywords: Mage-OS, fieldset.xml, DataObject Copy, copyFieldsetToTarget, getDataFromFieldset, quote to order, aspect, targetField, multishipping, is_virtual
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

### Order items in multishipping orders

In **Check Out with Multiple Addresses**, Mage-OS builds each order from quote address items instead of quote items.
`ToOrderItem::convert()` then receives a `Magento\Quote\Model\Quote\Address\Item`. That item only has the fields its
`importQuoteItem()` method copies from the quote item, such as the SKU, name, weight and price. In an `afterConvert()`
plugin, read your own column from the quote item:

```php
$quoteItem = $item instanceof \Magento\Quote\Model\Quote\Address\Item ? $item->getQuoteItem() : $item;
```

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, `importQuoteItem()` doesn't copy `is_virtual`, so all order items from multishipping
> checkout are saved with `is_virtual = NULL`
> ([mageos-magento2#589](https://github.com/mage-os/mageos-magento2/issues/589)). The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/613) is unreleased. It saves `0` or `1`, as in
> one-page checkout, and doesn't change existing orders.

Mage-OS treats `NULL` as not virtual, which has two effects:

- **Bundles that ship separately.** If **Ship Bundle Items** is **Separately**, the **New Shipment** page also lists the
  virtual items of the bundle. A paid order stays in `processing` until you ship them too.
- **Stock.** With the Inventory modules, an invoice doesn't deduct virtual items from the source, and their
  reservations stay open.

In an extension, fall back to the product type if the flag is missing. For a configurable product or a bundle, check
the child items instead.

```php
$isVirtual = (bool) ($orderItem->getIsVirtual()
    ?? in_array($orderItem->getProductType(), ['virtual', 'downloadable'], true));
```

#### Repair existing orders

List the affected orders:

```sql
SELECT DISTINCT o.increment_id, o.state
FROM sales_order o
JOIN sales_order_item i ON i.order_id = o.entity_id
WHERE i.is_virtual IS NULL;
```

- **The order is still in `processing` after all physical items have shipped:** create a shipment for the remaining
  virtual items. The order changes to `complete`, and the shipment deducts their stock.
- **The order is `complete`, but its reservations are open:** the following command lists the products and quantities.
  It also reports orders with other causes, so compare the result with the list above.

  ```bash
  bin/magento inventory:reservation:list-inconsistencies -c
  ```

  First reduce the source quantity of each listed product by the listed amount. Then close the reservations:

  ```bash
  bin/magento inventory:reservation:list-inconsistencies -c -r \
      | bin/magento inventory:reservation:create-compensations
  ```

> **Warning**
> `create-compensations` doesn't change the source quantity. If you skip the first step, the sold units become available
> for sale again.

#### Backport the fix

To fix new orders before the next release, create a patch for `mage-os/module-quote` from a clone of
`mage-os/mageos-magento2` next to your project. Run these commands from the project root.

```bash
mkdir -p patches
git -C ../mageos-magento2 diff --relative=app/code/Magento/Quote \
    'e3dabd84c9ba^1' e3dabd84c9ba -- '*Model/Quote/Address/Item.php' > patches/multishipping-is-virtual.patch
```

[Apply the patch with Composer](/docs/{{version}}/recommended-development-workflows#content-patch-code-in-vendor), then
place a multishipping order with a virtual product. Its row in `sales_order_item` should have `is_virtual = 1`.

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
