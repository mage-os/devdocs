---
description: Generate test data, run a k6 load test, read the profiler, find slow and repeated queries and measure the storefront, indexers and cron in Mage-OS 4.
keywords: Mage-OS, performance testing, generate-fixtures, performance toolkit, profiler, query log, full page cache, Varnish, X-Magento-Cache-Debug, k6, load test, Lighthouse, Core Web Vitals, slow query log, N+1
---

# Performance testing

[TOC]

Most performance problems only show up with a realistic amount of data. Mage-OS 4.2 ships the tools to create that data
and to find out where a request spends its time: a data generator, a profiler, a database query log and cache debug
headers. Use them on a test or staging instance, never on a production store.

Measure under production conditions: production mode with compiled DI and deployed static content, all cache types
enabled, the production PHP settings (`opcache.validate_timestamps = 0`, see
[Server setup and configuration](/docs/{{version}}/server-setup-and-configuration)) and cron running. Developer mode
generates code and static files on demand, so its timings say nothing about production. Compare two runs only when
both ran under the same conditions and with the same data.

## Check a change for regressions

Start with the operation a merchant or shopper would notice. For a change
to a product listing, open the same category with one product and then
with a full page of products. For an import, try enough rows to cross a
batch boundary. A focused check often answers the question without a
load test.

1. **Compare the same work.** Run each case on the base revision and on
   your change. Keep the data, store view, customer group, PHP settings,
   index state and background work the same. Check the returned items,
   prices or processed rows. An empty result can look very fast.
2. **Count the work that grows.** For a list, look for a query or a call
   to an external service for each item. For a job, record rows per second
   and peak memory over several batches. Check that each row was processed
   once, including the last partial batch.
