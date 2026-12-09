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
[Service contracts](/docs/{{version}}/service-contracts).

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
    protected function _construct(): void
    {
        $this->_init(Item::class, ItemResource::class);
    }
}
```

The model methods `$item->load()` and `$item->save()` are deprecated. Load, save and delete with the resource model
(`$itemResource->load($item, $itemId)`, `save($item)`, `delete($item)`) inside your module, and give other code
the repository. [Database access and ORM](/docs/{{version}}/database-access-and-orm) shows how to filter
collections and use search criteria.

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

## Data objects without a table

Not every data interface is a table row. For values that are only passed around, such as the request or response
of a web API, implement the data interface on `Magento\Framework\Api\AbstractSimpleObject` instead of a model. It
stores the values with `_get()` and `setData()` and has no resource model.

## Related pages

- [Service contracts](/docs/{{version}}/service-contracts)
- [Database access and ORM](/docs/{{version}}/database-access-and-orm)
- [db_schema.xml](/docs/{{version}}/db_schema_xml)
- [extension_attributes.xml](/docs/{{version}}/extension_attributes_xml)
- [di.xml](/docs/{{version}}/di_xml)
