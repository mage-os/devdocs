---
description: Make a Mage-OS 4.1 store fast with production mode, OPcache, Varnish, Valkey, scheduled indexers, queue consumers, image resizing and asset settings.
keywords: Mage-OS, performance, production mode, OPcache, Varnish, full page cache, Valkey, Redis, indexers, message queue consumers, catalog:images:resize, minification
---

# Performance best practices

[TOC]

Most of a store's speed comes from its configuration. Work through the sections below on every production store,
then measure before you optimize code. For the cache commands, see [Cache management](/docs/{{version}}/cache-management);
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
[Deploying to production](/docs/{{version}}/production-deployment) has the complete build and deploy sequence.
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
reload PHP-FPM, and do the same with `php-cli.ini.dist` for the command line (it sets `memory_limit = 2G`):

```bash
sudo cp vendor/mage-os/magento2-base/php-fpm.ini.dist /etc/php/8.4/fpm/conf.d/99-mage-os.ini
sudo cp vendor/mage-os/magento2-base/php-cli.ini.dist /etc/php/8.4/cli/conf.d/99-mage-os.ini
sudo systemctl reload php8.4-fpm
```

With `opcache.validate_timestamps = 0`, PHP keeps running the old code until PHP-FPM is reloaded, so reload it after
every deployment.

## Serve pages from Varnish

The full page cache stores whole pages, so most visitors never reach PHP. The `full_page` cache type must be enabled
(`bin/magento cache:status` shows it); **Stores > Configuration > Advanced > System > Full Page Cache > Caching
Application** only chooses where pages are stored: `Built-in Cache` or `Varnish Cache`. Use Varnish in production:

```bash
bin/magento config:set system/full_page_cache/caching_application 2
bin/magento setup:config:set -n --http-cache-hosts=127.0.0.1:6081
bin/magento varnish:vcl:generate --access-list=127.0.0.1 --backend-host=127.0.0.1 --backend-port=8080 --grace-period=300 --output-file=var/default.vcl
sed -i 's/&#123;/{/g' var/default.vcl
```

`2` selects Varnish. `--http-cache-hosts` tells Mage-OS where to send purge requests; list several servers separated
by commas. `--access-list` lists the IP addresses Varnish accepts purge requests from: the servers that run Mage-OS.

