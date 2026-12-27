---
description: Run Graycore's check-extension workflow on GitHub Actions to compile a module, check coding standards and run tests on Mage-OS and Magento Open Source.
keywords: Mage-OS, Graycore, GitHub Actions, extension CI, check-extension.yaml, supported-version, PHPStan, PHPUnit, integration tests, setup:di:compile, composer audit, security advisory
---

# Check an extension with GitHub Actions

[TOC]

[Graycore's check-extension workflow](https://github.com/graycoreio/github-actions-magento2/blob/v10.0.0/docs/workflows/check-extension.md)
tests your module on each release you select. On every pull request it creates
a fresh project, installs the checked-out module through a Composer path
repository and runs compilation and tests. You can check compatibility before
tagging a release or publishing the package.

Use this workflow in the extension's repository. For a store with its own
`composer.lock`, see
[Build check in CI](/docs/{{version}}/production-deployment#content-build-check-in-ci).

By default, this example uses Graycore v10.0.0 to check Mage-OS 4.2.0.
On the DevDocs site, turn on **Test the full ecosystem** to add Mage-OS
Minimal Edition and three Magento Open Source releases. The switch updates
both the diagram and the YAML you copy under **Add the workflow**.

```text diagram=extension-ci
Pull request → supported-version → version matrix
  ├─ For each version → Compile ✓  Unit tests ✓  Integration tests ✓
  └─ Once per run     → Coding standard ✓
All enabled checks pass → Check Extension Success ✓
```

## Add the workflow

Commit the module's `composer.json`, including its package `name`. The example
assumes that file is at the repository root, the default branch is `main` and
the module has tests in `Test/Unit` and `Test/Integration`. If either suite is
missing, [configure the checks](/docs/{{version}}/check-an-extension-with-github-actions#content-choose-the-checks)
in the same pull request.

Create `.github/workflows/check-extension.yml` in the extension repository.

```yaml
name: Extension CI

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  versions:
    runs-on: ubuntu-latest
    outputs:
      matrix: ${{ steps.versions.outputs.matrix }}
    steps:
      - id: versions
        uses: graycoreio/github-actions-magento2/supported-version@98d5e6a16f0b63de93818c4504c25e35c8d57edd
        with:
          project: mage-os
          kind: currently-supported

  check-extension:
    needs: versions
    uses: graycoreio/github-actions-magento2/.github/workflows/check-extension.yaml@98d5e6a16f0b63de93818c4504c25e35c8d57edd
    with:
      matrix: ${{ needs.versions.outputs.matrix }}
      magento_repository: https://repo.mage-os.org/
      fail-fast: false
```

The `versions` job builds a matrix of releases, PHP versions, Composer
versions and services. Pass its JSON output unchanged to `check-extension`.
GitHub calls the reusable workflow at the job level, so the second job has no
`runs-on` or `steps`. With `fail-fast: false`, a failure on one release leaves
the other versions running.

Both `uses` lines point to the commit for
[Graycore v10.0.0](https://github.com/graycoreio/github-actions-magento2/releases/tag/v10.0.0).
Update them together when you need newer releases in the matrix.

## Choose the versions

Set `project` on the
[supported-version action](https://github.com/graycoreio/github-actions-magento2/tree/v10.0.0/supported-version).
Its default is `magento-open-source`. Setting the Composer URL alone doesn't
select Mage-OS.

| Target | `project` on the action | `magento_repository` on the workflow |
|---|---|---|
| Mage-OS Community Edition | `mage-os` | `https://repo.mage-os.org/` |
| Mage-OS Minimal Edition | `mage-os-minimal` | `https://repo.mage-os.org/` |
| Magento Open Source | `magento-open-source` | Omit for the public mirror. |
| All three | `ecosystem` | Each entry supplies its own repository. |

For a shared extension, use `project: ecosystem` and omit
`magento_repository`. Check that your
[Composer requirements](/docs/{{version}}/migrate-magento-open-source-to-mage-os#content-what-an-extension-or-theme-should-require)
allow installation on each target.

`currently-supported` uses release and end-of-life dates from the selected
action version. To reproduce a failure on Mage-OS 4.2.0 after the supported
releases change, replace the `with` block of the `versions` step with this one.

```yaml
with:
  project: mage-os
  kind: custom
  custom_versions: mage-os/project-community-edition:4.2.0
```

For `magento-open-source`, a release line leaves `currently-supported` when
[Adobe's standard support](https://experienceleague.adobe.com/en/docs/commerce-operations/release/planning/lifecycle-policy)
ends. Extended support for Adobe Commerce doesn't keep it in the matrix.

| Magento Open Source | Leaves the matrix on |
|---|---|
| 2.4.7 | May 31, 2027 |
| 2.4.8 | May 31, 2028 |
| 2.4.9 | May 31, 2029 |

The Mage-OS
[supported-version action](https://github.com/mage-os/github-actions/tree/main/supported-version)
uses the same dates on `main` and in releases after 2.1.1. Version 2.1.1 drops
2.4.7 and 2.4.8 on April 9 and 2.4.9 on May 12 of those years.

The Mage-OS action
[v2.1.3](https://github.com/mage-os/github-actions/releases/tag/v2.1.3)
changes two defaults. Both changes apply to exact versions and version ranges.

- For Mage-OS 1.0.2 to 4.1.0 and Magento Open Source 2.4.7 to 2.4.9, the
  action switched from Composer 2.10.2 to 2.11.4. Mage-OS 4.2.0 already
  used Composer 2.11.4.
- For Mage-OS 3.0.0 to 3.6.0, it also switched from PHP 8.4 to 8.5.

A workflow pinned to `v2.1.3` or later, or to `main`, gets both changes.
They don't affect workflows pinned to `v2.1.2` or earlier.

Graycore v10.0.0 makes the same changes in its own supported-version action.
It uses Composer 2.11.4 for Mage-OS 1.0.2 to 4.1.0 except 2.2.1, Mage-OS
Minimal Edition 3.0.0 to 4.1.0 and Magento Open Source 2.4.7 to 2.4.9, and
PHP 8.5 for Mage-OS 3.1.0 to 3.6.0. Graycore v9.5.0 used Composer 2.9.8 or
2.10.2 and PHP 8.4 for those releases. The Mage-OS 4.2.0 entry doesn't change.

## Choose the checks

By default, Graycore compiles the project, runs both PHPUnit suites and
checks the coding standard.

| Job | Runs on | What it runs |
|---|---|---|
| `compile-extension` | Each version | `bin/magento setup:di:compile` |
| `unit-test-extension` | Each version | PHPUnit on `Test/Unit` |
| `integration_test` | Each version | PHPUnit on `Test/Integration` |
| `coding-standard` | Once | PHP_CodeSniffer with your ruleset or Magento2 |
| `phpstan` | Once, opt-in | PHPStan with your config or a generated one |
| `e2e-test` | Each version, opt-in | Playwright in `Test/e2e` |

For example, a module with unit tests but no integration suite can enable
PHPStan and skip integration tests.
Create `.github/check-extension.json` at the repository root.

```json
{
  "$schema": "https://raw.githubusercontent.com/graycoreio/github-actions-magento2/v10.0.0/resolve-check-config/check-extension.schema.json",
  "jobs": {
    "integration_test": false,
    "phpstan": true
  }
}
```

If the module also lacks unit tests, add `"unit-test-extension": false` under
`jobs`. Remove each exception when you add that suite. Use the exact job names
above, including the underscore in `integration_test`.

The v10.0.0 schema also accepts `static-content`, but the workflow has no job
that reads it. Setting `"static-content": true` doesn't run
`setup:static-content:deploy`.

## Audit the dependencies

Graycore's workflow doesn't run `composer audit`. It even installs
[packages with known advisories](https://github.com/graycoreio/github-actions-magento2/tree/v10.0.0/fix-magento-install#ignored-advisories)
when a platform release has no fixed alternative. To check the packages your
module pulls in, add this job under `jobs` in `check-extension.yml`.

```yaml
  dependency-audit:
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        php: ['8.3', '8.5']
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
      - uses: shivammathur/setup-php@c91f2a269170e088f7ac26baf75b2ed61772ce8a # 2.41.0
        with:
          php-version: ${{ matrix.php }}
          tools: composer:v2
      - run: composer config repositories.mage-os composer https://repo.mage-os.org/
      - run: composer update --no-install --no-blocking --no-progress
      - run: composer audit --locked --abandoned=report
```

Set `php` to the lowest and highest version your module supports, because
Composer can select different releases for each. To audit the packages of
Magento Open Source instead, use `https://mirror.mage-os.org/`.

Without advisories, the last step prints this line. It can also list abandoned
packages, which don't fail the job.

```text
No security vulnerability advisories found.
```

Keep `--no-blocking`. By default, Composer leaves releases with an advisory
out of the update. If no other release fits, the error may only mention the
PHP version that the fixed releases need.

**Check Extension Success** doesn't cover this job. A new advisory blocks
merging only if you require the audit as well.

### Accept an advisory without a fix

Advisories can appear at any time, so the audit can fail on a pull request
that changes no dependencies. The job selects the newest releases it can. If
it fails, there is no fixed release yet, or something rules it out. Run the
job's Composer commands on the affected PHP version, then ask Composer about
the lowest fixed release named in the advisory. This example is the
[`laminas-session` advisory of December 15, 2026](https://github.com/laminas/laminas-session/security/advisories/GHSA-6m7g-c5jv-w9g5)
on PHP 8.1.

```bash
composer why-not laminas/laminas-session 2.26.1 --locked
```

```text
laminas/laminas-session 2.26.1 requires php (~8.2.0 || ~8.3.0 || ~8.4.0 || ~8.5.0 but 8.1.34 is installed)
```

If your own version constraint is the cause, change it. If it's the PHP
version or the platform, read the advisory and check whether your module uses
the affected code. If it doesn't, accept only this advisory and record the
reason. This setting needs Composer 2.10 or later.

```bash
composer config --json --merge policy.advisories.ignore-id \
    '{"PKSA-1hv9-tg79-ww3r": "Fixed laminas-session releases need PHP 8.2"}'
```

Commit the change in `composer.json`. The audit then lists the advisory as
ignored, with your reason, and still fails on any other. A store that installs
your module keeps seeing the advisory, because Composer reads this setting
only from the root project.

The entry covers every PHP version, and Composer doesn't tell you when you can
remove it. On its `main` branch, the Shopping Feed module uses a stricter
check. It keeps
[one list of accepted advisories per platform](https://github.com/mage-os/module-shopping-feed/blob/aa81bdd2c9abd5f7f5d6fd9959357a7108f77254/.github/scripts/platform-advisories.php),
and the list for PHP 8.1 only applies to
[exact package versions](https://github.com/mage-os/module-shopping-feed/blob/aa81bdd2c9abd5f7f5d6fd9959357a7108f77254/.github/scripts/check-development-audit.php)
such as `laminas-session` 2.25.1. The check also fails when an accepted
advisory is no longer reported.

## Check the first run

Open the pull request's **Checks** tab. Look for the release in the compile
and test job names. The Mage-OS 4.2.0 entry in v10.0.0 uses PHP 8.5. Its
integration job starts MariaDB, OpenSearch, RabbitMQ and Valkey. With the
default checks enabled, you should see these jobs among the results.

```text
compile-extension (mage-os/project-community-edition:4.2.0)
unit-test-extension (mage-os/project-community-edition:4.2.0)
integration_test (mage-os/project-community-edition:4.2.0)
```

The coding standard and PHPStan jobs use a separate matrix. A Magento job
name there is expected even if you selected only Mage-OS.

If you require a single status check for merging, select
**Check Extension Success** under the calling job's name. It fails if any of
the jobs it depends on failed or was cancelled. Skipped jobs don't fail it,
so check which suites actually ran.

## Troubleshoot a failed check

- **Composer can't find the module.** Check the package name in
  `composer.json`. If the file lives in `packages/module-example/`, add
  `path: packages/module-example` next to `matrix` in the `check-extension` job.
  Keep `.github/check-extension.json` at the repository root.
- **PHPUnit can't find the suite.** Check the spelling and case of `Test/Unit`
  and `Test/Integration` relative to the module's `composer.json`. The workflow
  looks under `vendor/<vendor>/<package>/` in the test project.
- **Installation needs a private package.** Public Mage-OS packages need no
  credentials. For trusted runs, store a Composer `auth.json` with read-only
  package credentials as an
  [Actions secret](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)
  named `COMPOSER_AUTH`. Map it to `composer_auth` under the calling job's
  `secrets` key. Pull requests from forks don't receive that secret. Keep
  jobs with credentials separate from untrusted pull request code.

## Working examples

For a working example, compare Graycore's
[demo workflow](https://github.com/graycoreio/github-actions-magento2/blob/v10.0.0/.github/workflows/_internal_check_extension.yaml)
and [job configuration](https://github.com/graycoreio/github-actions-magento2/blob/v10.0.0/.github/check-extension.json)
with its [successful run](https://github.com/graycoreio/github-actions-magento2/actions/runs/52138947361).
It ran compilation, unit, integration and Playwright tests on both
Mage-OS 4.2.0 editions. The run used the commit after v10.0.0, which only
points the internal action references back to `main`.

The Mage-OS Theme Optimization module uses an
[ecosystem matrix](https://github.com/mage-os/module-theme-optimization/blob/c6bc0bf07613b5aded51069ea8f56b5fcfd9abed/.github/workflows/ci.yml)
and
[disables integration tests](https://github.com/mage-os/module-theme-optimization/blob/c6bc0bf07613b5aded51069ea8f56b5fcfd9abed/.github/check-extension.json).
Its [v9.4.1 run](https://github.com/mage-os/module-theme-optimization/actions/runs/49363348366)
shows the unit and compile jobs for each version and a single coding standard
check.

## Related pages

- [Create and package an extension](/docs/{{version}}/create-and-package-an-extension)
- [Unit testing](/docs/{{version}}/unit-testing)
- [Integration testing](/docs/{{version}}/integration-testing)
- [Static testing](/docs/{{version}}/static-testing)
