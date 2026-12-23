// Game rarity tiers — mirrored from mutations.rs
export const RARITY_NAMES = ["white", "blue", "purple", "gold"] as const;
export const RARITY_LABELS = ["Normal", "Rare", "Cursed", "Unique"] as const;
export const RARITY_LABELS_ZH = ["普通", "蓝色", "诅咒", "独特"] as const;

export const RARITY_COLORS: Record<string, string> = {
    white: "var(--rarity-white, #c8c8c8)",
    blue: "var(--rarity-blue, #4f94ff)",
    purple: "var(--rarity-purple, #b85cff)",
    gold: "var(--rarity-gold, #f0b429)",
} as const;

export function getRarityLabel(rarityNum: number, locale: "zh" | "en"): string {
    const labels = locale === "zh" ? RARITY_LABELS_ZH : RARITY_LABELS;
    return labels[rarityNum] ?? labels[0];
}

export const INVENTORY_ASSET_TYPES = [
    { value: "WeaponStaticDataAsset", label: "Weapon", labelZh: "武器" },
    { value: "HelmDataAsset", label: "Helmet", labelZh: "头盔" },
    { value: "BodyDataAsset", label: "Body Armor", labelZh: "铠甲" },
    { value: "PantsDataAsset", label: "Pants", labelZh: "护腿" },
    { value: "GlovesDataAsset", label: "Gloves", labelZh: "手套" },
    { value: "RingsDataAsset", label: "Ring", labelZh: "戒指" },
    { value: "HouseInventoryItemDataAsset", label: "House Item", labelZh: "房屋物品" },
    { value: "RecipeItemDataAsset", label: "Recipe / Blueprint", labelZh: "图纸/配方" },
    { value: "SeedItemDataAsset", label: "Seed", labelZh: "种子" },
    { value: "ReadableItemDataAsset", label: "Readable", labelZh: "文献/信件" },
    { value: "GenericItemDataAsset", label: "Generic", labelZh: "通用物品" },
    { value: "QuickItemDataAsset", label: "Quick Item", labelZh: "快捷物品" },
    { value: "FoodItemDataAsset", label: "Food", labelZh: "食物" },
    { value: "GenericToolItemDataAsset", label: "Tool", labelZh: "工具" },
    { value: "WateringCanToolItemDataAsset", label: "Watering Can", labelZh: "浇水壶" },
    { value: "ThrowableItemDataAsset", label: "Throwable", labelZh: "投掷物" },
    { value: "EnchantGemItemDataAsset", label: "Enchant Gem", labelZh: "镶嵌宝石" },
    { value: "EquipmentManipulationItemDataAsset", label: "Equipment Manipulation", labelZh: "余烬/重铸" },
    { value: "FuelItemDataAsset", label: "Fuel", labelZh: "燃料" },
    { value: "HeroRuneDataAsset", label: "Hero Rune", labelZh: "符文" },
] as const;

export const SCRIPT_TYPE_LABELS_ZH: Record<string, string> = {
    WeaponStaticDataAsset: "武器",
    HelmDataAsset: "头盔",
    BodyDataAsset: "铠甲",
    PantsDataAsset: "护腿",
    GlovesDataAsset: "手套",
    RingsDataAsset: "戒指",
    HouseInventoryItemDataAsset: "房屋物品",
    RecipeItemDataAsset: "图纸/配方",
    SeedItemDataAsset: "种子",
    ReadableItemDataAsset: "文献/信件",
    GenericItemDataAsset: "通用物品",
    QuickItemDataAsset: "快捷物品",
    FoodItemDataAsset: "食物",
    GenericToolItemDataAsset: "工具",
    WateringCanToolItemDataAsset: "浇水壶",
    ThrowableItemDataAsset: "投掷物",
    EnchantGemItemDataAsset: "镶嵌宝石",
    EquipmentManipulationItemDataAsset: "余烬/重铸",
    FuelItemDataAsset: "燃料",
    HeroRuneDataAsset: "符文",
    EnchantmentDataAsset: "附魔词条",
};

export function getAssetTypeLabel(
    scriptType: string | null | undefined,
    locale: "zh" | "en",
): string {
    if (!scriptType) return locale === "zh" ? "未知" : "Unknown";
    if (locale === "zh") {
        return SCRIPT_TYPE_LABELS_ZH[scriptType] ?? scriptType;
    }
    return (
        INVENTORY_ASSET_TYPES.find((opt) => opt.value === scriptType)?.label ??
        scriptType
    );
}

export function getAssetPlaceholderIcon(scriptType: string | null | undefined): string {
    switch (scriptType) {
        case "WeaponStaticDataAsset":
            return "sword";
        case "HelmDataAsset":
            return "helm";
        case "BodyDataAsset":
        case "PantsDataAsset":
        case "GlovesDataAsset":
            return "shield";
        case "RingsDataAsset":
            return "ring";
        case "HouseInventoryItemDataAsset":
            return "home";
        case "RecipeItemDataAsset":
        case "ReadableItemDataAsset":
            return "scroll";
        case "SeedItemDataAsset":
            return "sprout";
        case "HeroRuneDataAsset":
            return "rune";
        case "EnchantGemItemDataAsset":
            return "gem";
        case "QuickItemDataAsset":
        case "ThrowableItemDataAsset":
            return "flask";
        case "FoodItemDataAsset":
            return "food";
        case "GenericToolItemDataAsset":
        case "WateringCanToolItemDataAsset":
            return "tool";
        case "FuelItemDataAsset":
            return "flame";
        case "EquipmentManipulationItemDataAsset":
            return "spark";
        default:
            return "box";
    }
}

export const INVENTORY_ASSET_TYPE_VALUES: ReadonlySet<string> = new Set(
    INVENTORY_ASSET_TYPES.map((assetType) => assetType.value),
);

export const EQUIPMENT_ASSET_TYPE_VALUES: ReadonlySet<string> = new Set([
    "WeaponStaticDataAsset",
    "HelmDataAsset",
    "BodyDataAsset",
    "PantsDataAsset",
    "GlovesDataAsset",
    "RingsDataAsset",
]);

export const STACKABLE_ASSET_TYPE_VALUES: ReadonlySet<string> = new Set(
    INVENTORY_ASSET_TYPES.map((assetType) => assetType.value).filter(
        (assetType) => !EQUIPMENT_ASSET_TYPE_VALUES.has(assetType),
    ),
);

export function isInventoryAssetType(assetType: string | null | undefined): boolean {
    return assetType !== null && assetType !== undefined
        ? INVENTORY_ASSET_TYPE_VALUES.has(assetType)
        : false;
}

export function isEquipmentAssetType(assetType: string | null | undefined): boolean {
    return assetType !== null && assetType !== undefined
        ? EQUIPMENT_ASSET_TYPE_VALUES.has(assetType)
        : false;
}

export function isStackableAssetType(assetType: string | null | undefined): boolean {
    return assetType !== null && assetType !== undefined
        ? STACKABLE_ASSET_TYPE_VALUES.has(assetType)
        : false;
}
