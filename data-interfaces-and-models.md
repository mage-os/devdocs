---
description: Write a Mage-OS data interface and the model that implements it, add extension attributes, and connect the model to its resource model and collection.
keywords: Mage-OS data interface, model, AbstractModel, AbstractExtensibleModel, extension attributes, resource model, collection, getData, setData
---

# Data interfaces and models

[TOC]

A data interface in `Api/Data/` describes the fields of an entity as getters and setters. A model implements it and
holds the values of one database row. The resource model reads and writes the model's table, and a collection
loads many models at once. This page builds all four for the `vendor_module_item` table of
[Database access and ORM](/docs/{{version}}/database-access-and-orm):

| File | Class | Extends |
|------|-------|---------|
| `Api/Data/ItemInterface.php` | Data interface | - |
| `Model/Item.php` | Model | `Magento\Framework\Model\AbstractModel` |
| `Model/ResourceModel/Item.php` | Resource model | `Magento\Framework\Model\ResourceModel\Db\AbstractDb` |
| `Model/ResourceModel/Item/Collection.php` | Collection | `Magento\Framework\Model\ResourceModel\Db\Collection\AbstractCollection` |

The repository that other code uses to load and save items is described in
[Service contracts](/docs/{{version}}/service-contracts). Everything on this page was run on Mage-OS 4.0.0; Mage-OS
4.1.0 and 4.2.0 don't change the code it uses.

## Data interface

`Api/Data/ItemInterface.php` has one constant per field, holding the column name, and a getter and a setter per
field:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Api\Data;

/**
 * An item of Vendor_Module.
 *
 * @api
 */
interface ItemInterface
{
    public const ITEM_ID = 'item_id';
    public const SKU = 'sku';
    public const TITLE = 'title';
    public const IS_ACTIVE = 'is_active';

    /**
     * @return int|null
     */
    public function getItemId(): ?int;

    /**
     * @return string|null
     */
    public function getSku(): ?string;

    /**
     * @param string $sku
     * @return $this
     */
    public function setSku(string $sku): self;

    /**
     * @return string|null
     */
    public function getTitle(): ?string;

    /**
     * @param string|null $title
     * @return $this
     */
    public function setTitle(?string $title): self;

    /**
     * @return bool
     */
    public function isActive(): bool;

    /**
     * @param bool $isActive
     * @return $this
     */
    public function setIsActive(bool $isActive): self;
}
```

- Getters of fields that are empty on a new, unsaved object return a nullable type.
- Setters return `$this`, so calls can be chained.
- The docblocks matter if you expose the interface in a web API: Mage-OS reads the types from `@param` and
  `@return`. It names the fields after the getters, so `isActive()` is the field `active` in requests and responses,
  not `is_active`.

## Model

`Model/Item.php` implements the interface. It stores the values with `getData()` and `setData()` of
`AbstractModel`, and names its resource model in `_construct()`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\Model\AbstractModel;
use Vendor\Module\Api\Data\ItemInterface;
use Vendor\Module\Model\ResourceModel\Item as ItemResource;

class Item extends AbstractModel implements ItemInterface
{
    /**
     * Prefix of the events dispatched on save and delete, for example vendor_module_item_save_after
     *
     * @var string
     */
    protected $_eventPrefix = 'vendor_module_item';

    protected function _construct(): void
    {
        $this->_init(ItemResource::class);
    }

    public function getItemId(): ?int
    {
        $itemId = $this->getData(self::ITEM_ID);

        return $itemId === null ? null : (int)$itemId;
    }

    public function getSku(): ?string
    {
        return $this->getData(self::SKU);
    }

    public function setSku(string $sku): self
    {
        return $this->setData(self::SKU, $sku);
    }

    public function getTitle(): ?string
    {
        return $this->getData(self::TITLE);
    }

    public function setTitle(?string $title): self
    {
        return $this->setData(self::TITLE, $title);
    }

    public function isActive(): bool
    {
        return (bool)$this->getData(self::IS_ACTIVE);
    }

    public function setIsActive(bool $isActive): self
    {
        return $this->setData(self::IS_ACTIVE, $isActive);
    }
}
```

- `self::SKU` works in the model because a class inherits the constants of the interfaces it implements. Every
  constant you use must be defined in the class or one of its interfaces; an undefined constant such as `self::ID`
  is a fatal error.
- The database returns numbers as strings, so cast them in the getters, as `getItemId()` does.
- `AbstractModel` already has `getId()` and `setId()`. They use the primary key column that the resource model
  declares, here `item_id`.
- Create models with the generated factory `Vendor\Module\Model\ItemFactory`, never with `new`.
- `ItemInterfaceFactory` and the web API create an `ItemInterface` through the object manager, so they need a
  preference from the interface to the model in `etc/di.xml`:
  `<preference for="Vendor\Module\Api\Data\ItemInterface" type="Vendor\Module\Model\Item"/>`.
  [Service contracts](/docs/{{version}}/service-contracts) shows the file.
