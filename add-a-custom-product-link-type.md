---
description: Add a product link type next to related products, up-sells and cross-sells, with an Admin grid, REST, import, export, GraphQL and product page output.
keywords: Mage-OS, product links, link type, related products, up-sell, cross-sell, LinkTypeProvider, CollectionProvider, product form modifier, product import, product export, GraphQL, module:uninstall, tutorial
---

# Add a custom product link type

[TOC]

Mage-OS links products to each other through link types: related products, up-sells and cross-sells. This
tutorial adds a fourth type, "accessory", in a module called `Vendor_CustomProductLink`. At the end you can
assign accessories on the product edit page, set them through the REST API and the product import, read them with
GraphQL and list them on the product page.

## Prerequisites

- A Mage-OS 4 installation in developer mode. See the [installation guide](/docs/{{version}}/installation-guide).
- Access to the database, to check which link type IDs are taken.

## How product links work

| Piece | What it does |
|-------|--------------|
| `catalog_product_link_type` table | One row per link type: a numeric ID and a code. |
| `catalog_product_link_attribute` table | The attributes a link type stores, for example `position`. |
| `Magento\Catalog\Model\Product\LinkTypeProvider` | Maps type names to IDs. The product link repository, the Admin save and the REST API only handle types listed here. |
| `Magento\Catalog\Model\ProductLink\CollectionProvider` | Loads the linked products for each type name. |
| A product form modifier | Adds the grid and the "Add ... Products" button to the product edit page. |

The name you register in the two DI arguments (`accessory`) is the name the Admin form, the REST API and the
link repository use. The `code` in `catalog_product_link_type` is stored in the database; this tutorial uses
`accessory` for both.

## Step 1: Create the module

Create `app/code/Vendor/CustomProductLink/registration.php`:

```php
<?php

declare(strict_types=1);

use Magento\Framework\Component\ComponentRegistrar;

ComponentRegistrar::register(ComponentRegistrar::MODULE, 'Vendor_CustomProductLink', __DIR__);
```

Create `app/code/Vendor/CustomProductLink/etc/module.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Vendor_CustomProductLink">
        <sequence>
            <module name="Magento_Catalog"/>
        </sequence>
    </module>
</config>
```

All paths below are relative to `app/code/Vendor/CustomProductLink/`. To ship the module as a Composer package
instead, add a `composer.json` as described in
[Create and package an extension](/docs/{{version}}/create-and-package-an-extension).

## Step 2: Add the link type to the database

Every link type needs a fixed ID. Check which IDs are taken:

```sql
SELECT * FROM catalog_product_link_type;
```

A fresh Mage-OS 4 database returns:

```text
+--------------+------------+
| link_type_id | code       |
+--------------+------------+
|            1 | relation   |
|            3 | super      |
|            4 | up_sell    |
|            5 | cross_sell |
+--------------+------------+
```

`super` belongs to grouped products. This tutorial uses `6`; pick a free ID if another extension already
took it. Keep the ID and the name in one class, `Model/AccessoryLink.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\CustomProductLink\Model;

class AccessoryLink
{
    public const TYPE_ID = 6;
    public const TYPE_CODE = 'accessory';
}
```

