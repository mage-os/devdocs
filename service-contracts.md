---
description: Define a Mage-OS service contract with data, repository and management interfaces, their implementations and the di.xml preferences.
keywords: Mage-OS service contracts, @api, repository interface, management interface, data interface, di.xml preference, SearchCriteriaInterface, SearchResultsInterface, deleteById, dev:di:info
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
[Database access and ORM](/docs/{{version}}/database-access-and-orm). Everything on this page was run on Mage-OS 4.0.0;
Mage-OS 4.1.0 and 4.2.0 don't change the code it uses.

## Data interface

`Api/Data/ItemInterface.php` describes one item, marked `@api`: a constant per database column and a getter and a setter
per field. [Data interfaces and models](/docs/{{version}}/data-interfaces-and-models#content-data-interface) shows the
whole interface.

The model `Vendor\Module\Model\Item` implements it. See
[Data interfaces and models](/docs/{{version}}/data-interfaces-and-models) for the model, the resource model and the
collection.

## Repository interface

`Api/ItemRepositoryInterface.php` loads, saves, deletes and searches items. `getList()` takes the standard
`Magento\Framework\Api\SearchCriteriaInterface` and returns the module's own search results interface:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Api;

use Magento\Framework\Api\SearchCriteriaInterface;
use Vendor\Module\Api\Data\ItemInterface;
use Vendor\Module\Api\Data\ItemSearchResultsInterface;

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
     * @param int $itemId
     * @return void
     * @throws \Magento\Framework\Exception\NoSuchEntityException
     * @throws \Magento\Framework\Exception\CouldNotDeleteException
     */
    public function deleteById(int $itemId): void;

    /**
     * @param \Magento\Framework\Api\SearchCriteriaInterface $searchCriteria
     * @return \Vendor\Module\Api\Data\ItemSearchResultsInterface
     */
    public function getList(SearchCriteriaInterface $searchCriteria): ItemSearchResultsInterface;
}
```

`deleteById()` lets callers delete an item they know only by its ID, such as a REST client with
`DELETE /V1/vendor-module/items/:itemId`, as core repositories like `Magento\Cms\Api\BlockRepositoryInterface` do.

`Api/Data/ItemSearchResultsInterface.php` extends `Magento\Framework\Api\SearchResultsInterface` and documents the
item type in the docblocks of `getItems()` and `setItems()`. Declare it from the start: the generic interface only
documents `\Magento\Framework\Api\ExtensibleDataInterface[]`, so the web API would return every item as an empty
array, and changing the return type of `getList()` later breaks the published `@api` signature.

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Api\Data;

use Magento\Framework\Api\SearchResultsInterface;

/**
 * Items found by ItemRepositoryInterface::getList().
 *
 * @api
 */
interface ItemSearchResultsInterface extends SearchResultsInterface
{
    /**
     * @return \Vendor\Module\Api\Data\ItemInterface[]
     */
    public function getItems();

    /**
     * @param \Vendor\Module\Api\Data\ItemInterface[] $items
     * @return $this
     */
    public function setItems(array $items);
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
use Magento\Framework\Exception\CouldNotDeleteException;
use Magento\Framework\Exception\CouldNotSaveException;
use Magento\Framework\Exception\NoSuchEntityException;
use Vendor\Module\Api\Data\ItemInterface;
use Vendor\Module\Api\Data\ItemSearchResultsInterface;
use Vendor\Module\Api\Data\ItemSearchResultsInterfaceFactory;
use Vendor\Module\Api\ItemRepositoryInterface;
use Vendor\Module\Model\ResourceModel\Item as ItemResource;
use Vendor\Module\Model\ResourceModel\Item\CollectionFactory;

class ItemRepository implements ItemRepositoryInterface
{
    /**
     * @var ItemInterface[]
     */
    private array $instances = [];

    public function __construct(
        private readonly ItemFactory $itemFactory,
        private readonly ItemResource $itemResource,
        private readonly CollectionFactory $collectionFactory,
        private readonly CollectionProcessorInterface $collectionProcessor,
        private readonly ItemSearchResultsInterfaceFactory $searchResultsFactory
    ) {
    }

    public function getById(int $itemId): ItemInterface
    {
        if (!isset($this->instances[$itemId])) {
            $item = $this->itemFactory->create();
            $this->itemResource->load($item, $itemId);
            if ($item->getItemId() === null) {
                throw new NoSuchEntityException(__('The item with ID "%1" doesn\'t exist.', $itemId));
            }
            $this->instances[$itemId] = $item;
        }

        return $this->instances[$itemId];
    }

    public function save(ItemInterface $item): ItemInterface
    {
        try {
            $this->itemResource->save($item);
        } catch (\Exception $e) {
            throw new CouldNotSaveException(__('Could not save the item: %1', $e->getMessage()), $e);
        }
        unset($this->instances[$item->getItemId()]);

        return $item;
    }

    public function delete(ItemInterface $item): void
    {
        try {
            $this->itemResource->delete($item);
        } catch (\Exception $e) {
            throw new CouldNotDeleteException(__('Could not delete the item: %1', $e->getMessage()), $e);
        }
        unset($this->instances[$item->getItemId()]);
    }

    public function deleteById(int $itemId): void
    {
        $this->delete($this->getById($itemId));
    }

    public function getList(SearchCriteriaInterface $searchCriteria): ItemSearchResultsInterface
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

`getById()` keeps the items it loaded in `$instances`: a second call with the same ID returns the same object without
a query, as `Magento\Catalog\Model\ProductRepository` does for products. `save()` and `delete()` remove the item from
it, so the next `getById()` reads the row again. The repository is a shared instance, so the cache lasts as long as the
PHP process: a queue consumer that runs for hours keeps returning an item as it first loaded it, even after another
process has changed the row. Leave the cache out if that matters for your entity.

`ItemFactory`, `CollectionFactory` and `ItemSearchResultsInterfaceFactory` don't need files: Mage-OS generates them.
The search results class needs no code of its own. `Model/ItemSearchResults.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\Api\SearchResults;
use Vendor\Module\Api\Data\ItemSearchResultsInterface;

