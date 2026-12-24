---
description: The 15 MageOS_ modules and the bundled third-party modules in Mage-OS 4.2.0, with what each one does and a link to its page.
keywords: Mage-OS modules, MageOS_RMA, MageOS_PasskeyAuth, MageOS_Seo, MageOS_Aeo, MageOS_Faq, MageOS_ShoppingFeed, MageOS_AiBase, admin activity log, bundled modules
---

# Mage-OS modules

[TOC]

Mage-OS 4.2.0 adds 15 modules with the `MageOS_` prefix to Magento Open Source 2.4.9 and bundles a few third-party
modules. Each `MageOS_` module lives in its own repository under [github.com/mage-os](https://github.com/mage-os) and is
installed to `vendor/mage-os/module-<name>/`. The pages in this section describe what each module does, where its
settings are, which commands, cron jobs and tables it has, how to extend it and how to turn it off. Every page was
written from the module source and tested on a Mage-OS 4.0.0 store. Mage-OS 4.1.0 ships the same module versions, except
that [RMA](/docs/{{version}}/mage-os-module-rma) and
[Automatic Translation](/docs/{{version}}/mage-os-module-ai-base-and-automatic-translation) are newer; their pages cover
the changes. The M137 Admin theme has a small CSS fix in 4.1.0 (version 1.3.6). The 4.2.0 test store has RMA 2.6.2,
Automatic Translation 2.4.3 and AI Base 1.1.0. Mago pulls in AI Base as a dependency. For storefront
checks on Mage-OS 4.1.0 with Hyvä 1.5.7, see
[Choosing a frontend stack](/docs/{{version}}/choosing-a-frontend-stack#content-extension-compatibility).

See the [bundled module quick reference](/docs/{{version}}/mage-os-module-quick-reference)
for the versions, default settings, cron jobs and database tables in 4.2.0.
To list enabled modules from the bundled vendors, run the following command.

```bash
bin/magento module:status --enabled | grep -E '^(MageOS_|Aligent_|AvS_|Creatuity_|Element119_|Elgentos_|MagoAssistant_|Swissup_)'
```

## Storefront and customers

| Module | What it does | Page |
| ------ | ------------ | ---- |
| `MageOS_RMA` | Return requests for customers, guests and the Admin, with statuses, comments, attachments, emails, REST and GraphQL. | [Returns (RMA)](/docs/{{version}}/mage-os-module-rma) |
| `MageOS_PasskeyAuth` | Passwordless storefront sign-in with WebAuthn passkeys, and a Passkey provider for Admin two-factor login. | [Passkey authentication](/docs/{{version}}/mage-os-module-passkey-auth) |
| `MageOS_ThemeOptimization` | Speculation rules, view transitions and bfcache headers for the storefront. | [Theme optimization](/docs/{{version}}/mage-os-module-theme-optimization) |
| `MageOS_PageBuilderWidget`, `MageOS_PageBuilderTemplateImportExport` | A CMS Widget content type for Page Builder, and export, import and Dropbox sync of Page Builder templates. | [Page Builder modules](/docs/{{version}}/mage-os-module-page-builder-widget-and-template-import-export) |

## SEO, AI visibility and feeds

| Module | What it does | Page |
| ------ | ------------ | ---- |
| `MageOS_Seo` | JSON-LD, Open Graph tags, robots meta, hreflang and an XML sitemap generator, with the Organization record the other modules use. | [SEO](/docs/{{version}}/mage-os-module-seo) |
| `MageOS_Aeo` | Per-store-view `llms.txt`, `llms-full.txt` and `llms.jsonl` documents and AI crawler rules in `robots.txt`, all off until switched on. | [AI engine optimization](/docs/{{version}}/mage-os-module-aeo) |
| `MageOS_Faq` | An FAQ Manager, a widget and a Page Builder element that render FAQ groups with matching FAQPage JSON-LD. | [FAQ](/docs/{{version}}/mage-os-module-faq) |
| `MageOS_ShoppingFeed` | Product feed files for Google, Meta, Pinterest, TikTok, Microsoft and OpenAI, built by command or cron. | [Shopping feeds](/docs/{{version}}/mage-os-module-shopping-feed) |

## Admin and operations

| Module | What it does | Page |
| ------ | ------------ | ---- |
| `MageOS_AdminActivityLog` | An audit log of Admin changes with field-level differences, a login and logout log, and a cleanup cron job. | [Admin activity log](/docs/{{version}}/mage-os-module-admin-activity-log) |
| `MageOS_ThemeAdminhtmlSwitcher`, M137 Admin theme | A setting that selects the Admin theme, and the Mage-OS Admin look. | [Admin theme switcher](/docs/{{version}}/mage-os-module-theme-adminhtml-switcher) |
| `MageOS_InventoryReservationsGrid` | An Admin grid of stock reservations with a clean button and an opt-in mass delete. | [Reservations grid and Extension Directory](/docs/{{version}}/mage-os-module-inventory-reservations-grid-and-extension-directory) |
| `MageOS_ExtensionDirectory` | Browse and shortlist Mage-OS modules in the Admin. It installs nothing. | [Reservations grid and Extension Directory](/docs/{{version}}/mage-os-module-inventory-reservations-grid-and-extension-directory) |

## AI

| Module | What it does | Page |
| ------ | ------------ | ---- |
| `MageOS_AiBase` | Stores AI provider credentials, gives modules one client and logs token usage. | [AI base and automatic translation](/docs/{{version}}/mage-os-module-ai-base-and-automatic-translation) |
| `MageOS_AutomaticTranslation` | Translates catalog and CMS content with DeepL, OpenAI or Gemini. It has its own settings and does not use `MageOS_AiBase`. | [AI base and automatic translation](/docs/{{version}}/mage-os-module-ai-base-and-automatic-translation) |

## Bundled third-party modules

Mage-OS 4.2.0 also installs `Creatuity_Interception`, `Elgentos_VarnishExtended`, `Aligent_Pci4Compatibility`,
`Swissup_Ignition`, `MagoAssistant_Mago`, `avstudnitz/scopehint2`, `element119/module-custom-admin-logo` and
`n98/magerun2-dist`. [Bundled third-party modules](/docs/{{version}}/mage-os-bundled-third-party-modules) covers each
one, and the AI assistant has a section of its own, starting with
[Mago AI assistant](/docs/{{version}}/mago-ai-assistant).

## Things that apply to every module

- **Keep the bundled packages installed.** The Mage-OS 4.2.0 product metapackage requires these modules directly
  or through another package. To turn a module off, follow its page and use `bin/magento module:disable` after checking
  its dependents and data. Composer keeps the package in `vendor/`. To see which package requires it, run
  `composer why mage-os/module-rma`, substituting the package you want to check.
- **Disabling a module and running `setup:upgrade` drops its tables.** Magento's declarative schema removes tables that
  no enabled module declares. Back up the data you want to keep first, and expect an empty module after you enable it
  again. The pages for RMA, passkeys, the activity log, SEO, FAQ, shopping feeds, AI base and the Page Builder template
  module show what is lost in each case.
- **Data patches don't run again.** A module that seeds lookup rows with data patches (the RMA statuses, for example)
  doesn't restore them when you enable it again, because the patch is still recorded in `patch_list`.
- **Check the dependencies before you disable.** `bin/magento module:disable` lists the modules that depend on the one
  you disable. `MageOS_PasskeyAuth` depends on `Magento_TwoFactorAuth`, so the two go together.

## Optional Mage-OS Lab modules

[Mage-OS Lab](https://mage-os.org/labs/) also lists projects you can install
separately. Mage-OS 4.2.0 doesn't ship these extensions.

- [Blog](/docs/{{version}}/mage-os-lab-blog) lets editors publish and schedule
  articles in the Admin and expose them through the storefront, GraphQL and,
  since 2.0.0, an admin REST API.
- [Catalog Data AI](/docs/{{version}}/mage-os-lab-catalog-data-ai) generates
  product attribute values and lets editors review them before saving.
  Check the [Admin grid compatibility warning](/docs/{{version}}/mage-os-lab-catalog-data-ai#content-before-you-install)
  before installing 2.0.7.
- [Page Builder Improved](https://github.com/mage-os-lab/module-page-builder-improved/tree/v1.0.0) is one package with
  four modules for Page Builder. They let you declare a content type with PHP attributes on a block class, add five
  example components, rework the editor UI, and add layout settings with a Tablet view. Version 1.0.0 isn't on
  Packagist or `repo.mage-os.org`, so add its GitHub repository to your `composer.json` before you require
  `mage-os/module-page-builder-improved`. It accepts only Page Builder 2.2.6 and 2.2.7; Mage-OS 4.2.0 has 2.2.7.
- [Digital Signature](https://github.com/mage-os-lab/module-digital-signature/tree/v0.7.13) creates a contract PDF
  from a template when a customer orders or an invoice is created or paid, and sends it to WsSign, DocuSign or Adobe
  Acrobat Sign. Version 0.7.13 isn't on Packagist or `repo.mage-os.org`, so add its GitHub repository to your
  `composer.json` before you require `mage-os/module-digital-signature:^0.7`. Its storefront templates are for Luma.
  A Hyvä store also needs the Hyvä theme module and
  [`mage-os/module-digital-signature-hyva`](https://github.com/mage-os-lab/module-digital-signature-hyva), which you
  add from its GitHub repository in the same way. In the Admin, the module is under **Sales > Digital Signature**,
  and **Sales > Orders** has a **Generate signature documents** mass action. We installed 0.7.1 on Mage-OS 4.2.0 and
  took an order to a signed PDF with the built-in `dummy` provider, not with a real one. To repeat that, follow
  [Getting started](https://github.com/mage-os-lab/module-digital-signature/blob/v0.7.13/docs/getting-started.md). We
  haven't tested the Hyvä package. No document is created until you choose whether to collect audit trail data: set
  `digital_signature/audit_trail/data_collection` to `0`, or to `1` together with
  `digital_signature/audit_trail/policy_ack`.
- [Redirect](https://github.com/mage-os-lab/module-redirect/tree/1.0.0) manages exact and wildcard redirects per store
  view, in the Admin, over REST, by CSV import and with `bin/magento redirect:test`. Install it from Packagist with
  `composer require mage-os/module-redirect`. After `setup:upgrade`, run `bin/magento cache:enable mageos_redirect`:
  the cache type starts disabled, and without it every storefront request rebuilds the redirect index. In 1.0.0, the
  Admin grid shows the same rule on every row
  ([module-redirect#3](https://github.com/mage-os-lab/module-redirect/issues/3)), so manage rules over REST until that
  is fixed.
- [Redirect GraphQL](https://github.com/mage-os-lab/module-redirect-graphql/tree/1.0.0) makes the GraphQL `route` query
  answer the rules of the Redirect module, so a headless storefront can follow them. Install it with
  `composer require mage-os/module-redirect-graphql`, which also installs Redirect. The 1.0.0 README names the package
  `mage-os/module-redirect-graph-ql`, which doesn't exist. Enable the `mageos_redirect` cache type as described for
  Redirect. For a matching rule, `route` returns a `RoutableUrl` with the rule's status in `redirect_code` and the
  target in `relative_url`. Treat any `redirect_code` other than `0` as a redirect. An empty `relative_url` is the home
  page, and a target on another host comes back as an absolute URL. A 410 rule returns `null`, the same as an unknown
  URL. The page cache doesn't store responses that contain a rule's answer, so each of those requests reaches Magento.
  The deprecated `urlResolver` query ignores the rules.
- [Admin User Time Zone](https://github.com/mage-os-lab/module-admin-user-time-zone/tree/1.0.1) adds a **Timezone**
  field to the user form under **System > Permissions > All Users**. The Admin then shows dates such as the order date
  in that user's time zone, and in the store's when the field is left at **-- Use Default --**. Version 1.0.1 [isn't
  on Packagist](https://github.com/mage-os-lab/module-admin-user-time-zone/issues/2) or `repo.mage-os.org`, so add its
  GitHub repository to your `composer.json` before you require `mage-os/module-admin-user-time-zone`. On Mage-OS
  4.2.0, the personal time zone also [reaches
  customers](https://github.com/mage-os-lab/module-admin-user-time-zone/issues/3): order emails that the user sends
  from the Admin show it, and saving a product can shift the start and end of its catalog price rules. Keep the
  default for users who do either.
- [Cloudflare Turnstile](https://github.com/mage-os-lab/module-turnstile) adds Turnstile as a type next to Google
  reCAPTCHA, in the same settings and for the same forms. It has no release yet, and its README calls it a proof of
  concept. To try it, add its GitHub repository to your `composer.json` and require
  `mage-os/module-turnstile:dev-main`. Under **Stores > Configuration > Security**, open **Google reCAPTCHA
  Storefront** or **Google reCAPTCHA Admin Panel**, enter the keys in the **Cloudflare Turnstile** group, then select
  **Cloudflare Turnstile** for each form. Cloudflare's test keys work only in developer mode.
  - A Hyvä store also needs [`mage-os/module-turnstile-hyva`](https://github.com/mage-os-lab/module-turnstile-hyva).
    Without it, no widget is rendered, and each protected form, including customer sign-in, rejects every submission.
    That package has no release either, so follow its
    [install steps](https://github.com/mage-os-lab/module-turnstile-hyva#install) instead of the ones above. It covers
    the default theme and the CSP theme, but not Hyvä Checkout.
  - Headless storefronts that read their settings from the GraphQL query `recaptchaFormConfig` also need
    [`mage-os/module-turnstile-graph-ql`](https://github.com/mage-os-lab/module-turnstile-graph-ql). Without it, the
    query fails for every form with Turnstile. The package has no release either; its README has the
    [install steps](https://github.com/mage-os-lab/module-turnstile-graph-ql#install). Render the widget with the
    returned `action`, or the server rejects the token, and send the token in the `X-ReCaptcha` header. Request the
    query separately from cacheable ones: a GET request that contains it is never stored in the page cache.
  - The module accepts a token only if the widget ran on a host from your base URLs. For a headless storefront on
    another host, enter that host under **Expected Hostnames**. Do the same if a stored base URL contains a
    placeholder; the Admin shows a system message in that case.
  - If all submissions are rejected, look for `Turnstile` in `var/log/system.log`. A wrong secret key leaves no entry
    there for REST requests, including checkout, so check the key as well.

  We tested it on Mage-OS 4.2.0 with Luma and with Hyvä 1.5.7, using Cloudflare's test keys. We didn't test production
  keys, PayPal Payflow, the resend confirmation email form or, on Luma, send to a friend.
