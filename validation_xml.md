---
description: validation.xml reference for Mage-OS. Add validation rules to the customer and address save groups, or declare validators for your own entities.
keywords: Mage-OS, validation.xml, validator, Magento\Framework\Validator\Factory, customer validation, entity_constraints, property_constraints, AbstractValidator
---

# validation.xml

[TOC]

`etc/validation.xml` declares validators for entities: named rules, each a list of constraint classes, and groups
that combine rules. Code asks `Magento\Framework\Validator\Factory::createValidator('<entity>', '<group>')` for the
validator of a group and runs it. In Mage-OS 4.2, core uses it for customers and customer addresses: their resource
models validate the group `save` before they save, so a module can add its own checks to every save through the
customer repository, which the storefront, the Admin and the REST API use. `Magento\Framework\Validator\Config`
reads the files.

## Location and merging

- Path: `<module>/etc/validation.xml`. There are no area-specific variants.
- Files merge by entity `name`, rule `name`, constraint `class`, property `name`, group `name` and `use` `rule`. A
  module adds a rule to a core group by repeating the entity and the group with only its `use`.
- The files are read when a validator is created. On the test store, a change took effect without a cache flush.
- Schema: `urn:magento:framework:Validator/etc/validation.xsd`.

## Example

A module that refuses customer email addresses of a blocked domain. `etc/validation.xml`:

```xml
<?xml version="1.0"?>
<validation xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
            xsi:noNamespaceSchemaLocation="urn:magento:framework:Validator/etc/validation.xsd">
    <entity name="customer">
        <rules>
            <rule name="vendor_check_email_domain">
                <entity_constraints>
                    <constraint alias="vendor_email_domain" class="Vendor\Module\Model\Validator\EmailDomain"/>
                </entity_constraints>
            </rule>
        </rules>
        <groups>
            <group name="save">
                <uses>
                    <use rule="vendor_check_email_domain"/>
                </uses>
            </group>
        </groups>
    </entity>
</validation>
```

The validator extends `Magento\Framework\Validator\AbstractValidator`. It receives the customer model:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Validator;

use Magento\Customer\Model\Customer;
use Magento\Framework\Validator\AbstractValidator;

class EmailDomain extends AbstractValidator
{
    private const BLOCKED_DOMAINS = ['example.org'];

    /**
     * @param Customer $customer
     */
    public function isValid($customer): bool
    {
        $this->_clearMessages();
        $domain = strtolower(substr(strrchr((string) $customer->getEmail(), '@'), 1));
        if (in_array($domain, self::BLOCKED_DOMAINS, true)) {
            $this->_addMessages([['email' => __('Email addresses at %1 can\'t be used.', $domain)]]);
        }

        return !$this->hasMessages();
    }
}
```

`CustomerRepositoryInterface::save()` of a new customer then failed for `jane@example.org` and saved
`jane.doe@example.com`:

```text
Magento\Framework\Validator\Exception: Email addresses at example.org can't be used.
Magento\Customer\Model\Data\Customer saved, id 201
```

Add each message as an array keyed by the field, as above and as the core validators do. A flat list of messages
still failed the save, but with an empty exception message, because `Magento\Framework\Validator\Exception` reads the
messages field by field.

## Reference

### validation

The root element. Contains one or more `entity` elements.

### entity

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Entity code that code passes to `createValidator()`. Core: `customer`, `customer_address` (`Magento_Customer`) and `eav_entity` (`Magento_Eav`). |

Contains an optional `rules` element and an optional `groups` element, in this order.

### rules and rule

`rules` contains `rule` elements, each with a required `name`, unique within the entity. A `rule` contains
`property_constraints` and `entity_constraints` elements:

- `entity_constraints` contains `constraint` elements. Their validator receives the whole object.
- `property_constraints` contains `property` elements with a required `name`, each with `constraint` elements. Their
  validator receives the value of that property.

### constraint

| Attribute | Required | Description |
|-----------|----------|-------------|
| `class` | yes | Validator class, implementing `Magento\Framework\Validator\ValidatorInterface`, usually by extending `Magento\Framework\Validator\AbstractValidator`. |
| `alias` | no | Name of the constraint. |

A `constraint` can contain, in any number and order:

- `argument` elements: constructor arguments of the validator. An argument holds text, `option` elements (with an
  optional `name`) for an array, or one `callback`.
- `method` elements with a required `name` and `argument` children: methods that are called on the validator after it
  is created.
- `callback` elements with the required attributes `class` and `method`: a method that is called with the validator,
  to configure it.

### groups, group and use

`groups` contains `group` elements.

| Attribute (of `group`) | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Group name that code passes to `createValidator()`, such as `save`. |
| `builder` | no | Class that builds the validator, extending `Magento\Framework\Validator\Builder`. |

A `group` contains one `uses` element with `use` elements. The `rule` attribute of a `use` names a rule of the same
entity.

Everything on this page was run on Mage-OS 4.0.0 in developer mode, with customers saved through
`CustomerRepositoryInterface`. Mage-OS 4.1.0 and 4.2.0 don't change the validator framework.

## Related pages

- [di.xml](/docs/{{version}}/di_xml)
- [Create attributes with data patches](/docs/{{version}}/create-attributes-with-data-patches)
