---
description: system.xml reference for Mage-OS. Add tabs, sections, groups and fields to Stores > Configuration, with source and backend models, depends and ACL.
keywords: Mage-OS, system.xml, store configuration, section, group, field, source_model, backend_model, depends, config_path, canRestore
---

# system.xml

[TOC]

`system.xml` adds tabs, sections, groups and fields to **Stores > Configuration** in the Admin.
`Magento\Config\Model\Config\Structure` reads it. Saved values are stored in the `core_config_data` table, and the
default values come from the module's [etc/config.xml](/docs/{{version}}/config_xml). The structure is cached in the
`config` cache, so run `bin/magento cache:clean config` after a change.

## Location and merging

- Path: `<module>/etc/adminhtml/system.xml`. A large file can be split:
  `<include path="Vendor_Module::system/payment.xml"/>` loads `etc/adminhtml/system/payment.xml`, whose root element is
  `<include>` (schema `urn:magento:module:Magento_Config:etc/system_include.xsd`). `Magento_Paypal` uses this.
- Files merge by `tab` `id`, `section` `id`, `group` `id`, `field` `id` and `depends/field` `id`. If you reuse a core
  `id`, your element merges into the core one; a `section id="general"` with your own `<tab>` moves the core General
  section to your tab. Use your own ids.
- Schema: `urn:magento:module:Magento_Config:etc/system_file.xsd`.
- A field's value is stored under the path `<section id>/<group id>/<field id>`, for example
  `vendor_faq/general/enabled`. In nested groups, every group `id` is part of the path.

## Example

A module with its own tab and section. `etc/adminhtml/system.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Config:etc/system_file.xsd">
    <system>
        <tab id="vendor" translate="label" sortOrder="400">
            <label>Vendor</label>
        </tab>
        <section id="vendor_faq" translate="label" type="text" sortOrder="10"
                 showInDefault="1" showInWebsite="1" showInStore="1">
            <label>FAQ</label>
            <tab>vendor</tab>
            <resource>Vendor_Module::faq_config</resource>
            <group id="general" translate="label" type="text" sortOrder="10"
                   showInDefault="1" showInWebsite="1" showInStore="1">
                <label>General</label>
                <field id="enabled" translate="label" type="select" sortOrder="10"
                       showInDefault="1" showInWebsite="1" showInStore="1" canRestore="1">
                    <label>Enable FAQ</label>
                    <source_model>Magento\Config\Model\Config\Source\Yesno</source_model>
                </field>
                <field id="layout" translate="label comment" type="select" sortOrder="20"
                       showInDefault="1" showInWebsite="1" showInStore="1" canRestore="1">
                    <label>List Layout</label>
                    <comment>How questions are shown on the FAQ page.</comment>
                    <source_model>Vendor\Module\Model\Config\Source\ListLayout</source_model>
                    <depends>
                        <field id="enabled">1</field>
                    </depends>
                </field>
                <field id="page_size" translate="label" type="text" sortOrder="30"
                       showInDefault="1" showInWebsite="1" showInStore="1" canRestore="1">
                    <label>Questions per Page</label>
                    <validate>required-entry validate-digits validate-greater-than-zero</validate>
                    <depends>
                        <field id="enabled">1</field>
                    </depends>
                </field>
            </group>
            <group id="api" translate="label" type="text" sortOrder="20" showInDefault="1">
                <label>Search Service</label>
                <field id="api_key" translate="label" type="obscure" sortOrder="10" showInDefault="1">
                    <label>API Key</label>
                    <backend_model>Magento\Config\Model\Config\Backend\Encrypted</backend_model>
                </field>
                <field id="endpoint" translate="label" type="text" sortOrder="20" showInDefault="1">
                    <label>Endpoint URL</label>
                    <validate>validate-url</validate>
                    <config_path>vendor_faq/api/url</config_path>
                </field>
            </group>
        </section>
    </system>
</config>
```

- The section has its own tab and `id`, so nothing merges into core sections.
- `layout` and `page_size` are only shown when `enabled` is Yes.
- `api_key` is shown as a password field and stored encrypted.
- `endpoint` was renamed from an older field `url`;
  `config_path` keeps reading and writing the old path `vendor_faq/api/url`.

