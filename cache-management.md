---
description: Manage Mage-OS cache types, cache block HTML, tag and vary full page cache entries, use ESI with Varnish and inspect the cache in Valkey.
keywords: Mage-OS, cache, cache:clean, cache:flush, cache types, CacheInterface, block_html, cache_lifetime, getCacheKeyInfo, IdentityInterface, X-Magento-Tags, X-Magento-Vary, Http Context, ESI, ttl, full page cache, Varnish, Valkey, Symfony cache, Zend_Cache
---

# Cache management

[TOC]

Mage-OS caches merged configuration, layouts, block HTML, whole pages and more. The cache is split into cache
types. Each type tags its entries, so you can clean one type without touching the others. Types are declared in
`etc/cache.xml` (see [cache.xml](/docs/{{version}}/cache_xml)) and switched on or off in `app/etc/env.php`.

The original tests ran on Mage-OS 4.0.0 in developer mode with Luma,
Valkey 8.1 and Varnish 8.0 using the VCL from
`bin/magento varnish:vcl:generate`. Some tests used the built-in page
cache, as noted below. The shipping rates example ran on Mage-OS 4.2.0
with a local rate client, the filesystem adapter and an in-memory Symfony
tag-aware cache.

Mage-OS 4.1.0 doesn't change the cache, block and page cache code,
apart from a longer list of tracking parameters
that the page cache ignores. Mage-OS 4.2.0 changes only how a child of a configurable product gets the cache tag of its
parent: the parent is no longer loaded, and the child gets only the parent's `cat_p_<id>` tag. The examples belong to
one module, `Vendor_Module`, which keeps FAQ entries in a table `vendor_faq`.

## Cache types

These are the cache types in Mage-OS 4.2.0. Use the id with the `bin/magento cache:*` commands.