Add a data patch, `Setup/Patch/Data/AddAccessoryLinkType.php`, that inserts the link type and its
`position` attribute. Its `revert()` method removes them again when the module is uninstalled; see
[Remove the module](#content-remove-the-module):

```php
<?php

declare(strict_types=1);

namespace Vendor\CustomProductLink\Setup\Patch\Data;

use Magento\Framework\Setup\ModuleDataSetupInterface;
use Magento\Framework\Setup\Patch\DataPatchInterface;
use Magento\Framework\Setup\Patch\PatchRevertableInterface;
use Vendor\CustomProductLink\Model\AccessoryLink;

class AddAccessoryLinkType implements DataPatchInterface, PatchRevertableInterface
{
    public function __construct(
        private readonly ModuleDataSetupInterface $moduleDataSetup
    ) {
    }

    public function apply(): self
    {
        $connection = $this->moduleDataSetup->getConnection();

        $connection->insert(
            $this->moduleDataSetup->getTable('catalog_product_link_type'),
            ['link_type_id' => AccessoryLink::TYPE_ID, 'code' => AccessoryLink::TYPE_CODE]
        );
        $connection->insert(
            $this->moduleDataSetup->getTable('catalog_product_link_attribute'),
            [
                'link_type_id' => AccessoryLink::TYPE_ID,
                'product_link_attribute_code' => 'position',
                'data_type' => 'int',
            ]
        );

        return $this;
    }

    public function revert(): void
    {
        $this->moduleDataSetup->getConnection()->delete(
            $this->moduleDataSetup->getTable('catalog_product_link_type'),
            ['link_type_id = ?' => AccessoryLink::TYPE_ID]
        );
    }

    public static function getDependencies(): array
    {
        return [];
    }

    public function getAliases(): array
    {
        return [];
    }
}
```

Link attribute values are stored in `catalog_product_link_attribute_int`, `_decimal` or `_varchar`, depending
on `data_type`. `position` is all this tutorial needs.

## Step 3: Register the link type

Create `etc/di.xml`. It adds `accessory` to the list of link types and tells the collection provider which
class loads accessory products:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Catalog\Model\Product\LinkTypeProvider">
        <arguments>
            <argument name="linkTypes" xsi:type="array">
                <item name="accessory" xsi:type="const">Vendor\CustomProductLink\Model\AccessoryLink::TYPE_ID</item>
            </argument>
        </arguments>
    </type>
    <type name="Magento\Catalog\Model\ProductLink\CollectionProvider">
        <arguments>
            <argument name="providers" xsi:type="array">
                <item name="accessory" xsi:type="object">Vendor\CustomProductLink\Model\ProductLink\CollectionProvider\Accessory</item>
            </argument>
        </arguments>
    </type>
</config>
```

Create the provider, `Model/ProductLink/CollectionProvider/Accessory.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\CustomProductLink\Model\ProductLink\CollectionProvider;

use Magento\Catalog\Model\Product;
use Magento\Catalog\Model\Product\LinkFactory;
use Magento\Catalog\Model\ProductLink\CollectionProviderInterface;
use Vendor\CustomProductLink\Model\AccessoryLink;

class Accessory implements CollectionProviderInterface
{
    private const CACHE_KEY = 'accessory_products';

    public function __construct(
        private readonly LinkFactory $linkFactory
    ) {
    }

    /**
     * @return Product[]
     */
    public function getLinkedProducts(Product $product): array
    {
        if (!$product->hasData(self::CACHE_KEY)) {
            $link = $this->linkFactory->create();
            $link->setLinkTypeId(AccessoryLink::TYPE_ID);

            $collection = $link->getProductCollection()
                ->setIsStrongMode()
                ->setProduct($product);

            $product->setData(self::CACHE_KEY, array_values($collection->getItems()));
        }

        return $product->getData(self::CACHE_KEY);
    }
}
```

The provider is shared between all products, so it keeps no results in its own properties: it creates a new
link model on every call and caches the accessories on the product object, as the core link types do. The link
type ID must be set before `getProductCollection()`, because the collection reads it when it's created.

Don't leave the cache out. When a product is saved, Mage-OS deletes all its links and then writes back the links
the product holds. If the save didn't set any links, for example a REST update of the price, the product loads
them at that moment, after the delete. Without the cache, that load finds no accessories, and the save removes
them.

Enable the module and run the patch:

```bash
bin/magento module:enable Vendor_CustomProductLink
bin/magento setup:upgrade
```

`SELECT * FROM catalog_product_link_type;` now also returns `6 | accessory`.

The REST API already knows the new type: `GET /V1/products/links/types` lists it,
`POST /V1/products/{sku}/links` adds accessories, and `GET /V1/products/{sku}/links/accessory` returns them. For
example, add an accessory with an admin token in `$TOKEN`, as described in
[REST APIs](/docs/{{version}}/rest-apis#content-get-a-token):

```bash
curl -s -X POST "https://app.shop.test/rest/V1/products/MAIN-SKU/links" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "items": [
      {
        "sku": "MAIN-SKU",
        "link_type": "accessory",
        "linked_product_sku": "ACCESSORY-SKU",
        "position": 1
      }
    ]
  }'
