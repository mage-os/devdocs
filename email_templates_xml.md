---
description: Reference for email_templates.xml in Mage-OS. Register email templates, write the template file with subject and variables, and send it.
keywords: Mage-OS, email_templates.xml, email template, TransportBuilder, sender identity, trans_email, email subject, template variables
---

# email_templates.xml

[TOC]

`etc/email_templates.xml` registers file-based email templates: an id, a label for the Admin and the HTML or
text file that holds the subject and the body. Registered templates can be loaded as a starting point for a
custom template in the Admin, and appear as the "(Default)" option of configuration fields that select an
email template. The files are read by `Magento\Email\Model\Template\Config\Reader` and cached in the `config`
cache, so run `bin/magento cache:flush` after a change.

## Location and merging

- Declaration: `<module>/etc/email_templates.xml`. There are no area-specific variants.
- Files are merged by template `id`.
- Template file: `<module>/view/<area>/email/<file>`, where `<area>` is the `area` of the template. A theme
  overrides it at `app/design/<area>/<Vendor>/<theme>/<Module_Name>/email/<file>`.
- Schema: `urn:magento:module:Magento_Email:etc/email_templates.xsd`.

## Example

`etc/email_templates.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Email:etc/email_templates.xsd">
    <template id="vendor_module_reminder_email_template" label="Item Reminder" file="item_reminder.html"
              type="html" module="Vendor_Module" area="frontend"/>
</config>
```

`view/frontend/email/item_reminder.html`:

```html
<!--@subject {{trans "Your item at %store_name" store_name=$store.frontend_name}} @-->
<!--@vars {
"var customer_name":"Customer Name",
"var item_name":"Item Name",
"var store.frontend_name":"Store Name"
} @-->

{{template config_path="design/email/header_template"}}

<p>{{trans "Hello %name," name=$customer_name}}</p>
<p>{{trans "%item is waiting for you." item=$item_name}}</p>

{{template config_path="design/email/footer_template"}}
```

The template id is the configuration path that selects the template, `vendor_module/reminder/email_template`, with `/`
replaced by `_`. `etc/config.xml` sets the defaults of that path and of the sender
([config.xml](/docs/{{version}}/config_xml) describes the file):

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Store:etc/config.xsd">
    <default>
        <vendor_module>
            <reminder>
                <email_template>vendor_module_reminder_email_template</email_template>
                <email_identity>general</email_identity>
            </reminder>
        </vendor_module>
    </default>
</config>
```

The matching fields in group `reminder` of section `vendor_module` in `etc/adminhtml/system.xml`:

```xml
<field id="email_template" translate="label" type="select" sortOrder="10" showInDefault="1" showInWebsite="1"
       showInStore="1">
    <label>Email Template</label>
    <source_model>Magento\Config\Model\Config\Source\Email\Template</source_model>
</field>
<field id="email_identity" translate="label" type="select" sortOrder="20" showInDefault="1" showInWebsite="1"
       showInStore="1">
    <label>Email Sender</label>
    <source_model>Magento\Config\Model\Config\Source\Email\Identity</source_model>
</field>
```

`Magento\Config\Model\Config\Source\Email\Template` builds the "(Default)" option from the field's path, so
the template id has to follow the path convention. The other options are the custom templates created in the
admin.

## Reference

### config

Root element. Contains one or more `<template>` elements.

### template

An empty element; everything is in the attributes, and all of them are required.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `id` | yes | Template id, used in code and stored in configuration. Use the configuration path that selects the template with `/` replaced by `_`. |
| `label` | yes | Name of the template in the Admin. It's translated. |
| `file` | yes | File name inside `view/<area>/email/`. |
| `type` | yes | `html` or `text`. |
| `module` | yes | Module that holds the file, for example `Vendor_Module`. |
| `area` | yes | `frontend` or `adminhtml`: the area whose `view/<area>/email/` directory and themes hold the file. |

## The template file

These comment blocks at the top of the file are read and then removed from the body:

| Block | Purpose |
|-------|---------|
| `<!--@subject ... @-->` | Subject line. Directives such as `{{trans}}` and `{{var}}` work here. |
| `<!--@vars {...} @-->` | Map of variables to labels, offered by **Insert Variable** when an admin customizes the template. It documents the variables; it doesn't limit what you pass. |
| `<!--@styles ... @-->` | CSS for the template. |

Comments in `{* ... *}` are removed as well. The body uses template directives: `{{var name}}` prints a
variable (`{{var data.key}}` reads an array key or `DataObject` data), `{{trans "Text %x" x=$name}}`
translates, and `{{template config_path="design/email/header_template"}}` includes the configured header or
footer. Besides the variables you pass, every template gets `store`, `logo_url`, `logo_alt`, `logo_width`,
`logo_height`, `store_phone`, `store_hours` and `store_email`.

## Sender identities

The sender isn't part of the template. A configuration field with the source model
`Magento\Config\Model\Config\Source\Email\Identity` stores one of the identities from
**Stores > Configuration > General > Store Email Addresses**: `general`, `sales`, `support`, `custom1` or
`custom2`. Their name and address are stored under `trans_email/ident_<identity>/name` and
`trans_email/ident_<identity>/email`.

## Send the email

`Magento\Framework\Mail\Template\TransportBuilder` loads the template, renders it and resolves the identity:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model;

use Magento\Framework\App\Area;
use Magento\Framework\App\Config\ScopeConfigInterface;
use Magento\Framework\Mail\Template\TransportBuilder;
use Magento\Framework\Translate\Inline\StateInterface;
use Magento\Store\Model\ScopeInterface;

class ReminderSender
{
    private const XML_PATH_TEMPLATE = 'vendor_module/reminder/email_template';
    private const XML_PATH_IDENTITY = 'vendor_module/reminder/email_identity';

    public function __construct(
        private readonly TransportBuilder $transportBuilder,
        private readonly StateInterface $inlineTranslation,
        private readonly ScopeConfigInterface $scopeConfig
    ) {
    }

    public function send(string $email, string $customerName, string $itemName, int $storeId): void
    {
        $this->inlineTranslation->suspend();
        try {
            $this->transportBuilder
                ->setTemplateIdentifier($this->getConfig(self::XML_PATH_TEMPLATE, $storeId))
                ->setTemplateOptions(['area' => Area::AREA_FRONTEND, 'store' => $storeId])
                ->setTemplateVars(['customer_name' => $customerName, 'item_name' => $itemName])
                ->setFromByScope($this->getConfig(self::XML_PATH_IDENTITY, $storeId), $storeId)
                ->addTo($email, $customerName)
                ->getTransport()
                ->sendMessage();
        } finally {
            $this->inlineTranslation->resume();
        }
    }

    private function getConfig(string $path, int $storeId): string
    {
        return (string) $this->scopeConfig->getValue($path, ScopeInterface::SCOPE_STORE, $storeId);
    }
}
```

Reading the template id from configuration means a custom template chosen in the Admin is used
automatically. Inline translation is suspended so that no translation markup ends up in the email.

## Related pages

- [Email templates](/docs/{{version}}/email-templates)
- [system.xml](/docs/{{version}}/system_xml)
- [Theme development](/docs/{{version}}/theme-development)
- [Internationalization (i18n)](/docs/{{version}}/i18n)
