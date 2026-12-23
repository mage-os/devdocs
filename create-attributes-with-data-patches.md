---
description: Create product, category and customer attributes with data patches in Mage-OS 4. Scope, options, forms, listing, REST and GraphQL, revert, extension attributes.
keywords: Mage-OS, EAV, product attribute, category attribute, customer attribute, data patch, EavSetup, CustomerSetup, PatchRevertableInterface, used_in_forms, source model, backend model
---

# Create attributes with data patches

[TOC]

Products, categories, customers and customer addresses store their fields as EAV attributes: one row in
`eav_attribute` per attribute, a few extra settings in an entity-specific table, and the values in typed tables such as
`catalog_product_entity_varchar`. See [Database access and ORM](/docs/{{version}}/database-access-and-orm) for how the
values are stored. A module creates its attributes in a data patch, so every environment gets the same attribute from
`bin/magento setup:upgrade`, and not from a click in the Admin that someone has to repeat on staging and production.

This page creates one attribute of each kind in a module called `Vendor_Module`:

| Patch | Entity | What it adds |
|-------|--------|--------------|
| `AddProductAttributes` | `catalog_product` | `vendor_care_label` (text, per store view) and `vendor_material` (dropdown). |
| `AddCategoryAttribute` | `catalog_category` | `vendor_promo_text` (text, per store view). |
| `AddCustomerAttribute` | `customer` | `vendor_loyalty_id` (text, in the account forms and the customer grid). |

The original examples ran on Mage-OS 4.0.0 in developer mode.
Mage-OS 4.1.0 and 4.2.0 don't change the code this
page covers.

## Module skeleton

The patches need `Magento_Catalog` and `Magento_Customer` to be set up first, so declare them in the module
sequence. `etc/module.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Vendor_Module">
        <sequence>
            <module name="Magento_Catalog"/>
            <module name="Magento_Customer"/>
        </sequence>
    </module>
</config>
```