```

The route calls `Magento\Catalog\Api\ProductLinkManagementInterface::setProductLinks()`, which returns `true`.

## Step 4: Add the accessory grid to the product form

The core modifier `Magento\Catalog\Ui\DataProvider\Product\Form\Modifier\Related` builds the "Related Products,
Up-Sells, and Cross-Sells" section. Extend it to add a fourth fieldset to that section.
[Admin grids and forms](/docs/{{version}}/admin-grids-and-forms#content-add-a-field-to-the-product-form) explains
modifiers and the product form's data scope.

Register the modifier in `etc/adminhtml/di.xml`. The core `related` modifier has sort order 110, so 115 runs
after it, when the section already exists:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <virtualType name="Magento\Catalog\Ui\DataProvider\Product\Form\Modifier\Pool">
        <arguments>
            <argument name="modifiers" xsi:type="array">
                <item name="accessory" xsi:type="array">
                    <item name="class" xsi:type="string">Vendor\CustomProductLink\Ui\DataProvider\Product\Form\Modifier\Accessory</item>
                    <item name="sortOrder" xsi:type="number">115</item>
                </item>
            </argument>
        </arguments>
    </virtualType>
    <type name="Vendor\CustomProductLink\Ui\DataProvider\Product\Form\Modifier\Accessory">
        <arguments>
            <argument name="scopeName" xsi:type="string">product_form.product_form</argument>
        </arguments>
    </type>
</config>
```

Create the modifier, `Ui/DataProvider/Product/Form/Modifier/Accessory.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\CustomProductLink\Ui\DataProvider\Product\Form\Modifier;

use Magento\Catalog\Ui\DataProvider\Product\Form\Modifier\Related;
use Magento\Ui\Component\Form\Fieldset;
use Vendor\CustomProductLink\Model\AccessoryLink;

class Accessory extends Related
{
    public const DATA_SCOPE_ACCESSORY = AccessoryLink::TYPE_CODE;

    public function modifyMeta(array $meta): array
    {
        $meta[static::GROUP_RELATED]['children'][$this->scopePrefix . static::DATA_SCOPE_ACCESSORY]
            = $this->getAccessoryFieldset();

        return $meta;
    }

    protected function getAccessoryFieldset(): array
    {
        $scope = $this->scopePrefix . static::DATA_SCOPE_ACCESSORY;

        return [
            'children' => [
                'button_set' => $this->getButtonSet(
                    __('Accessories are shown to customers on the product page.'),
                    __('Add Accessory Products'),
                    $scope
                ),
                'modal' => $this->getGenericModal(__('Add Accessory Products'), $scope),
                static::DATA_SCOPE_ACCESSORY => $this->getGrid($scope),
            ],
            'arguments' => [
                'data' => [
                    'config' => [
                        'additionalClasses' => 'admin__fieldset-section',
                        'label' => __('Accessory Products'),
                        'collapsible' => false,
                        'componentType' => Fieldset::NAME,
                        'dataScope' => '',
                        'sortOrder' => 40,
                    ],
                ],
            ],
        ];
    }

    protected function getDataScopes(): array
    {
        return [static::DATA_SCOPE_ACCESSORY];
    }
}
```

`modifyData()` is inherited: it loads the saved links of every type that `getDataScopes()` returns, so the
grid shows the current accessories with their positions. When you save, the form posts the rows as
`links[accessory]`. The core save controller turns them into product links for every type that
`LinkTypeProvider` knows, so you don't need any save code.

The "Add Accessory Products" modal loads a product listing named `<scope>_product_listing`. Create its data
provider, `Ui/DataProvider/Product/Related/AccessoryDataProvider.php`. It hides the current product and the
products that are already accessories:

```php
<?php

declare(strict_types=1);

namespace Vendor\CustomProductLink\Ui\DataProvider\Product\Related;

use Magento\Catalog\Ui\DataProvider\Product\Related\AbstractDataProvider;
use Vendor\CustomProductLink\Model\AccessoryLink;

class AccessoryDataProvider extends AbstractDataProvider
{
    protected function getLinkType(): string
    {
        return AccessoryLink::TYPE_CODE;
    }
}
```

