---
description: Change public methods of Mage-OS classes with before, after and around plugins. Signatures, sortOrder, disabling, area di.xml and limits.
keywords: Mage-OS, plugins, interceptors, di.xml, before plugin, after plugin, around plugin, proceed, sortOrder
---

# Plugins

[TOC]

A plugin runs your code before, after or around a public method of another class, without changing that class.
Mage-OS generates an `Interceptor` subclass for every class that has plugins and hands it out instead of the
original, so a plugin works for every object that is created through dependency injection or a factory.

Use a plugin to change the arguments or the return value of a method, or to wrap it. To react to something that
happened, check first whether core dispatches an event for it: an [observer](/docs/{{version}}/events) is
looser coupling.

## Declare a plugin

Plugins are declared in `di.xml`. This `etc/di.xml` declares the before and the around plugin from the examples
below:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Newsletter\Model\SubscriptionManagerInterface">
        <plugin name="vendor_module_normalize_subscriber_email"
                type="Vendor\Module\Plugin\NormalizeSubscriberEmail" sortOrder="10"/>
    </type>
    <type name="Magento\Catalog\Api\ProductRepositoryInterface">
        <plugin name="vendor_module_lock_product_save" type="Vendor\Module\Plugin\LockProductSave" sortOrder="10"/>
    </type>
</config>
```

| Attribute | Description |
|-----------|-------------|
| `type name` | The class or interface you intercept. A plugin on an interface runs for every class that implements it, a plugin on a class also for its subclasses. Prefer service contract interfaces (`Api\...Interface`): they change less between releases than the classes behind them. |
| `plugin name` | Unique per intercepted type. Start it with your module name; other modules use it to disable or reorder your plugin. |
| `plugin type` | Your plugin class. |
| `sortOrder` | Integer, default `0`. A lower value runs first; see "Execution order" below. |
| `disabled` | `true` switches the plugin off. |

The declaration doesn't name any methods. The plugin class decides which methods it intercepts through its
method names: `before`, `after` or `around`, followed by the method name with an uppercase first letter. For
`subscribe()` that is `beforeSubscribe()`, `afterSubscribe()` and `aroundSubscribe()`.

Mage-OS compiles the plugin calls into the generated interceptor classes (module `Creatuity_Interception`). Magento's
own generator looks the plugins up at run time, so there a cache flush was enough after a change. In Mage-OS,
`bin/magento cache:flush` alone doesn't apply a plugin that you add, remove, disable or reorder. In developer mode,
delete the generated code, then flush the cache:

```bash
rm -rf generated/code/* generated/metadata/*
bin/magento cache:flush
```

In production mode, `bin/magento setup:di:compile` generates the interceptors; see
[Deploying to production](/docs/{{version}}/production-deployment). To list the plugins declared for a class, run
`bin/magento dev:di:info 'Magento\Newsletter\Model\SubscriptionManagerInterface'`, with the area code
(`frontend`, `adminhtml`, ...) as an optional second argument. The list includes disabled plugins.

The interceptor of a class is `generated/code/<path of the class>/Interceptor.php`, for example
`generated/code/Magento/Catalog/Model/Product/Interceptor.php`. A breakpoint in its method steps into each plugin and
the original method. The section
[Creatuity_Interception](/docs/{{version}}/mage-os-bundled-third-party-modules#content-creatuityinterception) shows
what the compiled calls look like. The object manager creates one shared instance of each plugin class, so keep plugins
free of state.

If a plugin doesn't run, check these in order:

- `dev:di:info` with the area lists it. If not, the type name has a typo, or the plugin is declared in another area's
  `di.xml`.
- The generated code is current: delete it as shown above.
- The method is public and the object isn't one of the cases under
  [What plugins can't intercept](#content-what-plugins-cant-intercept).
- The method name of the plugin matches: `before`, `after` or `around` and the method name with an uppercase first
  letter.

## Before methods

```text
before<Method>(<Type> $subject, <arguments of the method>): ?array
```

A before method runs ahead of the original method. Return `null` to keep the arguments unchanged, or an array
that replaces them. The array replaces the whole argument list, so it must contain every argument in the
original order, not only the one you changed.

`Magento\Newsletter\Model\SubscriptionManagerInterface::subscribe(string $email, int $storeId)` subscribes an
email address. This plugin trims and lowercases the address first. `Plugin/NormalizeSubscriberEmail.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Plugin;

use Magento\Newsletter\Model\SubscriptionManagerInterface;

class NormalizeSubscriberEmail
{
    /**
     * @return array{0: string, 1: int}
     */
    public function beforeSubscribe(SubscriptionManagerInterface $subject, string $email, int $storeId): array
    {
        return [mb_strtolower(trim($email)), $storeId];
    }
}
```

With the plugin in place, subscribing ` Foo@Example.com ` stores `foo@example.com` in `newsletter_subscriber`.

## After methods

```text
after<Method>(<Type> $subject, <return value> $result, <arguments of the method>): <return value>
```

An after method runs once the original method returned. It receives the return value as `$result` and must
return a value of the same type, changed or not. The original arguments follow `$result`, as the before
methods left them. They are optional: declare them only if you need them. On a method that returns `void`, `$result`
is `null` and the value the after method returns is ignored.

The storefront loads the mini cart and other private data through customer data sections
([Private content and customer sections](/docs/{{version}}/private-content-on-luma)).
`Magento\Checkout\CustomerData\Cart::getSectionData()` builds the `cart` section. This plugin adds a value to it,
which the storefront can then read from the section. `Plugin/AddFreeShippingInfoToCart.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Plugin;

