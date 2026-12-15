---
description: Reference for cache.xml in Mage-OS. Declare a custom cache type with label, description and class, then enable it and use it in your code.
keywords: Mage-OS, cache.xml, custom cache type, TagScope, FrontendPool, cache:enable, Cache Management
---

# cache.xml

[TOC]

`etc/cache.xml` declares cache types: the rows under **System > Cache Management** and in
`bin/magento cache:status`. Each type points to a class that tags its entries, so the type can be cleaned on
its own without flushing the whole cache. The files are read by `Magento\Framework\Cache\Config\Reader` and
listed by `Magento\Framework\App\Cache\TypeList`. Run
`bin/magento cache:clean config` after changing the declarations.
Enable or disable a type with `bin/magento cache:enable` or
`bin/magento cache:disable`. Mage-OS stores that state under `cache_types`
in `app/etc/env.php`.

## Location and merging

- Path: `<module>/etc/cache.xml`. There are no area-specific variants.
- Files from all modules are merged by the `name` attribute of `<type>`.
- Schema: `urn:magento:framework:Cache/etc/cache.xsd`.

## Example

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

`Model/Cache/Type.php`, built like core types such as `Magento\Eav\Model\Cache\Type`:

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

`TYPE_IDENTIFIER` must match the `name` in `cache.xml`. `FrontendPool::get()` wraps the cache storage in
`Magento\Framework\App\Cache\Type\AccessProxy`: while the type is disabled, `load()` returns `false` and
`save()` stores nothing. If `TYPE_IDENTIFIER` and `name` differ, the proxy checks the status of a type that doesn't
exist, so nothing is ever cached, even after `cache:enable vendor_module`. `TagScope` adds `CACHE_TAG` to every
entry, so cleaning the type removes only its own entries.

## Reference

### config

Root element. Contains one or more `<type>` elements. Each `name` may appear only once per file.

### type

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Cache type id, used by the `bin/magento cache:*` commands, in `env.php` and by `FrontendPool::get()`. Core ids are lowercase with underscores. |
| `instance` | yes | Class of the cache type, an implementation of `Magento\Framework\Cache\FrontendInterface`, usually a subclass of `Magento\Framework\Cache\Frontend\Decorator\TagScope`. |
| `translate` | no | Child elements to translate, comma-separated. Core files use `label,description`. |

Both child elements are required, once each, in any order:

| Element | Description |
|---------|-------------|
| `<label>` | Name of the type in **System > Cache Management**. |
| `<description>` | Text in the **Description** column of **Cache Management**. |

## Enable and use the cache type

A new cache type is disabled until it's enabled. `bin/magento setup:install` enables all types, but
`setup:upgrade` doesn't enable types that a module adds later:

```bash
bin/magento cache:clean config
bin/magento cache:enable vendor_module
bin/magento cache:status
```

Every environment needs this step. A type that `cache_types` in `app/etc/env.php` doesn't list as enabled counts as
disabled, so the code runs uncached without an error. Run `cache:enable vendor_module` in the deployment once, or add
`'vendor_module' => 1` under `cache_types` in `env.php`.

Use a type of your own when merchants or deployments should see, clean
or disable your entries separately. For a few entries with known keys,
the shared `Magento\Framework\App\CacheInterface` is enough, as shown in
[Performance best practices](/docs/{{version}}/performance-best-practices#content-cache-expensive-results).

Inject the type class wherever you need it. `RateClient` stands for your own API client:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\Serialize\SerializerInterface;
use Vendor\Module\Model\Cache\Type as CacheType;

class RateProvider
{
    private const CACHE_LIFETIME = 3600;
    private const KEY_PREFIX = 'vendor_module_rates_';

    public function __construct(
        private readonly CacheType $cache,
        private readonly SerializerInterface $serializer,
        private readonly RateClient $rateClient
    ) {
    }

    public function getRates(string $currency): array
    {
        $cacheKey = self::KEY_PREFIX . $currency;
        $cached = $this->cache->load($cacheKey);
        if ($cached !== false) {
            return $this->serializer->unserialize($cached);
        }

        $rates = $this->rateClient->fetch($currency);
        $this->cache->save($this->serializer->serialize($rates), $cacheKey, [], self::CACHE_LIFETIME);

        return $rates;
    }

    public function clearCurrency(string $currency): void
    {
        $this->cache->remove(self::KEY_PREFIX . $currency);
    }
}
```

Call `clearCurrency('EUR')` to refresh the euro rates on the next read
and keep the other currencies cached. To empty the whole type, run
`bin/magento cache:clean vendor_module`, refresh it in **Cache Management**
or call `$this->cache->clean()`.

Test tag-based cleaning on your cache backend. In Mage-OS 4.2.0,
`TagScope` combines each requested tag with the type tag when you use
`CLEANING_MODE_MATCHING_ANY_TAG`. The filesystem adapter removes entries
that match both tags. For application caches, `GenericTagAdapter` with a
Symfony tag-aware cache removes entries that match either tag. That can
evict every currency and entries of other types that share the requested
tag.

When data changes that cached entries depend on, core code often marks the type as invalidated instead of cleaning it:
`Magento\Framework\App\Cache\TypeListInterface::invalidate('vendor_module')`. **Cache Management** then shows the
type as "Invalidated" until an admin refreshes it. **Flush Magento Cache** and **Flush Cache Storage** clean the type as
well; [Cache management](/docs/{{version}}/cache-management#content-manage-the-cache-on-the-command-line) explains the
difference.

## Related pages

- [Cache management](/docs/{{version}}/cache-management)
- [di.xml](/docs/{{version}}/di_xml)
- [CLI commands](/docs/{{version}}/cli-commands)
