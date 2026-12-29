---
description: How to contribute to Mage-OS. Discuss larger changes first, fork, branch, open a pull request against main, and improve these docs.
keywords: Mage-OS, contribute, contributing, pull request, fork, GitHub, Magento Open Source, upstream, patch, composer-patches, devdocs, documentation
---

# Contributing to Mage-OS

[TOC]

Mage-OS is built by volunteers, and every kind of contribution helps: bug fixes, performance improvements, tests, new
modules, documentation, testing new releases and answering questions on Discord. Code goes to
[mage-os/mageos-magento2](https://github.com/mage-os/mageos-magento2), documentation to
[mage-os/devdocs](https://github.com/mage-os/devdocs). Everyone who takes part follows the
[Code of Conduct](https://mage-os.org/code-of-conduct/).

## Discuss before you code

- Search the [existing issues](https://github.com/mage-os/mageos-magento2/issues), open and closed, for the same idea
  or bug.
- Small, focused fixes don't need a discussion. Open the pull request.
- For larger features or changes to existing code, open an issue first, so maintainers and other contributors can give
  input before you write the code.
- An idea for a new module goes to the [Mage-OS Lab discussions](https://github.com/orgs/mage-os-lab/discussions). New
  modules usually start in [Mage-OS Lab](https://github.com/mage-os-lab), and mature Lab modules can become part of the
  distribution.
- Ask in #tech on Discord, or join the weekly technical meeting there. The invite link and the meeting time are on
  [How to get help and support](/docs/{{version}}/how-to-get-help-and-support#content-mage-os-discord).

## Mage-OS or Magento Open Source?

Mage-OS is based on Magento Open Source and adds its own modules, so a fix can go to one of three places:

- **Mage-OS** ([mage-os/mageos-magento2](https://github.com/mage-os/mageos-magento2)): for changes to what Mage-OS adds
  to the core, such as the installer, and for core fixes and improvements you want in the next Mage-OS release.
  Mage-OS also merges changes that Magento Open Source hasn't merged.
- **A Mage-OS module** (`MageOS_RMA`, `MageOS_PasskeyAuth` and the other `MageOS_` modules): each has its own repository
  under [github.com/mage-os](https://github.com/mage-os), usually named after its Composer package, for example
  [mage-os/module-rma](https://github.com/mage-os/module-rma).
- **Magento Open Source** ([magento/magento2](https://github.com/magento/magento2)): for fixes that should reach every
  Magento installation. Adobe's
  [contribution guide](https://developer.adobe.com/commerce/contributor/guides/code-contributions/) describes its
  process. Mage-OS includes an upstream fix once Adobe releases it and Mage-OS ships a release based on that Magento
  version.

You can do both. To bring an upstream fix to Mage-OS before then, open a Mage-OS pull request that cherry-picks the
upstream commit, and link the upstream issue or pull request in its description.

> **Warning**
> Never publish a security vulnerability in an issue or pull request. Report it privately as described in
> [Reporting security issues](/docs/{{version}}/reporting-security-issues).

## Submit a pull request

Mage-OS uses the fork and pull request model. Open your pull request against the `main` branch of
`mage-os/mageos-magento2`.

1. Fork [mage-os/mageos-magento2](https://github.com/mage-os/mageos-magento2) on GitHub, then clone your fork and add
   the Mage-OS repository as `upstream`:

   ```bash
   git clone https://github.com/YOUR-USERNAME/mageos-magento2.git
   cd mageos-magento2
   git remote add upstream https://github.com/mage-os/mageos-magento2.git
   ```

2. Create a branch from the latest `main`:

   ```bash
   git checkout main
   git pull upstream main
   git checkout -b fix/short-description
   ```

3. Make your change and add or update tests. Run the unit tests and the coding standard for the code you touched. You
   need PHP and Composer; the [installation guide](/docs/{{version}}/installation-guide) lists the required versions
   and PHP extensions. If you develop with Docker, run the commands inside the PHP container.

   ```bash
   composer install
   (cd dev/tests/unit && ../../../vendor/bin/phpunit ../../../app/code/Magento/Catalog/Test/Unit)
   vendor/bin/phpcs --standard=Magento2 app/code/Magento/Catalog/Model/Product.php
   ```

   The modules are the directories under `app/code/Magento/` of your clone; `composer install` adds the libraries they
   need. Both test commands exit with code 0 when the tests pass and the file has no errors or warnings.
   [Unit testing](/docs/{{version}}/unit-testing), [Integration testing](/docs/{{version}}/integration-testing) and
   [Static testing](/docs/{{version}}/static-testing) explain the test suites. To see the change working in a shop,
   [test it in a project](#content-test-your-change-in-a-project).

   Apply the [secure development checklist](/docs/{{version}}/best-practices-for-secure-development)
   to the code you changed. When you change access rules, test both allowed
   and denied requests. For example, check that a customer can edit their own
   address and cannot edit another customer's address.

   If your change can affect performance,
   [compare it with the base revision](/docs/{{version}}/performance-testing#content-check-a-change-for-regressions).
   Include the steps and results in the pull request. For example, show how
   many queries a listing runs with one item and with a full page.

4. Commit with a message that explains what the change does, and push the branch to your fork:

   ```bash
   git status
   git add <changed-files>
   git commit -m "Describe what the change does"
   git push origin fix/short-description
   ```

5. On GitHub, open a pull request from your branch to `main` of `mage-os/mageos-magento2`, and fill in the template:
   a description, a release note for the changelog, the upgrade impact ("None" if there is none), the issue it fixes
   (`Fixes mage-os/mageos-magento2#<issue_number>`) and manual testing steps.

The [contribution requirements](https://github.com/mage-os/mageos-magento2/blob/main/.github/CONTRIBUTING.md) in short
(the [Mage-OS contributing guide](https://mage-os.org/community/contributing/) has more on the workflow):

- Follow the [coding standards](/docs/{{version}}/coding-standards).
- Commits need meaningful messages. There is no contributor license agreement to sign.
- Bug fixes need step-by-step instructions to reproduce the bug.
- New logic and features need unit or integration tests, and a proposed update to these docs where it applies.
- All automated checks must pass. GitHub Actions run, among others, the unit tests and the coding standard on the files
  you changed. If an Nx integration run is cancelled after you push, check the
  [replacement run](/docs/{{version}}/integration-testing#content-run-the-tests-in-ci)
  for your latest commit.
- Answer review questions. A pull request whose author doesn't respond within two weeks is closed.

## Find the release that contains a change

A merge into `main` puts the change in the development branch. To find the first published version that
contains it, open the merged pull request and copy the commit ID that landed on the target branch. Run
these commands in a clone of `mage-os/mageos-magento2`. For example,
[the full page cache fix](https://github.com/mage-os/mageos-magento2/pull/410) landed as `d6be62a4be5`.

```bash
git fetch origin --tags
git tag --contains d6be62a4be5 --sort=version:refname
```

```text
4.1.0
4.2.0
```

The result lists tags containing that commit. A backport can have a different commit ID. Check the
pull requests against the release branch, such as `release/4.x`, and the
[release notes](https://mage-os.org/product/releases) before concluding that a fix is missing. For an
urgent regression, give the maintainers a reproducer on the latest release and explain the impact on the
pull request. Ask which branch to target before preparing a backport. The
[release types](/docs/{{version}}/versions-and-updates#content-version-numbers) distinguish regular minor
releases from urgent patch releases. A merge alone doesn't guarantee a particular version.

The
[upstream merge job](https://github.com/mage-os/mageos-magento2/blob/main/.github/workflows/merge-upstream-changes.yml)
is scheduled daily. It merges the mirror's `2.4-develop` into Mage-OS `2.4-develop` and
[opens a pull request on a conflict](https://github.com/mage-os/infrastructure/blob/main/.github/workflows/merge-upstream-changes.yml).
This schedule tells you when the development branches are synchronized. Check the Magento Open Source
base of a **released** Mage-OS version separately in [Versions and updates](/docs/{{version}}/versions-and-updates).

## Get an extension into the Extension Directory

The [Extension Directory](https://github.com/mage-os/directory#how-it-works) builds its catalog daily
from the [PackageMaven](https://package-maven.com/) index. To check a missing module, work from its
Composer name, such as `vendor/module`.

1. [Publish the package on Packagist](/docs/{{version}}/create-and-package-an-extension#content-publish-a-public-package-on-packagist).
   Check its package type, source repository and tagged versions.
2. Look up the exact package on PackageMaven. A Packagist entry alone doesn't guarantee inclusion in
   the index. If the package is missing there, check with PackageMaven first.
3. After the next directory build, search the directory with filters cleared. If an indexed package is
   missing, include both package links when [reporting the problem](https://github.com/mage-os/directory/issues).

The files in `service/data/vendors/` in the directory repository supply vendor information, editorial
selections and warnings. Changes to these files go through pull requests. Being listed in the directory
doesn't install a package or make it part of the Mage-OS distribution.

## Test your change in a project

To see a core change working in a shop, apply it as a patch to the installed package of a Mage-OS project. A Composer
path repository that points to your clone doesn't work for core modules: the modules in the clone are named
`magento/*`, the installed `mage-os/*` packages already replace those names, and Composer keeps the installed package.

1. In your clone, write the changes of your branch to a patch file, one per package:

   ```bash
   git diff upstream/main...HEAD -- app/code/Magento/Catalog > catalog-fix.patch
   ```

   A module directory `app/code/Magento/<Module>/` is installed as the package in its `composer.json` with `mage-os/`
   instead of `magento/`, for example `vendor/mage-os/module-catalog/` or
   `vendor/mage-os/module-catalog-inventory/`. `lib/internal/Magento/Framework/` is `vendor/mage-os/framework/`,
   except its `Amqp`, `Bulk`, `MessageQueue` and `Stomp` directories, which are packages of their own.

2. In the project, apply the patch to the installed package. `-p5` removes `a/app/code/Magento/Catalog/` from the
   paths in the patch. Try it with `--dry-run` first: it fails when the project's file differs from the one your branch
   started from, for example in an older release.

   ```bash
   patch -d vendor/mage-os/module-catalog -p5 --dry-run < catalog-fix.patch
   patch -d vendor/mage-os/module-catalog -p5 < catalog-fix.patch
   ```

   ```text
   patching file Console/Command/ProductAttributesCleanUp.php
   ```

3. Delete the generated code and flush the cache. Run `bin/magento setup:upgrade` as well if the change touches
   `db_schema.xml` or a patch class.

   ```bash
   rm -rf generated/code/* generated/metadata/*
   bin/magento cache:flush
   ```

4. To undo the change, reinstall the package with `composer reinstall mage-os/module-catalog`.

Composer overwrites the patched files whenever it reinstalls or updates the package. To keep the fix in a project until
a Mage-OS release contains it, let the [cweagans/composer-patches](https://github.com/cweagans/composer-patches) plugin
apply it on every install. Install the plugin:

```bash
composer config allow-plugins.cweagans/composer-patches true
composer require cweagans/composer-patches
```

Put the patch file into the project, for example as `patches/catalog-fix.patch`, and list it in the `extra` section of
the project's `composer.json`. Version 2 of the plugin takes the `-p` value as `depth`:

```json
"extra": {
    "patches": {
        "mage-os/module-catalog": [
            {
                "description": "Clarify the cleanup command description",
                "url": "patches/catalog-fix.patch",
                "depth": 5
            }
        ]
    }
}
```

`composer patches-relock` records the patch in `patches.lock.json`, and `composer patches-repatch` reinstalls the
package and applies it. Commit `composer.json`, `patches.lock.json` and the patch file. Remove the entry when you
update to the release with the fix.

## Contribute to the Mage-OS website

For changes to mage-os.org, branch from `main` in
[mage-os/mage-os-org](https://github.com/mage-os/mage-os-org).
The [lockfile update](https://github.com/mage-os/mage-os-org/pull/170)
includes `astro-icon` 1.2.0, which requires Node.js 22.12 or later.

Run `npm ci` whenever `package-lock.json` changes, even if `package.json` stays
the same. It installs the exact versions in the lockfile. Before opening a pull
request, run these commands from the repository root.

```bash
npm ci
npm run check
npm run build
```

The build writes the static site to `dist/`. The website deploys from `main`
independently of Mage-OS releases.

## Contribute to this documentation

The pages on devdocs.mage-os.org are built from the `main` branch of
[mage-os/devdocs](https://github.com/mage-os/devdocs). Each page is one Markdown file in the repository root, and the
file name is the URL slug: `installation-guide.md` is published as `/docs/main/installation-guide`.

- To fix a small mistake, select the edit icon at the top of the page. It opens the file in GitHub's editor, which
  forks the repository for you and lets you propose the change as a pull request.
- For larger changes, fork `mage-os/devdocs`, create a branch from `main` and open a pull request against `main`, as
  for code.
- Questions about the docs go to the #documentation channel on Discord.

### Page format

Start every page with front matter, the H1 title and `[TOC]`:

```text
---
description: One sentence for search engines, at most 160 characters.
keywords: Mage-OS, comma, separated, keywords
---

# Page title

[TOC]
```

- `description` and `keywords` become the page's meta description and meta keywords. The H1 becomes the page title.
- `[TOC]` on a line of its own is replaced by a table of contents built from the H2 and H3 headings.
- `contributors` (optional) is a comma-separated list of GitHub usernames without spaces. The page shows them with
  their avatars at the end.
- Link to other pages as `/docs/{{version}}/<slug>`. The site replaces `{{version}}` with the version being viewed.
- Give every code block a language, such as `php`, `xml` or `bash`, so it gets syntax highlighting.
- For callouts, start a blockquote with `> **Note**` or `> **Warning**` on its own line.
- Put images in the `media/` directory.
- Explain each topic on one page and link to it from the others, instead of repeating it.
- Leave PHPDoc blocks out of PHP samples to keep them short, except for a tag that says more than the declared types,
  such as `@return ProductInterface[]`. Module code needs them; see
  [Coding standards](/docs/{{version}}/coding-standards).
- Write a workaround for a Mage-OS bug as a `> **Warning**` that names the affected releases and links the issue, as in
  the example below. A search for `mageos-magento2/issues` then finds every workaround. Keep the warning to one
  paragraph, because the site turns only the first paragraph of a blockquote into the callout. Add the issue to the
  known issues table of [Mage-OS for Magento developers](/docs/{{version}}/mage-os-for-magento-developers), and update
  both when a release fixes it.

```markdown
> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, `bin/magento install` loops forever without a terminal
> ([mageos-magento2#493](https://github.com/mage-os/mageos-magento2/issues/493)). Use `setup:install` in scripts. The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/621), which exits with an error, is unreleased.
```

A GitHub Action runs markdownlint on the Markdown files you change. Check its output on your pull request.

### Writing conventions

The pages follow these rules, so that a reader finds the same thing in the same place on every page:

- **Headings** are in sentence case: "Add a custom shipping carrier", not "Add A Custom Shipping Carrier". Names keep
  their capitals.
- **Closing section:** links to other pages that a reader may want next go into a `## Related pages` list at the end
  of the page, before the FAQ, each with an optional short description after a colon. Leave the section out when
  there's nothing to list.
- **Sample files:** when a code block is a complete file, name the file in the sentence before the block, ending with a
  colon, as in "`etc/di.xml`:". Give module files relative to the module root once the page has said where the module
  lives, and other files relative to the project root, such as `app/etc/env.php`.
- **Code blocks:** use `bash` for commands and `text` for output, directory trees and other plain text. Show the output
  in its own block after the command.
- **Diagrams.** A text fence with `diagram=plugin-order` after the language uses the matching illustration on the
  website. Keep the text inside the fence readable on its own for GitHub and the Markdown export. The
  [website README](https://github.com/mage-os/devdocs-website#guide-diagrams) explains how to add a diagram.
- **PHP samples:** a class file starts with `<?php`, a blank line and `declare(strict_types=1);`. A template starts
  with `<?php` and its `@var` docblock.
- **Example names:** the example module is `Vendor_Module` with the namespace `Vendor\Module`, and its tables, routes
  and IDs start with `vendor_`. A tutorial that builds one feature may name its module after it, such as
  `Vendor_ShippingCarrier`. The example theme is `Vendor/theme`.
- **Hosts:** `shop.example.com` for a production store, other subdomains of `example.com` for other servers, and
  `app.shop.test` for a store on your machine, as Warden names it.
- **Placeholders:** write a value the reader has to supply as `<name>` in lowercase, such as `<sku>` or
  `<packagist-key>`. Write a password in sample configuration as `CHANGE_ME`.
- **Releases:** "Mage-OS 4.2" for the release line these docs describe, as in "Mage-OS 4.2 uses PHPUnit 12". The full
  version for behavior that was tested on a release and for bugs, as in "In Mage-OS 4.0.0 to 4.2.0". "Mage-OS 4" for
  what applies to every 4.x release.
- **Admin** with a capital A is the back office, as in "in the Admin". It stays lowercase in "admin user",
  "admin token" and in code.
- **Link text:** in a list and after "see", use the title of the target page, such as
  [Layout XML](/docs/{{version}}/layout_xml) or [di.xml](/docs/{{version}}/di_xml). In running text, the link can be
  part of the sentence.
- **Line length:** wrap prose at 120 characters, and keep a link or a code span on one line where it fits. Tables,
  headings and code blocks are exempt.
- **Expected results:** when the output of a command or request proves that a step worked, show it, shortened to the
  lines that matter, or say in a sentence what you should see.

A GitHub Action checks every page for front matter, a single H1, `[TOC]`, code block languages, the PHP header, the line
length, and links to sections, which use the `#content-` anchors the site generates. To run the check before you push:

```bash
python3 .github/scripts/check_doc_conventions.py
```

### Add the page to the navigation

The sidebar is built from `documentation.md`. Add your page under the section it belongs to:

```text
- ## Getting started
  - [Installation guide](/docs/{{version}}/installation-guide)
  - [Your new page](/docs/{{version}}/your-new-page)
```

A page that isn't listed there is still published at its URL, but it doesn't appear in the sidebar.

### Check your changes

Check the steps and run the code samples you add or change against the current
Mage-OS release. In the pull request description, say what you tested and which
version you used.

To preview a page exactly as the site renders it, run the website locally as described in
[mage-os/devdocs-website](https://github.com/mage-os/devdocs-website).