- `$_eventPrefix` names the events the model dispatches, such as `vendor_module_item_save_after`. Observers get the
  model under `data_object` and under the name in `$_eventObject`, which is `object` unless you set it.
  [Events and observers](/docs/{{version}}/events) lists the events.

## Resource model and collection

`Model/ResourceModel/Item.php` maps the model to the table and its primary key:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\ResourceModel;

use Magento\Framework\Model\ResourceModel\Db\AbstractDb;

class Item extends AbstractDb
{
    protected function _construct(): void
    {
        $this->_init('vendor_module_item', 'item_id');
    }
}
```

`Model/ResourceModel/Item/Collection.php` connects the model and the resource model:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\ResourceModel\Item;

use Magento\Framework\Model\ResourceModel\Db\Collection\AbstractCollection;
use Vendor\Module\Model\Item;
use Vendor\Module\Model\ResourceModel\Item as ItemResource;

class Collection extends AbstractCollection
{
    /**
     * @var string
     */
    protected $_idFieldName = 'item_id';

    /**
     * @var string
     */
    protected $_eventPrefix = 'vendor_module_item_collection';

    /**
     * @var string
     */
    protected $_eventObject = 'item_collection';

    protected function _construct(): void
    {
        $this->_init(Item::class, ItemResource::class);
    }

    public function toOptionArray(): array
    {
        return $this->_toOptionArray('item_id', 'title');
    }
}
```

- `$_idFieldName` is the primary key column. `toOptionArray()` and `toOptionHash()` take the option values from it;
  without it, every value is empty. They take the labels from a column `name`, so a table without one overrides
  `toOptionArray()` as above. The result, such as `[['value' => 1, 'label' => 'Test item'], ...]`, can serve as the
  options of a select field in an Admin form.
- With `$_eventPrefix` and `$_eventObject` both set, loading the collection dispatches
  `vendor_module_item_collection_load_before` and `vendor_module_item_collection_load_after`, and observers get the
  collection under the key `item_collection`. Without them, only the generic `core_collection_abstract_load_before` and
  `core_collection_abstract_load_after` events run. Use a prefix that differs from the model's, as core does with
  `cms_page` and `cms_page_collection`.

To load columns of another table with every item, join it in `_initSelect()`. Add this method to the collection to
read the store code:

```php
protected function _initSelect(): self
{
    parent::_initSelect();
    $this->getSelect()->joinLeft(
        ['store' => $this->getTable('store')],
        'main_table.store_id = store.store_id',
        ['store_code' => 'code']
    );
    $this->addFilterToMap('store_id', 'main_table.store_id');
    $this->addFilterToMap('is_active', 'main_table.is_active');

    return $this;
}
```

Every item then has the value in `getData('store_code')`. The `store` table also has the columns `store_id` and
`is_active`, so without `addFilterToMap()`, `addFieldToFilter('is_active', 1)` fails with SQL error 1052, "Column
'is_active' in WHERE is ambiguous". The map makes the filter use the column of `main_table`, the alias of the
collection's own table.

The model methods `$item->load()` and `$item->save()` are deprecated. Load, save and delete with the resource model
(`$itemResource->load($item, $itemId)`, `save($item)`, `delete($item)`) inside your module, and give other code
the repository. [Database access and ORM](/docs/{{version}}/database-access-and-orm) shows how to filter
collections and use search criteria.

## Dates, prices and JSON columns

The database returns every value as a string, whatever the column type, and the model keeps it as it comes. A value
you set keeps its PHP type until the model is loaded again. So convert in the getter, and declare the type the value
means:

| Column type | Value after a load | Getter |
|-------------|--------------------|--------|
| `int`, `smallint`, `boolean` | `"1"` | `int` or `bool`, cast as in `getItemId()` and `isActive()` |
| `decimal` | `"19.990000"` | `float`, cast as for integers; core's `ProductInterface::getPrice()` returns `float` too |
| `date` | `"2026-12-10"` | `?string` |
| `timestamp`, `datetime` | `"2026-12-10 11:02:26"`, in UTC | `?string`, converted only for display |
| `json` | `"{"color":"red"}"` | `array`, decoded by the resource model |

Mage-OS sets the time zone of the database connection to UTC, so `timestamp` columns are read and written in UTC.
For display, convert the value to the store's time zone with `Magento\Framework\Stdlib\DateTime\TimezoneInterface`:
`$this->timezone->formatDateTime($item->getData('created_at'), \IntlDateFormatter::MEDIUM, \IntlDateFormatter::SHORT)`
returns "Dec 10, 2026, 12:02 PM" for 11:02 UTC in a store set to Europe/Berlin. A column that the database fills
with its default, such as `created_at`, stays `null` in a new model after `save()`, because the model isn't read
again. Load it again if you need the value.