Create the listing, `view/adminhtml/ui_component/accessory_product_listing.xml`. It's a copy of the core
`related_product_listing.xml` from `Magento_Catalog` in which `related` is replaced by `accessory` in every name and the
data provider class is `AccessoryDataProvider` from above. When the core file changes, apply the same changes:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<listing xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Ui:etc/ui_configuration.xsd">
    <argument name="data" xsi:type="array">
        <item name="js_config" xsi:type="array">
            <item name="provider" xsi:type="string">accessory_product_listing.accessory_product_listing_data_source</item>
        </item>
    </argument>
    <settings>
        <spinner>product_columns</spinner>
        <deps>
            <dep>accessory_product_listing.accessory_product_listing_data_source</dep>
        </deps>
    </settings>
    <dataSource name="accessory_product_listing_data_source" component="Magento_Ui/js/grid/provider">
        <settings>
            <storageConfig>
                <param name="cacheRequests" xsi:type="boolean">false</param>
            </storageConfig>
            <updateUrl path="mui/index/render"/>
        </settings>
        <aclResource>Magento_Catalog::products</aclResource>
        <dataProvider class="Vendor\CustomProductLink\Ui\DataProvider\Product\Related\AccessoryDataProvider" name="accessory_product_listing_data_source">
            <settings>
                <requestFieldName>id</requestFieldName>
                <primaryFieldName>entity_id</primaryFieldName>
            </settings>
        </dataProvider>
    </dataSource>
    <listingToolbar name="listing_top">
        <filters name="listing_filters">
            <argument name="data" xsi:type="array">
                <item name="config" xsi:type="array">
                    <item name="params" xsi:type="array">
                        <item name="filters_modifier" xsi:type="array"/>
                    </item>
                    <item name="observers" xsi:type="array">
                        <item name="filters" xsi:type="object">Magento\Catalog\Ui\Component\Listing\Filters</item>
                    </item>
                </item>
            </argument>
            <settings>
                <statefull>
                    <property name="applied" xsi:type="boolean">false</property>
                </statefull>
            </settings>
        </filters>
        <paging name="listing_paging"/>
    </listingToolbar>
    <columns name="product_columns" class="Magento\Catalog\Ui\Component\Listing\Columns">
        <settings>
            <childDefaults>
                <param name="fieldAction" xsi:type="array">
                    <item name="provider" xsi:type="string">accessoryProductGrid</item>
                    <item name="target" xsi:type="string">selectProduct</item>
                    <item name="params" xsi:type="array">
                        <item name="0" xsi:type="string">${ $.$data.rowIndex }</item>
                    </item>
                </param>
            </childDefaults>
        </settings>
        <selectionsColumn name="ids" sortOrder="0">
            <settings>
                <indexField>entity_id</indexField>
                <preserveSelectionsOnFilter>true</preserveSelectionsOnFilter>
            </settings>
        </selectionsColumn>
        <column name="entity_id" sortOrder="10">
            <settings>
                <filter>textRange</filter>
                <label translate="true">ID</label>
                <sorting>asc</sorting>
            </settings>
        </column>
        <column name="thumbnail" class="Magento\Catalog\Ui\Component\Listing\Columns\Thumbnail" component="Magento_Ui/js/grid/columns/thumbnail" sortOrder="20">
            <settings>
                <altField>name</altField>
                <hasPreview>1</hasPreview>
                <addField>true</addField>
                <label translate="true">Thumbnail</label>
                <sortable>false</sortable>
            </settings>
        </column>
        <column name="name" sortOrder="30">
            <settings>
                <addField>true</addField>
                <filter>text</filter>
                <label translate="true">Name</label>
            </settings>
        </column>
        <column name="attribute_set_id" component="Magento_Ui/js/grid/columns/select" sortOrder="40">
            <settings>
                <options class="Magento\Catalog\Model\Product\AttributeSet\Options"/>
                <filter>select</filter>
                <dataType>select</dataType>
                <label translate="true">Attribute Set</label>
            </settings>
        </column>
        <column name="attribute_set_text" class="Magento\Catalog\Ui\Component\Listing\Columns\AttributeSetText" sortOrder="41">
            <settings>
                <label translate="true">AttributeSetText</label>
                <visible>false</visible>
            </settings>
        </column>
        <column name="status" component="Magento_Ui/js/grid/columns/select" sortOrder="50">
            <settings>
                <options class="Magento\Catalog\Model\Product\Attribute\Source\Status"/>
                <filter>select</filter>
                <dataType>select</dataType>
                <label translate="true">Status</label>
            </settings>
        </column>
        <column name="status_text" class="Magento\Catalog\Ui\Component\Listing\Columns\StatusText" sortOrder="51">
            <settings>
                <label translate="true">StatusText</label>
                <visible>false</visible>
            </settings>
        </column>
        <column name="type_id" component="Magento_Ui/js/grid/columns/select" sortOrder="60">
            <settings>
                <options class="Magento\Catalog\Model\Product\Type"/>
                <filter>select</filter>
                <dataType>select</dataType>
                <label translate="true">Type</label>
            </settings>
        </column>
        <column name="sku" sortOrder="70">
            <settings>
                <filter>text</filter>
                <label translate="true">SKU</label>
            </settings>
        </column>
        <column name="price" class="Magento\Catalog\Ui\Component\Listing\Columns\Price" sortOrder="80">
            <settings>
                <addField>true</addField>
                <filter>textRange</filter>
                <label translate="true">Price</label>
            </settings>
        </column>
    </columns>