Data patches are classes in `Setup/Patch/Data/` that implement `Magento\Framework\Setup\Patch\DataPatchInterface`.
`bin/magento setup:upgrade` runs each patch once and records its class name in the `patch_list` table. The order of
patches that don't depend on each other isn't defined: if one patch needs another, return its class name from
`getDependencies()`. The patches below add `PatchRevertableInterface`, which is explained in
[Remove an attribute](#content-remove-an-attribute).

## Product attributes

Use `Magento\Eav\Setup\EavSetupFactory` and create the setup object with the `ModuleDataSetupInterface` of the patch.
`addAttribute()` takes the entity type code, the attribute code and an array of options.
`Setup/Patch/Data/AddProductAttributes.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Setup\Patch\Data;

use Magento\Catalog\Model\Product;
use Magento\Eav\Model\Entity\Attribute\ScopedAttributeInterface;
use Magento\Eav\Model\Entity\Attribute\Source\Table;
use Magento\Eav\Setup\EavSetup;
use Magento\Eav\Setup\EavSetupFactory;
use Magento\Framework\Setup\ModuleDataSetupInterface;
use Magento\Framework\Setup\Patch\DataPatchInterface;
use Magento\Framework\Setup\Patch\PatchRevertableInterface;

class AddProductAttributes implements DataPatchInterface, PatchRevertableInterface
{
    public function __construct(
        private readonly ModuleDataSetupInterface $moduleDataSetup,
        private readonly EavSetupFactory $eavSetupFactory
    ) {
    }

    public function apply(): self
    {
        /** @var EavSetup $eavSetup */
        $eavSetup = $this->eavSetupFactory->create(['setup' => $this->moduleDataSetup]);

        // Free text, one value per store view
        $eavSetup->addAttribute(Product::ENTITY, 'vendor_care_label', [
            'type' => 'varchar',
            'label' => 'Care label',
            'input' => 'text',
            'required' => false,
            'global' => ScopedAttributeInterface::SCOPE_STORE,
            'group' => 'General',
            'sort_order' => 200,
            'user_defined' => true,
            'used_in_product_listing' => true,
            'visible_on_front' => true,
            'is_used_in_grid' => true,
            'is_visible_in_grid' => true,
            'is_filterable_in_grid' => true,
        ]);

        // Dropdown with options, one value for the whole installation
        $eavSetup->addAttribute(Product::ENTITY, 'vendor_material', [
            'type' => 'int',
            'label' => 'Material',
            'input' => 'select',
            'source' => Table::class,
            'required' => false,
            'global' => ScopedAttributeInterface::SCOPE_GLOBAL,
            'group' => 'General',
            'sort_order' => 210,
            'user_defined' => true,
            'searchable' => true,
            'filterable' => 1,
            'comparable' => true,
            'visible_on_front' => true,
            'used_in_product_listing' => true,
            'option' => ['values' => ['Cotton', 'Linen', 'Wool']],
        ]);

        return $this;
    }

    public function revert(): void
    {
        /** @var EavSetup $eavSetup */
        $eavSetup = $this->eavSetupFactory->create(['setup' => $this->moduleDataSetup]);
        $eavSetup->removeAttribute(Product::ENTITY, 'vendor_care_label');
        $eavSetup->removeAttribute(Product::ENTITY, 'vendor_material');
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

After `bin/magento setup:upgrade` both attributes exist in the Admin, in every product attribute set, in the **General**
group:

```sql
SELECT attribute_id, entity_type_id, attribute_code, backend_type, frontend_input, is_required
FROM eav_attribute WHERE attribute_code LIKE 'vendor_%';
```

```text
attribute_id  entity_type_id  attribute_code     backend_type  frontend_input  is_required
204           4               vendor_care_label  varchar       text            0
205           4               vendor_material    int           select          0
```

(Entity type 4 is `catalog_product`, 3 is `catalog_category` and 1 is `customer`.) `option => ['values' => [...]]`
creates the dropdown options with the default (admin) label. The `Table` source model reads them from
`eav_attribute_option` and `eav_attribute_option_value`.

## Category attributes

`addAttribute()` works the same way for `Magento\Catalog\Model\Category::ENTITY`. A category attribute needs one more
thing: the category form in the Admin is a UI component, and it only shows the fields that are declared in
`category_form.xml`. The attribute group in the patch doesn't matter for that. Product and customer forms pick up
new attributes without extra files. `Setup/Patch/Data/AddCategoryAttribute.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Setup\Patch\Data;

use Magento\Catalog\Model\Category;
use Magento\Eav\Model\Entity\Attribute\ScopedAttributeInterface;
use Magento\Eav\Setup\EavSetup;
use Magento\Eav\Setup\EavSetupFactory;
use Magento\Framework\Setup\ModuleDataSetupInterface;
use Magento\Framework\Setup\Patch\DataPatchInterface;
use Magento\Framework\Setup\Patch\PatchRevertableInterface;

class AddCategoryAttribute implements DataPatchInterface, PatchRevertableInterface
{
    public function __construct(
        private readonly ModuleDataSetupInterface $moduleDataSetup,
        private readonly EavSetupFactory $eavSetupFactory
    ) {
    }

    public function apply(): self
    {
        /** @var EavSetup $eavSetup */
        $eavSetup = $this->eavSetupFactory->create(['setup' => $this->moduleDataSetup]);

        $eavSetup->addAttribute(Category::ENTITY, 'vendor_promo_text', [
            'type' => 'varchar',
            'label' => 'Promo text',
            'input' => 'text',
            'required' => false,
            'global' => ScopedAttributeInterface::SCOPE_STORE,
            'group' => 'General Information',
            'sort_order' => 100,
            'visible' => true,
            'user_defined' => true,
        ]);

        return $this;
    }

    public function revert(): void
    {
        /** @var EavSetup $eavSetup */
        $eavSetup = $this->eavSetupFactory->create(['setup' => $this->moduleDataSetup]);
        $eavSetup->removeAttribute(Category::ENTITY, 'vendor_promo_text');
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

`view/adminhtml/ui_component/category_form.xml` adds the field to the **Content** section of the form. Merging a
`ui_component` file into a core form, and modifiers, are explained in
[Admin grids and forms](/docs/{{version}}/admin-grids-and-forms#content-add-a-field-to-the-product-form). The name of
the `<fieldset>` is the section: `general`, `content`, `display_settings`, `search_engine_optimization` and so on, as in
`Magento_Catalog`'s own `category_form.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<form xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Ui:etc/ui_configuration.xsd">
    <fieldset name="content">
        <field name="vendor_promo_text" sortOrder="100" formElement="input">
            <settings>
                <dataType>string</dataType>
                <label translate="true">Promo text</label>
            </settings>
        </field>
    </fieldset>
</form>
```

Without this file the attribute exists, but `Magento\Catalog\Model\Category\DataProvider` has no field to put it in:
the category page in the Admin shows no input, and the REST and GraphQL APIs still work. Run `bin/magento cache:flush`
after you add the file.

Reading the value in code goes through the category with a store view, because the attribute has store view scope:

```php
$category = $this->categoryRepository->get($categoryId, $storeId);
$promoText = $category->getData('vendor_promo_text');
```

## Customer attributes

Customer attributes use `Magento\Customer\Setup\CustomerSetupFactory`. Three more things matter here:

- **Attribute set and group.** A customer attribute without `group` isn't part of any attribute set. Attach it with
  `addAttributeToSet()` to the default set of the entity type. Passing `null` as the group puts it in the default group.
- **Forms.** The attribute must be assigned to the forms it is used in, or it isn't shown and isn't saved. The
  assignment is a list of form codes in the `customer_form_attribute` table, which you set with the `used_in_forms`
  data of the attribute model.
- **Flags.** `system => false` and `user_defined => true` mark it as an attribute of your module. `visible => true`
  keeps it visible.

`Setup/Patch/Data/AddCustomerAttribute.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Setup\Patch\Data;

use Magento\Customer\Api\CustomerMetadataInterface;
use Magento\Customer\Model\ResourceModel\Attribute as AttributeResource;
use Magento\Customer\Setup\CustomerSetup;
use Magento\Customer\Setup\CustomerSetupFactory;
use Magento\Eav\Model\Config as EavConfig;
use Magento\Framework\Setup\ModuleDataSetupInterface;
use Magento\Framework\Setup\Patch\DataPatchInterface;
use Magento\Framework\Setup\Patch\PatchRevertableInterface;

class AddCustomerAttribute implements DataPatchInterface, PatchRevertableInterface
{
    private const ATTRIBUTE_CODE = 'vendor_loyalty_id';

    public function __construct(
        private readonly ModuleDataSetupInterface $moduleDataSetup,
        private readonly CustomerSetupFactory $customerSetupFactory,
        private readonly EavConfig $eavConfig,
        private readonly AttributeResource $attributeResource
    ) {
    }

    public function apply(): self
    {
        /** @var CustomerSetup $customerSetup */
        $customerSetup = $this->customerSetupFactory->create(['setup' => $this->moduleDataSetup]);

        $customerSetup->addAttribute(CustomerMetadataInterface::ENTITY_TYPE_CUSTOMER, self::ATTRIBUTE_CODE, [
            'type' => 'varchar',
            'label' => 'Loyalty ID',
            'input' => 'text',
            'required' => false,
            'visible' => true,
            'user_defined' => true,
            'system' => false,
            'position' => 200,
            'is_used_in_grid' => true,
            'is_visible_in_grid' => true,
            'is_filterable_in_grid' => true,
            'is_searchable_in_grid' => true,
        ]);

        // Attach the attribute to the default attribute set of the customer entity ...
        $entityType = $this->eavConfig->getEntityType(CustomerMetadataInterface::ENTITY_TYPE_CUSTOMER);
        $customerSetup->addAttributeToSet(
            CustomerMetadataInterface::ENTITY_TYPE_CUSTOMER,
            $entityType->getDefaultAttributeSetId(),
            null,
            self::ATTRIBUTE_CODE
        );

        // ... and choose the forms it appears in
        $attribute = $this->eavConfig->getAttribute(
            CustomerMetadataInterface::ENTITY_TYPE_CUSTOMER,
            self::ATTRIBUTE_CODE
        );
        $attribute->setData(
            'used_in_forms',
            ['adminhtml_customer', 'customer_account_create', 'customer_account_edit']
        );
        $this->attributeResource->save($attribute);

        return $this;
    }

    public function revert(): void
    {
        /** @var CustomerSetup $customerSetup */
        $customerSetup = $this->customerSetupFactory->create(['setup' => $this->moduleDataSetup]);
        $customerSetup->removeAttribute(CustomerMetadataInterface::ENTITY_TYPE_CUSTOMER, self::ATTRIBUTE_CODE);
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

The form codes of customers are `adminhtml_customer` (the customer edit page in the Admin), `adminhtml_checkout` (the
Admin order creation), `customer_account_create` (registration), `customer_account_edit` (the account page) and
`checkout_register`. The `customer_address_*` forms are the ones of addresses.

What a form assignment does, tested with the attribute above:

- `adminhtml_customer`: the field is on the **Account Information** tab of the customer in the Admin, with the saved
  value.
- `customer_account_create`: the registration controller reads the attribute from the POST data. A
  `POST /customer/account/createpost/` with `vendor_loyalty_id=LOY-0002` saved the value. After deleting the
  `customer_account_create` row from `customer_form_attribute` and flushing the cache, the same request created the
  customer and left the value empty.
- The storefront forms don't render the field. The Luma template `Magento_Customer::form/register.phtml` outputs a fixed
  set of fields, so the input of a custom attribute is your own block. The next section adds one.

The grid flags (`is_used_in_grid` and the three after it) add the attribute as a column to the customer grid in the
Admin. The grid reads from the `customer_grid_flat` table, so run `bin/magento indexer:reindex customer_grid` after the
patch to get the column and its values.

### Show the field on the registration form

The registration template renders the container `form.additional.info` inside its form, and the account edit template
has the same container. A layout file adds a block to it. `view/frontend/layout/customer_account_create.xml`:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="form.additional.info">
            <block class="Magento\Framework\View\Element\Template" name="vendor.loyalty.id"
                   template="Vendor_Module::form/loyalty-id.phtml"/>
        </referenceContainer>
    </body>
</page>
```

`view/frontend/templates/form/loyalty-id.phtml`:

```php
<?php
/** @var \Magento\Framework\View\Element\Template $block */
/** @var \Magento\Framework\Escaper $escaper */
?>
<div class="field loyalty-id">
    <label class="label" for="vendor_loyalty_id"><span><?= $escaper->escapeHtml(__('Loyalty ID')) ?></span></label>
    <div class="control">
        <input type="text" name="vendor_loyalty_id" id="vendor_loyalty_id" class="input-text"/>
    </div>
</div>
```

The input name is the attribute code. This is for Luma. A Hyvä theme has its own templates and layout handles.

## Options reference

The options of `addAttribute()` are mapped to columns by the property mappers of `Magento_Eav`, `Magento_Catalog` and
`Magento_Customer`. Options a mapper doesn't know are ignored without an error, so a typo does nothing.

Options for all entities (`eav_attribute`):

| Option | Column | Default |
|--------|--------|---------|
| `type` | `backend_type`: `varchar`, `int`, `decimal`, `text`, `datetime` or `static` | `varchar` |
| `input` | `frontend_input`: `text`, `textarea`, `select`, `multiselect`, `date`, `price`, `media_image` | `text` |
| `label` | `frontend_label` | none |
| `required` | `is_required` | **1** |
| `user_defined` | `is_user_defined` | 0 |
| `default` | `default_value` | none |
| `unique` | `is_unique` | 0 |
| `note` | `note`, shown as a hint under the field | none |
| `source` | `source_model` | none |
| `backend` | `backend_model` | none |
| `frontend` | `frontend_model` | none |
| `attribute_model`, `table` | `attribute_model`, `backend_table` | none |

Options for products and categories (`catalog_eav_attribute`):

| Option | What it does | Default |
|--------|--------------|---------|
| `global` | Scope: `ScopedAttributeInterface::SCOPE_STORE` (0), `SCOPE_GLOBAL` (1) or `SCOPE_WEBSITE` (2) | `SCOPE_GLOBAL` |
| `visible` | `is_visible`: the attribute is shown in the Admin | 1 |
| `searchable` | Included in the full-text search index | 0 |
| `filterable` | Layered navigation: 1 with results only, 2 with all options | 0 |
| `filterable_in_search`, `visible_in_advanced_search` | Layered navigation on search results, advanced search | 0 |
| `comparable` | Shown on the compare page | 0 |
| `visible_on_front` | Shown in **More Information** on the product page | 0 |
| `used_in_product_listing` | Loaded for product lists, so templates of category and search pages can read it | 0 |
| `used_for_sort_by` | Offered in the sort-by dropdown | 0 |
| `used_for_promo_rules` | Available in cart price rule conditions | 0 |
| `apply_to` | Product types the attribute applies to, comma-separated | empty |
| `is_used_in_grid`, `is_visible_in_grid`, `is_filterable_in_grid` | Column and filter in the Admin product grid (see below) | 0 |
| `wysiwyg_enabled`, `is_html_allowed_on_front` | Editor and HTML output for `textarea` attributes | 0 |
| `position` | Sort position in layered navigation | 0 |

Options for customers (`customer_eav_attribute`): `visible`, `system`, `position`, `input_filter`, `multiline_count`,
`validate_rules`, `data` (a data model for the forms), and the four grid flags `is_used_in_grid`, `is_visible_in_grid`,
`is_filterable_in_grid` and `is_searchable_in_grid`. Customer attributes have no store view scope.

To verify a patch, read the saved attribute row and its entity-specific
row by `attribute_id`. A Mage-OS 4.2.0 test compared 20 product settings
and eight customer settings after `addAttribute()`. For example, `table`
was stored in `backend_table`, `used_for_promo_rules` in
`is_used_for_promo_rules` and `data` in `data_model`. A product position
of 17 appeared in `catalog_eav_attribute.position`. A customer position
of 31 appeared in `customer_eav_attribute.sort_order`.

This verifies the option mapping. Test the form, index or storefront
behavior of each option your extension relies on separately.

## Scope

The `global` option sets the scope of a product or category attribute. The Admin shows it under the field name, for
example `vendor_care_label [store view]`:

| Constant | Admin label | Meaning |
|----------|-------------|---------|
| `SCOPE_STORE` | store view | A value per store view, with the default value (`store_id` 0) as fallback. |
| `SCOPE_WEBSITE` | website | A value per website. A save through a store view code wrote the value for every store view of the website. |
| `SCOPE_GLOBAL` | global | One value, saved with `store_id` 0. |

For a store view attribute, saving a value through the REST API with a store view code writes the store view row only:

```bash
curl -X PUT https://app.shop.test/rest/all/V1/products/SKU-1 -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"product":{"custom_attributes":[{"attribute_code":"vendor_care_label","value":"Wash at 30"}]}}'

curl -X PUT https://app.shop.test/rest/default/V1/products/SKU-1 -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"product":{"custom_attributes":[{"attribute_code":"vendor_care_label","value":"Wash at 40"}]}}'
```

```text
store_id  value
0         Wash at 30
1         Wash at 40
```

`/rest/all/` writes the default row, `/rest/default/` the row of the store view with the code `default`. How scopes
work in configuration and code is covered in
[Scopes: websites, stores and store views](/docs/{{version}}/scopes-websites-stores-and-store-views).

## Attribute sets and groups

`addAttribute()` adds an attribute to attribute sets depending on two options:

- With `group`, it creates the group with that name in every existing attribute set of the entity (if the group
  doesn't exist yet) and adds the attribute to it. A new group name creates a new section on the product page in the
  Admin.
- Without `group` and without `user_defined`, it adds the attribute to the **General** group of every set.
- Without `group` and with `user_defined => true`, it adds the attribute to **no set**. A product with a value for
  such an attribute doesn't save it, and the Admin shows no field. `addAttributeToGroup()` below places it.

An attribute set that is created later from an existing set (`POST /V1/products/attribute-sets` with a `skeletonId`, or
**Based On** in the Admin) copies the groups and attributes of that set, so it contains the attribute too. To put an
attribute into one set only, or to move it, use these methods of `EavSetup`:

```php
$eavSetup->addAttributeGroup(Product::ENTITY, 'Default', 'Fabric details', 50);
$eavSetup->addAttributeToGroup(Product::ENTITY, 'Default', 'Fabric details', 'vendor_material', 10);
```

The second argument is the attribute set name or ID.

## Source, backend and frontend models

The three model options are class names. They apply to product, category and customer attributes alike.

| Option | Base class | Use it to |
|--------|------------|-----------|
| `source` | `Magento\Eav\Model\Entity\Attribute\Source\AbstractSource` | Provide the options of a `select` or `multiselect` from code, such as a list that comes from an enum, instead of `eav_attribute_option`. |
| `backend` | `Magento\Eav\Model\Entity\Attribute\Backend\AbstractBackend` | Run code before and after a save: validation, normalising, serialising. |
| `frontend` | `Magento\Eav\Model\Entity\Attribute\Frontend\AbstractFrontend` | Change how the value is output, for example in **More Information**. |

Give a `multiselect` attribute the backend `Magento\Eav\Model\Entity\Attribute\Backend\ArrayBackend`. It stores the
selected option IDs as a comma-separated string. Product attributes created in the Admin have it by default,
`addAttribute()` doesn't set it. For the values the REST API accepts, see
[Multiselect attributes](/docs/{{version}}/rest-apis#content-multiselect-attributes).

A source model returns the options from `getAllOptions()`. `Model/Attribute/Source/Size.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Attribute\Source;

use Magento\Eav\Model\Entity\Attribute\Source\AbstractSource;

class Size extends AbstractSource
{
    public function getAllOptions(): array
    {
        if ($this->_options === null) {
            $this->_options = [
                ['label' => __('Please select'), 'value' => ''],
                ['label' => __('Small'), 'value' => 's'],
                ['label' => __('Medium'), 'value' => 'm'],
                ['label' => __('Large'), 'value' => 'l'],
            ];
        }

        return $this->_options;
    }
}
```

A backend model gets the entity in `beforeSave()` and `afterSave()`. `Model/Attribute/Backend/UpperCase.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Attribute\Backend;

use Magento\Eav\Model\Entity\Attribute\Backend\AbstractBackend;

class UpperCase extends AbstractBackend
{
    public function beforeSave($object)
    {
        parent::beforeSave($object);

        $code = $this->getAttribute()->getAttributeCode();
        $value = $object->getData($code);
        if (is_string($value)) {
            $object->setData($code, strtoupper($value));
        }

        return $this;
    }
}
```

A frontend model overrides `getValue()`. `Model/Attribute/Frontend/Suffix.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Attribute\Frontend;

use Magento\Eav\Model\Entity\Attribute\Frontend\AbstractFrontend;
use Magento\Framework\DataObject;

class Suffix extends AbstractFrontend
{
    public function getValue(DataObject $object)
    {
        $value = parent::getValue($object);

        return $value === null || $value === '' ? $value : $value . ' (see label)';
    }
}
```

`Setup/Patch/Data/AddModelAttributes.php` uses them, with a `select` attribute that has `SCOPE_WEBSITE` and a new group:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Setup\Patch\Data;

use Magento\Catalog\Model\Product;
use Magento\Eav\Model\Entity\Attribute\ScopedAttributeInterface;
use Magento\Eav\Setup\EavSetup;
use Magento\Eav\Setup\EavSetupFactory;
use Magento\Framework\Setup\ModuleDataSetupInterface;
use Magento\Framework\Setup\Patch\DataPatchInterface;
use Magento\Framework\Setup\Patch\PatchRevertableInterface;
use Vendor\Module\Model\Attribute\Backend\UpperCase;
use Vendor\Module\Model\Attribute\Frontend\Suffix;
use Vendor\Module\Model\Attribute\Source\Size;

class AddModelAttributes implements DataPatchInterface, PatchRevertableInterface
{
    public function __construct(
        private readonly ModuleDataSetupInterface $moduleDataSetup,
        private readonly EavSetupFactory $eavSetupFactory
    ) {
    }

    public function apply(): self
    {
        /** @var EavSetup $eavSetup */
        $eavSetup = $this->eavSetupFactory->create(['setup' => $this->moduleDataSetup]);

        $eavSetup->addAttribute(Product::ENTITY, 'vendor_size', [
            'type' => 'varchar',
            'label' => 'Size',
            'input' => 'select',
            'source' => Size::class,
            'required' => false,
            'global' => ScopedAttributeInterface::SCOPE_WEBSITE,
            'group' => 'Fabric details',
            'user_defined' => true,
            'visible_on_front' => true,
        ]);
        $eavSetup->addAttribute(Product::ENTITY, 'vendor_code', [
            'type' => 'varchar',
            'label' => 'Internal code',
            'input' => 'text',
            'backend' => UpperCase::class,
            'frontend' => Suffix::class,
            'required' => false,
            'group' => 'Fabric details',
            'user_defined' => true,
            'visible_on_front' => true,
        ]);

        return $this;
    }

    public function revert(): void
    {
        /** @var EavSetup $eavSetup */
        $eavSetup = $this->eavSetupFactory->create(['setup' => $this->moduleDataSetup]);
        $eavSetup->removeAttribute(Product::ENTITY, 'vendor_size');
        $eavSetup->removeAttribute(Product::ENTITY, 'vendor_code');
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

Saving `ab-12` for `vendor_code` through the REST API stored and returned `AB-12`, `vendor_size` showed the dropdown
with "Please select", "Small", "Medium" and "Large" in the Admin, and the product page showed `AB-12 (see label)` and
`Medium` under **More Information**. The patch has a "Fabric details" group in the Admin product form.

## Listing, REST and GraphQL

An attribute that is in the attribute set of a product is part of the product's form in the Admin. For the rest, the
flags decide:

| Where | What is needed |
|-------|----------------|
| Admin product grid | `is_used_in_grid` and `is_visible_in_grid`. **Columns** then lists the attribute. |
| Product page, **More Information** | `visible_on_front` and a value. |
| Product lists | `used_in_product_listing`. The attribute code is then in `Magento\Catalog\Model\Config::getProductAttributes()`, which the product list collections select. Without the flag, the code isn't in that list. |
| Search, layered navigation | `searchable` or `filterable`. The full-text index shows **Reindex required** afterwards: run `bin/magento indexer:reindex catalogsearch_fulltext`. |
| REST `GET /V1/products/:sku` | Nothing. Every attribute of the set that has a value is in `custom_attributes`. |
| REST `GET /V1/products/attributes/:code` | Nothing. |
| GraphQL `products`, `custom_attributesV2` | Nothing. Without `filters`, it returns every attribute that has a value. `custom_attributesV2(filters: {is_visible_on_front: true})` narrows it by flag. |
| GraphQL `products(filter: ...)` and `aggregations` | `filterable` or `searchable`, and a reindex. |
| GraphQL `categories` | Nothing. Every category attribute becomes a field of `CategoryInterface` and `CategoryTree`, such as `vendor_promo_text`. |
| GraphQL `customer`, `custom_attributes` | Pass the codes: `custom_attributes(attributeCodes: ["vendor_loyalty_id"])`. |
| GraphQL `customAttributeMetadataV2` | Nothing. It returns the label and input type of an attribute for an entity type such as `catalog_product` or `customer`. |

A `products` query with `custom_attributesV2` returned this for the attributes above (trimmed to them, with a
`Wash at 40` value saved for the default store view):

```json
{
  "data": {
    "products": {
      "items": [
        {
          "sku": "SKU-1",
          "custom_attributesV2": {
            "items": [
              {"code": "vendor_care_label", "value": "Wash at 40"},
              {"code": "vendor_material", "selected_options": [{"label": "Linen", "value": "284"}]}
            ]
          }
        }
      ]
    }
  }
}
```

The `Store` header or the store view code in the REST URL picks the store view the values are read for. Without it, the
default store view is used: `GET /rest/V1/categories/2` returned the store view value of `vendor_promo_text`, not
the default row.

## Change an attribute later

An applied patch is never run again, so editing it has no effect: changing the label in `AddProductAttributes` and
running `bin/magento setup:upgrade` left `eav_attribute.frontend_label` unchanged. Write a new patch that depends on the
first one and calls `updateAttribute()`, which takes the entity type, the attribute and either one field and its value
or an array of fields. It also reaches the columns of `catalog_eav_attribute` and `customer_eav_attribute`.
`Setup/Patch/Data/UpdateCareLabel.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Setup\Patch\Data;

use Magento\Catalog\Model\Product;
use Magento\Eav\Setup\EavSetup;
use Magento\Eav\Setup\EavSetupFactory;
use Magento\Framework\Setup\ModuleDataSetupInterface;
use Magento\Framework\Setup\Patch\DataPatchInterface;

class UpdateCareLabel implements DataPatchInterface
{
    public function __construct(
        private readonly ModuleDataSetupInterface $moduleDataSetup,
        private readonly EavSetupFactory $eavSetupFactory
    ) {
    }

    public function apply(): self
    {
        /** @var EavSetup $eavSetup */
        $eavSetup = $this->eavSetupFactory->create(['setup' => $this->moduleDataSetup]);
        $eavSetup->updateAttribute(Product::ENTITY, 'vendor_care_label', 'frontend_label', 'Care instructions');
        $eavSetup->updateAttribute(Product::ENTITY, 'vendor_care_label', 'used_in_product_listing', 0);

        return $this;
    }

    public static function getDependencies(): array
    {
        return [AddProductAttributes::class];
    }

    public function getAliases(): array
    {
        return [];
    }
}
```

After `setup:upgrade` the label was "Care instructions" and `used_in_product_listing` was 0. `addAttribute()` with the
code of an existing attribute also updates it in place instead of failing: running the `AddProductAttributes` patch
again reset the label and left the three options and the attribute set rows as they were.

## Remove an attribute

`PatchRevertableInterface::revert()` undoes a patch. The framework calls it only when a module is uninstalled, never
during `setup:upgrade`. For a module in `app/code/`, run:

```bash
bin/magento module:uninstall --non-composer Vendor_Module
```

The command prints nothing on success. It calls `revert()` of every patch of the module that implements the interface,
in reverse order, each in a transaction, and removes the class from `patch_list`. The module stays enabled and its
files stay: disable the module and delete the directory yourself. In the test, the `eav_attribute` rows, the
`customer_form_attribute` rows, the option rows and all saved values were gone afterwards, because `removeAttribute()`
deletes the `eav_attribute` row and the foreign keys cascade.

Three things to know:

- Patches without `PatchRevertableInterface`, such as `UpdateCareLabel` above, stay in `patch_list`. If you run
  `setup:upgrade` again, the revertable patches run again and recreate the attributes with new IDs. The new option IDs
  differ from the old ones, so stored option values no longer match.
- The interface's docblock allows only inserts and updates, no deletes. `removeAttribute()` is a delete on
  `eav_attribute` and works, but keep `revert()` to the attributes the patch created.
- `removeAttribute()` doesn't remove attribute groups. The "Fabric details" group that the `group` option created in
  every attribute set was still there after the revert. If the patch created the group, remove it with
  `removeAttributeGroup()`, once per attribute set.
- Reverting deletes data. Never run it on a production database without a backup.

To remove an attribute that a patch created, and keep the module, add a new patch that calls `removeAttribute()` in
`apply()`.

## EAV attributes or extension attributes

| | EAV attribute | Extension attribute |
|-|---------------|---------------------|
| Declared in | A data patch (`eav_attribute` rows) | `etc/extension_attributes.xml` |
| Storage | The EAV value tables, by Mage-OS | Your own table or none, by your code |
| Entities | Entities that are EAV: product, category, customer, customer address | Any service contract data interface, such as orders |
| API field | `custom_attributes` | `extension_attributes` |
| Admin forms, grids, filters, store view values | Provided by the flags above | Not provided: you build them |
| Saving | The entity's resource model | A plugin on the repository, or a `join` for reads |

Use an EAV attribute when the data belongs to a product, category or customer and the Admin, the storefront and the
search should handle it. Use an extension attribute for data that comes from your own table or from another system,
or for entities that aren't EAV, for example an ERP reference on an order. See
[extension_attributes.xml](/docs/{{version}}/extension_attributes_xml).

## Pitfalls

- **`required` defaults to 1.** An attribute without `'required' => false` is mandatory. In the test, a REST save of an
  unrelated product failed with `The "Defaults only" attribute value is empty. Set the attribute and try again.`
- **A missing `group` with `user_defined` hides the attribute.** The attribute is in no attribute set. A REST call that
  sends a value gets a normal response without the attribute, and nothing is stored.
- **Attribute codes** accept letters, digits and underscores, start with a letter, and have 1 to 60 characters. Invalid
  codes throw `Attribute code "docs-bad-code" is invalid. Please use only letters (a-z or A-Z), numbers (0-9) or
  underscore (_) in this field, and the first character should be a letter.` Use a vendor prefix. Codes that match a
  getter of `Magento\Catalog\Model\Product` are reserved, but only for `user_defined => true`: `price_info` threw
  `The attribute code 'price_info' is reserved by system.` with the option and was created without it.
- **REST doesn't check select values.** A `PUT` with an option ID that doesn't exist was stored and returned.
- **Category attributes need `category_form.xml`** to show in the Admin form, as above.
- **Storefront forms** don't render custom customer attributes. The form assignment makes the controller read and save
  the value and puts the field into the Admin form, but the input on the storefront is your own template.
- **Order of patches.** Declare module dependencies in `etc/module.xml` and patch dependencies in `getDependencies()`.
  A patch that uses an attribute set, group or attribute of another patch must depend on it.
- **After a patch**, run `bin/magento cache:flush`, and reindex when the attribute is searchable or filterable.

## Related pages

- [Database access and ORM](/docs/{{version}}/database-access-and-orm)
- [extension_attributes.xml](/docs/{{version}}/extension_attributes_xml)
- [db_schema.xml](/docs/{{version}}/db_schema_xml)
- [Scopes: websites, stores and store views](/docs/{{version}}/scopes-websites-stores-and-store-views)
- [CLI commands](/docs/{{version}}/cli-commands)
- [Web API overview](/docs/{{version}}/web-api-overview)
