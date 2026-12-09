---
description: Reference for cache.xml in Mage-OS. Declare a custom cache type with label, description and class, then enable it and use it in your code.
keywords: Mage-OS, cache.xml, custom cache type, TagScope, FrontendPool, cache:enable, Cache Management
---

# cache.xml

[TOC]

`etc/cache.xml` declares cache types: the rows under **System > Cache Management** and in
`bin/magento cache:status`. Each type points to a class that tags its entries, so the type can be cleaned on
its own without flushing the whole cache. The files are read by `Magento\Framework\Cache\Config\Reader` and
listed by `Magento\Framework\App\Cache\TypeList`. The declarations are cached in the `config` cache, so run
`bin/magento cache:flush` after a change. The file doesn't switch a type on or off: that state is stored
under `cache_types` in `app/etc/env.php` and changed with `bin/magento cache:enable` and `cache:disable`.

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
`save()` stores nothing. `TagScope` adds `CACHE_TAG` to every entry, so cleaning the type removes only its own
entries.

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
bin/magento cache:flush
bin/magento cache:enable vendor_module
bin/magento cache:status
```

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

    public function __construct(
        private readonly CacheType $cache,
        private readonly SerializerInterface $serializer,
        private readonly RateClient $rateClient
    ) {
    }

    public function getRates(string $currency): array
    {
        $cacheKey = 'vendor_module_rates_' . $currency;
        $cached = $this->cache->load($cacheKey);
        if ($cached !== false) {
            return $this->serializer->unserialize($cached);
        }

        $rates = $this->rateClient->fetch($currency);
        $this->cache->save($this->serializer->serialize($rates), $cacheKey, [], self::CACHE_LIFETIME);

        return $rates;
    }
}
```

To empty only this type, run `bin/magento cache:clean vendor_module`, refresh it in **Cache Management**, or
call `$this->cache->clean()`.

## Related pages

- [Cache management](/docs/{{version}}/cache-management)
- [di.xml](/docs/{{version}}/di_xml)
- [CLI commands](/docs/{{version}}/cli-commands)