For a `json` column, such as an `options` column added to the table, list the column in `$_serializableFields` of
the resource model. `save()` then stores the array as JSON, and `load()` and `save()` turn it back into an array.
`Model/ResourceModel/Item.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\ResourceModel;

use Magento\Framework\Model\ResourceModel\Db\AbstractDb;

class Item extends AbstractDb
{
    /**
     * @var array
     */
    protected $_serializableFields = ['options' => [[], []]];

    protected function _construct(): void
    {
        $this->_init('vendor_module_item', 'item_id');
    }
}
```

The first value is stored when the field is empty, the second is set when the stored value is empty. The getter of the
model returns `$this->getData('options') ?? []`. Collections don't decode these fields; add this method to the
collection to decode them for every loaded item:

```php
protected function _afterLoad(): self
{
    foreach ($this->_items as $item) {
        $this->getResource()->unserializeFields($item);
    }

    return parent::_afterLoad();
}
```

## Load and save hooks

The resource model calls these methods of the model, so logic you put in them also runs when you save through the
resource model or the repository. Call the parent method when you override one, because it dispatches the model
events:

| Model method | Called by |
|--------------|-----------|
| `beforeLoad()`, `afterLoad()` | The resource model's `load()`. Models loaded by a collection don't run them. |
| `validateBeforeSave()`, `beforeSave()` | The resource model's `save()`, before the row is written |
| `afterSave()` | The resource model's `save()`, after the row is written, inside the transaction |
| `afterCommitCallback()` | After the transaction of `save()` is committed |
| `beforeDelete()`, `afterDelete()`, `afterDeleteCommit()` | The resource model's `delete()` |

When `hasDataChanges()` is `false`, `save()` writes nothing and calls none of the save hooks. After a load,
`getOrigData('title')` returns the value as it was read, and `dataHasChangedFor('title')` compares it with the
current value. `afterSave()` and `afterDelete()` also dispatch `clean_cache_by_tags`, which removes the cached pages of
a model that implements `IdentityInterface`; see [Cache management](/docs/{{version}}/cache-management).

## Add extension attributes

Extension attributes let other modules add fields to your data interface without changing it. To support them,
the interface in `Api/Data/ItemInterface.php` extends `Magento\Framework\Api\ExtensibleDataInterface` and gets two
more methods. Mage-OS generates `ItemExtensionInterface` and its implementation from the interface name, so these files
don't exist in your module. The changes to the interface:

```php
use Magento\Framework\Api\ExtensibleDataInterface;

/**
 * An item of Vendor_Module.
 *
 * @api
 */
interface ItemInterface extends ExtensibleDataInterface
{
    // The constants, getters and setters from above

    /**
     * @return \Vendor\Module\Api\Data\ItemExtensionInterface|null
     */
    public function getExtensionAttributes(): ?ItemExtensionInterface;

    /**
     * @param \Vendor\Module\Api\Data\ItemExtensionInterface $extensionAttributes
     * @return $this
     */
    public function setExtensionAttributes(ItemExtensionInterface $extensionAttributes): self;
}
```

The model in `Model/Item.php` extends `AbstractExtensibleModel` instead of `AbstractModel`. Its
`_getExtensionAttributes()` creates an empty extension object on first use. The changes to the model:

```php
use Magento\Framework\Model\AbstractExtensibleModel;
use Vendor\Module\Api\Data\ItemExtensionInterface;
use Vendor\Module\Api\Data\ItemInterface;
use Vendor\Module\Model\ResourceModel\Item as ItemResource;

class Item extends AbstractExtensibleModel implements ItemInterface
{
    // $_eventPrefix, _construct(), the getters and the setters from above

    public function getExtensionAttributes(): ?ItemExtensionInterface
    {
        return $this->_getExtensionAttributes();
    }

    public function setExtensionAttributes(ItemExtensionInterface $extensionAttributes): self
    {
        return $this->_setExtensionAttributes($extensionAttributes);
    }
}
```

A module then declares its fields in `etc/extension_attributes.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Api/etc/extension_attributes.xsd">
    <extension_attributes for="Vendor\Module\Api\Data\ItemInterface">
        <attribute code="stock_note" type="string"/>
    </extension_attributes>
</config>
```

The generated interface now has `getStockNote()` and `setStockNote()`. Mage-OS doesn't load or save extension
attributes for you: the module that declares one fills it and stores it itself, usually with plugins on the
repository. After a change to `extension_attributes.xml`, delete `generated/code/Vendor/Module/` and run
`bin/magento cache:flush`. See [extension_attributes.xml](/docs/{{version}}/extension_attributes_xml).

### Custom attributes

