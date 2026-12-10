---
description: Define a Mage-OS service contract with data, repository and management interfaces, their implementations and the di.xml preferences.
keywords: Mage-OS service contracts, @api, repository interface, management interface, data interface, di.xml preference, SearchCriteriaInterface, SearchResultsInterface
---

# Service contracts

[TOC]

A service contract is the public PHP API of a module: a set of interfaces that other modules, controllers, and the
REST, SOAP and GraphQL APIs call instead of the module's classes. The classes behind the interfaces can change; the
interfaces stay stable. Core modules work the same way: you load products through
`Magento\Catalog\Api\ProductRepositoryInterface`, not through the product model.

A service contract has three kinds of interfaces, each marked `@api`:

| Interface | Location | Purpose | Core example |
|-----------|----------|---------|--------------|
| Data interface | `Api/Data/` | Getters and setters of one entity | `Magento\Catalog\Api\Data\ProductInterface` |
| Repository interface | `Api/` | Load, save, delete and search entities | `Magento\Customer\Api\CustomerRepositoryInterface` |
| Management interface | `Api/` | Business operations that aren't simple saving and loading | `Magento\Quote\Api\CartManagementInterface` |

Some core modules split a repository into one interface per operation, each with a single `execute()` method, for
example `Magento\InventoryApi\Api\SourceItemsSaveInterface` of the `Magento_Inventory*` modules. They follow the same
rules.

Every interface needs an implementation and a `<preference>` in `etc/di.xml` that maps the interface to it. Matching
namespaces or file names are not enough: without the preference, PHP fails with `Cannot instantiate interface`.

The example on this page builds the service contract for the `vendor_module_item` table of
[Database access and ORM](/docs/{{version}}/database-access-and-orm).

## Data interface