3. **Separate cache hits from misses.** A cache hit can hide extra work
   in PHP. On a cacheable page, measure
   [misses and hits](/docs/{{version}}/performance-testing#content-check-full-page-cache-hits)
   separately. Switch store views or customer groups and check the result
   again. Edit a product and check that the page shows the new value
   after any scheduled indexing, without a manual cache flush.
4. **Report what you measured.** Give the revisions, steps, data size,
   cache state and before and after results. For timings, warm up both
   revisions equally and
   [repeat the run](/docs/{{version}}/performance-testing#content-compare-two-runs)
   with Xdebug, profiling and query logging off. Include the spread and
   any errors. Keep raw logs, cookies and customer data out of the report.

For example, the
[product name lookup](/docs/{{version}}/performance-best-practices#content-load-collections-not-models-in-a-loop)
reads the names for one page of an Admin report. On Mage-OS 4.2.0, we ran
it once to warm up the metadata, then counted SQL statements on the
default connection during the lookup in the Admin area for one store
view. Compare calling `getByIds([$id], $storeId)` for each product with
calling `getByIds($ids, $storeId)` once for all products on the page.

| Simple products | Queries (one call per ID) | Queries (one call per page) |
|----------------:|---------------------:|------------------:|
| 1 | 2 | 2 |
| 20 | 40 | 2 |
| 100 | 200 | 2 |

Both versions returned the same names by ID. One query read the product
rows and another read the name attribute. Modules and attributes can
change those counts. The useful check is whether adding products to the
same page repeats the lookup. A regression test can assert that the
report passes all the IDs to the lookup once and displays the right names.
An exact time limit in a unit test depends on the machine running it.

To repeat the count in an isolated
[integration test](/docs/{{version}}/integration-testing), use the same
connection as the collection. Get `$profiler = $connection->getProfiler()`,
save `$profiler->getEnabled()` and call `$profiler->setEnabled(true)`.
Read `$profiler->getTotalNumQueries()` before and after the lookup and
subtract the first count from the second. Restore the previous setting
in a `finally` block. The profiler retains queries in memory, so keep
the sample small.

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

In Mage-OS 4.0.0 and 4.1.0, the shipped profiles stop at `Generating admin users... Your password must be at least 12
characters.` ([mageos-magento2#440](https://github.com/mage-os/mageos-magento2/issues/440)): Mage-OS requires Admin
passwords of at least 12 characters, and the generator of these releases creates shorter ones. On these releases,
generate the data without Admin users from a copy of the profile. Keep the copy in the same directory, because the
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

The profiles only create data. Mage-OS 4.2 ships no load test scenarios; [Run a load test](#content-run-a-load-test)
shows one.

The generator can't remove what it created. Dump the database before you run it, for example with
`vendor/bin/n98-magerun2 db:dump`, and import the dump when you're done; see
[Work with production-like data](/docs/{{version}}/recommended-development-workflows#content-work-with-production-like-data).
The same applies when you use the generated store for an upgrade rehearsal: generate once, dump, and import the dump
before every attempt.

## Run a load test

A load test sends the requests of many customers at once and checks response times and errors. This
[k6](https://grafana.com/docs/k6/latest/) script lets 10 virtual customers open the home page, a category and a product,
add the product to the cart, and open the cart and the checkout, for one minute. The thresholds are the pass criteria:
k6 exits with an error when one of them fails. Save it as `storefront.js`:

```javascript
import http from 'k6/http';
import { check, group, sleep } from 'k6';

const BASE_URL = __ENV.BASE_URL || 'https://app.shop.test';
const CATEGORY = __ENV.CATEGORY || '/category-1.html';
const PRODUCT = __ENV.PRODUCT || '/simple-product-1.html';
const PRODUCT_ID = __ENV.PRODUCT_ID || '1';

export const options = {
    insecureSkipTLSVerify: true,
    scenarios: {
        browse_and_buy: { executor: 'constant-vus', vus: 10, duration: '1m' },
    },
    thresholds: {
        http_req_failed: ['rate<0.01'],
        'http_req_duration{page:home}': ['p(95)<500'],
        'http_req_duration{page:category}': ['p(95)<800'],
        'http_req_duration{page:product}': ['p(95)<800'],
        'http_req_duration{page:add_to_cart}': ['p(95)<1500'],
        'http_req_duration{page:cart}': ['p(95)<1500'],
        'http_req_duration{page:checkout}': ['p(95)<2000'],
    },
};

export default function () {
    // Magento accepts a form key from the form_key cookie, as Luma's JavaScript sets it on cached pages
    const formKey = Math.random().toString(36).slice(2, 18).padEnd(16, 'x');
    http.cookieJar().set(BASE_URL, 'form_key', formKey);

    group('browse', () => {
        check(http.get(`${BASE_URL}/`, { tags: { page: 'home' } }), { 'home 200': (r) => r.status === 200 });
        check(http.get(`${BASE_URL}${CATEGORY}`, { tags: { page: 'category' } }), { 'category 200': (r) => r.status === 200 });
        check(http.get(`${BASE_URL}${PRODUCT}`, { tags: { page: 'product' } }), { 'product 200': (r) => r.status === 200 });
    });

    group('buy', () => {
        const added = http.post(
            `${BASE_URL}/checkout/cart/add/product/${PRODUCT_ID}/`,
            { product: PRODUCT_ID, qty: 1, form_key: formKey },
            { tags: { page: 'add_to_cart' }, redirects: 0 }
        );
        check(added, { 'added to cart': (r) => r.status === 302 });
        check(http.get(`${BASE_URL}/checkout/cart/`, { tags: { page: 'cart' } }), {
            'cart has the product': (r) => r.body.includes('cart item'),
        });
        check(http.get(`${BASE_URL}/checkout/`, { tags: { page: 'checkout' } }), { 'checkout 200': (r) => r.status === 200 });
    });

    sleep(1);
}
```

- Set the category, product URL and product ID to ones of your store. A generated store has URLs such as
  `/category-1.html` and `/simple-product-1.html`.
- The add-to-cart request needs a form key. Like Luma's JavaScript on cached pages, the script sets its own key in the
  `form_key` cookie and sends the same value, which Mage-OS accepts.
- The threshold values are examples. Set them from a measurement of your store, then keep them to catch regressions.

Run it with the k6 container. In a Warden environment, start it in the store's Docker network and map the host name to
the address that the PHP container resolves it to, as for
[Selenium](/docs/{{version}}/functional-testing#content-start-selenium):

```bash
docker run --rm --user "$(id -u):$(id -g)" --network <env-name>_default \
    --add-host app.shop.test:"$(warden env exec -T php-fpm getent hosts app.shop.test | awk '{print $1}')" \
    -v "$PWD":/scripts -e BASE_URL=https://app.shop.test \
    grafana/k6:2.4.0 run --summary-export /scripts/before.json /scripts/storefront.js
```

k6 prints the checks, the thresholds and the timings per page. The run on the test store, in developer mode with
Varnish:

```text
  █ THRESHOLDS

    http_req_duration{page:add_to_cart}
    ✓ 'p(95)<1500' p(95)=166.79ms
    ...
    http_req_duration{page:home}
    ✓ 'p(95)<500' p(95)=1.43ms
    ...
    http_req_failed
    ✓ 'rate<0.01' rate=0.00%

  █ TOTAL RESULTS

    http_req_failed................: 0.00%  0 out of 2418
    http_reqs......................: 2418   39.620071/s
```

Record the 95th percentile (`p(95)`) per page, the error rate (`http_req_failed`) and the throughput (`http_reqs` per
second). Averages hide the slow requests that customers notice.

### Compare two runs

Run the same script before and after a change, under the same conditions, and export both summaries with
`--summary-export`. This `jq` command prints the 95th percentile of every page:

```bash
jq -r '.metrics | to_entries[] | select(.key | startswith("http_req_duration{page:"))
    | "\(.key | ltrimstr("http_req_duration{page:") | rtrimstr("}"))\t\(.value["p(95)"] | floor) ms"' before.json
```

On the test store, the second run had the `full_page` cache type disabled:

| Page | Full page cache on | Full page cache off |
|------|-------------------:|--------------------:|
| Home | 0 ms | 117 ms |
| Category | 1 ms | 192 ms |
| Product | 0 ms | 176 ms |
| Add to cart | 124 ms | 129 ms |
| Cart | 188 ms | 186 ms |
| Checkout | 192 ms | 186 ms |
| Requests per second | 40.5 | 32.0 |

The cart, the checkout and the add-to-cart request are never cached, so they show what PHP and the database cost. A
change to them shows up only there.

### Target values

Mage-OS defines no target values. For pages that customers open, Google's
[Web Vitals](https://web.dev/articles/vitals) are a common yardstick: a
[time to first byte](https://web.dev/articles/ttfb) of at most 0.8 seconds, a Largest Contentful Paint of at most 2.5
seconds, an Interaction to Next Paint of at most 200 milliseconds and a Cumulative Layout Shift of at most 0.1, each for
75% of the page views. A page from the full page cache answers in a few milliseconds; the uncached pages above took
between 120 and 200 milliseconds on the test store.

How many requests the cache answers shows in Varnish's counters, here since its start:

```bash
warden env exec -T varnish varnishstat -1 -f MAIN.cache_hit -f MAIN.cache_miss
```

```text
MAIN.cache_hit            7404         1.83 Cache hits
MAIN.cache_miss           2137         0.53 Cache misses
```

Outside Warden, run `varnishstat` in the Varnish container or on the Varnish server. The hit rate is
`cache_hit / (cache_hit + cache_miss)`, here 78%. Measure it with real traffic or a load test that spreads over many
URLs: the script above requests the same three pages again and again.

## Measure the storefront in the browser

Server timings don't show when the customer sees the main content or whether it moves during loading. Run
Lighthouse in Chrome on a representative page. The default profile simulates a mobile phone on a slow network.
Add `--preset=desktop` for a separate desktop run.

```bash
for run in 1 2 3; do
    npx lighthouse@12.8.2 https://app.shop.test/category-1.html --only-categories=performance \
        --chrome-flags="--headless=new" --output=json --output-path="./luma-$run.json"
done
```

### Compare Luma and Hyvä

Deploy both themes and
[switch the same store view](/docs/{{version}}/theme-development#content-register-apply-and-deploy-the-theme).
After each switch, clear the page cache, open the category to warm it and check the theme in the stylesheet URL.
Check the product count, images and filters as well. A missing widget can make a page faster for the wrong reason.
Repeat the loop with `hyva-$run.json` as the output name. Keep the browser, device profile and cache settings fixed.

Read the median of each metric across the three reports. The following command prints the Largest Contentful Paint
(LCP) in milliseconds, Cumulative Layout Shift (CLS) and total transfer size in bytes for Luma. Repeat with
`hyva-*.json`.

```bash
jq -s 'def median: sort | .[length / 2 | floor];
    {lcp_ms: (map(.audits["largest-contentful-paint"].numericValue) | median),
     cls: (map(.audits["cumulative-layout-shift"].numericValue) | median),
     bytes: (map(.audits["total-byte-weight"].numericValue) | median)}' luma-*.json
```

These are mobile results for one generated category on Mage-OS 4.1.0 in production mode with compiled DI,
deployed static files and a warm Varnish cache. Both themes showed 12 products with placeholder images. The store
had JavaScript merging, bundling and built-in minification off.

| Median of three runs | Magento/luma | Hyva/default 1.5.7 |
|---|---:|---:|
| LCP | 3.86 s | 1.58 s |
| CLS | 0.012 | 0 |
| Transferred | 860 KiB | 125 KiB |

Use the numbers to investigate this page. In the Lighthouse resource summary, Luma requested 198 external scripts
and Hyvä requested one. Hyvä puts much of its JavaScript in the HTML, so compare the document size as well as the
script requests. Repeat with your own images, extensions and
[production asset settings](/docs/{{version}}/performance-best-practices#content-optimize-storefront-assets).
Use field data from real visits to assess Interaction to Next Paint. A page load alone has no user interactions.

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

### Read the profiler table

The table lists one row per timer, nested by indentation. This is the start of the table for Luma's cart page on the
test store, shortened:

```text
Code Profiler (Memory usage: real - 18874368, emalloc - 13177976)
Timer Id                                       Time      Avg       Cnt  Emalloc     RealMem
magento                                        0.082195  0.082195  1    8,963,640   0
·  store.resolve                               0.004067  0.004067  1    597,768     0
·  routers_match                               0.040340  0.040340  1    5,621,624   0
·  ·  CONTROLLER_ACTION:checkout_cart_index    0.024323  0.024323  1    3,515,280   0
·  ·  ·  ·  LAYOUT                             0.023292  0.007764  3    3,438,064   0
·  ·  ·  ·  ·  layout_generate_blocks         0.021519  0.021519  1    3,269,416   0
·  LAYOUT                                      0.013255  0.013255  1    731,432     0
·  ·  layout_render                            0.013253  0.013253  1    731,008     0
·  ·  ·  TEMPLATE:.../module-catalog/view/base/templates/js/components.phtml  0.005253  0.005253  1  94,184  0
```

- `Time` is the total in seconds, `Cnt` how often the timer ran and `Avg` the time per run. A timer with a high `Cnt`
  and a small `Avg`, such as an event or a template inside a loop, can still cost the most in total.
- `Emalloc` and `RealMem` are the memory that PHP allocated while the timer ran, in bytes, as reported by
  `memory_get_usage()` and `memory_get_usage(true)`.
- `magento` is the whole request. Compare its children to see where the time goes: here, routing and the controller
  took half of the 82 ms, mostly to generate the layout's blocks, and rendering took another 13 ms.
- `TEMPLATE:` rows name the template file, `EVENT:` rows an event with its observers, and timers that you add with
  `Profiler::start()` appear under their own name.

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

It sets `output` to `disabled` and keeps the other settings in `env.php`. To read a slow query's execution plan, see
[Find slow queries](/docs/{{version}}/performance-best-practices#content-find-slow-queries).

### Find repeated queries

Loading a list and then querying once per item is the N+1 problem.
A slow query log can miss every one of those short queries. Compare a
small list with a full page and look for a count that grows with the list.

Use an isolated development store with synthetic data, query logging
off and no other requests or background jobs. Pick a category URL that
[misses the full page cache](/docs/{{version}}/performance-testing#content-check-full-page-cache-hits).
The logger appends to `var/debug/db.log`. This Bash example skips the old
entries and turns logging off when the subshell exits.

```bash
(
    set -e
    bin/magento dev:query-log:enable --include-call-stack=false
    trap 'bin/magento dev:query-log:disable' EXIT
    log=var/debug/db.log
    start=1
    if [ -f "$log" ]; then
        start=$(( $(wc -c < "$log") + 1 ))
    fi
    curl -fsS -o /dev/null -w 'HTTP %{http_code}\n' \
        https://app.shop.test/category-1.html
    if [ ! -f "$log" ] || [ "$(wc -c < "$log")" -lt "$start" ]; then
        echo 'No new queries. Check the cache and query log settings.' >&2
        exit 1
    fi
    tail -c "+$start" "$log" | grep '^SQL:' |
        sed -E "s/'[^']*'/?/g; s/\b[0-9]+\b/N/g" |
        sort | uniq -c | sort -rn | head
)
```

Expect HTTP 200 and a list of counts. The filter groups similar first
lines of SQL statements. It can group different queries together and
leave sensitive values visible. Inspect the matches locally. An uncached
Luma category page on the test store included these queries:

```text
     19 SQL: SELECT `catalog_product_entity_tier_price`.`value_id` AS `price_id`, ...
     14 SQL: SELECT `main`.`value_id`, `main`.`value` AS `file`, `main`.`media_type`, ...
     14 SQL: SELECT COUNT(DISTINCT e.entity_id) FROM `catalog_product_entity` AS `e` ...
```

Repeat with `--include-call-stack=true` to find the caller. Check the
number of calls again after
[batching the lookup](/docs/{{version}}/performance-best-practices#content-load-collections-not-models-in-a-loop).

### Use the database's slow query log

The query log only sees the queries of Mage-OS requests and commands. The slow query log of MySQL or MariaDB also
catches cron jobs, consumers and other clients. As a database administrator, turn it on for a test:

```bash
mysql -u root -p -e "SET GLOBAL slow_query_log_file = '/tmp/slow.log';
    SET GLOBAL long_query_time = 0.01; SET GLOBAL slow_query_log = ON;"
```

Reproduce the load, then summarize the log by total time with `mysqldumpslow` (`mariadb-dumpslow` on MariaDB) on the
database server, and turn the log off with `SET GLOBAL slow_query_log = OFF`:

```bash
mariadb-dumpslow -s t -t 10 /tmp/slow.log
```

On the test store, no storefront query took 10 ms; a full reindex logged eight, the slowest a product attribute query
of the indexers that examined 35,410 rows in 0.03 seconds.

## Measure indexers, cron jobs and consumers

Work that runs outside of requests needs its own numbers:

- **Indexers:** `bin/magento indexer:reindex` prints the time of each indexer, for example
  `Product Price index has been rebuilt successfully in 00:00:00`. The resolution is one second, so time a large catalog
  or a single indexer: `time bin/magento indexer:reindex catalog_product_price`. See
  [Indexers](/docs/{{version}}/indexers).
- **Cron jobs:** the `cron_schedule` table records when each job started and finished. This query lists the slowest
  jobs that succeeded:

  ```sql
  SELECT job_code, COUNT(*) AS runs,
      ROUND(AVG(TIMESTAMPDIFF(SECOND, executed_at, finished_at)), 1) AS avg_seconds,
      MAX(TIMESTAMPDIFF(SECOND, executed_at, finished_at)) AS max_seconds
  FROM cron_schedule WHERE status = 'success'
  GROUP BY job_code ORDER BY max_seconds DESC LIMIT 10;
  ```

  See [Check what ran](/docs/{{version}}/cron-jobs#content-check-what-ran).
- **Consumers:** queue more messages than you process, then time a consumer with a fixed number of messages and divide.
  On the test store, the consumer of [Message queues](/docs/{{version}}/message-queues), whose handler only writes a
  log line, processed 500 of 1,000 queued messages in 0.55 seconds:

  ```bash
  time bin/magento queue:consumers:start vendor_notify.notification --max-messages=500
  ```

  With `consumers_wait_for_messages` set to `1` in `app/etc/env.php`, the command waits for new messages once the queue
  is empty and doesn't return before it reaches `--max-messages`.

## Check full page cache hits

A cacheable page that hasn't been requested yet should give a `MISS`,
then a `HIT`. A warm page can give two hits. Request the same URL twice
as a guest and check the headers your cache sends.

```bash
for request in 1 2; do
    curl -fsS -o /dev/null -D - https://app.shop.test/ |
        grep -Ei '^(HTTP/|X-Magento-Cache-Debug:|X-Cache:)'
done
```

- **Built-in cache:** Mage-OS sends the header only in developer mode.
- **Varnish:** the VCL that Mage-OS generates (`bin/magento varnish:vcl:generate`) adds the header to every response,
  with the value `HIT`, `MISS` or `UNCACHEABLE`. In developer mode, Varnish also keeps the `Age` header. Other VCLs use
  other headers: the Varnish image of the Warden development environment, for example, sends `X-Cache: HIT` or `MISS`.

To generate the VCL, follow
[Full page cache: Varnish](/docs/{{version}}/production-deployment#content-full-page-cache-varnish), which includes the
workarounds for the VCL generator in 4.0.0 to 4.2.0.

Check which cache is active with `bin/magento config:show system/full_page_cache/caching_application` (`1` is the
built-in cache, `2` is Varnish) and whether it's enabled with `bin/magento cache:status` (the `full_page` type). When
a page stays a `MISS` or `UNCACHEABLE`,
[Why a page isn't cached](/docs/{{version}}/cache-management#content-why-a-page-isnt-cached) lists the causes.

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