`AbstractExtensibleModel` adds two things to `AbstractModel`. Its constructor also takes a
`Magento\Framework\Api\ExtensionAttributesFactory` and a `Magento\Framework\Api\AttributeValueFactory`, so a model
with a constructor of its own must accept both and pass them on. And it implements
`Magento\Framework\Api\CustomAttributesDataInterface` with `getCustomAttributes()`, `getCustomAttribute()` and
`setCustomAttribute()`.

Custom attributes are the EAV attributes that merchants add in the Admin to products, categories, customers and
addresses. The data interfaces of these entities extend `CustomAttributesDataInterface`, and the web API lists the
values under `custom_attributes`. The model learns the attribute codes from `getCustomAttributesCodes()`, which returns
an empty list unless the model overrides it, as the EAV models do. On a model of a flat table such as
`vendor_module_item`, `setCustomAttribute('stock_note', ...)` does nothing and `getCustomAttribute('stock_note')`
returns `null`. Use extension attributes for your own entities.

## Data objects without a table

Not every data interface is a table row. For values that are only passed around, such as the request or response
of a web API, implement the data interface on `Magento\Framework\Api\AbstractSimpleObject` instead of a model. It has
no resource model and no events: `setData()` stores a value and `_get()` reads it, or returns `null` if it isn't set.

`Api/Data/ImportResultInterface.php` describes the result of an import:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Api\Data;

/**
 * The result of an item import.
 *
 * @api
 */
interface ImportResultInterface
{
    public const CREATED = 'created';
    public const ERRORS = 'errors';

    /**
     * @return int
     */
    public function getCreated(): int;

    /**
     * @param int $created
     * @return $this
     */
    public function setCreated(int $created): self;

    /**
     * @return string[]
     */
    public function getErrors(): array;

    /**
     * @param string[] $errors
     * @return $this
     */
    public function setErrors(array $errors): self;
}
```

`Model/ImportResult.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\Api\AbstractSimpleObject;
use Vendor\Module\Api\Data\ImportResultInterface;

class ImportResult extends AbstractSimpleObject implements ImportResultInterface
{
    public function getCreated(): int
    {
        return (int)$this->_get(self::CREATED);
    }

    public function setCreated(int $created): self
    {
        return $this->setData(self::CREATED, $created);
    }

    public function getErrors(): array
    {
        return $this->_get(self::ERRORS) ?? [];
    }

    public function setErrors(array $errors): self
    {
        return $this->setData(self::ERRORS, $errors);
    }
}
```

Add the preference to `etc/di.xml`:

```xml
<preference for="Vendor\Module\Api\Data\ImportResultInterface" type="Vendor\Module\Model\ImportResult"/>
```

Code that returns a result creates it with the generated `Vendor\Module\Api\Data\ImportResultInterfaceFactory`:

```php
$result = $this->importResultFactory->create();
$result->setCreated(2)->setErrors(['Line 3: the SKU is empty.']);
```

## Convert between arrays and data objects

`Magento\Framework\Reflection\DataObjectProcessor::buildOutputDataArray()` turns a data object into an array, the
way the web API builds its responses. It calls the getters of the interface you name and derives the keys from the
getter names:

```php
$data = $this->dataObjectProcessor->buildOutputDataArray($item, ItemInterface::class);
```

```text
['item_id' => 1, 'sku' => 'TEST-001', 'title' => 'Test item', 'active' => true]
```

The keys are field names, not column names: `isActive()` becomes `active`, and a column without a getter in the
interface, such as `price`, is missing. Extension attributes that are set appear under `extension_attributes`. For the
column names and values, use `$item->getData()`. The import result above becomes
`['created' => 2, 'errors' => ['Line 3: the SKU is empty.']]`.

`Magento\Framework\Api\DataObjectHelper::populateWithArray()` fills a data object from an array. It treats models
differently from other data objects. For a model, it copies each scalar value whose key matches a setter straight into
the model's data, without calling the setter, so the keys must be column names:

```php
$item = $this->itemFactory->create();
$this->dataObjectHelper->populateWithArray(
    $item,
    ['sku' => 'TEST-010', 'title' => 'Copy', 'is_active' => false],
    ItemInterface::class
);
```

With the key `active` from `buildOutputDataArray()` instead, the value lands under `active`: `isActive()` returns
`false`, but the resource model ignores the key, and the row is saved with the column default, active. Keys that match
no setter are dropped. For other data objects, such as `ImportResult`, `populateWithArray()` calls the setters, and
`['created' => 5, 'errors' => ['a', 'b']]` fills both fields.

## Related pages

- [Service contracts](/docs/{{version}}/service-contracts)
- [Database access and ORM](/docs/{{version}}/database-access-and-orm)
- [db_schema.xml](/docs/{{version}}/db_schema_xml)
- [extension_attributes.xml](/docs/{{version}}/extension_attributes_xml)
- [di.xml](/docs/{{version}}/di_xml)
