---
description: Connect Mage-OS to OpenSearch, choose which product attributes are searchable, manage search terms and synonyms, and rebuild the search index.
keywords: Mage-OS, search, OpenSearch, catalog search, search engine, search weight, synonyms, search terms, catalogsearch_fulltext
---

# Search

[TOC]

Mage-OS hands quick search, advanced search and layered navigation to an external search engine. The
`catalogsearch_fulltext` indexer copies the product data into it.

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

## Related pages

- [Indexers](/docs/{{version}}/indexers)
- [Add a custom search engine](/docs/{{version}}/add-a-custom-search-engine)
- [Installation guide](/docs/{{version}}/installation-guide)
- [Deploying to production](/docs/{{version}}/production-deployment)
- [Cache management](/docs/{{version}}/cache-management)
