---
description: Connect Mage-OS to OpenSearch, choose which product attributes are searchable, manage search terms and synonyms, and rebuild the search index.
keywords: Mage-OS, search, OpenSearch, catalog search, search engine, search weight, synonyms, search terms, catalogsearch_fulltext
---

# Search

[TOC]

Mage-OS hands quick search, advanced search, category listings with their layered navigation and the GraphQL
`products` query to an external search engine. The `catalogsearch_fulltext` indexer copies the product data into it.
This page explains how to connect and tune OpenSearch, how to query the search and extend its index from code, and
what fails when the engine is unreachable. [Add a custom search engine](/docs/{{version}}/add-a-custom-search-engine)
explains how Mage-OS picks the engine and how search requests and documents flow through it.

Everything on this page was run on Mage-OS 4.0.0 in developer mode with Luma and OpenSearch 3.4.0. Mage-OS 4.1.0
doesn't change the search code. Hyvä wasn't tested.

## Search engines

OpenSearch is the default engine (`opensearch`); Mage-OS 4.1.0 is tested with OpenSearch 3
([System requirements](/docs/{{version}}/system-requirements#content-services) has the exact versions). Elasticsearch 8
(`elasticsearch8`) still works but is deprecated: the Admin lists it as "Elasticsearch 8 (Deprecated)".
Elasticsearch 7 has been removed: `setup:install` rejects `--search-engine=elasticsearch7`, and a store that still
has `catalog/search/engine` set to `elasticsearch7` uses OpenSearch instead and logs "elasticsearch7 search
engine doesn't exist. Falling back to opensearch" in `var/log/system.log`. Use OpenSearch for new projects and
when you upgrade.

To plug in an engine of your own, see [Add a custom search engine](/docs/{{version}}/add-a-custom-search-engine).

## Connect to OpenSearch

### During installation

The `bin/magento install` wizard looks for OpenSearch on port 9200 and asks for the host, index prefix and HTTP
authentication. In scripts, pass the connection to `bin/magento setup:install` instead. Each option is stored in a
configuration path in the `catalog/search` group:

| Install option | Config path | Admin field |
|----------------|-------------|-------------|
| `--search-engine` | `catalog/search/engine` | Search Engine |
| `--opensearch-host` | `catalog/search/opensearch_server_hostname` | OpenSearch Server Hostname |
| `--opensearch-port` | `catalog/search/opensearch_server_port` | OpenSearch Server Port |
| `--opensearch-index-prefix` | `catalog/search/opensearch_index_prefix` | OpenSearch Index Prefix |
| `--opensearch-enable-auth` | `catalog/search/opensearch_enable_auth` | Enable OpenSearch HTTP Auth |
| `--opensearch-username` | `catalog/search/opensearch_username` | OpenSearch HTTP Username |
| `--opensearch-password` | `catalog/search/opensearch_password` | OpenSearch HTTP Password |
| `--opensearch-timeout` | `catalog/search/opensearch_server_timeout` | OpenSearch Server Timeout |

For example, add these options to your `setup:install` command, next to the database, base URL and admin
options, to use an OpenSearch service with the host name `opensearch`:

```text
--search-engine=opensearch --opensearch-host=opensearch --opensearch-port=9200 --opensearch-index-prefix=magento2
```

Use a different index prefix for every installation that shares the same OpenSearch cluster. Mage-OS keeps one index
per store view, named `<prefix>_product_<store id>_v<n>`, behind the alias `<prefix>_product_<store id>`. A full
reindex builds the next version, points the alias at it and deletes the old index.

### After installation

Change the connection under **Stores > Configuration > Catalog > Catalog > Catalog Search**, then click
**Test Connection**. The button reads **Successful! Test again?** when the engine answers; otherwise an alert shows the
error. On the command line, set the paths from the table (`config:set` cleans the configuration cache itself):

```bash
bin/magento config:set catalog/search/engine opensearch
bin/magento config:set catalog/search/opensearch_server_hostname opensearch
bin/magento config:set catalog/search/opensearch_server_port 9200
bin/magento indexer:reindex catalogsearch_fulltext
```

Reindex after you switch the engine or point it at another cluster, or the new index is empty.

### Other Catalog Search settings

The same group holds the settings that shape the search on the storefront:

| Admin field | Config path |
|-------------|-------------|
| Minimal Query Length | `catalog/search/min_query_length` |
| Maximum Query Length | `catalog/search/max_query_length` |
| Autocomplete Limit | `catalog/search/autocomplete_limit` |
| Minimum Terms to Match | `catalog/search/opensearch_minimum_should_match` |
| Enable Search Suggestions | `catalog/search/search_suggestion_enabled` |
| Enable Search Recommendations | `catalog/search/search_recommendations_enabled` |

**Minimum Terms to Match** is empty by default. It takes the OpenSearch `minimum_should_match` syntax, such as `2`,
`75%` or `3<90%`, and sets how many words of a multi-word query a product must match; other values are rejected on
save.

## Choose the searchable attributes

Which product attributes are searched is set per attribute, under **Stores > Attributes > Product**, on the
**Storefront Properties** tab:

| Setting | Attribute property | Effect |
|---------|--------------------|--------|
| Use in Search | `is_searchable` | The attribute's values are indexed for quick search. |
| Search Weight | `search_weight` | 1 (the default) to 10. Matches in an attribute with a higher weight rank higher. |
| Visible in Advanced Search | `is_visible_in_advanced_search` | The attribute gets a field on the advanced search form (`/catalogsearch/advanced/`). |
| Use in Layered Navigation | `is_filterable` | The attribute is a filter on category pages: **Filterable (with results)** shows only options that have products, **Filterable (no results)** shows all options. |
| Use in Search Results Layered Navigation | `is_filterable_in_search` | The attribute is a filter on search result pages. |

In a data patch, `Magento\Eav\Setup\EavSetup::addAttribute()` takes these settings as `searchable`,
`search_weight`, `visible_in_advanced_search`, `filterable` and `filterable_in_search`.

You don't edit `search_request.xml` to make an attribute searchable. Mage-OS generates the attribute part of the
search requests (`quick_search_container`, `advanced_search_container` and `catalog_view_container`) from these
settings in `Magento\CatalogSearch\Model\Search\RequestGenerator`.

When you change **Use in Search**, **Visible in Advanced Search** or **Use in Layered Navigation** of an
attribute, Mage-OS marks the `catalogsearch_fulltext` index as invalid. A save through
`Magento\Catalog\Api\ProductAttributeRepositoryInterface`, which the REST API uses, marks it invalid even when none
of these settings changed. The `indexer_reindex_all_invalid` cron job rebuilds the index, or you
run the reindex yourself.

## Search terms

Every storefront search is recorded with its number of results and uses. **Marketing > SEO & Search > Search
Terms** lists the terms. Edit a term to set a **Redirect URL**: a search for that term then opens the URL instead
of the results, for example a search for "returns" opens your returns page. **Reports > Marketing > Search
Terms** shows what customers search for most.

## Synonyms

Under **Marketing > SEO & Search > Search Synonyms**, create a synonym group: a comma-separated list of terms
such as `shoes,footwear`, and the **Scope** it applies to (**All Websites**, one website or one store view). A
search for any term of the group finds products that match any of them.

OpenSearch applies synonyms when the index is built, so a new or changed group has no effect until the next
reindex. Saving a group marks the `catalogsearch_fulltext` index as invalid; cron rebuilds it, or you run
`bin/magento indexer:reindex catalogsearch_fulltext`.

## Rebuild the search index

```bash
bin/magento indexer:reindex catalogsearch_fulltext
bin/magento indexer:status
```

In production, set the indexer to **Update by Schedule** so changes are indexed by cron, in batches:

```bash
bin/magento indexer:set-mode schedule catalogsearch_fulltext
```

See [Indexers](/docs/{{version}}/indexers) for indexer modes and cron.

## Query the search from code

PHP, REST and GraphQL all run a named search request, such as `quick_search_container` for quick search or
`catalog_view_container` for a category page, against the index of the current store view.
[Which features use the engine](/docs/{{version}}/add-a-custom-search-engine#content-which-features-use-the-engine)
lists the requests. The engine returns product IDs in ranking order, the number of matches and the aggregations that
layered navigation shows; the product data itself comes from the database.

### PHP

`Magento\Search\Api\SearchInterface::search()` takes a `Magento\Framework\Api\Search\SearchCriteria` with the request
name. Each filter binds the placeholder of the same name in the request: `search_term`, `category_ids`, `visibility`,
`price.from` and `price.to`, and the code of each filterable attribute with an option ID. A request part whose
placeholder you don't bind is dropped. This class runs the storefront quick search and loads one page of products,
in a module `Vendor_Module` in `app/code/Vendor/Module`.

`Model/ProductSearch.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Catalog\Api\Data\ProductInterface;
use Magento\Catalog\Model\Product\Visibility;
use Magento\Catalog\Model\ResourceModel\Product\CollectionFactory;
use Magento\Framework\Api\FilterBuilder;
use Magento\Framework\Api\Search\SearchCriteriaBuilderFactory;
use Magento\Search\Api\SearchInterface;

class ProductSearch
{
    public function __construct(
        private readonly SearchInterface $search,
        private readonly SearchCriteriaBuilderFactory $searchCriteriaBuilderFactory,
        private readonly FilterBuilder $filterBuilder,
        private readonly CollectionFactory $productCollectionFactory
    ) {
    }

    /**
     * Run the storefront quick search and return one page of products in ranking order.
     *
     * @return array{total: int, products: ProductInterface[]}
     */
    public function search(string $text, int $page = 1, int $pageSize = 12): array
    {
        $builder = $this->searchCriteriaBuilderFactory->create();
        $builder->addFilter($this->filterBuilder->setField('search_term')->setValue($text)->create());
        $builder->addFilter(
            $this->filterBuilder->setField('visibility')
                ->setValue([Visibility::VISIBILITY_IN_SEARCH, Visibility::VISIBILITY_BOTH])
                ->create()
        );
        // Without a sort order, the builder adds an empty one that OpenSearch rejects.
        $builder->addSortOrder('relevance', 'DESC');
        $builder->setPageSize($pageSize);
        // The search API counts pages from 0.
        $builder->setCurrentPage($page - 1);
        $criteria = $builder->create();
        $criteria->setRequestName('quick_search_container');

        $result = $this->search->search($criteria);

        $ids = [];
        foreach ($result->getItems() as $document) {
            $ids[] = (int)$document->getId();
        }

        return ['total' => $result->getTotalCount(), 'products' => $this->loadProducts($ids)];
    }

    /**
     * @param int[] $ids
     * @return ProductInterface[]
     */
    private function loadProducts(array $ids): array
    {
        if ($ids === []) {
            return [];
        }
        $collection = $this->productCollectionFactory->create();
        $collection->addIdFilter($ids)
            ->addAttributeToSelect(['name', 'url_key'])
            ->addPriceData()
            ->addUrlRewrite();

        $products = [];
        foreach ($ids as $id) {
            $product = $collection->getItemById($id);
            if ($product !== null) {
                $products[] = $product;
            }
        }

        return $products;
    }
}
```

On the test store, `search('yellow', 1, 3)` returned a total of 9, the number that `/catalogsearch/result/?q=yellow`
shows, and Simple Product 28, 29 and 31 with their prices and URLs. Page 2 returned Simple Product 35, 36 and 38.

What the class has to get right:

- **A new builder for every search.** `Magento\Framework\Api\Search\SearchCriteriaBuilder` is shared, and its
  `create()` doesn't forget the filters: a second search through the same instance sent the `search_term` filter of
  the first search as well. `SearchCriteriaBuilderFactory` gives a fresh builder.
- **A sort order.** `relevance` sorts by score; any field of the index works, such as `name`, `price` or `position`.
- **Pages from 0.** `Magento\Framework\Search\Search` starts at `currentPage * pageSize`, so page 1 of the storefront
  is `setCurrentPage(0)`.
- **The visibility filter.** The index holds the products that are visible in the catalog, in search or both. Without
  the filter, quick search also returns products that are visible in the catalog only.
- **Product data from the database.** A document carries only the product ID and the score. Load the products in one
  collection and keep the order of the IDs.

> **Warning**
> In Mage-OS 4.0.0 and 4.1.0, `SearchCriteriaBuilder::create()` adds an empty sort order when you haven't called
> `addSortOrder()`, and the search fails with `Could not perform search query.` (TODO-ISSUE). `var/log/exception.log`
> shows the OpenSearch error `No enum constant org.opensearch.search.sort.SortOrder.`. Always call `addSortOrder()`.

The search runs against the index of the current store view: `Magento\Framework\Search\Search` binds the `scope`
dimension to the ID of the current store.

### REST

`GET /V1/search` runs the same `SearchInterface::search()`. Its route in `Magento_Search/etc/webapi.xml` allows
anonymous access (`<resource ref="anonymous"/>`), so it needs no token, and
**Stores > Configuration > Services > Magento Web API > Web API Security** doesn't restrict it. With an admin token,
the request returned the same products. The store code in the URL selects the store view:

```bash
curl -sG https://app.shop.test/rest/default/V1/search \
  --data-urlencode 'searchCriteria[requestName]=quick_search_container' \
  --data-urlencode 'searchCriteria[filterGroups][0][filters][0][field]=search_term' \
  --data-urlencode 'searchCriteria[filterGroups][0][filters][0][value]=yellow' \
  --data-urlencode 'searchCriteria[filterGroups][1][filters][0][field]=visibility' \
  --data-urlencode 'searchCriteria[filterGroups][1][filters][0][value]=4' \
  --data-urlencode 'searchCriteria[pageSize]=3'
```

The response, shortened, has the product IDs with their score, the buckets with `[value, count]` pairs and the total:

```text
{"items":[{"id":28,"custom_attributes":[{"attribute_code":"_score","value":11.508897}]},
{"id":29,"custom_attributes":[...]},{"id":31,"custom_attributes":[...]}],
"aggregations":{"buckets":[{"name":"category_bucket","values":[{"value":"2","metrics":[2,9]},
{"value":"3","metrics":[3,3]},...]},{"name":"mycolor_bucket",...}],"bucket_names":[...]},
"search_criteria":{...},"total_count":9}
```

| Parameter | Effect |
|-----------|--------|
| `searchCriteria[requestName]` | The search request. Without it, the call fails with `Request name not defined.` |
| `searchCriteria[filterGroups][<n>][filters][0][field]` and `[value]` | Binds one placeholder, such as `search_term`, `category_ids`, `visibility` or an attribute code with an option ID. Use one filter group per placeholder. The value is a single string: `3,4` for `visibility` fails with `Could not perform search query.`, and an array is rejected. |
| A filter on `price.from` or `price.to` | The bounds of the price range. |
| A filter on `price_dynamic_algorithm` with the value `auto` | Adds `price_bucket` to the aggregations. |
| `searchCriteria[pageSize]` and `searchCriteria[currentPage]` | The page size and the page, counted from 0. |
| `searchCriteria[sortOrders][0][field]` and `[direction]` | The sort, such as `relevance`, `name` or `price` with `ASC` or `DESC`. Without it, the engine sorts by score. |

[REST APIs](/docs/{{version}}/rest-apis) explains tokens and the other endpoints.

### GraphQL

The GraphQL `products` query runs the requests `graphql_product_search_with_aggregation` and
`graphql_product_search`. Search for a text and ask for the fields that the engine provides:

```bash
curl -s https://app.shop.test/graphql -H 'Content-Type: application/json' -H 'Store: default' \
  -d '{"query":"{ products(search: \"yellow\", pageSize: 2, sort: {relevance: DESC}) { total_count items { sku name } aggregations { attribute_code count options { label value count } } suggestions { search } } }"}'
```

The response, shortened:

```text
{"data":{"products":{"total_count":9,"items":[{"sku":"product_dynamic_49","name":"Simple Product 49"},
{"sku":"product_dynamic_48","name":"Simple Product 48"}],"aggregations":[{"attribute_code":"price","count":4,...},
{"attribute_code":"category_uid","count":13,...},{"attribute_code":"mycolor","count":1,...},
{"attribute_code":"mysize","count":3,...}],"suggestions":[]}}}
```

- `total_count`, the order of `items` and `aggregations` come from the engine; the product fields come from the
  database. The aggregations are the price ranges, the categories and the attributes that are filterable in search.
- `sort: {relevance: DESC}` is the default when `search` is set. Equal scores are ordered by product ID in descending
  order, so the first items differ from the search results page, which orders them in ascending order.
- `suggestions` is filled when nothing matches: `products(search: "yelow")` returned `total_count` 0 and
  `[{"search":"yellow"}]`.
- The `Store` header selects the store view. A `filter` such as `{price: {from: "5"}}` or `{category_id: {eq: "3"}}`
  becomes a filter in the search request.

[GraphQL APIs](/docs/{{version}}/graphql-apis) explains the request format, headers and caching.

## Related pages

- [Indexers](/docs/{{version}}/indexers)
- [Add a custom search engine](/docs/{{version}}/add-a-custom-search-engine)
- [Installation guide](/docs/{{version}}/installation-guide)
- [Deploying to production](/docs/{{version}}/production-deployment)
- [Cache management](/docs/{{version}}/cache-management)