| Id | Label in the Admin | Holds |
|----|--------------------|-------|
| `config` | Configuration | XML configuration collected from all modules and merged |
| `layout` | Layouts | Layout building instructions |
| `block_html` | Blocks HTML output | HTML of blocks that have a cache lifetime, see [Cache the HTML of a block](#content-cache-the-html-of-a-block) |
| `collections` | Collections Data | Collection data |
| `reflection` | Reflection Data | API interfaces reflection data |
| `db_ddl` | Database DDL operations | Results of DDL queries, such as describing tables or indexes |
| `compiled_config` | Compiled Config | Compiled configuration, such as the list of controller classes, the observers from `events.xml` and the plugin list |
| `eav` | EAV types and attributes | Entity types and attributes |
| `customer_notification` | Customer Notification | Customer notifications |
| `config_integration` | Integrations Configuration | Integration configuration |
| `config_integration_api` | Integrations API Configuration | Integrations API configuration |
| `full_page` | Page Cache | Full page cache of the built-in page cache |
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

With Valkey or Redis, `cache:flush` in Mage-OS 4 deletes the keys of this installation's `id_prefix` and the
`cache:all_ids` set, which all installations in the same database share. Other keys in the database stayed. Mage-OS 3
and older Magento releases used `Cm_Cache_Backend_Redis`, whose flush empties the whole database, and many deployment
scripts still expect that. Give each installation its own logical cache databases.

In development, `cache:flush` is the catch-all that covers every change that only needs a cache cleaned, and the pages
of these docs use it where the exact types don't matter. The narrower `cache:clean` types for each kind of change are in
the table on
[Development workflows](/docs/{{version}}/recommended-development-workflows#content-what-to-run-after-a-change). In
production, clean only the types a deployment needs, because `cache:flush` empties the whole storage and every page is
built again.

When the list includes `full_page`, or when you give no list, both commands also purge Varnish if it serves the
full page cache.

In the Admin, **System > Tools > Cache Management** shows the same list. The **Refresh** action cleans the
selected types like `cache:clean`. **Flush Magento Cache** cleans all entries that Mage-OS wrote, and
**Flush Cache Storage** empties the storage like `cache:flush`.

## Cache storage

Without further configuration, the cache lives in the file system, in `var/cache/` and `var/page_cache/`. That
works for development. In production, keep the cache in Valkey (or Redis) and serve the full page cache from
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
> In Mage-OS 4.0.0 to 4.2.0, a `backend` in `env.php` other than `redis`, `valkey`, `symfony_l2` or another short
> identifier silently caches to `var/cache/`
> ([mageos-magento2#522](https://github.com/mage-os/mageos-magento2/issues/522)). This includes `Cm_Cache_Backend_Redis`
> and `Magento\Framework\Cache\Backend\Redis` from an older `env.php`, and backend classes of your own, which Mage-OS
> never instantiates. Write the backend with `setup:config:set` as above, or use the short identifiers when you copy an
> `env.php`.

## Use the cache in your code

Inject `Magento\Framework\App\CacheInterface`. The cache stores strings,
so serialize arrays with `Magento\Framework\Serialize\SerializerInterface`
(JSON by default). In `Model/ShippingRates.php`, `RateClient` stands for
a client that returns the same rates for everyone in a given country.
Give each country a key so you can refresh its rates independently.

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\App\CacheInterface;
use Magento\Framework\Serialize\SerializerInterface;

class ShippingRates
{
    private const KEY_PREFIX = 'vendor_shipping_rates_';
    private const CACHE_LIFETIME = 3600;

    public function __construct(
        private readonly CacheInterface $cache,
        private readonly SerializerInterface $serializer,
        private readonly RateClient $rateClient
    ) {
    }

    public function getRates(string $countryId): array
    {
        $cacheKey = self::KEY_PREFIX . $countryId;
        $cached = $this->cache->load($cacheKey);
        if ($cached !== false) {
            return $this->serializer->unserialize($cached);
        }

        $rates = $this->rateClient->fetch($countryId);
        $this->cache->save(
            $this->serializer->serialize($rates),
            $cacheKey,
            [],
            self::CACHE_LIFETIME
        );

        return $rates;
    }

    public function clearCountry(string $countryId): void
    {
        $this->cache->remove(self::KEY_PREFIX . $countryId);
    }
}
```

- `load()` returns `false` on a miss. `remove($cacheKey)` deletes one entry.
  Call `getRates('DE')` twice, then `clearCountry('DE')` and `getRates('DE')`
  again. Only the first and third reads should call the client. A cached
  result for `AT` should survive.
- To group entries, pass tags as the third argument of `save()` and call
  `clean([$tag])` when the data changes. Test this on your cache backend.
  On Mage-OS 4.2.0 the filesystem adapter removed the tagged entries.
  With `GenericTagAdapter` over an in-memory Symfony tag-aware cache,
  `clean([$tag])` returned `true` but the next read still returned the old rates.
  Check the value after cleaning. When you know the key, use `remove()`.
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

## Cache tags of an entity

Cached block HTML and cached pages are removed through the tags of the entities they show. A model returns its tags
from `getIdentities()` of `Magento\Framework\DataObject\IdentityInterface`: a tag for each entity and a tag for lists
of entities. `Model/Faq.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\DataObject\IdentityInterface;
use Magento\Framework\Model\AbstractModel;

class Faq extends AbstractModel implements IdentityInterface
{
    public const CACHE_TAG = 'vendor_faq';

    protected $_cacheTag = self::CACHE_TAG;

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

When the model is saved or deleted through its resource model or a repository, two things happen:

- `Magento\Framework\Model\AbstractModel` dispatches the `clean_cache_by_tags` event. Its observers remove the pages
  with the model's identities from the built-in page cache (`Magento\PageCache\Observer\FlushCacheByTags`) or purge
  them from Varnish (`Magento\CacheInvalidate\Observer\InvalidateVarnishObserver`).
- `AbstractModel::cleanModelCache()` removes the entries with the `$_cacheTag` tag from the cache storage, which
  includes the `block_html` entries. Without `$_cacheTag`, saving an FAQ purged the page from Varnish, but the page was
  rendered again with the old block HTML. The CMS page and block models set `$_cacheTag` the same way. EAV entities,
  such as products and categories, don't need it: a plugin on `Magento\Eav\Model\Entity\AbstractEntity` cleans the
  `block_html` and `collections` entries with the entity's identities.

Core tags look the same: `cat_p` and `cat_p_<id>` for products, `cat_c_<id>` for categories, `cms_p_<id>` for CMS
pages, `cms_b_<id>` and `cms_b_<identifier>` for CMS blocks.

## Cache the HTML of a block

Mage-OS renders a block on every request unless the block has a cache lifetime. With one, and with the `block_html`
cache type enabled, `Magento\Framework\View\Element\AbstractBlock::toHtml()` loads the HTML from the cache, or renders
it and saves it. This saves work on pages that the full page cache doesn't serve, and on the first request for a page.

`Block/FaqList.php` lists FAQ entries, as many as its `limit` argument allows:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Block;

use Magento\Framework\DataObject\IdentityInterface;
use Magento\Framework\View\Element\Template;
use Magento\Framework\View\Element\Template\Context;
use Vendor\Module\Model\Faq;
use Vendor\Module\Model\ResourceModel\Faq\CollectionFactory;

class FaqList extends Template implements IdentityInterface
{
    public function __construct(
        Context $context,
        private readonly CollectionFactory $collectionFactory,
        array $data = []
    ) {
        parent::__construct($context, $data);
    }

    /**
     * @return Faq[]
     */
    public function getFaqs(): array
    {
        $collection = $this->collectionFactory->create()
            ->setOrder('faq_id', 'ASC')
            ->setPageSize((int)$this->getData('limit') ?: 10);

        return $collection->getItems();
    }

    public function getCacheKeyInfo(): array
    {
        return array_merge(parent::getCacheKeyInfo(), ['limit' => (int)$this->getData('limit')]);
    }

    public function getIdentities(): array
    {
        return [Faq::CACHE_TAG];
    }
}
```

`view/frontend/layout/cms_index_index.xml` shows the first three questions at the top of the home page and all of them
at the bottom, and gives both blocks a lifetime of one day:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="content">
            <block class="Vendor\Module\Block\FaqList" name="vendor.faq.top"
                   template="Vendor_Module::faq/list.phtml" before="-">
                <arguments>
                    <argument name="limit" xsi:type="number">3</argument>
                    <argument name="cache_lifetime" xsi:type="number">86400</argument>
                </arguments>
            </block>
            <block class="Vendor\Module\Block\FaqList" name="vendor.faq.all"
                   template="Vendor_Module::faq/list.phtml" after="-">
                <arguments>
                    <argument name="limit" xsi:type="number">10</argument>
                    <argument name="cache_lifetime" xsi:type="number">86400</argument>
                </arguments>
            </block>
        </referenceContainer>
    </body>
</page>
```

`view/frontend/templates/faq/list.phtml`:

```php
<?php
/**
 * @var \Vendor\Module\Block\FaqList $block
 * @var \Magento\Framework\Escaper $escaper
 */
?>
<dl class="vendor-faq">
    <?php foreach ($block->getFaqs() as $faq): ?>
        <dt><?= $escaper->escapeHtml($faq->getData('question')) ?></dt>
        <dd><?= $escaper->escapeHtml($faq->getData('answer')) ?></dd>
    <?php endforeach; ?>
</dl>
```

### Cache lifetime

`cache_lifetime` is in seconds. Set it as a layout argument as above, or in the block's `_construct()` with
`$this->addData(['cache_lifetime' => 86400])`, as core blocks such as `Magento\Catalog\Block\Product\NewProduct` do.
Without it, or with the `block_html` type disabled, the block is rendered on every request. The lifetime applies to the
`block_html` entry only. A cached page keeps its own lifetime, see
[What a cached page contains](#content-what-a-cached-page-contains).

### Cache key

`getCacheKeyInfo()` returns the parts that the key is built from. Mage-OS hashes them together with the encryption key
into `BLOCK_<sha256>`. For a template block, the parts are the store code, the template file, the base URL and the
template name. Layout arguments aren't among them: without the `limit` part above, both blocks shared one entry, and
the list at the bottom showed three questions instead of all of them.

Add every value the HTML depends on: layout arguments, request parameters, and the customer group or currency from
`Magento\Framework\App\Http\Context` when prices or group-specific content are shown. `NewProduct` adds the customer
group with `$this->httpContext->getValue(\Magento\Customer\Model\Context::CONTEXT_GROUP)`. A block with a
`cache_key` value uses `CUSTOM_BLOCK_<value>` instead, and you're responsible for making that value unique.

### Cache tags

The entry carries the `block_html` tag, the tags from a `cache_tags` array (layout argument or block data) and, if the
block implements `IdentityInterface`, the tags from `getIdentities()`. `cache:clean block_html` removes it, and so does
saving an entity whose tag it carries, as described in [Cache tags of an entity](#content-cache-tags-of-an-entity).
Only the identities also end up on the page, in `X-Magento-Tags`; `cache_tags` stay in the block cache.

In Valkey, the two lists above were two entries with these tags:

```bash
valkey-cli -n 0 smembers cache:tags:69d_VENDOR_FAQ
valkey-cli -n 0 smembers cache:id_tags:69d_BLOCK_B3A17A0EAB58678A1BD72E9B038E78EEA88C8C59DFB8703E9C318399A7FB3B1C
```

```text
BLOCK_B3A17A0EAB58678A1BD72E9B038E78EEA88C8C59DFB8703E9C318399A7FB3B1C
BLOCK_C3DC0373F55A4645250DA68F6F26731C5344BED4FB7E18210D0D625B1EF0E56B
BLOCK_HTML
VENDOR_FAQ
MAGE
```

### What not to cache

- Customer data. A block that shows the current customer's name or cart must not have a cache lifetime, and must not be
  on a cached page either. Load such data as a customer section; see
  [Private content and customer sections](/docs/{{version}}/private-content-on-luma).
- Children you want to keep fresh. A child block's HTML is part of its parent's entry: the child of a cached parent
  showed the time of the parent's first rendering on every later request.

## Full page cache

### What a cached page contains

Which controller responses the full page cache stores is described in
[What the full page cache does with the response](/docs/{{version}}/storefront-controllers-and-routing#content-what-the-full-page-cache-does-with-the-response).
A cacheable page gets `Cache-Control: public, max-age=<ttl>, s-maxage=<ttl>`, where the TTL comes from
`system/full_page_cache/ttl` (**Stores > Configuration > Advanced > System > Full Page Cache > TTL for public
content**, 604800 seconds by default). Varnish and the built-in cache store the page for that time, or until one of its
tags is purged.

A cached page is sent to every visitor with the same `X-Magento-Vary` cookie, so it must not contain anything that
belongs to one visitor. Mage-OS clears the customer session before it renders the blocks of a cacheable page; customer
data comes from customer sections instead, see
[Private content and customer sections](/docs/{{version}}/private-content-on-luma). Content that differs per customer
group, currency or a value of your own is cached once per value, see
[Add your own variation](#content-add-your-own-variation).

A page is cached only if no block in its layout has `cacheable="false"`. One such block makes the whole page
uncacheable. A block that another layout file removes with `remove="true"` doesn't count; one hidden with
`display="false"` still does.

### Purge pages by tag

While a page is rendered, every block in the layout that implements `IdentityInterface` adds the tags from its
`getIdentities()` method. They're sent in the `X-Magento-Tags` response header, and Varnish or the built-in cache stores
the page under them. With the FAQ lists above, the home page carried `vendor_faq`:

```text
x-magento-tags: store,cms_b,mageos_seo_organization,mageos_seo_cms_2,vendor_faq,cms_p_2
```

Saving FAQ 2 sent two purge requests to Varnish, for `vendor_faq` and `vendor_faq_2`, and the next request for the
home page was a `MISS`. Only blocks are checked, so a page needs a block class with `getIdentities()` even when a view
model loads the data. A block that renders one FAQ returns `Faq::CACHE_TAG . '_' . $faqId`; a list returns the list
tag, or the tags of the entries it shows plus a tag that changes when a new entry appears.
[Example: newest products on the home page](/docs/{{version}}/layouts-blocks-and-templates#content-example-newest-products-on-the-home-page)
shows that case for products.

```text diagram=cache-tags
Save FAQ 2
  vendor_faq   → FAQ list on home page → MISS on next request
  vendor_faq_2 → FAQ 2 detail page     → MISS on next request
  vendor_faq_3 → FAQ 3 alone           → still cached
```

If you change entities without saving models, for example with direct SQL during an import, purge the tags yourself.
`Magento\Framework\Indexer\CacheContext` turns entity ids into the same tags; the event purges the page cache, and
`clean()` removes the block HTML. `Model/FaqCacheInvalidator.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\App\CacheInterface;
use Magento\Framework\Event\ManagerInterface;
use Magento\Framework\Indexer\CacheContextFactory;

class FaqCacheInvalidator
{
    public function __construct(
        private readonly CacheContextFactory $cacheContextFactory,
        private readonly ManagerInterface $eventManager,
        private readonly CacheInterface $cache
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
        $this->cache->clean($cacheContext->getIdentities());
    }
}
```

`CacheContextFactory` is generated by Mage-OS; you don't write it. After an `UPDATE` of FAQ 3 in the database,
`invalidate([3])` purged `vendor_faq_3` and `vendor_faq` from Varnish and removed both block entries, and the home page
showed the new question.

To check, request a page twice: the `X-Magento-Cache-Debug` response header changes from `MISS` to `HIT`, and after
you save an entity whose tag the page carries, it's `MISS` again. When Mage-OS sends the header is described in
[Check full page cache hits](/docs/{{version}}/performance-testing#content-check-full-page-cache-hits).

### Add your own variation

Varnish and the built-in cache keep one copy of a page per URL and per value of the `X-Magento-Vary` cookie. The cookie
is a hash of the values in `Magento\Framework\App\Http\Context`. Core modules add the customer group and login state
(`Magento\Customer\Model\App\Action\ContextPlugin`), the store and currency (`Magento\Store\App\Action\Plugin\Context`)
and the tax rates (`Magento\Tax\Model\App\Action\ContextPlugin`). Only values that differ from their default go
into the hash, so a visitor with default values gets no cookie and shares the plain copy.

Add a value when a block shows something that depends on a choice of the visitor that every page should follow. In
this example, the visitor picks a delivery region. `Model/Region.php` keeps it in the session, as core keeps the
currency, and writes it into the HTTP context:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\App\Http\Context as HttpContext;
use Magento\Framework\Session\SessionManagerInterface;

class Region
{
    public const CONTEXT_KEY = 'vendor_region';
    public const DEFAULT_REGION = 'all';
    public const REGIONS = ['all', 'north', 'south'];

    public function __construct(
        private readonly SessionManagerInterface $session,
        private readonly HttpContext $httpContext
    ) {
    }

    public function get(): string
    {
        $region = (string)$this->session->getData(self::CONTEXT_KEY);

        return in_array($region, self::REGIONS, true) ? $region : self::DEFAULT_REGION;
    }

    public function set(string $region): void
    {
        $this->session->setData(self::CONTEXT_KEY, $region);
        $this->updateContext();
    }

    public function updateContext(): void
    {
        $this->httpContext->setValue(self::CONTEXT_KEY, $this->get(), self::DEFAULT_REGION);
    }
}
```

The third argument of `setValue()` is the default. A plugin sets the value before every storefront action, so it's
known when the response sets the cookie. `etc/frontend/di.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Framework\App\ActionInterface">
        <plugin name="vendor_module_region_context" type="Vendor\Module\Plugin\RegionContext"/>
    </type>
</config>
```

`Plugin/RegionContext.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Plugin;

use Magento\Framework\App\ActionInterface;
use Vendor\Module\Model\Region;

class RegionContext
{
    public function __construct(
        private readonly Region $region
    ) {
    }

    public function beforeExecute(ActionInterface $subject): void
    {
        $this->region->updateContext();
    }
}
```

The region changes in a POST request, which Varnish passes to Mage-OS, so the response sets the new cookie. The route
`vendor_module` with the front name `vendor` is declared in `etc/frontend/routes.xml`, see
[Storefront controllers and routing](/docs/{{version}}/storefront-controllers-and-routing).
`Controller/Region/Select.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Controller\Region;

use Magento\Framework\App\Action\HttpPostActionInterface;
use Magento\Framework\App\RequestInterface;
use Magento\Framework\Controller\Result\Redirect;
use Magento\Framework\Controller\Result\RedirectFactory;
use Vendor\Module\Model\Region;

class Select implements HttpPostActionInterface
{
    public function __construct(
        private readonly RequestInterface $request,
        private readonly RedirectFactory $redirectFactory,
        private readonly Region $region
    ) {
    }

    public function execute(): Redirect
    {
        $region = (string)$this->request->getParam('region');
        if (in_array($region, Region::REGIONS, true)) {
            $this->region->set($region);
        }

        return $this->redirectFactory->create()->setRefererOrBaseUrl();
    }
}
```

A view model on the home page reads the value with `HttpContext::getValue('vendor_region')`, and its template prints
it. With a new plugin, remove the generated code as described in
[Development workflows](/docs/{{version}}/recommended-development-workflows#content-what-to-run-after-a-change):
before that, the plugin didn't run. Then a guest, a visitor who chose `north` and one who chose `south` each got their
own cached copy of the home page. The POST needs a form key in the request and in the `form_key` cookie; curl keeps
the cookies of the response in `north.txt`:

```bash
curl -s -o /dev/null -D - -b 'form_key=<form-key>' -c north.txt -d 'form_key=<form-key>&region=north' https://app.shop.test/vendor/region/select/
curl -s -D - -b north.txt https://app.shop.test/ | grep -i -E '^x-magento-cache-debug|Delivery region'
```

```text
set-cookie: X-Magento-Vary=11d46772dac86401e30354d0e7daecd4595d2f11e01cd52e8a2e92785bedd22e; expires=...; Max-Age=3600; path=/; secure; HttpOnly; SameSite=Lax
```

| Request | `X-Magento-Cache-Debug` | Shown |
|---------|-------------------------|-------|
| Guest, twice | `MISS`, then `HIT` | Delivery region: all |
| `north`, twice | `MISS`, then `HIT` | Delivery region: north |
| `south`, twice | `MISS`, then `HIT` | Delivery region: south |
| Guest again | `HIT` | Delivery region: all |

The built-in cache stored the same three copies. Keep the value where it expires together with the cookie: the cookie
lives as long as the session cookie (`web/cookie/cookie_lifetime`, 3600 seconds here). A request whose cookie doesn't
match the computed value isn't cached: Mage-OS answers it with `no-cache` and sets the right cookie.

GraphQL requests use the `X-Magento-Cache-Id` header instead of the cookie; see
[GraphQL APIs](/docs/{{version}}/graphql-apis#content-caching).

### Cache part of a page for a shorter time

A block with a `ttl` attribute in layout XML gets its own cache lifetime under Varnish. Mage-OS replaces it with an
ESI tag, and Varnish fetches and caches the block separately. Luma's main menu works this way: `catalog.topnav` has
`ttl="3600"` in `Magento_Theme::default.xml`. Use it for a part of many pages that changes more often than the pages,
or that has tags of its own that shouldn't purge every page. `view/frontend/layout/default.xml`:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="content">
            <block name="vendor.dispatch.notice" template="Vendor_Module::dispatch-notice.phtml" ttl="30"/>
        </referenceContainer>
    </body>
</page>
```

The HTML from Mage-OS, before Varnish processes it, contained:

```text
<esi:include src="http://app.shop.test/page_cache/block/esi/blocks/%5B%22vendor.dispatch.notice%22%5D/handles/WyJkZWZhdWx0IiwiY21zX2luZGV4X2luZGV4IiwiY21zX3BhZ2VfdmlldyJd/" />
```

- The URL names the block and the page's handles as base64-encoded JSON, here
  `["default","cms_index_index","cms_page_view"]`. Page-specific handles such as `cms_index_index_id_home` are left
  out, because the fragment is shared by all pages with the same handles.
- The fragment's response has `Cache-Control: max-age=30, public, s-maxage=30`. A block with `getIdentities()` sends
  its tags with the fragment instead of adding them to the page: the main menu's fragment carries the `cat_c_*` tags
  of the categories, the home page doesn't.
- The page stayed a `HIT` while its `Age` grew past 60 seconds, and the block was rendered again after 30 seconds. The
  generated VCL keeps expired objects for a day of grace, so the first request after the 30 seconds still got the old
  block and Varnish fetched a new one in the background.
- The block is rendered in its own request with only these handles, so it can't use what the controller of the page
  set up, such as the current product.
- Don't put a block with `ttl` into a page-specific handle. With one in `cms_index_index_id_home.xml`, the home page
  failed with HTTP 500 and `LogicException: Handle 'cms_index_index_id_home' must not contain blocks with 'ttl'
  attribute specified`.

The built-in cache ignores `ttl`: the block is rendered into the page, which is cached with the page's TTL, and its
identities are added to the page's tags. On an uncacheable page, the block is rendered into the page as well.

### Page numbers in category and search URLs

> **Warning**
> Mage-OS 4.0.0 to 4.2.0 redirect only some invalid values of `p`, such as
> `-1` and an empty value. Others return status 200: `?p=0` and `?p=abc` show
> page 1, and `?p=2abc` shows page 2. On category pages, each such URL also
> gets its own entry in the full page cache
> ([magento2#42083](https://github.com/magento/magento2/issues/42083)).
> The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/538)
> is unreleased.

With the fix, `p` must be a positive integer without a sign, leading zeros or other characters. Category and search
result pages redirect any other value to the same listing without `p`. They keep the other query parameters, such as
filters, sorting and page size:

| Request | Response |
|---------|----------|
| `/bags.html?price=10-20&p=0` | 301 to `/bags.html?price=10-20` |
| `/catalogsearch/result/?q=bag&p=abc` | 302 to `/catalogsearch/result/?q=bag` |
| `/catalogsearch/result/index/p/0/?q=bag` | 302 to `/catalogsearch/result/?q=bag` |
| `/bags.html?p=2` | 200, page 2 |

Varnish doesn't store these redirects, so every request with an invalid value reaches PHP. If your theme or module
builds listing URLs itself, for example for infinite scrolling, start with `p=1` or leave `p` out.

The advanced search, `/catalogsearch/advanced/result/`, doesn't check `p` and still returns 200.

### Pages past the last page

> **Warning**
> Mage-OS 4.0.0 to 4.2.0 return status 200 with an empty listing for a page
> number past the last page, so search engines can report a soft 404
> ([magento2#42084](https://github.com/magento/magento2/issues/42084)).
> The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/541)
> is unreleased.

With the fix, category and search result pages redirect such a request to the last page and keep the other query
parameters. For a category with two pages and one with a single page:

| Request | Response |
|---------|----------|
| `/bags.html?p=5&product_list_order=name` | 301 to `/bags.html?p=2&product_list_order=name` |
| `/hats.html?p=3` | 301 to `/hats.html` |

To answer with 410 instead, change **Stores > Configuration > Catalog > Catalog > Search Engine Optimization > Page
Number Past the Last Page** to **Gone (410)**. You can set it per store view:

```bash
bin/magento config:set catalog/seo/out_of_range_page_action gone
bin/magento cache:clean config full_page
```

The value `redirect` is the default. Neither response is stored in the full page cache. Empty pages that were cached
before the update stay in the cache until they expire or you clean it.

The check covers the listing blocks `category.products.list` and `search_result_list`, in Luma and Hyvä. It doesn't
look at other product lists or at the advanced search. If your theme or module gives the main listing another block
name, add it to the `mainListings` argument of `Magento\Catalog\Plugin\Block\Product\HandleOutOfRangePage` in
`etc/frontend/di.xml`, with the lower-case full action name, such as `catalog_category_view`, as the item name.

The same applies to very large page numbers, such as `?p=100000000`. In Mage-OS 4.0.0 to 4.2.0, they fail in the
search adapter instead. See [Page numbers far past the last
result](/docs/{{version}}/search#content-page-numbers-far-past-the-last-result).

## Inspect the cache

### Keys in Valkey

With Valkey or Redis, Mage-OS 4 stores each entry under `<id_prefix>:<ID>`, where the id is upper-cased. Two sets per
tag and entry let it clean by tag:

| Key | Holds |
|-----|-------|
| `69d_:SYSTEM_STORES_DEFAULT` | The entry, with its data, tags and expiry time. Its TTL is the lifetime. |
| `cache:tags:69d_<TAG>` | The ids of the entries with this tag |
| `cache:id_tags:69d_<ID>` | The tags of this entry |
| `cache:all_ids` | All ids, shared by all installations in the database |

`id_prefix` comes from `env.php`; without it, Mage-OS uses the first three characters of the MD5 hash of the
`app/etc/` path and `_`. Mage-OS 3 used keys like `zc:k:<prefix><ID>` instead. To look around:

```bash
valkey-cli -n 0 --scan --pattern '69d_:*' | head
valkey-cli -n 0 smembers cache:tags:69d_CONFIG
valkey-cli -n 0 ttl 69d_:BLOCK_B3A17A0EAB58678A1BD72E9B038E78EEA88C8C59DFB8703E9C318399A7FB3B1C
```

With the built-in page cache in Valkey, the page cache database (db 1 above) holds one `69d_:<SHA1>` key per page and
variant, with the same tag sets. Every page carries the `FPC` tag. With Varnish, the page cache database stays empty.

### Files in var/cache

With the file backend, each entry is a file `var/cache/<id_prefix>/<c>/<c>/<hash>`: the first line is the expiry time,
the second the id, the rest the serialized data. `var/cache/tags/<TAG>` lists the ids of a tag, one per line. The
built-in page cache uses the same layout in `var/page_cache/`. To find the entry of a block:

```bash
grep -rl 'vendor-faq' var/cache/69d_ | head -1
```

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, processes that save entries with the same tag at the same time overwrite each other's
> changes to the tag file ([mageos-magento2#485](https://github.com/mage-os/mageos-magento2/issues/485)). The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/486) is unreleased.

An entry whose id is lost survives a clean by tag and stays outdated until it expires. In a test on 4.2.0, two processes
that each saved 500 entries with one tag left 25 to 127 of the 1,000 ids in the file; with the fix, all of them. If a
clean by tag doesn't remove an entry, run `bin/magento cache:flush`. In production, keep the cache in
[Valkey](/docs/{{version}}/scalability-options-and-recommendations), which has no tag files.

### Headers and logs

| Header | Sent by | Shows |
|--------|---------|-------|
| `X-Magento-Cache-Debug` | The generated VCL, or Mage-OS in developer mode with the built-in cache | `MISS`, `HIT`; Varnish also `HIT-GRACE` and `UNCACHEABLE` |
| `X-Magento-Tags` | Mage-OS | The page's tags. The generated VCL removes it; with the built-in cache, Mage-OS sends it in developer mode only. |
| `Cache-Control` | Mage-OS | `public, max-age=..., s-maxage=...` for a cacheable page, `no-store, no-cache, must-revalidate, max-age=0` otherwise. For a page from its cache, the generated VCL sends `must-revalidate, max-age=60` to the browser instead. |
| `Age` | Varnish | Seconds since Varnish stored the page |

To see the tags behind Varnish, request the page from the web server that Varnish uses as backend, with the host name
of the store, or watch the backend responses with `varnishlog -i BerespHeader`.

`var/log/debug.log` logs every page cache purge and every clean by tag as `cache_invalidate`, with the tags or the
Varnish pattern, so you can see what a save removed. Mage-OS writes this log outside production mode, and in production
mode after `bin/magento setup:config:set --enable-debug-logging=true`:

```bash
grep cache_invalidate var/log/debug.log | tail -3
```

```text
main.DEBUG: cache_invalidate:  {"method":"GET","url":"http:/","invalidateInfo":{"servers":[{"Laminas\\Uri\\Uri":"http://varnish:80/"}],"formattedTagsChunk":"((^|,)vendor_faq(,|$))"}} []
main.DEBUG: cache_invalidate:  {"method":"GET","url":"http:/","invalidateInfo":{"servers":[{"Laminas\\Uri\\Uri":"http://varnish:80/"}],"formattedTagsChunk":"((^|,)vendor_faq_2(,|$))"}} []
main.DEBUG: cache_invalidate:  {"method":"GET","url":"http:/","invalidateInfo":{"tags":["vendor_faq_3","vendor_faq"],"mode":"matchingAnyTag"}} []
```

With Varnish, the bundled `Elgentos_VarnishExtended` module sends one purge request per tag, so a save logs one line
per tag, after an extra request with an empty pattern that removes nothing
([elgentos/magento2-varnish-extended#143](https://github.com/elgentos/magento2-varnish-extended/issues/143)).

### Why a page isn't cached

What each case looked like with the generated VCL:

| Case | Result |
|------|--------|
| A block with `cacheable="false"` in one of the page's layout files, such as `checkout.cart` on the cart page | `UNCACHEABLE`, `Cache-Control: no-store, no-cache, ...` |
| A POST request, or any method other than GET and HEAD | `UNCACHEABLE`: Varnish passes it to Mage-OS |
| The 404 page, a redirect or another status than 200 | `UNCACHEABLE` |
| The `full_page` cache type disabled | `UNCACHEABLE`, no `X-Magento-Tags` |
| An `X-Magento-Vary` cookie that doesn't match the visitor's context | `UNCACHEABLE`, and the response deletes or replaces the cookie |
| A redirect that set a session message | Not a reason: the message travelled in the `mage-messages` cookie, and the next page was a `HIT` |

To find a `cacheable="false"` block, search the layout files of the page's handles, which are `default`, the full
action name such as `checkout_cart_index` and page-specific ones such as `catalog_product_view_type_simple`:

```bash
grep -rn 'cacheable="false"' vendor/*/*/view/frontend/layout app/code/*/*/view/frontend/layout app/design/frontend \
    --include=default.xml --include=checkout_cart_index.xml
```

The search also finds the attribute in comments, as in the `default.xml` files of `MageOS_Faq` and `MageOS_Seo`, which
explain why their blocks don't have it.

If a page is cacheable but shows old content, check its tags (`X-Magento-Tags`, see above) against what a save purges
(`debug.log`). A block without `getIdentities()` doesn't add tags, and a product saved in the Admin purges `cat_p_<id>`
but not `cat_p`.

A category page that is empty although the category has products may have been cached while the search engine was down.
See [Category pages stay empty after an
outage](/docs/{{version}}/search#content-category-pages-stay-empty-after-an-outage).

## Code written for the Zend_Cache backends

Mage-OS 4 (Magento Open Source 2.4.9) replaced the `Zend_Cache` frontend and the `Cm_Cache_Backend_*` backends with an
adapter based on `symfony/cache`. `CacheInterface`, the cache types and `clean()` with tags work as before. What
changed for code that reaches deeper:

- `\Zend_Cache::CLEANING_MODE_*` constants still work: the `mage-os/zend-cache` package is still installed, and the
  values are the same strings as in `Magento\Framework\Cache\CacheConstants`, which is new in Mage-OS 4. Use
  `CacheConstants` in code for Mage-OS 4 only, and the constants of `Zend_Cache` in code that also runs on Mage-OS 3.
- `getLowLevelFrontend()` returns `Magento\Framework\Cache\Frontend\Adapter\Symfony\LowLevelFrontend` instead of a
  `Zend_Cache_Core`, and `getBackend()` returns `Magento\Framework\Cache\Frontend\Adapter\Symfony\BackendWrapper`
  instead of a `Cm_Cache_Backend_Redis`. Type hints or `instanceof` checks on the old classes fail. The low-level
  frontend still has `getIdsMatchingTags()`, but `getBackend()->clean()` only accepts the `all` and `old` modes and
  throws `InvalidArgumentException` for the tag modes. Clean by tag through the frontend or `CacheInterface`.
- A backend class in `env.php`, including your own subclass of `Cm_Cache_Backend_Redis`, isn't used: the entries go
  to `var/cache/` (see the warning under [Cache storage](#content-cache-storage)).
- `cache:flush` no longer empties the whole Valkey or Redis database, see
  [Manage the cache on the command line](#content-manage-the-cache-on-the-command-line).
- Keys in Valkey and files in `var/cache/` have a new layout, see [Inspect the cache](#content-inspect-the-cache).
  Scripts that scanned for `zc:k:*` or `mage--*` find nothing.

## Related pages

- [cache.xml](/docs/{{version}}/cache_xml)
- [Layouts, blocks and templates](/docs/{{version}}/layouts-blocks-and-templates): blocks, view models and the layout
  attributes `cacheable` and `ttl`
- [Private content and customer sections](/docs/{{version}}/private-content-on-luma): customer data on cached pages
- [Storefront controllers and routing](/docs/{{version}}/storefront-controllers-and-routing): which responses the full
  page cache stores
- [Deploying to production](/docs/{{version}}/production-deployment): Valkey, Redis and Varnish setup
- [Performance testing](/docs/{{version}}/performance-testing): checking cache hits
- [Performance best practices](/docs/{{version}}/performance-best-practices)
- [CLI commands](/docs/{{version}}/cli-commands)
- [Events and observers](/docs/{{version}}/events)
- [GraphQL APIs](/docs/{{version}}/graphql-apis#content-caching): `@cache` and the cache tags of GraphQL responses

## Frequently asked questions

### Does cache:flush empty the whole Valkey database?

No, not in Mage-OS 4. It deletes the keys of the installation's `id_prefix` and the shared `cache:all_ids` set; other
keys in the same database stayed. Mage-OS 3 emptied the whole database with `Cm_Cache_Backend_Redis`.

### Why does my block still show old data after I saved the entity?

The block's HTML is cached and nothing removed it. For a flat model, the save only cleans the block cache by the
model's `$_cacheTag`; set it to the tag that the block returns from `getIdentities()`. If the block shows other
instances of the same template, check its cache key: layout arguments aren't part of it by default.

### Why doesn't saving a product in the Admin purge pages tagged cat_p?

`Magento\Catalog\Model\Product::getIdentities()` adds the general `cat_p` tag only in the storefront area. A save in
the Admin purges `cat_p_<id>`, the product's category tags and, for a new product, `cat_p_new`. `cat_p` itself is
purged by full reindexes of the product indexers.

### Do session messages make a page uncacheable?

No. A redirect moves the messages into the `mage-messages` cookie, and Luma shows them from there; the page after the
redirect came from the cache.

### How do I see X-Magento-Tags when Varnish removes the header?

Request the page from the backend web server directly, with the store's host name, or use `varnishlog -i BerespHeader`.
With the built-in cache in developer mode, Mage-OS sends the header to the browser.
