---
description: Read and write data in Mage-OS with models, resource models, collections, repositories and search criteria, direct SQL, transactions and data patches.
keywords: Mage-OS, ORM, model, resource model, collection, repository, SearchCriteriaBuilder, FilterBuilder, ResourceConnection, insertOnDuplicate, insertArray, transaction, data patch
---

# Database access and ORM

[TOC]

Mage-OS code reaches the database in three ways. Pick the highest level that does the job:

| Use | For |
|-----|-----|
| Repositories (service contracts) | Entities of other modules (products, customers, orders) and the public API of your own entities. |
| Models, resource models and collections | The persistence layer of your own module, behind its repository. |
| `ResourceConnection` and SQL | Reports, bulk updates and lookups that would be slow through the ORM. |

The table structure itself is declared in `etc/db_schema.xml`, and fixed data goes into data patches (for EAV
attributes, see [Create attributes with data patches](/docs/{{version}}/create-attributes-with-data-patches)). Never use
the ObjectManager directly: inject what you need into the constructor, as
[Dependency injection in practice](/docs/{{version}}/dependency-injection-in-practice) shows.

## Declare the table

Copy the
[complete `vendor_module_item` schema](https://github.com/mage-os/devdocs/blob/74eb176d9e40985abbce5304ee2b840bb33d9ab6/db_schema_xml.md#example)
into `etc/db_schema.xml` in your `Vendor_Module` module. Its primary key is `item_id`. The unique key on `sku` and
`store_id` lets the data patch below update an existing item. Apply the schema to your development database, then
generate the whitelist there. See [db_schema.xml](/docs/{{version}}/db_schema_xml).

```bash
bin/magento setup:upgrade
bin/magento setup:db-declaration:generate-whitelist --module-name=Vendor_Module
```

## Model, resource model and collection

An entity needs four classes:

| File | Role |
|------|------|
| `Api/Data/ItemInterface.php` | Data interface: the getters and setters other code may rely on. |
| `Model/Item.php` | Model: holds the data of one row. |
| `Model/ResourceModel/Item.php` | Resource model: loads, saves and deletes rows of `vendor_module_item`. |
| `Model/ResourceModel/Item/Collection.php` | Collection: loads a filtered, sorted list of models. |

`Api/Data/ItemInterface.php` has a constant per column and a getter and a setter per field;
[Data interfaces and models](/docs/{{version}}/data-interfaces-and-models#content-data-interface) shows it.

`Model/Item.php` stores its values with `getData()` and `setData()` and names its resource model in
`_construct()`:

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

Create models and collections with their factories, `Vendor\Module\Model\ItemFactory` and
`Vendor\Module\Model\ResourceModel\Item\CollectionFactory`. You don't write these classes: Mage-OS generates them
in `generated/code/`, on first use or during `bin/magento setup:di:compile`. Inside your module, a collection reads
like this:

```php
$collection = $this->collectionFactory->create();
$collection->addFieldToFilter('is_active', 1)
    ->addFieldToFilter('sku', ['like' => 'SHIRT-%'])
    ->setOrder('title', 'ASC')
    ->setPageSize(50);

foreach ($collection as $item) {
    // $item is a Vendor\Module\Model\Item
}
```

- `addFieldToSelect(['item_id', 'sku'])` loads only these columns instead of all of them.
- `getSelect()` returns the `Magento\Framework\DB\Select` of the collection, for joins such as
  `$collection->getSelect()->join(['s' => $collection->getTable('store')], 'main_table.store_id = s.store_id', ['code'])`.
- `getSize()` runs a `COUNT` query and ignores the page size. `count()` loads the collection and counts the loaded
  items.
- `getFirstItem()` loads the collection and returns its first item, or a new empty model when there is none, never
  `null`.

> **Note**
> The model methods `$item->load()` and `$item->save()` are deprecated. Load, save and delete through the
> resource model (`$itemResource->load($item, $id)`, `save($item)`, `delete($item)`), and let other code use the
> repository below.

## What happens on a save or load

For the flat table above, `AbstractDb::save()` starts a transaction. For a changed item, the following steps
matter when you add validation or react to the write.

1. The model validates the item and runs `beforeSave()`. The parent method dispatches `model_save_before`
   and `vendor_module_item_save_before`.
2. The resource model runs `_beforeSave()`, checks constraints and writes the row. The generated item ID is
   now available on the model.
3. The resource model runs `_afterSave()` and the model runs `afterSave()`. The
   `vendor_module_item_save_after` event still runs inside the transaction.
4. After the outermost commit, `afterCommitCallback()` dispatches `vendor_module_item_save_commit_after`.

The prefix comes from `Item::$_eventPrefix`. The inherited `$_eventObject` is `object`, so an observer reads
the item with `$observer->getEvent()->getData('object')`. A call to `save()` without changes can skip the
write and its events. See [Events and observers](/docs/{{version}}/events#content-handle-repeated-saves).

Loading a single item through `ItemResource::load()` calls the resource's `_afterLoad()` and the model's
`afterLoad()`, which dispatches `vendor_module_item_load_after`. A collection loads rows together. Avoid
putting a query per item in a load hook. If you override a public lifecycle method, preserve its parent call.

## Read a large table in batches

For a fixed result set, use `setPageSize(500)` and `setCurPage($page)` on a fresh collection per page,
starting at 1. Sort by a unique key. If the work changes the filter, offset paging can skip rows. For example,
after disabling the first 500 active items, the next 500 active items are now on page one.

Instead, keep the last ID. The following code uses the same `CollectionFactory` as the repository below.
A new collection for each batch lets PHP release the previous models.

```php
$lastId = 0;
do {
    $items = $this->collectionFactory->create()
        ->addFieldToFilter('item_id', ['gt' => $lastId])
        ->addFieldToFilter('is_active', 1)
        ->setOrder('item_id', 'ASC')
        ->setPageSize(500)
        ->getItems();
    foreach ($items as $item) {
        // Process this item before advancing the cursor.
        $lastId = $item->getItemId();
    }
} while ($items !== []);
```

If the job must finish even while new items arrive, capture the highest ID at the start and add a second
condition `['lteq' => $highestId]`. For a resumable job, persist the cursor only after the batch succeeds.
Measure memory and run time with representative data before adjusting the batch size.

## Repository

The repository is the service contract of the entity: the only class other modules, controllers and web APIs
should call. `Api/ItemRepositoryInterface.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Api;

use Magento\Framework\Api\SearchCriteriaInterface;
use Magento\Framework\Api\SearchResultsInterface;
use Magento\Framework\Exception\CouldNotDeleteException;
use Magento\Framework\Exception\CouldNotSaveException;
use Magento\Framework\Exception\NoSuchEntityException;
use Vendor\Module\Api\Data\ItemInterface;

interface ItemRepositoryInterface
{
    /**
     * @throws NoSuchEntityException
     */
    public function getById(int $itemId): ItemInterface;

    /**
     * @throws CouldNotSaveException
     */
    public function save(ItemInterface $item): ItemInterface;

    /**
     * @throws CouldNotDeleteException
     */
    public function delete(ItemInterface $item): void;

    public function getList(SearchCriteriaInterface $searchCriteria): SearchResultsInterface;
}
```

`Model/ItemRepository.php` implements it with the resource model and the collection. `CollectionProcessorInterface`
applies the filters, sort orders and paging of the search criteria to the collection:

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

The resource model methods are typed `Magento\Framework\Model\AbstractModel`. Passing an `ItemInterface` works
because `Item` extends `AbstractModel`, but PHPStan reports it from level 5, which checks argument types.

`etc/di.xml` maps the interfaces to the classes:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <preference for="Vendor\Module\Api\Data\ItemInterface" type="Vendor\Module\Model\Item"/>
    <preference for="Vendor\Module\Api\ItemRepositoryInterface" type="Vendor\Module\Model\ItemRepository"/>
</config>
```

To expose the repository as a REST endpoint, the interfaces also need complete docblocks and a typed search
results interface with a class of its own; see
[Add a list endpoint](/docs/{{version}}/create-a-web-api-endpoint#content-add-a-list-endpoint).

### Search criteria

Build the query for `getList()` with `Magento\Framework\Api\SearchCriteriaBuilder`. Each `addFilter()` call adds
a filter group. Groups are combined with AND, and the filters inside one `addFilters()` group with OR.

```text diagram=filter-groups
SKU         addFilters(SHIRT-% OR HOODIE-%)   AND addFilter(is_active = 1)
SHIRT-A                  match                         keep
HOODIE-B                 match                         keep
SHIRT-C                  match                         drop (inactive)
MUG-D                    drop                          —
```

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\Api\FilterBuilder;
use Magento\Framework\Api\SearchCriteriaBuilder;
use Magento\Framework\Api\SortOrderBuilder;
use Vendor\Module\Api\Data\ItemInterface;
use Vendor\Module\Api\ItemRepositoryInterface;

class ActiveItemList
{
    public function __construct(
        private readonly ItemRepositoryInterface $itemRepository,
        private readonly SearchCriteriaBuilder $searchCriteriaBuilder,
        private readonly FilterBuilder $filterBuilder,
        private readonly SortOrderBuilder $sortOrderBuilder
    ) {
    }

    /**
     * Active shirts and hoodies, sorted by title
     *
     * @return ItemInterface[]
     */
    public function getItems(int $page = 1): array
    {
        $shirts = $this->filterBuilder->setField('sku')->setValue('SHIRT-%')->setConditionType('like')->create();
        $hoodies = $this->filterBuilder->setField('sku')->setValue('HOODIE-%')->setConditionType('like')->create();
        $byTitle = $this->sortOrderBuilder->setField('title')->setAscendingDirection()->create();

        $searchCriteria = $this->searchCriteriaBuilder
            ->addFilters([$shirts, $hoodies])
            ->addFilter('is_active', 1)
            ->addSortOrder($byTitle)
            ->setPageSize(20)
            ->setCurrentPage($page)
            ->create();

        return $this->itemRepository->getList($searchCriteria)->getItems();
    }
}
```

The condition type defaults to `eq`. Others include `neq`, `like`, `nlike`, `in`, `nin`, `gt`, `gteq`, `lt`,
`lteq`, `null`, `notnull` and `finset`.

### Products and other EAV entities

Core repositories take the same search criteria. Products are a good reason to use them: they're EAV entities, so
`catalog_product_entity` holds only `entity_id`, `attribute_set_id`, `type_id`, `sku`, `has_options`,
`required_options`, `created_at` and `updated_at`. Attributes such as `name` and `price` are rows in
`catalog_product_entity_varchar`, `catalog_product_entity_decimal` and the other value tables, one per attribute
and store view. `Magento\Catalog\Api\ProductRepositoryInterface` joins them for you:

```php
$searchCriteria = $this->searchCriteriaBuilder
    ->addFilter('type_id', 'simple')
    ->addFilter('price', 100, 'gt')
    ->setPageSize(50)
    ->create();

$rows = [];
foreach ($this->productRepository->getList($searchCriteria)->getItems() as $product) {
    $rows[] = [$product->getSku(), $product->getName(), (float)$product->getPrice()];
}
```

`getList()` loads complete product models with all their attributes (`addAttributeToSelect('*')`), so keep the page
size small. For exports of many products, page through the results or read the columns you need with SQL.

## Direct SQL with ResourceConnection

For queries the ORM can't express efficiently, inject `Magento\Framework\App\ResourceConnection`, get the
connection and build the query with `select()`. Two rules:

- Wrap table names in `getTableName()`, which adds the table prefix if the installation uses one.
- Never put values into the SQL string. Pass them as `?` placeholders in `where()`, which quotes them and expands
  arrays for `IN (?)`.

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\App\ResourceConnection;

class ProductIdLookup
{
    public function __construct(
        private readonly ResourceConnection $resourceConnection
    ) {
    }

    /**
     * @param string[] $skus
     * @return array<string, int> Product IDs keyed by SKU
     */
    public function getIdsBySkus(array $skus): array
    {
        $connection = $this->resourceConnection->getConnection();
        $select = $connection->select()
            ->from($this->resourceConnection->getTableName('catalog_product_entity'), ['sku', 'entity_id'])
            ->where('sku IN (?)', $skus);

        return array_map('intval', $connection->fetchPairs($select));
    }

    /**
     * @return array<string, int> Number of orders per status since $from (Y-m-d H:i:s, UTC)
     */
    public function countOrdersByStatus(string $from): array
    {
        $connection = $this->resourceConnection->getConnection();
        $select = $connection->select()
            ->from($this->resourceConnection->getTableName('sales_order'), ['status', 'orders' => 'COUNT(*)'])
            ->where('created_at >= ?', $from)
            ->group('status');

        return array_map('intval', $connection->fetchPairs($select));
    }
}
```

An empty array in `IN (?)` becomes `IN (NULL)`, which matches no row. The adapter
(`Magento\Framework\DB\Adapter\AdapterInterface`) fetches with `fetchAll()`, `fetchRow()`, `fetchCol()`,
`fetchPairs()` and `fetchOne()`, and writes with bound values too. The following fragments sit in a method of a class
like `ProductIdLookup`:

```php
$connection = $this->resourceConnection->getConnection();
$table = $this->resourceConnection->getTableName('vendor_module_item');

// Insert rows, or update title and price where the unique key (sku, store_id) already exists
$connection->insertOnDuplicate($table, [
    ['sku' => 'SHIRT-RED', 'store_id' => 0, 'title' => 'Red shirt', 'price' => 19.90],
    ['sku' => 'SHIRT-BLUE', 'store_id' => 0, 'title' => 'Blue shirt', 'price' => 19.90],
], ['title', 'price']);

$connection->update($table, ['is_active' => 0], ['sku LIKE ?' => 'HOODIE-%']);
$connection->delete($table, ['item_id IN (?)' => [12, 13]]);
```

> **Warning**
> SQL skips everything the ORM does: model events, plugins on repositories, and cache invalidation. Write only
> to your own tables this way. For core entities, use their repositories.

For an export that only needs column values, use `query()` and `fetch()` on a bounded query. This example
reads one batch. Repeat it with the updated `$lastId` until the batch is empty.

```php
$select = $connection->select()
    ->from($table, ['item_id', 'sku'])
    ->where('item_id > ?', $lastId)
    ->order('item_id ASC')
    ->limit(500);
$statement = $connection->query($select);
while ($row = $statement->fetch()) {
    // Write the row to the export.
    $lastId = (int) $row['item_id'];
}
```

`fetch()` avoids building a PHP array of all the rows, but the driver can still buffer the result.
The SQL limit bounds that buffer.

### Insert rows by column list

`insertArray()` takes the column names once and the rows as plain lists. Its fourth argument decides what happens to a
row whose unique key already exists:

```php
use Magento\Framework\DB\Adapter\AdapterInterface;

$connection->insertArray($table, ['sku', 'store_id', 'title', 'price'], [
    ['SHIRT-RED', 0, 'Red shirt', 17.90],
    ['SHIRT-BLUE', 0, 'Blue shirt', 19.90],
], AdapterInterface::INSERT_ON_DUPLICATE);
```

| Strategy | Existing row |
|----------|--------------|
| none | The call throws `Magento\Framework\DB\Adapter\DuplicateException` and inserts nothing. |
| `INSERT_ON_DUPLICATE` | All listed columns are updated. The row keeps its ID. |
| `INSERT_IGNORE` | The row is left as it is. |
| `REPLACE` | The row is deleted and inserted again with a new ID. Foreign keys with `onDelete="CASCADE"` delete its child rows. |

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, `insertArray()` ignores `INSERT_ON_DUPLICATE` and throws `DuplicateException`
> ([mageos-magento2#540](https://github.com/mage-os/mageos-magento2/issues/540)). Use `insertOnDuplicate()` instead,
> which also lets you choose the columns to update. The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/542) is unreleased.

Both methods return the number of affected rows. The database counts an updated row as two, so don't use the result as a
number of items.

## Transactions

Resource models already wrap each `save()` and `delete()` in a transaction. To make several writes succeed or
fail together, start one yourself:

```php
$connection = $this->resourceConnection->getConnection();
$connection->beginTransaction();
try {
    $connection->update($table, ['is_active' => 0], ['store_id = ?' => $storeId]);
    $connection->insertMultiple($table, $rows);
    $connection->commit();
} catch (\Throwable $e) {
    $connection->rollBack();
    throw $e;
}
```

Transactions nest: the adapter counts `beginTransaction()` calls, and only the outermost `commit()` writes to the
database. If an inner level calls `rollBack()`, the outermost `commit()` throws the exception "Rolled back
transaction has not been completed correctly." instead of writing, so the outer level must roll back too.

### Diagnose a failed write

- **Duplicate key.** Saving a second item with the same SKU and store ID on Mage-OS 4.1.0 raised
  `Magento\Framework\Exception\AlreadyExistsException` in the resource model. The repository above wraps it
  in `CouldNotSaveException`. Inspect `getPrevious()` to distinguish it from other failures. Retrying the
  same insert won't resolve the conflict.
- **Deadlock.** Write rows in a consistent order and keep transactions short. If you catch
  `Magento\Framework\DB\Adapter\DeadlockException`, roll back the transaction you opened and retry the
  entire unit of work from fresh reads. Limit the attempts, add a short randomized delay and rethrow the last
  failure. Keep effects such as sending email outside the retry loop.
- **A removed column still exists.** Check the owning module's
  [db_schema_whitelist.json](/docs/{{version}}/db_schema_xml#content-dbschemawhitelistjson).
  The whitelist authorizes drops. A missing entry doesn't prevent adding a column. If the column was never
  listed, generate the whitelist against the previous declaration on a development database without a prefix,
  keep its entry when removing the declaration, and test the upgrade on a copy.

## Data patches

Rows a module needs from the start, and migrations of existing data, go into data patches.
`Setup/Patch/Data/AddDefaultItems.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Setup\Patch\Data;

use Magento\Framework\Setup\ModuleDataSetupInterface;
use Magento\Framework\Setup\Patch\DataPatchInterface;

class AddDefaultItems implements DataPatchInterface
{
    public function __construct(
        private readonly ModuleDataSetupInterface $moduleDataSetup
    ) {
    }

    public function apply(): self
    {
        $this->moduleDataSetup->getConnection()->insertOnDuplicate(
            $this->moduleDataSetup->getTable('vendor_module_item'),
            [
                ['sku' => 'SAMPLE-1', 'store_id' => 0, 'title' => 'Sample item 1'],
                ['sku' => 'SAMPLE-2', 'store_id' => 0, 'title' => 'Sample item 2'],
            ],
            ['title']
        );

        return $this;
    }

    public static function getDependencies(): array
    {
        return [];
    }

    public function getAliases(): array
    {
        return [];
    }
}
```

- `bin/magento setup:upgrade` applies each patch once and records its class name in the `patch_list` table. Editing
  an applied patch has no effect: write a new one. To see which patches of your module ran:

  ```sql
  SELECT patch_name FROM patch_list WHERE patch_name LIKE 'Vendor%';
  ```

- Each data patch runs in a transaction and is recorded only after `apply()` returns. If it throws, its writes are
  rolled back, `setup:upgrade` stops with "Unable to apply data patch", and the next run tries the patch again. A patch
  that implements `Magento\Framework\Setup\Patch\NonTransactionableInterface` runs without a transaction.
- A patch that also implements `Magento\Framework\Setup\Patch\PatchRevertableInterface` has a `revert()` method.
  `bin/magento module:uninstall --remove-data` (or `--non-composer` for a module in `app/code`) calls it.
- `getDependencies()` returns the class names of patches that must run first. `getAliases()` returns earlier class
  names of this patch, so a renamed patch doesn't run again.
- Inject repositories or resource models instead of the connection when the data must go through their logic.
- Schema changes that `db_schema.xml` can't express go into schema patches
  (`Magento\Framework\Setup\Patch\SchemaPatchInterface`) in `Setup/Patch/Schema/`.

## Related pages

- [db_schema.xml](/docs/{{version}}/db_schema_xml)
- [di.xml](/docs/{{version}}/di_xml)
- [extension_attributes.xml](/docs/{{version}}/extension_attributes_xml)
- [Service contracts](/docs/{{version}}/service-contracts)
- [Create a web API endpoint](/docs/{{version}}/create-a-web-api-endpoint)
- [Admin pages](/docs/{{version}}/working-with-adminhtml)
- [Indexers](/docs/{{version}}/indexers)
- [Admin grids and forms](/docs/{{version}}/admin-grids-and-forms): a grid and form for an entity like this one
