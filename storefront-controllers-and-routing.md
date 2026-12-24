---
description: Build storefront controllers in Mage-OS with routes.xml, action interfaces, result types, form keys, customer login, 404s, URL rewrites and routers.
keywords: Mage-OS controller, storefront controller, routes.xml, frontName, HttpGetActionInterface, HttpPostActionInterface, PageFactory, JsonFactory, RedirectFactory, ForwardFactory, RawFactory, form key, CsrfAwareActionInterface, X-Requested-With, AccountInterface, NotFoundException, noroute, url_rewrite, RouterList, custom router, full page cache, Varnish, X-Magento-Cache-Debug, compiled_config, hyva.getFormKey
---

# Storefront controllers and routing

[TOC]

A storefront controller answers a URL of the storefront: it reads the request and returns a page, JSON, a redirect or
another result. This page builds a module `Vendor_Hello` with an action for each result type, a POST endpoint, a page
for logged-in customers, a URL rewrite and a custom router. For each one it shows the response and what the full page
cache does with it.

[How a request is handled](/docs/{{version}}/overview-of-the-architectural-components#content-how-a-request-is-handled)
explains the way from `pub/index.php` through the routers to the action.
[Module development](/docs/{{version}}/module-development) covers `registration.php`, `module.xml` and enabling a
module. For Admin controllers, see [Admin pages](/docs/{{version}}/working-with-adminhtml).

Everything on this page was run on Mage-OS 4.0.0 in developer mode, with Luma, Varnish as the full page cache and
Valkey. Mage-OS 4.1.0 and 4.2.0 don't change the routing, the request validation or the result classes.

```text
app/code/Vendor/Hello/
├── Controller/
│   ├── Account/
│   │   └── Index.php
│   ├── Greeting/
│   │   ├── Index.php
│   │   ├── Languages.php
│   │   ├── Save.php
│   │   ├── Show.php
│   │   └── Text.php
│   ├── Index/
│   │   ├── Index.php
│   │   └── Legacy.php
│   ├── Router/
│   │   └── GreetingRouter.php
│   └── Webhook/
│       └── Receive.php
├── Setup/Patch/Data/AddHelloUrlRewrite.php
├── ViewModel/CustomerGreeting.php
├── etc/
│   ├── frontend/
│   │   ├── di.xml
│   │   └── routes.xml
│   └── module.xml
├── view/frontend/
│   ├── layout/
│   │   ├── vendor_hello_account_index.xml
│   │   └── vendor_hello_index_index.xml
│   └── templates/
│       ├── account.phtml
│       └── greeting.phtml
└── registration.php
```

`etc/module.xml` loads the module after `Magento_Customer`, whose `AccountInterface` the customer page uses:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Vendor_Hello">
        <sequence>
            <module name="Magento_Customer"/>
        </sequence>
    </module>
</config>
```

## Map a URL to an action

`etc/frontend/routes.xml` gives the module the front name `hello`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:App/etc/routes.xsd">
    <router id="standard">
        <route id="vendor_hello" frontName="hello">
            <module name="Vendor_Hello"/>
        </route>
    </router>
</config>
```

The file must be in `etc/frontend/` and use the router `standard`. [routes.xml](/docs/{{version}}/routes_xml) describes
its elements, Admin routes and how to add controllers to a route of another module.

A storefront URL has the form `/<frontName>/<controller>/<action>`, and the standard router turns it into a class
under the module's `Controller/` directory:

| URL | Action class |
|-----|--------------|
| `/hello` | `Vendor\Hello\Controller\Index\Index` |
| `/hello/greeting` | `Vendor\Hello\Controller\Greeting\Index` |
| `/hello/greeting/show` | `Vendor\Hello\Controller\Greeting\Show` |
| `/hello/greeting/show/lang/de` | `Vendor\Hello\Controller\Greeting\Show` with the parameter `lang` = `de` |

- A missing controller or action segment defaults to `index`. `/hello`, `/hello/`, `/hello/index` and
  `/hello/index/index` all run `Controller/Index/Index.php`.
- Segments after the action are key/value pairs. `getParam('lang')` returns `de` for
  `/hello/greeting/show/lang/de` and for `/hello/greeting/show?lang=de`.
- The front name is case-sensitive, the other segments aren't: `/hello/GREETING/SHOW` runs `Show`,
  `/Hello/greeting/show` returns 404.
- An action named after a PHP reserved word gets the suffix `Action`: `/hello/greeting/new` runs
  `Controller/Greeting/NewAction.php`.
- The route `id` is used inside Mage-OS. URLs are built from it (`setPath('vendor_hello/greeting/show')` on a
  redirect), and the layout handle of a page starts with it (`vendor_hello_index_index`).

### Make a new route or action answer

Mage-OS caches the routes and the list of action classes in two different cache types. Run the matching command, or
the new URL returns 404:

| Change | Command |
|--------|---------|
| New or changed `routes.xml` | `bin/magento cache:clean config full_page` |
| New action class | `bin/magento cache:clean compiled_config full_page` |
| New constructor parameter of an action | `rm -rf generated/code/Vendor/Hello` |

`Show.php` was added to the module, and its URL was called after each command:

```bash
curl -s -o /dev/null -w '%{http_code}\n' https://example.com/hello/greeting/show/lang/de
bin/magento cache:clean config full_page
curl -s -o /dev/null -w '%{http_code}\n' https://example.com/hello/greeting/show/lang/de
bin/magento cache:clean compiled_config full_page
curl -s -o /dev/null -w '%{http_code}\n' https://example.com/hello/greeting/show/lang/de
```

```text
404
Cleaned cache types:
config
full_page
404
Cleaned cache types:
compiled_config
full_page
200
```

A changed front name behaved the other way round: `compiled_config` didn't help, `config` did.
[What to run after a change](/docs/{{version}}/recommended-development-workflows#content-what-to-run-after-a-change)
lists the commands for the other kinds of change. In production mode, Mage-OS reads the list of action classes from
`generated/metadata/`, which `setup:di:compile` writes, so a new action needs a new build. See
[Module development](/docs/{{version}}/module-development#content-in-production-mode).

## Write an action class

An action is a class with an `execute()` method that returns a result. `Controller/Index/Index.php` returns a page:

```php
<?php

declare(strict_types=1);

namespace Vendor\Hello\Controller\Index;

use Magento\Framework\App\Action\HttpGetActionInterface;
use Magento\Framework\View\Result\Page;
use Magento\Framework\View\Result\PageFactory;

class Index implements HttpGetActionInterface
{
    public function __construct(
        private readonly PageFactory $pageFactory
    ) {
    }

    public function execute(): Page
    {
        $page = $this->pageFactory->create();
        $page->getConfig()->getTitle()->set(__('Hello'));

        return $page;
    }
}
```

- The interface states which HTTP methods the action accepts. Mage-OS answers every other method with the 404 page:
  a GET request to the POST action `Save` below and a POST request to the GET action `Show` both returned 404.

  | Interface | Methods |
  |-----------|---------|
  | `Magento\Framework\App\Action\HttpGetActionInterface` | GET and HEAD |
  | `Magento\Framework\App\Action\HttpPostActionInterface` | POST |
  | `HttpPutActionInterface`, `HttpPatchActionInterface`, `HttpDeleteActionInterface` in the same namespace | PUT, PATCH, DELETE |

  An action can implement several of them.

  **Unreleased.** On `main`,
  [`HttpQueryActionInterface`](https://github.com/mage-os/mageos-magento2/pull/479) in the same namespace accepts QUERY,
  the method of RFC 10008 for safe requests with a body. Read the body with `$request->getContent()`. In Mage-OS 4.0.0
  to 4.2.0, a QUERY request to any action returns the 404 page.
- Inject the result factories and everything else through the constructor. Read input from
  `Magento\Framework\App\RequestInterface` and validate it, as described in
  [Read input from the request object](/docs/{{version}}/best-practices-for-secure-development#content-read-input-from-the-request-object).
- Don't extend `Magento\Framework\App\Action\Action`. It's deprecated since Magento 2.4.0 (framework 103.0.0) in
  favor of implementing the interfaces.
- Every action gets an interceptor in `generated/code/`. After you add a constructor parameter, the page fails with
  "Too few arguments to function ...::__construct()" until you delete the module's directory there.

## Return a result

| Result | Factory | Use it for |
|--------|---------|------------|
| Page | `Magento\Framework\View\Result\PageFactory` | HTML rendered from layout XML and templates |
| JSON | `Magento\Framework\Controller\Result\JsonFactory` | Data for JavaScript |
| Forward | `Magento\Framework\Controller\Result\ForwardFactory` | Running another action in the same request |
| Redirect | `Magento\Framework\Controller\Result\RedirectFactory` | Sending the browser to another URL |
| Raw | `Magento\Framework\Controller\Result\RawFactory` | Any other content, such as plain text, CSV or XML |

`Magento\Framework\Controller\ResultFactory` creates all of them as well (`create(ResultFactory::TYPE_JSON)`), but the
typed factories give `execute()` a precise return type. Every result has `setHttpResponseCode()` and `setHeader()`.

### Page

A page result loads the layout handles `default` and `<route id>_<controller>_<action>`, here
`vendor_hello_index_index`. `view/frontend/layout/vendor_hello_index_index.xml` adds a template to the content:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="content">
            <block name="vendor.hello.greeting" template="Vendor_Hello::greeting.phtml"/>
        </referenceContainer>
    </body>
</page>
```

`view/frontend/templates/greeting.phtml`:

```php
<?php
/** @var \Magento\Framework\View\Element\Template $block */
/** @var \Magento\Framework\Escaper $escaper */
?>
<p><?= $escaper->escapeHtml(__('Hello from Vendor_Hello.')) ?></p>
```

```bash
curl -s https://example.com/hello | grep -o '<title>[^<]*</title>\|vendor_hello-index-index\|Hello from Vendor_Hello.'
```

```text
<title>Hello</title>
vendor_hello-index-index
Hello from Vendor_Hello.
```

Luma writes the handle into the class of the `<body>` element as `vendor_hello-index-index`. The page renders with
the theme of the store view. On a Hyvä store view, your templates must use Alpine.js instead of RequireJS and
Knockout, see [Hyvä compatibility modules](/docs/{{version}}/hyva-module-compatibility).
[Layouts, blocks and templates](/docs/{{version}}/layouts-blocks-and-templates) covers layout files and view models.

### JSON

`Controller/Greeting/Show.php` returns a greeting as JSON, and a 404 page for a language it doesn't know:

```php
<?php

declare(strict_types=1);

namespace Vendor\Hello\Controller\Greeting;

use Magento\Framework\App\Action\HttpGetActionInterface;
use Magento\Framework\App\RequestInterface;
use Magento\Framework\Controller\Result\Json;
use Magento\Framework\Controller\Result\JsonFactory;
use Magento\Framework\Exception\NotFoundException;

class Show implements HttpGetActionInterface
{
    private const GREETINGS = ['en' => 'Hello', 'de' => 'Hallo', 'fr' => 'Bonjour'];

    public function __construct(
        private readonly RequestInterface $request,
        private readonly JsonFactory $jsonFactory
    ) {
    }

    /**
     * @throws NotFoundException
     */
    public function execute(): Json
    {
        $lang = (string)$this->request->getParam('lang');
        if (!isset(self::GREETINGS[$lang])) {
            throw new NotFoundException(__('Unknown language.'));
        }

        return $this->jsonFactory->create()->setData([
            'lang' => $lang,
            'greeting' => self::GREETINGS[$lang],
        ]);
    }
}
```

```bash
curl -s -w '\n' https://example.com/hello/greeting/show/lang/de
curl -s -o /dev/null -w '%{http_code} %{content_type}\n' https://example.com/hello/greeting/show/lang/xx
```

```text
{"lang":"de","greeting":"Hallo"}
404 text/html; charset=UTF-8
```

The JSON result sets `Content-Type: application/json`. For an error that JavaScript should handle, return JSON with
an error status instead of throwing, as `Save` does below.

### Forward

`Controller/Greeting/Index.php` answers `/hello/greeting` by running `show` with the language `en`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Hello\Controller\Greeting;

use Magento\Framework\App\Action\HttpGetActionInterface;
use Magento\Framework\Controller\Result\Forward;
use Magento\Framework\Controller\Result\ForwardFactory;

class Index implements HttpGetActionInterface
{
    public function __construct(
        private readonly ForwardFactory $forwardFactory
    ) {
    }

    public function execute(): Forward
    {
        return $this->forwardFactory->create()
            ->setParams(['lang' => 'en'])
            ->forward('show');
    }
}
```

```bash
curl -s -w '\n' https://example.com/hello/greeting
```

```text
{"lang":"en","greeting":"Hello"}
```

A forward happens inside the request: the browser gets the result of `show` without a redirect and keeps the URL.
`forward()` takes the action name and keeps the controller and the module; `setController()` and `setModule()` change
them.

### Redirect

`Controller/Index/Legacy.php` sends an old URL permanently to the start page:

```php
<?php

declare(strict_types=1);

namespace Vendor\Hello\Controller\Index;

use Magento\Framework\App\Action\HttpGetActionInterface;
use Magento\Framework\Controller\Result\Redirect;
use Magento\Framework\Controller\Result\RedirectFactory;

class Legacy implements HttpGetActionInterface
{
    public function __construct(
        private readonly RedirectFactory $redirectFactory
    ) {
    }

    public function execute(): Redirect
    {
        return $this->redirectFactory->create()
            ->setHttpResponseCode(301)
            ->setPath('vendor_hello');
    }
}
```

```bash
curl -s -o /dev/null -D - https://example.com/hello/index/legacy | grep -i -E '^HTTP|^location'
```

```text
HTTP/2 301
location: https://example.com/hello/
```

- `setPath()` takes a route path with the route `id` (`vendor_hello/greeting/show`) and builds the URL with the front
  name. `setUrl()` takes a complete URL, and `setRefererOrBaseUrl()` goes back to the referring page.
- Without `setHttpResponseCode()`, the redirect is a 302.

### Raw

`Controller/Greeting/Text.php` returns plain text:

```php
<?php

declare(strict_types=1);

namespace Vendor\Hello\Controller\Greeting;

use Magento\Framework\App\Action\HttpGetActionInterface;
use Magento\Framework\Controller\Result\Raw;
use Magento\Framework\Controller\Result\RawFactory;

class Text implements HttpGetActionInterface
{
    public function __construct(
        private readonly RawFactory $rawFactory
    ) {
    }

    public function execute(): Raw
    {
        return $this->rawFactory->create()
            ->setHeader('Content-Type', 'text/plain; charset=UTF-8', true)
            ->setContents("Hello\nHallo\nBonjour\n");
    }
}
```

```bash
curl -s -i https://example.com/hello/greeting/text | grep -i -E '^content-type|^Hello|^Hallo|^Bonjour'
```

```text
content-type: text/plain; charset=UTF-8
Hello
Hallo
Bonjour
```

## Accept POST requests

Before a POST action runs, `Magento\Framework\App\Request\CsrfValidator` checks the `form_key` parameter against the
form key of the session:

| Request | Answer |
|---------|--------|
| POST with a valid `form_key` parameter | The action runs. |
| POST without a valid form key | A 302 redirect to the referring page, or the home page, with the message "Invalid Form Key. Please refresh the page." The action doesn't run. |
| POST with the header `X-Requested-With: XMLHttpRequest` | The action runs, with or without a form key. The core doesn't check it. |

`Controller/Greeting/Save.php` accepts a name by POST. Because AJAX requests skip the core check, the action checks
the form key itself with `Magento\Framework\Data\Form\FormKey\Validator`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Hello\Controller\Greeting;

use Magento\Framework\App\Action\HttpPostActionInterface;
use Magento\Framework\App\RequestInterface;
use Magento\Framework\Controller\Result\Json;
use Magento\Framework\Controller\Result\JsonFactory;
use Magento\Framework\Data\Form\FormKey\Validator as FormKeyValidator;

class Save implements HttpPostActionInterface
{
    public function __construct(
        private readonly RequestInterface $request,
        private readonly JsonFactory $jsonFactory,
        private readonly FormKeyValidator $formKeyValidator
    ) {
    }

    public function execute(): Json
    {
        $result = $this->jsonFactory->create();
        if (!$this->formKeyValidator->validate($this->request)) {
            return $result->setHttpResponseCode(403)->setData(['error' => 'Invalid form key.']);
        }

        $name = trim((string)$this->request->getParam('name'));
        if ($name === '' || mb_strlen($name) > 50) {
            return $result->setHttpResponseCode(400)->setData(['error' => 'Enter a name of up to 50 characters.']);
        }

        return $result->setData(['greeting' => sprintf('Hello, %s!', $name)]);
    }
}
```

On the storefront, the form key comes from the `form_key` cookie: before the action runs, a plugin of
`Magento_PageCache` copies the cookie into the session. JavaScript reads the cookie and sends its value as the
`form_key` parameter, and a form rendered by PHP adds the hidden field with `<?= $block->getBlockHtml('formkey') ?>`.
The `curl` calls set the cookie themselves:

```bash
curl -s -o /dev/null -D - -X POST -d 'name=Ada' https://example.com/hello/greeting/save \
  | grep -i -E '^HTTP|^location|^set-cookie: mage-messages'
curl -s -w '\n' -X POST -H 'X-Requested-With: XMLHttpRequest' -d 'name=Ada' https://example.com/hello/greeting/save
curl -s -w '\n' -X POST -H 'X-Requested-With: XMLHttpRequest' -b 'form_key=Kx3pV9qLm2Rt7sWz' \
  -d 'name=Ada&form_key=Kx3pV9qLm2Rt7sWz' https://example.com/hello/greeting/save
curl -s -o /dev/null -w '%{http_code}\n' https://example.com/hello/greeting/save
```

```text
HTTP/2 302
location: https://example.com/
set-cookie: mage-messages=%5B%7B%22type%22%3A%22error%22%2C%22text%22%3A%22Invalid%20Form%20Key.%20Please%20refresh%20the%20page.%22%7D%5D; ...
{"error":"Invalid form key."}
{"greeting":"Hello, Ada!"}
404
```

1. Without a form key and without the header, the core redirects to the home page and stores the message in the
   `mage-messages` cookie. The action doesn't run.
2. With the header, the core lets the request through, and the action's own check answers 403.
3. With the cookie and the matching parameter, the action runs.
4. The GET request returns 404, because `Save` only implements `HttpPostActionInterface`.

The rules behind this are in
[Change data only through POST requests with a form key](/docs/{{version}}/best-practices-for-secure-development#content-change-data-only-through-post-requests-with-a-form-key).

### Signed requests without a form key

A payment provider or another system that calls your action can't send a form key. Such an action implements
`Magento\Framework\App\CsrfAwareActionInterface` and checks the request another way. `validateForCsrf()` decides
before `execute()` runs:

- `true`: the action runs.
- `false`: Mage-OS returns the response from `createCsrfValidationException()`, or, if that method returns `null`, the
  redirect with "Invalid Form Key". The `X-Requested-With` header doesn't change this.
- `null`: the core check from the table above applies.

`Controller/Webhook/Receive.php` accepts a request whose body is signed with HMAC-SHA256. The secret is in
`app/etc/env.php`, as `'vendor_hello' => ['webhook_secret' => 'a-long-random-string']`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Hello\Controller\Webhook;

use Magento\Framework\App\Action\HttpPostActionInterface;
use Magento\Framework\App\CsrfAwareActionInterface;
use Magento\Framework\App\DeploymentConfig;
use Magento\Framework\App\Request\Http as HttpRequest;
use Magento\Framework\App\Request\InvalidRequestException;
use Magento\Framework\App\RequestInterface;
use Magento\Framework\Controller\Result\Json;
use Magento\Framework\Controller\Result\JsonFactory;
use Magento\Framework\Controller\Result\RawFactory;

class Receive implements HttpPostActionInterface, CsrfAwareActionInterface
{
    public function __construct(
        private readonly RequestInterface $request,
        private readonly JsonFactory $jsonFactory,
        private readonly RawFactory $rawFactory,
        private readonly DeploymentConfig $deploymentConfig
    ) {
    }

    public function validateForCsrf(RequestInterface $request): ?bool
    {
        $secret = (string)$this->deploymentConfig->get('vendor_hello/webhook_secret');
        if ($secret === '' || !$request instanceof HttpRequest) {
            return false;
        }
        $expected = hash_hmac('sha256', (string)$request->getContent(), $secret);

        return hash_equals($expected, (string)$request->getHeader('X-Hello-Signature'));
    }

    public function createCsrfValidationException(RequestInterface $request): ?InvalidRequestException
    {
        $response = $this->rawFactory->create()
            ->setHttpResponseCode(403)
            ->setContents('Invalid signature');

        return new InvalidRequestException($response);
    }

    public function execute(): Json
    {
        return $this->jsonFactory->create()->setData(['received' => true]);
    }
}
```

```bash
BODY='{"event":"ping"}'
SIG=$(printf '%s' "$BODY" | openssl dgst -sha256 -hmac 'a-long-random-string' | awk '{print $2}')
curl -s -w '\n' -X POST -H 'Content-Type: application/json' -H "X-Hello-Signature: $SIG" \
  --data "$BODY" https://example.com/hello/webhook/receive
curl -s -w '\n%{http_code}\n' -X POST -H 'Content-Type: application/json' -H 'X-Hello-Signature: 0' \
  --data "$BODY" https://example.com/hello/webhook/receive
```

```text
{"received":true}
Invalid signature
403
```

Implement `CsrfAwareActionInterface` only for requests that you verify in `validateForCsrf()`. Returning `true` without
a check turns off the CSRF protection of the action.

### Call the endpoint from JavaScript

With Hyvä, an Alpine.js component gets the form key from `hyva.getFormKey()`, which returns the value of the
`form_key` cookie and creates the cookie if it's missing. `view/frontend/templates/hyva/greeting-form.phtml`:

```php
<?php

declare(strict_types=1);

use Hyva\Theme\ViewModel\HyvaCsp;
use Magento\Framework\Escaper;
use Magento\Framework\View\Element\Template;

/** @var Template $block */
/** @var Escaper $escaper */
/** @var HyvaCsp $hyvaCsp */
?>
<div x-data="vendorHelloGreeting">
    <form @submit.prevent="submit">
        <input type="text" name="name" class="form-input" :value="name" @input="setName">
        <button type="submit" class="btn btn-primary"><?= $escaper->escapeHtml(__('Say hello')) ?></button>
    </form>
    <p x-show="hasMessage" x-text="message"></p>
</div>
<script>
    function vendorHelloGreeting() {
        return {
            name: '',
            message: '',
            setName(event) {
                this.name = event.target.value;
            },
            hasMessage() {
                return this.message !== '';
            },
            submit() {
                fetch('<?= $escaper->escapeJs($block->getUrl('vendor_hello/greeting/save')) ?>', {
                    method: 'POST',
                    headers: {'X-Requested-With': 'XMLHttpRequest'},
                    body: new URLSearchParams({name: this.name, form_key: hyva.getFormKey()})
                })
                    .then((response) => response.json())
                    .then((data) => {
                        this.message = data.greeting || data.error;
                    });
            }
        };
    }

    window.addEventListener(
        'alpine:init',
        () => Alpine.data('vendorHelloGreeting', vendorHelloGreeting),
        {once: true}
    );
</script>
<?php $hyvaCsp->registerInlineScript() ?>
```

`view/frontend/layout/hyva_vendor_hello_index_index.xml` adds it to the page on Hyvä store views only:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="content">
            <block name="vendor.hello.greeting.form" template="Vendor_Hello::hyva/greeting-form.phtml"/>
        </referenceContainer>
    </body>
</page>
```

The component is written in the CSP-compatible style described in
[Alpine.js components in Hyvä](/docs/{{version}}/hyva-alpine-components). In Luma, `$.ajax()` of jQuery sends the
`X-Requested-With` header by itself, and `$.mage.cookies.get('form_key')` from `mage/cookies` returns the form key.
On the Luma test store, the same `fetch()` call answered `{"greeting":"Hello, Ada!"}` with the key from the cookie and
403 without it, and so did `$.ajax()`.

## Require a logged-in customer

An action that implements `Magento\Customer\Controller\AccountInterface` runs only for logged-in customers. The
plugin `Magento\Customer\Controller\Plugin\Account` on that interface redirects guests to the login page. The pages
under **My Account** work this way. `Controller/Account/Index.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Hello\Controller\Account;

use Magento\Customer\Controller\AccountInterface;
use Magento\Framework\App\Action\HttpGetActionInterface;
use Magento\Framework\View\Result\Page;
use Magento\Framework\View\Result\PageFactory;

class Index implements AccountInterface, HttpGetActionInterface
{
    public function __construct(
        private readonly PageFactory $pageFactory
    ) {
    }

    public function execute(): Page
    {
        $page = $this->pageFactory->create();
        $page->getConfig()->getTitle()->set(__('My greetings'));

        return $page;
    }
}
```

`view/frontend/layout/vendor_hello_account_index.xml` adds the **My Account** navigation with the handle
`customer_account` and marks the block `cacheable="false"`:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <update handle="customer_account"/>
    <body>
        <referenceContainer name="content">
            <block name="vendor.hello.account" template="Vendor_Hello::account.phtml" cacheable="false">
                <arguments>
                    <argument name="view_model" xsi:type="object">Vendor\Hello\ViewModel\CustomerGreeting</argument>
                </arguments>
            </block>
        </referenceContainer>
    </body>
</page>
```

`ViewModel/CustomerGreeting.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Hello\ViewModel;

use Magento\Customer\Model\Session as CustomerSession;
use Magento\Framework\View\Element\Block\ArgumentInterface;

class CustomerGreeting implements ArgumentInterface
{
    public function __construct(
        private readonly CustomerSession $customerSession
    ) {
    }

    public function getFirstname(): string
    {
        return (string)$this->customerSession->getCustomer()->getFirstname();
    }
}
```

`view/frontend/templates/account.phtml`:

```php
<?php
/** @var \Magento\Framework\View\Element\Template $block */
/** @var \Magento\Framework\Escaper $escaper */
/** @var \Vendor\Hello\ViewModel\CustomerGreeting $viewModel */
$viewModel = $block->getData('view_model');
?>
<p><?= $escaper->escapeHtml(__('Hello, %1!', $viewModel->getFirstname())) ?></p>
```

A guest is redirected to the login page, with the URL of the page in the `referer` parameter. Two logged-in
customers each saw their own first name:

```bash
curl -s -o /dev/null -D - https://example.com/hello/account | grep -i -E '^HTTP|^location'
```

```text
HTTP/2 302
location: https://example.com/customer/account/login/referer/aHR0cHM6Ly9leGFtcGxlLmNvbS9oZWxsby9hY2NvdW50L2luZGV4Lw~~/
```

- **Mark the blocks with customer data `cacheable="false"`.** Without it, the page is cacheable: Varnish stored it,
  and every customer of the same customer group got the stored copy. Mage-OS also clears the customer session before
  it renders the blocks of a cacheable page, so the template showed "Hello, !" to both customers. With
  `cacheable="false"`, the page isn't cached and shows each customer's name. The core layouts of **My Account** do the
  same. Don't rely on the VCL to skip such pages: Varnish caches what Mage-OS marks as public. For data on pages that
  every visitor sees, use a [customer section](/docs/{{version}}/private-content-on-luma) instead.
- **Don't name the action like a public customer action.** The plugin lets guests through to every `AccountInterface`
  action named `create`, `login`, `logoutsuccess`, `forgotpassword`, `forgotpasswordpost`, `resetpassword`,
  `resetpasswordpost`, `confirm`, `confirmation`, `createpassword`, `createpost` or `loginpost`, in every module.
  An action `Controller/Account/Confirm.php` ran for a guest without a redirect.
- **JSON endpoints get the redirect too.** The plugin redirects a guest also when the request has the
  `X-Requested-With` header. An endpoint that JavaScript calls should check
  `Magento\Customer\Model\Session::isLoggedIn()` itself and return an error status, such as 401.

[Check authorization](/docs/{{version}}/best-practices-for-secure-development#content-check-authorization) explains how
to check that a record belongs to the logged-in customer.

## Return a 404 page

- Throw `Magento\Framework\Exception\NotFoundException`, as `Show` does, or return
  `$this->forwardFactory->create()->forward('noroute')`. Both answered with the status 404 and the CMS page set in
  **Stores > Configuration > General > Web > Default Pages > CMS No Route Page** (`web/default/cms_no_route`).
- A request with a method the action doesn't accept gets the same 404 page.
- A custom router returns `null` from `match()` for a URL it doesn't handle, so the next router can try it.

## Give an action a custom URL

A URL rewrite maps a URL to an internal path. The `urlrewrite` router reads the `url_rewrite` table before the
standard router runs, so `/hello.html` can show the page of `/hello`.

In the Admin, go to **Marketing > SEO & Search > URL Rewrites**, click **Add URL Rewrite**, set **Create URL Rewrite**
to **Custom**, and enter the **Request Path** `hello.html`, the **Target Path** `hello` and the **Redirect Type**
**No**. A module creates the rewrite with a data patch. `Setup/Patch/Data/AddHelloUrlRewrite.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Hello\Setup\Patch\Data;

use Magento\Framework\Setup\Patch\DataPatchInterface;
use Magento\Store\Model\StoreManagerInterface;
use Magento\UrlRewrite\Model\ResourceModel\UrlRewrite as UrlRewriteResource;
use Magento\UrlRewrite\Model\UrlRewriteFactory;

class AddHelloUrlRewrite implements DataPatchInterface
{
    public function __construct(
        private readonly UrlRewriteFactory $urlRewriteFactory,
        private readonly UrlRewriteResource $urlRewriteResource,
        private readonly StoreManagerInterface $storeManager
    ) {
    }

    public function apply(): self
    {
        foreach ($this->storeManager->getStores() as $store) {
            $urlRewrite = $this->urlRewriteFactory->create();
            $urlRewrite->setEntityType('custom')
                ->setRequestPath('hello.html')
                ->setTargetPath('hello')
                ->setRedirectType(0)
                ->setStoreId((int)$store->getId())
                ->setDescription('Vendor_Hello start page');
            $this->urlRewriteResource->save($urlRewrite);
        }

        return $this;
    }

    public static function getDependencies(): array
    {
        return [];
    }

    public function getAliases(): array
    {
        return [];
    }
}
```

```bash
bin/magento setup:upgrade
vendor/bin/n98-magerun2 db:query "SELECT entity_type, request_path, target_path, redirect_type, store_id FROM url_rewrite WHERE request_path = 'hello.html'"
curl -s -o /dev/null -w '%{http_code}\n' https://example.com/hello.html
```

```text
entity_type	request_path	target_path	redirect_type	store_id
custom	hello.html	hello	0	1
200
```

- The redirect type `0` shows the target at the request path. `301` and `302` redirect to the target instead: with
  `301`, `/hello.html` answered `301` with `location: https://example.com/hello`.
- A rewrite belongs to one store view. The patch adds one for each store view.
- Clean the `full_page` cache after you change a rewrite. Varnish kept answering with the cached page until then.
- [Database access and ORM](/docs/{{version}}/database-access-and-orm#content-data-patches) explains data patches.

> **Warning**
> Don't save custom rewrites with `Magento\UrlRewrite\Model\UrlPersistInterface::replace()`. It first deletes the
> rewrites of the same entity type, entity ID and store view, and all custom rewrites have the entity ID `0`: saving
> `hi.html` this way deleted `hello.html`, including rewrites created in the Admin.

### URL keys of duplicated products

**Save & Duplicate** gives the copy the URL key of the product with the next number: a copy of `linen-shirt` gets
`linen-shirt-1`.

> **Warning**
> Mage-OS 4.0.0 to 4.2.0 only skip the URL keys of other products, not paths that a redirect, a category, a CMS page
> or a custom rewrite uses. Duplicating then fails with "The value specified in the URL Key field would generate a URL
> that already exists" ([magento2#12412](https://github.com/magento/magento2/issues/12412)).
> The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/604) is unreleased.

For example, rename the copy to `blue-linen-shirt` with **Create Permanent Redirect for old URL**, then duplicate
`linen-shirt` again. The redirect uses `linen-shirt-1.html`. Until your version includes the fix:

1. Change the URL key of the original product to an unused one, such as `linen-shirt-original`, and save it with
   **Create Permanent Redirect for old URL** selected, so its old URL keeps working.
2. Click **Save & Duplicate**. The copy gets `linen-shirt-original-1`. Give it the URL key you want.
3. Change the URL key of the original product back to `linen-shirt` and save.

If the product has its own URL key in a store view and the next number is taken there, the affected versions create the
copy, but saving it later fails with the same message. Change the URL key of the copy in that store view.

With the fix, the copy gets the next number that is free in all store views of its websites, so the numbers can have
gaps. Two cases still fail:

- The taken path differs only by an accent or a trailing space, such as `café-menu-1.html` for `cafe-menu`.
- **Generate "category/product" URL Rewrites** is on and only the path with the category is taken. It's off by default.

## Add a custom router

A router handles URLs that don't have the `<frontName>/<controller>/<action>` form.
`Controller/Router/GreetingRouter.php` turns `/greeting-de` into the action `hello/greeting/show` with `lang` = `de`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Hello\Controller\Router;

use Magento\Framework\App\Action\Forward;
use Magento\Framework\App\ActionFactory;
use Magento\Framework\App\ActionInterface;
use Magento\Framework\App\RequestInterface;
use Magento\Framework\App\RouterInterface;

class GreetingRouter implements RouterInterface
{
    public function __construct(
        private readonly ActionFactory $actionFactory
    ) {
    }

    public function match(RequestInterface $request): ?ActionInterface
    {
        if ($request->getModuleName()) {
            return null;
        }

        $path = trim((string)$request->getPathInfo(), '/');
        if (!preg_match('#^greeting-([a-z]{2})$#', $path, $matches)) {
            return null;
        }

        $request->setModuleName('hello')
            ->setControllerName('greeting')
            ->setActionName('show')
            ->setParam('lang', $matches[1]);

        return $this->actionFactory->create(Forward::class);
    }
}
```

`etc/frontend/di.xml` adds it to the router list:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Framework\App\RouterList">
        <arguments>
            <argument name="routerList" xsi:type="array">
                <item name="vendor_hello" xsi:type="array">
                    <item name="class" xsi:type="string">Vendor\Hello\Controller\Router\GreetingRouter</item>
                    <item name="disable" xsi:type="boolean">false</item>
                    <item name="sortOrder" xsi:type="string">40</item>
                </item>
            </argument>
        </arguments>
    </type>
</config>
```

```bash
bin/magento cache:clean config full_page
curl -s -w '\n' https://example.com/greeting-de
curl -s -o /dev/null -w '%{http_code}\n' https://example.com/greeting-xx
```

```text
Cleaned cache types:
config
full_page
{"lang":"de","greeting":"Hallo"}
404
```

- The router sets the module, controller and action on the request and returns a `Forward` action. The front
  controller then runs the routers again, and the standard router finds `Show`.
- Mage-OS asks the routers in the order of `sortOrder`, and the first match wins. `urlrewrite` has 20, `standard`
  30, `cms` 60 and the 404 router 100; the full list is in
  [How a request is handled](/docs/{{version}}/overview-of-the-architectural-components#content-how-a-request-is-handled).
  At 40, URL rewrites and module URLs win over this router, and it runs before the CMS pages.
- **Return `null` once the request has a module.** When `Show` throws `NotFoundException`, the front controller sets
  the action to `noroute` and runs the routers again with the same URL. Without the first `if`, the router matched
  `/greeting-xx` again, and the request ended after 100 rounds with HTTP 500 and
  "Front controller reached 100 router match iterations".
- A new or changed `di.xml` needs `bin/magento cache:clean config full_page`. Before it, `/greeting-de` returned 404.

## What the full page cache does with the response

| Response | Cached by Varnish |
|----------|-------------------|
| Page result of a GET request whose blocks are all cacheable | Yes. The second request was a `HIT`. |
| Page with one block that has `cacheable="false"` | No |
| JSON, raw, redirect and forward results | No, unless the action sets cache headers itself |
| Every POST request | No. Varnish passes every method except GET and HEAD to Mage-OS. |
| The 404 page | No |

The front controller sends `Cache-Control: no-store, no-cache, must-revalidate, max-age=0` with every response, and only
a page with a cacheable layout replaces it with a public header. The TTL comes from `system/full_page_cache/ttl`.
Varnish then keeps a copy for each URL and each value of the `X-Magento-Vary` cookie, a hash of the customer group,
store view, currency and similar context, so `/hello` and `/hello/index/index` are cached separately. To check a
response, look at the header that your VCL adds:

- The VCL from `bin/magento varnish:vcl:generate` sends `X-Magento-Cache-Debug`, for example `HIT`, `MISS` or
  `UNCACHEABLE`.
- The Varnish image of Warden, which the test store uses, sends `X-Cache: HIT` or `MISS`. In developer mode it also
  shows the header that Mage-OS sent as `X-Magento-Cache-Control`, because Varnish replaces `Cache-Control` for the
  browser.

```bash
curl -s -o /dev/null -D - https://example.com/hello | grep -i -E '^x-cache:|^x-magento-cache-control'
curl -s -o /dev/null -D - https://example.com/hello | grep -i -E '^x-cache:|^x-magento-cache-control'
curl -s -o /dev/null -D - https://example.com/hello/greeting/show/lang/de | grep -i -E '^x-cache:|^x-magento-cache-control'
```

```text
x-cache: MISS
x-magento-cache-control: max-age=604800, public, s-maxage=604800
x-cache: HIT
x-cache: MISS
x-magento-cache-control: max-age=0, must-revalidate, no-cache, no-store
```

A JSON response that is the same for every visitor can be cached too. `Controller/Greeting/Languages.php` sets a
public `Cache-Control` header and a cache tag:

```php
<?php

declare(strict_types=1);

namespace Vendor\Hello\Controller\Greeting;

use Magento\Framework\App\Action\HttpGetActionInterface;
use Magento\Framework\Controller\Result\Json;
use Magento\Framework\Controller\Result\JsonFactory;

class Languages implements HttpGetActionInterface
{
    public function __construct(
        private readonly JsonFactory $jsonFactory
    ) {
    }

    public function execute(): Json
    {
        return $this->jsonFactory->create()
            ->setHeader('Cache-Control', 'public, max-age=86400, s-maxage=86400', true)
            ->setHeader('X-Magento-Tags', 'vendor_hello', true)
            ->setData(['languages' => ['en', 'de', 'fr']]);
    }
}
```

The second request was a `HIT`, and `bin/magento cache:clean full_page` removed it. Without the `X-Magento-Tags` header,
Varnish also cached the response, but neither `cache:clean full_page` nor `cache:flush` removed it, because Mage-OS
purges Varnish by tag. Cache only data that is the same for every visitor and store view of the URL.
[Purge pages by tag](/docs/{{version}}/cache-management#content-purge-pages-by-tag)
shows how to purge a tag from code, and
[Check full page cache hits](/docs/{{version}}/performance-testing#content-check-full-page-cache-hits) how to find the
block that makes a page uncacheable.

## Related pages

- [routes.xml](/docs/{{version}}/routes_xml)
- [Architectural overview](/docs/{{version}}/overview-of-the-architectural-components)
- [Module development](/docs/{{version}}/module-development)
- [Layouts, blocks and templates](/docs/{{version}}/layouts-blocks-and-templates)
- [Best practices for secure development](/docs/{{version}}/best-practices-for-secure-development)
- [Cache management](/docs/{{version}}/cache-management)
- [Admin pages](/docs/{{version}}/working-with-adminhtml)

## Frequently asked questions

### Why does my new controller return 404 after bin/magento cache:clean config?

Mage-OS keeps the list of action classes in the `compiled_config` cache type. Run
`bin/magento cache:clean compiled_config full_page`. A new or changed `routes.xml` needs `config` instead. If it still
returns 404, check that the class path matches the URL: `/hello/greeting/show` runs `Controller/Greeting/Show.php`.

### Why does a POST to my controller redirect to the home page?

The request had no valid `form_key` parameter, so the core CSRF check redirected it to the referring page, or the home
page, with "Invalid Form Key. Please refresh the page." and didn't run the action. Send the form key with the request:
the hidden `formkey` block in a PHP form, or the value of the `form_key` cookie from JavaScript.

### Do AJAX requests skip the form key check?

Yes. On the storefront, the core doesn't check the form key of a POST request with the header
`X-Requested-With: XMLHttpRequest`. An action that changes data must call
`Magento\Framework\Data\Form\FormKey\Validator::validate()` itself, and JavaScript must send the key as `form_key`.

### Why does my customer page show no customer data?

The page is cacheable. Mage-OS clears the customer session before it renders the blocks of a cacheable page, and
Varnish serves the stored copy to every customer of the same customer group. Add `cacheable="false"` to the blocks
that show customer data on a private page. For data on pages that every visitor sees, use a
[customer section](/docs/{{version}}/private-content-on-luma) instead.

### Why does my custom router end in "Front controller reached 100 router match iterations"?

The router matched the same URL again after the action threw `NotFoundException` or forwarded to `noroute`, and set
the action back. Return `null` from `match()` when `$request->getModuleName()` is already set.