`Api/Data/ItemInterface.php` describes one item, marked `@api`: a constant per database column and a getter and a setter
per field. [Data interfaces and models](/docs/{{version}}/data-interfaces-and-models#content-data-interface) shows the
whole interface.

The model `Vendor\Module\Model\Item` implements it. See
[Data interfaces and models](/docs/{{version}}/data-interfaces-and-models) for the model, the resource model and the
collection.

## Repository interface

`Api/ItemRepositoryInterface.php` loads, saves, deletes and searches items. `getList()` takes the standard
`Magento\Framework\Api\SearchCriteriaInterface` and returns a `Magento\Framework\Api\SearchResultsInterface`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Api;

use Magento\Framework\Api\SearchCriteriaInterface;
use Magento\Framework\Api\SearchResultsInterface;
use Vendor\Module\Api\Data\ItemInterface;

/**
 * Load, save, delete and search items.
 *
 * @api
 */
interface ItemRepositoryInterface
{
    /**
     * @param int $itemId
     * @return \Vendor\Module\Api\Data\ItemInterface
     * @throws \Magento\Framework\Exception\NoSuchEntityException
     */
    public function getById(int $itemId): ItemInterface;

    /**
     * @param \Vendor\Module\Api\Data\ItemInterface $item
     * @return \Vendor\Module\Api\Data\ItemInterface
     * @throws \Magento\Framework\Exception\CouldNotSaveException
     */
    public function save(ItemInterface $item): ItemInterface;

    /**
     * @param \Vendor\Module\Api\Data\ItemInterface $item
     * @return void
     * @throws \Magento\Framework\Exception\CouldNotDeleteException
     */
    public function delete(ItemInterface $item): void;

    /**
     * @param \Magento\Framework\Api\SearchCriteriaInterface $searchCriteria
     * @return \Magento\Framework\Api\SearchResultsInterface
     */
    public function getList(SearchCriteriaInterface $searchCriteria): SearchResultsInterface;
}
```

## Management interface

Operations with business rules go into a management interface. `Api/ItemManagementInterface.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Api;

use Vendor\Module\Api\Data\ItemInterface;

/**
 * Business operations on items.
 *
 * @api
 */
interface ItemManagementInterface
{
    /**
     * Deactivate an item, so that it's no longer shown.
     *
     * @param int $itemId
     * @return \Vendor\Module\Api\Data\ItemInterface
     * @throws \Magento\Framework\Exception\NoSuchEntityException
     * @throws \Magento\Framework\Exception\CouldNotSaveException
     */
    public function deactivate(int $itemId): ItemInterface;
}
```

## Implementations

`Model/ItemRepository.php` implements the repository with the resource model and the collection.
`CollectionProcessorInterface` applies the filters, sort orders and paging of the search criteria to the
collection:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\Api\SearchCriteria\CollectionProcessorInterface;
use Magento\Framework\Api\SearchCriteriaInterface;
use Magento\Framework\Api\SearchResultsInterface;
use Magento\Framework\Api\SearchResultsInterfaceFactory;
use Magento\Framework\Exception\CouldNotDeleteException;
use Magento\Framework\Exception\CouldNotSaveException;
use Magento\Framework\Exception\NoSuchEntityException;
use Vendor\Module\Api\Data\ItemInterface;
use Vendor\Module\Api\ItemRepositoryInterface;
use Vendor\Module\Model\ResourceModel\Item as ItemResource;
use Vendor\Module\Model\ResourceModel\Item\CollectionFactory;

class ItemRepository implements ItemRepositoryInterface
{
    public function __construct(
        private readonly ItemFactory $itemFactory,
        private readonly ItemResource $itemResource,
        private readonly CollectionFactory $collectionFactory,
        private readonly CollectionProcessorInterface $collectionProcessor,
        private readonly SearchResultsInterfaceFactory $searchResultsFactory
    ) {
    }

    public function getById(int $itemId): ItemInterface
    {
        $item = $this->itemFactory->create();
        $this->itemResource->load($item, $itemId);
        if ($item->getItemId() === null) {
            throw new NoSuchEntityException(__('The item with ID "%1" doesn\'t exist.', $itemId));
        }

        return $item;
    }

    public function save(ItemInterface $item): ItemInterface
    {
        try {
            $this->itemResource->save($item);
        } catch (\Exception $e) {
            throw new CouldNotSaveException(__('Could not save the item: %1', $e->getMessage()), $e);
        }

        return $item;
    }

    public function delete(ItemInterface $item): void
    {
        try {
            $this->itemResource->delete($item);
        } catch (\Exception $e) {
            throw new CouldNotDeleteException(__('Could not delete the item: %1', $e->getMessage()), $e);
        }
    }

    public function getList(SearchCriteriaInterface $searchCriteria): SearchResultsInterface
    {
        $collection = $this->collectionFactory->create();
        $this->collectionProcessor->process($searchCriteria, $collection);

        $searchResults = $this->searchResultsFactory->create();
        $searchResults->setSearchCriteria($searchCriteria);
        $searchResults->setItems($collection->getItems());
        $searchResults->setTotalCount($collection->getSize());

        return $searchResults;
    }
}
```

`ItemFactory`, `CollectionFactory` and `SearchResultsInterfaceFactory` don't need files: Mage-OS generates them.

`ItemResource::save()` and `delete()` take a `Magento\Framework\Model\AbstractModel`, not an `ItemInterface`. The
repository works because the preference in `etc/di.xml` makes every `ItemInterface` an `Item` model. Static analysis
reports the call, and any other implementation of the interface fails with a `TypeError`.

`Model/ItemManagement.php` uses the repository, not the resource model, so plugins on the repository run for it
too:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Vendor\Module\Api\Data\ItemInterface;
use Vendor\Module\Api\ItemManagementInterface;
use Vendor\Module\Api\ItemRepositoryInterface;

class ItemManagement implements ItemManagementInterface
{
    public function __construct(
        private readonly ItemRepositoryInterface $itemRepository
    ) {
    }

    public function deactivate(int $itemId): ItemInterface
    {
        $item = $this->itemRepository->getById($itemId);
        $item->setIsActive(false);

        return $this->itemRepository->save($item);
    }
}
```

## Map the interfaces in di.xml

`etc/di.xml` tells the object manager which class to create for each interface:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <preference for="Vendor\Module\Api\Data\ItemInterface" type="Vendor\Module\Model\Item"/>
    <preference for="Vendor\Module\Api\ItemRepositoryInterface" type="Vendor\Module\Model\ItemRepository"/>
    <preference for="Vendor\Module\Api\ItemManagementInterface" type="Vendor\Module\Model\ItemManagement"/>
</config>
```

Run `bin/magento cache:flush` after you change `di.xml`. See [di.xml](/docs/{{version}}/di_xml).

## Use a service contract

Inject the interface, never the implementation. To search, build the criteria with
`Magento\Framework\Api\SearchCriteriaBuilder`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\Api\SearchCriteriaBuilder;
use Vendor\Module\Api\Data\ItemInterface;
use Vendor\Module\Api\ItemRepositoryInterface;

class ActiveItemProvider
{
    public function __construct(
        private readonly ItemRepositoryInterface $itemRepository,
        private readonly SearchCriteriaBuilder $searchCriteriaBuilder
    ) {
    }

    /**
     * @return ItemInterface[]
     */
    public function getActiveItems(): array
    {
        $searchCriteria = $this->searchCriteriaBuilder
            ->addFilter(ItemInterface::IS_ACTIVE, 1)
            ->setPageSize(100)
            ->create();

        return $this->itemRepository->getList($searchCriteria)->getItems();
    }
}
```

To create an item, inject `Vendor\Module\Api\Data\ItemInterfaceFactory`, call `create()`, set the fields and pass the
object to `ItemRepositoryInterface::save()`. Code outside the module doesn't use the model's `ItemFactory`.

Core entities work the same way, for example with `Magento\Catalog\Api\ProductRepositoryInterface`,
`Magento\Customer\Api\CustomerRepositoryInterface` and `Magento\Sales\Api\OrderRepositoryInterface`.
[Database access and ORM](/docs/{{version}}/database-access-and-orm) covers filter groups, condition types and
sort orders.

## Extend a service contract

You extend service contracts of other modules without replacing them:

- **Plugins** on the interface run for its implementation, for example
  `<type name="Magento\Catalog\Api\ProductRepositoryInterface">` with a `<plugin>` in `di.xml`. See
  [Plugins](/docs/{{version}}/plugins).
- **Extension attributes** add fields to a data interface. The interface must extend `ExtensibleDataInterface` and
  have `getExtensionAttributes()` and `setExtensionAttributes()`;
  [Add extension attributes](/docs/{{version}}/data-interfaces-and-models#content-add-extension-attributes) shows the
  changes for `ItemInterface`. See [extension_attributes.xml](/docs/{{version}}/extension_attributes_xml).
- **Preferences** replace the implementation. Use them as a last resort: only one module can replace a type.

## Rules

- Mark each interface with `@api`. Other modules will depend on it, so don't change the signature of an existing
  method; add a new method or interface instead.
- Use data interfaces, scalar types and arrays in signatures, not models.
- Write a complete docblock for every method: `@param`, `@return` and `@throws`, with fully qualified class names
  and typed arrays such as `\Vendor\Module\Api\Data\ItemInterface[]`. The web API reads the types from these
  docblocks.
- Signal errors with the exceptions from `Magento\Framework\Exception`: `InputException` for invalid input,
  `NoSuchEntityException` for an ID that doesn't exist, `CouldNotSaveException` and `CouldNotDeleteException` when
  storing fails. The resource model throws `AlreadyExistsException` when a save breaks a unique key. The web API turns
  these exceptions into error responses.
- Other modules go through the repository. Inside your own module, bulk reads and writes, such as an import, can use
  the collection or `ResourceConnection` instead; [Database access and ORM](/docs/{{version}}/database-access-and-orm)
  says which level fits.

To publish a method over REST or SOAP, map a URL to it in `etc/webapi.xml`. For `getList()`, also declare a typed
results interface that extends `SearchResultsInterface` and documents `getItems()` with the item type, as
`Magento\Catalog\Api\Data\ProductSearchResultsInterface` does. `SearchResultsInterface` itself only documents
`\Magento\Framework\Api\ExtensibleDataInterface[]`, so REST returns every item as an empty array. Map the typed
interface to a class of its own that extends `Magento\Framework\Api\SearchResults`: with a native return type on
`getList()`, a preference to `SearchResults` itself fails with a `TypeError`.
[Add a list endpoint](/docs/{{version}}/create-a-web-api-endpoint#content-add-a-list-endpoint) shows the files. See
also [webapi.xml](/docs/{{version}}/webapi_xml) and [REST APIs](/docs/{{version}}/rest-apis).

## Related pages

- [Data interfaces and models](/docs/{{version}}/data-interfaces-and-models)
- [Database access and ORM](/docs/{{version}}/database-access-and-orm)
- [Architectural overview](/docs/{{version}}/overview-of-the-architectural-components)
- [di.xml](/docs/{{version}}/di_xml)
- [Web API overview](/docs/{{version}}/web-api-overview)