</listing>
```

Run `bin/magento cache:flush` and open a product in the Admin. The section "Related Products, Up-Sells, and
Cross-Sells" now has an "Accessory Products" fieldset with an "Add Accessory Products" button.

## Step 5: Show accessories on the product page

Load the accessories in a view model, `ViewModel/Accessories.php`. It returns enabled products that are
visible in the catalog and assigned to the current store, sorted by position. On the storefront,
`Magento_CatalogInventory` also leaves out products that are out of stock, through a plugin on
`getProductCollection()`, unless **Display Out of Stock Products** is on:

```php
<?php

declare(strict_types=1);

namespace Vendor\CustomProductLink\ViewModel;

use Magento\Catalog\Model\Product;
use Magento\Catalog\Model\Product\Attribute\Source\Status;
use Magento\Catalog\Model\Product\LinkFactory;
use Magento\Catalog\Model\Product\Visibility;
use Magento\Framework\View\Element\Block\ArgumentInterface;
use Vendor\CustomProductLink\Model\AccessoryLink;

class Accessories implements ArgumentInterface
{
    public function __construct(
        private readonly LinkFactory $linkFactory,
        private readonly Visibility $visibility
    ) {
    }

    /**
     * @return Product[]
     */
    public function getItems(Product $product): array
    {
        $link = $this->linkFactory->create();
        $link->setLinkTypeId(AccessoryLink::TYPE_ID);

        $collection = $link->getProductCollection()
            ->setIsStrongMode()
            ->setProduct($product)
            ->addAttributeToSelect('name')
            ->addAttributeToFilter('status', Status::STATUS_ENABLED)
            ->setVisibility($this->visibility->getVisibleInCatalogIds())
            ->addStoreFilter()
            ->addUrlRewrite()
            ->setPositionOrder();

        return $collection->getItems();
    }
}
```

Add a block to the product page in `view/frontend/layout/catalog_product_view.xml`.
`Magento\Catalog\Block\Product\View` gives the template the current product:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="content">
            <block class="Magento\Catalog\Block\Product\View"
                   name="product.info.accessories"
                   template="Vendor_CustomProductLink::product/accessories.phtml"
                   after="-">
                <arguments>
                    <argument name="view_model" xsi:type="object">Vendor\CustomProductLink\ViewModel\Accessories</argument>
                </arguments>
            </block>
        </referenceContainer>
    </body>
</page>
```

Create the template, `view/frontend/templates/product/accessories.phtml`:

```php
<?php
/** @var \Magento\Catalog\Block\Product\View $block */
/** @var \Magento\Framework\Escaper $escaper */
/** @var \Vendor\CustomProductLink\ViewModel\Accessories $viewModel */
$viewModel = $block->getData('view_model');
$items = $viewModel->getItems($block->getProduct());
if (!$items) {
    return;
}
?>
<div class="block accessories">
    <div class="block-title title">
        <strong><?= $escaper->escapeHtml(__('Accessories')) ?></strong>
    </div>
    <ul class="block-content">
        <?php foreach ($items as $item): ?>
            <li>
                <a href="<?= $escaper->escapeUrl($item->getProductUrl()) ?>">
                    <?= $escaper->escapeHtml($item->getName()) ?>
                </a>
            </li>
        <?php endforeach; ?>
    </ul>
</div>
```

Run `bin/magento cache:flush`, add an accessory to a product and open that product in the storefront. The
list appears below the main product content.

The template has no JavaScript, so it works on Luma and on Hyvä. On Hyvä, style it with Tailwind classes and
add the module to the theme's Tailwind content paths so the classes are built.

> **Note**
> `Magento\Catalog\Block\Product\View` only adds the main product's cache tags to the cached page. A change to an
> accessory, for example disabling it, shows once that page is cleaned from the full page cache, for example when
> you save the main product.

## Step 6: Import and export accessories

The product export already loads the links of every type that `LinkTypeProvider` knows, but it writes only the
columns of a fixed list, so accessories are missing from the file. The product import ignores unknown columns, so an
`accessory_sku` column is accepted and has no effect. Two additions to `etc/di.xml` connect the link type to both.
Add them inside `<config>`:

```xml
<type name="Magento\CatalogImportExport\Model\Export\RowCustomizer\Composite">
    <arguments>
        <argument name="customizers" xsi:type="array">
            <item name="accessory" xsi:type="string">Vendor\CustomProductLink\Model\Export\AccessoryRowCustomizer</item>
        </argument>
    </arguments>
</type>
<type name="Magento\CatalogImportExport\Model\Import\Product\LinkProcessor">
    <arguments>
        <argument name="linkNameToId" xsi:type="array">
            <item name="accessory_" xsi:type="const">Vendor\CustomProductLink\Model\AccessoryLink::TYPE_ID</item>
        </argument>
    </arguments>
</type>
```

For each entry of `linkNameToId`, the import reads the columns `<name>sku` and `<name>position`, here
`accessory_sku` and `accessory_position`. The core types use the columns `related_skus`, `crosssell_skus` and
`upsell_skus`, which the import renames internally through a list that modules can't extend, so the accessory column
is `accessory_sku`, without the "s". The export names the accessories `accessory_skus`; the row customizer adds the
two columns to the file and renames the value, so that an exported file can be imported again.
`Model/Export/AccessoryRowCustomizer.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\CustomProductLink\Model\Export;

use Magento\CatalogImportExport\Model\Export\RowCustomizerInterface;

class AccessoryRowCustomizer implements RowCustomizerInterface
{
    public function prepareData($collection, $productIds): void
    {
    }

    public function addHeaderColumns($columns): array
    {
        return array_merge($columns, ['accessory_sku', 'accessory_position']);
    }

    public function addData($dataRow, $productId): array
    {
        if (isset($dataRow['accessory_skus'])) {
            $dataRow['accessory_sku'] = $dataRow['accessory_skus'];
            unset($dataRow['accessory_skus']);
        }

        return $dataRow;
    }

    public function getAdditionalRowsCount($additionalRowsCount, $productId): array
    {
        return $additionalRowsCount;
    }
}
```

Delete `generated/code/*` and `generated/metadata/*` and run `bin/magento cache:flush`. An export of the products
under **System > Data Transfer > Export** now ends with the two columns, filled in the row of the default scope:

```text
sku,store_view_code,...,configurable_variation_labels,accessory_sku,accessory_position
MAIN-SKU,,...,,"ACCESSORY-SKU,CABLE-SKU","1,2"
MAIN-SKU,default,...,,,
```

