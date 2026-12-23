/**
 * item-filters.ts — Shared category & contextual sub-filter definitions
 * used across InventoryGrid, LiveGivePanel, CatalogSearch, and ItemEditor.
 */

export type ItemCategory =
  | "all"
  | "equipped"
  | "weapon"
  | "armor"
  | "ring"
  | "rune"
  | "gem"
  | "consumable"
  | "material"
  | "house"
  | "recipe"
  | "enchantment";

export interface FilterChipOption {
  id: string;
  labelZh: string;
  labelEn: string;
}

export interface FilterableItem {
  scriptType?: string | null;
  subtype?: string | null;
  handling?: string | null;
  slotNum?: number;
}

export const SUB_FILTERS: Partial<Record<ItemCategory, FilterChipOption[]>> = {
  weapon: [
    { id: "all", labelZh: "全部武器", labelEn: "All" },
    { id: "one_handed", labelZh: "单手", labelEn: "1H" },
    { id: "two_handed", labelZh: "双手", labelEn: "2H" },
    { id: "dual_wield", labelZh: "双持", labelEn: "Dual" },
    { id: "bow", labelZh: "弓", labelEn: "Bow" },
    { id: "caster", labelZh: "法杖/魔杖", labelEn: "Staff/Wand" },
    { id: "shield", labelZh: "盾牌", labelEn: "Shield" },
  ],
  armor: [
    { id: "all", labelZh: "全部部位", labelEn: "All Slots" },
    { id: "HelmDataAsset", labelZh: "头盔", labelEn: "Helmet" },
    { id: "BodyDataAsset", labelZh: "铠甲", labelEn: "Body" },
    { id: "PantsDataAsset", labelZh: "护腿", labelEn: "Pants" },
    { id: "GlovesDataAsset", labelZh: "手套", labelEn: "Gloves" },
  ],
  consumable: [
    { id: "all", labelZh: "全部", labelEn: "All" },
    { id: "FoodItemDataAsset", labelZh: "食物", labelEn: "Food" },
    { id: "QuickItemDataAsset", labelZh: "药剂/快捷", labelEn: "Quick/Potion" },
    { id: "ThrowableItemDataAsset", labelZh: "投掷物", labelEn: "Throwable" },
  ],
  material: [
    { id: "all", labelZh: "全部", labelEn: "All" },
    { id: "GenericItemDataAsset", labelZh: "通用材料", labelEn: "Material" },
    { id: "tool", labelZh: "工具", labelEn: "Tool" },
    { id: "SeedItemDataAsset", labelZh: "种子", labelEn: "Seed" },
    { id: "EquipmentManipulationItemDataAsset", labelZh: "余烬/重铸", labelEn: "Ember" },
    { id: "FuelItemDataAsset", labelZh: "燃料", labelEn: "Fuel" },
  ],
  rune: [
    { id: "all", labelZh: "全部", labelEn: "All" },
    { id: "Melee", labelZh: "近战", labelEn: "Melee" },
    { id: "Ranged", labelZh: "远程", labelEn: "Ranged" },
    { id: "Utility", labelZh: "功能", labelEn: "Utility" },
  ],
};

export const ARMOR_WEIGHT_FILTERS: FilterChipOption[] = [
  { id: "all", labelZh: "全部重量", labelEn: "All Weights" },
  { id: "Cloth", labelZh: "布甲", labelEn: "Cloth" },
  { id: "Leather", labelZh: "皮甲", labelEn: "Leather" },
  { id: "Mesh", labelZh: "锁甲", labelEn: "Mesh" },
  { id: "Plate", labelZh: "板甲", labelEn: "Plate" },
];

