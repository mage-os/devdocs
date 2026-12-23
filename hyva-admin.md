---
description: Try the Hyvä Admin alpha on Mage-OS 4.2. Install it, switch it on and off, see which Mage-OS Admin pages render natively and remove it again.
keywords: Hyvä Admin, hyva-themes/magento2-admin-theme, admin theme, Mage-OS Admin, M137, admin/hyva_admin/enabled, hyva:admin:build, compatibility shell
---

# Hyvä Admin

[TOC]

Hyvä Admin (`hyva-themes/magento2-admin-theme`) replaces the look and the navigation of the Admin. It doesn't
ship new versions of the core screens. Instead, it reads the existing grids, forms and Configuration sections and
renders them in its own shell, built with Tailwind CSS and Alpine.js. Saves still go to the original Magento
controllers. A page it can't render completely opens in its original form.

It is not the Admin theme of Hyvä Commerce (`hyva-themes/commerce-theme-adminhtml`), which builds on the Mage-OS M137
Admin theme. Hyvä Admin also doesn't affect the storefront. It works with a Luma, a Hyvä or a headless storefront.

> **Warning**
> Hyvä Admin is an alpha. The first release, 0.1.0-alpha1, was tagged on 2026-12-16. Hyvä doesn't recommend it for
> production, and its extension points can change before a stable release. Try it on a development or staging copy.

