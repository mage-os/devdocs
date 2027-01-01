---
description: Build Admin grids and forms with UI components in Mage-OS. A tested module with a listing, a form, controllers and ACL, and extensions of core grids and forms.
keywords: Mage-OS, Admin grid, Admin form, UI components, listing, ui_component, dataSource, DataProvider, SearchResult, mass action, ADMIN_RESOURCE, aclResource, form modifier, ModifierInterface, sales_order_grid, ui_bookmark
---

# Admin grids and forms

[TOC]

Admin grids (listings) and forms are UI components. You declare them in XML files in `view/adminhtml/ui_component/`,
connect them to your data with a data provider, and add Admin controllers that render, save and delete. This page
builds a module `Vendor_Notice` that manages short notices in a table `vendor_notice`: a grid with filters, keyword
search, paging and a mass action, and a form to create, edit and delete notices. Then the same module adds a column to
the core order grid and a field to the core product form.

The notice module ran on Mage-OS 4.0.0 in developer mode. The same extension points work in 4.1.0 and 4.2.0.
The [product gallery](#content-add-an-optional-gallery-control) changed in 4.2.0.
Mage-OS 4 shows the Admin in the M137 Admin theme
([Admin theme switcher](/docs/{{version}}/mage-os-module-theme-adminhtml-switcher)). It restyles grids and forms with
LESS, but doesn't change their XML, JavaScript or Knockout templates: the grid and the form below behaved the same with
the M137 theme and with `Magento/backend`. The Hyvä storefront theme doesn't change the Admin, so it is the same with
Luma and Hyvä. The separate [Hyvä Admin](/docs/{{version}}/hyva-admin) alpha translates grids and forms into its own
shell.

## The module

```text
app/code/Vendor/Notice/
├── Api/
│   ├── Data/NoticeInterface.php
│   └── NoticeRepositoryInterface.php
├── Block/Adminhtml/Notice/DeleteButton.php
├── Controller/Adminhtml/Notice/
│   ├── Delete.php
│   ├── Edit.php
│   ├── Index.php
│   ├── MassDelete.php
│   ├── NewAction.php
│   └── Save.php
├── Model/
│   ├── Notice.php
│   ├── NoticeRepository.php
│   └── ResourceModel/
│       ├── Notice.php
│       └── Notice/Collection.php
├── Setup/Patch/Data/FillOrderGridCouponCode.php
├── Ui/
│   ├── Component/Listing/Column/NoticeActions.php
│   └── DataProvider/
│       ├── NoticeFormDataProvider.php
│       └── Product/Form/Modifier/LastUpdated.php
├── etc/
│   ├── acl.xml
│   ├── adminhtml/
│   │   ├── di.xml
│   │   ├── menu.xml
│   │   └── routes.xml
│   ├── db_schema.xml
│   ├── db_schema_whitelist.json
│   ├── di.xml
│   └── module.xml
├── view/adminhtml/
│   ├── layout/
│   │   ├── vendor_notice_notice_edit.xml
│   │   └── vendor_notice_notice_index.xml
│   └── ui_component/
│       ├── sales_order_grid.xml
│       ├── vendor_notice_form.xml
│       └── vendor_notice_listing.xml
└── registration.php
```

`registration.php`:

```php
<?php

declare(strict_types=1);

use Magento\Framework\Component\ComponentRegistrar;

ComponentRegistrar::register(ComponentRegistrar::MODULE, 'Vendor_Notice', __DIR__);
```

`etc/module.xml`. `Magento_Sales` and `Magento_Catalog` are in the sequence because the module extends their grid
and form in the last two sections:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Vendor_Notice">
        <sequence>
            <module name="Magento_Backend"/>
            <module name="Magento_Ui"/>
            <module name="Magento_Sales"/>
            <module name="Magento_Catalog"/>
        </sequence>
    </module>
</config>
```

[Module development](/docs/{{version}}/module-development) explains these two files. For a second complete example,
read the bundled module `MageOS_Faq` in `vendor/mage-os/module-faq`, with `mageos_faq_listing.xml`,
`mageos_faq_form.xml` and `Ui/DataProvider/Faq/FormDataProvider.php`.

## The entity

### Table

`etc/db_schema.xml` declares the table. The full-text index on `title` and `content` is what the keyword search of the
grid uses:

```xml
<?xml version="1.0"?>
<schema xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Setup/Declaration/Schema/etc/schema.xsd">
    <table name="vendor_notice" resource="default" engine="innodb" comment="Admin notices">
        <column xsi:type="int" name="notice_id" unsigned="true" nullable="false" identity="true"
                comment="Notice ID"/>
        <column xsi:type="varchar" name="title" length="255" nullable="false" comment="Title"/>
        <column xsi:type="text" name="content" nullable="true" comment="Content"/>
        <column xsi:type="smallint" name="is_active" unsigned="true" nullable="false" default="1"
                comment="Is Active"/>
        <column xsi:type="timestamp" name="created_at" on_update="false" nullable="false"
                default="CURRENT_TIMESTAMP" comment="Created At"/>
        <column xsi:type="timestamp" name="updated_at" on_update="true" nullable="false"
                default="CURRENT_TIMESTAMP" comment="Updated At"/>
        <constraint xsi:type="primary" referenceId="PRIMARY">
            <column name="notice_id"/>
        </constraint>
        <index referenceId="VENDOR_NOTICE_TITLE_CONTENT" indexType="fulltext">
            <column name="title"/>
            <column name="content"/>
        </index>
    </table>
</schema>
```

See [db_schema.xml](/docs/{{version}}/db_schema_xml) for the elements and the whitelist.

### Model, resource model, collection and repository

The classes follow [Database access and ORM](/docs/{{version}}/database-access-and-orm) and
[Data interfaces and models](/docs/{{version}}/data-interfaces-and-models); read those pages for the details. The
repository is the [service contract](/docs/{{version}}/service-contracts) the controllers use.

`Api/Data/NoticeInterface.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Notice\Api\Data;

interface NoticeInterface
{
    public const NOTICE_ID = 'notice_id';
    public const TITLE = 'title';
    public const CONTENT = 'content';
    public const IS_ACTIVE = 'is_active';

    public function getNoticeId(): ?int;

    public function getTitle(): ?string;

    public function setTitle(string $title): self;

    public function getContent(): ?string;

    public function setContent(?string $content): self;

    public function isActive(): bool;

    public function setIsActive(bool $isActive): self;
}
```

`Model/Notice.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Notice\Model;

use Magento\Framework\Model\AbstractModel;
use Vendor\Notice\Api\Data\NoticeInterface;
use Vendor\Notice\Model\ResourceModel\Notice as NoticeResource;

class Notice extends AbstractModel implements NoticeInterface
{
    protected function _construct(): void
    {
        $this->_init(NoticeResource::class);
    }

    public function getNoticeId(): ?int
    {
        $id = $this->getData(self::NOTICE_ID);

        return $id === null ? null : (int)$id;
    }

    public function getTitle(): ?string
    {
        return $this->getData(self::TITLE);
    }

    public function setTitle(string $title): self
    {
        return $this->setData(self::TITLE, $title);
    }

    public function getContent(): ?string
    {
        return $this->getData(self::CONTENT);
    }

    public function setContent(?string $content): self
    {
        return $this->setData(self::CONTENT, $content);
    }

    public function isActive(): bool
    {
        return (bool)$this->getData(self::IS_ACTIVE);
    }

    public function setIsActive(bool $isActive): self
    {
        return $this->setData(self::IS_ACTIVE, (int)$isActive);
    }
}
```

`Model/ResourceModel/Notice.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Notice\Model\ResourceModel;

use Magento\Framework\Model\ResourceModel\Db\AbstractDb;

class Notice extends AbstractDb
{
    protected function _construct(): void
    {
        $this->_init('vendor_notice', 'notice_id');
    }
}
```

`Model/ResourceModel/Notice/Collection.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Notice\Model\ResourceModel\Notice;

use Magento\Framework\Model\ResourceModel\Db\Collection\AbstractCollection;
use Vendor\Notice\Model\Notice;
use Vendor\Notice\Model\ResourceModel\Notice as NoticeResource;

class Collection extends AbstractCollection
{
    protected function _construct(): void
    {
        $this->_init(Notice::class, NoticeResource::class);
    }
}
```

`Api/NoticeRepositoryInterface.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Notice\Api;

use Magento\Framework\Exception\CouldNotDeleteException;
use Magento\Framework\Exception\CouldNotSaveException;
use Magento\Framework\Exception\NoSuchEntityException;
use Vendor\Notice\Api\Data\NoticeInterface;

interface NoticeRepositoryInterface
{
    /**
     * @throws NoSuchEntityException
     */
    public function getById(int $noticeId): NoticeInterface;

    /**
     * @throws CouldNotSaveException
     */
    public function save(NoticeInterface $notice): NoticeInterface;

    /**
     * @throws CouldNotDeleteException
     */
    public function delete(NoticeInterface $notice): void;
}
```

`Model/NoticeRepository.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Notice\Model;

use Magento\Framework\Exception\CouldNotDeleteException;
use Magento\Framework\Exception\CouldNotSaveException;
use Magento\Framework\Exception\NoSuchEntityException;
use Vendor\Notice\Api\Data\NoticeInterface;
use Vendor\Notice\Api\NoticeRepositoryInterface;
use Vendor\Notice\Model\ResourceModel\Notice as NoticeResource;

class NoticeRepository implements NoticeRepositoryInterface
{
    public function __construct(
        private readonly NoticeFactory $noticeFactory,
        private readonly NoticeResource $noticeResource
    ) {
    }

    public function getById(int $noticeId): NoticeInterface
    {
        $notice = $this->noticeFactory->create();
        $this->noticeResource->load($notice, $noticeId);
        if ($notice->getNoticeId() === null) {
            throw new NoSuchEntityException(__('The notice with ID "%1" doesn\'t exist.', $noticeId));
        }

        return $notice;
    }

    public function save(NoticeInterface $notice): NoticeInterface
    {
        try {
            $this->noticeResource->save($notice);
        } catch (\Exception $e) {
            throw new CouldNotSaveException(__('Could not save the notice: %1', $e->getMessage()), $e);
        }

        return $notice;
    }

    public function delete(NoticeInterface $notice): void
    {
        try {
            $this->noticeResource->delete($notice);
        } catch (\Exception $e) {
            throw new CouldNotDeleteException(__('Could not delete the notice: %1', $e->getMessage()), $e);
        }
    }
}
```

The preferences for both interfaces go into `etc/di.xml`, which the [grid section](#content-data-source-and-collection)
shows in full.

## Route, ACL and menu

`etc/adminhtml/routes.xml` adds the Admin route `vendor_notice`, so `<admin path>/vendor_notice/notice/index` runs
`Controller/Adminhtml/Notice/Index.php`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:App/etc/routes.xsd">
    <router id="admin">
        <route id="vendor_notice" frontName="vendor_notice">
            <module name="Vendor_Notice" before="Magento_Backend"/>
        </route>
    </router>
</config>
```

`etc/acl.xml` declares three permissions below **Content > Elements**: view, save and delete. The view resource
`Vendor_Notice::notice` also guards the grid data, see
[Data source and collection](#content-data-source-and-collection):

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Acl/etc/acl.xsd">
    <acl>
        <resources>
            <resource id="Magento_Backend::admin">
                <resource id="Magento_Backend::content">
                    <resource id="Magento_Backend::content_elements">
                        <resource id="Vendor_Notice::notice" title="Notices" translate="title" sortOrder="50">
                            <resource id="Vendor_Notice::notice_save" title="Save Notices" translate="title"
                                      sortOrder="10"/>
                            <resource id="Vendor_Notice::notice_delete" title="Delete Notices" translate="title"
                                      sortOrder="20"/>
                        </resource>
                    </resource>
                </resource>
            </resource>
        </resources>
    </acl>
</config>
```

`etc/adminhtml/menu.xml` adds **Content > Elements > Notices**. The entry is hidden from roles without
`Vendor_Notice::notice`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Backend:etc/menu.xsd">
    <menu>
        <add id="Vendor_Notice::notice" title="Notices" translate="title" module="Vendor_Notice"
             sortOrder="50" parent="Magento_Backend::content_elements" action="vendor_notice/notice/index"
             resource="Vendor_Notice::notice"/>
    </menu>
</config>
```

See [routes.xml](/docs/{{version}}/routes_xml), [acl.xml](/docs/{{version}}/acl_xml) and
[menu.xml](/docs/{{version}}/menu_xml) for the attributes, and
[Admin pages](/docs/{{version}}/working-with-adminhtml) for Admin controllers, form keys and secret URL keys.

## Controllers

Each action is one class in `Controller/Adminhtml/Notice/`. It extends `Magento\Backend\App\Action`, accepts only the
HTTP method of its interface (other methods get a 404 page), and names its permission in `ADMIN_RESOURCE`:

| Class | URL | Method | `ADMIN_RESOURCE` | Does |
|-------|-----|--------|------------------|------|
| `Index` | `vendor_notice/notice/index` | GET | `Vendor_Notice::notice` | Shows the grid. |
| `NewAction` | `vendor_notice/notice/new` | GET | `Vendor_Notice::notice_save` | Forwards to `Edit` without an ID. |
| `Edit` | `vendor_notice/notice/edit/notice_id/<id>` | GET | `Vendor_Notice::notice` | Shows the form. |
| `Save` | `vendor_notice/notice/save` | POST | `Vendor_Notice::notice_save` | Saves the form. |
| `Delete` | `vendor_notice/notice/delete` | POST | `Vendor_Notice::notice_delete` | Deletes one notice. |
| `MassDelete` | `vendor_notice/notice/massDelete` | POST | `Vendor_Notice::notice_delete` | Deletes the notices selected in the grid. |

`new` is a reserved word in PHP, so the class for the action `new` is `NewAction`. `Save`, `Delete` and `MassDelete`
are in the form and grid sections below.

`Index.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Notice\Controller\Adminhtml\Notice;

use Magento\Backend\App\Action;
use Magento\Framework\App\Action\HttpGetActionInterface;
use Magento\Framework\Controller\ResultFactory;
use Magento\Framework\Controller\ResultInterface;

class Index extends Action implements HttpGetActionInterface
{
    public const ADMIN_RESOURCE = 'Vendor_Notice::notice';

    public function execute(): ResultInterface
    {
        /** @var \Magento\Backend\Model\View\Result\Page $page */
        $page = $this->resultFactory->create(ResultFactory::TYPE_PAGE);
        $page->setActiveMenu('Vendor_Notice::notice');
        $page->getConfig()->getTitle()->prepend(__('Notices'));

        return $page;
    }
}
```

`NewAction.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Notice\Controller\Adminhtml\Notice;

use Magento\Backend\App\Action;
use Magento\Framework\App\Action\HttpGetActionInterface;
use Magento\Framework\Controller\ResultFactory;
use Magento\Framework\Controller\ResultInterface;

class NewAction extends Action implements HttpGetActionInterface
{
    public const ADMIN_RESOURCE = 'Vendor_Notice::notice_save';

    public function execute(): ResultInterface
    {
        /** @var \Magento\Backend\Model\View\Result\Forward $forward */
        $forward = $this->resultFactory->create(ResultFactory::TYPE_FORWARD);

        return $forward->forward('edit');
    }
}
```

`Edit.php` checks that the notice exists and uses its title as the page title. The form loads the data itself, through
its data provider:

```php
<?php

declare(strict_types=1);

namespace Vendor\Notice\Controller\Adminhtml\Notice;

use Magento\Backend\App\Action;
use Magento\Backend\App\Action\Context;
use Magento\Framework\App\Action\HttpGetActionInterface;
use Magento\Framework\Controller\ResultFactory;
use Magento\Framework\Controller\ResultInterface;
use Magento\Framework\Exception\NoSuchEntityException;
use Vendor\Notice\Api\NoticeRepositoryInterface;

class Edit extends Action implements HttpGetActionInterface
{
    public const ADMIN_RESOURCE = 'Vendor_Notice::notice';

    public function __construct(
        Context $context,
        private readonly NoticeRepositoryInterface $noticeRepository
    ) {
        parent::__construct($context);
    }

    public function execute(): ResultInterface
    {
        $noticeId = (int)$this->getRequest()->getParam('notice_id');
        $title = __('New Notice');
        if ($noticeId) {
            try {
                $title = $this->noticeRepository->getById($noticeId)->getTitle();
            } catch (NoSuchEntityException $e) {
                $this->messageManager->addErrorMessage(__('This notice no longer exists.'));

                return $this->resultRedirectFactory->create()->setPath('*/*/');
            }
        }

        /** @var \Magento\Backend\Model\View\Result\Page $page */
        $page = $this->resultFactory->create(ResultFactory::TYPE_PAGE);
        $page->setActiveMenu('Vendor_Notice::notice');
        $page->getConfig()->getTitle()->prepend($title);

        return $page;
    }
}
```

## The grid

### Grid page layout

The layout file of the `Index` action, `view/adminhtml/layout/vendor_notice_notice_index.xml` (route ID, controller,
action), puts the listing into the page:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="content">
            <uiComponent name="vendor_notice_listing"/>
        </referenceContainer>
    </body>
</page>
```

### Listing XML

`view/adminhtml/ui_component/vendor_notice_listing.xml`. The file name is the name of the component:

```xml
<?xml version="1.0"?>
<listing xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Ui:etc/ui_configuration.xsd">
    <argument name="data" xsi:type="array">
        <item name="js_config" xsi:type="array">
            <item name="provider" xsi:type="string">vendor_notice_listing.vendor_notice_listing_data_source</item>
        </item>
    </argument>
    <settings>
        <buttons>
            <button name="add">
                <url path="*/*/new"/>
                <class>primary</class>
                <label translate="true">Add New Notice</label>
            </button>
        </buttons>
        <spinner>vendor_notice_columns</spinner>
        <deps>
            <dep>vendor_notice_listing.vendor_notice_listing_data_source</dep>
        </deps>
    </settings>
    <dataSource name="vendor_notice_listing_data_source" component="Magento_Ui/js/grid/provider">
        <settings>
            <storageConfig>
                <param name="indexField" xsi:type="string">notice_id</param>
            </storageConfig>
            <updateUrl path="mui/index/render"/>
        </settings>
        <aclResource>Vendor_Notice::notice</aclResource>
        <dataProvider class="Magento\Framework\View\Element\UiComponent\DataProvider\DataProvider"
                      name="vendor_notice_listing_data_source">
            <settings>
                <requestFieldName>id</requestFieldName>
                <primaryFieldName>notice_id</primaryFieldName>
            </settings>
        </dataProvider>
    </dataSource>
    <listingToolbar name="listing_top">
        <settings>
            <sticky>true</sticky>
        </settings>
        <bookmark name="bookmarks"/>
        <columnsControls name="columns_controls"/>
        <filterSearch name="fulltext"/>
        <filters name="listing_filters"/>
        <massaction name="listing_massaction">
            <action name="delete">
                <settings>
                    <confirm>
                        <message translate="true">Delete the selected notices?</message>
                        <title translate="true">Delete notices</title>
                    </confirm>
                    <url path="vendor_notice/notice/massDelete"/>
                    <type>delete</type>
                    <label translate="true">Delete</label>
                </settings>
            </action>
        </massaction>
        <paging name="listing_paging"/>
    </listingToolbar>
    <columns name="vendor_notice_columns">
        <selectionsColumn name="ids">
            <settings>
                <indexField>notice_id</indexField>
            </settings>
        </selectionsColumn>
        <column name="notice_id">
            <settings>
                <filter>textRange</filter>
                <label translate="true">ID</label>
                <sorting>desc</sorting>
            </settings>
        </column>
        <column name="title">
            <settings>
                <filter>text</filter>
                <label translate="true">Title</label>
            </settings>
        </column>
        <column name="is_active" component="Magento_Ui/js/grid/columns/select">
            <settings>
                <options class="Magento\Config\Model\Config\Source\Yesno"/>
                <filter>select</filter>
                <dataType>select</dataType>
                <label translate="true">Active</label>
            </settings>
        </column>
        <column name="created_at" class="Magento\Ui\Component\Listing\Columns\Date"
                component="Magento_Ui/js/grid/columns/date">
            <settings>
                <filter>dateRange</filter>
                <dataType>date</dataType>
                <label translate="true">Created</label>
            </settings>
        </column>
        <column name="updated_at" class="Magento\Ui\Component\Listing\Columns\Date"
                component="Magento_Ui/js/grid/columns/date">
            <settings>
                <filter>dateRange</filter>
                <dataType>date</dataType>
                <label translate="true">Modified</label>
                <visible>false</visible>
            </settings>
        </column>
        <actionsColumn name="actions" class="Vendor\Notice\Ui\Component\Listing\Column\NoticeActions">
            <settings>
                <indexField>notice_id</indexField>
            </settings>
        </actionsColumn>
    </columns>
</listing>
```

| Element | Does |
|---------|------|
| `js_config/provider` | Names the data source as `<listing name>.<data source name>`. |
| `settings/buttons` | Buttons above the grid. `add` opens `*/*/new`. |
| `settings/spinner`, `settings/deps` | The columns component shows the loader; the listing waits for its data source. |
| `dataSource` | Loads the rows through `mui/index/render`. `indexField` is the primary key. |
| `aclResource` | The permission `mui/index/render` checks before it returns rows. |
| `dataProvider` | The PHP class that reads the rows, see the next section. `primaryFieldName` is the primary key. |
| `bookmark` | Saves each Admin user's view: visible columns, their order and sorting, filters, keyword and page size. |
| `columnsControls` | The **Columns** drop-down. |
| `filterSearch name="fulltext"` | The **Search by keyword** box. |
| `filters` | The **Filters** panel. Each column with a `<filter>` gets a filter field. |
| `massaction` | The **Actions** drop-down for selected rows. |
| `paging` | Page size and page navigation, 20 rows per page by default. |
| `selectionsColumn` | The check boxes for mass actions. |
| `column` | A column. `filter` is `text`, `textRange`, `select` or `dateRange`. `visible` `false` hides it until a user turns it on under **Columns**. |
| `actionsColumn` | The **Action** column with links per row, built by a PHP class. |

`text` filters match a part of the value (`LIKE '%value%'`), `textRange` and `dateRange` show from and to fields,
`select` shows the column's `options`.

### Data source and collection

`Magento\Framework\View\Element\UiComponent\DataProvider\DataProvider` is the data provider that core grids such as
the order grid use. It finds its collection by the data source name in
`Magento\Framework\View\Element\UiComponent\DataProvider\CollectionFactory`, and applies the filters, the keyword
search, the sorting and the paging the grid sends. `etc/di.xml` registers a virtual type of
`Magento\Framework\View\Element\UiComponent\DataProvider\SearchResult` for `vendor_notice_listing_data_source`, together
with the preferences of the entity:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <preference for="Vendor\Notice\Api\Data\NoticeInterface" type="Vendor\Notice\Model\Notice"/>
    <preference for="Vendor\Notice\Api\NoticeRepositoryInterface" type="Vendor\Notice\Model\NoticeRepository"/>

    <virtualType name="Vendor\Notice\Model\ResourceModel\Notice\Grid\Collection"
                 type="Magento\Framework\View\Element\UiComponent\DataProvider\SearchResult">
        <arguments>
            <argument name="mainTable" xsi:type="string">vendor_notice</argument>
            <argument name="resourceModel" xsi:type="string">Vendor\Notice\Model\ResourceModel\Notice</argument>
        </arguments>
    </virtualType>
    <type name="Magento\Framework\View\Element\UiComponent\DataProvider\CollectionFactory">
        <arguments>
            <argument name="collections" xsi:type="array">
                <item name="vendor_notice_listing_data_source" xsi:type="string">Vendor\Notice\Model\ResourceModel\Notice\Grid\Collection</item>
            </argument>
        </arguments>
    </type>
</config>
```

You don't need a PHP class for the grid collection. `SearchResult` reads `mainTable` through the resource model.

> **Warning**
> Always set `aclResource` on the data source. Every Admin user may call `mui/index/render`, and it checks only that
> resource, not the `ADMIN_RESOURCE` of your controllers. Without it, a test user whose role had only the Dashboard
> permission got all rows of `vendor_notice` as JSON from
> `<admin path>/mui/index/render/?namespace=vendor_notice_listing&isAjax=true`. With it, the same request returned
> HTTP 403 and `{"error":"Forbidden","errorcode":403}`.

### Actions column

`Ui/Component/Listing/Column/NoticeActions.php` adds an **Edit** and a **Delete** link to each row.
`prepareDataSource()` receives the rows and writes the links into the column's field. `post` makes the grid send the
delete link as a POST request with the form key, and `confirm` asks first:

```php
<?php

declare(strict_types=1);

namespace Vendor\Notice\Ui\Component\Listing\Column;

use Magento\Framework\UrlInterface;
use Magento\Framework\View\Element\UiComponent\ContextInterface;
use Magento\Framework\View\Element\UiComponentFactory;
use Magento\Ui\Component\Listing\Columns\Column;

class NoticeActions extends Column
{
    public function __construct(
        ContextInterface $context,
        UiComponentFactory $uiComponentFactory,
        private readonly UrlInterface $urlBuilder,
        array $components = [],
        array $data = []
    ) {
        parent::__construct($context, $uiComponentFactory, $components, $data);
    }

    public function prepareDataSource(array $dataSource): array
    {
        $name = $this->getData('name');
        foreach ($dataSource['data']['items'] ?? [] as $key => $item) {
            $params = ['notice_id' => $item['notice_id']];
            $dataSource['data']['items'][$key][$name] = [
                'edit' => [
                    'href' => $this->urlBuilder->getUrl('vendor_notice/notice/edit', $params),
                    'label' => __('Edit'),
                ],
                'delete' => [
                    'href' => $this->urlBuilder->getUrl('vendor_notice/notice/delete', $params),
                    'label' => __('Delete'),
                    'confirm' => [
                        'title' => __('Delete notice'),
                        'message' => __('Delete this notice?'),
                    ],
                    'post' => true,
                ],
            ];
        }

        return $dataSource;
    }
}
```

### Mass action

The `delete` action in `massaction` posts the selection to `MassDelete`. `Magento\Ui\Component\MassAction\Filter`
turns the request into a collection of the selected notices:

```php
<?php

declare(strict_types=1);

namespace Vendor\Notice\Controller\Adminhtml\Notice;

use Magento\Backend\App\Action;
use Magento\Backend\App\Action\Context;
use Magento\Framework\App\Action\HttpPostActionInterface;
use Magento\Framework\Controller\Result\Redirect;
use Magento\Framework\Exception\LocalizedException;
use Magento\Ui\Component\MassAction\Filter;
use Vendor\Notice\Api\NoticeRepositoryInterface;
use Vendor\Notice\Model\ResourceModel\Notice\CollectionFactory;

class MassDelete extends Action implements HttpPostActionInterface
{
    public const ADMIN_RESOURCE = 'Vendor_Notice::notice_delete';

    public function __construct(
        Context $context,
        private readonly Filter $filter,
        private readonly CollectionFactory $collectionFactory,
        private readonly NoticeRepositoryInterface $noticeRepository
    ) {
        parent::__construct($context);
    }

    public function execute(): Redirect
    {
        try {
            $collection = $this->filter->getCollection($this->collectionFactory->create());
            $count = 0;
            foreach ($collection as $notice) {
                $this->noticeRepository->delete($notice);
                $count++;
            }
            $this->messageManager->addSuccessMessage(__('A total of %1 record(s) have been deleted.', $count));
        } catch (LocalizedException $e) {
            $this->messageManager->addErrorMessage($e->getMessage());
        }

        return $this->resultRedirectFactory->create()->setPath('*/*/');
    }
}
```

The request depends on how the user selected the rows:

| Selection | POST parameters besides `namespace` and `form_key` |
|-----------|-----------------------------------------------------|
| Single rows | `selected[0]=2`, `selected[1]=…`, and the current `filters[…]` and `search` |
| **Select All** | `excluded=false` and the current `filters[…]` and `search`, which the filter applies again |

With the filter **Active: No** set, **Select All** and **Delete** deleted only the inactive notice. The controller
deletes each notice through the repository, so model events and plugins on the repository run.

### Hide actions by permission

With `ADMIN_RESOURCE` the server refuses an action, but the grid and the form still offer it. To show users only what
they may do, check the same permission where the action is built:

| Action | Check |
|--------|-------|
| Button in the listing or form XML | `<aclResource>Vendor_Notice::notice_save</aclResource>` in the `<button>` |
| Button from a PHP class | `'aclResource' => 'Vendor_Notice::notice_delete'` in the array that `getButtonData()` returns |
| Link in the **Action** column | Inject `Magento\Framework\AuthorizationInterface` into the column class and add the link only if `isAllowed()` returns `true`. Call it once before the loop, not for every row. |
| Mass action | Set the `class` of `massaction` to a class that extends `Magento\Ui\Component\MassAction`. In `prepare()`, unset the entries of `$this->components` the user may not run, then call `parent::prepare()`. |

Keep `ADMIN_RESOURCE` on the controllers: a hidden action can still be requested directly.

> **Note**
> In Mage-OS 4.0.0 to 4.2.0, **Content > Pages** offers every action to every user who can open the grid. Without
> **Save Page** or **Delete Page** in their role, they get HTTP 403. The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/823), which hides these actions, is unreleased. Its
> class `Magento\Cms\Ui\Component\Page\MassAction` is an example for mass actions. If you have a plugin on
> `Magento\Cms\Ui\Component\Listing\Column\PageActions`, check that a row has the `edit` or `delete` entry before you
> change it. With the fix, these entries are missing when the role lacks the permission.

### What the grid does

After [installing the module](#content-install-and-test), **Content > Elements > Notices** shows the grid with the
columns ID, Title, Active (Yes or No), Created and Action, newest first. Modified is available under **Columns**. The
grid loads its rows with AJAX. Searching for `January` sent:

```text
GET <admin path>/mui/index/render/?namespace=vendor_notice_listing&search=January&filters[placeholder]=true
    &sorting[field]=notice_id&sorting[direction]=desc&paging[pageSize]=20&paging[current]=1&isAjax=true
