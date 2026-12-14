---
description: csp_whitelist.xml reference for Mage-OS. Add hosts and hashes to the Content Security Policy from a module or a theme, per area.
keywords: Mage-OS, csp_whitelist.xml, Content Security Policy, CSP, script-src, connect-src, host, hash, Magento_Csp, theme
---

# csp_whitelist.xml

[TOC]

`csp_whitelist.xml` adds hosts and hashes to the directives of the Content Security Policy (CSP) header.
`Magento\Csp\Model\Collector\CspWhitelistXml\Reader` reads the files, and `Magento_Csp` merges their values into the
policy that it builds from the configuration and the other sources. How the policy works, report-only and restrict mode,
and when hashes take effect are explained on [Content Security Policy](/docs/{{version}}/content-security-policy).

## Location and merging

| File | Applies to |
|------|------------|
| `<module>/etc/csp_whitelist.xml` | Storefront and Admin |
| `<module>/etc/frontend/csp_whitelist.xml` | Storefront |
| `<module>/etc/adminhtml/csp_whitelist.xml` | Admin |
| `<theme>/etc/csp_whitelist.xml` | Pages that use the theme or a child theme of it |

- Files merge by policy `id` and value `id`. A value with the same `id` in a module that loads later replaces the
  value: on a test store, a second module that repeated the value `id` `vendor-faq-search` with another host replaced
  the host in the header. A value can't be removed.
- A theme file is read after the module files, parent theme first (the parent is set in
  [theme.xml](/docs/{{version}}/theme_xml)). On the test store, a `font-src` host in the `etc/csp_whitelist.xml` of a
  Luma child theme appeared in the header only after the child theme was assigned to the store view.
- The merged file is cached in the `config` cache, and the full page cache stores the header with the page. Run
  `bin/magento cache:flush` after a change.
- Schema: `urn:magento:module:Magento_Csp:etc/csp_whitelist.xsd`.

## Example

A module that loads a search widget from `https://search.example.com`, calls an API at `https://api.search.example.com`
and runs the inline script `window.vendorFaqInit = true;`. `etc/csp_whitelist.xml`:

```xml
<?xml version="1.0"?>
<csp_whitelist xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
               xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Csp:etc/csp_whitelist.xsd">
    <policies>
        <policy id="script-src">
            <values>
                <value id="vendor-faq-search" type="host">https://search.example.com</value>
                <value id="vendor-faq-init" type="hash"
                       algorithm="sha256">5pfHaWftwxYEvb3dT4TcXxKis5UsdF5M79+NI0iStHg=</value>
            </values>
        </policy>
        <policy id="connect-src">
            <values>
                <value id="vendor-faq-api" type="host">https://api.search.example.com</value>
            </values>
        </policy>
    </policies>
</csp_whitelist>
```

The hash is the base64-encoded SHA-256 digest of the exact script content:

```bash
printf '%s' 'window.vendorFaqInit = true;' | openssl dgst -sha256 -binary | base64
```

After `bin/magento cache:flush`, the storefront and the Admin sent the hosts at the end of the host lists of their
directives (shortened):

```text
script-src assets.adobedtm.com ... https://search.example.com 'self' 'unsafe-inline' 'unsafe-eval'
connect-src dpm.demdex.net ... https://api.search.example.com directory.mage-os.org ingress.flareapp.io 'self' 'unsafe-inline'
```

The hash isn't in these headers, because they allow `'unsafe-inline'`. Mage-OS adds hashes only to directives without
`'unsafe-inline'`, such as on the payment pages, see
[Allow a host or a hash](/docs/{{version}}/content-security-policy#content-allow-a-host-or-a-hash).

## Reference

### csp_whitelist

The root element. Contains one `policies` element.

### policies

Contains `policy` elements.

### policy

| Attribute | Required | Description |
|-----------|----------|-------------|
| `id` | yes | Name of the CSP directive, such as `script-src`, `style-src`, `img-src`, `font-src`, `connect-src`, `frame-src`, `media-src` or `form-action`. |

Contains `values` elements.

Mage-OS doesn't check the directive name. A directive that the configuration of `Magento_Csp` doesn't set, such as
`worker-src`, is added to the header with only the values of the whitelist: a test policy `worker-src` sent
`worker-src https://worker.example.com`, without `'self'`. The browser then no longer falls back to `child-src` and
`script-src` for workers, so in restrict mode every worker that isn't on the list is blocked, including the store's
own. Use the directives of the default policy, shown on
[Content Security Policy](/docs/{{version}}/content-security-policy#content-the-default-policy).

### values

Contains one or more `value` elements.

### value

The text of the element is the host or the hash.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `id` | yes | Unique within the policy across all modules and themes. Prefix it with your module name. |
| `type` | yes | `host` or `hash`. |
| `algorithm` | for hashes | Hash algorithm, for example `sha256`. |

A `host` value is written to the header as it is: a host with scheme (`https://cdn.example.com`), a wildcard host
(`*.example.com`) or a scheme (`data:`). Write the hosts with `https://` unless the service also needs plain HTTP.

Everything on this page was run on Mage-OS 4.0.0 in developer mode with Luma and a Luma child theme. Mage-OS 4.1.0
and 4.2.0 don't change `Magento_Csp`.

## Related pages

- [Content Security Policy](/docs/{{version}}/content-security-policy)
- [Best practices for secure development](/docs/{{version}}/best-practices-for-secure-development)
- [config.xml](/docs/{{version}}/config_xml) for the `csp/` settings
