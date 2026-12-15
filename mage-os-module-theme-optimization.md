---
description: MageOS_ThemeOptimization adds speculative loading, view transitions and bfcache support to the storefront. Settings, extension points, Hyvä behavior.
keywords: Mage-OS, MageOS_ThemeOptimization, speculation rules, prefetch, prerender, view transitions, bfcache, back/forward cache, Core Web Vitals
---

# Theme Optimization module

[TOC]

`MageOS_ThemeOptimization` (`mage-os/module-theme-optimization`) adds three browser features to the storefront. It has
no CLI commands, cron jobs or database tables, and it declares no events, web API routes or ACL resources. Everything it
does is configuration, three layout blocks and one plugin.

| Feature | What it does |
|---------|--------------|
| Speculative loading | Prints a `<script type="speculationrules">` block so supporting browsers prefetch or prerender internal links before the click. |
| View transitions | Prints `@view-transition { navigation: auto; }` so supporting browsers animate the change between two pages of the store. |
| Back/forward cache (bfcache) | Removes `no-store` from the `Cache-Control` header of cacheable pages so the browser may keep them in memory, and prints a script that refreshes the customer data when such a page is restored. |

The browser decides what to do with these hints. Browsers without support ignore them.

## Is it active after installation?

Yes. The module is enabled in a fresh Mage-OS 4.1.0 installation:

```bash
bin/magento module:status MageOS_ThemeOptimization
```

```text
MageOS_ThemeOptimization : Module is enabled
```

