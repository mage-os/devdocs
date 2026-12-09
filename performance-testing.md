---
description: Generate realistic test data, profile requests with the built-in profiler and query log, and check full page cache hits in Mage-OS 4.
keywords: Mage-OS, performance testing, generate-fixtures, performance toolkit, profiler, query log, full page cache, Varnish, X-Magento-Cache-Debug
---

# Performance testing

[TOC]

Most performance problems only show up with a realistic amount of data. Mage-OS 4.1 ships the tools to create that data
and to find out where a request spends its time: a data generator, a profiler, a database query log and cache debug
headers. Use them on a test or staging instance, never on a production store.

Measure under production conditions: production mode with compiled DI and deployed static content, all cache types
enabled, the production PHP settings (`opcache.validate_timestamps = 0`, see
[Server setup and configuration](/docs/{{version}}/server-setup-and-configuration)) and cron running. Developer mode
generates code and static files on demand, so its timings say nothing about production. Compare two runs only when
both ran under the same conditions and with the same data.

## Generate a realistic catalog

`bin/magento setup:performance:generate-fixtures` fills a store with generated websites, categories, products,
customers, orders and price rules. A profile file defines the amounts. The profiles are in
`setup/performance-toolkit/profiles/ce/`:

| Profile | Websites | Store views | Simple products | Categories | Customers | Orders |
|---------|---------:|------------:|----------------:|-----------:|----------:|-------:|
| `small.xml` | 1 | 1 | 800 | 30 | 200 | 80 |
| `medium.xml` | 3 | 3 | 24,000 | 300 | 2,000 | 50,000 |
| `medium_msite.xml` | 25 | 50 | 4,000 | 100 | 2,000 | 50,000 |
| `large.xml` | 5 | 5 | 300,000 | 3,000 | 5,000 | 100,000 |
| `extra_large.xml` | 5 | 5 | 600,000 | 6,000 | 10,000 | 150,000 |

The profiles also create configurable products, product images, Admin users, attribute sets, catalog and cart price
rules, coupon codes and tax rates.

> **Warning**
> Run the generator only on an instance you can throw away. It adds its data to the existing store and changes the
> configuration: the `small` profile, for example, turns off secret keys in Admin URLs (`admin/security/use_form_key`)
> and allows Admin account sharing.

Run the command from the project root, because the profile path is relative to the current directory. Stop cron while
it runs.