use Magento\Checkout\CustomerData\Cart;
use Vendor\Module\Model\FreeShippingInfo;

class AddFreeShippingInfoToCart
{
    public function __construct(
        private readonly FreeShippingInfo $freeShippingInfo
    ) {
    }

    /**
     * @param array<string, mixed> $result
     * @return array<string, mixed>
     */
    public function afterGetSectionData(Cart $subject, array $result): array
    {
        $result['vendor_free_shipping_remaining'] = $this->freeShippingInfo->getRemainingAmount();

        return $result;
    }
}
```

`FreeShippingInfo` stands for your own class. Customer data sections are only loaded on the storefront, so the
plugin is declared in `etc/frontend/di.xml`, as shown under "Area-specific plugins" below.

## Around methods

```text
around<Method>(<Type> $subject, callable $proceed, <arguments of the method>): <return value>
```

An around method replaces the call. `$proceed` runs the plugins with a higher `sortOrder` and then the original
method. Call it with all arguments and return its result. If you don't call it, neither the original method nor
the remaining plugins run.

`Magento\Catalog\Api\ProductRepositoryInterface::save(ProductInterface $product, $saveOptions = false)` saves a
product. This plugin takes a lock first, so an import and an Admin user can't save the same SKU at the same
time, and releases it even if the save throws an exception. `Plugin/LockProductSave.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Plugin;

use Magento\Catalog\Api\Data\ProductInterface;
use Magento\Catalog\Api\ProductRepositoryInterface;
use Magento\Framework\Exception\LocalizedException;
use Magento\Framework\Lock\LockManagerInterface;

class LockProductSave
{
    public function __construct(
        private readonly LockManagerInterface $lockManager
    ) {
    }