All three features are on by default (`config.xml`), so a fresh storefront already contains the speculation rules, the
view transition style and the bfcache script. The bfcache header change applies only to the built-in full page cache
(see [Back/forward cache and Varnish](#content-backforward-cache-and-varnish)).

## Configuration

Admin path: **Stores > Configuration > Advanced > System**, groups **Back/Forward Cache**, **Speculative Loading** and
**View Transitions** (section `system`). All fields can be set per default, website and store view, except where noted.
Reset the fields to their defaults with **Use system value**.

| Field | Config path (below `system/`) | Default |
|-------|------|---------|
| Enable Speculation Rules | `speculation_rules/enable` | `1` |
| Mode | `speculation_rules/mode` (`prefetch` or `prerender`) | `prefetch` |
| Eagerness | `speculation_rules/eagerness` (`conservative`, `moderate`, `eager`) | `moderate` |
| Exclude URL Patterns | `speculation_rules/exclude_paths`, one per line | `customer`, `login`, `logout`, `auth`, `cart`, `checkout`, `search`, `download`, `redirect`, `rewrite`, `store`, `productalert` |
| Exclude File Extensions | `speculation_rules/exclude_extensions`, comma-separated | `pdf,zip` |
| Exclude Selectors | `speculation_rules/exclude_selectors`, one per line | `.do-not-prerender` |
| Enable View Transitions | `view_transitions/enable` | `1` |
| Enable View Transitions for Admin | `view_transitions/enable_admin` (default scope only) | `1` |
| Apply on Back/Forward | `view_transitions/enable_for_bfcache` | `1` |
| Enable Back/Forward Cache | `bfcache/general/enable` | `1` |
| Update Mini Cart on User Interaction | `bfcache/general/enable_user_interaction_reload_minicart` | `1` |
| Auto Close Menu | `bfcache/general/auto_close_menu_mobile` | `1` |
| Exclude URLs | `bfcache/scope/exclude_url_patterns`, one per line | empty |

The fields were checked in the Admin: the section lists exactly these groups and shows these values on a fresh store.
`Mode`, `Eagerness` and the three exclude fields appear only while **Enable Speculation Rules** is `Yes`.

What each setting changes in the HTML (checked on a Luma storefront by changing the value and reading the page):

- With the defaults the page contains one rule set for `prefetch`. The exclude patterns become a single `href_matches`
  rule such as `/*(customer|login|...|productalert)/*`, each extension becomes `*.pdf`, and each selector becomes a
  `selector_matches` rule. The module always adds exclusions for `[rel=nofollow]`, `[target=_blank]`, `[target=_parent]`
  and `[target=_top]`, and you cannot configure them.
- `Mode = prerender` and `Eagerness = eager` change the JSON to `{"prerender":[{...,"eagerness":"eager"}]}` and add a
  small script that re-initializes the customer data after the browser activates a prerendered page.
- **Enable Speculation Rules**, **Enable View Transitions** and **Enable Back/Forward Cache** set to `No` remove their
  blocks from the page (the layout uses `ifconfig` on these paths).
- **Apply on Back/Forward** set to `No` adds a `pagereveal` listener that skips the transition when the user navigates
  with the browser's back or forward button.
- **Update Mini Cart on User Interaction** is passed to the bfcache script as
  `enableUserInteractionRefreshMiniCart: false` when set to `No`, so the mini cart refreshes at once on restore.
- **Exclude URLs** keeps a URL out of bfcache. With the built-in full page cache, `category-1.html` lost `no-store`
  until the pattern `category-1` was added, after which the header had `no-store` again. The match is a case-insensitive
  substring of the request path.

The module's data patch `UpdateSpeculationRulesConfigPathPatch` moves rows from the old `dev/speculation_rules/*` paths
to `system/speculation_rules/*`. It matters only for stores that configured the feature in an earlier release.

## Back/forward cache and Varnish

The response header plugin changes headers only when Magento's built-in full page cache is in use
(`system/full_page_cache/caching_application` is `1`). With the built-in cache, a cacheable page (the home page and a
category page in the test) sent `Cache-Control: max-age=0, must-revalidate, no-cache` with the feature on and
`Cache-Control: max-age=0, must-revalidate, no-cache, no-store` with it off. Pages that are not cacheable, such as
`/customer/account/login/`, kept `no-store`.

With Varnish (`caching_application` set to `2`), check the active VCL.
On Mage-OS 4.2.0 and Varnish 7.7, the Elgentos template sent
`must-revalidate, max-age=60` with its bfcache option on and added
`no-store` with it off. See [the VCL generation steps](/docs/{{version}}/mage-os-bundled-third-party-modules).

To require revalidation on every visit, set the following header inside
**only the public response branch** of `vcl_deliver` and reload the VCL.

```vcl
set resp.http.Cache-Control = "no-cache, must-revalidate, max-age=0";
```

The home page returned this header on both a cache miss and a hit.
The login page stayed uncacheable with `no-store`. Check both responses
before rollout. The Fastly snippets in the module README were not tested.

## Extend it

The module declares no events, service contracts or `@api` interfaces.
Use a plugin for a public view model method such as
`SpeculationRules::getSpeculationRules()`. Plugins can't intercept protected
methods such as `buildRules()`. To change one, override it in a subclass.
You can also change the layout blocks and system configuration.

| Extension point | Detail |
|-----------------|--------|
| View models | `MageOS\ThemeOptimization\ViewModel\SpeculationRules`, `ViewTransitions` and `BfCache`. |
| Layout blocks (frontend `default` handle, container `before.body.end`) | `theme-optimization.speculation-rules`, `theme-optimization.bfcache.main`, `theme-optimization.view-transitions`. |
| Layout block (adminhtml `default` handle) | `theme-optimization.view-transitions`, shown when `system/view_transitions/enable_admin` is set. |
| Templates | `MageOS_ThemeOptimization::speculation-rules.phtml`, `bfcache/handler.phtml`, `view-transitions.phtml` (the last is in `view/base`, so it serves the storefront and the Admin). |
| Plugin | `Magento\Framework\App\Response\Http` in `etc/frontend/di.xml`, named `theme_optimization_bfcache_response_header_plugin`. |

### Add your own speculation rules

`SpeculationRules::getSpeculationRules()` returns the array that is printed as JSON. An after plugin can add rule sets.
This one prerenders every link that has the class `prerender-me` right away:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Plugin;

use MageOS\ThemeOptimization\ViewModel\SpeculationRules;

class SpeculationRulesPlugin
{
    /**
     * Prerender links marked with the class "prerender-me" as soon as the page loads.
     *
     * @param array<string, array<int, array<string, mixed>>> $result
     * @return array<string, array<int, array<string, mixed>>>
     */
    public function afterGetSpeculationRules(SpeculationRules $subject, array $result): array
    {
        $result['prerender'][] = [
            'source' => 'document',
            'where' => ['selector_matches' => '.prerender-me'],
            'eagerness' => 'immediate',
        ];

        return $result;
    }
}
```

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="MageOS\ThemeOptimization\ViewModel\SpeculationRules">
        <plugin name="vendor_module_speculation_rules" type="Vendor\Module\Plugin\SpeculationRulesPlugin"/>
    </type>
</config>
```

After `rm -rf generated/code/Vendor generated/metadata/*` and `bin/magento cache:flush`, the page contained the original
`prefetch` rule set and this second entry at the end of the JSON:

```json
"prerender":[{"source":"document","where":{"selector_matches":".prerender-me"},"eagerness":"immediate"}]
```

### Remove a feature on some pages

Each feature is a named block, so layout XML can remove it for a handle. This file removes the view transitions on the
home page only (`cms_index_index`). On the test store the home page had no `@view-transition` rule afterwards and a
category page still had it:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceBlock name="theme-optimization.view-transitions" remove="true"/>
    </body>
</page>
```

Save it as `view/frontend/layout/cms_index_index.xml` in your module and declare `MageOS_ThemeOptimization` in the
`sequence` of your `module.xml`, so your layout is merged after the module's.

## Luma and Hyvä

- **Luma.** Everything above was run on the Luma theme. The bfcache script uses `Magento_Customer/js/customer-data`
  (RequireJS) to refresh the [customer sections](/docs/{{version}}/private-content-on-luma).
- **Hyvä.** The module ships `view/frontend/layout/default_hyva.xml`, loaded for Hyvä themes, which removes the blocks
  `theme-optimization.bfcache.main` and `theme-optimization.view-transitions`. The CHANGELOG (2.4.0) gives the reason:
  Hyvä Default Theme 1.4 handles bfcache restores and includes view transitions itself. The speculation rules stay on
  Hyvä, and the prerender script dispatches the `reload-customer-section-data` event instead of using RequireJS. The
  bfcache header plugin still runs. The theme check looks for a theme code that starts with `Hyva/` in the theme chain.
  On Mage-OS 4.1.0 with Hyvä 1.5.7 the product page included speculation rules and omitted the Luma handler.
  The [Hyvä cart drawer](/docs/{{version}}/hyva-alpine-components#content-when-a-customer-goes-back) requests fresh
  section data when the browser restores the page.

## Turn it off or remove it

Use the settings to turn off one feature per scope, or disable the module:

```bash
bin/magento module:disable MageOS_ThemeOptimization
bin/magento setup:upgrade
bin/magento cache:flush
```

With the module disabled the home page had no `speculationrules` script, no `@view-transition` rule and no
`BFCacheHandler`, and `setup:upgrade` completed. The module has no tables, so nothing is dropped, and the saved settings
stay in `core_config_data`. A module with `MageOS_ThemeOptimization` in its `sequence` and a plugin on its view model
kept working with the module disabled. Enabling the module and running `setup:upgrade` restored the features.

## Known problems

- With Varnish in front, this module cannot change the headers sent by
  Varnish. Check the public and private responses separately.
- Prerendering runs page JavaScript before the visit. Analytics and tag manager scripts can count visits that never
  happen. The field comment in the Admin warns about this.
