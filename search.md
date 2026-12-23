---
description: Connect Mage-OS to OpenSearch, query and extend the product search index from code, tune stopwords and stemming, and fix search failures.
keywords: Mage-OS, search, OpenSearch, catalog search, search engine, search weight, synonyms, search terms, catalogsearch_fulltext, SearchInterface, V1/search, GraphQL products search, search_request.xml, additionalFieldsProviderForElasticsearch, esconfig.xml, stopwords, stemmer, No alive nodes found in your cluster, read_only_allow_delete, OpenSearch HTTP auth, empty category page after outage
---

# Search

[TOC]

Mage-OS hands quick search, advanced search, category listings with their layered navigation and the GraphQL
`products` query to an external search engine. The `catalogsearch_fulltext` indexer copies the product data into it.
This page explains how to connect and tune OpenSearch, how to query the search and extend its index from code, and
what fails when the engine is [unreachable](#content-opensearch-is-unreachable).
[Add a custom search engine](/docs/{{version}}/add-a-custom-search-engine) explains how Mage-OS picks the engine and
how search requests and documents flow through it.

The original examples ran on Mage-OS 4.0.0 in developer mode with Luma
and OpenSearch 3.4.0. Mage-OS 4.1.0 leaves the search code unchanged.
The section on secured clusters covers the OpenSearch client change
in 4.2.0. A storefront check on 4.2.0 with Hyvä Default 1.5.7 and
OpenSearch 3.4 returned a page of products after reindexing.

## Search engines

OpenSearch is the default engine (`opensearch`); Mage-OS 4.2.0 is tested with OpenSearch 3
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

Use a different index prefix for every installation that shares the same OpenSearch cluster;
[Inspect the index](#content-inspect-the-index) shows the index names.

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

Reindex after you switch the engine or point it at another cluster, or the new index is empty. To check the connection
on the command line, see [OpenSearch is unreachable](#content-opensearch-is-unreachable).

### Secured clusters

A cluster with the OpenSearch security plugin, or a hosted service, asks for HTTP basic authentication and usually
TLS. Put the scheme into the host name, turn on authentication and set the user:

```bash
bin/magento config:set catalog/search/opensearch_server_hostname https://search.example.com
bin/magento config:set catalog/search/opensearch_server_port 9200
bin/magento config:set catalog/search/opensearch_enable_auth 1
bin/magento config:set catalog/search/opensearch_username magento
bin/magento config:set --lock-env catalog/search/opensearch_password 'CHANGE_ME'
bin/magento indexer:reindex catalogsearch_fulltext
```

`setup:install` takes the same values as `--opensearch-host=https://search.example.com`, `--opensearch-enable-auth=1`,
`--opensearch-username` and `--opensearch-password`.

A fresh Mage-OS 4.2.0 installation used all eight options in the table
against OpenSearch 3.10.1 with the security plugin enabled.
The PHP container trusted the cluster CA and the host
name matched the certificate. An unauthenticated request returned HTTP
401. Installation succeeded with basic authentication, the configured
timeout was 21 seconds and `indexer:reindex catalogsearch_fulltext`
created an index with the requested prefix.

- **The password** is a plain text field, stored unencrypted in `core_config_data` unless you set it with
  `--lock-env`, which writes it to `app/etc/env.php`. A value there overrides the database.
- **TLS** uses the certificate store of the system that runs PHP. Mage-OS has no setting for a CA file, a client
  certificate or skipping the verification, and the host name must match the certificate. With a self-signed
  certificate, **Test Connection** and the reindex failed with `No alive nodes found in your cluster`, the same message
  as for a stopped cluster; `curl https://search.example.com:9200` from the same server showed the cause,
  `curl: (60) SSL certificate problem: unable to get local issuer certificate`. Adding the cluster's CA to the
  system's trust store (`update-ca-trust` on the CentOS-based PHP container of the test store) fixed it.
- **A wrong user or password** fails with `Unknown 401 error from OpenSearch null`; the storefront shows
  `Could not perform search query.`
- **Other authentication**, such as API keys or AWS request signing, has no setting: Mage-OS sends only basic
  authentication.

> **Note**
> In Mage-OS 4.0.0 and 4.1.0, a password that contains `#`, `/` or `?` breaks the connection with
> `Could not parse URI: "https://magento:<password>@search.example.com:9200"`, because Mage-OS puts the credentials into
> the URL without encoding them ([mageos-magento2#537](https://github.com/mage-os/mageos-magento2/issues/537)). On
> these releases, use a password without these characters; `@`, `:`, `%` and `!` worked. Mage-OS 4.2.0 sends the
> credentials as basic authentication outside the URL.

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

Mage-OS installs `name` with the weight 5 and `sku` with 6. In the OpenSearch query, quick search matches the text
against each searchable attribute with a boost of its weight plus 1, so `name` gets 6 and `sku` 7, and against
`_search`, the field that collects all searchable text, with a boost of 2. It also matches the text as the start of a
phrase in `name` and `sku`, with the same boosts. Mage-OS boosts by nothing else: not by sales, stock, date or margin.
To rank by such data, [add it to the index](#content-add-data-to-the-product-index) and sort by it. With MSI and
**Display Out of Stock Products** set to **Yes**, the search results page sorts out-of-stock products last, before
any other sort order; category pages don't.

You don't edit `search_request.xml` to make an attribute searchable. Mage-OS generates the attribute part of the
search requests (`quick_search_container`, `advanced_search_container` and `catalog_view_container`) from these
settings in `Magento\CatalogSearch\Model\Search\RequestGenerator`; [Search requests](#content-search-requests)
explains when you need the file.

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

## Stopwords and stemming

OpenSearch analyzes the indexed text and the search text with the analyzer `default`, which Mage-OS defines for each
store view when it creates the index: the `standard` tokenizer, lowercase, ASCII folding and a stemmer for the locale
of the store view. `keyword_repeat` and `unique_stem` keep each word next to its stem. The `_analyze` API shows the
result:

```bash
curl -s -XPOST 'http://opensearch:9200/magento2_product_1/_analyze' -H 'Content-Type: application/json' \
  -d '{"analyzer":"default","text":"Yellow shoes running"}'
```

On the English store view of the test store, this returned the tokens `yellow`, `shoes`, `shoe`, `running` and `run`,
so a search for "yellows" found the same 9 products as "yellow".

Stopwords are not part of the analyzer, so the index contains them. Mage-OS removes them from the search text before
it sends the query, in `Magento\Elasticsearch\SearchAdapter\Query\Preprocessor\Stopwords`. A search for "the
yellow" reached OpenSearch as "yellow" and found 9 products; a stopword that stays in the query matches every product
whose text contains it.

Both are configured per locale, the **Locale** (`general/locale/code`) of the store view, in `etc/esconfig.xml` of
`Magento_Elasticsearch`:

| Locale | Stemmer | Stopwords file |
|--------|---------|----------------|
| `de_DE` | `german` | `stopwords_de_DE.csv` |
| `en_US` | `english` | `stopwords_en_US.csv` |
| `es_ES` | `spanish` | `stopwords_es_ES.csv` |
| `fr_FR` | `french` | `stopwords_fr_FR.csv` |
| `nl_NL` | `dutch` | `stopwords_nl_NL.csv` |
| `pt_BR` | `portuguese` | `stopwords_pt_BR.csv` |
| Any other, such as `de_CH`, `en_GB` or `it_IT` | `english` | `stopwords.csv`, an English list |

A store view in Swiss German therefore gets the English stemmer and English stopwords. To add a locale, add an
`etc/esconfig.xml` to your module. Mage-OS merges it with the core file, and the schema requires `type` and `default`
in every file:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Elasticsearch:etc/esconfig.xsd">
    <stemmer>
        <type>stemmer</type>
        <default>english</default>
        <de_CH>light_german</de_CH>
    </stemmer>
    <stopwords_file>
        <default>stopwords.csv</default>
        <de_CH>stopwords_de_CH.csv</de_CH>
    </stopwords_file>
</config>
```

The stemmer value is a `language` of the OpenSearch `stemmer` token filter. The stopword files are read from a single
directory, `etc/stopwords` of `Magento_Elasticsearch`, which the DI arguments `stopwordsModule` and
`stopwordsDirectory` of the preprocessor name. A locale whose file isn't in that directory breaks every search of its
store views: on the test store, the search results page returned HTTP 500 with `Cannot gather stats!`, thrown by
`Stopwords::getStopwordsList()`. Point the arguments at your module, in `etc/di.xml`, shown here with this entry
only:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Elasticsearch\SearchAdapter\Query\Preprocessor\Stopwords">
        <arguments>
            <argument name="stopwordsModule" xsi:type="string">Vendor_Module</argument>
            <argument name="stopwordsDirectory" xsi:type="string">stopwords</argument>
        </arguments>
    </type>
</config>
```

Then `etc/stopwords` of your module needs a file for every locale your store views use, plus `stopwords.csv`: copy the
core files you still need, such as `stopwords_en_US.csv`, and add yours. A file has one lowercase word per line; the
test module's `stopwords_de_CH.csv` is `stopwords_de_DE.csv` with "ss" in place of "ß".

What a change needs:

- **Stemmer:** it's part of the index settings. Run `bin/magento cache:clean config` and a full reindex of
  `catalogsearch_fulltext`, which creates a new index. On the test store, the `de_CH` store view's index then had
  `"default_stemmer":{"type":"stemmer","language":"light_german"}` instead of `english`, and the English store view
  kept `english`.
- **Stopwords:** they're applied to each query. Run `bin/magento cache:clean config`; no reindex. A search for
  "dass yellow" in the `de_CH` store view then reached OpenSearch as "yellow".

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, the stopword check is case-sensitive and splits the search text at spaces only, so "The
> yellow" keeps "The": on the test store it found 800 products, "the yellow" 9
> ([mageos-magento2#534](https://github.com/mage-os/mageos-magento2/issues/534)). Keep the stopword files in lowercase;
> there's no setting that changes the comparison.

Store views with different locales share the cached list:

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, the stopword list is cached under a single cache ID, `elasticsearch_stopwords`, for all
> locales once its file is older than 15 minutes. After the configuration cache is cleaned, every store view uses the
> list of the store view that was searched first
> ([mageos-magento2#535](https://github.com/mage-os/mageos-magento2/issues/535)). On the test store, after a search in
> the German store view, "the yellow" in the English store view kept "the" and found 800 products.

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

## Inspect the index

Mage-OS keeps one index per store view, named `<prefix>_product_<store id>_v<n>`, behind the alias
`<prefix>_product_<store id>`. A full reindex builds the next version, points the alias at it and deletes the old
index. Query the OpenSearch REST API from a host or container that reaches the cluster, with the prefix `magento2` and
the store ID 1:

```bash
curl -s 'http://opensearch:9200/_cat/indices/magento2_product_1*?v'
```

```text
health status index                  uuid                   pri rep docs.count docs.deleted store.size pri.store.size
yellow open   magento2_product_1_v81 lzwV8KG2Rh2zWLFFsLT1ew   1   1        816            4      2.7mb          2.7mb
```

The index is `yellow` on a single-node cluster because it asks for one replica that no other node can hold. More
requests that help when results look wrong:

| Request | Shows |
|---------|-------|
| `GET /_cat/aliases/magento2_product_1?v` | The index version the alias points to. |
| `GET /magento2_product_1/_count` | The number of documents, one per product that is enabled and visible in the catalog or search. |
| `GET /magento2_product_1/_doc/<product id>` | The document of a product, with the values Mage-OS indexed. |
| `GET /magento2_product_1/_mapping/field/<field>` | The type of a field, such as `vendor_units_sold`. |
| `GET /magento2_product_1/_settings` | The analyzers, with the stemmer and the synonyms. |

### See the queries Mage-OS sends

The search slow log of OpenSearch with a threshold of 0 logs every query against an index, with its body:

```bash
curl -s -XPUT 'http://opensearch:9200/magento2_product_1/_settings' -H 'Content-Type: application/json' \
  -d '{"index.search.slowlog.threshold.query.trace":"0ms"}'
```

OpenSearch writes the entries to its log, which in Docker is the output of the container (`docker logs <container>`),
as lines such as `[TRACE][i.s.s.query] [...] [magento2_product_1_v81][0] took[908.1micros], ... total_hits[9 hits],
... source[{"from":0,"size":1,"query":{"bool":{"should":[{"match":{"_search":{"query":"yellow",...`. The setting
belongs to the index, so a full reindex, which creates a new index, turns it off. To turn it off yourself, set it to
`null`. Use it on development and test systems; on a busy store it writes a line for every search.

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
in a module `Vendor_Module` in `app/code/Vendor/Module`; [Module development](/docs/{{version}}/module-development)
shows the files every module needs.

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
> In Mage-OS 4.0.0 to 4.2.0, `SearchCriteriaBuilder::create()` adds an empty sort order when you haven't called
> `addSortOrder()`, and the search fails with `Could not perform search query.`
> ([mageos-magento2#533](https://github.com/mage-os/mageos-magento2/issues/533)). The OpenSearch error in
> `var/log/exception.log` is `No enum constant org.opensearch.search.sort.SortOrder.` Always call `addSortOrder()`.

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

## Add data to the product index

Each product document holds the attributes that are searchable, filterable, used for sorting or visible in advanced
search, plus `category_ids`, the category positions (`position_category_<id>`) and names (`name_category_<id>`), the
prices per customer group and website (`price_<group>_<website>`) and, with MSI, `is_out_of_stock`.
[The index flow](/docs/{{version}}/add-a-custom-search-engine#content-the-index-flow) explains how the indexer builds
them. Data that isn't a product attribute goes in through two DI arguments of `Magento_Elasticsearch`, which the
OpenSearch engine uses:

- **The values:** the argument `fieldsProviders` of the virtual type `additionalFieldsProviderForElasticsearch` takes
  classes that implement `Magento\AdvancedSearch\Model\Adapter\DataMapper\AdditionalFieldsProviderInterface`.
  `getFields(array $productIds, $storeId)` returns `[<product ID> => [<field> => <value>]]` for each batch of products.
  Core registers `categories` and `prices`.
- **The mapping:** the argument `providers` of the virtual type `elasticsearch5FieldProvider` takes classes that
  implement `Magento\Elasticsearch\Model\Adapter\FieldMapper\Product\FieldProviderInterface`. `getFields()` returns
  `[<field> => ['type' => <type>]]`; Mage-OS adds it to the mapping when it creates the index. Core registers `static`
  and `dynamic`.

The following example adds `vendor_units_sold`, the number of units ordered per product, to sort the catalog by best
sellers.

`Model/Search/UnitsSoldFieldsProvider.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Search;

use Magento\AdvancedSearch\Model\Adapter\DataMapper\AdditionalFieldsProviderInterface;
use Magento\Framework\App\ResourceConnection;

/**
 * Adds the number of units ordered per product to the documents of the product index.
 */
class UnitsSoldFieldsProvider implements AdditionalFieldsProviderInterface
{
    public const FIELD = 'vendor_units_sold';

    public function __construct(
        private readonly ResourceConnection $resourceConnection
    ) {
    }

    /**
     * @param int[] $productIds
     * @param int $storeId
     * @return array<int, array<string, int>>
     */
    public function getFields(array $productIds, $storeId)
    {
        $connection = $this->resourceConnection->getConnection();
        $select = $connection->select()
            ->from(
                $this->resourceConnection->getTableName('sales_order_item'),
                ['product_id', 'units' => new \Zend_Db_Expr('SUM(qty_ordered)')]
            )
            ->where('product_id IN (?)', $productIds)
            ->group('product_id');
        $sold = $connection->fetchPairs($select);

        $fields = [];
        foreach ($productIds as $productId) {
            $fields[$productId] = [self::FIELD => (int)($sold[$productId] ?? 0)];
        }

        return $fields;
    }
}
```

The provider returns a value for every product, so that products without orders sort as 0 instead of missing.

`Model/Search/UnitsSoldFieldMapping.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Search;

use Magento\Elasticsearch\Model\Adapter\FieldMapper\Product\FieldProviderInterface;

/**
 * Declares the type of the vendor_units_sold field in the index mapping.
 */
class UnitsSoldFieldMapping implements FieldProviderInterface
{
    public function getFields(array $context = []): array
    {
        return [UnitsSoldFieldsProvider::FIELD => ['type' => 'integer']];
    }
}
```

`etc/di.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <virtualType name="additionalFieldsProviderForElasticsearch"
                 type="Magento\AdvancedSearch\Model\Adapter\DataMapper\AdditionalFieldsProvider">
        <arguments>
            <argument name="fieldsProviders" xsi:type="array">
                <item name="vendor_units_sold" xsi:type="object">Vendor\Module\Model\Search\UnitsSoldFieldsProvider</item>
            </argument>
        </arguments>
    </virtualType>
    <virtualType name="elasticsearch5FieldProvider"
                 type="Magento\Elasticsearch\Model\Adapter\FieldMapper\Product\CompositeFieldProvider">
        <arguments>
            <argument name="providers" xsi:type="array">
                <item name="vendor_units_sold" xsi:type="object">Vendor\Module\Model\Search\UnitsSoldFieldMapping</item>
            </argument>
        </arguments>
    </virtualType>
</config>
```

List `Magento_Elasticsearch` and `Magento_OpenSearch` in the `<sequence>` of `etc/module.xml`. Rebuild the index, which
creates a new index with the new mapping, and check the mapping and a document:

```bash
bin/magento indexer:reindex catalogsearch_fulltext
curl -s 'http://opensearch:9200/magento2_product_1/_mapping/field/vendor_units_sold'
curl -s 'http://opensearch:9200/magento2_product_1/_doc/2?_source_includes=sku,vendor_units_sold'
```

```text
{"magento2_product_1_v81":{"mappings":{"vendor_units_sold":{"full_name":"vendor_units_sold","mapping":{"vendor_units_sold":{"type":"integer"}}}}}}
{"_index":"magento2_product_1_v81","_id":"2",...,"found":true,"_source":{"vendor_units_sold":80,"sku":"product_dynamic_2"}}
```

Without the mapping class, OpenSearch maps a new field through the dynamic templates of the index: a whole number
becomes `integer`, but a string becomes `text` copied into `_search`, the field that quick search matches, so it is
searched as if it were a searchable attribute. Declare a type for every field you add, such as `keyword` for a string
that you filter or sort on.

Mage-OS writes the value when it writes the product's document: in a full reindex, and when the product is reindexed
after a change to it. An order doesn't save the product. For data that changes on its own, schedule a full reindex
or reindex the affected products with
`$indexerRegistry->get('catalogsearch_fulltext')->reindexList($productIds)`; on the test store this updated
`vendor_units_sold` of the given products right away.

### Sort by the field

The search API and REST sort by any field of the index: `sortOrders[0][field]=vendor_units_sold` works as soon as the
field is indexed. The storefront offers the sort orders that
`Magento\Catalog\Model\Config::getAttributeUsedForSortByArray()` returns, so add yours there with a plugin.

`Plugin/AddBestsellerSortOption.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Plugin;

use Magento\Catalog\Model\Config;
use Vendor\Module\Model\Search\UnitsSoldFieldsProvider;

class AddBestsellerSortOption
{
    /**
     * @param array<string, mixed> $options
     * @return array<string, mixed>
     */
    public function afterGetAttributeUsedForSortByArray(Config $subject, array $options): array
    {
        $options[UnitsSoldFieldsProvider::FIELD] = __('Best Sellers');

        return $options;
    }
}
```

`etc/frontend/di.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Catalog\Model\Config">
        <plugin name="vendor_module_bestseller_sort" type="Vendor\Module\Plugin\AddBestsellerSortOption"/>
    </type>
</config>
```

Delete the generated interceptor of `Magento\Catalog\Model\Config` afterwards (`rm -rf generated/code/*`); until then
the plugin doesn't run ([Apply a change](/docs/{{version}}/di_xml#content-apply-a-change) explains why). Luma's
**Sort By** list on category and search result pages then has **Best Sellers**, and
`/category-1.html?product_list_order=vendor_units_sold&product_list_dir=desc` listed the products with 80, 75 and 5
units first. The collection passes the sort to the engine, which received
`"sort":[{"vendor_units_sold":{"order":"desc"}},...]`. A category whose **Available Product Listing Sort By** is
restricted shows only the options selected there.

GraphQL accepts only the fields of `ProductAttributeSortInput` in `sort`; `sort: {vendor_units_sold: DESC}` fails with
`Field "vendor_units_sold" is not defined by type "ProductAttributeSortInput".` Add the field to the input type in
`etc/schema.graphqls`, and the sort reaches the engine:

```graphql
input ProductAttributeSortInput {
    vendor_units_sold: SortEnum @doc(description: "Sort by the number of units ordered.")
}
```

## Search requests

`etc/search_request.xml` declares the named search requests: their queries (`boolQuery`, `matchQuery`,
`filteredQuery`), filters (`termFilter`, `rangeFilter`, `wildcardFilter`) and buckets (`termBucket`, `dynamicBucket`),
with placeholders such as `$search_term$` that the caller binds. Mage-OS merges the files of all modules by the request
name in `query` and, within a request, by the names of queries, filters and buckets. Read
`Magento/CatalogSearch/etc/search_request.xml` and `Magento/CatalogGraphQl/etc/search_request.xml` as models.

Use attribute settings, not `search_request.xml`, for product attributes. Mage-OS generates the filter, the bucket
and the text match of each attribute for `quick_search_container`, `catalog_view_container` and
`advanced_search_container` from **Use in Search**, **Use in Layered Navigation** and the other settings in
[Choose the searchable attributes](#content-choose-the-searchable-attributes). Write `search_request.xml` when you
need:

- a filter or a bucket on a field that isn't a product attribute, such as a field you
  [added to the index](#content-add-data-to-the-product-index), in a core request;
- a request of your own, with its own filters and buckets, for a block, a feed or an API client.

This file declares `vendor_bestsellers`, which returns the products of a category with a minimum number of units sold
and counts them per category, and adds the same filter to quick search.

`etc/search_request.xml`:

```xml
<?xml version="1.0"?>
<requests xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:noNamespaceSchemaLocation="urn:magento:framework:Search/etc/search_request.xsd">
    <request query="vendor_bestsellers" index="catalogsearch_fulltext">
        <dimensions>
            <dimension name="scope" value="default"/>
        </dimensions>
        <queries>
            <query xsi:type="boolQuery" name="vendor_bestsellers" boost="1">
                <queryReference clause="must" ref="category"/>
                <queryReference clause="must" ref="visibility"/>
                <queryReference clause="must" ref="units_sold"/>
            </query>
            <query xsi:type="filteredQuery" name="category">
                <filterReference clause="must" ref="category_filter"/>
            </query>
            <query xsi:type="filteredQuery" name="visibility">
                <filterReference clause="must" ref="visibility_filter"/>
            </query>
            <query xsi:type="filteredQuery" name="units_sold">
                <filterReference clause="must" ref="units_sold_filter"/>
            </query>
        </queries>
        <filters>
            <filter xsi:type="termFilter" name="category_filter" field="category_ids" value="$category_ids$"/>
            <filter xsi:type="termFilter" name="visibility_filter" field="visibility" value="$visibility$"/>
            <filter xsi:type="rangeFilter" name="units_sold_filter" field="vendor_units_sold"
                    from="$units_sold.from$" to="$units_sold.to$"/>
        </filters>
        <aggregations>
            <bucket name="category_bucket" field="category_ids" xsi:type="termBucket">
                <metrics>
                    <metric type="count"/>
                </metrics>
            </bucket>
        </aggregations>
        <from>0</from>
        <size>10000</size>
    </request>
    <request query="quick_search_container" index="catalogsearch_fulltext">
        <queries>
            <query xsi:type="boolQuery" name="quick_search_container">
                <queryReference clause="must" ref="units_sold"/>
            </query>
            <query xsi:type="filteredQuery" name="units_sold">
                <filterReference clause="must" ref="units_sold_filter"/>
            </query>
        </queries>
        <filters>
            <filter xsi:type="rangeFilter" name="units_sold_filter" field="vendor_units_sold"
                    from="$units_sold.from$" to="$units_sold.to$"/>
        </filters>
    </request>
</requests>
```

- `index="catalogsearch_fulltext"` selects the product index; `<dimension name="scope">` is replaced by the store ID.
- The `boolQuery` named like the request is the root. Its `queryReference` entries point to the other queries, and
  `filteredQuery` entries wrap the filters.
- A range filter takes its bounds from `<name>.from` and `<name>.to`. A query, filter or bucket whose placeholders
  the caller doesn't bind is dropped, so both requests also work without the units sold filter.
- `<size>` is the page size when the caller sets none.

The second `<request>` has only the parts it adds: Mage-OS merges its query reference, query and filter into the core
`quick_search_container`. The storefront quick search didn't change, because it never binds `units_sold`.

Clean the configuration cache (`bin/magento cache:clean config`) and run the request through REST, or through
`SearchInterface` with the same filter names, `setRequestName('vendor_bestsellers')` and
`addSortOrder('vendor_units_sold', 'DESC')`:

```bash
curl -sG https://app.shop.test/rest/default/V1/search \
  --data-urlencode 'searchCriteria[requestName]=vendor_bestsellers' \
  --data-urlencode 'searchCriteria[filterGroups][0][filters][0][field]=category_ids' \
  --data-urlencode 'searchCriteria[filterGroups][0][filters][0][value]=3' \
  --data-urlencode 'searchCriteria[filterGroups][1][filters][0][field]=units_sold.from' \
  --data-urlencode 'searchCriteria[filterGroups][1][filters][0][value]=1' \
  --data-urlencode 'searchCriteria[sortOrders][0][field]=vendor_units_sold' \
  --data-urlencode 'searchCriteria[sortOrders][0][direction]=DESC'
```

The test store returned the products 2, 1 and 3 (80, 75 and 5 units) and `category_bucket` with their categories.
OpenSearch received this query, as its [slow log](#content-see-the-queries-mage-os-sends) shows:

```text
{"from":0,"size":10000,"query":{"bool":{"must":[{"term":{"category_ids":{"value":"3","boost":1.0}}},
{"range":{"vendor_units_sold":{"from":"1","to":null,"include_lower":true,"include_upper":true,"boost":1.0}}}],
"adjust_pure_negative":true,"boost":1.0}},"stored_fields":"_none_","docvalue_fields":[{"field":"_id"},
{"field":"_score"}],"sort":[{"vendor_units_sold":{"order":"desc"}}],"track_total_hits":2147483647,
"aggregations":{"category_bucket":{"terms":{"field":"category_ids","size":500,"min_doc_count":1,...}}}}
```

With `units_sold.from` bound, the quick search request returned only the products with sales: 3 of the 801 products
that match "simple". The errors you get from a request:

| Message | Cause |
|---------|-------|
| `Request name '<name>' doesn't exist.` | No `search_request.xml` declares the request, or the configuration cache is old. |
| `The request query and filters aren't set. Verify the query and filters and try again.` | No placeholder of the request was bound, so every query was dropped. |
| `Could not perform search query.` | OpenSearch rejected the query, for example a field with the wrong type; `var/log/exception.log` has its answer. |

## Troubleshooting

The failures below were reproduced on the test store in developer mode, where the storefront shows the exception on
the page. In production mode, only category pages and the search results page were tested.

### OpenSearch is unreachable

With the OpenSearch container stopped, the store behaved like this:

| Where | What happened |
|-------|---------------|
| Category pages with layered navigation, advanced search, REST `/V1/search` | HTTP 500 with `Could not perform search query.` |
| Category pages without layered navigation | HTTP 200 with "We can't find products matching the selection." These pages can [stay empty after the outage](#content-category-pages-stay-empty-after-an-outage). |
| Search results page, autocomplete (`/search/ajax/suggest/`) | HTTP 500 with `No alive nodes found in your cluster` |
| Home page, product pages | Loaded normally. |
| GraphQL `products` | `total_count` 0 and no items, without an error and with `Cache-Control: no-store`. A `filter` on `sku` returned nothing either, so a headless storefront shows empty listings and missing products. |
| Saving a product in the Admin or through REST | With `catalogsearch_fulltext` in **Update on Save**, the save failed with `The stock item was unable to be saved. Please try again.` and nothing was saved. In **Update by Schedule**, the save worked and the change waited in the changelog. |
| **Test Connection** in the Admin | **Connection failed! Test again?** and a dialog with `No alive nodes found in your cluster`. |
| `bin/magento indexer:reindex catalogsearch_fulltext` | `Catalog Search index process error during indexation process:` and `Could not ping search engine: No alive nodes found in your cluster`, exit code 1. The index is then **Reindex required**. |
| `bin/magento setup:upgrade` | `Upgrade failed: Could not validate a connection to the OpenSearch. No alive nodes found in your cluster`, exit code 1. |
| `var/log/exception.log` | A `main.CRITICAL` entry with the `NoNodesAvailableException` of the OpenSearch client, `No alive nodes found in your cluster`, for every failed request. The failed product save also wrote `main.ERROR: Could not ping search engine: ...` to `var/log/system.log`. |

In production mode, all category pages returned HTTP 200 with the empty listing, and the search results page returned
HTTP 200 without a product list. The errors were only in `var/log/exception.log`, so a check of the status code alone
doesn't notice the outage.

Check the connection from the PHP container or server, with the host and port from
`bin/magento config:show catalog/search`:

```bash
curl -s 'http://opensearch:9200/_cluster/health?pretty'
```

A cluster that answers returns its `status`: `green`, or `yellow` on a single node. If it doesn't answer, start
OpenSearch or fix the host name, port or firewall. On the test store, search and category pages with layered navigation
worked again as soon as OpenSearch was back, because the index was still there. Then rebuild the index, which the failed
attempts marked as invalid, with `bin/magento indexer:reindex catalogsearch_fulltext`. Keep `catalogsearch_fulltext` in
**Update by Schedule** in production, so that an outage doesn't stop product saves.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, **OpenSearch Server Timeout** (`catalog/search/opensearch_server_timeout`) applies only
> to the connection check (ping) of **Test Connection** and the indexer; search and indexing requests have no timeout
> ([magento/magento2#41045](https://github.com/magento/magento2/issues/41045)). With the OpenSearch
> container paused, a category page waited 136 seconds, as long as the pause lasted, and **Test Connection** gave up
> after 15 seconds. An OpenSearch that accepts connections but doesn't answer ties up PHP workers until it recovers.

### Category pages stay empty after an outage

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, a category page without layered navigation that is opened while OpenSearch is unreachable
> goes into the full page cache with an empty listing. It stays empty after OpenSearch is back
> ([magento2#38284](https://github.com/magento/magento2/issues/38284)). The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/602) is unreleased.

This affects categories with **Anchor** set to **No**, with the built-in page cache and with Varnish. On categories with
layered navigation, the filter block fails too, which keeps the page out of the cache.

After an outage, remove the empty pages from the cache:

```bash
bin/magento cache:clean full_page
```

On the test store, a full reindex of `catalogsearch_fulltext` removed them as well.

With the fix, Mage-OS doesn't cache a category page when loading its products throws an exception. During the outage,
shoppers still see the empty listing. The first request after it shows the products again. Two things to know:

- During an outage, every request for these pages reaches PHP and waits for the search to fail. With the OpenSearch
  container stopped, that took about 16 seconds per request on the test store.
- A PHP error while the products load, such as a `TypeError` in a plugin, no longer looks like an empty category. The
  page returns HTTP 500 and the error is logged.

The fix doesn't cover responses that Mage-OS treats as an empty result: status 429, which OpenSearch sends when its
circuit breaker rejects a query for lack of memory, and a missing index. These empty pages are still cached, also for
categories with layered navigation. Clean the page cache once the cause is fixed.

To backport the fix, create a patch for `mage-os/module-catalog` from a clone of `mage-os/mageos-magento2` next to your
project. Run these commands from the project root:

```bash
mkdir -p patches
git -C ../mageos-magento2 diff --relative=app/code/Magento/Catalog \
    '08b96a2f8ab^1' 08b96a2f8ab -- '*/Block/Product/ListProduct.php' > patches/category-page-cache.patch
```

[Apply the patch with Composer](/docs/{{version}}/recommended-development-workflows#content-patch-code-in-vendor) and
run `bin/magento cache:flush`. To check it on a development store, stop OpenSearch, open a category with **Anchor** set
to **No**, start OpenSearch again and reload the page. It then lists the products.

### The index is read-only

When the disk of an OpenSearch node passes the flood-stage watermark, 95 % by default, OpenSearch puts the block
`index.blocks.read_only_allow_delete` on its indices, and removes it when the disk usage falls below the high
watermark again. To reproduce this without filling the disk, the test store turned off the disk check
(`cluster.routing.allocation.disk.threshold_enabled: false`), which otherwise removed the block within seconds, and
set the block on the index by hand:

- Searching kept working.
- Saving a product returned success, but its document wasn't updated and nothing was logged.
- A full reindex failed with `Catalog Search index process error during indexation process:` followed by
  `{"error":{"root_cause":[{"type":"cluster_block_exception","reason":"index [magento2_product_1_v86] blocked by:
  [TOO_MANY_REQUESTS/12/disk usage exceeded flood-stage watermark, index has read-only-allow-delete block];"}],...,
  "status":429}`. It left the new index `magento2_product_1_v87` behind, without the alias.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, the incremental indexing of `catalogsearch_fulltext` ignores the errors in the response of
> OpenSearch's bulk request, so a product change that OpenSearch rejects is lost without an error or a log entry
> ([mageos-magento2#536](https://github.com/mage-os/mageos-magento2/issues/536)). Run a full reindex after a read-only
> index or any other indexing problem was fixed.

Check the disk and the blocks:

```bash
curl -s 'http://opensearch:9200/_cat/allocation?v'
curl -s 'http://opensearch:9200/magento2_product_*/_settings?filter_path=**.blocks'
```

Free disk space, remove the block if OpenSearch hasn't done so yet, and rebuild the index:

```bash
curl -s -XPUT 'http://opensearch:9200/magento2_product_*/_settings' -H 'Content-Type: application/json' \
  -d '{"index.blocks.read_only_allow_delete":null}'
bin/magento indexer:reindex catalogsearch_fulltext
```

On the test store, the reindex removed both old versions and the document had the lost change.

### Empty results after changing the index prefix

Changing **OpenSearch Index Prefix** (`catalog/search/opensearch_index_prefix`) marks `catalogsearch_fulltext` as
**Reindex required**, and Mage-OS searches the new alias, such as `shop2_product_1`, which doesn't exist until the next
reindex. On the test store:

- Category pages returned HTTP 200 with "We can't find products matching the selection."
- The search results page returned HTTP 500 with `{"error":{"root_cause":[{"type":"index_not_found_exception",
  "reason":"no such index [shop2_product_1]",...`.
- GraphQL `products` returned `total_count` 0; REST `/V1/search` returned `Could not perform search query.`

`bin/magento indexer:reindex catalogsearch_fulltext` creates the indices with the new prefix. The indices with the old
prefix stay; delete them with `curl -XDELETE 'http://opensearch:9200/<old prefix>_product_*'` unless another
installation still uses them. A store pointed at another cluster shows the same symptoms until the reindex.

### Page numbers far past the last result

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, a request more than 10,000 products into the
> results and past their end fails. An example is page 1000 with 12 products
> per page in a small category
> ([magento2#41770](https://github.com/magento/magento2/issues/41770)).
> The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/539)
> is unreleased.

`var/log/exception.log` then contains `Trying to access array offset on false` from
`Magento\OpenSearch\SearchAdapter\Adapter`. The response depends on the page. The example has
20,500 results, 1025 pages of 20 in GraphQL:

| Request | Mage-OS 4.0.0 to 4.2.0 | With the fix |
|---------|------------------------|--------------|
| Category or search page, `?p=100000000` | HTTP 500 in developer mode | The [response for pages past the last page](/docs/{{version}}/cache-management#content-pages-past-the-last-page): a 301 to the last page, or a 410 |
| GraphQL `products` with `currentPage: 100000000` | `total_count` is `0` and `items` is empty, as if nothing matched | The error `currentPage value 100000000 specified is greater than the 1025 page(s) available.` |

If your GraphQL client reads an empty result as the end of the list, handle this error as well, or stop at
`page_info.total_pages`. Smaller page numbers past the end already return the error.

With the fix, OpenSearch answers such a request with one search query. Without it, Mage-OS reads through all results
first, in steps of 10,000.

### The search index is stuck

`bin/magento indexer:status` shows the state of `catalogsearch_fulltext`:

| Status | Meaning and fix |
|--------|-----------------|
| **Reindex required** | The index is invalid, after a change to the engine, the prefix, a searchable attribute or a synonym group, or after a failed reindex. The `indexer_reindex_all_invalid` cron job rebuilds it; run `bin/magento indexer:reindex catalogsearch_fulltext` to do it now. |
| **Processing** | A reindex is running, or one was killed (out of memory, a deployment, a server restart). |
| **Update by Schedule** with a backlog, such as `idle (29 in backlog)` | Changes wait for the `indexer_update_all_views` cron job. A backlog that doesn't shrink means cron doesn't run or OpenSearch rejects the updates. [Indexers](/docs/{{version}}/indexers) explains the cron jobs. |

After a killed reindex, the status stays **Processing** and every new reindex stops with
`Catalog Search index is locked by another reindex process. Skipping.` and exit code 1. Cron doesn't rebuild it either,
because it rebuilds only invalid indexes. Make sure no reindex is running, then reset the state and rebuild:

```bash
bin/magento indexer:reset catalogsearch_fulltext
bin/magento indexer:reindex catalogsearch_fulltext
```

With `'indexer' => ['use_application_lock' => true]` in `app/etc/env.php`, Mage-OS holds a lock while it reindexes and
reports an index without the lock as **Reindex required**, so a killed reindex no longer blocks the next one; on the
test store, the next reindex then worked without a reset. A killed full reindex can also leave a partial index version
that no alias points to: `_cat/indices` lists it next to the current one. Delete it with
`curl -XDELETE 'http://opensearch:9200/<index>'`.

## Third-party search services

On a project that uses a hosted search service, check `bin/magento config:show catalog/search/engine` first. Most
services don't replace the engine: they copy the catalog with their own indexer and replace the search box and result
pages in the browser, while Mage-OS keeps using OpenSearch for GraphQL, layered navigation and everything else the
service leaves alone. Keep OpenSearch running and indexed on such projects; everything on this page applies to it.
[Hosted search services](/docs/{{version}}/add-a-custom-search-engine#content-hosted-search-services) explains the
pattern, and [Add a custom search engine](/docs/{{version}}/add-a-custom-search-engine) what a service that does
replace the engine registers.

## Related pages

- [Add a custom search engine](/docs/{{version}}/add-a-custom-search-engine): how Mage-OS picks the engine, the query
  and index flows, hosted search services
- [Indexers](/docs/{{version}}/indexers)
- [REST APIs](/docs/{{version}}/rest-apis)
- [GraphQL APIs](/docs/{{version}}/graphql-apis)
- [di.xml](/docs/{{version}}/di_xml)
- [Installation guide](/docs/{{version}}/installation-guide)
- [Deploying to production](/docs/{{version}}/production-deployment)
- [Cache management](/docs/{{version}}/cache-management)

## Frequently asked questions

### Does GET /V1/search need a token?

No. Its route allows anonymous access, and **Web API Security** doesn't restrict it, so anyone can search the
catalog through it, as on the storefront. A request with an admin token returns the same result.

### Why does my search through SearchInterface return the second page?

The search API counts pages from 0: `Magento\Framework\Search\Search` starts at `currentPage * pageSize`. Pass
`setCurrentPage(0)` for the first page, as the storefront collection does with `page - 1`. REST `/V1/search` counts the
same way.

### Why does "The yellow" find almost every product when "the yellow" finds a few?

Mage-OS removes stopwords from the search text before it queries OpenSearch, but the comparison is case-sensitive, so
"The" stays in the query and matches every product whose text contains "the". On the test store, the two searches
found 800 and 9 products.

### Do I need a reindex after changing stopwords or the stemmer?

Stopwords no: they're removed from each query, so cleaning the configuration cache is enough. The stemmer yes: it's
part of the index settings, so it takes effect with the next full reindex of `catalogsearch_fulltext`.

### Why does GraphQL return no products while category pages show an error?

The GraphQL `products` query catches the error of the search engine and returns `total_count` 0 without an `errors`
entry, and without caching the response. Check the engine as described in
[OpenSearch is unreachable](#content-opensearch-is-unreachable).

### Why does indexer:reindex say the index is locked by another reindex process?

A reindex was killed and left the indexer in the state **Processing**. If no reindex is running, run
`bin/magento indexer:reset catalogsearch_fulltext` and reindex. With `indexer/use_application_lock` set in
`app/etc/env.php`, Mage-OS detects a killed reindex itself.

### Does OpenSearch Server Timeout protect the storefront from a slow cluster?

No. In Mage-OS 4.0.0 to 4.2.0 the timeout applies only to the connection check (ping) of **Test Connection**
and the indexer. On the test store, a category page waited as long as OpenSearch was paused, 136 seconds.