This page was tested with 0.1.0-alpha1 on Mage-OS 4.2.0 (PHP 8.4) in developer mode, including a static content
deployment of the Admin area. The
[Hyvä Admin documentation](https://docs.hyva.io/hyva-admin/getting-started/index.html) and the
[README of the package](https://github.com/hyva-themes/magento2-admin-theme) are the reference for everything beyond
these basics.

## Requirements

- PHP 8.1 or newer, so every PHP version that [Mage-OS 4.2](/docs/{{version}}/system-requirements) supports.
- Magento Open Source 2.4.6-p15 or newer. Mage-OS 4.2 is based on 2.4.9.
- No Node.js. Hyvä Admin compiles its stylesheet in PHP.
- The package is open source (OSL-3.0 and AFL-3.0). It installs from Hyvä's Packagist with a free key or from its
  public GitHub repository. No Hyvä theme license is needed.

## Install it

With a Hyvä Packagist key, run the commands from
[Getting started with Hyvä](/docs/{{version}}/hyva-getting-started#content-with-composer) to add the repository and
the key, if the project doesn't have them yet. Without a key, add the GitHub repository instead:

```bash
composer config repositories.hyva-admin-theme vcs https://github.com/hyva-themes/magento2-admin-theme.git
```

Then install the alpha and switch it on:

```bash
composer require hyva-themes/magento2-admin-theme:@alpha
bin/magento setup:upgrade
bin/magento config:set admin/hyva_admin/enabled 1
bin/magento hyva:admin:layout:prewarm
bin/magento cache:clean config layout block_html
```

The `@alpha` constraint is needed as long as no stable release exists. `setup:upgrade` enables the five modules of the
package, so `module:enable` isn't needed:

```bash
bin/magento module:status | grep Hyva_Admin
```

```text
Hyva_AdminFoundation
Hyva_AdminShell
Hyva_AdminCompatibility
Hyva_AdminImprovements
Hyva_AdminHyvaGrid
```

`hyva:admin:layout:prewarm` writes the rewritten core layout files to `var/hyva-admin/layout`, so that the first Admin
request doesn't have to. In developer mode the next Admin page shows Hyvä Admin, from the sign-in page on. It builds the
stylesheet on the first request. To build it yourself and see compile errors in full, run:

```bash
bin/magento hyva:admin:build
```

```text
/var/www/html/pub/static/_cache/admin/107f03751365b605/native-81be2667e772169e.css
```

### Production mode

Enable Hyvä Admin before the static content deployment, so that the deployment builds the stylesheet too. Then deploy
as usual for every Admin locale you use. These are the steps from the package's README; the test store ran the
deployment, but not in production mode:

```bash
bin/magento setup:di:compile
bin/magento setup:static-content:deploy -f --area adminhtml en_US
bin/magento hyva:admin:layout:prewarm
bin/magento cache:clean config layout block_html
```

The deployment adds two themes, `Hyva/admin` and `Hyva/admin-reset`, to the Admin themes it builds, and writes the
stylesheet to `pub/static/_cache/admin`. With several web nodes, share that directory and the deployed static version
between them, or build the stylesheet on each node during the deployment. See
[Deploying to production](/docs/{{version}}/production-deployment) for where these steps fit.

## Settings and commands

The settings are under **Stores > Configuration > Advanced > Admin > Hyvä Admin**, at the default scope only:

| Field | Config path | Default |
|---|---|---|
| Enabled | `admin/hyva_admin/enabled` | `0` |
| Theme | `admin/hyva_admin/theme` | `Hyva/admin` |
| Native handles | `admin/hyva_admin/native_handles` | empty |

**Native handles** lists the full action names of plain PHTML pages that should render in the Hyvä Admin shell.

The package adds these commands:

| Command | Purpose |
|---|---|
| `bin/magento hyva:admin:build [--theme <theme>]` | Builds the stylesheet for `Hyva/admin` or a child theme and prints compile errors. `hyva:admin:styles:build` is an alias. |
| `bin/magento hyva:admin:layout:prewarm` | Writes the rewritten core layout files to `var/hyva-admin/layout`. |
| `bin/magento hyva:admin:styles:list ["<pattern>"]` | Lists the named styles a theme or module can override, such as `button.primary`. |

To switch Hyvä Admin off, set `admin/hyva_admin/enabled` to `0` and clean the `config`, `layout` and `block_html`
caches. The next Admin page uses the M137 theme again.

## Hyvä Admin and the M137 Admin theme

Mage-OS 4 selects the Admin theme with **Active Admin Theme**
([Admin theme switcher](/docs/{{version}}/mage-os-module-theme-adminhtml-switcher)). While Hyvä Admin is enabled, its
own **Theme** setting decides the theme of the pages it renders. **Active Admin Theme** keeps its value and applies only
to the pages that open in their original form. On the test store those pages kept the M137 look and the M137
stylesheet, inside the Hyvä Admin navigation. The **Admin Design** group says so below the field: "While Hyvä Admin is
enabled, this theme applies only to pages that open in the original admin."

Don't select the Hyvä Admin themes in **Active Admin Theme**. The field doesn't list them while Hyvä Admin is
installed. For a child theme of `Hyva/admin`, set `admin/hyva_admin/theme`; see
[Create an admin child theme](https://github.com/hyva-themes/magento2-admin-theme/blob/0.1.0-alpha1/docs/child-theme.md).

## Native pages and the compatibility shell

Hyvä Admin decides for every request whether it can render the page natively. If a column, button, block or form
control isn't supported, it shows Magento's original page in the Hyvä Admin navigation instead. Hyvä calls this the
compatibility shell. The footer of every page has a link **Original Magento page** to compare both versions.

In developer mode, a page in the compatibility shell writes the reason to the browser console. Filter the console for
`[Hyvä Admin]`:

```text
[Hyvä Admin] catalog_product_index (compatibility-shell) {route: catalog_product_index, mode: compatibility-shell, reasons: Array(1)}
```

The same report is in the `data-hyva-admin-fallback` attribute of the `fallback-diagnostics.js` script tag, which is
easier to copy:

```json
{"route":"catalog_product_index","mode":"compatibility-shell","reasons":[{"code":"grid.columns.configuration","column":"name","component":"product_listing","template":"AvS_ScopeHint/ui/grid/cells/scopehint-preserved"}]}
```

### Coverage on a Mage-OS 4.2.0 store

These Admin pages of a fresh Mage-OS 4.2.0 store with sample data were opened with 0.1.0-alpha1 in developer mode:

Rendered natively:

- Sign-in page and dashboard.
- Product edit page, including the Shopping Feed and Advanced SEO sections.
- Categories, the Orders grid and the order view, the Customers grid.
- CMS pages and blocks grids, Media Gallery.
- Configuration, including the Mage-OS group **Admin Design**.
- Users, Integrations, Index Management, Cache Management.
- [RMA](/docs/{{version}}/mage-os-module-rma) requests and statuses, Shopping Feed feeds, FAQ Manager.

Opened in the compatibility shell, with the reason from the report:

- Two-factor authentication setup after sign-in (`tfa_tfa_requestconfig`).
- **Catalog > Products** grid: the `name` column of `AvS_ScopeHint` (see below).
- Customer edit page: `route-preparation-rejected`.
- **System > Admin Activity** (`MageOS_AdminActivityLog`): a `js` block in the layout.
- **System > Mage-OS Extension Directory**: no native renderer.
- **Content > Templates** (Page Builder): the import modal of `MageOS_PageBuilderTemplateImportExport`.
- **Stores > Inventory > Reservations**: the **Clear** button of the reservations grid.
- **Marketing > SEO > Organization Settings**: the page actions container.

Pages in the compatibility shell look like the M137 Admin inside the Hyvä Admin navigation. Coverage
depends on the installed modules, the role and the store scope, so check the pages your team uses on your own
installation.

### The products grid and AvS_ScopeHint

Mage-OS 4 bundles [`AvS_ScopeHint`](/docs/{{version}}/mage-os-bundled-third-party-modules#content-avsscopehint), which
replaces the template of the `name` column in the products grid. Hyvä Admin doesn't support that template, so
**Catalog > Products** opens in the compatibility shell on a standard Mage-OS 4.2.0 store. With
`bin/magento module:disable AvS_ScopeHint`, the same grid rendered natively. Disabling the module also removes its scope
hints from Configuration and product pages, so weigh that before you turn it off.

## Make your own Admin pages work

Most module pages need no code. When one of yours opens in the compatibility shell:

1. Open it in developer mode and read the `[Hyvä Admin]` report in the browser console.
2. Describe the control it names in your module's `etc/adminhtml/di.xml`, for example a grid column, filter or form
   field. Don't rebuild the page.
3. Put layout changes that apply only to native pages into `view/adminhtml/layout/hyva_<handle>.xml`. Hyvä Admin loads
   these files only when it renders the page natively, so the page keeps working without it.

The package documents each extension point, named styles and the shared Alpine.js components in its
[developer guides](https://github.com/hyva-themes/magento2-admin-theme/blob/0.1.0-alpha1/docs/README.md). Start with
[Start here: third-party developers](https://github.com/hyva-themes/magento2-admin-theme/blob/0.1.0-alpha1/docs/start-third-party.md).
While Hyvä Admin is an alpha, keep these files in a separate compatibility module that requires
`hyva-themes/magento2-admin-theme`, as you would for a [Hyvä storefront](/docs/{{version}}/hyva-module-compatibility).
Your main module then doesn't depend on a package whose extension points can still change.

## Known limitations of the alpha

- **Partial coverage.** See the table above. Unsupported Configuration sections show their original form inside the
  native Configuration page.
- **Fallback reports only in developer mode.** In production mode the page opens in the compatibility shell without a
  console report.
- **Integrations need HTTPS URLs.** While `Hyva_AdminCompatibility` is enabled, integrations under
  **System > Extensions > Integrations** must use HTTPS callback and identity link URLs. This applies even when
  `admin/hyva_admin/enabled` is `0`.
- **Not reviewed yet.** Hyvä lists security, performance, accessibility and extensibility reviews as open before a
  stable release.

## Remove it

Disable the modules before you remove the package. If Composer removes the code first, every `bin/magento` command fails
with `Class "Hyva\AdminFoundation\Console\Command\BuildStyles" does not exist`, because `app/etc/config.php` still lists
the modules.

```bash
bin/magento config:set admin/hyva_admin/enabled 0
bin/magento module:disable Hyva_AdminHyvaGrid Hyva_AdminImprovements Hyva_AdminCompatibility Hyva_AdminShell Hyva_AdminFoundation
composer remove hyva-themes/magento2-admin-theme
bin/magento setup:upgrade
bin/magento cache:flush
```

On the test store the Admin used the M137 theme again afterwards. The `theme` table keeps the rows for `Hyva/admin`
and `Hyva/admin-reset`. Don't configure them as the **Active Admin Theme**: in Mage-OS 4.0.0 to 4.2.0, a theme without
files takes the Admin down
([Admin theme switcher](/docs/{{version}}/mage-os-module-theme-adminhtml-switcher#content-known-problems)).

## Related pages

- [Admin theme switcher and the M137 Admin theme](/docs/{{version}}/mage-os-module-theme-adminhtml-switcher): the
  default Admin theme of Mage-OS 4.
- [Admin grids and forms](/docs/{{version}}/admin-grids-and-forms): build the grids and forms Hyvä Admin translates.
- [Getting started with Hyvä](/docs/{{version}}/hyva-getting-started): the Hyvä storefront theme.
- [Hyvä compatibility modules](/docs/{{version}}/hyva-module-compatibility): the same idea for storefront modules.

## Frequently asked questions

### Do I need a Hyvä license for Hyvä Admin?

No. The package is open source under OSL-3.0 and AFL-3.0. It installs from Hyvä's Packagist with a free key or from
GitHub. Only the compatibility packages for Hyvä Checkout and Hyvä Commerce are meant for their license holders.

### Does Hyvä Admin need the Hyvä storefront theme?

No. It only changes the Admin area. The test store used the Luma storefront.

### Does it work with two-factor authentication and passkeys?

Mage-OS 4 enables `Magento_TwoFactorAuth` and `MageOS_PasskeyAuth`. On the test store, signing in led to the
two-factor setup page, which opened in the compatibility shell. The rest of the pages on this page were tested with
both modules disabled; see
[Installation guide](/docs/{{version}}/installation-guide#content-turn-off-2fa-on-a-development-machine)
for local development.

### Can I use Hyvä Admin in production?

Not yet. 0.1.0-alpha1 is an alpha, and Hyvä recommends against production use. Watch the
[changelog](https://docs.hyva.io/hyva-admin/upgrading/changelog.html) for a stable release.

### How do I go back to the M137 Admin quickly?

Set `admin/hyva_admin/enabled` to `0` and run `bin/magento cache:clean config layout block_html`. The package can stay
installed.
