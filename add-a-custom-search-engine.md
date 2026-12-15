---
description: Plug your own catalog search engine into Mage-OS, with the DI pools it must register, the query and index flows, and a working example engine.
keywords: Mage-OS, custom search engine, catalog search, EngineResolver, AdapterFactory, AdapterInterface, QueryResponse, IndexerHandlerFactory, catalogsearch_fulltext, search_request.xml, layered navigation, GraphQL products search
---

# Add a custom search engine

[TOC]

Mage-OS doesn't search the catalog itself. It builds a search request, hands it to the adapter of the engine named in
`catalog/search/engine`, and loads the products whose IDs the adapter returns. The `catalogsearch_fulltext` indexer
feeds the same engine with product documents. OpenSearch (`Magento_OpenSearch`) is the engine Mage-OS ships and
the reference implementation; [Search](/docs/{{version}}/search) explains how to connect and tune it.

This page explains how the engine is chosen, every DI pool an engine has to register in, and how queries and
documents flow through it. It then builds `Vendor_SearchEngine`, a small engine with the code `vendor_search` that
indexes into its own database tables and answers quick search, category pages and GraphQL from them.

Every sample on this page was run on Mage-OS 4.0.0 in developer mode with Luma; Mage-OS 4.1.0 and 4.2.0 don't change the
search code involved. On Mage-OS 4.2.0 with Hyvä Default 1.5.7, the same
engine returned one result for `Simple Product 143` and showed products on
a category page. Test punctuation in real SKUs too. The adapter splits
`product_dynamic_143` into three words, so that search missed the same
product in both the storefront and GraphQL on MariaDB 11.8.

## How Mage-OS picks the engine

The engine is the configuration value `catalog/search/engine`. Mage-OS reads it only in the default scope: the
**Search Engine** field under **Stores > Configuration > Catalog > Catalog > Catalog Search** has no website or store
view scope, and `Magento\Search\Model\EngineResolver` reads the path with the scope type `default`. All store
views use the same engine.

`EngineResolver::getCurrentSearchEngine()` returns the configured value only if it's in the resolver's `engines`
argument. For any other value it logs `<value> search engine doesn't exist. Falling back to opensearch` to
`var/log/system.log` and returns its `defaultEngine` argument, which `Magento_OpenSearch` sets to `opensearch`. So a
store whose engine module is disabled or removed searches OpenSearch instead, with whatever OpenSearch index is left
from before.

The other places that deal with the engine choice:

| Class | Role |
|-------|------|
| `Magento\Search\Model\Adminhtml\System\Config\Source\Engine` | Source model of the **Search Engine** field. Its `engines` argument maps engine codes to the labels in the drop-down. |
| `Magento\CatalogSearch\Model\Adminhtml\System\Config\Backend\Engine` | Backend model of the field. A changed value marks the `catalogsearch_fulltext` index as invalid; an empty value is saved as the current engine. |
| `Magento\Setup\Model\SearchConfigOptionsList` | The `--search-engine` option of `setup:install`. It accepts only `elasticsearch8` and `opensearch`, a fixed list in `setup/src` that modules can't extend. |
| `Magento\Search\Model\SearchEngine\Validator` | Runs the validator registered for the current engine in its `engineValidators` argument. `setup:install` and `setup:upgrade` call it and stop with the errors it returns. |
| `Magento\Search\Setup\CompositeInstallConfig` | Writes the engine's `setup:install` options to configuration, through the entry for the engine in `installConfigList`. |

A store with a custom engine is therefore installed with OpenSearch and switched afterwards:

```bash
bin/magento config:set catalog/search/engine vendor_search
bin/magento indexer:reindex catalogsearch_fulltext
```

## What an engine registers

An engine is a set of entries keyed by its engine code in arrays that core classes receive through DI. Each class
asks `EngineResolver` for the current engine and picks its entry from the array. The list below comes from the
`etc/di.xml` files of `Magento_OpenSearch` and `Magento_Elasticsearch8` and from the classes that read the arrays.
"Missing entry" is what happens while your engine is selected and the entry isn't there. The exceptions were
reproduced with the example module by removing its entries one at a time; the entries that say "Nothing" aren't in
the example, which works without them.

| Type and argument | Value | Read by | Missing entry |
|-------------------|-------|---------|---------------|
| `Magento\Search\Model\EngineResolver`, `engines` | The engine code | Everything below | The engine counts as unknown and the store falls back to `opensearch`. |
| `Magento\Search\Model\Adminhtml\System\Config\Source\Engine`, `engines` | The Admin label | The **Search Engine** field | The engine isn't in the drop-down. |
| `Magento\Search\Model\AdapterFactory`, `adapters` | A class implementing `Magento\Framework\Search\AdapterInterface` | Every search request | `LogicException: There is no such adapter: vendor_search` on search and category pages. |
| `Magento\CatalogSearch\Model\Indexer\IndexerHandlerFactory`, `handlers` | A class implementing `Magento\Framework\Indexer\SaveHandler\IndexerInterface` | The `catalogsearch_fulltext` indexer | Reindex fails with `There is no such indexer handler: vendor_search`. |
| `Magento\CatalogSearch\Model\ResourceModel\EngineProvider`, `engines` | A class implementing `Magento\CatalogSearch\Model\ResourceModel\EngineInterface` | The indexer's data provider | Reindex fails with `There is no such engine: vendor_search`. |
| Virtual type `elasticsearchLayerSearchItemCollectionProvider`, `factories` | A product collection factory | The search results page | `DomainException: Undefined factory vendor_search` on the search results page. |
| Virtual type `elasticsearchLayerCategoryItemCollectionProvider`, `factories` | A product collection factory | Category pages | `DomainException: Undefined factory vendor_search` on category pages. |
| `Magento\CatalogSearch\Model\Search\ItemCollectionProvider`, `factories` | A collection factory | Advanced search results | A `TypeError` on advanced search results; see the warning below. |
| `Magento\AdvancedSearch\Model\SuggestedQueries`, `data` | A class implementing `Magento\AdvancedSearch\Model\SuggestedQueriesInterface` | Autocomplete and the "Did you mean" block | `Undefined array key "vendor_search"` on the search results page and in autocomplete. |
| `Magento\AdvancedSearch\Model\Client\ClientResolver`, `clientFactories` and `clientOptions` | A client factory and an options class | **Test Connection** in the Admin and the OpenSearch validator | Nothing, unless your engine uses them. |
| `Magento\Search\Model\SearchEngine\Validator`, `engineValidators` | A class implementing `Magento\Search\Model\SearchEngine\ValidatorInterface` | `setup:install`, `setup:upgrade` | No connection check. |
| `Magento\Search\Setup\CompositeInstallConfig`, `installConfigList` | An install config object | `setup:install` | Nothing; your engine can't be chosen at install time anyway. |
| `Magento\CatalogSearch\Model\Indexer\IndexStructureFactory`, `structures` | A class implementing `Magento\Framework\Indexer\IndexStructureInterface` | Classes that inject `IndexStructureInterface`, such as the OpenSearch indexer handler | Nothing, unless your handler injects that interface. |
| `Magento\Framework\Search\Dynamic\DataProviderFactory`, `dataProviders`, and `Magento\Framework\Search\Dynamic\IntervalFactory`, `intervals` | Price range helpers | The OpenSearch aggregation builder and the dynamic price algorithms | Nothing, unless your engine reuses those classes; their constructors throw `DataProvider not found by config` and `Interval not found by config`. |
| `Magento\CatalogSearch\Model\Advanced\ProductCollectionPrepareStrategyProvider`, `strategies` | A strategy for the advanced search collection | Advanced search | The `default` entry of `Magento_Elasticsearch` is used. |
| `Magento\Search\Model\Search\PageSizeProvider`, `pageSizeBySearchEngine` | The engine's largest result window | Only the OpenSearch adapter | `PHP_INT_MAX`. |
| `etc/search_engine.xml` | `<feature name="synonyms" support="true"/>` | **Marketing > SEO & Search > Search Synonyms** | The page shows "Search synonyms are not supported by the vendor_search search engine. Any synonyms you enter won't be used." |

