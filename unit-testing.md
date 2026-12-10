---
description: Write and run PHPUnit 12 unit tests for Mage-OS 4 modules, with stubs, mocks, attributes, data providers and code coverage.
keywords: Mage-OS, unit testing, PHPUnit 12, test doubles, stubs, mocks, data provider, attributes, dev:tests:run, code coverage, willReturnMap, withConsecutive, ObjectManager::getInstance, module repository, CI
---

# Unit testing

[TOC]

A unit test checks one class in isolation. You replace the class's dependencies with test doubles, so the test needs no
database, no installed store and runs in milliseconds. Mage-OS 4.1 uses PHPUnit 12.5: the project's `composer.json`
requires `phpunit/phpunit` `^12.0` in `require-dev`, and the PHPUnit configuration for unit tests ships in
`dev/tests/unit/phpunit.xml.dist`.

## Where unit tests live

Put the tests in your module's `Test/Unit` directory and mirror the path of the class under test:

| Class | Test |
|-------|------|
| `app/code/Vendor/Module/Model/FreeShippingHint.php` | `app/code/Vendor/Module/Test/Unit/Model/FreeShippingHintTest.php` |
| `Vendor\Module\Model\FreeShippingHint` | `Vendor\Module\Test\Unit\Model\FreeShippingHintTest` |

The file name matches the class name, and the class name ends with `Test`. A module installed with Composer keeps the
same layout inside its package, for example `vendor/acme/module-free-shipping-hint/Test/Unit`.

## Run unit tests

Run PHPUnit from `dev/tests/unit` with the project's own binary. PHPUnit reads `phpunit.xml.dist` from the current
directory, and the Allure extension in that configuration finds its settings only from there. Started from the project
root with `-c dev/tests/unit/phpunit.xml.dist`, PHPUnit reports a runner warning about `allure/allure.config.php` and
exits with code 1, even when all tests pass. If you develop with Docker, run the commands inside the PHP container.

```bash
cd dev/tests/unit
../../../vendor/bin/phpunit ../../../app/code/Vendor/Module/Test/Unit
```

Always pass the path to your tests. Without a path, the configuration runs all of its test suites, and they include the
unit tests of every core module in `vendor/mage-os`.

Useful variations, also run from `dev/tests/unit`:

```bash
# One test method (the filter is a regular expression)
../../../vendor/bin/phpunit --filter testRemainingAmount ../../../app/code/Vendor/Module/Test/Unit

# Readable output, one line per test
../../../vendor/bin/phpunit --testdox ../../../app/code/Vendor/Module/Test/Unit

# One test file
../../../vendor/bin/phpunit ../../../app/code/Vendor/Module/Test/Unit/Model/FreeShippingHintTest.php

# Stop at the first failure, or at the first error, failure, warning or risky test
../../../vendor/bin/phpunit --stop-on-failure ../../../app/code/Vendor/Module/Test/Unit
../../../vendor/bin/phpunit --stop-on-defect ../../../app/code/Vendor/Module/Test/Unit

# A module installed with Composer
../../../vendor/bin/phpunit ../../../vendor/acme/module-free-shipping-hint/Test/Unit
```

