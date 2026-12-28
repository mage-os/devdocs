---
description: view.xml reference for Mage-OS themes. Set catalog image sizes, define theme variables for templates and JavaScript, and exclude files from JS bundling.
keywords: Mage-OS, view.xml, theme, image sizes, catalog:images:resize, vars, getVar, media, images, placeholder image, alt text, exclude, JS bundling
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

Code reads image ids only from `images` elements with `module="Magento_Catalog"`: through
`Magento\Catalog\Block\Product\ImageFactory` (behind `$block->getImage($product, '<id>')` in product templates),
`Magento\Catalog\Helper\Image::init($product, '<id>')`, `Magento\Catalog\Model\Product\Image\UrlBuilder` and
`Magento\Catalog\Block\Product\View\Gallery`. `catalog:images:resize` creates every id of that module. An `images`
element with another `module` has no effect. Luma and Blank define the same ids, some with other sizes; Page Builder and
Swatches add ids in their module `view.xml`, and the Admin theme `Magento/backend` has its own. The ids that core code
requests in Mage-OS 4.2:

| Image id | `type` | Used in |
|----------|--------|---------|
| `category_page_grid`, `category_page_list` | `small_image` | Category and search result pages in grid and list mode: `Magento_Catalog::product/list.phtml`. |
| `product_page_image_small`, `product_page_image_medium`, `product_page_image_large` | `thumbnail`, `image`, `image` | Product page gallery: thumbnails, main image and full-screen image (`Magento\Catalog\Block\Product\View\Gallery`, `GalleryOptions`), and the images of configurable product options. `product_page_image_large` also gives the image URLs of the XML sitemap. |
| `product_base_image` | `image` | Open Graph image of the product page (`product/view/opengraph/general.phtml`) and the product image of the review page (`Magento_Review::view.phtml`). |
| `related_products_list`, `upsell_products_list`, `cart_cross_sell_products` | `small_image` | Related products, up-sells and cart cross-sells: `Magento_Catalog::product/list/items.phtml`. |
| `mini_cart_product_thumbnail` | `thumbnail` | Mini cart (`Magento\Checkout\CustomerData\DefaultItem`). |
| `cart_page_product_thumbnail` | `small_image` | Cart page (`Magento_Checkout::cart/item/default.phtml`). |
| `product_thumbnail_image` | `thumbnail` | Checkout order summary (`Magento\Checkout\Model\DefaultConfigProvider`), price and stock alert emails, and in the Admin the configurable product matrix. |
| `product_comparison_list`, `product_small_image` | `small_image` | Compare products page (`Magento_Catalog::product/compare/list.phtml`); `product_small_image` also in the wish list email. |
| `wishlist_thumbnail` | `small_image` | My Wish List (`Magento_Wishlist::item/column/image.phtml`). |
| `wishlist_sidebar_block` | `thumbnail` | Wish list sidebar (`Magento\Wishlist\CustomerData\Wishlist`). |
| `wishlist_small_image` | `small_image` | `Magento\Wishlist\Block\AbstractBlock::getImageUrl()`. |
| `customer_shared_wishlist` | `small_image` | Shared wish list page (`Magento_Wishlist::shared.phtml`). |
| `new_products_content_widget_grid`, `new_products_content_widget_list`, `new_products_images_only_widget` | `small_image` | Templates of the Catalog New Products List widget. `new_products_content_widget_grid` also in the Catalog Products List widget and the Page Builder product carousel. |
| `side_column_widget_product_thumbnail` | `thumbnail` | Sidebar template of the Catalog New Products List widget. |
| `recently_viewed_products_grid_content_widget`, `recently_viewed_products_list_content_widget`, `recently_viewed_products_images_names_widget`, `recently_viewed_products_images_only_widget` | `small_image` | Templates of the Recently Viewed Products widget (`Magento_Catalog` and `Magento_Reports`). |
| `recently_compared_products_grid_content_widget`, `recently_compared_products_list_content_widget`, `recently_compared_products_images_names_widget`, `recently_compared_products_images_only_widget` | `small_image` for the content templates, `thumbnail` for the others | Templates of the Recently Compared Products widget. |
| `bundled_product_customization_page` | `thumbnail` | Summary of a bundle product (`Magento_Bundle::catalog/product/view/summary.phtml`). |
| `customer_account_product_review_page` | `image` | A review in the customer account (`Magento_Review::customer/view.phtml`). |
| `gift_messages_checkout_thumbnail` | `thumbnail` | Gift message form (`Magento_GiftMessage::inline.phtml`). |
| `product_swatch_image_small`, `product_swatch_image_medium`, `product_swatch_image_large` | `thumbnail`, `image`, `image` | Gallery images of the selected swatch option (`Magento\Swatches\Helper\Data`). |
| `swatch_image`, `swatch_image_base`, `swatch_thumb`, `swatch_thumb_base` | `swatch_image`, `swatch_image`, `swatch_thumb`, `swatch_thumb` | Image swatches and their tooltips, from `Magento_Swatches`'s own `etc/view.xml`. |
| `rss_thumbnail` | `thumbnail` | RSS feeds of categories, new products, specials and wish lists. |
| `sendfriend_small_image` | `small_image` | Email to a Friend (`Magento\SendFriend\Model\SendFriend`). |
| `product_listing_thumbnail`, `product_listing_thumbnail_preview` | `thumbnail` | Admin product grid and product pickers (`Magento\Catalog\Ui\Component\Listing\Columns\Thumbnail`), from `Magento/backend`. |

