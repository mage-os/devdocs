---
description: How Mage-OS builds storefront pages from layout XML, handles, blocks, templates and view models, and how blocks work with the cache.
keywords: Mage-OS layout XML, layout handle, addHandle, addPageLayoutHandles, container, block, template, phtml, view model, ArgumentInterface, escaper, page_configuration.xsd, cacheable, ttl, getIdentities
---

# Layouts, blocks and templates

[TOC]

Every storefront page is assembled from layout XML. The layout places containers and blocks on the page,
blocks render `.phtml` templates, and view models give templates their data. This works the same in Luma and Hyvä
themes; the last section of this page says what differs.

The examples on this page were run on Mage-OS 4.0.0 in developer mode, with Luma and Varnish as the full page cache.
Mage-OS 4.1.0 and 4.2.0 don't change the layout, block and page cache code they use.

## Layout files and handles

Layout files are named after a *handle*. Mage-OS loads the handles of the current request and merges every file
with that name from all modules and the active theme chain:

| Handle | Applies to |
|--------|-----------|
| `default` | every page |
| `cms_index_index` | the home page |
| `catalog_product_view` | product pages |
| `<route>_<controller>_<action>` | the page of that controller action, for example `checkout_cart_index` |

A module keeps its layout files in `view/frontend/layout/`; a theme keeps them in `<Vendor_Module>/layout/`.
Each file is a `<page>` element validated by `page_configuration.xsd`. This is
`view/frontend/layout/vendor_module_story_index.xml`, for the page of the controller
`Vendor\Module\Controller\Story\Index` with the route ID `vendor_module`:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      layout="1column"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <head>
        <title>Our story</title>
    </head>
    <body>
        <referenceBlock name="breadcrumbs" remove="true"/>
    </body>
</page>
```

The optional `layout` attribute sets the page layout (columns). `<head>` adds assets and meta data, `<body>`
changes the page structure. The [Layout XML](/docs/{{version}}/layout_xml) page lists every instruction, the page
layouts and where they're defined, the page-specific handles such as `catalog_product_view_id_<id>`, and
`<update handle="..."/>`.

### Add a handle in a controller

A controller can add handles to the page it returns, so that a layout file applies to some of its pages only.
`Controller/Story/Index.php` adds a handle that several story pages share, and one for each story type. The route's
front name is `vendor`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Controller\Story;

use Magento\Framework\App\Action\HttpGetActionInterface;
use Magento\Framework\App\RequestInterface;
use Magento\Framework\View\Result\Page;
use Magento\Framework\View\Result\PageFactory;

class Index implements HttpGetActionInterface
{
    private const TYPES = ['text', 'video'];

    public function __construct(
        private readonly PageFactory $pageFactory,
        private readonly RequestInterface $request
    ) {
    }

    public function execute(): Page
    {
        $page = $this->pageFactory->create();
        $page->addHandle('vendor_module_story_common');

        $type = (string)$this->request->getParam('type');
        if (in_array($type, self::TYPES, true)) {
            $page->addPageLayoutHandles(['type' => $type], null, false);
        }

        return $page;
    }
}
```

- `addHandle()` adds the handle as it is.
- `addPageLayoutHandles(['type' => $type])` adds the action's handle with `_type_<value>` appended, here
  `vendor_module_story_index_type_video`. Core builds `catalog_product_view_type_simple` the same way.