A file with these columns, imported with the **Add/Update** behavior, adds the listed accessories to each product or
updates their positions. Accessories that aren't in the file stay. `__EMPTY__VALUE__` in `accessory_sku` removes all
accessories of the product:

```text
sku,accessory_sku,accessory_position
MAIN-SKU,"ACCESSORY-SKU,CABLE-SKU","1,2"
OTHER-SKU,__EMPTY__VALUE__,
```

[Import and export data](/docs/{{version}}/import-and-export-data) explains the file format and how to run both.

## Step 7: Return accessories in GraphQL

The `product_links` field of a product lists only related products, up-sells and cross-sells; the types are fixed in
its resolver. Add an `accessories` field to `ProductInterface` instead, resolved like `related_products`.
`etc/schema.graphqls`:

```graphql
interface ProductInterface {
    accessories: [ProductInterface] @doc(description: "The accessories of the product, sorted by position.") @resolver(class: "Vendor\\CustomProductLink\\Model\\Resolver\\Batch\\Accessories")
}
```

The resolver, `Model/Resolver/Batch/Accessories.php`, extends the batch resolver of `Magento_RelatedProductGraphQl`,
which loads the linked products of all products in a response with one query:

```php
<?php

declare(strict_types=1);

namespace Vendor\CustomProductLink\Model\Resolver\Batch;

use Magento\RelatedProductGraphQl\Model\Resolver\Batch\AbstractLikedProducts;
use Vendor\CustomProductLink\Model\AccessoryLink;

class Accessories extends AbstractLikedProducts
{
    protected function getNode(): string
    {
        return 'accessories';
    }

    protected function getLinkType(): int
    {
        return AccessoryLink::TYPE_ID;
    }
}
```

`AbstractLikedProducts` isn't marked `@api`, so check it when you update Mage-OS. Add `Magento_RelatedProductGraphQl`
to the `<sequence>` in `etc/module.xml`, and `magento/module-related-product-graph-ql` to `require` if you ship a
`composer.json`. Then run `bin/magento setup:upgrade` and `bin/magento cache:flush`, and query a product:

```bash
curl -s "https://app.shop.test/graphql" -H "Content-Type: application/json" \
  -d '{"query": "{ products(filter: {sku: {eq: \"MAIN-SKU\"}}) { items { sku accessories { sku name } } } }"}'
```

```text
{"data":{"products":{"items":[{"sku":"MAIN-SKU","accessories":[{"sku":"ACCESSORY-SKU","name":"Accessory"},{"sku":"CABLE-SKU","name":"Cable"}]}]}}}
```

The field is on every product type, such as `SimpleProduct` and `ConfigurableProduct`. Like `related_products`, it
leaves out accessories that are disabled, not salable or not assigned to the website of the store.

## Duplicate a product

**Save & Duplicate** on the product edit page copies the accessories with their positions to the new product, like
the core link types. No code is needed for it.

## Remove the module

Disabling or deleting the module leaves the `accessory` row in `catalog_product_link_type` and all accessory links in
the database. Product saves keep them, the export and GraphQL no longer show them, and they come back if you enable
the module again.

To delete them, uninstall the module before you delete it. `module:uninstall --non-composer` calls `revert()` of the
data patch from step 2, which deletes the link type row. The foreign keys of `catalog_product_link` and
`catalog_product_link_attribute` cascade, so the links, their positions and the `position` attribute of the type go
with it:

```bash
bin/magento module:uninstall --non-composer Vendor_CustomProductLink
bin/magento module:disable Vendor_CustomProductLink
rm -rf app/code/Vendor/CustomProductLink
bin/magento setup:upgrade
```

`module:uninstall --non-composer` prints nothing, removes the patch from `patch_list` and leaves the module enabled,
so disable it right after. Afterwards `SELECT * FROM catalog_product_link_type;` returns the four rows of a fresh
database again. For a module installed with Composer, see
[Remove an extension](/docs/{{version}}/create-and-package-an-extension#content-remove-an-extension).

## Limitations

- The link type ID is fixed. If you install the module on another database, check that the ID is still free
  before you run `setup:upgrade`. If it's taken, the data patch fails and `setup:upgrade` stops.
