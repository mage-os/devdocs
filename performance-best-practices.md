---
description: Make a Mage-OS 4.2 store fast with production mode, OPcache, Varnish, Valkey, scheduled indexers, queue consumers, image resizing and asset settings.
keywords: Mage-OS, performance, production mode, OPcache, Varnish, full page cache, Valkey, Redis, indexers, message queue consumers, catalog:images:resize, minification
---

# Performance best practices

[TOC]

Most of a store's speed comes from its configuration. Work through the sections below on every production store, then
measure before you optimize code, with the tools in [Performance testing](/docs/{{version}}/performance-testing). For
the cache commands, see [Cache management](/docs/{{version}}/cache-management);
for the server itself, see [server setup](/docs/{{version}}/server-setup-and-configuration).

## Run in production mode

```bash
bin/magento deploy:mode:set production
bin/magento deploy:mode:show
```

`deploy:mode:set production` enables maintenance mode, compiles the code (`setup:di:compile`), deploys the static
files (`setup:static-content:deploy`) and disables maintenance mode again. In production mode, Mage-OS uses these files
instead of creating them on demand, and it logs errors instead of showing them. Missing static files are no longer
created when the browser requests them, so run `setup:static-content:deploy` after every change to a theme.
[Deploying to production](/docs/{{version}}/production-deployment) has the complete build and deploy sequence,
including `composer install --no-dev --optimize-autoloader`.
`developer` mode is much slower and only meant for development.

## Use the PHP settings Mage-OS ships

`vendor/mage-os/magento2-base/php-fpm.ini.dist` holds the settings Mage-OS expects for PHP-FPM, including OPcache:

| Setting | Value | Why |
|---------|-------|-----|
| `memory_limit` | `756M` | Enough for large catalogs and admin grids. |
| `opcache.enable` | `1` | Keeps compiled PHP code in memory. |
| `opcache.memory_consumption` | `512` | Room for Mage-OS, the generated code and your extensions (in MB). |
| `opcache.interned_strings_buffer` | `32` | Memory for identical strings (in MB). |
| `opcache.max_accelerated_files` | `130987` | Mage-OS loads tens of thousands of files. |
| `opcache.save_comments` | `1` | Required: Mage-OS reads PHP doc comments, for example for the web APIs. |
| `opcache.validate_timestamps` | `0` | PHP no longer checks files for changes. |
| `realpath_cache_size`, `realpath_cache_ttl` | `10M`, `7200` | Caches resolved file paths. |

The file also turns off `display_errors`, sets `max_input_vars = 10000`, `post_max_size = 32M` and
`upload_max_filesize = 16M`, and disables `passthru`, `shell_exec`, `system`, `popen` and `pcntl_exec`
(`disable_functions`); check that your extensions don't need them. Copy the file into PHP-FPM's configuration and
reload PHP-FPM, and do the same with `php-cli.ini.dist` for the command line (it sets `memory_limit = 2G`). The paths
below are those of Debian and Ubuntu with PHP 8.4; adjust them for PHP 8.3 or 8.5 and for other distributions:

```bash
sudo cp vendor/mage-os/magento2-base/php-fpm.ini.dist /etc/php/8.4/fpm/conf.d/99-mage-os.ini
sudo cp vendor/mage-os/magento2-base/php-cli.ini.dist /etc/php/8.4/cli/conf.d/99-mage-os.ini
sudo systemctl reload php8.4-fpm
```

With `opcache.validate_timestamps = 0`, PHP keeps running the old code until PHP-FPM is reloaded, so reload it after
every deployment.

To check whether OPcache is large enough for your code and extensions, read `opcache_get_status(false)` in a request
that PHP-FPM handles; the command line has its own OPcache. If `memory_usage.free_memory` is close to zero or
`opcache_statistics.oom_restarts` grows, raise `opcache.memory_consumption`. If `opcache_statistics.num_cached_keys`
reaches `max_cached_keys`, raise `opcache.max_accelerated_files`.

## Serve pages from Varnish

