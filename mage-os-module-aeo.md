---
description: MageOS_Aeo serves llms.txt, llms-full.txt and llms.jsonl and adds AI crawler rules to robots.txt in Mage-OS 4.2.0. Settings, commands and extension points.
keywords: Mage-OS, MageOS_Aeo, llms.txt, llms-full.txt, llms.jsonl, AI crawlers, robots.txt, Content-Signal, api-catalog, RFC 9727, GPTBot, answer engine optimization, seo:rebuild
---

# MageOS_Aeo module

[TOC]

`MageOS_Aeo` (package `mage-os/module-aeo`, version 1.1.2 in Mage-OS 4.0.0 to 4.2.0) makes a store readable for AI
assistants. It serves three documents for each store view, `/llms.txt`, `/llms-full.txt` and `/llms.jsonl`, and it can
add `Disallow` rules for AI crawlers to `robots.txt`. The documents are written to files in advance, never built during
a request. The module depends on [MageOS_Seo](/docs/{{version}}/mage-os-module-seo) for the rebuild queue, the
Organization record and the FAQ sources. Its own repository is
[mage-os/module-aeo](https://github.com/mage-os/module-aeo).

## Status after installation

The module is enabled, and everything it does is off until you switch it on:

```bash
bin/magento module:status MageOS_Aeo
```

```text
MageOS_Aeo : Module is enabled
```

| Feature | Setting | Default |
|---------|---------|---------|
| `/llms.txt` | `mageos_aeo/llms_txt/enabled` | `0` |
| `/llms-full.txt` | `mageos_aeo/llms_txt/full_enabled` | `0` |
| `/llms.jsonl` | `mageos_aeo/llms_txt/jsonl_enabled` | `0` |
| AI crawler rules in `robots.txt` | `mageos_aeo/ai_robots/enabled` | `0` |

On the fresh store, all three documents returned 404. After switching them on with `bin/magento config:set` and flushing
the cache, `/llms.txt` returned 200, while `/llms-full.txt` and `/llms.jsonl` returned 503 until
`bin/magento seo:rebuild -g llms -g jsonl` had written them. A document that is switched on but not yet built answers
503, so build once after you enable them.

What the documents contain, from the test store:

| Document | Content type | Content |
|----------|--------------|---------|
| `/llms.txt` | `text/plain; charset=utf-8` | Organization name and description, base URL, locale, search URL template, the structured data in use, the first FAQs of the selected groups, key URLs and the top-level categories with product counts |
| `/llms-full.txt` | `text/plain; charset=utf-8` | The above, the list of product schema templates, all FAQs of the selected groups and the whole category tree |
| `/llms.jsonl` | `application/x-ndjson; charset=utf-8` | One JSON-LD `Product` per line (816 lines on the test store, one per product with a URL) |

The name and description come from the Organization record of MageOS_Seo (**Marketing > SEO > Organization**). Without
one, the title falls back to the store name.

The responses carry `x-magento-cache-control: max-age=300, public, s-maxage=86400` and the cache tags `MAGEOS_AEO_LLMS`,
`MAGEOS_AEO_LLMS_FULL` and `MAGEOS_AEO_LLMS_JSONL`.

## Configuration

Settings are in **Stores > Configuration**, tab **MageOS SEO**, section **AI Information & Crawlers** (`mageos_aeo`, ACL
`MageOS_Aeo::config`).

| Path | Default | Scope | Field |
|------|---------|-------|-------|
| `mageos_aeo/llms_txt/enabled` | `0` | store view | Enable /llms.txt |
| `mageos_aeo/llms_txt/full_enabled` | `0` | store view | Enable /llms-full.txt |
| `mageos_aeo/llms_txt/jsonl_enabled` | `0` | store view | Enable /llms.jsonl |
| `mageos_aeo/llms_txt/faq_groups` | `global` | store view | FAQ Groups (multiselect of the groups of every FAQ source) |
| `mageos_aeo/llms_txt/policy_pages` | empty | store view | Pages Listed in llms.txt (CMS pages) |
| `mageos_aeo/llms_txt/exclude_noindex` | `1` | store view | Leave Out NOINDEX Pages |
| `mageos_aeo/feeds/storage_dir` | empty (`var/mageos_aeo`) | default only | Storage Directory |
| `mageos_aeo/ai_robots/enabled` | `0` | default only | Append AI Crawler Directives |
| `mageos_aeo/ai_robots/disallowed` | `CCBot,Bytespider` | default only | Disallow These AI Crawlers |

The crawler list offers `GPTBot`, `ChatGPT-User`, `OAI-SearchBot`, `ClaudeBot`, `anthropic-ai`, `PerplexityBot`,
`Google-Extended`, `Applebot-Extended`, `Meta-ExternalAgent`, `Amazonbot`, `cohere-ai`, `Diffbot`, `CCBot` and
`Bytespider`. With the setting on and the default list, `robots.txt` of the test store gained:

```text
# AI crawlers (managed by MageOS_Aeo)
User-agent: CCBot
Disallow: /

User-agent: Bytespider
Disallow: /
```

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, these rules can block every crawler, including Googlebot
> ([module-aeo#25](https://github.com/mage-os/module-aeo/issues/25)). It happens when the last group in your own
> `robots.txt` has no `Allow` or `Disallow` line, for example only `Crawl-delay: 10`. Crawlers such as Googlebot then
> join that group with the `CCBot` group after it, so `Disallow: /` applies to both. A last group for one crawler, such
> as `Bingbot`, blocks only that crawler. To avoid this, end your last group with an empty `Disallow:` line, which
> allows everything.

The FAQ groups come from the FAQ sources of MageOS_Seo. With `faq_groups` set to `shipping`, the FAQs of that group
appeared in `/llms.txt` under "Frequently asked questions:" and in `/llms-full.txt`.

The feeds go to `var/mageos_aeo/store_<id>/` as `llms.txt`, `llms-full.txt` and `llms.jsonl`. A storage directory
outside `var/` is accepted only below a root that is declared in `app/etc/env.php` under `mageos_aeo` >
`feed_storage_roots`. Use it for several web servers that share a mount. The module's `docs/feeds.md` describes this and
Magento's remote storage (S3).

With the `aws-s3` driver, `storage_dir` is relative to the storage root.
Check the object keys after switching drivers. On 4.2.0 a local path of
`/tmp/rt-shared/aeo` became `docs/tmp/rt-shared/aeo/store_1/` in a test
bucket with prefix `docs`. Regenerating wrote all three files for both
views. Reading them back in chunks returned the expected byte counts.
This used a local S3 emulator with path-style addressing. Check bucket
permissions and connectivity separately on AWS.

### Check the output of each store view

On 4.2.0, an absolute `storage_dir` under an approved root outside the
installation produced `store_1/` and `store_2/`. Both had all three
files. With store codes in URLs, `/default/llms.txt` and
`/german/llms.txt` each listed the shared FAQ and the question for that
view. A policy page assigned only to the first view appeared there with
its title and meta description. The other view omitted it. The same
checks passed for `llms-full.txt`.

To check recovery, the test moved both `llms.txt` files aside and ran
a due `mageos_aeo_regenerate_feeds` job through `cron:run --group=default`.
The job finished with status `success` and recreated both files.
The test scheduled the job immediately, without waiting for 02:30.

### Content signals in `robots.txt`

**Unreleased.** On the module's `main` branch, the module can
[add a `Content-Signal` line](https://github.com/mage-os/module-aeo/pull/15) to `robots.txt`. It states how crawlers may
use the store's content, in the format of [contentsignals.org](https://contentsignals.org/). It is a request, not a
block. The settings are in the group **AI Crawler robots.txt Directives**, in the default scope only:

| Path | Default | Field |
|------|---------|-------|
| `mageos_aeo/ai_robots/content_signal_enabled` | `0` | Append Content Signals |
| `mageos_aeo/ai_robots/content_signal_search` | `yes` | Search Engines |
| `mageos_aeo/ai_robots/content_signal_ai_input` | `yes` | AI Input (for example, to ground AI answers) |
| `mageos_aeo/ai_robots/content_signal_ai_train` | `no` | AI Training |

Each signal is **Yes**, **No** or **Not Stated**, which leaves it out of the line. With **Append Content Signals** on
and the default values, a store that disallows `/checkout/` for every crawler gets:

```text
User-agent: *
Content-Signal: search=yes, ai-input=yes, ai-train=no
Disallow: /checkout/
```

- The line goes into the first `User-agent: *` group. Without one, the module adds a `User-agent: *` group with only
  that line at the end of the file.
- A crawler with a group of its own, such as `Googlebot` or a disallowed AI crawler, follows that group and doesn't see
  the signal.
- If you added a `Content-Signal` line to that group by hand, remove it first. The module doesn't replace it, and the
  two lines can contradict each other.
- Saving the settings clears the cached `robots.txt` of every store view.

### API catalog

**Unreleased.** On the module's `main` branch, the module can
[publish an API catalog](https://github.com/mage-os/module-aeo/pull/20) at `/.well-known/api-catalog`. It tells agents
and API clients where to find the REST and GraphQL APIs of a store view, in the format of
[RFC 9727](https://www.rfc-editor.org/rfc/rfc9727). The setting is in the group **API Catalog**:

| Path | Default | Scope | Field |
|------|---------|-------|-------|
| `mageos_aeo/api_catalog/enabled` | `0` | store view | Publish /.well-known/api-catalog |

For a store view with the code `default`, the catalog is served as `application/linkset+json`:

```json
{
    "linkset": [
        {
            "anchor": "https://example.com/rest/default",
            "service-desc": [
                {
                    "href": "https://example.com/rest/default/schema?services=all",
                    "type": "application/json"
                }
            ],
            "service-doc": [
                {
                    "href": "https://developer.adobe.com/commerce/webapi/rest/",
                    "type": "text/html"
                }
            ]
        },
        {
            "anchor": "https://example.com/graphql",
            "service-doc": [
                {
                    "href": "https://developer.adobe.com/commerce/webapi/graphql/",
                    "type": "text/html"
                }
            ]
        }
    ]
}
```

The home page then points to it with a response header:

```text
Link: <https://example.com/.well-known/api-catalog>; rel="api-catalog"
```

- An API is listed only while its module, `Magento_Webapi` or `Magento_GraphQl`, is enabled. With both disabled, or with
  the setting off, the path answers 404.
- A `Link` header that another module sets while the page is built, for example for preloading a font, is kept and
  merged into the same header. A module that sets the header only when the response is sent can still overwrite it.
- Changing the setting or a base URL, or saving a store view, clears the cached catalog. No manual flush is needed.

> **Note**
> Behind Varnish, the `Link` header doesn't reach the visitor, because the VCL files that ship with Mage-OS remove it
> from every response. The catalog itself works. To keep the header, delete the line `unset resp.http.Link;` in
> `vcl_deliver` of your VCL. This also lets the `Link` headers of other modules through.

## CLI commands, cron jobs and tables

The module has no command of its own. It registers the feed groups `llms` (`/llms.txt` and `/llms-full.txt`) and `jsonl`
with the `seo:rebuild` command of MageOS_Seo:

```bash
bin/magento seo:rebuild -g llms -g jsonl
```

```text
Rebuilding llms...
Rebuilding jsonl...
Done.
```

Without `-g`, every feed group is rebuilt. Without the module, `seo:rebuild --help` ends with `Feed groups: none.`

| Item | Name |
|------|------|
| Cron job | `mageos_aeo_regenerate_feeds`, group `default`, `30 2 * * *` (a nightly full rebuild) |
| Queue consumer | `mageosSeoFeedRegenerate` (from MageOS_Seo) |
| Lock | `mageos_aeo_feed_rebuild` |
| Database tables | none |

Switching a document on, changing a product, category or CMS page, and the relevant configuration queue a rebuild. The
queue consumer has to run for the files to change. The module has no web API routes.

The storefront router `mageos_aeo_llms` (sort order 15) matches the three paths. The internal URLs `mageos-aeo/llms`,
`mageos-aeo/llmsfull` and `mageos-aeo/llmsjsonl` answer with a 301 to the clean paths. The three paths are registered as
public paths of MageOS_Seo, so no session is started for them.

## How to extend it

Both extension points are `@api` interfaces in `MageOS\Aeo\Api`, and providers are collected in `di.xml`. A throwaway
module `Docs_AeoExample` with the two classes below was installed on the test store.

### Add content to `/llms.txt` and `/llms-full.txt`

`LlmsTxtSectionProviderInterface` returns one string for each document. Output that starts with `## ` becomes a section
after the built-in ones, and every item under it must be a markdown link. Any other output is added as details before
the first section. Return an empty string to add nothing.

```php
<?php

declare(strict_types=1);

namespace Docs\AeoExample\Model;

use MageOS\Aeo\Api\LlmsTxtSectionProviderInterface;

class ShippingSection implements LlmsTxtSectionProviderInterface
{
    public function getConciseSection(): string
    {
        return 'We ship within the EU in 2 to 4 working days.';
    }

    public function getFullSection(): string
    {
        return "## Shipping\n\n- [Shipping information](https://app.mageos-docs2.test/shipping): Rates and delivery times";
    }
}
```

### Add lines to `/llms.jsonl`

`JsonlLineProviderInterface` appends whole JSON-LD nodes of any `@type` after the product lines. It can't change the
product lines.

```php
<?php

declare(strict_types=1);

namespace Docs\AeoExample\Model;

use MageOS\Aeo\Api\JsonlLineProviderInterface;

class ExtraLines implements JsonlLineProviderInterface
{
    public function getAdditionalLines(int $storeId): array
    {
        return [
            [
                '@context' => 'https://schema.org',
                '@type' => 'LocalBusiness',
                'name' => 'Studio A',
                'url' => 'https://example.com/studio-a',
            ],
        ];
    }
}
```

### Register both in `di.xml`

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="MageOS\Aeo\Model\LlmsTxt\LlmsTxtBuilder">
        <arguments>
            <argument name="sectionProviders" xsi:type="array">
                <item name="docs_shipping" xsi:type="object">Docs\AeoExample\Model\ShippingSection</item>
            </argument>
        </arguments>
    </type>
    <type name="MageOS\Aeo\Model\LlmsJsonl\JsonlBuilder">
        <arguments>
            <argument name="lineProviders" xsi:type="array">
                <item name="docs_lines" xsi:type="object">Docs\AeoExample\Model\ExtraLines</item>
            </argument>
        </arguments>
    </type>
</config>
```

The module's `module.xml` lists `MageOS_Aeo` in its `<sequence>`. After `module:enable`, `setup:upgrade`, `cache:flush`
and `bin/magento seo:rebuild -g llms -g jsonl`:

- `/llms.txt` had the sentence "We ship within the EU in 2 to 4 working days." before `## Key URLs`, and
  `/llms-full.txt` had a `## Shipping` section with the link.
- `/llms.jsonl` had 817 lines, the last one the `LocalBusiness` node.

Sections appear in the order of registration. The files only change after a rebuild.

### Other extension points

- **FAQs:** register a `MageOS\Seo\Api\FaqSourceProviderInterface` in the FAQ source pool and its groups can be chosen
  under **FAQ Groups**. See [MageOS_Faq](/docs/{{version}}/mage-os-module-faq).
- **A custom rebuild group:** see the rebuild queue in [MageOS_Seo](/docs/{{version}}/mage-os-module-seo).
- **ACL:** the section is `MageOS_Aeo::config`, in the role editor under Stores > Settings > Configuration.

## Luma and Hyvä

The module has no templates, layout or JavaScript. The documents are plain text and JSON files that the storefront
router returns, and `robots.txt` is changed by a plugin. It is independent of the theme. It was run on Luma.

## Turn it off or remove it

No setting needs to change for a switch-off, and no table is involved. Either set the four enable settings to `0`, or
disable the module:

```bash
bin/magento module:disable MageOS_Aeo
bin/magento setup:upgrade
bin/magento cache:flush
```

On the test store, after that `/llms.txt` and `/llms.jsonl` returned 404, the AI crawler rules were gone from
`robots.txt`, and `seo:rebuild --help` listed `Feed groups: none`. The files in `var/mageos_aeo/` stayed on disk, and
the settings stayed in `core_config_data`. Enabling the module again served the old files at once. If retiring this
feature, remove the generated files in `var/mageos_aeo/` after disabling it.

## Known problems

- **The AI crawler rules can block every crawler.** See the warning and its workaround under
  [Configuration](#content-configuration).
- **503 before the first build.** A document that was just switched on answers 503 until the queue consumer or
  `seo:rebuild` has written it.
- **Stale files with the module disabled.** The generated files aren't removed when you disable the module.
