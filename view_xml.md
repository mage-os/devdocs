---
description: view.xml reference for Mage-OS themes. Set catalog image sizes, define theme variables for templates and JavaScript, and exclude files from JS bundling.
keywords: Mage-OS, view.xml, theme, image sizes, catalog:images:resize, vars, getVar, media, images, exclude, JS bundling
---

# view.xml

[TOC]

A theme's `etc/view.xml` sets the sizes of catalog images, defines variables that templates and JavaScript read, and
lists files that JavaScript bundling skips. `Magento\Framework\Config\View` reads it for the active theme. It has
exactly three sections: `media`, `vars` and `exclude`. Mage-OS reads the files on every request, so a change shows right
away on pages that don't come from the full page cache; run `bin/magento cache:clean full_page` for the cached ones.
After changing image sizes, also run `bin/magento catalog:images:resize`.

## Location and merging

- Path: `app/design/<area>/<Vendor>/<theme>/etc/view.xml`, for example `app/design/frontend/Vendor/theme/etc/view.xml`.
  Modules can ship defaults in `<module>/etc/view.xml`; `Magento_Catalog`, `Magento_PageBuilder`, `Magento_Swatches` and
  `Magento_Wishlist` do.
- Mage-OS merges the module defaults, the files of the parent themes and the file of the active theme. Variables merge
  by `vars` `module` and `var` `name`, images by `images` `module` and by `image` `id` and `type` together, so repeat
  both to change an image. Your theme's file therefore only needs the entries you change.
- Schema: `urn:magento:framework:Config/etc/view.xsd`.

> **Note**
> Hyvä themes read `view.xml` the same way, but they don't inherit from Luma. The Hyvä default theme
> (`hyva-themes/magento2-default-theme`) ships its own `etc/view.xml` with the `Magento_Catalog` image ids and its own
> `gallery` variables (`loop`, `caption`, `pager`, `pagerdir`, `nav` and `maxthumbs`), which its gallery template reads.
> The Luma `gallery`, `magnifier` and `breakpoints` values of the example below don't apply to it; start a Hyvä child
> theme's `view.xml` from the Hyvä file.

## Example

A child theme of Luma that enlarges two product images, changes the gallery navigation and adds a variable for its own
module. `app/design/frontend/Vendor/theme/etc/view.xml`:

```xml
<?xml version="1.0"?>
<view xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:Config/etc/view.xsd">
    <media>
        <images module="Magento_Catalog">
            <image id="category_page_grid" type="small_image">
                <width>300</width>
                <height>375</height>
            </image>
            <image id="product_page_image_medium" type="image">
                <width>700</width>
                <height>700</height>
                <aspect_ratio>true</aspect_ratio>
                <frame>true</frame>
                <background>[255, 255, 255]</background>
            </image>
        </images>
    </media>
    <vars module="Magento_Catalog">
        <var name="gallery">
            <var name="nav">dots</var>
        </var>
    </vars>
    <vars module="Vendor_Module">
        <var name="delivery">
            <var name="max_days">3</var>
        </var>
    </vars>
</view>
```

## Reference

### view

The root element. Contains `media`, `vars` and `exclude` in any order; `vars` once per module.

### media

Contains `images` and `videos` elements.

### images and image

`images` groups image definitions by the module that reads them; it contains one or more `image` elements.

| Attribute (of `images`) | Required | Description |
|-----------|----------|-------------|
| `module` | yes | Module that reads the image ids. Catalog images belong to `Magento_Catalog`. |

| Attribute (of `image`) | Required | Description |
|-----------|----------|-------------|
| `id` | yes | Image id that code requests, for example `category_page_grid`. |
| `type` | no | Product image role whose file is used: `image`, `small_image`, `thumbnail`, `swatch_image`, `swatch_thumb`, or the code of another image attribute. |

`image` contains these optional elements, in this order:

| Element | Value | Effect |
|---------|-------|--------|
| `width`, `height` | Positive integer (pixels) | Target size. |
| `constrain` | `true`/`false` | Don't enlarge images that are smaller than the target size. |
| `aspect_ratio` | `true`/`false` | Keep the proportions of the original. |
| `frame` | `true`/`false` | Pad the image to exactly `width` × `height`. |
| `transparency` | `true`/`false` | Keep a transparent background. |
| `background` | `[R, G, B]`, for example `[255, 255, 255]` | Color of the padding. |