- The third argument, `false`, marks the handle as one that many pages share. With the default `true`, it counts as
  page-specific, like `catalog_product_view_id_<id>`: the full page cache leaves it out of ESI requests, and it must not
  contain blocks with a `ttl` (see [Blocks and the cache](#content-blocks-and-the-cache)).

`view/frontend/layout/vendor_module_story_index_type_video.xml` adds a block to video stories only:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="content">
            <block name="vendor.story.video" template="Vendor_Module::story/video.phtml" before="-"/>
        </referenceContainer>
    </body>
</page>
```

`view/frontend/layout/vendor_module_story_common.xml` adds a block `vendor.story.newsletter` the same way. After
`bin/magento cache:clean layout full_page`, `/vendor/story/index/type/video` showed both blocks and had these
handles, in this order; `/vendor/story` and `/vendor/story/index/type/audio` showed the newsletter block only:

```text
default vendor_module_story_index vendor_module_story_common vendor_module_story_index_type_video
```

Add handles before anything reads the layout. With a `$page->getLayout()->getBlock('page.main.title')` call before
`addHandle()`, the layout was already built, and neither added handle was loaded.

## Containers and blocks

The body of a page is a tree of two element types:

- A **container** has no PHP class and no template. It renders its children in order, optionally wrapped in an
  HTML element. `htmlTag`, `htmlClass`, `htmlId` and `label` exist only on containers. Examples: `content`,
  `sidebar.main`, `footer`.
- A **block** is a PHP object that produces HTML, usually by rendering a template. Its class defaults to
  `Magento\Framework\View\Element\Template`. Examples: `logo`, `breadcrumbs`.

You add new elements with `<block>` and `<container>`, and change existing ones with `<referenceBlock>` and
`<referenceContainer>`. `view/frontend/layout/default.xml`, which applies to every page:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="content">
            <container name="vendor.promo" htmlTag="section" htmlClass="vendor-promo" before="-">
                <block class="Magento\Framework\View\Element\Template"
                       name="vendor.promo.banner"
                       template="Vendor_Module::promo/banner.phtml"/>
            </container>
        </referenceContainer>
        <referenceBlock name="report.bugs" remove="true"/>
    </body>
</page>
```

- `before` and `after` take a sibling's name; `-` means first (`before="-"`) or last (`after="-"`).
- `<move element="..." destination="..."/>` puts an existing element into another parent.
- On `referenceBlock` and `referenceContainer`, `remove="true"` removes the element; `display="false"` hides it
  but keeps it in the structure.
- `ifconfig="section/group/field"` on a block renders it only when that config flag is set.

> **Warning**
> `cacheable="false"` on a single block makes the whole page uncacheable for the full page cache. See
> [Blocks and the cache](#content-blocks-and-the-cache) for what to do instead.

## Templates

A template is a `.phtml` file in the module's `view/frontend/templates/` directory (or in the theme's
`<Vendor_Module>/templates/`). Layout refers to it as `Vendor_Module::path/to/file.phtml`. Mage-OS makes four
variables available in every template:

- `$block`: the block that renders the template.
- `$escaper`: `Magento\Framework\Escaper`.
- `$secureRenderer`: `Magento\Framework\View\Helper\SecureHtmlRenderer`, for `<script>` and `<style>` tags.
- `$localeFormatter`: `Magento\Framework\Locale\LocaleFormatter`, which formats numbers for the store's locale
  (`formatNumber()`).

Escape every value you print, using the method that matches the context:

| Context | Method |
|---------|--------|
| HTML text | `$escaper->escapeHtml($value)` |
| HTML attribute | `$escaper->escapeHtmlAttr($value)` |
| URL in `href` or `src` | `$escaper->escapeUrl($url)` |
| String inside JavaScript | `$escaper->escapeJs($value)` |

Mark output that is already safe HTML (for example a rendered child block) with `/* @noEscape */` so the coding
standard knows it is intentional. Translate texts with `__('Text')`.

### Child blocks

A container renders its children by itself; a block doesn't. When layout XML puts a `<block>` inside another
`<block>`, the parent's template decides where the child appears:

- `$block->getChildHtml('alias')` renders one child. The alias is the child's `as` attribute, or its name if it has
  none.
- `$block->getChildHtml()` without an argument renders all children in their layout order.
- `$block->getChildBlock('alias')` returns the child block object, and `getChildNames()` the names of all children.

A child that the parent's template never asks for isn't rendered. To render a list of blocks without a template of
your own, use the block class `Magento\Framework\View\Element\Text\ListText`, which outputs all its children.

```text diagram=child-rendering
Layout tree                         Storefront
Container → promo banner            Banner visible
Block     → promo banner
  without getChildHtml()            Banner missing
  with    getChildHtml()            Banner visible
```

To find the block and template behind a part of a page, turn on the template hints described in
[Getting started with Mage-OS development](/docs/{{version}}/getting-started-with-mage-os-development#content-debug).

## View models

Templates should not contain logic, and you rarely need your own block class. Put the logic in a view model
instead: a plain class that implements `Magento\Framework\View\Element\Block\ArgumentInterface`. It gets its
dependencies through the constructor, and layout XML passes it to a standard `Template` block as an
`xsi:type="object"` argument. Unlike custom blocks, view models don't depend on the block constructor, so they
survive upgrades and are easy to test. Hyvä templates use view models the same way.

### Example: newest products on the home page

`ViewModel/NewProducts.php` loads the newest enabled, visible products of the current store, and returns the cache
tags of the list:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\ViewModel;

use Magento\Catalog\Api\Data\ProductInterface;
use Magento\Catalog\Block\Product\NewProduct;
use Magento\Catalog\Model\Product;
use Magento\Catalog\Model\Product\Attribute\Source\Status;
use Magento\Catalog\Model\Product\Visibility;
use Magento\Catalog\Model\ResourceModel\Product\CollectionFactory;
use Magento\Framework\View\Element\Block\ArgumentInterface;
use Magento\Store\Model\StoreManagerInterface;

class NewProducts implements ArgumentInterface
{
    /**
     * @var ProductInterface[][]
     */
    private array $products = [];

    public function __construct(
        private readonly CollectionFactory $collectionFactory,
        private readonly Visibility $visibility,
        private readonly StoreManagerInterface $storeManager,
    ) {
    }

    /**
     * @return ProductInterface[]
     */
    public function getProducts(int $limit = 5): array
    {
        if (!isset($this->products[$limit])) {
            $collection = $this->collectionFactory->create();
            $collection->addStoreFilter($this->storeManager->getStore())
                ->addAttributeToSelect('name')
                ->addAttributeToFilter('status', Status::STATUS_ENABLED)
                ->setVisibility($this->visibility->getVisibleInCatalogIds())
                ->addUrlRewrite()
                ->addAttributeToSort('created_at', 'DESC')
                ->setPageSize($limit)
                ->setCurPage(1);
            $this->products[$limit] = $collection->getItems();
        }

        return $this->products[$limit];
    }

    /**
     * @return string[]
     */
    public function getIdentities(int $limit = 5): array
    {
        $identities = [NewProduct::CACHE_TAG];
        foreach ($this->getProducts($limit) as $product) {
            $identities[] = Product::CACHE_TAG . '_' . $product->getId();
        }

        return $identities;
    }
}
```

Only blocks add cache tags to a page, so the example needs a small block class that passes on the view model's tags.
`Block/NewProducts.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Block;

use Magento\Framework\DataObject\IdentityInterface;
use Magento\Framework\View\Element\Template;
use Vendor\Module\ViewModel\NewProducts as NewProductsViewModel;

class NewProducts extends Template implements IdentityInterface
{
    public function getIdentities(): array
    {
        /** @var NewProductsViewModel $viewModel */
        $viewModel = $this->getData('view_model');

        return $viewModel->getIdentities();
    }
}
```

`view/frontend/layout/cms_index_index.xml` adds the block to the home page and hands it the view model and a title:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="content">
            <block class="Vendor\Module\Block\NewProducts"
                   name="vendor.new.products"
                   template="Vendor_Module::product/new-products.phtml"
                   after="-">
                <arguments>
                    <argument name="view_model" xsi:type="object">Vendor\Module\ViewModel\NewProducts</argument>
                    <argument name="title" xsi:type="string" translate="true">New in our shop</argument>
                </arguments>
            </block>
        </referenceContainer>
    </body>
</page>
```

`view/frontend/templates/product/new-products.phtml` reads both arguments with `getData()` and escapes everything
it prints:

```php
<?php
/**
 * @var \Magento\Framework\View\Element\Template $block
 * @var \Magento\Framework\Escaper $escaper
 * @var \Vendor\Module\ViewModel\NewProducts $viewModel
 */
$viewModel = $block->getData('view_model');
$products = $viewModel->getProducts();
if (!$products) {
    return;
}
?>
<div class="block vendor-new-products">
    <h2><?= $escaper->escapeHtml($block->getData('title')) ?></h2>
    <ul>
        <?php foreach ($products as $product): ?>
            <li>
                <a href="<?= $escaper->escapeUrl($product->getProductUrl()) ?>">
                    <?= $escaper->escapeHtml($product->getName()) ?>
                </a>
            </li>
        <?php endforeach; ?>
    </ul>
</div>
```

Run `bin/magento cache:flush` after adding or changing layout files and templates.

Some things to keep in mind with this example:

- Don't print `$product->getPrice()`. It ignores special prices, catalog price rules, tax and currency. Catalog
  lists render prices through the pricing framework; see `getProductPrice()` in
  `Magento\Catalog\Block\Product\ListProduct` and its use in `Magento_Catalog::product/list.phtml`.
- The full page cache stores the block's HTML together with the home page. `getIdentities()` puts `cat_p_new` and
  the tag of every listed product on the page, for example `cat_p_new,cat_p_1211,cat_p_1210,...` in `X-Magento-Tags`.
  Renaming a listed product in the Admin purges its `cat_p_<id>` tag, and creating an enabled product purges
  `cat_p_new`, so the page was rendered again in both cases, with Varnish and with the built-in cache. Without
  identities, the page kept showing the old list. The general `cat_p` tag doesn't help: Admin saves don't purge it,
  only full reindexes do. A product that is created disabled and enabled later doesn't purge `cat_p_new`, so it
  appears once the page expires. See
  [Purge pages by tag](/docs/{{version}}/cache-management#content-purge-pages-by-tag).

## Custom block classes

A block class of your own (extending `Magento\Framework\View\Element\Template`) is only worth it when you need
block behavior: cache tags for the full page cache (`getIdentities()`, as in the example above), a key for the block's
own HTML cache (`getCacheKeyInfo()`), or a block that implements `Magento\Widget\Block\BlockInterface` for
[widgets](/docs/{{version}}/widgets). For data, use a view model.

## Blocks and the cache

The full page cache stores whole pages, and the `block_html` cache stores the HTML of single blocks. Layout XML
controls three things:

- **`cacheable="false"`** on a block keeps every page that contains it out of the full page cache. Only blocks that are
  still in the layout count: removing the block with `<referenceBlock name="..." remove="true"/>` made the page
  cacheable again, hiding it with `display="false"` didn't. Load customer-specific data in the browser instead, as a
  [customer section](/docs/{{version}}/private-content-on-luma) on Luma or with
  [section data on Hyvä](/docs/{{version}}/hyva-alpine-components#content-read-customer-section-data).
- **`ttl="<seconds>"`** on a block gives it its own lifetime under Varnish: Mage-OS renders it as an ESI include that
  Varnish caches separately, as Luma does with the main menu (`catalog.topnav`, `ttl="3600"`). The built-in cache
  ignores it. A block with a `ttl` in a page-specific handle, such as `cms_index_index_id_home`, made the page fail
  with a `LogicException`.
- **The `cache_lifetime` argument** keeps the block's HTML in the `block_html` cache, for example
  `<argument name="cache_lifetime" xsi:type="number">86400</argument>`. Children rendered by the block's template are
  part of that HTML, so they are cached with it.

The cache key, the cache tags and `getIdentities()` are on
[Cache management](/docs/{{version}}/cache-management#content-cache-the-html-of-a-block), together with ESI and the
variations of a page.

## Luma and Hyvä

Layout XML, blocks and view models are identical in both stacks, and a Hyvä theme reads the same layout handles. The
templates differ: Luma templates initialize JavaScript with `data-mage-init` or `text/x-magento-init` (see
[JavaScript in Luma themes](/docs/{{version}}/javascript-in-luma-themes)), while Hyvä templates use Alpine.js and
Tailwind (see [Alpine.js components in Hyvä](/docs/{{version}}/hyva-alpine-components)). That is why modules with Luma
templates need a compatibility module on Hyvä; see
[Hyvä module compatibility](/docs/{{version}}/hyva-module-compatibility).

## Frequently asked questions

### Why does the layout file for a handle that my controller adds have no effect?

Either the layout cache still has the old files, or the layout was built before the handle was added. Clean the
`layout` and `full_page` caches, and call `addHandle()` or `addPageLayoutHandles()` before anything in the controller
reads the layout, such as `$page->getLayout()->getBlock()`.

### Does cacheable="false" on a removed block still make the page uncacheable?

No. Mage-OS only counts blocks that are still in the layout, so `remove="true"` made the page cacheable again. A block
hidden with `display="false"` is still in the layout and keeps the page out of the cache.

### Why does a page fail with "must not contain blocks with 'ttl' attribute specified"?

A layout file for a page-specific handle, such as `catalog_product_view_id_<id>` or `cms_index_index_id_home`,
contains a block with `ttl`. Move the block to a handle that many pages share, such as `default` or
`catalog_product_view`.

### Why isn't the home page refreshed when I save a product?

The full page cache only purges pages whose tags match the saved product. A block that lists products must return
their tags from `getIdentities()`, and `cat_p_new` if new products should appear, as in the example above.