```

and returned the two notices with "January" in the title or content. The keyword search runs
`MATCH(title, content) AGAINST(...)` in natural language mode on the full-text index, so a notice matches if it
contains any of the words. With 25 notices the pager showed 20 rows and "of 2". After a page reload, the filters,
sorting and page size were still set: the bookmark stores them per Admin user in the `ui_bookmark` table.

## The form

### Form page layout

`view/adminhtml/layout/vendor_notice_notice_edit.xml` renders the form for `Edit`, and through the forward also for
`new`:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="content">
            <uiComponent name="vendor_notice_form"/>
        </referenceContainer>
    </body>
</page>
```

### Form XML

`view/adminhtml/ui_component/vendor_notice_form.xml`:

```xml
<?xml version="1.0"?>
<form xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Ui:etc/ui_configuration.xsd">
    <argument name="data" xsi:type="array">
        <item name="js_config" xsi:type="array">
            <item name="provider" xsi:type="string">vendor_notice_form.vendor_notice_form_data_source</item>
        </item>
        <item name="label" xsi:type="string" translate="true">Notice</item>
        <item name="template" xsi:type="string">templates/form/collapsible</item>
    </argument>
    <settings>
        <buttons>
            <button name="back">
                <url path="*/*/"/>
                <class>back</class>
                <label translate="true">Back</label>
            </button>
            <button name="delete" class="Vendor\Notice\Block\Adminhtml\Notice\DeleteButton"/>
            <button name="save" class="Vendor\Notice\Ui\Component\Control\SaveSplitButton"/>
        </buttons>
        <namespace>vendor_notice_form</namespace>
        <dataScope>data</dataScope>
        <deps>
            <dep>vendor_notice_form.vendor_notice_form_data_source</dep>
        </deps>
    </settings>
    <dataSource name="vendor_notice_form_data_source" component="Magento_Ui/js/form/provider">
        <settings>
            <submitUrl path="vendor_notice/notice/save"/>
        </settings>
        <aclResource>Vendor_Notice::notice</aclResource>
        <dataProvider class="Vendor\Notice\Ui\DataProvider\NoticeFormDataProvider"
                      name="vendor_notice_form_data_source">
            <settings>
                <requestFieldName>notice_id</requestFieldName>
                <primaryFieldName>notice_id</primaryFieldName>
            </settings>
        </dataProvider>
    </dataSource>
    <fieldset name="general">
        <settings>
            <label/>
        </settings>
        <field name="notice_id" formElement="hidden">
            <settings>
                <dataType>text</dataType>
            </settings>
        </field>
        <field name="is_active" sortOrder="10" formElement="checkbox">
            <argument name="data" xsi:type="array">
                <item name="config" xsi:type="array">
                    <item name="default" xsi:type="number">1</item>
                </item>
            </argument>
            <settings>
                <dataType>boolean</dataType>
                <label translate="true">Active</label>
            </settings>
            <formElements>
                <checkbox>
                    <settings>
                        <valueMap>
                            <map name="false" xsi:type="number">0</map>
                            <map name="true" xsi:type="number">1</map>
                        </valueMap>
                        <prefer>toggle</prefer>
                    </settings>
                </checkbox>
            </formElements>
        </field>
        <field name="title" sortOrder="20" formElement="input">
            <settings>
                <dataType>text</dataType>
                <label translate="true">Title</label>
                <validation>
                    <rule name="required-entry" xsi:type="boolean">true</rule>
                    <rule name="max_text_length" xsi:type="number">255</rule>
                </validation>
            </settings>
        </field>
        <field name="content" sortOrder="30" formElement="textarea">
            <settings>
                <dataType>text</dataType>
                <label translate="true">Content</label>
            </settings>
        </field>
    </fieldset>
</form>
```