`Magento_Catalog` reads its image ids in `Magento\Catalog\Block\Product\ImageFactory` (behind
`$block->getImage($product, 'category_page_grid')` in product list templates),
`Magento\Catalog\Helper\Image::init($product, $imageId)`,
`Magento\Catalog\Block\Product\View\Gallery` and `catalog:images:resize`. Luma defines ids such as
`category_page_grid`, `category_page_list`, `product_base_image`, `product_page_image_medium`,
`product_page_image_large`, `mini_cart_product_thumbnail`, `cart_page_product_thumbnail` and `product_comparison_list`;
search the theme's `etc/view.xml` for the full list. An `images` element with another
`module` only has an effect if code asks that module for the id; `product_page_main_image` in `module="Magento_Theme"`,
for example, does nothing.

### videos and video

`videos` (`module` required) contains `video` elements with a required `id` and a required `type` (`play_if_base`,
`show_related` or `video_auto_restart`), and the optional boolean children `play_if_base`, `show_related` and
`video_auto_restart`.

### vars and var

`vars` groups variables by module and contains one or more `var` elements.

| Attribute (of `vars`) | Required | Description |
|-----------|----------|-------------|
| `module` | yes | Module the variables belong to; code reads them by this name. |

| Attribute (of `var`) | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Variable name, unique among its siblings. |
| `value` | no | Allowed by the schema; core themes put the value in the element text instead. |

A `var` contains either a text value or nested `var` elements. Nested names form a path: `gallery/nav` above.

### exclude and item

`exclude` contains `item` elements with files and directories that are left out of the JavaScript bundles when bundling
is enabled and static content is deployed (Luma themes only). The bundle size itself is the
`bundle_size` variable of the `Js_Bundle` module.

| Attribute (of `item`) | Required | Description |
|-----------|----------|-------------|
| `type` | yes | `file` or `directory`. |

The text is the asset path, for example `Lib::jquery/jquery.min.js` or `Magento_Ui::js/grid`.

## Read variables

In a template, `$block->getVar($name, $module)` returns the value, an array for nested variables, or
`false`. Without `$module`, the block's module is used, which works only for block classes in a
`Vendor\Module\Block\...` namespace. For a plain `Magento\Framework\View\Element\Template` block, pass the module:

```php
<?php
/** @var \Magento\Framework\View\Element\Template $block */
/** @var \Magento\Framework\Escaper $escaper */
$maxDays = (int) $block->getVar('delivery/max_days', 'Vendor_Module');
?>
<p><?= $escaper->escapeHtml(__('Delivery within %1 days', $maxDays)) ?></p>
```

In a view model or any other class, inject `Magento\Framework\View\ConfigInterface`. The view config belongs to the
active theme:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\ViewModel;

use Magento\Framework\View\ConfigInterface;
use Magento\Framework\View\Element\Block\ArgumentInterface;

class Delivery implements ArgumentInterface
{
    public function __construct(
        private readonly ConfigInterface $viewConfig
    ) {
    }

    public function getMaxDays(): int
    {
        return (int) $this->viewConfig->getViewConfig()->getVarValue('Vendor_Module', 'delivery/max_days');
    }
}
```

`Magento\Catalog\Block\Product\View\Gallery` uses the same mechanism to pass the `gallery`,
`magnifier` and `breakpoints` variables of `Magento_Catalog` to the Luma product gallery. Variables aren't CSS custom
properties; to use a value in CSS, print it from a template.

## Resize catalog images

Resized product images are created on the first request that needs them. Generate them in advance after you change sizes
or import products:

```bash
bin/magento catalog:images:resize
bin/magento catalog:images:resize --skip_hidden_images
bin/magento catalog:images:resize --async
```

The command creates every
`Magento_Catalog` image id of the themes that are assigned to a store, for all product images. `--skip_hidden_images`
skips images that are hidden on the product page.
`--async` only queues the work; the consumer `media.storage.catalog.image.resize` does the resizing
(`bin/magento queue:consumers:start media.storage.catalog.image.resize`).

The resized files are stored in `pub/media/catalog/product/cache/`, in one subdirectory per combination of image
settings, named after a hash of the settings. Every image id with its own settings adds a copy of every product image.
Files for old sizes stay there after a change: **System > Cache Management > Flush Catalog Images Cache** deletes the
whole directory, and `catalog:images:resize` then creates the current sizes again.

Products without an image show a placeholder. Upload one per image role under **Stores > Configuration > Catalog >
Catalog > Product Image Placeholders** (`catalog/placeholder/<role>_placeholder`); without it, Mage-OS uses
`Magento_Catalog::images/product/placeholder/<role>.jpg` from the theme.

## Related pages

- [Theme development](/docs/{{version}}/theme-development)
- [Layout XML](/docs/{{version}}/layout_xml)
- [Layouts, blocks and templates](/docs/{{version}}/layouts-blocks-and-templates)
- [CLI commands](/docs/{{version}}/cli-commands)
- [Performance best practices](/docs/{{version}}/performance-best-practices)