In a Docker setup, PHPUnit reports the paths inside the container, for example
`/var/www/html/app/code/Vendor/Module/...` in Warden. Map that directory to the project root in your IDE, as for
[Xdebug with Warden](/docs/{{version}}/recommended-development-workflows#content-debug).

`bin/magento dev:tests:run unit` runs the core unit test suite and the unit tests of the test frameworks themselves. It
passes extra PHPUnit options through `-c`, written without spaces:

```bash
bin/magento dev:tests:run unit -c'--filter=FreeShippingHintTest'
```

> **Warning**
> Don't rely on its result for your own tests: in Mage-OS 4.0.0 and 4.1.0 it ends with `FAILED` even when they pass
> ([mageos-magento2#445](https://github.com/mage-os/mageos-magento2/issues/445)). The core suite triggers four PHPUnit
> warnings about the version requirements of a core test, and with a filter the two framework suites find no tests,
> which PHPUnit 12 also treats as a failure.

In PhpStorm, select `dev/tests/unit/phpunit.xml.dist` as the default configuration file of the PHPUnit test framework
settings, then run tests from the gutter icons.

## Write a unit test

The example tests a small class that tells customers how much more they need to spend to get free shipping. It reads the
settings of the core Free Shipping carrier and formats the amount with the store currency.

### The class under test

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\App\Config\ScopeConfigInterface;
use Magento\Framework\Pricing\PriceCurrencyInterface;
use Magento\Store\Model\ScopeInterface;

class FreeShippingHint
{
    private const XML_PATH_ACTIVE = 'carriers/freeshipping/active';
    private const XML_PATH_MINIMUM_AMOUNT = 'carriers/freeshipping/free_shipping_subtotal';

    public function __construct(
        private readonly ScopeConfigInterface $scopeConfig,
        private readonly PriceCurrencyInterface $priceCurrency
    ) {
    }

    /**
     * Amount still missing for free shipping, or null when free shipping is disabled.
     */
    public function getRemainingAmount(float $subtotal, ?string $storeCode = null): ?float
    {
        if (!$this->scopeConfig->isSetFlag(self::XML_PATH_ACTIVE, ScopeInterface::SCOPE_STORE, $storeCode)) {
            return null;
        }

        $minimumAmount = (float) $this->scopeConfig->getValue(
            self::XML_PATH_MINIMUM_AMOUNT,
            ScopeInterface::SCOPE_STORE,
            $storeCode
        );

        return max(0.0, round($minimumAmount - $subtotal, 2));
    }

    public function getMessage(float $subtotal, ?string $storeCode = null): ?string
    {
        $remainingAmount = $this->getRemainingAmount($subtotal, $storeCode);
        if ($remainingAmount === null || $remainingAmount === 0.0) {
            return null;
        }

        return (string) __(
            'Add %1 more to get free shipping.',
            $this->priceCurrency->format(
                $remainingAmount,
                false,
                PriceCurrencyInterface::DEFAULT_PRECISION,
                $storeCode
            )
        );
    }
}
```

### The test

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Test\Unit\Model;

use Magento\Framework\App\Config\ScopeConfigInterface;
use Magento\Framework\Pricing\PriceCurrencyInterface;
use PHPUnit\Framework\Attributes\CoversClass;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\MockObject\Stub;
use PHPUnit\Framework\TestCase;
use Vendor\Module\Model\FreeShippingHint;

#[CoversClass(FreeShippingHint::class)]
class FreeShippingHintTest extends TestCase
{
    private ScopeConfigInterface&Stub $scopeConfig;

    protected function setUp(): void
    {
        $this->scopeConfig = $this->createStub(ScopeConfigInterface::class);
    }

    #[DataProvider('subtotalProvider')]
    public function testRemainingAmount(float $subtotal, float $expected): void
    {
        $this->enableFreeShippingFrom('50');
        $hint = new FreeShippingHint($this->scopeConfig, $this->createStub(PriceCurrencyInterface::class));

        self::assertSame($expected, $hint->getRemainingAmount($subtotal));
    }

    public static function subtotalProvider(): array
    {
        return [
            'below the minimum' => [20.0, 30.0],
            'just below the minimum' => [49.5, 0.5],
            'exactly the minimum' => [50.0, 0.0],
            'above the minimum' => [80.0, 0.0],
        ];
    }

    public function testNoHintWhenFreeShippingIsDisabled(): void
    {
        $this->scopeConfig->method('isSetFlag')->willReturn(false);
        $hint = new FreeShippingHint($this->scopeConfig, $this->createStub(PriceCurrencyInterface::class));

        self::assertNull($hint->getRemainingAmount(20.0));
        self::assertNull($hint->getMessage(20.0));
    }

    public function testMessageContainsTheFormattedRemainingAmount(): void
    {
        $this->enableFreeShippingFrom('50');
        $priceCurrency = $this->createMock(PriceCurrencyInterface::class);
        $priceCurrency->expects(self::once())
            ->method('format')
            ->with(30.0, false, PriceCurrencyInterface::DEFAULT_PRECISION, null)
            ->willReturn('$30.00');
        $hint = new FreeShippingHint($this->scopeConfig, $priceCurrency);

        self::assertSame('Add $30.00 more to get free shipping.', $hint->getMessage(20.0));
    }

    private function enableFreeShippingFrom(string $minimumAmount): void
    {
        $this->scopeConfig->method('isSetFlag')->willReturn(true);
        $this->scopeConfig->method('getValue')->willReturn($minimumAmount);
    }
}
```

What the test does right:

- It tests `FreeShippingHint`, not the test doubles. Every assertion checks a value that the class computes: the
  remaining amount, the `null` result, and the message the class builds around the formatted price.
- It creates the class with `new` and passes the doubles to the constructor. Unit tests never use the object manager.
- `createStub()` creates doubles that only feed values in, such as the configuration. `createMock()` with `expects()`
  is for interactions you want to verify, such as "the class formats exactly 30.0". PHPUnit 12.5 reports a notice for
  a mock object without expectations and deprecates `with()` on stubs, so pick the right one.
- The data provider is `public static` and names its data sets, so a failure reads "below the minimum" instead of
  "data set #0". `--testdox` prints them as `Remaining amount with below the minimum`.
- `__()` works in unit tests: the unit test bootstrap renders phrases with their placeholders replaced and without
  translation.

## PHPUnit 12 changes that break older tests

PHPUnit 12 no longer reads docblock annotations, and it doesn't warn about them either. A method marked
`@dataProvider` runs without arguments and fails with `ArgumentCountError: Too few arguments`, a method marked `@test`
whose name doesn't start with `test` doesn't run at all, `@depends` passes no value, and
`--group` doesn't find tests marked `@group`. Replace the annotations with the attributes from the
`PHPUnit\Framework\Attributes` namespace:

| PHPUnit 9 and older | PHPUnit 12 |
|---------------------|------------|
| `@test` | `#[Test]`, or start the method name with `test` |
| `@dataProvider additionProvider` | `#[DataProvider('additionProvider')]`; the provider must be `public static` |
| `@depends testCreate` | `#[Depends('testCreate')]` |
| `@group slow` | `#[Group('slow')]` |
| `@covers \Vendor\Module\Model\FreeShippingHint` | `#[CoversClass(FreeShippingHint::class)]` |

Also check older tests for these patterns:

- `setUp()` and `tearDown()` must declare the `void` return type.
- `withConsecutive()` was removed in PHPUnit 10. Use `willReturnMap()` or a `willReturnCallback()` that checks the
  arguments, as shown in [Replace withConsecutive()](#content-replace-withconsecutive).
- Data providers that use `$this` must become static. PHPUnit 12 reports a non-static provider as an error
  (`Data Provider method ...() is not static`) and doesn't run the test. Build the test doubles inside the test method
  instead of in the provider.
- `MockBuilder::addMethods()`, `getMockForAbstractClass()` and `getMockForTrait()` are gone. For magic methods such as
  the getters and setters of a `DataObject`, and for abstract classes, use `createPartialMockWithReflection()` from
  `Magento\Framework\TestFramework\Unit\Helper\MockCreationTrait`, which Mage-OS ships for this: it mocks the listed
  methods, whether the class declares them or not, plus the abstract ones.
- `$this->returnValue()`, `returnCallback()`, `returnSelf()` and `onConsecutiveCalls()` are gone, and so is `at()`. Use
  `willReturn()`, `willReturnCallback()`, `willReturnSelf()` and `willReturnOnConsecutiveCalls()` on the method stub.
- `expectException()` still works: call it before the code that throws.

Many existing module tests create the class under test with
`Magento\Framework\TestFramework\Unit\Helper\ObjectManager`. The helper is deprecated: create the class with `new`
and pass the doubles, as in the example above.

### Replace withConsecutive()

A test written for PHPUnit 9 often checks two calls of the same method like this:

```php
$scopeConfig->expects($this->exactly(2))
    ->method('getValue')
    ->withConsecutive(
        ['carriers/freeshipping/free_shipping_subtotal', ScopeInterface::SCOPE_STORE, 'default'],
        ['carriers/freeshipping/free_shipping_subtotal', ScopeInterface::SCOPE_STORE, 'b2b']
    )
    ->willReturnOnConsecutiveCalls('50', '200');
```

Under PHPUnit 12, it stops with
`Error: Call to undefined method PHPUnit\Framework\MockObject\InvocationStubberImplementation::withConsecutive()`.
When the order of the calls doesn't matter, which is the usual case, a stub with `willReturnMap()` replaces it. Each
row lists the arguments of one call and, as its last element, the value to return:

```php
public function testEachStoreUsesItsOwnMinimum(): void
{
    $this->scopeConfig->method('isSetFlag')->willReturn(true);
    $this->scopeConfig->method('getValue')->willReturnMap([
        ['carriers/freeshipping/free_shipping_subtotal', ScopeInterface::SCOPE_STORE, 'default', '50'],
        ['carriers/freeshipping/free_shipping_subtotal', ScopeInterface::SCOPE_STORE, 'b2b', '200'],
    ]);
    $hint = new FreeShippingHint($this->scopeConfig, $this->createStub(PriceCurrencyInterface::class));

    self::assertSame(30.0, $hint->getRemainingAmount(20.0, 'default'));
    self::assertSame(180.0, $hint->getRemainingAmount(20.0, 'b2b'));
}
```

A call whose arguments match no row returns `null`, here for a store code that isn't in the map. When the test must
also check the number and the order of the calls, use a mock with `willReturnCallback()`, which receives the arguments
of every call:

```php
public function testReadsTheStoresInOrder(): void
{
    $expectedStoreCodes = ['default', 'b2b'];
    $scopeConfig = $this->createMock(ScopeConfigInterface::class);
    $scopeConfig->method('isSetFlag')->willReturn(true);
    $scopeConfig->expects(self::exactly(2))
        ->method('getValue')
        ->willReturnCallback(
            function (string $path, string $scopeType, ?string $storeCode) use (&$expectedStoreCodes): string {
                self::assertSame('carriers/freeshipping/free_shipping_subtotal', $path);
                self::assertSame(array_shift($expectedStoreCodes), $storeCode);

                return $storeCode === 'b2b' ? '200' : '50';
            }
        );
    $hint = new FreeShippingHint($scopeConfig, $this->createStub(PriceCurrencyInterface::class));

    self::assertSame(30.0, $hint->getRemainingAmount(20.0, 'default'));
    self::assertSame(180.0, $hint->getRemainingAmount(20.0, 'b2b'));
}
```

Both methods belong in the test class above, which needs `use Magento\Store\Model\ScopeInterface;` for them.

## Factories and other generated classes

Factories such as `Magento\Catalog\Api\Data\ProductInterfaceFactory`, proxies and extension attribute interfaces are
generated code. The unit test bootstrap generates them on demand into `dev/tests/unit/tmp/generated/code`, so a test can
call `$this->createStub(ProductInterfaceFactory::class)` without running `bin/magento setup:di:compile` first. Stub its
`create()` method to hand the class under test the object you want:

```php
$product = $this->createStub(ProductInterface::class);
$product->method('getPrice')->willReturn(20.0);
$productFactory = $this->createStub(ProductInterfaceFactory::class);
$productFactory->method('create')->willReturn($product);
```

## Classes that use the object manager themselves

Many core classes take an optional constructor argument and fall back to the object manager when it's `null`:
`$this->serializer = $serializer ?? ObjectManager::getInstance()->get(Json::class);`. Pass a double for that argument,
and the fallback never runs.

A class that calls `Magento\Framework\App\ObjectManager::getInstance()` without such an argument fails in a unit
test with `RuntimeException: ObjectManager isn't initialized`, because the unit test bootstrap creates no object
manager. The fix is to inject the dependency. Until you can change the class, give it an object manager stub and remove
it again after the test, so that it doesn't leak into other tests. `Model/LegacyFreeShippingHint.php` gets its
`PriceCurrencyInterface` from the object manager inside a method:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\App\ObjectManager;
use Magento\Framework\Pricing\PriceCurrencyInterface;

class LegacyFreeShippingHint
{
    public function __construct(
        private readonly FreeShippingHint $freeShippingHint
    ) {
    }

    public function getFormattedRemainingAmount(float $subtotal): ?string
    {
        $remainingAmount = $this->freeShippingHint->getRemainingAmount($subtotal);
        if ($remainingAmount === null) {
            return null;
        }

        return ObjectManager::getInstance()->get(PriceCurrencyInterface::class)->format($remainingAmount, false);
    }
}
```

The test sets a stub as the object manager and removes it in `tearDown()`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Test\Unit\Model;

use Magento\Framework\App\ObjectManager;
use Magento\Framework\ObjectManagerInterface;
use Magento\Framework\Pricing\PriceCurrencyInterface;
use PHPUnit\Framework\TestCase;
use Vendor\Module\Model\FreeShippingHint;
use Vendor\Module\Model\LegacyFreeShippingHint;

class LegacyFreeShippingHintTest extends TestCase
{
    protected function setUp(): void
    {
        $priceCurrency = $this->createStub(PriceCurrencyInterface::class);
        $priceCurrency->method('format')->willReturn('$30.00');

        $objectManager = $this->createStub(ObjectManagerInterface::class);
        $objectManager->method('get')->willReturnMap([
            [PriceCurrencyInterface::class, $priceCurrency],
        ]);
        ObjectManager::setInstance($objectManager);
    }

    protected function tearDown(): void
    {
        (new \ReflectionProperty(ObjectManager::class, '_instance'))->setValue(null, null);
    }

    public function testFormatsTheRemainingAmount(): void
    {
        $freeShippingHint = $this->createStub(FreeShippingHint::class);
        $freeShippingHint->method('getRemainingAmount')->willReturn(30.0);

        $hint = new LegacyFreeShippingHint($freeShippingHint);

        self::assertSame('$30.00', $hint->getFormattedRemainingAmount(20.0));
    }
}
```

`ObjectManager` has no method to unset the instance, hence the reflection in `tearDown()`. Without it, the stub stays
the object manager for every later test in the same run.

## What not to unit test

Unit tests pay off for code that decides something: calculations, conditions, mapping and validation. Leave out:

- Generated code: factories, proxies, interceptors and extension attribute classes. Mage-OS generates them, and a test
  of a generated class tests the generator.
- Plain getters and setters of data objects, and constructors that only store their arguments.
- Framework behavior, such as whether `di.xml` applies a plugin, a layout file adds a block or a `db_schema.xml` column
  exists. A unit test can only fake these; cover them with
  [integration tests](/docs/{{version}}/integration-testing).
- Code that only passes calls on to other classes. Its test repeats the implementation; test the class that makes the
  decision instead.

## Code coverage

Code coverage needs Xdebug in coverage mode or the PCOV extension. With Xdebug 3, from `dev/tests/unit`:

```bash
XDEBUG_MODE=coverage ../../../vendor/bin/phpunit --coverage-html ../../../var/coverage \
    ../../../app/code/Vendor/Module/Test/Unit
```

Open `var/coverage/index.html` in a browser. The `<source>` element of `dev/tests/unit/phpunit.xml.dist` covers
`app/code`, `lib/internal/Magento` and `setup/src`. For a module installed with Composer, add its directory with
`--coverage-filter ../../../vendor/acme/module-free-shipping-hint`.

In CI, run the same command from `dev/tests/unit` after `composer install`. Unit tests need no database, search engine
or web server.

## Run the tests of a module repository

A module that lives in its own repository can run its unit tests without a Mage-OS project. Require the Mage-OS packages
that the module's classes use, from the Mage-OS Composer repository, and PHPUnit for development. `composer.json` of the
repository:

```json
{
    "name": "vendor/module-free-shipping-hint",
    "type": "magento2-module",
    "require": {
        "php": "~8.3.0||~8.4.0||~8.5.0",
        "mage-os/framework": "^4.0",
        "mage-os/module-store": "^4.0"
    },
    "require-dev": {
        "phpunit/phpunit": "^12.0"
    },
    "repositories": [
        {"type": "composer", "url": "https://repo.mage-os.org/"}
    ],
    "autoload": {
        "files": ["registration.php"],
        "psr-4": {"Vendor\\Module\\": ""}
    },
    "config": {
        "allow-plugins": {
            "mage-os/composer-dependency-version-audit-plugin": false,
            "magento/magento-composer-installer": false
        }
    }
}
```

`FreeShippingHint` uses `Magento\Store\Model\ScopeInterface`, hence `mage-os/module-store`. Module packages depend on
many others: this file installed 374 packages (285 MB). The two Composer plugins aren't needed to run tests, and without
an `allow-plugins` entry for them, `composer install` stops.

Factories, proxies and extension attribute classes don't exist without the Mage-OS unit test bootstrap: a stub of
`StoreInterfaceFactory` fails with `Class or interface "Magento\Store\Api\Data\StoreInterfaceFactory" does not exist`.
The generators ship in `mage-os/framework`. `Test/Unit/bootstrap.php` registers them the way
`dev/tests/unit/framework/autoload.php` does:

```php
<?php

declare(strict_types=1);

use Magento\Framework\Code\Generator\Io;
use Magento\Framework\Filesystem\Driver\File;
use Magento\Framework\TestFramework\Unit\Autoloader\ExtensionAttributesGenerator;
use Magento\Framework\TestFramework\Unit\Autoloader\ExtensionAttributesInterfaceGenerator;
use Magento\Framework\TestFramework\Unit\Autoloader\FactoryGenerator;
use Magento\Framework\TestFramework\Unit\Autoloader\GeneratedClassesAutoloader;
use Magento\Framework\TestFramework\Unit\Autoloader\ProxyGenerator;

require dirname(__DIR__, 2) . '/vendor/autoload.php';

// Generates factories, proxies and extension attribute classes on demand, as the Mage-OS unit test bootstrap does
$generatedClassesAutoloader = new GeneratedClassesAutoloader(
    [
        new ExtensionAttributesGenerator(),
        new ExtensionAttributesInterfaceGenerator(),
        new FactoryGenerator(),
        new ProxyGenerator(),
    ],
    new Io(new File(), dirname(__DIR__, 2) . '/generated/code')
);
spl_autoload_register([$generatedClassesAutoloader, 'load']);
```

`phpunit.xml.dist` in the repository root:

```xml no-validate
<?xml version="1.0" encoding="UTF-8"?>
<phpunit xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:noNamespaceSchemaLocation="vendor/phpunit/phpunit/phpunit.xsd"
         bootstrap="Test/Unit/bootstrap.php"
         colors="true">
    <testsuites>
        <testsuite name="Unit">
            <directory>Test/Unit</directory>
        </testsuite>
    </testsuites>
    <source>
        <include>
            <directory suffix=".php">.</directory>
        </include>
        <exclude>
            <directory>Test</directory>
            <directory>vendor</directory>
        </exclude>
    </source>
</phpunit>
```

Add `vendor/`, `composer.lock` and `generated/` to `.gitignore`. A CI job then needs PHP 8.3 or newer and two commands:

```bash
composer install --no-interaction --no-progress
vendor/bin/phpunit
```

```text
PHPUnit 12.5.48 by Sebastian Bergmann and contributors.

Runtime:       PHP 8.4.27
Configuration: /builds/module-free-shipping-hint/phpunit.xml.dist

......                                                              6 / 6 (100%)

Time: 00:00.002, Memory: 18.00 MB

OK (6 tests, 12 assertions)
```

This covers unit tests only. Integration tests need a Mage-OS project; see
[Run the tests in CI](/docs/{{version}}/integration-testing#content-run-the-tests-in-ci).

Unit tests can't prove that your `di.xml`, plugins or database queries work together. Cover those with
[integration tests](/docs/{{version}}/integration-testing).

## Related pages

- [Integration testing](/docs/{{version}}/integration-testing)
- [Static testing](/docs/{{version}}/static-testing)
- [Coding standards](/docs/{{version}}/coding-standards)
