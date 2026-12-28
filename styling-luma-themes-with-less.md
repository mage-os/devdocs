---
description: Style Luma-based Mage-OS themes with LESS - _theme.less, _extend.less, UI library variables, styles-m and styles-l, compilation and the Grunt workflow.
keywords: Mage-OS LESS, Luma theme styles, _theme.less, _extend.less, UI library, styles-m.css, styles-l.css, Grunt, magento_import
---

# Styling Luma themes with LESS

[TOC]

> **Note**
> This page applies to Luma-based themes, that is themes that inherit from `Magento/blank` or `Magento/luma`. Hyvä
> themes are styled with Tailwind CSS; see [Choosing a frontend stack](/docs/{{version}}/choosing-a-frontend-stack).

Blank and Luma are written in LESS. Mage-OS compiles each theme's `web/css/styles-m.less` and
`web/css/styles-l.less` into two stylesheets, which Blank's `Magento_Theme/layout/default_head_blocks.xml` loads:

- `css/styles-m.css`: all styles for all screen sizes, mobile first.
- `css/styles-l.css`: additional desktop styles, loaded with `media="screen and (min-width: 768px)"`.

You don't edit these entry files. Your theme overrides variables and adds rules in a few files that the entry
files already import.

## How the stylesheets are built

`styles-m.less` and `styles-l.less` import, in this order:

1. `_styles.less`, which imports `source/lib/_lib.less` (the Magento UI library from `lib/web/css/source/lib/`:
   mixins and variables), the theme's own styles (`source/_sources.less`, which starts with
   `source/_variables.less`) and `source/_components.less`. `styles-m.less` imports `source/_reset.less` first.
2. `//@magento_import 'source/_module.less'`: the `web/css/source/_module.less` of every module and every
   `<Vendor_Module>/web/css/source/_module.less` in the theme chain.
3. `//@magento_import 'source/_widgets.less'`.
4. `source/_theme.less`: variable overrides.
5. `//@magento_import 'source/_extend.less'`: additions.
6. `source/lib/_responsive.less`: collects the media queries.

`//@magento_import` is a Mage-OS directive, commented out so that plain LESS ignores it. Mage-OS replaces it with
one `@import` per matching file before compiling.

Every imported file goes through the theme fallback: a file with the same path in your theme replaces the
parent's file. That decides which file you use for what.

## Where to put your styles

| File in your theme | Use it to | Watch out |
|--------------------|-----------|-----------|
| `web/css/source/_theme.less` | Override existing variables of the UI library and the parent theme | Replaces the parent's `_theme.less`. In a Luma child, start from a copy of Luma's file. |
| `web/css/source/_extend.less` | Add your own rules | Blank and Luma don't ship one, so nothing is replaced. |
| `web/css/source/_variables.less` | Define theme variables | Replaces the parent's `_variables.less`, which defines variables the parent's styles need. Start from a copy of the parent's file. |
| `<Vendor_Module>/web/css/source/_extend.less` | Add rules for the elements of one module | Imported by `//@magento_import 'source/_extend.less'` next to the module's own styles, so nothing is replaced. |
| `<Vendor_Module>/web/css/source/_module.less` | Rewrite all styles of one module | Replaces the parent's or module's file completely; avoid unless you restyle the whole module. |

Luma's `_theme.less` sets values that Luma depends on, such as the path of its icon font. If your theme inherits
from Luma, copy `vendor/mage-os/theme-frontend-luma/web/css/source/_theme.less` to your theme first and change
the copy. A `_theme.less` with only your own variables breaks the compilation
(`variable @copyright__background-color is undefined`), and the storefront loses its styles. The same happens with
a `_variables.less` that isn't based on the parent's (`variable @sidebar__background-color is undefined`).

## The UI library and its variables

The UI library in `lib/web/css/source/lib/` provides mixins (for example `.lib-button()`, `.lib-css()`,
`.lib-font-size()`) and the variables in `lib/web/css/source/lib/variables/`, grouped by component:
`_colors.less`, `_typography.less`, `_buttons.less`, `_forms.less`, `_responsive.less` and more. Variable names
follow the pattern `@<component>__<property>`:

| Variable | Default | Used for |
|----------|---------|----------|
| `@primary__color` | `@color-gray20` | text and many UI elements |
| `@theme__color__primary` | `@color-blue1` | primary buttons and links |
| `@link__color` | `@theme__color__primary` | links (Luma: `@theme__color__primary-alt`) |
| `@font-family__base` | `@font-family__sans-serif` | body text (Blank and Luma: Open Sans) |
| `@button-primary__background` | `@theme__color__primary` | primary buttons |
| `@screen__m` | `768px` | the mobile/desktop breakpoint |

The other breakpoints are `@screen__xxs` (320px), `@screen__xs` (480px), `@screen__s` (640px), `@screen__l` (1024px)
and `@screen__xl` (1440px), all in `lib/web/css/source/lib/variables/_responsive.less`.

Override them in `_theme.less`. LESS uses the last definition of a variable everywhere, so a new value in
`_theme.less` changes every rule that uses the variable:

```less
//  Colors
@theme__color__primary: #0a5c8a;
@primary__color: #1f2933;

//  Buttons
@button-primary__background: @theme__color__primary;
@button-primary__border: 1px solid @theme__color__primary;
@button-primary__hover__background: darken(@theme__color__primary, 10%);
```

## Add your own rules

Put new rules into `web/css/source/_extend.less` (or into partials that you `@import` from it). Follow the
pattern Blank uses: wrap rules for all screen sizes in `& when (@media-common = true)` so they are written only
to `styles-m.css`, and put desktop-only rules into the `.media-width()` mixin for `@screen__m`:

```less
//  All screen sizes
& when (@media-common = true) {
    .vendor-notice {
        .lib-css(padding, @indent__s @indent__base);
        border: 1px solid @theme__color__primary;
        color: @primary__color;
    }
}

//  Desktop
.media-width(@extremum, @break) when (@extremum = 'min') and (@break = @screen__m) {
    .vendor-notice {
        display: flex;
    }
}
```

Without the `@media-common` guard, the rules end up in both `styles-m.css` and `styles-l.css`.

For rules that apply only below a breakpoint, use the `max` form: `.media-width(@extremum, @break) when (@extremum =
'max') and (@break = @screen__m)` is written to `styles-m.css` inside `@media only screen and (max-width: 767px)`.

