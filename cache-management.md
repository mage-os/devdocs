---
description: Manage Mage-OS cache types with bin/magento, cache data in your own code with tags, and invalidate full-page cache entries with IdentityInterface.
keywords: Mage-OS, cache, cache:clean, cache:flush, cache types, CacheInterface, full page cache, IdentityInterface, Varnish, Valkey
---

# Cache management

[TOC]

Mage-OS caches merged configuration, layouts, block HTML, whole pages and more. The cache is split into cache
types. Each type tags its entries, so you can clean one type without touching the others. Types are declared in
`etc/cache.xml` (see [cache.xml](/docs/{{version}}/cache_xml)) and switched on or off in `app/etc/env.php`.

## Cache types

These are the cache types in Mage-OS 4.1.0. Use the id with the `bin/magento cache:*` commands.

| Id | Label in the Admin | Holds |
|----|--------------------|-------|
| `config` | Configuration | XML configuration collected from all modules and merged |
| `layout` | Layouts | Layout building instructions |
| `block_html` | Blocks HTML output | HTML of blocks that set a cache lifetime |
| `collections` | Collections Data | Collection data |
| `reflection` | Reflection Data | API interfaces reflection data |
| `db_ddl` | Database DDL operations | Results of DDL queries, such as describing tables or indexes |
| `compiled_config` | Compiled Config | Compiled configuration, such as the list of controller classes, the observers from `events.xml` and the plugin list |
| `eav` | EAV types and attributes | Entity types and attributes |
| `customer_notification` | Customer Notification | Customer notifications |
| `config_integration` | Integrations Configuration | Integration configuration |
| `config_integration_api` | Integrations API Configuration | Integrations API configuration |
| `full_page` | Page Cache | Full-page cache of the built-in page cache |
| `config_webservice` | Web Services Configuration | REST and SOAP configuration, generated WSDL |
| `translate` | Translations | Translation files |
| `graphql_query_resolver_result` | GraphQL Query Resolver Results | Results from resolvers in GraphQL queries, see [Cache resolver results](/docs/{{version}}/graphql-apis#content-cache-resolver-results) |
| `compiled_plugins` | Compiled Plugins Config | Plugin configuration for the compiled interceptors of `Creatuity_Interception`, which Mage-OS installs |

## Manage the cache on the command line

```bash
bin/magento cache:status
bin/magento cache:disable full_page block_html
bin/magento cache:enable full_page block_html
bin/magento cache:clean layout full_page
bin/magento cache:flush
```

- `cache:status` lists every type with `1` (enabled) or `0` (disabled).
- `cache:enable` and `cache:disable` take a space-separated list of type ids. Without a list they change all
  types. There is no `--type` option. Enabling a type also cleans it. The state is saved under `cache_types` in
  `app/etc/env.php`.
- `cache:clean [<type>...]` deletes the entries of the given types, or of all types when you give none. It
  removes only entries that carry the type's tag. This is the command to run after you change configuration,
  layout XML or templates, and it's safe in production.
- `cache:flush [<type>...]` empties the storage that the given types use. All types share one storage by
  default, so even `cache:flush layout` removes the entries of every type and the entries without a type tag.
  With Valkey or Redis, Mage-OS 4.0.0 and 4.1.0 clear cache entries for the configured prefix and also delete the
  shared `cache:all_ids` index. Give each installation its own logical cache databases.

In development, `cache:flush` is the catch-all that covers every change that only needs a cache cleaned, and the pages
of these docs use it where the exact types don't matter. The narrower `cache:clean` types for each kind of change are in
the table on
[Development workflows](/docs/{{version}}/recommended-development-workflows#content-what-to-run-after-a-change). In
production, clean only the types a deployment needs, because `cache:flush` empties the whole storage and every page is
built again.

When the list includes `full_page`, or when you give no list, both commands also purge Varnish if it serves the
full-page cache.

In the Admin, **System > Tools > Cache Management** shows the same list. The **Refresh** action cleans the
selected types like `cache:clean`. **Flush Magento Cache** cleans all entries that Mage-OS wrote, and
**Flush Cache Storage** empties the storage like `cache:flush`.

## Cache storage

Without further configuration, the cache lives in the file system, in `var/cache/` and `var/page_cache/`. That
works for development. In production, keep the cache in Valkey (or Redis) and serve the full-page cache from
Varnish. The storage is configured in `app/etc/env.php`, for example with:

```bash
bin/magento setup:config:set --cache-backend=valkey --cache-backend-valkey-server=127.0.0.1 --cache-backend-valkey-db=0
bin/magento setup:config:set --page-cache=valkey --page-cache-valkey-server=127.0.0.1 --page-cache-valkey-db=1
```

The value `redis` and the matching `--cache-backend-redis-*` and `--page-cache-redis-*` options work the same
way. Varnish is selected under **Stores > Configuration > Advanced > System > Full Page Cache > Caching
Application** (`Built-in Cache` or `Varnish Cache (Recommended)`). See
[Deploying to production](/docs/{{version}}/production-deployment) for the full Valkey, Redis and Varnish setup.

> **Warning**
> In Mage-OS 4.0.0 and 4.1.0, a `backend` in `env.php` other than `redis`, `valkey`, `symfony_l2` or another short
> identifier, such as `Cm_Cache_Backend_Redis` or `Magento\Framework\Cache\Backend\Redis` from an older `env.php`,
> silently caches to `var/cache/` ([mageos-magento2#522](https://github.com/mage-os/mageos-magento2/issues/522)). Write
> the backend with `setup:config:set` as above, or use the short identifiers when you copy an `env.php`.

## Use the cache in your code

Inject `Magento\Framework\App\CacheInterface`. The cache stores strings, so serialize arrays with
`Magento\Framework\Serialize\SerializerInterface` (JSON by default), and tag the entries so you can remove them
as a group. `RateClient` stands for your own API client. `Model/ShippingRates.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\App\CacheInterface;
use Magento\Framework\Serialize\SerializerInterface;

class ShippingRates
{
    public const CACHE_TAG = 'VENDOR_SHIPPING_RATES';
    private const CACHE_LIFETIME = 3600;

    public function __construct(
        private readonly CacheInterface $cache,
        private readonly SerializerInterface $serializer,
        private readonly RateClient $rateClient
    ) {
    }

    public function getRates(string $countryId): array
    {
        $cacheKey = 'vendor_shipping_rates_' . $countryId;
        $cached = $this->cache->load($cacheKey);
        if ($cached !== false) {
            return $this->serializer->unserialize($cached);
        }

        $rates = $this->rateClient->fetch($countryId);
        $this->cache->save(
            $this->serializer->serialize($rates),
            $cacheKey,
            [self::CACHE_TAG],
            self::CACHE_LIFETIME
        );

        return $rates;
    }

    public function clearCache(): void
    {
        $this->cache->clean([self::CACHE_TAG]);
    }
}
```

- `load()` returns `false` on a miss. `remove($cacheKey)` deletes one entry, `clean([$tag])` all entries with
  that tag.
- Entries saved through `CacheInterface` belong to no cache type. Disabling a type doesn't affect them, and
  `cache:clean` only removes them if they carry the tag of a type it cleans, for example
  `Magento\Framework\App\Cache\Type\Config::CACHE_TAG` for `config`. **Flush Magento Cache** and `cache:flush`
  remove them.
- To clean a whole type from code, use `Magento\Framework\App\Cache\TypeListInterface::cleanType('full_page')`.
  `invalidate('full_page')` only marks the type as invalidated, so the Admin shows a message that asks to refresh it.

## Declare a custom cache type

Give your entries their own cache type when admins should see, refresh and disable them. Declare it in
`etc/cache.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Cache/etc/cache.xsd">
    <type name="vendor_module" translate="label,description" instance="Vendor\Module\Model\Cache\Type">
        <label>Vendor Module Data</label>
        <description>Responses from the Vendor rates API</description>
    </type>
</config>
```

The `instance` class scopes the cache storage to the type's tag. `Model/Cache/Type.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Cache;

use Magento\Framework\App\Cache\Type\FrontendPool;
use Magento\Framework\Cache\Frontend\Decorator\TagScope;

class Type extends TagScope
{
    public const TYPE_IDENTIFIER = 'vendor_module';
    public const CACHE_TAG = 'VENDOR_MODULE';

    public function __construct(FrontendPool $cacheFrontendPool)
    {
        parent::__construct($cacheFrontendPool->get(self::TYPE_IDENTIFIER), self::CACHE_TAG);
    }
}
```

A new type is disabled until you enable it. `cache.xml` is kept in the configuration cache, so clean that first:

```bash
bin/magento cache:clean config
bin/magento cache:enable vendor_module
```

Then inject `Vendor\Module\Model\Cache\Type` instead of `CacheInterface`. `load()`, `save()` and `remove()`
work the same way. While the type is disabled, `load()` returns `false` and `save()` stores nothing. See
[cache.xml](/docs/{{version}}/cache_xml) for the reference and a full example.

## Invalidate full-page cache entries

Which controller responses the full page cache stores is described in
[What the full page cache does with the response](/docs/{{version}}/storefront-controllers-and-routing#content-what-the-full-page-cache-does-with-the-response).

The full-page cache stores a page under tags, and removes it when an entity with one of those tags changes:

1. While a page is rendered, every block in the layout that implements
   `Magento\Framework\DataObject\IdentityInterface` adds the tags from its `getIdentities()` method. They're sent
   in the `X-Magento-Tags` response header, and the built-in page cache or Varnish stores the page under them.
2. When a model that implements `IdentityInterface` is saved or deleted through its resource model or
   repository, `Magento\Framework\Model\AbstractModel` dispatches the `clean_cache_by_tags` event. Its observers
   remove the pages with the model's identities from the built-in page cache
   (`Magento\PageCache\Observer\FlushCacheByTags`) or purge them from Varnish
   (`Magento\CacheInvalidate\Observer\InvalidateVarnishObserver`).

A page is cached only if no block in its layout has `cacheable="false"`. One such block makes the whole page
uncacheable. To find it, search the layout files of the page's handles:

```bash
grep -rln 'cacheable="false"' app/code app/design vendor --include='*.xml'
```

To show customer data on cached pages, load it as a customer section; see
[Private content and customer sections](/docs/{{version}}/private-content-on-luma).

To check, request a page twice: the `X-Magento-Cache-Debug` response header changes from `MISS` to `HIT`, and
after you save an entity whose tag the page carries, it's `MISS` again. When Mage-OS sends the header is described in
[Check full page cache hits](/docs/{{version}}/performance-testing#content-check-full-page-cache-hits).

For your own entity, return a tag per entity and a tag for lists of entities from the model. `Model/Faq.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\DataObject\IdentityInterface;
use Magento\Framework\Model\AbstractModel;

class Faq extends AbstractModel implements IdentityInterface
{
    public const CACHE_TAG = 'vendor_faq';

    protected function _construct(): void
    {
        $this->_init(ResourceModel\Faq::class);
    }

    public function getIdentities(): array
    {
        return [self::CACHE_TAG, self::CACHE_TAG . '_' . $this->getId()];
    }
}
```

The block that renders a list of FAQs returns the list tag, so the page is invalidated whenever any FAQ is saved.
A block that renders one FAQ would return `Faq::CACHE_TAG . '_' . $faqId` instead. Only blocks are checked, so
this needs a block class even when a view model loads the data. `Block/FaqList.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Block;

use Magento\Framework\DataObject\IdentityInterface;
use Magento\Framework\View\Element\Template;
use Vendor\Module\Model\Faq;

class FaqList extends Template implements IdentityInterface
{
    public function getIdentities(): array
    {
        return [Faq::CACHE_TAG];
    }
}
```

If you change entities without saving models, for example with direct SQL during an import, dispatch the event
yourself with a `Magento\Framework\Indexer\CacheContext`, which turns registered ids into the same tags.
`Model/FaqCacheInvalidator.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\Event\ManagerInterface;
use Magento\Framework\Indexer\CacheContextFactory;

class FaqCacheInvalidator
{
    public function __construct(
        private readonly CacheContextFactory $cacheContextFactory,
        private readonly ManagerInterface $eventManager
    ) {
    }

    /**
     * @param int[] $faqIds
     */
    public function invalidate(array $faqIds): void
    {
        $cacheContext = $this->cacheContextFactory->create();
        $cacheContext->registerEntities(Faq::CACHE_TAG, $faqIds);
        $cacheContext->registerTags([Faq::CACHE_TAG]);
        $this->eventManager->dispatch('clean_cache_by_tags', ['object' => $cacheContext]);
    }
}
```

`CacheContextFactory` is generated by Mage-OS; you don't write it.

## Related pages

- [cache.xml](/docs/{{version}}/cache_xml)
- [Deploying to production](/docs/{{version}}/production-deployment)
- [Performance best practices](/docs/{{version}}/performance-best-practices)
- [CLI commands](/docs/{{version}}/cli-commands)
- [Events and observers](/docs/{{version}}/events)
- [Private content and customer sections](/docs/{{version}}/private-content-on-luma): customer data on cached pages
- [GraphQL APIs](/docs/{{version}}/graphql-apis#content-caching): `@cache` and the cache tags of GraphQL responses