The OpenSearch module registers more: `Magento\Elasticsearch\Model\Config` (`engineList`) and the proxies
`ClientFactoryProxy`, `ProductFieldMapperProxy` and `CategoryFieldsProviderProxy`. They belong to the shared code of
OpenSearch and Elasticsearch 8. An engine listed in `engineList` turns on that code, including OpenSearch-specific
plugins and observers, so register there only if your engine speaks the OpenSearch protocol.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, `Magento\CatalogSearch\Model\Search\ItemCollectionProvider::getCollection()` returns
> the `default` factory itself instead of a collection when the current engine has no entry, so the advanced search
> form and results fail with "Return value must be of type Magento\Framework\Data\Collection"
> ([mageos-magento2#513](https://github.com/mage-os/mageos-magento2/issues/513)). Register your engine in its
> `factories` argument.

The product collections behind these providers come from `Magento_Elasticsearch` even when the engine isn't
OpenSearch: its `etc/di.xml` replaces the layer contexts of `Magento\Catalog\Model\Layer\Search` and
`Magento\Catalog\Model\Layer\Category`, defines the collection virtual types (`elasticsearchFulltextSearchCollection`,
`elasticsearchCategoryCollection`, `elasticsearchAdvancedCollection`) and sets the preference for
`SearchResultApplierInterface`. These classes are engine-neutral: they run the search through the search API and
don't call OpenSearch. A custom engine reuses them and lists `Magento_Elasticsearch` in its module sequence.

## The query flow

### Which features use the engine

Each storefront feature runs a named search request. The requests are declared in `etc/search_request.xml` of
`Magento_CatalogSearch` and `Magento_CatalogGraphQl`:

| Feature | Search request | Caller |
|---------|----------------|--------|
| Quick search, `/catalogsearch/result/?q=` | `quick_search_container` | `elasticsearchFulltextSearchCollection` through the search layer |
| Category pages and their layered navigation | `catalog_view_container` | `elasticsearchCategoryCollection` through the category layer |
| Advanced search, `/catalogsearch/advanced/result/` | `advanced_search_container` | `elasticsearchAdvancedCollection` |
| GraphQL `products`, with and without `aggregations` in the query | `graphql_product_search_with_aggregation`, `graphql_product_search` | `Magento\CatalogGraphQl\Model\Resolver\Products\DataProvider\ProductSearch` |
| Autocomplete, `/search/ajax/suggest/` | None | The `SuggestedQueries` entry of the engine while **Enable Search Suggestions** is **Yes**, otherwise earlier search terms from the `search_query` table |
| Keyword search of the Admin product grid | None | `Magento\CatalogSearch\Model\ResourceModel\Search\Collection`, a `LIKE` query over the attribute tables |

GraphQL `products` goes through the engine for every query, not only for `search`: a `filter` on `sku`,
`url_key` or `category_id` becomes a filter in the search request, so a headless frontend depends on the engine
for its product pages and category listings too.

### From the collection to the adapter

1. The product collection collects the search text, the category, the visibility and the layered navigation
   filters with `addFieldToFilter()`, and the sort orders of the toolbar with `setOrder()`. Before it loads,
   it adds `entity_id` as a last sort order.
2. `Magento\Framework\Search\Search::search()` takes the request name, binds each filter to the placeholder of
   the same name in `search_request.xml` (`$search_term$`, `$category_ids$`, `$visibility$`, `$price.from$`),
   sets `from` and `size` from the current page and the page size, passes the sort orders, and binds the
   dimension `scope` to the current store ID.
3. `Magento\Framework\Search\Request\Builder::create()` reads the request from the merged `search_request.xml`,
   to which `Magento\CatalogSearch\Model\Search\RequestGenerator` adds a filter and a bucket for each filterable
   attribute. It binds the placeholders and lets `Magento\Framework\Search\Request\Cleaner` drop every query,
   filter and bucket whose placeholder wasn't bound. The result is a `Magento\Framework\Search\Request`.
4. `Magento\Search\Model\SearchEngine::search()` gets the adapter from `AdapterFactory` and calls
   `query($request)`.

The request the adapter receives contains:

| Method | Content |
|--------|---------|
| `getName()` | The request name, such as `catalog_view_container` |
| `getDimensions()` | `scope`, whose value is the store ID |
| `getQuery()` | The root `BoolExpression` with `getMust()`, `getShould()` and `getMustNot()`. Its children are `MatchQuery` objects for the search text (`search` and `partial_search`, with the fields to match) and `Filter` queries that reference a `Term`, `Range` or `Wildcard` filter with a field and a value. |
| `getAggregation()` | The buckets to compute: a `TermBucket` per field, such as `category_bucket` on `category_ids` and `color_bucket` on `color`, and the `DynamicBucket` `price_bucket` |
| `getFrom()`, `getSize()` | The offset and the page size |
| `getSort()` | A list of `['field' => ..., 'direction' => 'ASC' or 'DESC']`. The method exists on `Request` but not on `RequestInterface`. |

On the test store, whose categories sort by name, a category page sent `catalog_view_container` with the term filters
`category_ids` (`3`) and `visibility` (`2`, `4`), the sort `name ASC, entity_id ASC`, `from` 0 and `size` 12, and
ten buckets: `price_bucket`, `category_bucket` and one per filterable attribute. Quick search sent
`quick_search_container` with the search text, `visibility` `3` and `4` and the sort `relevance DESC, entity_id ASC`.

### What the adapter returns

`query()` returns a `Magento\Framework\Search\Response\QueryResponse` built from three things:

- **Documents**: one `Magento\Framework\Api\Search\Document` per hit, with the product ID as the document ID.
  OpenSearch adds a custom attribute `score`. The storefront doesn't read the score; the order of the documents
  is the ranking.
- **Aggregations**: a `Magento\Framework\Search\Response\Aggregation` with one `Bucket` per bucket of the request,
  under the same name. Each bucket holds `Aggregation\Value` objects whose metrics contain `value` (an option ID, a
  category ID or a price range) and `count`.
- **Total**: the number of all matches, not only those on the current page. The toolbar and the pager show it.

### How the collection uses the response

The collection then restricts its own product query to the result. It hands the response to
`Magento\Elasticsearch\Model\ResourceModel\Fulltext\Collection\SearchResultApplier`, which adds
`e.entity_id IN (<ids>)` to the product query and replaces its `ORDER BY` with `FIELD(e.entity_id, <ids>)`. If the
engine returned more than one page of documents, the applier keeps only those of the current page; if it returned
none, the collection is empty. Sorting is therefore the engine's job: when a customer sorts by name or price, the
sort reaches the adapter, and the order of the documents decides what the page shows.

Layered navigation reads the buckets. `Magento\CatalogSearch\Model\ResourceModel\Fulltext\Collection::getFacetedData()`
looks up `<attribute code>_bucket` for each filter and throws `The bucket doesn't exist.` when the engine didn't
return it. Return every bucket of the request; an empty bucket hides its filter.

When the adapter throws `Magento\Framework\Search\Request\EmptyRequestDataException`, the collection shows no
products. Any other exception reaches the page.

## The index flow

The indexer `catalogsearch_fulltext` (`Magento\CatalogSearch\Model\Indexer\Fulltext`) has one dimension, the store
view, and writes nothing itself: it gets the handler of the current engine from `IndexerHandlerFactory`, which
also calls the handler's `isAvailable()` and throws `Indexer handler is not available: <engine>` if it returns
`false`. The handler implements `Magento\Framework\Indexer\SaveHandler\IndexerInterface`:

| Method | Called |
|--------|--------|
| `cleanIndex($dimensions)` | At the start of a full reindex of a store view, to remove all documents of the store. |
| `saveIndex($dimensions, \Traversable $documents)` | With all documents of the store after `cleanIndex()`, and with the documents of the changed products after `deleteIndex()`. |
| `deleteIndex($dimensions, \Traversable $documents)` | For each batch of changed products, with their IDs. Deleted and disabled products and products that are no longer visible get no new document in the following `saveIndex()`, so they disappear from the index. |
| `isAvailable($dimensions)` | When the handler is created, and before each batch of changed products. A batch is skipped while it returns `false`. |

Read the store ID from the dimension named `scope`. A full reindex keys
the array by name, but the `store_add` observer passes `cleanIndex()` a
numerically indexed array. Looking up `$dimensions['scope']` directly
failed when adding a store view on Mage-OS 4.2.0.

A full reindex runs on `indexer:reindex` and, for an invalid
index, in the `indexer_reindex_all_invalid` cron job. Changed products are indexed in batches of 1,000, including
the parents of changed children: right after the save in **Update on Save** mode, or by the
`indexer_update_all_views` cron job in **Update by Schedule** mode. [Indexers](/docs/{{version}}/indexers) explains
the modes. Handlers that also implement `StackedActionsIndexerInterface`, as the OpenSearch handler does, can collect
the delete and the save of a batch into one request. `Fulltext` also receives an `IndexSwitcherInterface`, whose
proxy has a `handlers` pool, but Mage-OS 4.2 never calls it.

The documents come from `Magento\CatalogSearch\Model\Indexer\Fulltext\Action\Full::rebuildStoreIndex()` and its data
provider. It selects the products of the store's website that are enabled and whose visibility is in the engine's
`getAllowedVisibility()`, and reads every attribute that is searchable, visible in advanced search, filterable,
filterable in search or used for sorting, plus `status` and `visibility`. Each document is an array keyed by
attribute ID: static attributes such as `sku` have a single value, the others an array of values keyed by product
ID, which includes the children of configurable, bundle and grouped products. Custom option titles and values are
under the key `options`.

The engine's `EngineInterface` class shapes the document:

| Method | Effect |
|--------|--------|
| `getAllowedVisibility()` | The visibility values a product needs to be indexed. |
| `processAttributeValue($attribute, $value)` | Called for each value. Return `false` to leave the value out. |
| `allowAdvancedIndex()` | `true` makes the data provider append the option labels to the values of searchable select and multiselect attributes. |
| `prepareEntityIndex($index, $separator)` | Gets the finished document and returns what the handler receives. |

`EngineProvider` also calls `isAvailable()` on this class, which `EngineInterface` doesn't declare, and throws
`Engine is not available: <engine>` if it returns `false`. The OpenSearch engine class passes the values through
unchanged; its handler maps them to OpenSearch fields and adds category positions and prices.

## Build a minimal engine

`Vendor_SearchEngine` registers the engine `vendor_search`. Its indexer handler writes one row per product and
store view into a table with a MySQL full-text index, and one row per category assignment into a second table.
Its adapter answers search requests from these two tables:

- Quick search: every word of the search text must match, as a prefix, in the searchable attributes, including
  the option labels of select attributes. Results are ranked by the full-text relevance.
- Category pages: the products of the category and its children for anchor categories, in their category
  position.
- Filters: `category_ids` and `visibility`. Any other filter, such as a price range or an attribute option, throws
  an exception instead of returning wrong results.
- Sorting: by relevance, position and name. Other sort orders fall back to relevance and product ID.
- Aggregations: `category_bucket`, so the **Category** filter of layered navigation works. All other buckets are
  returned empty, which hides their filters.

[What a production engine adds](#content-what-a-production-engine-adds) lists the rest. The module lives in
`app/code/Vendor/SearchEngine`:

```text
app/code/Vendor/SearchEngine/
├── Model/
│   ├── Indexer/
│   │   └── IndexerHandler.php
│   └── ResourceModel/
│       └── Engine.php
├── SearchAdapter/
│   └── Adapter.php
├── etc/
│   ├── db_schema.xml
│   ├── db_schema_whitelist.json
│   ├── di.xml
│   └── module.xml
├── composer.json
└── registration.php
```

### Module files

[Module development](/docs/{{version}}/module-development) explains these files. `registration.php`:

```php
<?php

declare(strict_types=1);

use Magento\Framework\Component\ComponentRegistrar;

ComponentRegistrar::register(ComponentRegistrar::MODULE, 'Vendor_SearchEngine', __DIR__);
```

`composer.json` requires the packages whose classes the module uses:

```json
{
    "name": "vendor/module-search-engine",
    "description": "Vendor Search: a catalog search engine that indexes into a database table",
    "type": "magento2-module",
    "license": "proprietary",
    "require": {
        "php": "~8.3.0||~8.4.0||~8.5.0",
        "magento/framework": "^103.0",
        "magento/module-advanced-search": "^100.4",
        "magento/module-catalog": "^104.0",
        "magento/module-catalog-search": "^102.0",
        "magento/module-eav": "^102.1",
        "magento/module-elasticsearch": "^101.0",
        "magento/module-search": "^101.1"
    },
    "autoload": {
        "files": [
            "registration.php"
        ],
        "psr-4": {
            "Vendor\\SearchEngine\\": ""
        }
    }
}
```

`etc/module.xml` loads the module after `Magento_Elasticsearch`, whose collection types the engine reuses:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Vendor_SearchEngine">
        <sequence>
            <module name="Magento_AdvancedSearch"/>
            <module name="Magento_CatalogSearch"/>
            <module name="Magento_Elasticsearch"/>
        </sequence>
    </module>
</config>
```

### The index tables

`vendor_search_document` holds the searchable text of each product per store view, with a `FULLTEXT` index, plus
the visibility and the name, which the adapter filters and sorts by. `vendor_search_category` holds the category
assignments and positions. [db_schema.xml](/docs/{{version}}/db_schema_xml) describes the format. `etc/db_schema.xml`:

```xml
<?xml version="1.0"?>
<schema xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Setup/Declaration/Schema/etc/schema.xsd">
    <table name="vendor_search_document" resource="default" engine="innodb" comment="Vendor Search documents">
        <column xsi:type="smallint" name="store_id" unsigned="true" nullable="false" comment="Store ID"/>
        <column xsi:type="int" name="product_id" unsigned="true" nullable="false" comment="Product ID"/>
        <column xsi:type="smallint" name="visibility" unsigned="true" nullable="false" default="0"
                comment="Visibility"/>
        <column xsi:type="varchar" name="name" length="255" nullable="true" comment="Name for sorting"/>
        <column xsi:type="mediumtext" name="data_index" nullable="true" comment="Searchable text"/>
        <constraint xsi:type="primary" referenceId="PRIMARY">
            <column name="store_id"/>
            <column name="product_id"/>
        </constraint>
        <index referenceId="VENDOR_SEARCH_DOCUMENT_DATA_INDEX" indexType="fulltext">
            <column name="data_index"/>
        </index>
    </table>
    <table name="vendor_search_category" resource="default" engine="innodb"
           comment="Vendor Search category positions">
        <column xsi:type="smallint" name="store_id" unsigned="true" nullable="false" comment="Store ID"/>
        <column xsi:type="int" name="category_id" unsigned="true" nullable="false" comment="Category ID"/>
        <column xsi:type="int" name="product_id" unsigned="true" nullable="false" comment="Product ID"/>
        <column xsi:type="int" name="position" nullable="false" default="0" comment="Position"/>
        <constraint xsi:type="primary" referenceId="PRIMARY">
            <column name="store_id"/>
            <column name="category_id"/>
            <column name="product_id"/>
        </constraint>
        <index referenceId="VENDOR_SEARCH_CATEGORY_STORE_ID_PRODUCT_ID" indexType="btree">
            <column name="store_id"/>
            <column name="product_id"/>
        </index>
    </table>
</schema>
```

Generate `etc/db_schema_whitelist.json` with
`bin/magento setup:db-declaration:generate-whitelist --module-name=Vendor_SearchEngine`.

### Register the engine

`etc/di.xml` adds `vendor_search` to the pools from [What an engine registers](#content-what-an-engine-registers).
The three collection providers get the collection factories of `Magento_Elasticsearch`, and `SuggestedQueries`
gets the core provider that returns no suggestions, under a virtual type name:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <!-- Engine code and Admin label -->
    <type name="Magento\Search\Model\EngineResolver">
        <arguments>
            <argument name="engines" xsi:type="array">
                <item name="vendor_search" xsi:type="string">vendor_search</item>
            </argument>
        </arguments>
    </type>
    <type name="Magento\Search\Model\Adminhtml\System\Config\Source\Engine">
        <arguments>
            <argument name="engines" xsi:type="array">
                <item name="vendor_search" xsi:type="string">Vendor Search</item>
            </argument>
        </arguments>
    </type>

    <!-- Indexing -->
    <type name="Magento\CatalogSearch\Model\ResourceModel\EngineProvider">
        <arguments>
            <argument name="engines" xsi:type="array">
                <item name="vendor_search" xsi:type="string">Vendor\SearchEngine\Model\ResourceModel\Engine</item>
            </argument>
        </arguments>
    </type>
    <type name="Magento\CatalogSearch\Model\Indexer\IndexerHandlerFactory">
        <arguments>
            <argument name="handlers" xsi:type="array">
                <item name="vendor_search" xsi:type="string">Vendor\SearchEngine\Model\Indexer\IndexerHandler</item>
            </argument>
        </arguments>
    </type>

    <!-- Searching -->
    <type name="Magento\Search\Model\AdapterFactory">
        <arguments>
            <argument name="adapters" xsi:type="array">
                <item name="vendor_search" xsi:type="string">Vendor\SearchEngine\SearchAdapter\Adapter</item>
            </argument>
        </arguments>
    </type>
    <virtualType name="elasticsearchLayerSearchItemCollectionProvider">
        <arguments>
            <argument name="factories" xsi:type="array">
                <item name="vendor_search" xsi:type="object">elasticsearchFulltextSearchCollectionFactory</item>
            </argument>
        </arguments>
    </virtualType>
    <virtualType name="elasticsearchLayerCategoryItemCollectionProvider">
        <arguments>
            <argument name="factories" xsi:type="array">
                <item name="vendor_search" xsi:type="object">elasticsearchCategoryCollectionFactory</item>
            </argument>
        </arguments>
    </virtualType>
    <type name="Magento\CatalogSearch\Model\Search\ItemCollectionProvider">
        <arguments>
            <argument name="factories" xsi:type="array">
                <item name="vendor_search" xsi:type="object">elasticsearchAdvancedCollectionFactory</item>
            </argument>
        </arguments>
    </type>
    <virtualType name="Vendor\SearchEngine\Model\Suggestions"
                 type="Magento\AdvancedSearch\Model\DataProvider\Suggestions"/>
    <type name="Magento\AdvancedSearch\Model\SuggestedQueries">
        <arguments>
            <argument name="data" xsi:type="array">
                <item name="vendor_search" xsi:type="string">Vendor\SearchEngine\Model\Suggestions</item>
            </argument>
        </arguments>
    </type>
</config>
```

The module leaves out the pools it doesn't need: no `ClientResolver` entry, because there is no client to
connect; no validator, so `setup:upgrade` doesn't check anything for this engine; no `IndexStructureFactory`
entry, because the handler manages its tables itself; and no `etc/search_engine.xml`, because the engine ignores
synonyms.

### Shape the documents

`Model/ResourceModel/Engine.php` is the `EngineInterface` class from the `EngineProvider` pool. It indexes the
products that are visible in the catalog or in search, keeps the visibility, drops every attribute that isn't
searchable, and replaces the option IDs of select attributes with their labels:

```php
<?php

declare(strict_types=1);

namespace Vendor\SearchEngine\Model\ResourceModel;

use Magento\Catalog\Model\Product\Visibility;
use Magento\CatalogSearch\Model\ResourceModel\EngineInterface;

class Engine implements EngineInterface
{
    public function __construct(
        private readonly Visibility $visibility
    ) {
    }

    public function getAllowedVisibility(): array
    {
        return $this->visibility->getVisibleInSiteIds();
    }

    public function allowAdvancedIndex(): bool
    {
        // Lets the data provider add the option labels of searchable select attributes.
        return true;
    }

    public function processAttributeValue($attribute, $value)
    {
        if ($attribute->getAttributeCode() === 'visibility') {
            return $value;
        }
        if (!$attribute->getIsSearchable()) {
            return false;
        }

        // For select attributes, index the option labels instead of the option IDs.
        return $attribute->usesSource() ? '' : $value;
    }

    public function prepareEntityIndex($index, $separator = ' ')
    {
        return $index;
    }

    public function isAvailable(): bool
    {
        return true;
    }
}
```

For a simple product of the test catalog, the handler then receives this document, shortened here. The keys are
attribute IDs; `74` is the static attribute `sku`, `99` is `visibility`, and the labels "Enabled" and "Taxable
Goods" replaced the option IDs of `status` and `tax_class_id`:

```text
1 => [
    74 => 'product_dynamic_1',
    97 => [1 => 'Enabled'],
    99 => [1 => '4'],
    141 => [1 => 'Taxable Goods'],
    147 => [1 => 'Attribute Set 2 - Attribute 1 - Option b'],
    73 => [1 => 'Simple Product 1'],
    121 => [1 => 'simple-product-1'],
    75 => [1 => 'Tonnes protests Tonnes protests barrier passengers edge indeed. ...'],
]
```

### Write the documents

`Model/Indexer/IndexerHandler.php` implements the four methods from [The index flow](#content-the-index-flow).
`saveIndex()` joins all values of a document except the visibility into one text, writes the rows in batches of
500, and copies the category positions of the batch from the category product index of Mage-OS through
`Magento\AdvancedSearch\Model\ResourceModel\Index::getCategoryProductIndexData()`. The category positions are
part of the document, as they are in OpenSearch, so a category page reads them from the engine's own tables:

```php
<?php

declare(strict_types=1);

namespace Vendor\SearchEngine\Model\Indexer;

use Magento\AdvancedSearch\Model\ResourceModel\Index as IndexResource;
use Magento\Catalog\Model\Product;
use Magento\Eav\Model\Config as EavConfig;
use Magento\Framework\App\ResourceConnection;
use Magento\Framework\Indexer\SaveHandler\Batch;
use Magento\Framework\Indexer\SaveHandler\IndexerInterface;
use Magento\Store\Model\StoreDimensionProvider;

class IndexerHandler implements IndexerInterface
{
    private const BATCH_SIZE = 500;

    public function __construct(
        private readonly ResourceConnection $resource,
        private readonly IndexResource $indexResource,
        private readonly EavConfig $eavConfig,
        private readonly Batch $batch
    ) {
    }

    public function saveIndex($dimensions, \Traversable $documents)
    {
        $storeId = $this->getStoreId($dimensions);
        $visibilityId = (int)$this->eavConfig->getAttribute(Product::ENTITY, 'visibility')->getId();
        $nameId = (int)$this->eavConfig->getAttribute(Product::ENTITY, 'name')->getId();
        $connection = $this->resource->getConnection();

        foreach ($this->batch->getItems($documents, self::BATCH_SIZE) as $batch) {
            $rows = [];
            foreach ($batch as $productId => $document) {
                $rows[] = [
                    'store_id' => $storeId,
                    'product_id' => $productId,
                    'visibility' => (int)($document[$visibilityId][$productId] ?? 0),
                    'name' => (string)($document[$nameId][$productId] ?? ''),
                    'data_index' => $this->toText($document, $visibilityId),
                ];
            }
            $connection->insertOnDuplicate($this->resource->getTableName('vendor_search_document'), $rows);

            $positions = [];
            $categories = $this->indexResource->getCategoryProductIndexData($storeId, array_keys($batch));
            foreach ($categories as $productId => $categoryPositions) {
                foreach ($categoryPositions as $categoryId => $position) {
                    $positions[] = [
                        'store_id' => $storeId,
                        'category_id' => $categoryId,
                        'product_id' => $productId,
                        'position' => (int)$position,
                    ];
                }
            }
            if ($positions) {
                $connection->insertOnDuplicate($this->resource->getTableName('vendor_search_category'), $positions);
            }
        }

        return $this;
    }

    public function deleteIndex($dimensions, \Traversable $documents)
    {
        $where = [
            'store_id = ?' => $this->getStoreId($dimensions),
            'product_id IN (?)' => iterator_to_array($documents) ?: [0],
        ];
        $this->delete($where);

        return $this;
    }

    public function cleanIndex($dimensions)
    {
        $this->delete(['store_id = ?' => $this->getStoreId($dimensions)]);

        return $this;
    }

    public function isAvailable($dimensions = [])
    {
        return $this->resource->getConnection()->isTableExists(
            $this->resource->getTableName('vendor_search_document')
        );
    }

    private function getStoreId(array $dimensions): int
    {
        $scope = StoreDimensionProvider::DIMENSION_NAME;
        foreach ($dimensions as $dimension) {
            if ($dimension->getName() === $scope) {
                return (int)$dimension->getValue();
            }
        }

        throw new \InvalidArgumentException('Missing store dimension.');
    }

    private function delete(array $where): void
    {
        $connection = $this->resource->getConnection();
        $connection->delete($this->resource->getTableName('vendor_search_document'), $where);
        $connection->delete($this->resource->getTableName('vendor_search_category'), $where);
    }

    private function toText(array $document, int $visibilityId): string
    {
        unset($document[$visibilityId]);
        $words = [];
        array_walk_recursive($document, function ($value) use (&$words) {
            $words[] = (string)$value;
        });

        return implode(' ', array_unique($words));
    }
}
```

### Answer search requests

`SearchAdapter/Adapter.php` walks the query tree of the request, builds one SQL query from it, and returns the page
of documents, the total and the buckets:

```php
<?php

declare(strict_types=1);

namespace Vendor\SearchEngine\SearchAdapter;

use Magento\Framework\Api\AttributeValue;
use Magento\Framework\Api\CustomAttributesDataInterface;
use Magento\Framework\Api\Search\Document;
use Magento\Framework\Api\Search\DocumentInterface;
use Magento\Framework\App\ResourceConnection;
use Magento\Framework\App\ScopeResolverInterface;
use Magento\Framework\DB\Select;
use Magento\Framework\Exception\LocalizedException;
use Magento\Framework\Search\AdapterInterface;
use Magento\Framework\Search\Request\Filter\Term;
use Magento\Framework\Search\Request\Query\BoolExpression;
use Magento\Framework\Search\Request\Query\Filter;
use Magento\Framework\Search\Request\Query\MatchQuery;
use Magento\Framework\Search\Request\QueryInterface;
use Magento\Framework\Search\RequestInterface;
use Magento\Framework\Search\Response\Aggregation;
use Magento\Framework\Search\Response\Aggregation\Value;
use Magento\Framework\Search\Response\Bucket;
use Magento\Framework\Search\Response\QueryResponse;

class Adapter implements AdapterInterface
{
    public function __construct(
        private readonly ResourceConnection $resource,
        private readonly ScopeResolverInterface $scopeResolver
    ) {
    }

    public function query(RequestInterface $request): QueryResponse
    {
        $criteria = ['text' => ''];
        $this->collect($request->getQuery(), $criteria);
        $storeId = (int)$this->scopeResolver->getScope($request->getDimensions()['scope']->getValue())->getId();

        $connection = $this->resource->getConnection();
        $select = $this->buildSelect($storeId, $criteria);
        $total = (int)$connection->fetchOne(
            $connection->select()->from(['matches' => $select], new \Zend_Db_Expr('COUNT(*)'))
        );
        $rows = $connection->fetchAll(
            $this->addSort(clone $select, $request)->limit($request->getSize(), $request->getFrom())
        );

        $documents = [];
        foreach ($rows as $row) {
            $documents[] = new Document([
                DocumentInterface::ID => (int)$row['product_id'],
                CustomAttributesDataInterface::CUSTOM_ATTRIBUTES => [
                    'score' => new AttributeValue(['attribute_code' => 'score', 'value' => (float)$row['score']]),
                ],
            ]);
        }

        return new QueryResponse($documents, $this->buildAggregation($request, $select, $storeId), $total);
    }

    private function collect(QueryInterface $query, array &$criteria): void
    {
        if ($query instanceof BoolExpression) {
            foreach (array_merge($query->getMust(), $query->getShould()) as $subQuery) {
                $this->collect($subQuery, $criteria);
            }
            return;
        }
        if ($query instanceof MatchQuery) {
            $criteria['text'] = (string)$query->getValue();
            return;
        }
        $filter = $query instanceof Filter ? $query->getReference() : null;
        if ($filter instanceof Term && in_array($filter->getField(), ['category_ids', 'visibility'], true)) {
            $criteria[$filter->getField()] = (array)$filter->getValue();
            return;
        }

        throw new LocalizedException(__('Vendor Search doesn\'t support the query "%1".', $query->getName()));
    }

    private function buildSelect(int $storeId, array $criteria): Select
    {
        $connection = $this->resource->getConnection();
        $select = $connection->select()
            ->from(['d' => $this->resource->getTableName('vendor_search_document')], ['product_id'])
            ->where('d.store_id = ?', $storeId)
            ->group('d.product_id');

        // Every word must match, as a prefix: "red sh" becomes "+red* +sh*".
        $words = preg_split('/[^\p{L}\p{N}]+/u', $criteria['text'], -1, PREG_SPLIT_NO_EMPTY);
        if ($words) {
            $match = $connection->quoteInto(
                'MATCH(d.data_index) AGAINST(? IN BOOLEAN MODE)',
                '+' . implode('* +', $words) . '*'
            );
            $select->columns(['score' => new \Zend_Db_Expr($match)])->where($match);
        } else {
            $select->columns(['score' => new \Zend_Db_Expr('0')]);
        }

        if (isset($criteria['category_ids'])) {
            $select->join(
                ['c' => $this->resource->getTableName('vendor_search_category')],
                'c.store_id = d.store_id AND c.product_id = d.product_id',
                ['position' => new \Zend_Db_Expr('MIN(c.position)')]
            )->where('c.category_id IN (?)', $criteria['category_ids']);
        }
        if (isset($criteria['visibility'])) {
            $select->where('d.visibility IN (?)', $criteria['visibility']);
        }

        return $select;
    }

    private function addSort(Select $select, RequestInterface $request): Select
    {
        $columns = ['relevance' => 'score', 'name' => 'd.name', 'entity_id' => 'd.product_id'];
        if (isset($select->getPart(Select::FROM)['c'])) {
            $columns['position'] = 'position';
        }
        // Request::getSort() isn't part of RequestInterface.
        $sorts = method_exists($request, 'getSort') ? $request->getSort() : [];
        foreach ($sorts as $sort) {
            if (isset($columns[$sort['field']])) {
                $select->order($columns[$sort['field']] . ' ' . $sort['direction']);
            }
        }

        return $select->order('score DESC')->order('d.product_id ASC');
    }

    private function buildAggregation(RequestInterface $request, Select $select, int $storeId): Aggregation
    {
        $buckets = [];
        foreach ($request->getAggregation() as $requestBucket) {
            $values = $requestBucket->getField() === 'category_ids'
                ? $this->getCategoryValues($select, $storeId)
                : [];
            $buckets[$requestBucket->getName()] = new Bucket($requestBucket->getName(), $values);
        }

        return new Aggregation($buckets);
    }

    private function getCategoryValues(Select $select, int $storeId): array
    {
        $connection = $this->resource->getConnection();
        $productIds = (clone $select)->reset(Select::COLUMNS)->columns('d.product_id');
        $counts = $connection->fetchPairs(
            $connection->select()
                ->from(
                    $this->resource->getTableName('vendor_search_category'),
                    ['category_id', 'count' => new \Zend_Db_Expr('COUNT(*)')]
                )
                ->where('store_id = ?', $storeId)
                ->where('product_id IN (?)', $productIds)
                ->group('category_id')
        );

        $values = [];
        foreach ($counts as $categoryId => $count) {
            $values[] = new Value($categoryId, ['value' => $categoryId, 'count' => (int)$count]);
        }

        return $values;
    }
}
```

- `collect()` takes the value of any match query as the search text and the values of the term filters on
  `category_ids` and `visibility`, and throws for everything else. It treats must and should clauses alike, which
  is enough for quick search and category pages. A match query on a single field, such as **Name** in advanced
  search, searches all text.
- `buildSelect()` groups by product, so a product in two of the requested categories counts once, and takes the
  smallest position.
- `addSort()` maps the sort fields of the request to columns. The default sort orders at the end make the order
  stable.
- `buildAggregation()` returns one bucket per request bucket. Only `category_ids` gets values: the number of
  matching products per category.

### Enable the engine and index

```bash
bin/magento module:enable Vendor_SearchEngine
bin/magento setup:upgrade
bin/magento config:set catalog/search/engine vendor_search
bin/magento indexer:status catalogsearch_fulltext
```

Saving the new engine marks the index as invalid:

```text
+------------------------+----------------+------------------+-----------+-----------------+------------------+
| ID                     | Title          | Status           | Update On | Schedule Status | Schedule Updated |
+------------------------+----------------+------------------+-----------+-----------------+------------------+
| catalogsearch_fulltext | Catalog Search | Reindex required | Save      |                 |                  |
+------------------------+----------------+------------------+-----------+-----------------+------------------+
```

Rebuild it:

```bash
bin/magento indexer:reindex catalogsearch_fulltext
```

```text
Catalog Search index has been rebuilt successfully in 00:00:00
```

On the test store with 1,200 generated products, the tables then held one document for each of the 816 products
that are visible in the catalog or in search, and 2,749 category positions:

```bash
vendor/bin/n98-magerun2 db:query "SELECT store_id, COUNT(*) AS documents FROM vendor_search_document GROUP BY store_id"
```

```text
store_id	documents
1	816
```

Neither `config:set` nor the reindex cleans the full page cache: a category page that Varnish cached before the
switch was still served from the cache afterwards. Flush it:

```bash
bin/magento cache:flush full_page
```

From now on, saving a product updates its document right away in **Update on Save** mode. On the test store, a
product renamed through the REST API was found by its new name immediately, a deleted or disabled product lost its
document, and in **Update by Schedule** mode the change arrived with the next run of the `index` cron group.

### Check the storefront

With Luma on the test store:

- `/catalogsearch/result/?q=yellow` lists 9 items. The word appears only in the option label "my yellow" of a
  select attribute, which the engine indexed instead of the option ID. Layered navigation shows only
  **Category**, with the counts from `category_bucket`.
- `/category-1.html`, an anchor category, shows "Items 1-12 of 195", the same number as with OpenSearch, sorted by
  name, its default sort. The **Category** filter lists the subcategories with 84 products each, and
  `?cat=4` narrows the page to 84 items.
- Page 2 and sorting by name in both directions work. **Sort By Price** keeps the order by relevance and product ID.
- `/category-1.html?price=10-20` returns HTTP 500 with `Vendor Search doesn't support the query "price".`
- Autocomplete stays empty, because the suggestions provider of the example returns nothing while **Enable Search
  Suggestions** is **Yes**. After `bin/magento config:set catalog/search/search_suggestion_enabled 0`,
  `/search/ajax/suggest/?q=yel` returns earlier search terms, such as `[{"title":"yellow","num_results":"9"}]`.

### Check GraphQL

GraphQL `products` uses the same adapter. Ask for the products and the aggregations of a search:

```bash
curl -s https://app.shop.test/graphql -H 'Content-Type: application/json' \
  -d '{"query":"{ products(search: \"yellow\", pageSize: 2) { total_count items { sku name } aggregations { attribute_code options { label count } } } }"}'
```

The response, shortened, has the 9 products and only the category aggregation, because all other buckets are
empty:

```text
{"data":{"products":{"total_count":9,"items":[{"sku":"product_dynamic_49","name":"Simple Product 49"},
{"sku":"product_dynamic_48","name":"Simple Product 48"}],"aggregations":[{"attribute_code":"category_uid",
"options":[{"label":"Category 1","count":3},{"label":"Category 1.1","count":1},{"label":"Category 1.2","count":2},
...]}]}}}
```

GraphQL sorts equal scores by product ID in descending order, the storefront in ascending order, so the first
items differ from the search results page. A filter the example doesn't support, such as
`filter: {sku: {eq: "product_dynamic_49"}}`, returns an `errors` entry whose `debugMessage` in developer mode is
`Vendor Search doesn't support the query "sku_query".`

### What a production engine adds

The example shows the contract, not a search engine. Before you use the pattern for a real store, add:

- **Filters**: term filters on every filterable attribute, range filters on `price` and decimal attributes, and the
  wildcard filter on `sku` of advanced search. GraphQL `products` sends a filter for most fields of its `filter`
  argument: with the example, `sku`, `url_key` and `price` fail with "Vendor Search doesn't support the query".
- **Buckets**: a term bucket with option IDs and counts for every filterable attribute, and the dynamic
  `price_bucket`, whose `method` comes from **Price Navigation Step Calculation**. Without them, layered navigation
  shows only the category filter.
- **Sorting** by price and by every attribute used for sorting. Prices are per website and customer group;
  OpenSearch indexes them as `price_<customer group>_<website>` fields.
- **Search quality**: analysis per language, stop words, synonyms (declare the feature in `etc/search_engine.xml`
  and expand the search text with `Magento\Search\Api\SynonymAnalyzerInterface`), typo tolerance, boosting by
  the **Search Weight** of the attributes, and a decision between all words and any word: OpenSearch returns
  products that match any word, ranked by relevance, unless **Minimum Terms to Match** is set.
- **Zero-downtime reindexing**: the example deletes a store's documents in `cleanIndex()` and writes them again, so
  quick search sees a partial index during a full reindex. OpenSearch builds a new index and switches an alias
  when it's done.
- **Suggestions**: a `SuggestedQueries` provider for autocomplete and "Did you mean".
- **Operations**: a client in the `ClientResolver` pool, a validator for `setup:upgrade`, a **Test Connection**
  button, logging and error handling for an unreachable engine, and the cache tags of changed products, which the
  OpenSearch handler registers in Update by Schedule mode so that cached pages are refreshed.

### Switch back to OpenSearch

Set the engine back, rebuild the OpenSearch index and flush the page cache:

```bash
bin/magento config:set catalog/search/engine opensearch
bin/magento indexer:reindex catalogsearch_fulltext
bin/magento cache:flush full_page
```

On the test store, `/catalogsearch/result/?q=product+636` then listed 816 items again: OpenSearch returns every
product that matches one of the words, with Simple Product 636 first. The example engine had returned only Simple
Product 636. `?price=10-20` works again. The tables of `Vendor_SearchEngine` keep their rows, but nothing updates
them while OpenSearch is the engine.

## Hosted search services

Many hosted search services don't replace the engine. They copy the catalog through their own indexer or feed,
and their JavaScript replaces the search box, the results page and sometimes the category listings in the
browser. Mage-OS keeps OpenSearch as its engine for everything the service doesn't cover, such as GraphQL,
advanced search and layered navigation on pages the service leaves alone. That integration lives in the theme and
in a feed module. On Hyvä, check whether the service ships Alpine.js components or needs a compatibility module.

## Related pages

- [Search](/docs/{{version}}/search): connect OpenSearch, searchable attributes, search terms and synonyms
- [Indexers](/docs/{{version}}/indexers)
- [di.xml](/docs/{{version}}/di_xml)
- [db_schema.xml](/docs/{{version}}/db_schema_xml)
- [GraphQL APIs](/docs/{{version}}/graphql-apis)
- [Hyvä compatibility modules](/docs/{{version}}/hyva-module-compatibility)

## Frequently asked questions

### Can I choose my own search engine with setup:install?

No. The `--search-engine` option accepts only `elasticsearch8` and `opensearch`, a fixed list in `setup/src` that
modules can't extend. Install with OpenSearch, enable your engine module, then run
`bin/magento config:set catalog/search/engine <engine code>` and reindex `catalogsearch_fulltext`.

### Why does my store search OpenSearch although catalog/search/engine names my engine?

`EngineResolver` accepts only the engine codes in its `engines` argument. If your module is disabled or doesn't
add its code there, Mage-OS logs `<engine code> search engine doesn't exist. Falling back to opensearch` in
`var/log/system.log` and searches OpenSearch, whose index wasn't updated since you switched away from it.

### Why does a category page fail with "The bucket doesn't exist."?

Layered navigation asks the search result for a bucket named `<attribute code>_bucket` for every filterable
attribute and throws this error when the adapter didn't return it. Return one bucket for each bucket in
`$request->getAggregation()`, even an empty one.

### Does the keyword search of the Admin product grid use the search engine?

No. It runs a `LIKE` query over the product attribute tables through
`Magento\CatalogSearch\Model\ResourceModel\Search\Collection`. On the test store it found products while the
engine had no adapter and every storefront search failed.

### Does Mage-OS still need OpenSearch when another engine is selected?

Not for searching and indexing: with OpenSearch stopped, the example engine served quick search and category pages,
reindexed, and `setup:upgrade` completed, because the validator runs only for the current engine. Keep
`Magento_Elasticsearch` enabled because the example reuses its collection
types. On Mage-OS 4.2.0, after selecting `vendor_search`,
`bin/magento module:disable Magento_OpenSearch` succeeded without `--force`.
Reindexing built 816 documents per store view and the Hyvä search and
category pages worked. Re-enable the module before switching back.