> **Warning**
> In Mage-OS 4.0.0 and 4.1.0, the shipped profiles stop at `Generating admin users... Your password must be at least 12
> characters.` ([mageos-magento2#440](https://github.com/mage-os/mageos-magento2/issues/440)): Mage-OS requires Admin
> passwords of at least 12 characters, and the generator creates shorter ones. The fix ships with the next release.

Generate the data without Admin users from a copy of the profile. Keep the copy in the same directory, because the
profile includes other files by relative paths:

```bash
cp setup/performance-toolkit/profiles/ce/small.xml setup/performance-toolkit/profiles/ce/small-no-admins.xml
sed -i 's#<admin_users>[0-9]*</admin_users>#<admin_users>0</admin_users>#' \
    setup/performance-toolkit/profiles/ce/small-no-admins.xml
bin/magento setup:performance:generate-fixtures setup/performance-toolkit/profiles/ce/small-no-admins.xml
```

`setup/` belongs to the package `mage-os/magento2-base`, which Composer copies into the project. Treat the copy as
temporary: don't commit it, and delete it when you're done.

The command prints the planned amounts, generates the data, sets the indexer modes listed in the profile, runs
`OPTIMIZE TABLE` on every table and reindexes. The `small` profile takes less than a minute on a fresh store; the larger
profiles take much longer. With `--skip-reindex` (`-s`), it skips the reindex, and you run `bin/magento indexer:reindex`
yourself later.

The profiles only create data. Mage-OS 4.1 ships no load test scenarios, so drive traffic against the generated store
with a load testing tool of your choice, such as JMeter, k6 or Gatling.

## Profile requests with the built-in profiler

The built-in profiler measures named timers around the main steps of a request: routing, layout generation, block
rendering, events, and so on.

```bash
bin/magento dev:profiler:enable
```

The command writes `var/profiler.flag`. From now on, every page request whose `Accept` header contains `text/html` (a
normal page load in a browser) gets a table of timers at the bottom of the page. To write the timers to a file instead,
use the `csvfile` output; every profiled request overwrites `var/log/profiler.csv`:

```bash
bin/magento dev:profiler:enable csvfile
```

Turn the profiler off when you're done:

```bash
bin/magento dev:profiler:disable
```

Instead of the flag file, you can set the `MAGE_PROFILER` server variable to `html` or `csvfile`, for example with
`fastcgi_param MAGE_PROFILER html;` in a test-only nginx configuration.

A page that comes from the full page cache has little or nothing to show: with Varnish, the request doesn't even reach
PHP. Profile pages that are never cached, such as the cart, or disable the full page cache. Flush it first while
the cache type is enabled so the Varnish observer purges pages it already stores:

```bash
bin/magento cache:flush full_page
bin/magento cache:disable full_page
```

Turn it back on with `bin/magento cache:enable full_page` when you're done.

To measure your own code, wrap it in a timer:

```php
\Magento\Framework\Profiler::start('vendor_module_export');
// The code you want to measure
\Magento\Framework\Profiler::stop('vendor_module_export');
```

## Log database queries

The query log writes the SQL queries of every request to `var/debug/db.log`:

```bash
bin/magento dev:query-log:enable
```

By default, it logs every query with its PHP call stack, which makes the file grow fast. The command's options limit the
output:

| Option | Default | Meaning |
|--------|---------|---------|
| `--include-all-queries` | `true` | Set to `false` to log only queries that take longer than the threshold |
| `--query-time-threshold` | `0.001` | Threshold in seconds |
| `--include-call-stack` | `true` | Set to `false` to leave out the call stack |
| `--include-index-check` | `false` | Set to `true` to also check whether queries use indexes; slows down every query |

To log only queries that take longer than 100 ms, with the call stack that shows where they come from:

```bash
bin/magento dev:query-log:enable --include-all-queries=false --query-time-threshold=0.1
```

The command stores these settings in the `db_logger` section of `app/etc/env.php`. Turn the log off again with:

```bash
bin/magento dev:query-log:disable
```

It sets `output` to `disabled` and keeps the other settings in `env.php`.

## Check full page cache hits

A page that the full page cache serves costs a fraction of an uncached one, so check that your pages are actually
cached. Request a page twice and look at the `X-Magento-Cache-Debug` header. The first response should be a `MISS`, the
second a `HIT`:

```bash
curl -s -o /dev/null -D - https://app.shop.test/ | grep -i '^x-magento-cache-debug'
```

- **Built-in cache:** Mage-OS sends the header only in developer mode.
- **Varnish:** the VCL that Mage-OS generates (`bin/magento varnish:vcl:generate`) adds the header to every response,
  with the value `HIT`, `MISS` or `UNCACHEABLE`. In developer mode, Varnish also keeps the `Age` header. Other VCLs use
  other headers: the Varnish image of the Warden development environment, for example, sends `X-Cache: HIT` or `MISS`.

To generate the VCL, follow
[Full page cache: Varnish](/docs/{{version}}/production-deployment#content-full-page-cache-varnish), which includes the
workarounds for the VCL generator in 4.0.0 and 4.1.0.

Check which cache is active with `bin/magento config:show system/full_page_cache/caching_application` (`1` is the
built-in cache, `2` is Varnish) and whether it's enabled with `bin/magento cache:status` (the `full_page` type).

If a page never becomes a `HIT`, look for a block with `cacheable="false"` in the layout of that page. One such block
makes the whole page uncacheable.

## External profilers

The built-in profiler shows timers, not function calls. To see where the time goes inside PHP, use a dedicated
profiler such as Blackfire or Tideways on the test instance.

Mage-OS also installs `Magento_ApplicationPerformanceMonitor`. With
`'application' => ['performance_monitor' => ['logger_output_enable' => 1]]` in `app/etc/env.php`, it logs the memory use
and the wall time of every request at debug level. `Magento_NewRelicReporting` and
`Magento_ApplicationPerformanceMonitorNewRelic` send data to New Relic when its PHP agent is installed. For Xdebug in
Warden, see [Debug](/docs/{{version}}/recommended-development-workflows#content-debug).

For tuning advice once you have found the bottleneck, see
[Performance best practices](/docs/{{version}}/performance-best-practices).