export const QUICK_ITEM_CATEGORIES: Array<FilterChipOption & { id: ItemCategory }> = [
  { id: "all", labelZh: "全部", labelEn: "All" },
  { id: "weapon", labelZh: "武器", labelEn: "Weapons" },
  { id: "armor", labelZh: "护甲", labelEn: "Armor" },
  { id: "ring", labelZh: "戒指", labelEn: "Rings" },
  { id: "rune", labelZh: "符文", labelEn: "Runes" },
  { id: "gem", labelZh: "宝石", labelEn: "Gems" },
  { id: "consumable", labelZh: "消耗品", labelEn: "Consumables" },
  { id: "material", labelZh: "材料/工具", labelEn: "Materials" },
  { id: "house", labelZh: "房屋", labelEn: "Housing" },
  { id: "recipe", labelZh: "图纸/文献", labelEn: "Recipes" },
];

export function matchesItemCategory(item: FilterableItem, cat: ItemCategory): boolean {
  if (cat === "all") return true;
  if (cat === "equipped") return (item.slotNum ?? -1) >= 0;
  const st = item.scriptType ?? "";
  switch (cat) {
    case "weapon":
      return st === "WeaponStaticDataAsset";
    case "armor":
      return (
        st === "HelmDataAsset" ||
        st === "BodyDataAsset" ||
        st === "PantsDataAsset" ||
        st === "GlovesDataAsset"
      );
    case "ring":
      return st === "RingsDataAsset";
    case "rune":
      return st === "HeroRuneDataAsset";
    case "gem":
      return st === "EnchantGemItemDataAsset";
    case "consumable":
      return (
        st === "FoodItemDataAsset" ||
        st === "QuickItemDataAsset" ||
        st === "ThrowableItemDataAsset"
      );
    case "material":
      return (
        st === "GenericItemDataAsset" ||
        st === "FuelItemDataAsset" ||
        st === "EquipmentManipulationItemDataAsset" ||
        st === "GenericToolItemDataAsset" ||
        st === "WateringCanToolItemDataAsset" ||
        st === "SeedItemDataAsset"
      );
    case "house":
      return st === "HouseInventoryItemDataAsset";
    case "recipe":
      return st === "RecipeItemDataAsset" || st === "ReadableItemDataAsset";
    case "enchantment":
      return st === "EnchantmentDataAsset";
    default:
      return true;
  }
}

export function matchesItemSubFilter(
  item: FilterableItem,
  cat: ItemCategory,
  sub: string,
  armorWeight = "all",
): boolean {
  if (!matchesItemCategory(item, cat)) return false;

  const st = item.scriptType ?? "";
  const subtype = (item.subtype ?? "").toLowerCase();
  const handling = (item.handling ?? "").toLowerCase();

  if (sub && sub !== "all") {
    if (cat === "weapon") {
      switch (sub) {
        case "one_handed":
          if (!(handling.includes("one-handed") || subtype.includes("one-handed"))) return false;
          break;
        case "two_handed":
          if (!(handling.includes("two-handed") || subtype.includes("two-handed"))) return false;
          break;
        case "dual_wield":
          if (!(handling.includes("dual") || subtype.includes("dual"))) return false;
          break;
        case "bow":
          if (!subtype.includes("bow")) return false;
          break;
        case "caster":
          if (!(subtype.includes("staff") || subtype.includes("wand"))) return false;
          break;
        case "shield":
          if (!subtype.includes("shield")) return false;
          break;
      }
    } else if (cat === "armor" || cat === "consumable") {
      if (st !== sub) return false;
    } else if (cat === "material") {
      if (sub === "tool") {
        if (st !== "GenericToolItemDataAsset" && st !== "WateringCanToolItemDataAsset") return false;
      } else if (st !== sub) {
        return false;
      }
    } else if (cat === "rune") {
      if (!subtype.includes(sub.toLowerCase())) return false;
    }
  }

  if (cat === "armor" && armorWeight && armorWeight !== "all") {
    if (!subtype.includes(armorWeight.toLowerCase())) return false;
  }

  return true;
}

export function getChipLabel(opt: FilterChipOption, loc: "zh" | "en"): string {
  return loc === "zh" ? opt.labelZh : opt.labelEn;
}