The full page cache stores whole pages, so most visitors never reach PHP. The `full_page` cache type must be enabled
(`bin/magento cache:status` shows it); **Stores > Configuration > Advanced > System > Full Page Cache > Caching
Application** only chooses where pages are stored: `Built-in Cache` or `Varnish Cache`. Use Varnish in production.
[Full page cache: Varnish](/docs/{{version}}/production-deployment#content-full-page-cache-varnish) has the commands,
the VCL and the workarounds the bundled VCL generator needs, and
[Check full page cache hits](/docs/{{version}}/performance-testing#content-check-full-page-cache-hits) shows how to
confirm that pages come from the cache.

Pages stay cacheable only if every block on them is. A single block with `cacheable="false"` in the layout makes every
page that contains it uncacheable, so never use it in layouts that load on many pages, such as `default.xml`.

## Keep the cache and sessions in Valkey

By default, the cache lives in `var/cache/` and `var/page_cache/`. In production, use Valkey (or Redis). Give the cache,
page cache and sessions separate logical databases. Give each installation its own cache databases as well. In 4.0.0 to
4.2.0, a flush clears the shared `cache:all_ids` index even when installations have different prefixes.

The memory limit and eviction policy apply to the entire server, and the cache and the sessions need different ones.
[Valkey memory and persistence](/docs/{{version}}/production-deployment#content-valkey-memory-and-persistence) has the
settings for both. The commands, and the `redis` session handler that sessions in Valkey need in 4.0.0 and 4.1.0, are
in [Connect the services](/docs/{{version}}/production-deployment#content-connect-the-services).

### Compression

Mage-OS compresses large cache entries and sessions before it stores them in Valkey. The settings are in
`app/etc/env.php`:

| Setting | Default | Effect |
|---------|---------|--------|
| `cache` > `frontend` > `default` > `backend_options` > `compress_data` | `1`, written by `setup:config:set --cache-backend` | Compresses cache entries. The page cache backend gets `0`. |
| `compression_lib` in the same `backend_options` | `gzip` | `snappy`, `lzf`, `lz4` and `zstd` need the PHP extension of that name; without it, entries are stored uncompressed. |
| `compression_threshold` in the same `backend_options` | `2048` | Entries up to this size in bytes stay uncompressed. |
| `compression_level` in the same `backend_options` | `6` | 1 is fastest, 9 is smallest. |
| `session` > `redis` > `compression_threshold` | `2048` | Sessions from this size in bytes are compressed; `0` turns it off. |
| `session` > `redis` > `compression_library` | `gzip` | Also `lzf`, `lz4` and `snappy`, with the PHP extension of that name. |

`setup:config:set --session-save=redis` writes the two session values. A cache entry is stored compressed only if the
result is smaller. Compression saves Valkey memory and network traffic at the cost of CPU time on the web servers.

### Session locking

The `redis` session handler locks a visitor's session while a request runs, so that parallel requests of the same
visitor, such as the Ajax requests a page sends while it loads, don't overwrite each other's changes. The other
requests wait:

| Setting in `session` > `redis` | Default | Effect |
|--------------------------------|---------|--------|
| `disable_locking` | `0` | `1` turns locking off. |
| `break_after_frontend` | `5` | Seconds a storefront request waits before it takes over the lock. |
| `break_after_adminhtml` | `30` | The same for the Admin. |
| `max_concurrency` | `6` | Requests that may wait for one session; the next one fails with "Redis session exceeded concurrent connections". |

`setup:config:set --session-save=redis` writes these values into `env.php`; change them with
`--session-save-redis-disable-locking`, `--session-save-redis-break-after-frontend` and the other
`--session-save-redis-*` options. With locking turned off, requests no longer wait, but the last request to finish
writes its session data over the changes of the others, for example an item added to the cart in a parallel request.

## Size the database and OpenSearch

The database and OpenSearch start with defaults that are too small for a store: a 128 MB InnoDB buffer pool and a
1 GB OpenSearch heap. [Server setup and configuration](/docs/{{version}}/server-setup-and-configuration) shows how to
size the [InnoDB buffer pool](/docs/{{version}}/server-setup-and-configuration#content-innodb-buffer-pool) and the
[JVM heap](/docs/{{version}}/server-setup-and-configuration#content-jvm-heap), and how to divide the memory between the
services.

## Run indexers on schedule, with cron

```bash
bin/magento indexer:set-mode schedule
bin/magento cron:install
```

A fresh Mage-OS 4 installation already registers every indexer in "Update by Schedule" mode. On a store upgraded from
Mage-OS 1.0 or Magento Open Source 2.4.7 or older, indexers keep the mode they had; `bin/magento indexer:show-mode`
shows it, and the command above sets all of them. See [Indexers](/docs/{{version}}/indexers).

In "Update on Save" mode, every product save and import reindexes immediately, which makes admin saves and imports
slow. In "Update by Schedule" mode, database triggers record the changes in changelog tables (`*_cl`), and the
`indexer_update_all_views` cron job indexes them every minute, so cron must run. Until then,
`bin/magento indexer:status` shows the changes as backlog, for example `idle (1 in backlog)`. `cron:install` adds
`bin/magento cron:run` to the current user's crontab, every minute.

Two more settings move work from the Admin request to cron:

- **Stores > Configuration > Advanced > Developer > Grid Settings > Asynchronous indexing** (`dev/grid/async_indexing`)
  updates the order, invoice, shipment and credit memo grids through the `sales_grid_*_async_insert` cron jobs instead
  of on every save.
- **Asynchronous sending** of sales emails (`sales_email/general/async_sending`); see
  [Mail transport](/docs/{{version}}/email-templates#content-mail-transport).

## Keep message queue consumers running

Mage-OS hands work such as mass attribute updates (`product_action_attribute.update`) or asynchronous image resizing
(`media.storage.catalog.image.resize`) to message queue consumers. `bin/magento queue:consumers:list` lists them all.
By default, `bin/magento cron:run` starts the consumers that have messages waiting; each one stops after 10,000
messages and the next cron run starts it again. The `cron_consumers_runner` section of `app/etc/env.php` changes that:

```php
'cron_consumers_runner' => [
    'cron_run' => true,
    'max_messages' => 1000,
    'consumers' => [
        'product_action_attribute.update',
        'media.storage.catalog.image.resize',
    ],
],
```

`consumers` limits cron to the listed consumers (an empty list means all). On busy stores, use RabbitMQ, set
`cron_run` to `false` and keep each consumer running under a process manager such as systemd or Supervisor. This
command keeps running and waits for new messages until it's stopped:

```bash
bin/magento queue:consumers:start product_action_attribute.update
```

A consumer started without `--max-messages` keeps the code it started with and ignores
`bin/magento queue:consumers:restart`, so restart it on every deployment. See
[Message queues](/docs/{{version}}/message-queues#content-options-of-queueconsumersstart).

## Resize product images ahead of time

The storefront resizes product images the first time a size is requested, which slows down that request. Create all
sizes after an import or after changing image sizes in a theme's `etc/view.xml`:

```bash
bin/magento catalog:images:resize
```

`--async` queues the work for the `media.storage.catalog.image.resize` consumer instead of doing it in the command.
`--skip_hidden_images` skips images that are hidden on the product page.

On `main`, Blank and Luma also let you
[load the first product images eagerly](/docs/{{version}}/view_xml#content-load-the-first-product-images-eagerly)
on category and search pages. This setting is unreleased. Before increasing
the count, check which element accounts for Largest Contentful Paint (LCP)
in a performance trace on desktop and mobile.

## Optimize storefront assets

On Luma-based themes, enable minification and redeploy the static files. The settings are under **Stores >
Configuration > Advanced > Developer**, which the Admin only shows in developer mode, so set them on the command line:

```bash
bin/magento config:set dev/js/minify_files 1
bin/magento config:set dev/css/minify_files 1
bin/magento config:set dev/template/minify_html 1
bin/magento setup:static-content:deploy
bin/magento cache:flush
```

The storefront then loads `.min.js` and `.min.css` files. JavaScript merging (`dev/js/merge_files`) and the built-in
bundling (`dev/js/enable_js_bundling`) produce very large files: on a Luma category page, turning both on replaced 206
minified JavaScript files (1.1 MB) with one file of 3.3 MB. Measure the storefront with and without them before you
turn them on.

Hyvä themes don't use RequireJS, so the merging and bundling settings don't apply. The theme's Tailwind build
(`npm run build` in the theme's `web/tailwind` folder) creates the minified CSS.

The bundled [Theme Optimization module](/docs/{{version}}/mage-os-module-theme-optimization) adds speculative loading,
view transitions and the back/forward cache to the storefront.

## Compress responses and use modern image formats

`nginx.conf.sample` turns on gzip compression at level 6 for HTML, text, CSS, JavaScript, JSON, XML and SVG responses
larger than 1,100 bytes. The compression rules in `pub/.htaccess` are commented out; with Apache, the `mod_deflate`
configuration that Debian and Ubuntu ship compresses these types. Check a static file with:

```bash
curl -sI -H 'Accept-Encoding: gzip' https://shop.example.com/static/<path-to-a-css-file> | grep -i '^content-encoding'
```

The answer is `content-encoding: gzip`.

Mage-OS 4.2 accepts WebP and AVIF for product images besides JPEG, PNG and GIF, and the image adapter resizes them.
The resized copies keep the format of the uploaded file: Mage-OS doesn't convert a JPEG into WebP, so upload images in
the format you want to serve. PHP's `gd` extension needs WebP and AVIF support; `php -r 'var_dump(gd_info());'` lists
`WebP Support` and `AVIF Support`, both `true` with PHP 8.4 on Debian 13.

## Write fast custom code

Check how often the code runs. A plugin on a product getter can run
several times per product, even when the page loads one collection.
Keep database queries and network calls out of getters and per-item
observers. Fetch the data for the page together. For a field on each
product in a GraphQL response, see
[Batch resolvers](/docs/{{version}}/graphql-apis#content-batch-resolvers).

### Cache expensive results

`Magento\Framework\App\CacheInterface` stores strings. Serialize arrays
before saving them. In `Model/TopSellers.php`, give each store view its
own key so you can refresh its list without evicting the other lists.

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\App\CacheInterface;
use Magento\Framework\Serialize\SerializerInterface;

class TopSellers
{
    private const KEY_PREFIX = 'vendor_top_sellers_';

    public function __construct(
        private readonly CacheInterface $cache,
        private readonly SerializerInterface $serializer,
        private readonly TopSellersQuery $query
    ) {
    }

    public function getSkus(int $storeId): array
    {
        $key = self::KEY_PREFIX . $storeId;
        $cached = $this->cache->load($key);
        if ($cached !== false) {
            return $this->serializer->unserialize($cached);
        }

        $skus = $this->query->execute($storeId);
        $this->cache->save(
            $this->serializer->serialize($skus),
            $key,
            [],
            3600
        );

        return $skus;
    }

    public function invalidate(int $storeId): void
    {
        $this->cache->remove(self::KEY_PREFIX . $storeId);
    }
}
```

`TopSellersQuery` stands for your own lookup of public SKUs for a store
view. Pass the same store ID to the query and the cache key. Call
`invalidate($storeId)` after updating that store's sales figures. Check
that a second read reuses the result and that invalidating one store
leaves the other store's entry intact.

If the result also varies by currency or customer group, include those
values in the key. To expire several variants together,
[give them a shared tag](/docs/{{version}}/cache-management#content-use-the-cache-in-your-code)
and verify invalidation on the store's cache backend. Keep personal
data out of shared caches. See
[Private content and customer sections](/docs/{{version}}/private-content-on-luma).

### Load collections, not models in a loop

Suppose an Admin report needs the product name for each row. Calling
`ProductRepositoryInterface::getById()` in the row renderer loads a full
product for every distinct ID. First collect the IDs from the current
page of the report. Pass them together with the selected store view ID
to `Model/ProductNames.php` in your module.

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Catalog\Model\ResourceModel\Product\CollectionFactory;

class ProductNames
{
    public function __construct(
        private readonly CollectionFactory $collectionFactory
    ) {
    }

    /**
     * @param int[] $productIds
     * @return array<int, string>
     */
    public function getByIds(array $productIds, int $storeId): array
    {
        if (!$productIds) {
            return [];
        }

        $products = $this->collectionFactory->create()
            ->addStoreFilter($storeId)
            ->addIdFilter($productIds)
            ->addAttributeToSelect('name');

        $names = [];
        foreach ($products as $product) {
            $names[(int) $product->getId()] = $product->getName();
        }

        return $names;
    }
}
```

Call `$names = $this->productNames->getByIds($ids, $storeId)` once.
Loop over the original rows and use `$names[$id] ?? null` for each one.
This keeps their order and handles repeated IDs and products that no
longer exist. Only pass IDs the user may see. A store filter selects the
website and store view for the lookup. It doesn't check permissions.

- Select just the attributes you need. `addAttributeToSelect('*')` loads
  every attribute.
- Use `getSize()` for the total number of matches. `count($collection)`
  loads the current page and counts its items.
- For an export, load a bounded batch at a time in a stable order.
  Collecting every ID up front can exhaust memory. See
  [Read a large table in batches](/docs/{{version}}/database-access-and-orm#content-read-a-large-table-in-batches).

See [how the query count changes](/docs/{{version}}/performance-testing#content-check-a-change-for-regressions)
as the page grows and
[how to find repeated queries](/docs/{{version}}/performance-testing#content-find-repeated-queries)
in your own code.

### Cache block output

Mage-OS renders a block on every request unless the block has a cache lifetime. Only then does
`Magento\Framework\View\Element\AbstractBlock` keep its HTML in the `block_html` cache. Set the lifetime in seconds as
the `cache_lifetime` argument of the block in layout XML, for example
`<argument name="cache_lifetime" xsi:type="number">3600</argument>`, or with `setData('cache_lifetime', 3600)` in the
block's `_construct()` method.

- **Cache key:** `getCacheKeyInfo()` returns what the key is built from. For a template block, these are the store
  code, the template file, the base URL and the template name; layout arguments aren't part of it. Add everything else
  the HTML depends on, such as the customer group, the currency or a product ID; otherwise visitors get the HTML
  rendered for someone else.
- **Cache tags:** the entry carries the `block_html` tag and, if the block implements
  `Magento\Framework\DataObject\IdentityInterface`, the tags from `getIdentities()`. Saving a product, a category or
  another model that sets `$_cacheTag` removes the entry; see
  [Cache the HTML of a block](/docs/{{version}}/cache-management#content-cache-the-html-of-a-block). The same identities
  mark the cached pages; see [Purge pages by tag](/docs/{{version}}/cache-management#content-purge-pages-by-tag).
- **Customer data:** never cache a block that shows data of the current customer. Load such data as a customer section
  instead.

### Find slow queries

`bin/magento dev:query-log:enable` logs every query, with its call stack, to `var/debug/db.log`: a single category page
writes several megabytes. To log only slow queries, pass a threshold in seconds and leave out the call stacks, then
reproduce the slow page and turn the log off again:

```bash
bin/magento dev:query-log:enable --include-all-queries=false --query-time-threshold=0.05 --include-call-stack=false
bin/magento dev:query-log:disable
```

Check a slow query with `EXPLAIN`, which shows how the database finds the rows. For example, for the
`vendor_order_export` table of the next section:

```sql
EXPLAIN SELECT entity_id, order_id FROM vendor_order_export WHERE status = 'pending' ORDER BY order_id;
```

On a test table with 100,000 rows, of which 1,000 were `pending`, MariaDB 11.8 answered before and after the index of
the next section was added:

| Column | Without the index | With the index |
|--------|-------------------|----------------|
| `type` | `ALL` | `ref` |
| `possible_keys` | `NULL` | `VENDOR_ORDER_EXPORT_STATUS_ORDER_ID` |
| `key` | `NULL` | `VENDOR_ORDER_EXPORT_STATUS_ORDER_ID` |
| `rows` | `97636` | `1000` |
| `Extra` | `Using where; Using filesort` | `Using where; Using index` |

- `type` is how the table is read. `ALL` reads every row. `ref` looks up rows by an index value, `range` reads a range
  of an index, `const` finds a single row by the primary key, and `index` reads a whole index.
- `key` is the index the database uses; `NULL` means none. `possible_keys` lists the indexes it considered.
- `rows` estimates how many rows the database reads. Compare it with the number of rows the query returns.
- `Extra` adds details: `Using filesort` sorts the rows after reading them, `Using temporary` builds a temporary
  table, for example for `GROUP BY`, and `Using index` answers the query from the index alone.

MySQL 8.4 shows the same values and two more columns, `partitions` and `filtered`.

### Declare indexes in db_schema.xml

Before you add an index, check the existing ones with `SHOW INDEX FROM <table>;`. For example, `customer_entity`
already has a unique key on `email` and `website_id`, which also serves lookups by email alone. Don't create indexes
with `CREATE INDEX`: declare them in your module's `etc/db_schema.xml`, so `setup:upgrade` creates them on every
environment:

```xml
<?xml version="1.0"?>
<schema xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Setup/Declaration/Schema/etc/schema.xsd">
    <table name="vendor_order_export" resource="default" engine="innodb" comment="Order Export Log">
        <column xsi:type="int" name="entity_id" unsigned="true" nullable="false" identity="true" comment="Entity ID"/>
        <column xsi:type="int" name="order_id" unsigned="true" nullable="false" comment="Order ID"/>
        <column xsi:type="varchar" name="status" nullable="false" length="32" comment="Status"/>
        <constraint xsi:type="primary" referenceId="PRIMARY">
            <column name="entity_id"/>
        </constraint>
        <index referenceId="VENDOR_ORDER_EXPORT_STATUS_ORDER_ID" indexType="btree">
            <column name="status"/>
            <column name="order_id"/>
        </index>
    </table>
</schema>
```

Then update the whitelist and apply the change:

```bash
bin/magento setup:db-declaration:generate-whitelist --module-name=Vendor_Module
bin/magento setup:upgrade
```

## Related pages

- [Performance testing](/docs/{{version}}/performance-testing)
- [Cache management](/docs/{{version}}/cache-management)
- [Deploying to production](/docs/{{version}}/production-deployment)
- [Scalability options and recommendations](/docs/{{version}}/scalability-options-and-recommendations)