- `dataScope` `data` puts the field values under `data` in the form's provider. Fields in a fieldset without its own
  `dataScope` are posted as top-level parameters, see [What the form posts](#content-what-the-form-posts).
- `submitUrl` is the `Save` action. `requestFieldName` is the request parameter with the ID (`notice_id`), and
  `primaryFieldName` the column the form filters by.
- `formElement` sets the input: `hidden`, `input`, `textarea`, `checkbox` with `prefer` `toggle` for a switch, and
  others such as `select`, `multiselect` and `date`.
- `validation` lists client-side rules from `Magento_Ui/js/lib/validation/rules.js`. `required-entry` rejects an empty
  value or one made only of spaces; `max_text_length` also sets `maxlength="255"` on the input, so the browser stops at
  255 characters.

### Buttons

`Back` needs only XML: a button with a `url` goes there. Saving and deleting need PHP classes that implement
`Magento\Framework\View\Element\UiComponent\Control\ButtonProviderInterface`.

For saving, `etc/adminhtml/di.xml` configures the core class `Magento\Backend\Ui\Component\Control\SaveSplitButton`.
Its `targetName` is `<form name>.<form name>`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <virtualType name="Vendor\Notice\Ui\Component\Control\SaveSplitButton"
                 type="Magento\Backend\Ui\Component\Control\SaveSplitButton">
        <arguments>
            <argument name="targetName" xsi:type="string">vendor_notice_form.vendor_notice_form</argument>
        </arguments>
    </virtualType>
</config>
```

It renders **Save & Continue** with the options **Save & Close** and **Save & New**.

`Block/Adminhtml/Notice/DeleteButton.php` returns no button on a new notice, and otherwise one that asks for
confirmation and posts `notice_id` with the form key to `Delete`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Notice\Block\Adminhtml\Notice;

use Magento\Framework\App\RequestInterface;
use Magento\Framework\UrlInterface;
use Magento\Framework\View\Element\UiComponent\Control\ButtonProviderInterface;

class DeleteButton implements ButtonProviderInterface
{
    public function __construct(
        private readonly RequestInterface $request,
        private readonly UrlInterface $urlBuilder
    ) {
    }

    public function getButtonData(): array
    {
        $noticeId = (int)$this->request->getParam('notice_id');
        if (!$noticeId) {
            return [];
        }

        return [
            'label' => __('Delete'),
            'class' => 'delete',
            'on_click' => sprintf(
                "deleteConfirm('%s', '%s', {data: {notice_id: %d}})",
                __('Delete this notice?'),
                $this->urlBuilder->getUrl('*/*/delete'),
                $noticeId
            ),
            'sort_order' => 20,
        ];
    }
}
```

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, the core class `Magento\Backend\Ui\Component\Control\DeleteButton` also renders a
> **Delete** button on the new form, with the click handler `{data:{notice_id:}}`, which fails with the JavaScript error
> "Unexpected token '}'" ([mageos-magento2#501](https://github.com/mage-os/mageos-magento2/issues/501)). Use your own
> button class, as above. The core form **Stores > Inventory > Stocks > Add New Stock** shows the same button.

### Form data provider

`Ui/DataProvider/NoticeFormDataProvider.php` returns the form data keyed by the ID. `Magento\Ui\Component\Form` adds a
filter on `notice_id` with the ID from the request before it calls `getData()`, and then takes the entry for that ID.
A new notice has no ID, so its entry is `''`. The data persistor brings back the values of a save that failed:

```php
<?php

declare(strict_types=1);

namespace Vendor\Notice\Ui\DataProvider;

use Magento\Framework\App\Request\DataPersistorInterface;
use Magento\Ui\DataProvider\AbstractDataProvider;
use Vendor\Notice\Model\ResourceModel\Notice\CollectionFactory;

class NoticeFormDataProvider extends AbstractDataProvider
{
    private ?array $loadedData = null;

    public function __construct(
        string $name,
        string $primaryFieldName,
        string $requestFieldName,
        CollectionFactory $collectionFactory,
        private readonly DataPersistorInterface $dataPersistor,
        array $meta = [],
        array $data = []
    ) {
        parent::__construct($name, $primaryFieldName, $requestFieldName, $meta, $data);
        $this->collection = $collectionFactory->create();
    }

    public function getData(): array
    {
        if ($this->loadedData !== null) {
            return $this->loadedData;
        }

        $this->loadedData = [];
        foreach ($this->collection->getItems() as $notice) {
            $this->loadedData[$notice->getId()] = $notice->getData();
        }

        // Values of a failed save, so the user doesn't have to type them again
        $persisted = $this->dataPersistor->get('vendor_notice');
        if (!empty($persisted)) {
            $this->loadedData[$persisted['notice_id'] ?? ''] = $persisted;
            $this->dataPersistor->clear('vendor_notice');
        }

        return $this->loadedData;
    }
}
```

The data provider of the core CMS block form extends `Magento\Ui\DataProvider\ModifierPoolDataProvider` instead, which
also runs the modifiers of a pool configured in `di.xml`. Use it when other modules should be able to change your form
the way [the product form section](#content-add-a-field-to-the-product-form) changes the product form.

### What the form posts

The JavaScript form sends a `multipart/form-data` POST to `submitUrl`. Saving an existing notice with **Save &
Continue** sent:

```text
POST <admin path>/vendor_notice/notice/save/back/edit

notice_id=1
title=Holiday shipping times
content=Orders placed after 20 December ship in January.
is_active=1
created_at=2026-12-09 12:24:44
updated_at=2026-12-09 12:24:44
form_key=CZeyTOvT2N4wJoTd
```

- The parameters are the whole `data` scope of the provider: every field, plus every value the data provider returned,
  such as `created_at` and `updated_at`, which have no field. Copy only the fields you expect onto the model.
- **Save & Continue** adds `back/edit` to the URL, so the controller gets `back=edit`. **Save & Close** posts to `save`
  without it. **Save & New** adds the parameter `redirect_to_new=1`.
- For a new notice, `notice_id` is empty.
- The checkbox posts `0` or `1`, the values of its `valueMap`.

### Save controller

`Controller/Adminhtml/Notice/Save.php` checks the title again on the server, because a request doesn't have to come
from the form. On an error it stores the posted values in the data persistor and returns to the form, which shows them
again. Then it redirects as the button asked:

```php
<?php

declare(strict_types=1);

namespace Vendor\Notice\Controller\Adminhtml\Notice;

use Magento\Backend\App\Action;
use Magento\Backend\App\Action\Context;
use Magento\Framework\App\Action\HttpPostActionInterface;
use Magento\Framework\App\Request\DataPersistorInterface;
use Magento\Framework\Controller\Result\Redirect;
use Magento\Framework\Exception\LocalizedException;
use Vendor\Notice\Api\Data\NoticeInterfaceFactory;
use Vendor\Notice\Api\NoticeRepositoryInterface;

class Save extends Action implements HttpPostActionInterface
{
    public const ADMIN_RESOURCE = 'Vendor_Notice::notice_save';

    public function __construct(
        Context $context,
        private readonly NoticeRepositoryInterface $noticeRepository,
        private readonly NoticeInterfaceFactory $noticeFactory,
        private readonly DataPersistorInterface $dataPersistor
    ) {
        parent::__construct($context);
    }

    public function execute(): Redirect
    {
        $redirect = $this->resultRedirectFactory->create();
        $data = $this->getRequest()->getPostValue();
        $noticeId = (int)($data['notice_id'] ?? 0);

        try {
            $title = trim((string)($data['title'] ?? ''));
            if ($title === '') {
                throw new LocalizedException(__('The title is required.'));
            }
            $notice = $noticeId ? $this->noticeRepository->getById($noticeId) : $this->noticeFactory->create();
            $notice->setTitle($title);
            $notice->setContent($data['content'] ?? null);
            $notice->setIsActive((bool)($data['is_active'] ?? false));
            $this->noticeRepository->save($notice);

            $this->messageManager->addSuccessMessage(__('The notice has been saved.'));
            $this->dataPersistor->clear('vendor_notice');
        } catch (LocalizedException $e) {
            $this->messageManager->addErrorMessage($e->getMessage());
            $this->dataPersistor->set('vendor_notice', $data);

            return $redirect->setPath('*/*/edit', $noticeId ? ['notice_id' => $noticeId] : []);
        }

        if ($this->getRequest()->getParam('redirect_to_new')) {
            return $redirect->setPath('*/*/new');
        }
        if ($this->getRequest()->getParam('back') === 'edit') {
            return $redirect->setPath('*/*/edit', ['notice_id' => $notice->getNoticeId()]);
        }

        return $redirect->setPath('*/*/');
    }
}
```

`NoticeInterfaceFactory` is generated from the data interface and creates the class of its preference,
`Vendor\Notice\Model\Notice`.

### Delete controller

```php
<?php

declare(strict_types=1);

namespace Vendor\Notice\Controller\Adminhtml\Notice;

use Magento\Backend\App\Action;
use Magento\Backend\App\Action\Context;
use Magento\Framework\App\Action\HttpPostActionInterface;
use Magento\Framework\Controller\Result\Redirect;
use Magento\Framework\Exception\LocalizedException;
use Vendor\Notice\Api\NoticeRepositoryInterface;

class Delete extends Action implements HttpPostActionInterface
{
    public const ADMIN_RESOURCE = 'Vendor_Notice::notice_delete';

    public function __construct(
        Context $context,
        private readonly NoticeRepositoryInterface $noticeRepository
    ) {
        parent::__construct($context);
    }

    public function execute(): Redirect
    {
        $noticeId = (int)$this->getRequest()->getParam('notice_id');
        try {
            $this->noticeRepository->delete($this->noticeRepository->getById($noticeId));
            $this->messageManager->addSuccessMessage(__('The notice has been deleted.'));
        } catch (LocalizedException $e) {
            $this->messageManager->addErrorMessage($e->getMessage());
        }

        return $this->resultRedirectFactory->create()->setPath('*/*/');
    }
}
```

The **Delete** button of the form posted `notice_id=1&form_key=…` to `vendor_notice/notice/delete`. The **Delete**
link of the grid posted to `vendor_notice/notice/delete/notice_id/3` with the form key in the body. A GET request to
`Delete`, `Save` or `MassDelete` returns a 404 page.

## Install and test

```bash
bin/magento module:enable Vendor_Notice
bin/magento setup:upgrade
bin/magento setup:db-declaration:generate-whitelist --module-name=Vendor_Notice
```

`setup:upgrade` created `vendor_notice` with the index `VENDOR_NOTICE_TITLE_CONTENT` of type `FULLTEXT`. Tested in the
Admin as the user `admin`:

1. **Content > Elements > Notices > Add New Notice** opened the form with **Back** and **Save & Continue**, without
   **Delete**. Saving it empty showed "This is a required field." under Title.
2. **Save & Continue** saved the notice, showed "The notice has been saved." and reopened it at
   `vendor_notice/notice/edit/notice_id/1/`, now with **Delete**.
3. **Save & New** and **Save & Close** saved and opened an empty form or the grid. A title of spaces, posted without
   the form, returned to the form with "The title is required." and the content still filled in.
4. The grid's keyword search, the filter **Active: No**, sorting, paging, and **Delete** by row, by selection and with
   **Select All** worked as described above. `edit/notice_id/999` redirected to the grid with "This notice no longer
   exists."

## Add a column to the order grid

**Sales > Orders** doesn't read `sales_order`. Its listing, `sales_order_grid.xml`, reads the flat table
`sales_order_grid`, which Mage-OS fills from `sales_order` and its addresses and payment each time an order is saved
(or by cron, if **Stores > Configuration > Advanced > Developer > Grid Settings > Asynchronous indexing** is on). A new
column therefore needs four parts. This example adds the coupon code.

1. The column in `sales_order_grid`. Add the table to `etc/db_schema.xml`:

   ```xml
   <table name="sales_order_grid">
       <column xsi:type="varchar" name="coupon_code" length="255" nullable="true" comment="Coupon Code"/>
   </table>
   ```

2. The value to copy on every order save. The arguments of the core virtual type
   `Magento\Sales\Model\ResourceModel\Order\Grid` are merged, so add one item to `columns` in `etc/di.xml`. The key is
   the grid column, the value the source column:

   ```xml
   <virtualType name="Magento\Sales\Model\ResourceModel\Order\Grid">
       <arguments>
           <argument name="columns" xsi:type="array">
               <item name="coupon_code" xsi:type="string">sales_order.coupon_code</item>
           </argument>
       </arguments>
   </virtualType>
   ```

3. The values of existing orders. The grid table is only updated when an order is saved, so a data patch copies them
   once, `Setup/Patch/Data/FillOrderGridCouponCode.php`:

   ```php
   <?php

   declare(strict_types=1);

   namespace Vendor\Notice\Setup\Patch\Data;

   use Magento\Framework\Setup\ModuleDataSetupInterface;
   use Magento\Framework\Setup\Patch\DataPatchInterface;

   class FillOrderGridCouponCode implements DataPatchInterface
   {
       public function __construct(
           private readonly ModuleDataSetupInterface $moduleDataSetup
       ) {
       }

       public function apply(): self
       {
           $connection = $this->moduleDataSetup->getConnection();
           $select = $connection->select()
               ->join(
                   ['sales_order' => $this->moduleDataSetup->getTable('sales_order')],
                   'sales_order.entity_id = grid.entity_id',
                   ['coupon_code' => 'sales_order.coupon_code']
               );
           $connection->query(
               $connection->updateFromSelect($select, ['grid' => $this->moduleDataSetup->getTable('sales_order_grid')])
           );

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

4. The column in the listing. `view/adminhtml/ui_component/sales_order_grid.xml` is merged into the core file. The
   `columns` element must have the core name, `sales_order_columns`:

   ```xml
   <?xml version="1.0"?>
   <listing xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
            xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Ui:etc/ui_configuration.xsd">
       <columns name="sales_order_columns">
           <column name="coupon_code">
               <settings>
                   <filter>text</filter>
                   <label translate="true">Coupon Code</label>
               </settings>
           </column>
       </columns>
   </listing>
   ```

Run `bin/magento setup:upgrade` and regenerate the whitelist. On the test store with 80 orders, three had a coupon code
set in `sales_order`. After `setup:upgrade` the patch had copied them into `sales_order_grid`, and the grid showed
**Coupon Code** as its last column. The filter `WINTER` found the two orders with `WINTER10`, and sorting by the column
worked. After a coupon code was set directly in `sales_order` for another order, putting that order on hold in the
Admin saved it and updated its grid row.

The keyword search doesn't search the new column. It uses the full-text index of `sales_order_grid`, which covers
`increment_id`, `billing_name`, `shipping_name`, `shipping_address`, `billing_address`, `customer_name` and
`customer_email`.

Most core grids work like this. The customer grid, for example, reads `customer_grid_flat`, which the `customer_grid`
indexer fills. Check the `dataSource` of the core listing and the `di.xml` of its module before you add a column. A
listing whose collection reads the entity table directly, such as the CMS page grid, only needs step 4.

## Add a field to the product form

The product form is built mostly in PHP. Its data provider runs a pool of modifiers, classes that implement
`Magento\Ui\DataProvider\Modifier\ModifierInterface`:

- `modifyData(array $data)` changes the values. The product's values are under `$data[<product ID>]['product']`.
- `modifyMeta(array $meta)` changes the structure: sections, fieldsets and fields, as the arrays the XML would produce.

`Ui/DataProvider/Product/Form/Modifier/LastUpdated.php` adds a read-only field **Last Updated** to the first section of
existing products. `product-details` is the name of that section, and `LocatorInterface` gives the product of the form:

```php
<?php

declare(strict_types=1);

namespace Vendor\Notice\Ui\DataProvider\Product\Form\Modifier;

use Magento\Catalog\Model\Locator\LocatorInterface;
use Magento\Ui\DataProvider\Modifier\ModifierInterface;

class LastUpdated implements ModifierInterface
{
    private const FIELD = 'vendor_last_updated';

    public function __construct(
        private readonly LocatorInterface $locator
    ) {
    }

    public function modifyData(array $data): array
    {
        $product = $this->locator->getProduct();
        if ($product->getId()) {
            $data[$product->getId()]['product'][self::FIELD] = $product->getUpdatedAt();
        }

        return $data;
    }

    public function modifyMeta(array $meta): array
    {
        if (!$this->locator->getProduct()->getId()) {
            return $meta;
        }

        $meta['product-details']['children'][self::FIELD] = [
            'arguments' => [
                'data' => [
                    'config' => [
                        'componentType' => 'field',
                        'formElement' => 'input',
                        'dataType' => 'text',
                        'label' => __('Last Updated'),
                        'dataScope' => self::FIELD,
                        'disabled' => true,
                        'sortOrder' => 1000,
                    ],
                ],
            ],
        ];

        return $meta;
    }
}
```

Register it in the core pool `Magento\Catalog\Ui\DataProvider\Product\Form\Modifier\Pool` in `etc/adminhtml/di.xml`.
`sortOrder` decides when it runs. The highest core value in Mage-OS 4 is 900, so 1000 runs after all core modifiers:

```xml
<virtualType name="Magento\Catalog\Ui\DataProvider\Product\Form\Modifier\Pool">
    <arguments>
        <argument name="modifiers" xsi:type="array">
            <item name="vendor_last_updated" xsi:type="array">
                <item name="class" xsi:type="string">Vendor\Notice\Ui\DataProvider\Product\Form\Modifier\LastUpdated</item>
                <item name="sortOrder" xsi:type="number">1000</item>
            </item>
        </argument>
    </arguments>
</virtualType>
```

After `bin/magento cache:clean config`, the product edit page showed **Last Updated** with the value of `updated_at`,
for example `2026-11-28 17:16:49`, as a disabled input at the end of the first section. The new product form didn't
show it. The product form posts its fields under `product[...]`, because its fieldsets have the data scope
`data.product`: saving the product sent `product[vendor_last_updated]` even though the field is disabled. The product
save ignores it, because it isn't an attribute. For a field that should be saved, either create a product attribute
(see [Create attributes with data patches](/docs/{{version}}/create-attributes-with-data-patches)), which the form
shows without a modifier, or store the value yourself, for example in an observer of
`controller_action_catalog_product_save_entity_after`.

For a field that needs no PHP, a `view/adminhtml/ui_component/product_form.xml` with a `<fieldset>` and `<field>` is
merged into the core form like the order grid file above.
[Create attributes with data patches](/docs/{{version}}/create-attributes-with-data-patches) does this for the category
form.

### Add an optional gallery control

In Mage-OS 4.2.0, `Magento_Catalog` supplies the product gallery and `Magento_ProductVideo` adds the **Add Video**
button and the `new-video` block. Each module declares its part in `view/adminhtml/ui_component/product_form.xml`.
The two files merge at the `gallery` element.

Use the same pattern for an optional media picker. Put the child block and its template in the picker module.
Under `htmlContent` named `gallery`, follow the `gallery` block to its child with `as="content"`. Add the picker
there under its own name. Keep the parent form independent of the picker class.

Test both configurations on a development store. With the module enabled, edit a product and open **Images And
Videos** to check the picker. With it disabled and the configuration cache cleared, the form should still open and
allow image uploads.

## See your changes

Measured in developer mode:

| You changed | Run |
|-------------|-----|
| A listing or form XML file in `ui_component/` | `bin/magento cache:clean config`. Mage-OS caches the merged XML of each component in the `config` cache type the first time it renders it. Cleaning `layout`, `block_html` and `full_page` didn't show the change. |
| Columns of a listing you already opened | Also delete your bookmark: `DELETE FROM ui_bookmark WHERE namespace = 'vendor_notice_listing';`. The bookmark keeps the old visibility, order and filters of the columns, so a column that was hidden stays hidden. |
| `di.xml`, such as a new modifier | `bin/magento cache:clean config` |
| A new controller class in the installed module | `bin/magento cache:clean compiled_config`. Mage-OS caches the list of controller classes there; before, the new URL returned a 404 page. |
| The constructor of a controller | `rm -rf generated/code/Vendor/Notice`. Controllers get a generated interceptor that copies the constructor; with the old one the action failed with "Too few arguments to function ...::__construct()". |
| `db_schema.xml` or a new data patch | `bin/magento setup:upgrade` |
| A full-text index | `bin/magento cache:clean db_ddl` if you changed it outside `setup:upgrade`. The keyword search reads the index list from that cache. |

In production mode, deploy as described in [Deploying to production](/docs/{{version}}/production-deployment).

## Related pages

- [Admin pages](/docs/{{version}}/working-with-adminhtml)
- [routes.xml](/docs/{{version}}/routes_xml)
- [acl.xml](/docs/{{version}}/acl_xml)
- [menu.xml](/docs/{{version}}/menu_xml)
- [Database access and ORM](/docs/{{version}}/database-access-and-orm)
- [db_schema.xml](/docs/{{version}}/db_schema_xml)
- [Data interfaces and models](/docs/{{version}}/data-interfaces-and-models)
- [Service contracts](/docs/{{version}}/service-contracts)
- [UI components in Luma](/docs/{{version}}/ui-components)
- [Admin theme switcher and the M137 Admin theme](/docs/{{version}}/mage-os-module-theme-adminhtml-switcher)

## Frequently asked questions

### Why doesn't my change to a listing XML file show up in the Admin?

Mage-OS caches the merged XML of each UI component in the `config` cache type, also in developer mode. Run
`bin/magento cache:clean config`. If a column still has the old visibility or position, your bookmark in the
`ui_bookmark` table overrides the XML: delete the rows of the listing's namespace.

### Why does the keyword search of my grid return every row?

The keyword search uses the full-text index of the grid's main table. Without one, the search is ignored and the grid
shows all rows without an error. Add an `index` with `indexType="fulltext"` to `db_schema.xml` and run
`bin/magento setup:upgrade`.

### Do I need aclResource on the data source if my controllers have ADMIN_RESOURCE?

Yes. The grid loads its rows from the core action `mui/index/render`, which every Admin user may call. It checks only
the `aclResource` of the data source, so without it any Admin user can read the rows.

### Why is my new order grid column empty for existing orders?

The order grid reads `sales_order_grid`, which is only updated when an order is saved. Add your column to the
`columns` of `Magento\Sales\Model\ResourceModel\Order\Grid` in `di.xml` for new saves, and copy the values of existing
orders once with a data patch.

### Does the M137 Admin theme change how grids and forms work?

No. The M137 Admin theme changes the styles of grids and forms, not their XML, JavaScript or templates. The grid and
the form on this page worked the same with the M137 theme and with `Magento/backend`.
