---
description: A development workflow for Mage-OS projects, covering the local environment, Git and branching, coding standards, code review, CI checks and deployment.
keywords: Mage-OS, development workflow, Git, gitflow, branching, coding standard, phpcs, code review, continuous integration, deployment
---

# Recommended development workflows

[TOC]

These practices keep a Mage-OS project consistent, reviewable and deployable, from the first commit to production.

## Local development environment

Develop in an environment that matches production, so problems show up before they reach the live store. A
container-based environment makes this easy; the [installation guide](/docs/{{version}}/installation-guide) shows a
setup with Warden. The environment needs:

- **PHP**: the version you run in production. Mage-OS 4.1 supports PHP 8.3, 8.4 and 8.5.
- **Composer 2**, to install Mage-OS and extensions.
- **Web server**: nginx or Apache with PHP-FPM.
- **Database**: MariaDB 11.4 or MySQL 8.4.
- **OpenSearch 3**: Mage-OS doesn't run without a search engine.
- **Optional services**: Valkey, Varnish and RabbitMQ, if production uses them.

Create the project with
`composer create-project --repository-url=https://repo.mage-os.org/ mage-os/project-community-edition .`, install it as
described in the installation guide, and switch to developer mode with `bin/magento deploy:mode:set developer`.

## Version control

Git is the recommended version control system for Mage-OS projects.

- **Repository structure**: create the repository at the root of the Mage-OS project. Commit `composer.json`,
  `composer.lock`, `app/etc/config.php` and your own code in `app/code` and `app/design`. Install extensions with
  Composer instead of copying them into `app/code`.
- **Ignored files**: copy `.gitignore.sample` from the project root to `.gitignore`. It tracks `app/etc/config.php`, so
  every checkout enables the same modules, and ignores `app/etc/env.php`, `auth.json`, `vendor/`, `generated/`,
  `pub/static/`, `var/`, the standard folders in `pub/media/`, the whole `dev/` directory, and `package.json` and
  `Gruntfile.js` in the project root. Add rules for what it misses: it ignores `node_modules` only in the project root,
  not in a [Hyvä](/docs/{{version}}/hyva-getting-started) theme's `web/tailwind` directory, and it doesn't cover folders that extensions create in `pub/media/`.
- **Branches**: create a branch for each task and merge it into the main branch once it's reviewed and tested, so the
  main branch always contains stable code.
- **Commit messages**: describe what each commit changes, in the imperative ("Add feature X", "Fix issue Y").
- **Tags**: tag every release, so you can find and redeploy any version of your code.

## Branching strategy

A defined branching model lets several developers work in parallel. Gitflow is a common choice:

- **Main branch** (`main` or `master`): production-ready code only. Don't commit to it directly; each merge represents
  a release.
- **Develop branch**: the integration branch for features and fixes. It should always build and pass its tests.
- **Feature branches**: branch off `develop` for each feature or larger change, and merge back into `develop` when it's
  done.
- **Release branches**: branch off `develop` to prepare a release and take last-minute fixes, then merge into both the
  main branch and `develop`.
- **Hotfix branches**: branch off the main branch to fix a critical production issue, then merge into both the main
  branch and `develop`.

## Coding standards

Follow the Magento2 coding standard. The Mage-OS project template already requires `mage-os/magento-coding-standard` as
a development dependency, so you can check your code right away:

```bash
vendor/bin/phpcs --standard=Magento2 app/code/Vendor
```

- **Code sniffer**: run `phpcs` from the command line or in your CI pipeline. See
  [Magento 2 coding standards](/docs/{{version}}/coding-standards) and
  [Static testing](/docs/{{version}}/static-testing).
- **IDE integration**: configure your IDE (for example PhpStorm or Visual Studio Code) to run the Magento2 standard
  while you write code.
- **Pre-commit hooks**: reject commits that violate the standard before they reach the repository.

## Code review

Code review finds bugs early, improves code quality and spreads knowledge across the team.

- **Pull requests**: review every change in a pull request or merge request before it's merged.
- **Reviewers**: assign reviewers who know the affected part of the code base.
- **Checklist**: agree on what reviewers check, for example functionality, performance, security and upgrade safety.
- **Constructive feedback**: explain why you suggest a change, and focus on the code, not the person.
- **Automated checks**: let CI run the coding standard, static analysis and tests, so reviewers can focus on the logic.

## Continuous integration

Run these checks automatically on every pull request:

- **Coding standard**: `vendor/bin/phpcs --standard=Magento2` on your modules.
- **Static analysis**: PHPStan; the project template already requires `phpstan/phpstan` as a development dependency.
- **Tests**: unit and integration tests for your modules. See [Unit testing](/docs/{{version}}/unit-testing) and
  [Integration testing](/docs/{{version}}/integration-testing).
- **Build**: `composer install --no-dev`, `bin/magento setup:di:compile` and `bin/magento setup:static-content:deploy`.
  The build doesn't need a web server or a database, as long as `app/etc/config.php` contains your websites and stores
  (`bin/magento app:config:dump scopes`), and a failing compile is caught before it reaches a server.
  [Deploying to production](/docs/{{version}}/production-deployment) has a GitHub Actions example.

Keep the pipeline configuration in the repository, next to the code it checks.

## Deployment

Deploy a build that passed CI, never a working copy. [Deploying to production](/docs/{{version}}/production-deployment)
covers the server stack, the split between `app/etc/config.php` and `app/etc/env.php`, production mode, and the build
and deploy commands, including when `setup:upgrade` and maintenance mode are needed.