> **Warning**
> In Mage-OS 4.0.0 and 4.1.0, `varnish:vcl:generate` comes from the bundled `elgentos/magento2-varnish-extended` module
> and has three problems ([mageos-magento2#439](https://github.com/mage-os/mageos-magento2/issues/439)). The commands
> above work around them:

- Pass all four of `--backend-host`, `--backend-port`, `--access-list` and `--grace-period`: the command ignores the
  defaults that `--help` shows and stops with a PHP error when one is missing.
- Keep the default `--export-version` (6). Its VCL (`vcl 4.1`) works with Varnish 7 and later, while
  `--export-version=7` writes a file with unreplaced placeholders such as `/* {{ host }} */`.
- The file contains `&#123;` instead of `{` in one place, and Varnish refuses to load it; the `sed` command fixes that.

Load `var/default.vcl` into Varnish. To check that pages come from Varnish, request a page and look at the
`X-Magento-Cache-Debug` header that the VCL adds: `MISS` until Varnish has stored the page, then `HIT`.

```bash
curl -s -o /dev/null -D - https://shop.example.com/ | grep -i x-magento-cache-debug
```

Pages stay cacheable only if every block on them is. A single block with `cacheable="false"` in the layout makes every
page that contains it uncacheable, so never use it in layouts that load on many pages, such as `default.xml`.

## Keep the cache and sessions in Valkey

By default, the cache lives in `var/cache/` and `var/page_cache/`. In production, use Valkey (or Redis). Give the cache,
page cache and sessions separate logical databases. Give each installation its own cache databases as well. In 4.0.0 and
4.1.0, a flush clears the shared `cache:all_ids` index even when installations have different prefixes.

The memory limit and eviction policy apply to the entire server. Use a separate instance for sessions if they
need an independent memory limit or eviction policy.

```bash
bin/magento setup:config:set -n \
    --cache-backend=valkey \
    --cache-backend-valkey-server=127.0.0.1 \
    --cache-backend-valkey-port=6379 \
    --cache-backend-valkey-db=0 \
    --page-cache=valkey \
    --page-cache-valkey-server=127.0.0.1 \
    --page-cache-valkey-port=6379 \
    --page-cache-valkey-db=1
bin/magento setup:config:set -n \
    --session-save=redis \
    --session-save-redis-host=127.0.0.1 \
    --session-save-redis-port=6379 \
    --session-save-redis-db=2
```

The page cache backend is only used with the built-in full page cache; with Varnish you can leave out the
`--page-cache` options. For a Redis server, use `redis` and the `--cache-backend-redis-*` and `--page-cache-redis-*`
options.

> **Warning**
> In Mage-OS 4.0.0 and 4.1.0, don't use `--session-save=valkey`
> ([mageos-magento2#435](https://github.com/mage-os/mageos-magento2/issues/435)). The command accepts it, but there is
> no `valkey` session handler, so sessions silently end up in PHP's default file storage. `--session-save=redis` works
> with a Valkey server.

## Run indexers on schedule, with cron

```bash
bin/magento indexer:set-mode schedule
bin/magento cron:install
```

In "Update on Save" mode, every product save and import reindexes immediately, which makes admin saves and imports
slow. In "Update by Schedule" mode, database triggers record the changes in changelog tables (`*_cl`), and the
`indexer_update_all_views` cron job indexes them every minute, so cron must run. Until then,
`bin/magento indexer:status` shows the changes as backlog, for example `idle (1 in backlog)`. `cron:install` adds
`bin/magento cron:run` to the current user's crontab, every minute. See [Indexers](/docs/{{version}}/indexers).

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

## Resize product images ahead of time

The storefront resizes product images the first time a size is requested, which slows down that request. Create all
sizes after an import or after changing image sizes in a theme's `etc/view.xml`:

```bash
bin/magento catalog:images:resize
```

`--async` queues the work for the `media.storage.catalog.image.resize` consumer instead of doing it in the command.
`--skip_hidden_images` skips images that are hidden on the product page.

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

## Write fast custom code

### Cache expensive results

`Magento\Framework\App\CacheInterface` stores strings, so serialize arrays before you save them. Tag the entries so
you can clean them as a group:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\App\CacheInterface;
use Magento\Framework\Serialize\SerializerInterface;

class TopSellers
{
    private const CACHE_KEY = 'vendor_top_sellers';
    private const CACHE_TAG = 'VENDOR_TOP_SELLERS';

    public function __construct(
        private readonly CacheInterface $cache,
        private readonly SerializerInterface $serializer,
        private readonly TopSellersQuery $query
    ) {
    }

    public function getSkus(): array
    {
        $cached = $this->cache->load(self::CACHE_KEY);
        if ($cached !== false) {
            return $this->serializer->unserialize($cached);
        }

        $skus = $this->query->execute();
        $this->cache->save($this->serializer->serialize($skus), self::CACHE_KEY, [self::CACHE_TAG], 3600);

        return $skus;
    }
}
```

`TopSellersQuery` stands for your own expensive lookup. `$this->cache->clean([self::CACHE_TAG])` removes all entries
with the tag, and `bin/magento cache:flush` removes them too. [Cache management](/docs/{{version}}/cache-management)
shows how to declare your own cache type.

### Find slow queries

`bin/magento dev:query-log:enable` logs every query, with its call stack, to `var/debug/db.log`: a single category page
writes several megabytes. To log only slow queries, pass a threshold in seconds and leave out the call stacks, then
reproduce the slow page and turn the log off again:

```bash
bin/magento dev:query-log:enable --include-all-queries=false --query-time-threshold=0.05 --include-call-stack=false
bin/magento dev:query-log:disable
```

Check a slow query with `EXPLAIN`, which shows whether the database uses an index:

```sql
EXPLAIN SELECT so.entity_id, so.increment_id, so.grand_total
FROM sales_order AS so
INNER JOIN customer_entity AS ce ON ce.entity_id = so.customer_id
WHERE ce.is_active = 1;
```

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
