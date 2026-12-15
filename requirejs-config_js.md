---
description: requirejs-config.js reference for Mage-OS. Where the files live, the order in which modules and themes are merged, and which value wins.
keywords: Mage-OS, requirejs-config.js, RequireJS, map, paths, mixins, merge order, Luma, theme
---

# requirejs-config.js

[TOC]

`requirejs-config.js` adds RequireJS configuration for Luma-based storefronts and the Admin: aliases, paths, shims,
modules loaded on every page, and mixins. Mage-OS collects every file of the enabled modules and of the current theme
and its parents into one generated `requirejs-config.js` per area, theme and locale. What each key does, with
examples, is in [JavaScript in Luma themes](/docs/{{version}}/javascript-in-luma-themes); this page covers the files,
the merge order and which value wins.

Hyvä themes don't load RequireJS on the storefront, so these files have no effect there.

Everything on this page was run on Mage-OS 4.0.0. Mage-OS 4.1.0 and 4.2.0 don't change the code involved.

## Locations

| File | Applies to |
|------|------------|
| `<module>/view/base/requirejs-config.js` | Storefront and Admin |
| `<module>/view/frontend/requirejs-config.js` | Storefront |
| `<module>/view/adminhtml/requirejs-config.js` | Admin |
| `<theme>/<Vendor_Module>/requirejs-config.js` | The theme and its child themes, while the module is enabled |
| `<theme>/requirejs-config.js` | The theme and its child themes |

Each file assigns a variable `config`. Mage-OS wraps each file in its own function and calls `require.config(config)`
after it:

```javascript
(function() {
// Vendor_Alpha view/base
var config = {
    map: {
        '*': {
            vendorNotice: 'Vendor_Alpha/js/notice-base'
        }
    }
};

require.config(config);
})();
```

The generated file is `pub/static/<area>/<Vendor>/<theme>/<locale>/requirejs-config.js`.
`Magento\Framework\RequireJs\Config` builds it from the files that
`Magento\Framework\RequireJs\Config\File\Collector\Aggregated` returns.

## Merge order

The files are added in this order:

1. Module files, sorted by the module order in `app/etc/config.php`, which follows `<sequence>` in
   [module.xml](/docs/{{version}}/module_xml). Within one module, `view/base` comes before the area's file. Disabled
   modules are left out.
2. For each theme, from the top parent down to the current theme: the theme's `<Vendor_Module>/requirejs-config.js`
   files in module order, then the theme's own `requirejs-config.js`.

Each block calls `require.config()` again, so:

- For the same key in `map` or `paths`, the last file wins. The current theme's own file overrides everything.
- `config.mixins` entries for the same target are added up. A later `false` turns off a mixin that an earlier file
  turned on.

## Example

Two modules (`Acme_Beta` has `Vendor_Alpha` in its `<sequence>`) and the theme `Vendor/luma_child` all map the alias
`vendorNotice`, and add or turn off mixins for `mage/validation`.

`Vendor_Alpha`, `view/base/requirejs-config.js`:

```javascript
var config = {
    map: {
        '*': {
            vendorNotice: 'Vendor_Alpha/js/notice-base'
        }
    },
    config: {
        mixins: {
            'mage/validation': {
                'Vendor_Alpha/js/validation-mixin': true
            }
        }
    }
};
```

`Vendor_Alpha`, `view/frontend/requirejs-config.js`:

```javascript
var config = {
    map: {
        '*': {
            vendorNotice: 'Vendor_Alpha/js/notice'
        }
    }
};
```

`Acme_Beta`, `view/frontend/requirejs-config.js`:

```javascript
var config = {
    map: {
        '*': {
            vendorNotice: 'Acme_Beta/js/notice'
        }
    },
    config: {
        mixins: {
            'mage/validation': {
                'Acme_Beta/js/validation-mixin': true
            }
        }
    }
};
```

Theme, `app/design/frontend/Vendor/luma_child/Acme_Beta/requirejs-config.js`:

```javascript
var config = {
    map: {
        '*': {
            vendorNotice: 'Acme_Beta/js/notice-theme'
        }
    }
};
```

Theme, `app/design/frontend/Vendor/luma_child/requirejs-config.js`:

```javascript
var config = {
    map: {
        '*': {
            vendorNotice: 'js/vendor-notice'
        }
    },
    config: {
        mixins: {
            'mage/validation': {
                'Vendor_Alpha/js/validation-mixin': false
            }
        }
    }
};
```

In the generated file the blocks appeared in the order listed above, after all core modules. In the browser, the
merged configuration was:

```javascript
require.s.contexts._.config.map['*'].vendorNotice;
// 'js/vendor-notice'

require.s.contexts._.config.config.mixins['mage/validation'];
// {
//     'Magento_Bundle/js/validation': true,
//     'Vendor_Alpha/js/validation-mixin': false,
//     'Acme_Beta/js/validation-mixin': true
// }
```

Loading `mage/validation` ran only the `Acme_Beta` mixin, and the console had no errors.

## After a change

In developer mode, the generated file is written again on page requests that the full page cache doesn't answer. On
the test store, a changed value was in the file after one uncached request, without deleting anything. Reload with the
browser cache disabled. In production mode, run `bin/magento setup:static-content:deploy`.
