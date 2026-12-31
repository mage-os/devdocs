---
description: The tools in Mago 1.2.0 on Mage-OS 4.2.0, their actions and ACL resources, slash commands, answer widgets and documentation search.
keywords: Mage-OS, Mago, skills, tools, slash commands, answer widgets, docs_search, order_manager, config_writer, page_form
---

# Mago skills and commands

[TOC]

This page lists what Mago can do without any extra module. [Mago AI assistant](/docs/{{version}}/mago-ai-assistant)
explains how a tool call runs, and [Build a tool](/docs/{{version}}/mago-build-a-tool) shows how to add your own.
The tool and action lists come from the registry on a Mage-OS 4.2.0 store with Mago 1.2.0. The chat and slash
command examples ran on Mage-OS 4.0.0 with Mago 1.1.0, the version Mage-OS 4.1.0 also ships.

## Built-in tools

Mago 1.2.0 defines 28 built-in tools. On the test store with Multi-Source Inventory, `getAllTools()` returned 27,
including `stock_level_msi` in place of `stock_level`. The four new tools are `dead_stock`, `category_data`,
`layered_navigation` and `product_links`. Actions in **bold** need `MagoAssistant_Mago::assistant_write` and
confirmation. [Magento resources](#content-magento-resources) lists the ACL resource each tool needs in addition.

### Sales, customers and stock

| Tool | Actions |
|------|---------|
| `sales_data` | `revenue_summary` `top_products` `top_refunded` `order_count` |
| `order_manager` | `get_document` `list_documents` **`add_comment`** **`update_status`** **`create_shipment`** **`create_invoice`** **`create_creditmemo`** **`cancel`** **`resend_confirmation`** |
| `customer_data` | `count` `recent_signups` `top_spenders` `lookup_customer` |
| `dead_stock` | `obsolete` `slow_moving` |
| `stock_level_msi` | No actions. Takes one SKU and returns the quantity per source and the salable quantity per stock. |
| `stock_level` | No actions. Takes one SKU and returns its catalog stock item. |

`order_manager` handles orders, invoices, shipments and credit memos. Its credit memo is an offline one: it records the
refund and returns no money through the payment provider. `customer_data` only reads. `stock_level_msi` is offered when
the inventory modules are enabled, `stock_level` when they are not.

> **Note**
> These additions are merged on Mago's `release` branch
> ([mago#488](https://github.com/mago-assistant/mago/pull/488)) and are unreleased. Mago 1.2.0 does not have them.
>
> - `sales_data` gets a read action `customer_products`. It lists the products one customer bought in a period, most
>   ordered first, with the quantity, the number of orders and the last order date. The customer is an e-mail address or
>   a customer id. Mago looks a name up with `customer_data` first. Canceled and closed orders do not count.
> - `get_document` returns the lines of an order: SKU, name, quantity, price and row total, up to 50 lines. Child items
>   of configurable and bundle products are left out.

### Catalog and content

| Tool | Actions |
|------|---------|
| `product_data` | `search` `get_by_sku` `count` `low_stock` `attribute_fill_rate` `missing_images` |
| `category_data` | `empty_categories` `uncategorized_products` `search_categories` |
| `layered_navigation` | `list_filters` `audit_filters` `cleanup_options` **`update_filter`** **`rename_filter`** **`delete_options`** **`merge_options`** |
| `product_links` | `get_links` **`add_links`** **`remove_links`** **`set_positions`** |
| `product_debug` | `diagnose` `media_gallery` |
| `product_management` | `list_attribute_sets` `get_attribute_options` `list_categories` **`create_product`** **`add_configurable_variants`** |
| `content_generator` | **`generate_description`** **`generate_meta`** **`generate_short_description`** |
| `cms_data` | `list_pages` `get_page` `list_blocks` `get_block` **`update_page`** **`create_page`** **`update_block`** **`create_block`** |
| `review_manager` | `list_pending` `list_approved` `get_stats` **`approve`** **`reject`** |
| `url_rewrite_manager` | `search` **`create`** **`delete`** |

### Marketing

| Tool | Actions |
|------|---------|
| `coupon_manager` | `list_rules` `get_rule` `find_rule_targets` **`create_coupon`** **`create_rule`** **`update_rule`** **`deactivate_rule`** |
| `catalog_price_rules` | `list_rules` `get_rule` **`create_rule`** **`update_rule`** **`deactivate_rule`** **`apply_rules`** |

### Configuration and system

| Tool | Actions |
|------|---------|
| `config_reader` | No actions. Reads one path at one scope. |
| `config_writer` | No actions. **Writes one path at one scope.** |
| `cache_manager` | `status` **`flush`** **`flush_type`** |
| `indexer_manager` | `status` **`set_mode`** **`reindex`** **`reindex_all`** |
| `cron_status` | `list_running` `list_schedule` `list_failed` `health_check` **`schedule_job`** |
| `module_version` | `get_version` |
| `bulk_status` | No actions. Reads the state of one queued bulk operation, such as a reindex. |

`config_reader` and `config_writer` refuse credentials, payment settings and Mago's own settings. `indexer_manager`
offers `reindex` and `reindex_all` to the model only when **Allow reindexing** is on.

### Help and the open page

| Tool | Actions |
|------|---------|
| `admin_navigator` | No actions. Searches Admin pages, or links to one record. |
| `docs_search` | `search` `get_doc` |
| `page_form` | `describe_form` `read_fields` **`write_fields`** |

`page_form` reads the Admin form that is open in the browser and can put new values into its fields. It does not save:
the Admin user reviews the fields and clicks **Save**. According to the tool's description, customer, customer address,
order and Admin user forms are excluded. See `docs/form-access.md` in the module.

On Mago 1.2.0, passing a CMS page form to the form actions returned the
title field from `describe_form` and its unsaved text from `read_fields`.
For `write_fields`, pass the current `form_namespace`, `entity_id` and
`store_id` with `changes`. A missing target failed the check. A matching
target returned a `form_write` directive and left the saved title intact.

### Magento resources

Besides the assistant resources, each tool needs the Magento ACL resource of its data:

| Magento resource | Tools |
|------------------|-------|
| `Magento_Sales::sales` | `sales_data` |
| `Magento_Sales::sales_order` | `order_manager` |
| `Magento_Customer::manage` | `customer_data` |
| `Magento_Catalog::products` | `product_data` `product_debug` `product_management` `product_links` `content_generator` `stock_level` `stock_level_msi` |
| `Magento_Catalog::categories` | `category_data` |
| `Magento_Catalog::attributes_attributes` | `layered_navigation` |
| `Magento_Reports::report_products` | `dead_stock` |
| `Magento_Cms::page` | `cms_data`, to read pages |
| `Magento_Cms::save` | `cms_data`, to create and change pages |
| `Magento_Cms::block` | `cms_data`, to read and write blocks |
| `Magento_Review::reviews_all` | `review_manager` |
| `Magento_UrlRewrite::urlrewrite` | `url_rewrite_manager` |
| `Magento_SalesRule::quote` | `coupon_manager` |
| `Magento_CatalogRule::promo_catalog` | `catalog_price_rules` |
| `Magento_Backend::cache` | `cache_manager`, for `status` |
| `Magento_Backend::flush_cache_storage` | `cache_manager`, for `flush` |
| `Magento_Backend::refresh_cache_type` | `cache_manager`, for `flush_type` |
| `Magento_Indexer::index` | `indexer_manager`, for `status` |
| `Magento_Indexer::changeMode` | `indexer_manager`, for `set_mode` |
| `Magento_Indexer::invalidate` | `indexer_manager`, for `reindex` and `reindex_all` |
| `Magento_Config::dev` | `cron_status` `module_version` |
| `Magento_Backend::admin` | `admin_navigator` `docs_search` `page_form` |

`config_reader` and `config_writer` look the path up in `system.xml` and need the resource of its section, for example
`Magento_Payment::payment` for a payment setting. `page_form` also needs the resource of the Admin page that is open.
`bulk_status` needs `Magento_Logging::system_magento_logging_bulk_operations`.

> **Note**
> This change is merged on Mago's `release` branch ([mago#491](https://github.com/mago-assistant/mago/pull/491)) and is
> unreleased. In Mago 1.2.0, `coupon_manager` also needs `Magento_Catalog::categories` to find a category for a cart
> price rule, and `Magento_Catalog::attributes_attributes` to find a product attribute or its options. After the change,
> `Magento_SalesRule::quote` is enough for both, as in Magento's own cart price rule form.

### Calls that were run

These tool calls were made on the test store. A scripted fake provider chose them, so they show what the tools do, not
which tool a real model picks.

| Message | Tool call | Result |
|---------|-----------|--------|
| How many products do we have? | `product_data` with `count` | 2,040 products, all enabled |
| What are our best sellers? | `sales_data` with `top_products` | One product with SKU, name, quantity and revenue |
| Who placed order 000000001? | `order_manager` with `get_document` | The order, with number, name, e-mail and Admin link as tokens |
| What is the admin email of the store? | `config_reader` on `trans_email/ident_general/email` | The general contact address as a token |
| Set the free shipping threshold to 75 | `config_writer` | A confirmation card, then the new value in `core_config_data` |
| Cancel order 000000001 | `order_manager` with `cancel` | A card with the consequences and a tick box |
| How do I set up a cart price rule? | `docs_search` with `search` | Matching pages of the indexed documentation |

## Slash commands

Typing `/` in the chat input opens a menu. It lists the commands below and the skills the Admin user may use, each
marked as `read` or `writes`. Commands are run by Mago itself. The read commands need no provider.

| Command | What happened on the test store |
|---------|---------------------------------|
| `/help` | A table of the commands the user may run. |
| `/cache` | The usage of the cache commands. |
| `/cache status` | A table of all cache types and whether they are enabled. |
| `/cache clean <type> [type...]` | A confirmation card for `cache_manager` with `flush_type`. After **Allow** the type was cleaned. |
| `/cache flush` | No flush. Mago answered that flushing everything is rarely needed and asked which cache to clean. |
| `/index status` | A table of the indexers with status and mode. |
| `/index list` | ID, title and mode for each indexer. |
| `/index reindex [indexer_id...]` | A confirmation card. After **Allow** the tool failed with "Reindexing is disabled", because **Allow reindexing** was off. |

- A write command gets the same confirmation card as a write the model proposes. After **Allow**, Mago runs the tool
  and then calls the provider once for the closing sentence.
- Write commands need `MagoAssistant_Mago::assistant_write`, the skill permission and the Magento resource of the tool,
  like every other call.
- According to the module's documentation, a slash message that matches no command is sent to the provider as a
  normal message. The REST route `/V1/mago/chat` does not handle commands at all: `/cache status` sent there went to
  the provider.
- Your module can add commands: implement `MagoAssistant\Mago\Api\Command\CommandInterface` and add the class to the
  `commands` argument of `MagoAssistant\Mago\Service\Command\CommandRegistry` in `di.xml`.
  Use `Service\Command\CacheCommand` as a starting point. Each entry
  in `getSubcommands()` needs `args`, `description` and `readOnly`. Use an
  empty string for `args` if the subcommand takes none. Omitting that key
  broke Admin page rendering on the 4.2.0 test store. Registering a
  read-only `/delivery estimate` command returned its text through
  `CommandRunner` without a provider call.

## Answer widgets

Mago asks the model to answer numbers, rankings and lists with widgets instead of text tables. A widget is a fenced
code block with the language `mago` and one JSON object, or an array of them:

````markdown
One product has sold so far.

```mago
{ "type": "rankedBars", "label": "Best sellers, all time", "items": [ {"label": "Iris Workout Top", "value": 1,
"valueText": "1 sold"} ] }
```
````

The panel drew this answer as a bar chart with the caption "Best sellers, all time". The prompt describes these types
to the model: `stat`, `stats`, `sparkline`, `meter`, `ring`, `composition`, `rankedBars`, `columns`, `lines`,
`stackedColumns`, `heatmap`, `funnel`, `entityList`, `table`, `record`, `callout`, `suggestions`, `choices` and `empty`.
According to the module's documentation, an invalid block is shown as a code block.

Set **Answer Widgets**, `mago/chat/answer_widgets`, to `0` and the model is no longer told about them. A module can
register a widget type of its own. Follow `docs/widgets.md` in the module.
Check that the JavaScript mixin is present in `view/adminhtml/web/js/`.
On the 4.2.0 installation the packaged example had the RequireJS mapping
but lacked the mixin file. Adding the builder from the guide made
`MagoUI.types.includes('stockAlert')` return `true` in the Admin.
`MagoUI.renderJson()` then returned HTML containing the test SKU.

## Documentation search

With documentation grounding on, the tool `docs_search` answers "how do I" questions from an indexed copy of the Admin
user guide.

```bash
bin/magento config:set mago/docs/enabled 1
bin/magento cache:flush config
bin/magento mago:docs:index --force
```

```text
Indexed 592 docs (sha 393cc4d73a).
```

- The source is the GitHub repository in `mago/docs/source_repo`. The default, `mage-os/mirror-commerce-admin.en`, is
  the Mage-OS mirror of Adobe's Commerce Admin documentation. It describes Magento and Adobe Commerce, not the modules
  Mage-OS adds.
- The first index took 2 minutes 15 seconds on the test store. It fetched 627 files and stored 592 pages with 3.9 MB
  of text in the table `mago_doc`.
- The search is a MySQL full-text search on that table. There is no vector database and no embeddings service.
- A search returns up to `mago/docs/top_k` pages, default 5, with id, title, description, URL and a snippet. For "How
  do I set up a cart price rule?" the first result was "Create a cart price rule" with its URL on GitHub. The model
  then reads a page with the action `get_doc`.
- The cron job `mago_docs_sync` uses `mago/docs/cron_expr`. It checks the
  Git tree SHA before downloading the pages. `--force` bypasses this
  check for the CLI command.

### Use a different documentation repository

Put Markdown files under `help/` in a public GitHub repository. The
source reads paths starting with `help/` and ending in `.md`. The indexer
also skips `help/_includes/` and files named `TOC.md`. A repository with
Markdown files only at the root returned `Fetched 0 files`. The sync
keeps the existing corpus in that case.

Test the repository with `bin/magento mago:docs:index --force`. For
scheduled runs check the `mago_docs` cron group and the `mago_docs_sync`
row in `cron_schedule`. On 4.2.0 a due job indexed 638 pages from
`AdobeDocs/commerce-admin.en`. A second run with the same tree took
one second and left the row count unchanged.

## Known problems

- **`/cache flush` does not flush.** The module's README lists it as "Flush all caches". In 1.1.0 it answers with a
  question, as described above.
- **`/help` shows HTML entities** in the row for `/cache clean`.