class ItemSearchResults extends SearchResults implements ItemSearchResultsInterface
{
}
```

Core maps its search results interfaces to `Magento\Framework\Api\SearchResults` itself. That fails here with a
`TypeError`, because `getList()` declares a native return type;
[Add a list endpoint](/docs/{{version}}/create-a-web-api-endpoint#content-add-a-list-endpoint) shows the error.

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
    <preference for="Vendor\Module\Api\Data\ItemSearchResultsInterface" type="Vendor\Module\Model\ItemSearchResults"/>
    <preference for="Vendor\Module\Api\ItemRepositoryInterface" type="Vendor\Module\Model\ItemRepository"/>
    <preference for="Vendor\Module\Api\ItemManagementInterface" type="Vendor\Module\Model\ItemManagement"/>
</config>
```

Run `bin/magento cache:flush` after you change `di.xml`. See [di.xml](/docs/{{version}}/di_xml).

## Check the wiring

`bin/magento dev:di:info` shows the class the object manager creates for an interface, its constructor parameters and
its plugins:

```bash
bin/magento dev:di:info "Vendor\Module\Api\ItemRepositoryInterface"
```

```text
DI configuration for the class Vendor\Module\Api\ItemRepositoryInterface in the GLOBAL area

Preference: Vendor\Module\Model\ItemRepository

Constructor Parameters:
+----------------------+-------------------------------------------------------------------+------------------+
| Name                 | Requested Type                                                    | Configured Value |
+----------------------+-------------------------------------------------------------------+------------------+
| itemFactory          | Vendor\Module\Model\ItemFactory                                   |                  |
| itemResource         | Vendor\Module\Model\ResourceModel\Item                            |                  |
| collectionFactory    | Vendor\Module\Model\ResourceModel\Item\CollectionFactory          |                  |
| collectionProcessor  | Magento\Framework\Api\SearchCriteria\CollectionProcessorInterface |                  |
| searchResultsFactory | Vendor\Module\Api\Data\ItemSearchResultsInterfaceFactory          |                  |
+----------------------+-------------------------------------------------------------------+------------------+
```

Run it for each interface in `di.xml`. If `Preference:` names the interface itself, the preference is missing or
the cache is stale: code that asks for the interface then fails with
`Cannot instantiate interface Vendor\Module\Api\Data\ItemSearchResultsInterface`. An area code after the class name,
such as `webapi_rest`, shows the configuration of that area, including its `etc/<area>/di.xml` files. See
[Inspect the configuration](/docs/{{version}}/dependency-injection-in-practice#content-inspect-the-configuration).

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

To publish a method over REST or SOAP, map a URL to it in `etc/webapi.xml` and protect it with an ACL resource.
[Create a web API endpoint](/docs/{{version}}/create-a-web-api-endpoint) builds the routes, including
[a list endpoint](/docs/{{version}}/create-a-web-api-endpoint#content-add-a-list-endpoint) for `getList()`. See also
[webapi.xml](/docs/{{version}}/webapi_xml) and [REST APIs](/docs/{{version}}/rest-apis).

## Related pages

- [Data interfaces and models](/docs/{{version}}/data-interfaces-and-models)
- [Database access and ORM](/docs/{{version}}/database-access-and-orm)
- [Architectural overview](/docs/{{version}}/overview-of-the-architectural-components)
- [di.xml](/docs/{{version}}/di_xml)
- [Web API overview](/docs/{{version}}/web-api-overview)