A stylesheet that should stay out of the two bundles, for example for one page type, is added in layout XML with
`<css src="css/custom.css"/>` in `<head>`, usually in `Magento_Theme/layout/default_head_blocks.xml`. See
[Layout XML](/docs/{{version}}/layout_xml#content-head).

## Fonts, icons and images

Put `regular.woff2` and `regular.woff` in your theme's `web/fonts/store/`. Pass the path without the extension to
`.lib-font-face()`. This example in `web/css/source/_extend.less` styles the
[notice from the JavaScript example](/docs/{{version}}/javascript-in-luma-themes#content-data-mage-init).

```less
& when (@media-common = true) {
    .lib-font-face(
        @family-name: 'Store Sans',
        @font-path: '@{baseDir}fonts/store/regular',
        @font-weight: 400,
        @font-display: swap
    );

    .vendor-notice {
        font-family: 'Store Sans', sans-serif;
        .lib-icon-font(@icon-info);
        display: flex;
        align-items: center;
        gap: 1rem;
        padding: 1rem;
        margin-bottom: 2rem;
        background: @color-gray95;

        p {
            margin: 0;
            flex: 1;
        }
    }
}
```

`.lib-icon-font(@icon-info)` puts the information icon from Luma's icon font before the text. Keep the text so
the message still makes sense if the font fails to load. Find the icon names in
`lib/web/css/source/lib/variables/_icons.less`.

`@{baseDir}` expands to `../` in the compiled stylesheet. Use it for images too. For a file in
`web/images/notice.svg`, write `background-image: url('@{baseDir}images/notice.svg');`.

## Style the loading indicator

In Mage-OS 4.2, the minicart and login popup initialize
`Magento_Ui/js/block-loader` with `images/loader-1.gif`. The browser can
download the image even on a page that never shows the loader.

On [`main`](https://github.com/mage-os/mageos-magento2/pull/746), Blank
and Luma use a CSS spinner for the minicart, login popup, cart and checkout.
This change is unreleased. If your theme replaces only `images/loader-1.gif`,
style `.loading-mask .loader > .loader-spinner` in
`web/css/source/_extend.less` to customize these indicators.

If your theme overrides `Magento_Ui/web/templates/block-loader.html`, keep
the branch that renders the spinner when no image URL is supplied. If you
initialize the loader with a custom URL, the browser waits until the loader
appears to request the image. The product gallery can still request the GIF
through `gallery.css` while an image loads.

## Email and print styles

Blank has separate entry files in `web/css/` for transactional emails. The default header template in
`Magento_Email/view/frontend/email/header.html` loads both.

- `{{inlinecss file="css/email-inline.css"}}` takes the rules compiled from `email-inline.less` and applies
  them as `style` attributes to the elements in the email.
- `{{css file="css/email.css"}}` puts the rules from `email.less` in a `<style>` block. Use it for media queries
  and other rules that have to stay in a stylesheet.

Add your email rules in `web/css/source/_email-extend.less`. Ordinary rules go into `email-inline.css`.
Use the `.media-width()` and `.email-non-inline()` mixins for `email.css`. Check the HTML of a sent email.

For printed storefront pages, Blank loads `css/print.css` with `media="print"`. It is compiled from
`web/css/print.less`. Use the browser's print preview to check it.

## Styles in a module

A module ships its Luma styles in `view/frontend/web/css/source/_module.less`, and styles for its widgets in
`_widgets.less` next to it. `//@magento_import` adds them to `styles-m.css` and `styles-l.css` of every Luma theme, so
the module needs no layout XML for them. Use the UI library variables and the `@media-common` guard as shown above, so
that themes can restyle the module through their variables. Hyvä doesn't compile these files; a module's styles for
Hyvä are Tailwind classes in its templates, see
[Hyvä compatibility modules](/docs/{{version}}/hyva-module-compatibility).

The Admin has its own theme and isn't styled with these files; see
[Admin theme switcher](/docs/{{version}}/mage-os-module-theme-adminhtml-switcher).

## Compilation

Mage-OS compiles LESS in one of two ways, set in **Stores > Configuration > Advanced > Developer > Frontend
Development Workflow > Workflow type** (`dev/front_end_development_workflow/type`):

- **Server side less compilation** (default, `server_side_compilation`): PHP compiles LESS with
  `wikimedia/less.php`. In developer mode this happens on the first request for `styles-m.css`; in production
  mode during `bin/magento setup:static-content:deploy`.
- **Client side less compilation** (`client_side_compilation`): the browser compiles LESS with less.js on every
  page load. It is slow, and the setting has no effect in production mode.

With server-side compilation in developer mode, the compiled CSS stays in `pub/static` until you delete it. After
changing LESS files, remove your theme's published and preprocessed files:

```bash
rm -rf pub/static/frontend/Vendor/theme var/view_preprocessed/pub/static/frontend/Vendor/theme
```

Then reload the page with the browser cache disabled (for example with the developer tools open and **Disable
cache** checked). The stylesheet URL doesn't change, and the nginx configuration lets browsers cache static files
for a year. If a compilation error occurs, the stylesheet request returns the LESS error message instead of CSS,
and `var/log/system.log` logs it.

### Critical CSS, merging and minification

With critical CSS enabled, Mage-OS inlines the theme's `web/css/critical.css` in the page head and defers the
other stylesheets. Luma ships a file you can override. Supply the rules needed for the first screen yourself.
Compiling LESS doesn't generate this file.

```bash
bin/magento config:set dev/css/use_css_critical_path 1
bin/magento cache:flush
```

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, relative URLs in `critical.css` resolve against the address of the page instead of the
> stylesheet, so the images and fonts return 404
> ([mageos-magento2#582](https://github.com/mage-os/mageos-magento2/issues/582)). The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/583) is unreleased.

Luma's own file has such a URL, `../images/loader-2.gif`: on a category page, the browser requests
`/images/loader-2.gif` for the loading indicator. With the fix, Mage-OS inlines the static URL of the file instead.
Until then, leave rules with relative URLs to the other stylesheets, or backport the fix. Create a patch for
`mage-os/module-theme` from a clone of `mage-os/mageos-magento2` next to your project. Run these commands from the
project root:

```bash
mkdir -p patches
git -C ../mageos-magento2 diff --relative=app/code/Magento/Theme \
    '4b58d1c3abc4^1' 4b58d1c3abc4 -- '*/CriticalCss.php' > patches/critical-css.patch
```

[Apply the patch with Composer](/docs/{{version}}/recommended-development-workflows#content-patch-code-in-vendor) and
run `bin/magento cache:flush`. Keep URLs in `critical.css` relative to the file, as in any stylesheet.

In the page source, look for a `<style>` tag with `data-type="criticalCss"`. Reload with a slow connection and
check for shifts as the remaining styles load. `dev/css/merge_css_files` combines eligible stylesheets and
`dev/css/minify_files` reduces their size. After changing production settings,
[redeploy the static files](/docs/{{version}}/performance-best-practices#content-optimize-storefront-assets)
and measure the page again.

## The Grunt workflow

For day-to-day work, Grunt compiles faster and recompiles when you save a file. Mage-OS ships the setup as
sample files in the project root. `package.json.sample` has no `engines` field. The commands below worked with
Node.js 22 on Mage-OS 4.1.0. If your project already has any of these files, merge the samples into them.

1. Copy the samples and install the Node.js packages:

   ```bash
   cp package.json.sample package.json
   cp Gruntfile.js.sample Gruntfile.js
   cp grunt-config.json.sample grunt-config.json
   npm install
   ```

2. `grunt-config.json` points Grunt to `dev/tools/grunt/configs/local-themes.js`. Create that file from the
   default list in `dev/tools/grunt/configs/themes.js` and add your theme. The key (`vendortheme`) is the name you
   use in the Grunt commands:

   ```javascript
   module.exports = {
       vendortheme: {
           area: 'frontend',
           name: 'Vendor/theme',
           locale: 'en_US',
           files: [
               'css/styles-m',
               'css/styles-l'
           ],
           dsl: 'less'
       }
   };
   ```

3. Publish the sources and compile:

   ```bash
   npx grunt exec:vendortheme
   npx grunt less:vendortheme
   npx grunt watch
   ```

| Command | What it does |
|---------|--------------|
| `grunt exec:<theme>` | Cleans the theme's files in `pub/static` and `var/view_preprocessed`, then runs `php bin/magento dev:source-theme:deploy`, which publishes symlinks to all LESS sources of the theme. |
| `grunt less:<theme>` | Compiles `styles-m` and `styles-l` into `pub/static/frontend/<Vendor>/<theme>/<locale>/css/`, with source maps. |
| `grunt watch` | Watches the published LESS files and recompiles the changed theme. |
| `grunt clean:<theme>` | Deletes the theme's files in `pub/static` and `var/view_preprocessed`. |

Open the browser's developer tools and enable CSS source maps. Inspect a rule in the **Styles** panel and
follow its source link to the original LESS file. Grunt writes `styles-m.css.map` and `styles-l.css.map`
next to the compiled CSS.

`grunt exec` calls `php bin/magento`, so run Grunt where PHP and the Mage-OS database are reachable. In a
Docker setup that is usually the PHP container. Run `grunt exec:<theme>` again when you add or delete a LESS file:
`watch` only sees files that were already published.

Grunt is a development tool. Production builds compile the styles server side with
`bin/magento setup:static-content:deploy`. The same `package.json` also runs the JavaScript tests with
`grunt spec`. If the runner hangs, see the Jasmine workaround and affected releases in
[JavaScript testing](/docs/{{version}}/javascript-testing).
