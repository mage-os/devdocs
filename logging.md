---
description: Log from Mage-OS code with Psr\Log\LoggerInterface. Which file gets what, log levels, debug logging, and a custom log file through di.xml.
keywords: Mage-OS, logging, LoggerInterface, PSR-3, Monolog, system.log, debug.log, exception.log, virtualType, Handler\Base, log levels
---

# Logging

[TOC]

Inject `Psr\Log\LoggerInterface` into the constructor and call one of its eight level methods. Mage-OS maps the
interface to `Magento\Framework\Logger\LoggerProxy`, which creates the Monolog logger `Magento\Framework\Logger\Monolog`
(channel `main`) on first use and writes to the files in `var/log/`.

## Write log messages

`Model/ItemImporter.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\Exception\LocalizedException;
use Psr\Log\LoggerInterface;
use Vendor\Module\Api\Data\ItemInterfaceFactory;
use Vendor\Module\Api\ItemRepositoryInterface;

class ItemImporter
{
    public function __construct(
        private readonly ItemRepositoryInterface $itemRepository,
        private readonly ItemInterfaceFactory $itemFactory,
        private readonly LoggerInterface $logger
    ) {
    }

    /**
     * @param array<int, array{sku: string, title: string}> $rows
     */
    public function import(array $rows): int
    {
        $imported = 0;
        foreach ($rows as $row) {
            try {
                $item = $this->itemFactory->create();
                $item->setSku($row['sku']);
                $item->setTitle($row['title']);
                $this->itemRepository->save($item);
                $imported++;
                $this->logger->debug('Item imported', ['sku' => $row['sku']]);
            } catch (LocalizedException $e) {
                $this->logger->error('Item import failed', ['sku' => $row['sku'], 'exception' => $e]);
            }
        }
        $this->logger->info('Item import finished', ['rows' => count($rows), 'imported' => $imported]);

        return $imported;
    }
}
```

Put variable data into the context array, not into the message. Mage-OS doesn't replace `{placeholders}` in
messages; it appends the context to the line as JSON. A line has the form
`[<date and time>] <channel>.<LEVEL>: <message> <context> <extra>`, for example
`main.INFO: Item import finished {"rows":120,"imported":118} []`.

## Log files

| File | Receives |
|------|----------|
| `var/log/system.log` | Messages of level `info` and above. |
| `var/log/exception.log` | Messages of level `info` and above that carry an exception, instead of `system.log`. A message carries one when it is the exception itself, as in `$this->logger->critical($e)`, or when its context has an `exception` key. |
| `var/log/debug.log` | Messages of every level, `debug` included, while debug logging is on. |
| `var/log/cron.log` | Messages of the cron scheduler (`Magento\Cron\Observer\ProcessCronQueueObserver`): every job that runs ("Cron Job <code> is run"), the errors of failed jobs and how many old jobs were cleaned. |
| `var/log/magento.cron.log`, `var/log/magento.cron.<group>.log` | The console output of `cron:run`, written by the crontab entry and by groups that run in their own process; see [Cron jobs](/docs/{{version}}/cron-jobs). |
| `var/log/payment.log` | Requests and responses of a payment method whose **Debug** setting is on. |
| `var/log/shipping.log` | Requests and responses of a shipping carrier whose **Debug** setting is on. |

Errors that happen before Mage-OS runs, such as a PHP fatal error during bootstrap or a missing rewrite rule, are only
in the error logs of PHP-FPM and the web server.

Debug logging is controlled by `dev/debug/debug_logging` in `app/etc/env.php`. Without that setting it's on in
developer and default mode and off in production mode. Switch it explicitly with:

```bash
bin/magento setup:config:set --enable-debug-logging=true
bin/magento setup:config:set --enable-debug-logging=false
```

Mage-OS also writes to syslog, with the identifier `Magento`, after
`bin/magento setup:config:set --enable-syslog-logging=true`. The files are still written; syslog is an extra copy for
servers that collect their logs centrally.