    /**
     * @param bool $saveOptions Untyped, like in ProductRepositoryInterface::save().
     * @throws LocalizedException
     */
    public function aroundSave(
        ProductRepositoryInterface $subject,
        callable $proceed,
        ProductInterface $product,
        $saveOptions = false
    ): ProductInterface {
        $lockName = 'vendor_module_product_save_' . $product->getSku();
        if (!$this->lockManager->lock($lockName, 30)) {
            throw new LocalizedException(__('Product %1 is being saved by another process.', $product->getSku()));
        }

        try {
            return $proceed($product, $saveOptions);
        } finally {
            $this->lockManager->unlock($lockName);
        }
    }
}
```

> **Warning**
> Forward every argument to `$proceed`, including the optional ones. A plugin that declares fewer parameters
> than the original method, or calls `$proceed()` without them, loses arguments: a missing required argument
> throws an `ArgumentCountError`, a missing optional one silently falls back to its default value.

If the plugin doesn't need the arguments, a variadic parameter forwards exactly what the caller passed:

```php
public function aroundSave(ProductRepositoryInterface $subject, callable $proceed, ...$args): ProductInterface
{
    // your code before the save
    $result = $proceed(...$args);
    // your code after the save

    return $result;
}
```

Use an around method only when you have to skip the original method or wrap it, as in a `try`/`finally` block.
For everything else, a before or after method is easier to read and debug.

## Execution order

Plugins of the same method run in ascending `sortOrder`: a lower value runs first. Plugins with the same
`sortOrder` have no guaranteed order. When two plugins of other modules need a fixed order, give one of them a new
`sortOrder` in your own `di.xml`, as described under [Disable a plugin](#content-disable-a-plugin).

Without around methods the order is simple: all before methods, the original method, then all after methods,
each in ascending `sortOrder`. Every after method receives the result of the previous one, so the plugin with
the highest `sortOrder` gets the last word.

An around method wraps everything that comes after it: the before, around and after methods of the plugins with
a higher `sortOrder` and the original method all run inside its `$proceed()` call. The after method of a plugin
runs once its own around method has returned. For three plugins on the same method:

| Plugin | sortOrder | Methods |
|--------|-----------|---------|
| A | 10 | before, after |
| B | 20 | around |
| C | 30 | before, after |

```text diagram=plugin-order
A before
  B enters
    $proceed() → C before → original method → C after
  B returns
A after
```

If B calls `$proceed()`, Mage-OS runs these steps in order.

1. A: before
2. B: around, the code before `$proceed()`
3. C: before
4. The original method
5. C: after
6. B: around, the code after `$proceed()`
7. A: after

If B returns its own result without calling `$proceed()`, steps 3 through 5 are skipped. A still receives that
result in its after method.

### Plugins inherited from a parent or interface

Mage-OS merges the declarations for the concrete class with those for its parents and interfaces. Give each
plugin a distinct name if you want all of them to run. The same name on the concrete class can change an
inherited declaration, including its `disabled` flag. A plugin on an interface affects every interceptable
implementation. Use the concrete class to limit a change to that implementation and its children.

On Mage-OS 4.1.0, three after plugins on one method ran in this order.

| Declared on | `sortOrder` | Result after the plugin |
|---|---:|---|
| Parent class | 10 | `method parent` |
| Concrete class | 20 | `method parent child` |
| Interface | 30 | `method parent child api` |

The method itself returned `method`. The interface plugin ran last because of its sort order. When debugging
the chain, run `bin/magento dev:di:info` for the concrete class and check its generated interceptor.

### Arguments passed by reference

Avoid intercepting a method that writes its result into an argument, such as `rewrite(string &$value): void`.
On Mage-OS 4.1.0 the generated interceptor kept the `&` in its signature but forwarded a copy of the arguments
to the parent. With a before plugin that returned `null`, the method assigned a new string and the caller still
saw the original one. Test the value in the caller as well as the method's return value.

For your own API, return the value and use an after plugin. For a third-party API, look for a calling method
that returns the result or passes an object that you can update through its public methods.

## Disable a plugin

Repeat the type and the plugin name with `disabled="true"`, in the same area file as the original declaration.
`Magento_Customer` declares `customer_dobvalidation_plugin` on `Magento\Customer\Api\CustomerRepositoryInterface`
in `etc/frontend/di.xml`, so your module's `etc/frontend/di.xml` switches it off like this:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Customer\Api\CustomerRepositoryInterface">
        <plugin name="customer_dobvalidation_plugin" disabled="true"/>
    </type>
</config>
```