The section is visible only to Admin users whose role allows `Vendor_Module::faq_config`. Declare that resource in
`etc/acl.xml` below `Magento_Config::config`, as the [acl.xml example](/docs/{{version}}/acl_xml#content-example) does
for its configuration section.

Default values go into `etc/config.xml`. The "Use system value" checkbox (`canRestore="1"`) restores these values:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Store:etc/config.xsd">
    <default>
        <vendor_faq>
            <general>
                <enabled>0</enabled>
                <layout>accordion</layout>
                <page_size>20</page_size>
            </general>
            <api>
                <url>https://search.example.com/v1</url>
            </api>
        </vendor_faq>
    </default>
</config>
```

The source model of the `layout` field implements `Magento\Framework\Data\OptionSourceInterface`. The older
`Magento\Framework\Option\ArrayInterface` is deprecated.

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Config\Source;

use Magento\Framework\Data\OptionSourceInterface;

class ListLayout implements OptionSourceInterface
{
    /**
     * @return array<int, array{value: string, label: \Magento\Framework\Phrase}>
     */
    public function toOptionArray(): array
    {
        return [
            ['value' => 'accordion', 'label' => __('Accordion')],
            ['value' => 'list', 'label' => __('Plain list')],
        ];
    }
}
```

## Reference

### config and system

`config` is the root element and contains exactly one `system` element. `system` contains `tab`, `section` and `include`
elements in any order.

### tab

A heading in the left column of the configuration page. Contains one `label`.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `id` | yes | Tab id. Allowed characters: `[a-zA-Z0-9_]`, at least 2. Core tabs: `general`, `catalog`, `customer`, `sales`, `service`, `advanced`, `security`. |
| `translate` | no | `label` to translate the label. |
| `sortOrder` | no | Position (number). |
| `class` | no | CSS class of the tab. |

### Attributes of section, group and field

| Attribute | Required | Description |
|-----------|----------|-------------|
| `id` | yes | Allowed characters: `[a-zA-Z0-9_]`, at least 2. Part of the config path. |
| `translate` | no | Child elements to translate, for example `label` or `label comment`. |
| `type` | no | For fields, the input type (see [Field types](#content-field-types)). Sections and groups use `text`. |
| `sortOrder` | no | Position among siblings (number). |
| `showInDefault` | no | `1` shows the element in the Default Config scope. |
| `showInWebsite` | no | `1` shows the element in website scope. |
| `showInStore` | no | `1` shows the element in store view scope. |
| `canRestore` | no | Fields only. `1` adds the "Use system value" checkbox, which falls back to the value from `config.xml`. |
| `extends` | no | Path of another element whose definition this one copies and extends. |
| `advanced` | no | Boolean. No core `system.xml` uses it. |

### section

Child of `system`. A page of the configuration. Child elements:

| Element | Description |
|---------|-------------|
| `label` | Name in the tab. |
| `tab` | `id` of the tab the section appears in. |
| `resource` | ACL resource that an admin user needs to see and save the section, for example `Vendor_Module::faq_config`. |
| `group` | A fieldset on the page. |
| `class`, `header_css` | CSS classes of the section. |
| `frontend_model` | Block class that renders the section. |
| `include` | Include another file (`path="Vendor_Module::system/file.xml"`). |

### group

Child of `section` or of another `group`. Rendered as a collapsible fieldset. Child elements:

| Element | Description |
|---------|-------------|
| `label`, `comment` | Heading and text below it. |
| `field`, `group` | Fields and nested groups. |
| `depends` | Show the whole group only for certain values of other fields. |
| `frontend_model` | Block class that renders the group. |
| `fieldset_css` | CSS class of the fieldset. |
| `clone_model`, `clone_fields` | Repeat the group's fields for each item that the clone model returns. |
| `help_url`, `more_url`, `demo_link` | Links shown with the group. |
| `hide_in_single_store_mode` | `1` hides the group in single-store mode. |
| `attribute` | Extra data for the renderer (`type` attribute required). |
| `include` | Include another file. |

### field

Child of `group`. Child elements:

| Element | Description |
|---------|-------------|
| `label`, `comment`, `tooltip`, `hint` | Texts. `comment` may take a `model` attribute with a class that generates the text. |
| `source_model` | Class implementing `Magento\Framework\Data\OptionSourceInterface` that returns the options of `select` and `multiselect` fields. Core examples: `Magento\Config\Model\Config\Source\Yesno`, `Magento\Config\Model\Config\Source\Enabledisable`, `Magento\Config\Model\Config\Source\Email\Identity`. |
| `options` | Inline options instead of a source model: `<options><option label="Accordion">accordion</option></options>`. |
| `backend_model` | Class that processes the value on save and load, for example `Magento\Config\Model\Config\Backend\Encrypted` (encrypts), `Magento\Config\Model\Config\Backend\Serialized\ArraySerialized` (rows of a dynamic table), `Magento\Config\Model\Config\Backend\Image` and `Magento\Config\Model\Config\Backend\File` (uploads). |
| `frontend_model` | Block class that renders the field, for example a dynamic table. |
| `frontend_class` | CSS class of the input. |
| `validate` | Space-separated Admin form validation rules, for example `required-entry validate-digits validate-url`. |
| `config_path` | Store the value under another path. Exactly three segments: `section/group/field`. |
| `depends` | Show the field only for certain values of other fields. |
| `can_be_empty` | `1` lets a `multiselect` be saved with nothing selected. |
| `if_module_enabled` | Show the field only if this module is enabled. |
| `upload_dir` | Target directory of `image` and `file` uploads; attributes `config` and `scope_info`. |
| `base_url` | Base URL of uploaded files; attributes `type` and `scope_info`. |
| `button_url`, `button_label` | Target and label of a button field. |
| `more_url`, `demo_url` | Links shown with the field. |
| `hide_in_single_store_mode` | `1` hides the field in single-store mode. |
| `source_service`, `attribute`, `requires` | Options from a service, extra renderer data and required fields. |

To validate a value on save, give the field a backend model that extends `Magento\Framework\App\Config\Value` and
throw a `Magento\Framework\Exception\LocalizedException` from `beforeSave()`. The Admin shows the message and doesn't
save the section.

### depends

Child of `group` or `field`. Contains
`field` elements; the element is shown only if all of them match. The text of each `field` is the value it must have.

| Attribute (of `depends/field`) | Required | Description |
|-----------|----------|-------------|
| `id` | yes | A field in the same group (`enabled`), a full path (`vendor_faq/general/enabled`) or a path with `*` for the current section or group (`*/general/enabled`). |
| `separator` | no | Splits the text into several allowed values, for example `separator=","` with `grid,list`. |
| `negative` | no | `1` inverts the condition: show the element unless the field has one of the values. |

### Field types

`type` takes the element types of `Magento\Framework\Data\Form\Element\Factory`. The usual ones in configuration are
`text`, `textarea`, `select`, `multiselect`, `obscure` (masked, combine it with the `Encrypted` backend model),
`password`, `image`, `file`, `time`, `label` and `editor`.

## Read the values

Read values with `Magento\Framework\App\Config\ScopeConfigInterface`. A store view without its own value gets the value
of its website, and a website without one gets the default value, so `SCOPE_STORE` with a store ID returns the value
that applies to that store view. To read a website value, pass `ScopeInterface::SCOPE_WEBSITE` and a website ID or code.
The value of a field with the `Encrypted` backend model comes back decrypted if you declare the same backend model for
its path in `etc/config.xml`, as
[Best practices for secure development](/docs/{{version}}/best-practices-for-secure-development) shows. Without that
declaration you get the encrypted string.

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\App\Config\ScopeConfigInterface;
use Magento\Store\Model\ScopeInterface;

class Config
{
    private const XML_PATH_ENABLED = 'vendor_faq/general/enabled';
    private const XML_PATH_PAGE_SIZE = 'vendor_faq/general/page_size';

    public function __construct(
        private readonly ScopeConfigInterface $scopeConfig
    ) {
    }

    public function isEnabled(?int $storeId = null): bool
    {
        return $this->scopeConfig->isSetFlag(self::XML_PATH_ENABLED, ScopeInterface::SCOPE_STORE, $storeId);
    }

    public function getPageSize(?int $storeId = null): int
    {
        return (int) $this->scopeConfig->getValue(self::XML_PATH_PAGE_SIZE, ScopeInterface::SCOPE_STORE, $storeId);
    }
}
```

Set values from the command line, for example in deployment scripts:

```bash
bin/magento config:set vendor_faq/general/enabled 1
bin/magento config:set --scope=websites --scope-code=base vendor_faq/general/page_size 10
bin/magento config:show vendor_faq/general/enabled
```

`config:set` only accepts paths that a `system.xml` declares; for a field with
`config_path`, the value is stored under that path. `config:set --lock-env` writes the value to `app/etc/env.php` and
`--lock-config` to `app/etc/config.php`; locked fields can't be changed in the Admin.
[Lock a setting in a file](/docs/{{version}}/basic-configuration#content-lock-a-setting-in-a-file) explains the options
and their known bugs. Values can also come from `CONFIG__DEFAULT__<PATH>` environment variables, and
`bin/magento app:config:dump` exports them to the files; see
[Environment variables](/docs/{{version}}/basic-configuration#content-environment-variables) and
[Which value wins](/docs/{{version}}/basic-configuration#content-which-value-wins).

## Related pages

- [acl.xml](/docs/{{version}}/acl_xml)
- [menu.xml](/docs/{{version}}/menu_xml)
- [Basic configuration](/docs/{{version}}/basic-configuration)
- [CLI commands](/docs/{{version}}/cli-commands)
- [Working with Adminhtml](/docs/{{version}}/working-with-adminhtml)