To log every SQL query, use the query log, which writes to `var/debug/db.log`; see
[Debug](/docs/{{version}}/recommended-development-workflows#content-debug). The Admin audit log of
[MageOS_AdminActivityLog (audit log)](/docs/{{version}}/mage-os-module-admin-activity-log) is kept in database tables,
not in `var/log/`.

When the storefront shows "There has been an error processing your request" with a report number, the details are
in a file of that name in `var/report/`.

### Keep error reports for a limited time

A report is a separate file. Rotating `var/log/*.log` leaves `var/report/` untouched. Mage-OS 4.1.0 has no
scheduled cleanup of these report files. Choose a retention period with the people who investigate incidents.
For example, review the regular files older than 30 full days from the project root.

```bash
find var/report -maxdepth 1 -type f -mtime +30 -print
```

Apply the retention policy to each node and to archived copies. Keep the directory out of the web root and
restrict access to the reports. Stack traces can contain personal data.

## Log levels

The levels come from PSR-3. In production mode, `debug` messages are dropped unless debug logging is switched on:

| Method | Use for |
|--------|---------|
| `emergency()` | The shop is unusable. |
| `alert()` | Someone must act immediately, for example the payment provider rejects all requests. |
| `critical()` | Unexpected exceptions and unavailable components. |
| `error()` | Errors that don't need immediate action, such as one failed import row. |
| `warning()` | Unusual situations that aren't errors, such as a retry or a deprecated call. |
| `notice()` | Normal but significant events. |
| `info()` | Events worth keeping, such as a finished import. |
| `debug()` | Details for troubleshooting. Written to `debug.log` only. |

## Log to your own file

A module that logs a lot, such as an import or an API integration, should write to its own file. You don't need
any PHP classes for that: `etc/di.xml` declares a handler and a logger as virtual types and passes the logger to
your class in place of the default:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <virtualType name="Vendor\Module\Logger\ImportHandler" type="Magento\Framework\Logger\Handler\Base">
        <arguments>
            <argument name="fileName" xsi:type="string">var/log/vendor_module_import.log</argument>
        </arguments>
    </virtualType>
    <virtualType name="Vendor\Module\Logger\ImportLogger" type="Monolog\Logger">
        <arguments>
            <argument name="name" xsi:type="string">vendor_module_import</argument>
            <argument name="handlers" xsi:type="array">
                <item name="import" xsi:type="object">Vendor\Module\Logger\ImportHandler</item>
            </argument>
        </arguments>
    </virtualType>
    <type name="Vendor\Module\Model\ItemImporter">
        <arguments>
            <argument name="logger" xsi:type="object">Vendor\Module\Logger\ImportLogger</argument>
        </arguments>
    </type>
</config>
```

- `fileName` is relative to the Mage-OS root directory. The directory is created on the first write.
- `name` is the channel shown in each line: `vendor_module_import.ERROR: ...`.
- The logger is based on `Monolog\Logger`, not on `Magento\Framework\Logger\Monolog`. A virtual type inherits
  the arguments of its class, and DI merges array arguments: `app/etc/di.xml` gives
  `Magento\Framework\Logger\Monolog` the handlers `system`, `debug` and `syslog`, so a logger based on it would
  write every message to `system.log`, `exception.log` and `debug.log` as well.
- The `argument name` in the `<type>` must match the constructor parameter, here `$logger` of `ItemImporter`.
  The class keeps type-hinting `Psr\Log\LoggerInterface`.
- To keep the messages in `system.log` (and those with an exception in `exception.log`) as well, add
  `<item name="system" xsi:type="object">Magento\Framework\Logger\Handler\System</item>` to `handlers`.
- Run `bin/magento cache:clean config` after changing `di.xml`. See [di.xml](/docs/{{version}}/di_xml) for
  virtual types and arguments.

`Magento\Framework\Logger\Handler\Base` writes every level, `debug` included, whether debug logging is on or not.
To write only from a certain level on, extend it and set `$loggerType`. `Logger/WarningHandler.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Logger;

use Magento\Framework\Logger\Handler\Base;
use Monolog\Level;

class WarningHandler extends Base
{
    /**
     * Lowest level this handler writes
     *
     * @var Level
     */
    protected $loggerType = Level::Warning;
}
```

Then use the class as the `type` of the handler virtual type in `etc/di.xml`:

```xml
<virtualType name="Vendor\Module\Logger\ImportHandler" type="Vendor\Module\Logger\WarningHandler">
    <arguments>
        <argument name="fileName" xsi:type="string">var/log/vendor_module_import.log</argument>
    </arguments>
</virtualType>
```

## Write JSON and correlate messages

Monolog processors add data to each record. Formatters decide how the handler writes it. To group messages
from the same import, add a `UidProcessor` to the `arguments` of `ImportLogger` in the example above.

```xml
<argument name="processors" xsi:type="array">
    <item name="uid" xsi:type="object">Monolog\Processor\UidProcessor</item>
</argument>
```

The processor reuses one `extra.uid` until it is reset. In a long-running consumer that can cover several
messages. For an existing request ID, pass a trusted identifier as `request_id` in the log context and carry
it into the queue message if a worker needs it too.

For one JSON object per line, use this handler as the `type` of `ImportHandler`. Keep the `fileName` argument
in `di.xml`. The parent constructor sets a line formatter, so set the JSON formatter after the parent call.

`Logger/JsonHandler.php`

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Logger;

use Magento\Framework\Filesystem\DriverInterface;
use Magento\Framework\Logger\Handler\Base;
use Monolog\Formatter\JsonFormatter;

class JsonHandler extends Base
{
    public function __construct(DriverInterface $filesystem, ?string $fileName = null)
    {
        parent::__construct($filesystem, null, $fileName);
        $this->setFormatter(new JsonFormatter());
    }
}
```

After an import, inspect the last line with
`tail -n 1 var/log/vendor_module_import.log | jq '{message, context, extra}'`.
Look for the row counts under `context` and the identifier under `extra.uid`.

To forward errors to a monitoring service, keep the file handler and add a second item to `handlers`.
For example, use the service's Monolog handler with its threshold set to `Monolog\Level::Error` and
bubbling enabled. Redact sensitive context before forwarding. For a service that can block requests,
let a local collector forward the JSON file instead. Test the failure path with the service unavailable.

## Test a log entry

In a PHPUnit test of `ItemImporter`, pass a mock of `LoggerInterface`. An empty import should report zero rows.
Check the message and context before formatting, so the test works with either handler.

```php
$logger = $this->createMock(\Psr\Log\LoggerInterface::class);
$logger->expects(self::once())->method('info')
    ->with('Item import finished', ['rows' => 0, 'imported' => 0]);
$importer = new \Vendor\Module\Model\ItemImporter(
    $this->createStub(\Vendor\Module\Api\ItemRepositoryInterface::class),
    $this->createStub(\Vendor\Module\Api\Data\ItemInterfaceFactory::class),
    $logger
);
self::assertSame(0, $importer->import([]));
```

Generate the factory before the unit test runs. See
[Factories and other generated classes](/docs/{{version}}/unit-testing#content-factories-and-other-generated-classes).

## Don't log secrets or personal data

Log files are kept for a long time, copied to other systems and shared with support and agencies.

- Never log passwords, API keys, access tokens, session IDs or payment data. Watch out for full request and
  response bodies of external APIs: they often contain credentials.
- Avoid personal data such as names, email addresses, postal addresses, phone numbers and IP addresses. Log
  identifiers instead: the customer ID or the order increment ID.
- Mage-OS doesn't rotate its log files. Set up log rotation on the server, for example with `logrotate`.

## Related pages

- [di.xml](/docs/{{version}}/di_xml)
- [CLI commands](/docs/{{version}}/cli-commands)
- [Security features](/docs/{{version}}/security-features)
- [Deploying to production](/docs/{{version}}/production-deployment)
- [Dependency injection in practice](/docs/{{version}}/dependency-injection-in-practice)