Luma and Blank also define `product_page_main_image`, `product_page_main_image_default`, `product_page_more_views`,
`review_page_product_image`, `customer_account_my_tags_tag_view`, `gift_messages_checkout_small_image`,
`product_stock_alert_email_product_image` and `shared_wishlist_email`, Luma also `category_page_grid-1`, and Page
Builder `pagebuilder_page_grid`, `pagebuilder_page_list` and `pagebuilder_product_image_admin`. No code in Mage-OS 4.2
requests them, so changing them has no effect on any page, but `catalog:images:resize` still creates their files.
To add an id for your own code, see [Image ids of a module](#content-image-ids-of-a-module).

### videos and video

`videos` is still in the schema, but nothing reads it. Until 2016, `Magento_ProductVideo` set the options of the
product video player in its own `etc/view.xml`, one `video` element per option, with the option as `id`, `type` and
child element:

```xml
<videos module="Magento_ProductVideo">
    <video id="play_if_base" type="play_if_base">
        <play_if_base>1</play_if_base>
    </video>
    <video id="show_related" type="show_related">
        <show_related>0</show_related>
    </video>
    <video id="video_auto_restart" type="video_auto_restart">
        <video_auto_restart>0</video_auto_restart>
    </video>
</videos>
```

Then the file was removed, and the options became configuration values under **Stores > Configuration > Catalog >
Catalog > Product Video** (`catalog/product_video/play_if_base`, `show_related` and `video_auto_restart`).
`Magento\ProductVideo\Model\VideoExtractor` still parses a `videos` element, but the player reads only the
configuration: with `video_auto_restart` set to 1 in a `view.xml`, the product page kept `"videoAutoRestart":"0"` in
its video settings, and showed `"1"` after `bin/magento config:set catalog/product_video/video_auto_restart 1`. Remove
`videos` from old themes.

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

## Image ids of a module

A module adds an image id in its own `etc/view.xml`. Declare it under `module="Magento_Catalog"`, because the image
code reads only that module; the same id under `module="Vendor_Module"` wasn't found, and
`Magento\Catalog\Helper\Image` returned the URL of a placeholder named `.jpg`. Themes can change the size by repeating
the id, as for the core ids. `etc/view.xml`:

```xml
<?xml version="1.0"?>
<view xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:Config/etc/view.xsd">
    <media>
        <images module="Magento_Catalog">
            <image id="vendor_module_product_label" type="small_image">
                <width>120</width>
                <height>120</height>
            </image>
        </images>
    </media>
</view>
```

In a template of a product block, `$block->getImage($product, '<id>')` of
`Magento\Catalog\Block\Product\AbstractProduct` renders the `<img>` through
`Magento\Catalog\Block\Product\ImageFactory`. For the URL alone, use `Magento\Catalog\Helper\Image` in a view model.
`ViewModel/ProductImage.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\ViewModel;

use Magento\Catalog\Helper\Image as ImageHelper;
use Magento\Catalog\Model\Product;
use Magento\Framework\View\Element\Block\ArgumentInterface;

class ProductImage implements ArgumentInterface
{
    public function __construct(
        private readonly ImageHelper $imageHelper
    ) {
    }

    public function getUrl(Product $product, string $imageId): string
    {
        return $this->imageHelper->init($product, $imageId)->getUrl();
    }
}
```

`view/frontend/layout/catalog_product_view.xml` adds a product block with the view model to the product page:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="product.info.main">
            <block class="Magento\Catalog\Block\Product\View" name="vendor.module.product.label"
                   template="Vendor_Module::product/view/label.phtml" after="product.info.price">
                <arguments>
                    <argument name="product_image" xsi:type="object">Vendor\Module\ViewModel\ProductImage</argument>
                </arguments>
            </block>
        </referenceContainer>
    </body>
</page>
```

`view/frontend/templates/product/view/label.phtml`:

```php
<?php
/** @var \Magento\Catalog\Block\Product\View $block */
/** @var \Magento\Framework\Escaper $escaper */
/** @var \Vendor\Module\ViewModel\ProductImage $productImage */
$product = $block->getProduct();
$productImage = $block->getData('product_image');
?>
<div class="vendor-module-product-label">
    <?= /* @noEscape */ $block->getImage($product, 'vendor_module_product_label')->toHtml() ?>
    <a href="<?= $escaper->escapeUrl($productImage->getUrl($product, 'vendor_module_product_label')) ?>">
        <?= $escaper->escapeHtml(__('Open the label image')) ?>
    </a>
</div>
```

After `bin/magento cache:flush`, the product page in Luma showed the image at 120 × 120 pixels, and the link pointed to
the same file:

```text
<img class="product-image-photo"
     src="https://app.shop.test/media/catalog/product/cache/16359f9c8ddfa823fcb5503b1e11b7ae/c/0/c0c7c76d30bd3dcaefc96f40275bdc0a.jpg"
     loading="lazy" width="120" height="120" alt="Simple Product 1"/>
```

The file in the cache directory was 120 × 120 pixels. The first request created it; `catalog:images:resize` then
created the id's files for all product images, because it includes the module ids of `Magento_Catalog`.

## Load the first product images eagerly

In Mage-OS 4.2, Blank and Luma use `loading="lazy"` for every product image
in category and search results. On
[`main`](https://github.com/mage-os/mageos-magento2/pull/744),
`Magento_Catalog::product/list.phtml` loads the first image eagerly by
default. The browser can start fetching it before it knows which products
are visible. This change is unreleased.

To load the first three images eagerly, add this variable to the
`Magento_Catalog` group in your theme's `etc/view.xml`.

```xml
<vars module="Magento_Catalog">
    <var name="product_list_eager_images_count">3</var>
</vars>
```

Set the count to `0` to keep all images lazy. The `eager_images_count`
layout argument on a listing block takes precedence over the theme setting.
For example, to keep search results lazy and leave the category page alone,
put this in the `<body>` of your theme's
`Magento_CatalogSearch/layout/catalogsearch_result_index.xml`.

```xml
<referenceBlock name="search_result_list">
    <arguments>
        <argument name="eager_images_count" xsi:type="number">0</argument>
    </arguments>
</referenceBlock>
```

Run `bin/magento cache:clean layout block_html full_page` and check the
page source. On a category page the first three product images have
`loading="eager"` and only the first gets `fetchpriority="high"`. The
remaining images and all search results have `loading="lazy"`.

If your theme overrides `product/list.phtml`, check that it passes the
attributes to `getImage()`. An image template override should emit
`loading` only once.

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

### Placeholders on the Luma product page

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, the Luma page of a product without images has an empty image `src` and an empty
> `<link itemprop="image">`, so shoppers see a broken image until the gallery has loaded. The placeholder in the loaded
> gallery has no `alt` text ([mageos-magento2#591](https://github.com/mage-os/mageos-magento2/issues/591)). The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/596) is unreleased.

With the fix, `src` and `<link itemprop="image">` contain the URL of the `image` placeholder, and the product name is
the `alt` text in the gallery. A theme that sets `gallery/caption` of `Magento_Catalog` to `true` also shows the product
name below the placeholder. The variable is `false` in Blank and Luma. The Hyvä default theme has its own gallery
template and looks the same with and without the fix.

To backport the fix, create a patch for `mage-os/module-catalog` from a clone of `mage-os/mageos-magento2` next to your
project. Run these commands from the project root:

```bash
mkdir -p patches
git -C ../mageos-magento2 diff --relative=app/code/Magento/Catalog \
    'bb0a4a5f978^1' bb0a4a5f978 -- '*/View/Gallery.php' '*/ViewModel/Product/Gallery.php' \
    ':!*/Test/*' > patches/gallery-placeholder.patch
```

[Apply the patch with Composer](/docs/{{version}}/recommended-development-workflows#content-patch-code-in-vendor) and
run `bin/magento cache:flush`. The page source of a product without images then contains the placeholder URL:

```text
<link itemprop="image" href="https://app.shop.test/static/version1797950499/frontend/Magento/luma/en_US/Magento_Catalog/images/product/placeholder/image.jpg">
```

### Alt text of configurable variant images

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, the gallery image has no `alt` text after a shopper selects a configurable variant whose
> image has no label ([mageos-magento2#597](https://github.com/mage-os/mageos-magento2/issues/597)). Fill in the
> **Alt Text** of the variant's images in the Admin. The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/598) is unreleased.

With the fix, the variant's name is the `alt` text of its images without a label. Images with a label keep theirs. Blank
and Luma don't show the name on the page, because their `gallery/caption` is `false`.

The Hyvä default theme sets `gallery/caption` to `1` (checked in 1.5.5 and 1.5.7). With the fix, shoppers also see the
variant's name on these images. To hide the text and keep the `alt` text, set the variable to `0` in your child theme's
`etc/view.xml`:

```xml
<?xml version="1.0"?>
<view xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:Config/etc/view.xsd">
    <vars module="Magento_Catalog">
        <var name="gallery">
            <var name="caption">0</var>
        </var>
    </vars>
</view>
```

To backport the fix, create a patch for `mage-os/module-configurable-product` from the same clone and apply it with
Composer as above:

```bash
mkdir -p patches
git -C ../mageos-magento2 diff --relative=app/code/Magento/ConfigurableProduct \
    '80098c6b065^1' 80098c6b065 -- '*/View/Type/Configurable.php' > patches/variant-image-alt.patch
```

After you select a variant on the product page, the active `img.fotorama__img` in Luma has the variant's name as `alt`.

## Related pages

- [Theme development](/docs/{{version}}/theme-development)
- [Layout XML](/docs/{{version}}/layout_xml)
- [Layouts, blocks and templates](/docs/{{version}}/layouts-blocks-and-templates)
- [CLI commands](/docs/{{version}}/cli-commands)
- [Performance best practices](/docs/{{version}}/performance-best-practices)
