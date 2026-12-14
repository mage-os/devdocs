---
description: theme.xml reference for Mage-OS. Title, parent and preview image of a theme, and how later changes to them reach the theme table.
keywords: Mage-OS, theme.xml, theme title, parent theme, preview image, theme table, theme registration
---

# theme.xml

[TOC]

`theme.xml` sits in the root of every theme, next to `registration.php`. It gives the theme a title, names its parent
and points to a preview image. How to create a theme around it is in
[Theme development](/docs/{{version}}/theme-development); this page lists the elements and what Mage-OS does with them.

Everything on this page was run on Mage-OS 4.0.0. Mage-OS 4.1.0 and 4.2.0 don't change the code involved.

## Location and schema

- Path: `app/design/<area>/<Vendor>/<theme>/theme.xml`, or the root of a theme package in `vendor/`.
- Schema: `urn:magento:framework:Config/etc/theme.xsd`, read by `Magento\Framework\Config\Theme`.
- There is no merging: each theme has one file.

## Elements

The root `<theme>` holds these children in this order:

| Element | Required | Description |
|---------|----------|-------------|
| `title` | Yes | The name in the Admin, for example in **Content > Design > Themes**. It must contain a character that isn't white space. |
| `parent` | No | The parent theme, `<Vendor>/<theme>`, for example `Magento/luma`. A short name without a vendor (`luma_child`) is taken from the theme's own vendor directory. Without a parent, the theme falls back to module files only. |
| `media/preview_image` | No | A path relative to the theme directory, for example `media/preview.jpg`. The file must exist, or `setup:upgrade` stops. Its `order` attribute is allowed by the schema but isn't read. |

Example from a theme `Vendor/second`:

```xml
<?xml version="1.0"?>
<theme xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xsi:noNamespaceSchemaLocation="urn:magento:framework:Config/etc/theme.xsd">
    <title>Vendor Second</title>
    <parent>luma_child</parent>
    <media>
        <preview_image>media/preview.jpg</preview_image>
    </media>
</theme>
```

After `bin/magento setup:upgrade`, the `theme` table had a new row `Vendor/second` whose `parent_id` was the ID of
`Vendor/luma_child`. The preview was copied to `pub/media/theme/preview/preview_image_<hash>.jpeg`, and the row
stores that file name.

## Registration and later changes

`bin/magento setup:upgrade` registers new themes through `Magento\Theme\Model\Theme\Registration`. It writes one row
per theme to the `theme` table: `theme_path`, `theme_title`, `parent_id`, `preview_image`, `area` and `type`.
Storefront and Admin then read the theme from that row, not from `theme.xml`.

`setup:upgrade` registers new themes only: a theme that already has a row is skipped. On the test store,
`Vendor/luma_child` (parent `Magento/luma`) got a new title and `<parent>Magento/blank</parent>` in its `theme.xml`.
After `setup:upgrade` and `cache:flush`, the row still had the old title and the Luma parent, and `images/logo.svg`
still came from `vendor/mage-os/theme-frontend-luma/web/images/logo.svg`.

In default and developer mode, the next request to any Admin page copies a changed title and parent from `theme.xml` to
the row (the plugin `Magento\Theme\Model\Theme\Plugin\Registration`). On the test store, one request to the Admin
sign-in page updated both. In production mode nothing copies them, so update the row there:

```sql
UPDATE theme t
JOIN theme p ON p.theme_path = 'Magento/blank' AND p.area = 'frontend'
SET t.parent_id = p.theme_id, t.theme_title = 'Vendor Luma Child (renamed)'
WHERE t.theme_path = 'Vendor/luma_child' AND t.area = 'frontend';
```

When the row has changed, run `bin/magento cache:flush`, delete `pub/static/frontend/<Vendor>/<theme>` and
`var/view_preprocessed/pub/static/frontend/<Vendor>/<theme>`, and in production mode deploy the static files again.
After the update, the same `logo.svg` came from `vendor/mage-os/theme-frontend-blank/web/images/logo.svg`.

Update the row rather than deleting it: the theme setting `design/theme/theme_id` in `core_config_data` stores the
theme's ID.

According to the code, when a theme's files are gone, `setup:upgrade` changes its row from type `0` (physical) to `1`
(virtual) instead of deleting it.
