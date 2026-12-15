---
description: Run Graycore's check-extension workflow on GitHub Actions to compile a module, check coding standards and run tests on Mage-OS and Magento Open Source.
keywords: Mage-OS, Graycore, GitHub Actions, extension CI, check-extension.yaml, supported-version, PHPStan, PHPUnit, integration tests, setup:di:compile
---

# Check an extension with GitHub Actions

[TOC]

[Graycore's check-extension workflow](https://github.com/graycoreio/github-actions-magento2/blob/v9.5.0/docs/workflows/check-extension.md)
tests your module on each release you select. On every pull request it creates
a fresh project, installs the checked-out module through a Composer path
repository and runs compilation and tests. You can check compatibility before
tagging a release or publishing the package.

Use this workflow in the extension's repository. For a store with its own
`composer.lock`, see
[Build check in CI](/docs/{{version}}/production-deployment#content-build-check-in-ci).

By default, this example uses Graycore v9.5.0 to check Mage-OS 4.2.0.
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
        uses: graycoreio/github-actions-magento2/supported-version@1be69caf86f87951729cca1975e13151267eeb3e
        with:
          project: mage-os
          kind: currently-supported

  check-extension:
    needs: versions
    uses: graycoreio/github-actions-magento2/.github/workflows/check-extension.yaml@1be69caf86f87951729cca1975e13151267eeb3e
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
[Graycore v9.5.0](https://github.com/graycoreio/github-actions-magento2/releases/tag/v9.5.0).
Update them together when you need newer releases in the matrix.

## Choose the versions

Set `project` on the
[supported-version action](https://github.com/graycoreio/github-actions-magento2/tree/v9.5.0/supported-version).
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
  "$schema": "https://raw.githubusercontent.com/graycoreio/github-actions-magento2/v9.5.0/resolve-check-config/check-extension.schema.json",
  "jobs": {
    "integration_test": false,
    "phpstan": true
  }
}
```

If the module also lacks unit tests, add `"unit-test-extension": false` under
`jobs`. Remove each exception when you add that suite. Use the exact job names
above, including the underscore in `integration_test`.

## Check the first run

Open the pull request's **Checks** tab. Look for the release in the compile
and test job names. The Mage-OS 4.2.0 entry in v9.5.0 uses PHP 8.5. Its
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
[demo workflow](https://github.com/graycoreio/github-actions-magento2/blob/v9.5.0/.github/workflows/_internal_check_extension.yaml)
and [job configuration](https://github.com/graycoreio/github-actions-magento2/blob/v9.5.0/.github/check-extension.json)
with its [successful run](https://github.com/graycoreio/github-actions-magento2/actions/runs/49383596833).
It ran compilation, unit, integration and Playwright tests on both
Mage-OS 4.2.0 editions.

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