Add the original module (here `Magento_Customer`) to `<sequence>` in your `etc/module.xml`, so your file is
merged after it. The same way, repeat a plugin name with only a new `sortOrder` to move another module's plugin.
Check what a plugin does before you switch it off; this one validates the date of birth when a customer is
saved on the storefront.

## Area-specific plugins

Where you declare a plugin decides where it runs:

| File | Plugin runs in |
|------|----------------|
| `etc/di.xml` | Every area |
| `etc/frontend/di.xml` | Storefront |
| `etc/adminhtml/di.xml` | Admin |
| `etc/webapi_rest/di.xml`, `etc/webapi_soap/di.xml`, `etc/graphql/di.xml`, `etc/crontab/di.xml` | REST, SOAP, GraphQL, cron |

An area file is loaded on top of `etc/di.xml` when that area runs. Declare a plugin only in the area that needs
it: it isn't called anywhere else, and an Admin-only change can't break the storefront. The after plugin from
above belongs in `etc/frontend/di.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Checkout\CustomerData\Cart">
        <plugin name="vendor_module_add_free_shipping_info"
                type="Vendor\Module\Plugin\AddFreeShippingInfoToCart" sortOrder="10"/>
    </type>
</config>
```

The [di.xml reference](/docs/{{version}}/di_xml) lists every element and attribute.

## What plugins can't intercept

The interceptor is a generated subclass that overrides the public methods of the original class. Plugins
therefore don't work for:

- `final` methods, and any method of a `final` class
- `static` methods
- `protected` and `private` methods
- `__construct()`, `__destruct()` and the magic methods `__sleep()`, `__wakeup()` and `__clone()`
- methods that don't exist in the class but are handled by `__call()`, such as the magic getters and setters of
  `Magento\Framework\DataObject`
- objects created with `new` instead of the object manager, and objects created early in the bootstrap,
  before the object manager is fully configured
- virtual types: the interceptor looks up plugins by the real class name, so a plugin declared on a virtual
  type never runs. Declare it on the class the virtual type is based on; it then runs for that class and for
  all of its virtual types.

## Plugin, observer or preference

- **Plugin:** the default way to change the arguments or the result of a public method. Several modules can
  plugin the same method.
- **Observer:** use it when core dispatches an event at the point you need and you only react to it. An observer
  doesn't depend on method signatures, but it can only change what the event passes. See
  [Events and observers](/docs/{{version}}/events).
- **Preference:** replaces a class or interface implementation for the whole application, and only one
  preference per type wins. Use it as a last resort, when you have to change protected logic that no plugin
  can reach, and expect to review it on every upgrade.

## Test a plugin

Call `beforeSubscribe()` directly in a unit test with a stub of `SubscriptionManagerInterface`, the email
`' Foo@Example.com '` and store ID `1`. Assert that the result is `['foo@example.com', 1]`. For an around plugin,
pass a callback that records its arguments and assert how often the plugin calls it.

Then exercise the subject through the object manager in the relevant area. Only that test catches a wrong
`di.xml` target, the wrong area or a stale interceptor. See
[Test plugins and observers](/docs/{{version}}/integration-testing#content-test-plugins-and-observers).

On a method called for every product in a list, one additional query per call becomes one query per product.
Load shared data once for the list. Use an around plugin only when you need control over the rest of the chain.
[Profile the request](/docs/{{version}}/performance-testing#content-profile-requests-with-the-built-in-profiler)
with the same number of products before and after the change.

## Related pages

- [di.xml](/docs/{{version}}/di_xml)
- [Events and observers](/docs/{{version}}/events)
- [Module development](/docs/{{version}}/module-development)
