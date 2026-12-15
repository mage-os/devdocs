---
description: Constructor injection, preferences, virtual types, factories, proxies and lazy objects in Mage-OS 4.2.0, and what to run after a di.xml change.
keywords: Mage-OS dependency injection, di.xml, preference, virtualType, factory, proxy, shared, dev:di:info, setup:di:compile, lazy objects, NonLazy, interceptors, generated code
---

# Dependency injection in practice

[TOC]

In Mage-OS you don't create the objects your class needs. You list them in the constructor, and the object manager
passes them in. `etc/di.xml` tells the object manager which class to use for an interface, which values to pass, and
which plugins to attach. This page shows what each piece does in a module, how to see what the object manager decided,
and what to run after a change. [di.xml](/docs/{{version}}/di_xml) is the reference for the file format.

The examples belong to a module `Vendor_Module`. Every output on this page was produced on Mage-OS 4.0.0 with PHP 8.4.
Mage-OS 4.1.0 and 4.2.0 don't change the code this page covers. Most of it comes from a console command that the module
registers (see [Check what was injected](#content-check-what-was-injected)).

## Constructor injection

A class declares its dependencies as constructor parameters:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Vendor\Module\Api\GreeterInterface;

class Report
{
    /**
     * @param string[] $sections
     */
    public function __construct(
        private readonly GreeterInterface $greeter,
        private readonly string $title = 'Report',
        private readonly array $sections = []
    ) {
    }

    public function render(): string
    {
        return $this->title . ': ' . $this->greeter->greet('docs') . ' (' . implode(', ', $this->sections) . ')';
    }
}
```

For each parameter, the object manager decides in this order:

1. If `di.xml` configures an argument with the parameter's name for this class, it uses that value.
2. If the parameter has a class or interface type, it takes the object for that type: the class itself, or the
   implementation that a [preference](#content-preferences) names. It creates this object once and passes the same
   instance to everyone who asks for it (see [Shared and non-shared objects](#content-shared-and-non-shared-objects)).
3. Otherwise it uses the default value of the parameter.

Two cases fail or surprise you:

- **A scalar without a default and without an argument fails.** In developer mode, the error comes when the class is
  created:

  ```text
  BadMethodCallException: Missing required argument $mode of Vendor\Module\Model\NeedsScalar.
  ```

- **An optional object parameter stays `null`.** The object manager doesn't inject a `?Counter $counter = null`, because
  it takes the default for optional parameters. Remove the default, or configure the argument in `di.xml`. Core classes
  use this pattern for backward compatibility and fall back to `ObjectManager::getInstance()`. Don't copy it.

Don't call the object manager yourself (`ObjectManager::getInstance()->get(...)`) in your own classes. The dependency
disappears from the constructor, tests can't replace it, and the class doesn't show what it needs.

### Interface or class

Ask for the interface when other code may reasonably want to replace the implementation: API interfaces such as
`Magento\Catalog\Api\ProductRepositoryInterface`, and your own `Api/` interfaces. The consumer then depends on the
contract, and a [preference](#content-preferences) picks the implementation. See
[Service contracts](/docs/{{version}}/service-contracts).

Ask for the class when it is an implementation detail that you own and no interface exists. Don't type-hint a Magento
core implementation class when an interface exists for it: a preference or another module's implementation then no
longer reaches your code.

## Preferences

A preference maps an interface (or a class) to the class that the object manager creates for it:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <preference for="Vendor\Module\Api\GreeterInterface" type="Vendor\Module\Model\Greeter"/>
</config>
```

Every class that asks for `GreeterInterface` now receives a `Greeter`. Change `type` to `LoudGreeter` and all of them
receive that class instead. Only one preference per interface applies: the one from the module that loads last. For
core classes prefer a [plugin](/docs/{{version}}/plugins) or an argument change, because a preference replaces the whole
class and conflicts with every other module that does the same. See [di.xml](/docs/{{version}}/di_xml).

## Argument replacement

An `<argument>` inside a `<type>` sets a constructor parameter of that class. The `name` is the parameter name, and
`xsi:type` is the kind of value:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Vendor\Module\Model\Report">
        <arguments>
            <argument name="title" xsi:type="string">Daily report</argument>
            <argument name="sections" xsi:type="array">
                <item name="summary" xsi:type="string">summary</item>
                <item name="details" xsi:type="string">details</item>
            </argument>
        </arguments>
    </type>
</config>
```

The same syntax replaces an argument of a core class, for example a different logger or another list of items in an
array argument. Look up the exact parameter names with [`dev:di:info`](#content-inspect-the-configuration) first.

## Virtual types

A virtual type is a name for a configured variant of an existing class. It needs no PHP file:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <virtualType name="Vendor\Module\Model\LoudReport" type="Vendor\Module\Model\Report">
        <arguments>
            <argument name="greeter" xsi:type="object">Vendor\Module\Model\LoudGreeter</argument>
            <argument name="title" xsi:type="string">Loud report</argument>
        </arguments>
    </virtualType>
</config>
```

`LoudReport` is a `Report` with other arguments, and it inherits the arguments that `Report` has in `di.xml`: it kept
the `sections` of the previous section. You can't type-hint a virtual type in PHP, because it is not a class. You hand
it to a consumer through an argument of type `object`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Vendor\Module\Console\Command\DemoCommand">
        <arguments>
            <argument name="loudReport" xsi:type="object">Vendor\Module\Model\LoudReport</argument>
        </arguments>
    </type>
</config>
```

The constructor of `DemoCommand` has the parameter `Report $loudReport`, and the virtual type satisfies that type. The
[Logging](/docs/{{version}}/logging) page uses virtual types for a custom logger.

## Shared and non-shared objects

By default the object manager creates one instance of a class per request (or per command run) and hands the same object
to all classes that ask for it. That is why you don't keep state in a shared object that depends on the caller. Two
`Counter` parameters in one constructor are the same object:

```text
same Counter: true
```

If you need a new instance for every consumer, set `shared="false"`, either on the class or on one argument:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Vendor\Module\Model\Item" shared="false"/>
    <type name="Vendor\Module\Console\Command\DemoCommand">
        <arguments>
            <argument name="counterC" xsi:type="object" shared="false">Vendor\Module\Model\Counter</argument>
        </arguments>
    </type>
</config>
```

With this, `DemoCommand` got two different `Item` objects for its `$itemA` and `$itemB`, and a `Counter` in `$counterC`
that was not the shared one:

```text
counterC is counterA: false
same Item:    false
```

`dev:di:info` doesn't show the `shared` setting. To create objects on demand, use a factory.

## Factories

A factory creates a new object each time you call it, and lets you pass constructor arguments at run time. You don't
write it: for every class name that ends in `Factory` whose base class exists, Mage-OS generates the factory. Inject
`ItemFactory` to get `Item` objects:

`$this->itemFactory->create(['name' => 'one'])` returns a new `Item` with the name `one`. The keys of the array are the
constructor parameter names, and everything you leave out comes from the object manager. The generated class is a thin
wrapper, in `generated/code/Vendor/Module/Model/ItemFactory.php`:

```text
public function create(array $data = [])
{
    return $this->_objectManager->create($this->_instanceName, $data);
}
```

Two calls with the same data return two objects:

```text
factory:      one, two, same: false
```

The factory of an interface works too. `GreeterInterfaceFactory` returned an object of the class that the preference
names. Use a factory for entities and other objects that you create many times, such as `ProductFactory`, and use
shared injection for services. See [Database access and ORM](/docs/{{version}}/database-access-and-orm).

## Proxies

A proxy is a generated class, `<Class>\Proxy`, that extends the class it stands for and creates the real object when you
first call one of its methods. You inject it through an argument of type `object`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Vendor\Module\Console\Command\DemoCommand">
        <arguments>
            <argument name="heavy" xsi:type="object">Vendor\Module\Model\HeavyService\Proxy</argument>
        </arguments>
    </type>
</config>
```

The constructor of `HeavyService` records a line in a trace. With the proxy, the constructor doesn't run until the first
method call:

```text
heavy class:  Vendor\Module\Model\HeavyService\Proxy
trace:        []
trace:        [HeavyService constructed] after work()
```

Without the proxy argument, the same command printed `heavy class:  Vendor\Module\Model\HeavyService` and
`trace:        [HeavyService constructed]` before any call. Use a proxy in two situations:

- **The dependency is expensive and often not needed.** `bin/magento` creates all registered commands on every run, so
  inject repositories and other services that open connections into commands as proxies. See
  [CLI commands](/docs/{{version}}/cli-commands).
- **Two classes depend on each other.** Without a proxy, the object manager stops with
  `Circular dependency: Vendor\Module\Model\First depends on Vendor\Module\Model\Second and vice versa.` A proxy on one
  of the two arguments breaks the cycle, because the real object only appears when a method is called.

A proxy only helps as long as the consumer doesn't call the dependency in its own constructor. The generated file is
`generated/code/Vendor/Module/Model/HeavyService/Proxy.php`.

## Inspect the configuration

`bin/magento dev:di:info <class> [<area>]` prints what the object manager knows about a class: the preference, the
constructor parameters with their configured values, the virtual types that are based on it and its plugins. Pass an
interface, a class or a virtual type, and an area such as `frontend` or `adminhtml` (the default is `global`). The table
headers contain ANSI color codes even with `--no-ansi`; strip them with `sed 's/\x1b\[[0-9;]*m//g'` if you save the
output.

```bash
bin/magento dev:di:info --no-ansi 'Vendor\Module\Api\GreeterInterface'
```

```text
DI configuration for the class Vendor\Module\Api\GreeterInterface in the GLOBAL area

Preference: Vendor\Module\Model\Greeter

Constructor Parameters:
+----------+----------------+------------------+
| Name     | Requested Type | Configured Value |
+----------+----------------+------------------+
| greeting |                | Hello            |
+----------+----------------+------------------+
```

For an interface, the parameters are those of the implementation. For the class with arguments, plugins and a virtual
type:

```bash
bin/magento dev:di:info --no-ansi 'Vendor\Module\Model\Report'
```

```text
DI configuration for the class Vendor\Module\Model\Report in the GLOBAL area

Preference: Vendor\Module\Model\Report

Constructor Parameters:
+----------+------------------------------------+----------------------------------+
| Name     | Requested Type                     | Configured Value                 |
+----------+------------------------------------+----------------------------------+
| greeter  | Vendor\Module\Api\GreeterInterface |                                  |
| title    |                                    | string Daily report              |
| sections |                                    | {                                |
|          |                                    |     "summary": "string summary", |
|          |                                    |     "details": "string details"  |
|          |                                    | }                                |
+----------+------------------------------------+----------------------------------+

Virtual Types:
   Vendor\Module\Model\LoudReport

Plugins:
+-----------------------------------------+--------+-------+
| Plugin                                  | Method | Type  |
+-----------------------------------------+--------+-------+
| Vendor\Module\Plugin\ReportPlugin       | render | after |
| Vendor\Module\Plugin\ReportSecondPlugin | render | after |
+-----------------------------------------+--------+-------+
```

For a virtual type, the output starts with `It is Virtual Type for the Class Vendor\Module\Model\Report`. A parameter
without a configured value and with a requested type is resolved from that type.

`dev:di:info` shows the configuration, not what the running code does. It listed a plugin that the application didn't
call, because the generated interceptor was out of date (see
[What to run after a change](#content-what-to-run-after-a-change)). If a plugin or an argument doesn't take effect,
check the generated code and the caches before you check the XML.

## Check what was injected

The module registers a command that prints what the object manager built. It uses all the pieces above. Copy it into
`Console/Command/DemoCommand.php` if you want to try the examples:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Console\Command;

use Symfony\Component\Console\Command\Command;
use Symfony\Component\Console\Input\InputInterface;
use Symfony\Component\Console\Output\OutputInterface;
use Vendor\Module\Model\Counter;
use Vendor\Module\Model\EagerThing;
use Vendor\Module\Model\HeavyService;
use Vendor\Module\Model\Item;
use Vendor\Module\Model\ItemFactory;
use Vendor\Module\Model\LazyThing;
use Vendor\Module\Model\NonLazyThing;
use Vendor\Module\Model\Report;
use Vendor\Module\Model\Trace;

class DemoCommand extends Command
{
    public function __construct(
        private readonly Report $report,
        private readonly Report $loudReport,
        private readonly Counter $counterA,
        private readonly Counter $counterB,
        private readonly Counter $counterC,
        private readonly Item $itemA,
        private readonly Item $itemB,
        private readonly ItemFactory $itemFactory,
        private readonly HeavyService $heavy,
        private readonly LazyThing $lazy,
        private readonly NonLazyThing $nonLazy,
        private readonly EagerThing $eager,
        ?string $name = null
    ) {
        parent::__construct($name);
    }

    protected function configure(): void
    {
        $this->setName('vendor:di-demo')->setDescription('Show what the object manager injected');
    }

    protected function execute(InputInterface $input, OutputInterface $output): int
    {
        $state = static fn (object $o): string =>
            (new \ReflectionClass($o))->isUninitializedLazyObject($o) ? 'uninitialized' : 'initialized';

        $output->writeln('report:       ' . $this->report->render());
        $output->writeln('loudReport:   ' . $this->loudReport->render());
        $output->writeln('same Counter: ' . var_export($this->counterA === $this->counterB, true));
        $output->writeln('counterC is counterA: ' . var_export($this->counterC === $this->counterA, true));
        $output->writeln('same Item:    ' . var_export($this->itemA === $this->itemB, true));
        $one = $this->itemFactory->create(['name' => 'one']);
        $two = $this->itemFactory->create(['name' => 'two']);
        $output->writeln('factory:      ' . $one->getName() . ', ' . $two->getName()
            . ', same: ' . var_export($one === $two, true));
        $output->writeln('heavy class:  ' . get_class($this->heavy));
        $output->writeln('trace:        [' . implode(', ', Trace::$log) . ']');
        $this->heavy->work();
        $output->writeln('trace:        [' . implode(', ', Trace::$log) . '] after work()');
        $output->writeln('LazyThing:    ' . $state($this->lazy));
        $this->lazy->value();
        $output->writeln('LazyThing:    ' . $state($this->lazy) . ' after value()');
        $output->writeln('NonLazyThing: ' . $state($this->nonLazy));
        $output->writeln('EagerThing:   ' . $state($this->eager));

        return Command::SUCCESS;
    }
}
```

`Trace` is a class with one public static array, `$log`. `Counter` has a public `int $count`, `Item` takes a
`$name`, `HeavyService` adds a line to `Trace::$log` in its constructor, and `LazyThing` and
`EagerThing` are described in [Lazy objects](#content-lazy-objects). The command is registered in `etc/di.xml` with an
item in the `commands` argument of `Magento\Framework\Console\CommandListInterface`, as described in
[CLI commands](/docs/{{version}}/cli-commands). In developer mode, without a compile step, the output is:

```text
report:       Daily report: Hello, docs (summary, details)
loudReport:   Loud report: HELLO, DOCS! (summary, details)
same Counter: true
counterC is counterA: false
same Item:    false
factory:      one, two, same: false
heavy class:  Vendor\Module\Model\HeavyService\Proxy
trace:        []
trace:        [HeavyService constructed] after work()
LazyThing:    initialized
LazyThing:    initialized after value()
NonLazyThing: initialized
EagerThing:   initialized
```

## What setup:di:compile changes

```bash
bin/magento setup:di:compile
```

The command runs nine steps: proxies, repositories, service data attributes, application code, interceptors, area
configuration aggregation, interception cache, app action list and plugin list. On the test store it took about ten
seconds. It writes two things:

- **`generated/code/`**: every factory, proxy, interceptor, repository and extension attributes class that the code
  needs. Without a compile step they are generated when they are first used.
- **`generated/metadata/`**: the merged DI configuration of every area (`global.php`, `frontend.php`, `adminhtml.php`,
  `webapi_rest.php` and more, `global.php` is about 10 MB), the plugin lists and `interception.php`.

Once `generated/metadata/global.php` exists, the object manager reads its configuration from there and no longer
reads the `di.xml` files. This also applies in developer mode. On the test store, after a compile, a changed title in
`di.xml` and `bin/magento cache:flush` still printed `Daily report`, and only another `setup:di:compile` printed the new
title. To go back to reading the XML files, remove the compiled files:

```bash
rm -rf generated/code/* generated/metadata/*
bin/magento cache:flush
```

[Errors of setup:di:compile](/docs/{{version}}/di_xml#content-errors-of-setupdicompile) lists the errors the compile
reports and two mistakes it doesn't catch.

In production mode the compile step belongs to the build. Don't delete the generated files on a live store; see
[Adobe’s single-machine deployment guide](https://experienceleague.adobe.com/en/docs/commerce-operations/configuration-guide/deployment/single-machine).

### Lazy objects

On PHP 8.4 and later, a compiled store creates most objects as lazy ghosts: the object manager returns the object at
once, but runs its constructor only when you first use the object. `setup:di:compile` decides which classes may be lazy
and writes them to the `lazyTypes` section of `generated/metadata/global.php`. On the test store, that list had 14,845
types. A class is on the list when its constructor does nothing but assign its parameters to properties (the scan is
conservative: it rejects anything it doesn't recognize). The constructors of `Magento\` and `MageOS\` classes are
trusted without a scan.

Run the command from the previous section after `setup:di:compile`:

```text
LazyThing:    uninitialized
LazyThing:    initialized after value()
NonLazyThing: initialized
EagerThing:   initialized
```

`LazyThing` only assigns its parameter, so it stays uninitialized until a method runs. `EagerThing` increments a counter
in its constructor, so it isn't on the list and the constructor runs when the object is created. `NonLazyThing` would
be eligible, but carries the attribute that opts it out:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\ObjectManager\Attribute\NonLazy;

#[NonLazy]
class NonLazyThing
{
    public function __construct(private readonly Counter $counter)
    {
    }

    public function value(): int
    {
        return $this->counter->count;
    }
}
```

Mark a class with `#[\Magento\Framework\ObjectManager\Attribute\NonLazy]` when something depends on its constructor
having run: it registers itself somewhere, or its methods never use its own state but rely on what a dependency's
constructor did. The attribute also applies to subclasses and to classes that implement a marked interface. Stock
Magento ignores it, so a module can carry it for both.

Lazy objects change a few things that you may have relied on:

- **Constructor errors appear at the first use.** A class that needed a scalar argument and got none failed with
  `Missing required argument $mode` at creation time in developer mode. After the compile it was created without an
  error, and failed when it was first used: `TypeError: ...::__construct(): Argument #1 ($mode) must be of type string,
  null given`.
- **Circular dependencies may go unnoticed.** Two lazy classes that depended on each other were created without the
  `Circular dependency` error on a compiled store. Fix the cycle with a proxy anyway: it is still a design problem, and
  developer mode reports it.
- **Side effects of a constructor are late.** Don't rely on a dependency's constructor having run.

`'lazy_object_loading_disabled' => true` in `app/etc/env.php` switches lazy objects off. With it, all four lines above
read `initialized`. Use it to find out whether a bug comes from lazy construction.

## What to run after a change

What you must run depends on what you changed, and on whether `generated/metadata/global.php` exists.

| Change | Without a compile step (developer mode) | After `setup:di:compile` |
|--------|------------------------------------------|---------------------------|
| Preference, argument, virtual type, `shared` | `bin/magento cache:clean config` (or `cache:flush`) | Compile again. |
| Plugin added, removed, reordered or disabled | Delete `generated/code/*` and `generated/metadata/*`, then `cache:flush`. | Compile again. |
| Constructor of a class that has an interceptor | Delete `generated/code/*`. | Compile again. |
| New module | `bin/magento module:enable Vendor_Module`, then `bin/magento setup:upgrade`. | Compile again. |

`setup:upgrade` without `--keep-generated` deletes `generated/code` and `generated/metadata` too, so it covers the
second and third row.

Plugins are the case that catches people, because Mage-OS compiles them into the interceptor classes. The module
`creatuity/magento2-interceptors` writes the calls to the plugins into `generated/code/.../Interceptor.php` and keeps
the plugin lists in `generated/metadata/staticcache/`. On the test store, with an interceptor and plugin lists already
generated for `Report`, I added a second plugin to `di.xml`:

| Step | Output of `report:` |
|------|---------------------|
| `cache:flush` | `Daily report: Hello, docs (summary, details) [first]`: no second plugin |
| `rm -rf generated/code/*`, `cache:flush` | the same |
| `rm -rf generated/metadata/*`, `cache:flush` | the same |
| `rm -rf generated/code/* generated/metadata/*`, `cache:flush` | `... [first] [second]` |

Deleting only the interceptors regenerates them from the old plugin lists, and deleting only the lists leaves the old
interceptors in place. `dev:di:info` listed both plugins in every step. This applies to the first plugin on a class
too: in a second test, a plugin on a class with no generated interceptor didn't run after `cache:flush` alone either.

A generated interceptor also copies the constructor of its class. After a parameter was added to the constructor of
`Report`, whose interceptor already existed, the new argument in `di.xml` was silently ignored and the parameter kept
its default (`?` configured, `!` used). Deleting `generated/code/*` fixed it. Delete the generated code whenever you
change the constructor of a class that has plugins.

## Related pages

- [di.xml](/docs/{{version}}/di_xml): every element and argument type.
- [Plugins](/docs/{{version}}/plugins): before, after and around methods, and how they are compiled.
- [Architectural overview](/docs/{{version}}/overview-of-the-architectural-components): where the
  object manager fits.
