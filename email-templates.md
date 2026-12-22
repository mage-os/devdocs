---
description: Add, override and customize transactional email templates in Mage-OS, use template directives, and send email from code with TransportBuilder.
keywords: Mage-OS, email templates, email_templates.xml, transactional email, TransportBuilder, template directives, order_new.html
---

# Email templates

[TOC]

Mage-OS renders transactional emails, such as the order confirmation or the password reset, from HTML template
files. A module registers its templates in `etc/email_templates.xml`. A theme can override a template file, and
admins can create custom templates under **Marketing > Communications > Email Templates**.

## Add a template to a module

### Register the template

Every template file needs an entry in `etc/email_templates.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Email:etc/email_templates.xsd">
    <template id="vendor_module_reminder_email_template" label="Item Reminder" file="item_reminder.html"
              type="html" module="Vendor_Module" area="frontend"/>
</config>
```

All six attributes are required. The `file` is looked up in `view/<area>/email/` of the `module`. The `id` is the
configuration path that selects the template, with `/` replaced by `_`: the path
`vendor_module/reminder/email_template` gives the id `vendor_module_reminder_email_template`.

`etc/config.xml` sets the defaults of that path and of the sender identity, which the
[send example](#content-send-an-email-from-code) reads. Without them, the example has no template to send:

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

[email_templates.xml](/docs/{{version}}/email_templates_xml) shows the matching `system.xml` fields, which let admins
pick a custom template and a sender. Both files are kept in the configuration cache: run
`bin/magento cache:clean config` after you change them.

### Write the template file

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

- `<!--@subject ... @-->` holds the subject line. Directives work in it.
- `<!--@vars ... @-->` lists variables with a label. The admin offers them under **Insert Variable** when someone
  customizes the template. It documents the variables; it doesn't limit what you pass.
- The two `{{template}}` lines include the header and footer that are configured for the store, so your email
  looks like the core emails.

Besides the variables you pass, every template can use `store`, `logo_url`, `logo_alt`, `logo_width`,
`logo_height`, `store_phone`, `store_hours` and `store_email`, and HTML templates also `template_styles`.

## Template directives

Directives are written in double curly braces. These are the ones you'll use most:

| Directive | Example | Effect |
|-----------|---------|--------|
| `var` | `{{var customer_name}}`, `{{var order.increment_id}}` | Prints a variable. A dot reads an array key or the data of an object. The value is HTML-escaped; `\|raw` prints it as is (only for trusted HTML), `\|nl2br` turns line breaks into `<br>`. |
| `trans` | `{{trans "Hello %name," name=$customer_name}}` | Translates the text and fills in the placeholders. Core templates add `\|raw` when the text itself contains HTML. |
| `depend` | `{{depend store_phone}}...{{/depend}}` | Renders the content only if the variable isn't empty. |
| `if` | `{{if customer_name}}...{{else}}...{{/if}}` | Renders the first part if the variable isn't empty, otherwise the part after `{{else}}`, which is optional. |
| `for` | `{{for item in items}}{{var item.name}}{{/for}}` | Repeats the content for every element of an array. |
| `template` | `{{template config_path="design/email/header_template"}}` | Includes the email template selected at a configuration path. |
| `layout` | `{{layout handle="sales_email_order_items" order_id=$order_id area="frontend"}}` | Renders a layout handle, here the item table of the order email. |
| `store` | `{{store url="customer/account/"}}` | URL of a page in the current store. |
| `view` | `{{view url="Magento_Email/logo_email.png"}}` | URL of a static view file. |
| `media` | `{{media url="wysiwyg/banner.png"}}` | URL of a file in `pub/media/`. |
| `config` | `{{config path="general/store_information/phone"}}` | A configuration value. Only the paths that **Insert Variable** offers are allowed. |
| `customVar` | `{{customVar code="support_hours"}}` | A custom variable from **System > Other Settings > Custom Variables**. |
| `css`, `inlinecss` | `{{inlinecss file="css/email-inline.css"}}` | Adds the CSS of a theme file to the email; `inlinecss` writes it into `style` attributes. |

Templates are processed in strict mode: `{{var}}` never calls a method. `{{var order.increment_id}}` and
`{{var order.getIncrementId()}}` both read `getData('increment_id')`, so a getter that computes its value, such
as `order.getCustomerName()`, prints nothing, and so does any other method call. Pass the values a template
needs as variables.

The sales emails set their variables in core code. To add one, observe the event that the sender dispatches before
rendering, such as `email_order_set_template_vars_before` (also `email_invoice_...`, `email_shipment_...`,
`email_creditmemo_...` and the `..._comment_...` variants), and set the value on its `transportObject`, a
`Magento\Framework\DataObject`: `$observer->getData('transportObject')->setData('delivery_note', $note)`. See
[Events and observers](/docs/{{version}}/events).

## Override a core template in a theme

Core templates live in the modules, for example the order confirmation in
`vendor/mage-os/module-sales/view/frontend/email/order_new.html` (`order_new_guest.html` for guest orders). To
change it for every store view that uses your theme, copy it into the theme under the module's name:

```text
app/design/frontend/<Vendor>/<theme>/Magento_Sales/email/order_new.html
```

Edit the copy and clean the cache (`bin/magento cache:clean`). Keep the `<!--@subject @-->` and `<!--@vars @-->`
blocks, and check the core file for changes when you upgrade Mage-OS.

## Style an email

Keep the header and footer directives from the example. Under **Content > Design > Configuration**, edit
the store view and expand **Transactional Emails** to select the header, footer and logo. The logo used in
email can differ from the storefront logo. Check the rendered URL and dimensions in a test message.

In Blank and Luma, the header includes `email-inline.css` for rules applied to individual elements and
`email.css` for rules that stay in a style block. See
[Email and print styles](/docs/{{version}}/styling-luma-themes-with-less#content-email-and-print-styles).
On Hyvä, `hyva-themes/magento2-email-module` enables Luma's email CSS processing. It comes with
`hyva-themes/magento2-default-theme`. The storefront Tailwind build doesn't supply the CSS for email.
See [Styling emails](https://docs.hyva.io/hyva-themes/building-your-theme/styling-emails.html).

## Edit templates in the Admin

Admins can change an email without a deployment:

1. Go to **Marketing > Communications > Email Templates** and click **Add New Template**.
2. Pick the template to start from, for example **New Order** (Magento_Sales), and click **Load Template**.
3. Enter a **Template Name**, change the **Template Subject** and **Template Content**, and save.
4. Select the new template where the email is configured, for example **Stores > Configuration > Sales > Sales
   Emails > Order > New Order Confirmation Template** (`sales_email/order/template`), in the scope it should
   apply to. Guest orders use **New Order Confirmation Template for Guest** (`sales_email/order/guest_template`)
   instead.

Custom templates are stored in the `email_template` table. They replace the file only where they're selected, so
a theme override still applies everywhere else.

## Send an email from code

Use `Magento\Framework\Mail\Template\TransportBuilder`. Read the template id and the sender identity from
configuration, so a custom template chosen in the Admin is used automatically. `Model/ReminderSender.php`:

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

- `setTemplateOptions()` needs the `area` and `store` the email is rendered for.
- `setFromByScope()` takes a sender identity such as `general` or `sales` from **Stores > Configuration >
  General > Store Email Addresses**. `setFrom()` is deprecated.
- `addCc()`, `addBcc()` and `setReplyTo()` add more recipients and a reply address.
- `Magento\Framework\Translate\Inline\StateInterface` suspends inline translation while the email is rendered,
  so no translation markup ends up in it. Resume it in `finally`, even when sending fails.
- `sendMessage()` sends at once, in the current request. If the transport fails, it logs the cause and throws
  `Magento\Framework\Exception\MailException` ("Transport error: Unable to send mail at this time.").

## Send from a background process

Pass the store view ID of the order or customer into `ReminderSender::send()`. A CLI command may have no
area and a cron job runs in `crontab`. Inject `Magento\Framework\App\State` as `$state` and use the sender
above as `$sender`.

```php
$state->emulateAreaCode(
    \Magento\Framework\App\Area::AREA_FRONTEND,
    fn () => $sender->send($email, $customerName, $itemName, $storeId)
);
```

The template options select the store view for design and translation. Let the email template apply its own
store emulation. Translate static phrases with `{{trans}}` so they use the target locale. On Mage-OS 4.1.0,
adding `"Hello %name,","Hallo %name,"` to `i18n/de_DE.csv` rendered **Hallo Casey,** for the German store
view and **Hello Casey,** for the English one in the same process. For text you must prepare separately, see
[Internationalization](/docs/{{version}}/i18n#content-use-another-store-view-in-a-background-process).

## Attach a file

`TransportBuilder` has no `addAttachment()` method in Mage-OS 4.2.0. With the bundled mail implementation,
assign the result of the chain ending at `getTransport()` to `$transport`. Before sending, wrap the existing
body and the attachment in a Symfony MIME multipart message. Keep this code inside the sender's `try` block.

```php
$message = $transport->getMessage();
if (!$message instanceof \Magento\Framework\Mail\EmailMessage) {
    throw new \LogicException('The configured transport needs its own attachment adapter.');
}
$mail = $message->getSymfonyMessage();
$attachment = new \Symfony\Component\Mime\Part\DataPart("sku,qty\nABC,1\n", 'items.csv', 'text/csv');
$mail->setBody(new \Symfony\Component\Mime\Part\Multipart\MixedPart($mail->getBody(), $attachment));
$transport->sendMessage();
```

This relies on the concrete message class. Keep it in one adapter and test it again if you change mail
providers. Inspect the raw message for `multipart/mixed`, the original HTML and `items.csv`. Generate the
attachment from data the recipient may see. Limit the size and keep the filename independent of user input.

### Attachments built with MimePartInterfaceFactory

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, extensions that build their attachments with
> `MimePartInterfaceFactory` send the email without them, and nothing is logged
> ([mageos-magento2#584](https://github.com/mage-os/mageos-magento2/issues/584)).
> The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/585) is
> unreleased.

Many extensions create one part for the body and one for each attachment, and
pass them all to `MimeMessageInterfaceFactory`:

```php
$body = $this->mimePartFactory->create(['content' => $html, 'type' => 'text/html']);
$attachment = $this->mimePartFactory->create([
    'content' => $pdf,
    'type' => 'application/pdf',
    'fileName' => 'invoice.pdf',
    'disposition' => 'attachment',
    'encoding' => 'base64',
]);
$mimeMessage = $this->mimeMessageFactory->create(['parts' => [$body, $attachment]]);
```

The affected releases keep only the first part. With the fix, the first
`text/plain` or `text/html` part is the body, and every part of another type is
attached. Any further `text/plain` or `text/html` part is still dropped. Give a
text file the type `application/octet-stream` to attach it.

The fix also repairs `getPartContent()` and `getPartHeadersAsArray()` of
`MimeMessageInterface`, which could fail with a PHP error. `getPartHeaders()` and
`getPartHeadersAsArray()` now return all headers of a part, including
`Content-Type` and `Content-Disposition`.

To backport the fix, create a patch for `mage-os/framework` from a clone of
`mage-os/mageos-magento2` next to your project. Run these commands from the
project root.

```bash
mkdir -p patches
git -C ../mageos-magento2 diff --relative=lib/internal/Magento/Framework \
    '289773bdc179^1' 289773bdc179 -- '*Mail/MimeMessage.php' > patches/mail-attachments.patch
```

[Apply the patch with Composer](/docs/{{version}}/recommended-development-workflows#content-patch-code-in-vendor),
then send an email with the extension and check the attachment in your mail
catcher.

### Diagnose missing content and senders

| Symptom | Check |
|---|---|
| `Email template is not defined.` | Compare the effective identifier with `etc/email_templates.xml`. For a numeric ID, check the selected Admin template still exists. Clean the configuration cache after changing XML. |
| `Invalid sender data` | Check the identity code and its name and address under `trans_email/ident_<code>` for the target scope. A missing identity and an invalid email address can fail at different stages. |
| A value is blank | Inspect the keys passed to `setTemplateVars()`. Pass a scalar or an array of the required fields. Strict mode can't call a getter to calculate a missing value. |

## Preview and test

**Preview in the Admin.** Go to **Marketing > Communications > Email Templates** and click **Add New Template**.
Select the template under **Load Default Template**, for example **Item Reminder** for the sample above, click **Load
Template**, then **Preview Template**. For a saved custom template, use **Preview** in the grid. The preview opens in a
new window and renders the content with the design of the default store view, including the configured header and
footer. It doesn't pass any variables and doesn't show the subject: for the sample, it shows the Luma header, "Hello ,"
and "is waiting for you.". Use it to check the layout, and send a real email to check the content.

**Send a test email.** Call the sender class from the command line with n98-magerun2, which ships with Mage-OS:

```bash
vendor/bin/n98-magerun2 dev:console -n -a frontend -e '$di->get(\Vendor\Module\Model\ReminderSender::class)->send("jane@example.com", "Jane Doe", "Fusion Backpack", 1);'
```

On Warden, every email the store sends lands in Mailpit at `https://webmail.warden.test/`, because the PHP containers
deliver PHP's `sendmail_path` to it; see
[Catch outgoing email](/docs/{{version}}/recommended-development-workflows#content-catch-outgoing-email). On a Mage-OS
4.0.0 test store on Warden, the command printed `= null` and Mailpit showed this message:

```text
From: Owner <owner@example.com>
To: Jane Doe <jane@example.com>
Subject: Your item at Main Website Store

Hello Jane Doe,

Fusion Backpack is waiting for you.
```

The sender is the `general` identity, whose default name and address are "Owner" and `owner@example.com`.

**Disable sending.** **Stores > Configuration > Advanced > System > Mail Sending Settings > Disable Email
Communications** (`system/smtp/disable`) stops every email without an error: `sendMessage()` returns and nothing is
sent. With `bin/magento config:set system/smtp/disable 1`, the command above printed `= null` as before, and no message
arrived in Mailpit. Check this setting first when no email arrives.

## Mail transport

Mage-OS sends mail with Symfony Mailer (`Magento\Email\Model\Transport`). **Stores > Configuration > Advanced >
System > Mail Sending Settings** (`system/smtp/*`) chooses the **Transport**: `sendmail` (the default, through PHP's
`sendmail_path`) or `smtp` with **Host**, **Port**, **Username**, **Password**, **Auth** and **SSL**. Outside Warden,
point the SMTP settings to a mail catcher to test without sending real email.

From Mage-OS 4.2.0, **Local Domain** (`system/smtp/local_domain`) sets the domain name or IP address that Mage-OS sends
in the SMTP `EHLO` greeting. Left empty, Mage-OS sends `[127.0.0.1]`, which some relays, such as Google's SMTP relay,
reject. Like the host and port, the value can be set per environment with
`bin/magento config:set --lock-env system/smtp/local_domain shop.example.com`.

With **Stores > Configuration > Sales > Sales Emails > General Settings > Asynchronous sending**
(`sales_email/general/async_sending`), order, invoice, shipment and credit memo emails aren't sent when the document is
saved. The cron jobs `sales_send_order_emails`, `sales_send_order_invoice_emails`,
`sales_send_order_shipment_emails` and `sales_send_order_creditmemo_emails` send them every minute, at most
**Limit per cron run** (50 by default) each.

## Related pages

- [email_templates.xml](/docs/{{version}}/email_templates_xml)
- [system.xml](/docs/{{version}}/system_xml)
- [Theme development](/docs/{{version}}/theme-development)
- [Internationalization (i18n)](/docs/{{version}}/i18n)
