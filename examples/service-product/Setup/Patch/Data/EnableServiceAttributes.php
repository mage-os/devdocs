<?php

declare(strict_types=1);

namespace Vendor\ServiceProduct\Setup\Patch\Data;

use Magento\Catalog\Model\Product;
use Magento\Eav\Setup\EavSetupFactory;
use Magento\Framework\Setup\ModuleDataSetupInterface;
use Magento\Framework\Setup\Patch\DataPatchInterface;
use Vendor\ServiceProduct\Model\Product\Type\Service;

class EnableServiceAttributes implements DataPatchInterface
{
    private const ATTRIBUTES = [
        'price', 'special_price', 'special_from_date', 'special_to_date',
        'tier_price', 'cost', 'tax_class_id',
    ];

    /**
     * @param EavSetupFactory $eavSetupFactory
     * @param ModuleDataSetupInterface $moduleDataSetup
     */
    public function __construct(
        private readonly EavSetupFactory $eavSetupFactory,
        private readonly ModuleDataSetupInterface $moduleDataSetup
    ) {
    }

    /**
     * Preserve unrestricted attributes and types registered by other modules.
     *
     * @return $this
     */
    public function apply(): self
    {
        $setup = $this->eavSetupFactory->create(['setup' => $this->moduleDataSetup]);
        foreach (self::ATTRIBUTES as $code) {
            $applyTo = (string) $setup->getAttribute(Product::ENTITY, $code, 'apply_to');
            if ($applyTo === '') {
                continue;
            }

            $types = explode(',', $applyTo);
            if (!in_array(Service::TYPE_CODE, $types, true)) {
                $types[] = Service::TYPE_CODE;
                $setup->updateAttribute(Product::ENTITY, $code, 'apply_to', implode(',', $types));
            }
        }

        return $this;
    }

    /**
     * @inheritDoc
     */
    public static function getDependencies(): array
    {
        return [];
    }

    /**
     * @inheritDoc
     */
    public function getAliases(): array
    {
        return [];
    }
}
