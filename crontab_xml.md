---
description: Reference for crontab.xml in Mage-OS. Declare cron jobs with instance, method, schedule or config_path, and assign them to a cron group.
keywords: Mage-OS, crontab.xml, cron jobs, cron schedule, config_path, cron group, cron:run, cron_schedule
---

# crontab.xml

[TOC]

`etc/crontab.xml` declares a module's cron jobs: which class and method to run, when, and in which cron
group. `bin/magento cron:run`, started every minute by the system crontab, reads the merged configuration
through `Magento\Cron\Model\Config\Reader\Xml`, writes upcoming runs to the `cron_schedule` table and executes
the runs that are due. The configuration is cached in the `config` cache, so run `bin/magento cache:flush`
after a change. Only files named `crontab.xml` are read; a file with any other name, such as
`cron_jobs.xml`, is ignored.

## Location and merging

- Path: `<module>/etc/crontab.xml`. There are no area-specific variants.
- Files are merged by group `id` and, inside a group, by job `name`. To change a job of another module,
  repeat its group and job with all required attributes in a module that loads after it (`<sequence>` in
  [module.xml](/docs/{{version}}/module_xml)).
- Schema: `urn:magento:module:Magento_Cron:etc/crontab.xsd`.

## Example

`etc/crontab.xml` with one job in the core `default` group and one in the module's own `vendor_module`
group, which is declared in [cron_groups.xml](/docs/{{version}}/cron_groups_xml):

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Cron:etc/crontab.xsd">
    <group id="default">
        <job name="vendor_module_cleanup_items" instance="Vendor\Module\Cron\CleanupItems" method="execute">
            <schedule>15 3 * * *</schedule>
        </job>
    </group>
    <group id="vendor_module">
        <job name="vendor_module_export_feed" instance="Vendor\Module\Cron\ExportFeed" method="execute">
            <schedule>0 * * * *</schedule>
            <config_path>vendor_module/feed/cron_expression</config_path>
        </job>
    </group>
</config>
```

The cleanup job runs daily at 03:15. The export job takes its expression from the configuration value
`vendor_module/feed/cron_expression` and falls back to `<schedule>` (hourly) while that value is empty.
Expressions are evaluated in the timezone of the default scope (**Stores > Configuration > General > General >
Locale Options > Timezone**); `cron_schedule` stores the times in UTC. With the timezone `Europe/Berlin`,
`15 3 * * *` runs at 03:15 Berlin time, and `cron_schedule` shows 02:15 in winter and 01:15 in summer.

The job class of the cleanup job. `ItemCleaner` stands for your own class:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Cron;

use Psr\Log\LoggerInterface;
use Vendor\Module\Model\ItemCleaner;

class CleanupItems
{
    public function __construct(
        private readonly ItemCleaner $itemCleaner,
        private readonly LoggerInterface $logger
    ) {
    }

    public function execute(): void
    {
        $deleted = $this->itemCleaner->deleteExpired();
        $this->logger->info(sprintf('Vendor_Module: deleted %d expired items', $deleted));
    }
}
```

The class is created with the object manager, so constructor injection works. The method receives the
`Magento\Cron\Model\Schedule` of the run as its only argument; declare the parameter only if you need it.
If the method throws, the run is marked `error` and the exception is logged; otherwise it's marked
`success`.

Jobs run in the `crontab` area, so configuration in `etc/crontab/di.xml` and `etc/crontab/events.xml` applies, on top
of the global files. There is no HTTP request, no session and no logged-in customer; read store-specific configuration
with an explicit store ID.

## Reference

### config

Root element. Contains one or more `<group>` elements.

### group

| Attribute | Required | Description |
|-----------|----------|-------------|
| `id` | yes | Cron group of the jobs: `default`, another core group (`index`, `consumers`) or a group declared in a `cron_groups.xml`. |

Contains one or more `<job>` elements. Job names must be unique within the group.

> **Warning**
> A group id that no `cron_groups.xml` declares has no "schedule ahead" time, so its jobs are never
> scheduled and never run, not even with `bin/magento cron:run --group=<id>`.

### job

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Job code, stored in `cron_schedule.job_code`. Prefix it with your module name. |
| `instance` | yes | Class to run. |
| `method` | yes | Public method to call, usually `execute`. |

Child elements, both optional, in this order:

| Element | Description |
|---------|-------------|
| `<schedule>` | Cron expression with five space-separated fields: minute, hour, day of month, month, day of week. For example `*/5 * * * *`. |
| `<config_path>` | Configuration path whose value is the cron expression, for example a field of your `system.xml`. When the value is set, it wins over `<schedule>`. |

A job without an expression (no `<schedule>` and an empty `config_path` value) is not scheduled, and its
pending runs are removed at the group's next history cleanup. This is how a configurable job is switched off.

## Run and check cron jobs

```bash
bin/magento cron:install
bin/magento cron:run
bin/magento cron:run --group=vendor_module
```

`cron:install` adds a `* * * * *` entry for `bin/magento cron:run` to the crontab of the current system user,
and `cron:remove` removes it. `cron:run` processes all groups once; `--group` limits it to one group and
`--exclude-group` skips a group. A group with `use_separate_process` runs in a background process, so
`cron:run` can return before its jobs have run. If `app/etc/env.php` contains `'cron' => ['enabled' => 0]`,
`cron:run` prints "Cron is disabled. Jobs were not run." and runs nothing.

Every run is a row in `cron_schedule` with the status `pending`, `running`, `success`, `missed` or `error`,
plus the error message in `messages`. Cron also logs to `var/log/cron.log`.

To run one job right away, use the n98-magerun2 that Mage-OS installs:
`vendor/bin/n98-magerun2 sys:cron:run vendor_module_cleanup_items`.
[Cron jobs](/docs/{{version}}/cron-jobs#content-check-what-ran) has a query for the history of a job and explains the
statuses, including what happens when the previous run of a job still holds its lock and when runs are missed after
downtime.

## Related pages

- [cron_groups.xml](/docs/{{version}}/cron_groups_xml)
- [Cron jobs](/docs/{{version}}/cron-jobs)
- [system.xml](/docs/{{version}}/system_xml)
- [CLI commands](/docs/{{version}}/cli-commands)
