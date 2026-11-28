---
description: Generate realistic test data, profile requests with the built-in profiler and query log, and check full page cache hits in Mage-OS 4.
keywords: Mage-OS, performance testing, generate-fixtures, performance toolkit, profiler, query log, full page cache, Varnish, X-Magento-Cache-Debug
---

# Performance testing

[TOC]

Most performance problems only show up with a realistic amount of data. Mage-OS 4.0 ships the tools to create that data
and to find out where a request spends its time: a data generator, a profiler, a database query log and cache debug
headers. Use them on a test or staging instance, never on a production store.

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

```bash
bin/magento setup:performance:generate-fixtures setup/performance-toolkit/profiles/ce/small.xml
```

The command prints the planned amounts, generates the data, sets the indexer modes listed in the profile, runs
`OPTIMIZE TABLE` on every table and reindexes. The large profiles take hours. With `--skip-reindex` (`-s`), it skips the
reindex, and you run `bin/magento indexer:reindex` yourself later.

The profiles only create data. Mage-OS 4.0 ships no load test scenarios, so drive traffic against the generated store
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

A page that comes from the full page cache skips almost all PHP code, so the profiler has little to show. Profile with
the cache disabled (`bin/magento cache:disable full_page`), or profile pages that are never cached, such as the cart.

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

The command stores these settings in `app/etc/env.php`. Remove them again with:

```bash
bin/magento dev:query-log:disable
```

## Check full page cache hits

A page that the full page cache serves costs a fraction of an uncached one, so check that your pages are actually
cached. Request a page twice and look at the `X-Magento-Cache-Debug` header. The first response should be a `MISS`, the
second a `HIT`:

```bash
curl -s -o /dev/null -D - https://shop.example.test/ | grep -i '^x-magento-cache-debug'
```

- **Built-in cache:** Mage-OS sends the header only in developer mode.
- **Varnish:** the VCL that Mage-OS generates (`bin/magento varnish:vcl:generate`) adds the header to every response,
  with the value `HIT`, `MISS` or `UNCACHEABLE`. In developer mode, Varnish also keeps the `Age` header.

Check which cache is active with `bin/magento config:show system/full_page_cache/caching_application` (`1` is the
built-in cache, `2` is Varnish) and whether it's enabled with `bin/magento cache:status` (the `full_page` type).

If a page never becomes a `HIT`, look for a block with `cacheable="false"` in the layout of that page. One such block
makes the whole page uncacheable.

## External profilers

The built-in profiler shows timers, not function calls. To see where the time goes inside PHP, use a dedicated
profiler such as Blackfire or Tideways on the test instance.

For tuning advice once you have found the bottleneck, see
[Performance best practices](/docs/{{version}}/performance-best-practices).
