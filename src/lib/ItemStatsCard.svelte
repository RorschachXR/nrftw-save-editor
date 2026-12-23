<script lang="ts">
    import type { AssetDetail } from "./catalog";
    import { locale } from "./i18n";

    export let asset: AssetDetail;
    export let compact = false;

    const SLOT_ZH: Record<string, string> = {
        Weapons: "武器",
        Shields: "盾牌",
        "Off-Hands": "副手",
        Body: "铠甲",
        Helmets: "头盔",
        Pants: "护腿",
        Gloves: "手套",
    };

    const DMG_TYPE_ZH: Record<string, string> = {
        Physical: "物理",
        Fire: "火焰",
        Heat: "火焰",
        Ice: "寒冷",
        Cold: "寒冷",
        Lightning: "闪电",
        Shock: "闪电",
        Plague: "瘟疫",
        Bleed: "流血",
    };

    const HANDLING_ZH: Record<string, string> = {
        "One-Handed": "单手",
        "Two-Handed": "双手",
        "Dual Wielding": "双持",
        one_handed: "单手",
        two_handed: "双手",
        dual_wield: "双持",
    };

    const RUNE_TYPE_ZH: Record<string, string> = {
        Melee: "近战",
        Ranged: "远程",
        Utility: "功能",
        Buff: "增益",
    };

    function translateEffectPhrase(text: string): string {
        if ($locale !== "zh") return text;
        let s = text;
        const rules: Array<[RegExp, string]> = [
            [/Attack Stamina Cost reduced by/gi, "攻击体力消耗减少"],
            [/Parry Stamina Cost reduced by/gi, "招架体力消耗减少"],
            [/Dodge Stamina Cost reduced by/gi, "闪避体力消耗减少"],
            [/Stamina Cost reduced by/gi, "体力消耗减少"],
            [/Stamina Cost increased by/gi, "体力消耗增加"],
            [/Stamina Regen increased by/gi, "体力恢复增加"],
            [/Stamina Regen/gi, "体力恢复"],
            [/Focus Cost reduced by/gi, "专注消耗减少"],
            [/Focus Gain increased by/gi, "专注获取增加"],
            [/Focus Gain/gi, "专注获取"],
            [/Health Regen for (\d+) seconds/gi, "生命值恢复（$1秒）"],
            [/Health Regen/gi, "生命值恢复"],
            [/Current Health/gi, "当前生命值"],
            [/Overall Damage Dealt for (\d+) seconds/gi, "造成伤害（$1秒）"],
            [/Damage Dealt/gi, "造成伤害"],
            [/Damage Taken/gi, "受到伤害"],
            [/Damage increased by/gi, "伤害增加"],
            [/Enchantment Power increased by/gi, "附魔强度增加"],
            [/Equip Load increased by/gi, "装备负重增加"],
            [/Poise Defense increased by/gi, "韧性增加"],
            [/Poise Damage increased by/gi, "韧性伤害增加"],
            [/Armor increased by/gi, "护甲增加"],
            [/Fire Resistance/gi, "火焰抗性"],
            [/Ice Resistance/gi, "寒冷抗性"],
            [/Lightning Resistance/gi, "闪电抗性"],
            [/Plague Resistance/gi, "瘟疫抗性"],
            [/Fire Damage/gi, "火焰伤害"],
            [/Heat Damage/gi, "火焰伤害"],
            [/Ice Damage/gi, "寒冷伤害"],
            [/Cold Damage/gi, "寒冷伤害"],
            [/Lightning Damage/gi, "闪电伤害"],
            [/Plague Damage/gi, "瘟疫伤害"],
            [/Physical Damage/gi, "物理伤害"],
            [/Max Health/gi, "最大生命值"],
            [/Max Stamina/gi, "最大体力"],
            [/Max Focus/gi, "最大专注"],
            [/at Full Focus/gi, "（专注全满时）"],
            [/at Full Health/gi, "（生命全满时）"],
            [/at Low Health/gi, "（生命值低时）"],
            [/on Kill/gi, "（击杀时）"],
            [/on Block/gi, "（格挡时）"],
            [/on Parry/gi, "（招架时）"],
            [/on Hit/gi, "（命中时）"],
            [/for (\d+) seconds/gi, "（持续$1秒）"],
            [/for (\d+) Seconds/gi, "（持续$1秒）"],
            [/increased by/gi, "提高"],
            [/reduced by/gi, "减少"],
            [/Gain (\w+) Infusion/gi, "获得 $1 注入"],
            [/Bleed/gi, "流血"],
            [/Plague/gi, "瘟疫"],
            [/Health/gi, "生命值"],
            [/Stamina/gi, "体力"],
            [/Focus/gi, "专注"],
            [/Weight/gi, "重量"],
            [/Durability/gi, "耐久"],
            [/Healing/gi, "治疗效果"],
            [/Movement Speed/gi, "移动速度"],
            [/Attack Speed/gi, "攻击速度"],
            [/Experience Gain/gi, "经验值获取"],
            [/Barrier/gi, "护盾"],
            [/Armor/gi, "护甲"],
            [/Damage/gi, "伤害"],
        ];
        for (const [rx, rep] of rules) {
            s = s.replace(rx, rep);
        }
        return s.replace(/\s+/g, " ").trim();
    }

    $: s = asset.stats;
    $: isZh = $locale === "zh";
</script>

{#if s}
    <div class="stats-card" class:compact>
        {#if s.kind === "weapon"}
            <div class="stats-grid">
                {#if s.damage !== undefined}
                    <div class="stat-cell highlight">
                        <span class="k">{isZh ? "基础伤害" : "Damage"}</span>
                        <span class="v tabular">{s.damage}</span>
                    </div>
                {/if}
                {#if s.poiseDamage !== undefined}
                    <div class="stat-cell">
                        <span class="k">{isZh ? "削韧" : "Poise Dmg"}</span>
                        <span class="v tabular">{s.poiseDamage}</span>
                    </div>
                {/if}
                {#if s.damageType}
                    <div class="stat-cell">
                        <span class="k">{isZh ? "伤害类型" : "Type"}</span>
                        <span class="v">{isZh ? (DMG_TYPE_ZH[s.damageType] ?? s.damageType) : s.damageType}</span>
                    </div>
                {/if}
                {#if s.critChance && s.critDamage}
                    <div class="stat-cell">
                        <span class="k">{isZh ? "暴击" : "Crit"}</span>
                        <span class="v tabular">{s.critChance} / {s.critDamage}</span>
                    </div>
                {/if}
                {#if s.focusCost !== undefined}
                    <div class="stat-cell">
                        <span class="k">{isZh ? "专注消耗" : "Focus Cost"}</span>
                        <span class="v tabular">{s.focusCost}</span>
                    </div>
                {/if}
                {#if s.focusGain !== undefined}
                    <div class="stat-cell">
                        <span class="k">{isZh ? "专注获取" : "Focus Gain"}</span>
                        <span class="v tabular">{s.focusGain}</span>
                    </div>
                {/if}
                {#if s.handling}
                    <div class="stat-cell">
                        <span class="k">{isZh ? "持握方式" : "Handling"}</span>
                        <span class="v">{isZh ? (HANDLING_ZH[s.handling] ?? s.handling) : s.handling}</span>
                    </div>
                {/if}
                {#if s.gemSlots !== undefined}
                    <div class="stat-cell">
                        <span class="k">{isZh ? "宝石槽" : "Gem Slots"}</span>
                        <span class="v tabular">{s.gemSlots}</span>
                    </div>
                {/if}
                {#if s.requiredLevel !== undefined}
                    <div class="stat-cell">
                        <span class="k">{isZh ? "需求等级" : "Req Lv"}</span>
                        <span class="v tabular">{s.requiredLevel}</span>
                    </div>
                {/if}
                {#if s.durability !== undefined}
                    <div class="stat-cell">
                        <span class="k">{isZh ? "耐久" : "Durability"}</span>
                        <span class="v tabular">{s.durability}</span>
                    </div>
                {/if}
                {#if s.weight !== undefined}
                    <div class="stat-cell">
                        <span class="k">{isZh ? "重量" : "Weight"}</span>
                        <span class="v tabular">{s.weight}</span>
                    </div>
                {/if}
            </div>
            {#if s.builtInRunes && s.builtInRunes.length > 0}
                <div class="sub-block">
                    <div class="sub-title">{isZh ? "自带符文" : "Built-in Runes"}</div>
                    <div class="chip-list">
                        {#each s.builtInRunes as r (r.guid)}
                            <span class="tag-chip rune">{isZh ? r.nameZh : r.name}</span>
                        {/each}
                    </div>
                </div>
            {/if}
        {:else if s.kind === "armor"}
            <div class="stats-grid">
                {#if s.armor !== undefined}
                    <div class="stat-cell highlight">
                        <span class="k">{isZh ? "护甲值" : "Armor"}</span>
                        <span class="v tabular">{s.armor}</span>
                    </div>
                {/if}
                {#if s.poiseDefense !== undefined}
                    <div class="stat-cell">
                        <span class="k">{isZh ? "韧性" : "Poise"}</span>
                        <span class="v tabular">{s.poiseDefense}</span>
                    </div>
                {/if}
                {#if s.staminaRegen}
                    <div class="stat-cell">
                        <span class="k">{isZh ? "体力恢复" : "Stamina Regen"}</span>
                        <span class="v tabular">{s.staminaRegen}</span>
                    </div>
                {/if}
                {#if s.focusGain !== undefined}
                    <div class="stat-cell">
                        <span class="k">{isZh ? "专注获取" : "Focus Gain"}</span>
                        <span class="v tabular">{s.focusGain}</span>
                    </div>
                {/if}
                {#if s.gemSlots !== undefined}
                    <div class="stat-cell">
                        <span class="k">{isZh ? "宝石槽" : "Gem Slots"}</span>
                        <span class="v tabular">{s.gemSlots}</span>
                    </div>
                {/if}
                {#if s.requiredLevel !== undefined}
                    <div class="stat-cell">
                        <span class="k">{isZh ? "需求等级" : "Req Lv"}</span>
                        <span class="v tabular">{s.requiredLevel}</span>
                    </div>
                {/if}
                {#if s.durability !== undefined}
                    <div class="stat-cell">
                        <span class="k">{isZh ? "耐久" : "Durability"}</span>
                        <span class="v tabular">{s.durability}</span>
                    </div>
                {/if}
                {#if s.weight !== undefined}
                    <div class="stat-cell">
                        <span class="k">{isZh ? "重量" : "Weight"}</span>
                        <span class="v tabular">{s.weight}</span>
                    </div>
                {/if}
            </div>
            {#if s.armorSet}
                <div class="sub-block">
                    <span class="tag-chip">{isZh ? "套装：" : "Set: "}{s.armorSet}</span>
                </div>
            {/if}
        {:else if s.kind === "ring"}
            {#if s.requiredLevel !== undefined}
                <div class="inline-meta tabular">
                    {isZh ? "需求等级" : "Req Lv"}: {s.requiredLevel}
                </div>
            {/if}
            {#if s.resistances && s.resistances.length > 0}
                <div class="sub-block">
                    <div class="sub-title">{isZh ? "抗性词条（随机激活）" : "Resistances"}</div>
                    <ul class="effect-list">
                        {#each s.resistances as r}
                            <li>{translateEffectPhrase(r)}</li>
                        {/each}
                    </ul>
                </div>
            {/if}
            {#if s.enchantments && s.enchantments.length > 0}
                <div class="sub-block">
                    <div class="sub-title">{isZh ? "固有效果" : "Inherent Effects"}</div>
                    <ul class="effect-list gold">
                        {#each s.enchantments as e}
                            <li>{translateEffectPhrase(e)}</li>
                        {/each}
                    </ul>
                </div>
            {/if}
        {:else if s.kind === "gem" && s.gemEffects}
            <div class="sub-block">
                <div class="sub-title">{isZh ? "各部位镶嵌效果" : "Socket Effects by Slot"}</div>
                <div class="gem-table">
                    {#each s.gemEffects as ge}
                        <div class="gem-row">
                            <span class="gem-slot">{isZh ? (SLOT_ZH[ge.slot] ?? ge.slot) : ge.slot}</span>
                            <span class="gem-text">{translateEffectPhrase(ge.text)}</span>
                        </div>
                    {/each}
                </div>
            </div>
        {:else if s.kind === "rune"}
            <div class="stats-grid">
                {#if s.runeType}
                    <div class="stat-cell">
                        <span class="k">{isZh ? "类型" : "Type"}</span>
                        <span class="v">{isZh ? (RUNE_TYPE_ZH[s.runeType] ?? s.runeType) : s.runeType}</span>
                    </div>
                {/if}
                {#if s.focusCost !== undefined}
                    <div class="stat-cell highlight">
                        <span class="k">{isZh ? "专注消耗" : "Focus Cost"}</span>
                        <span class="v tabular">{s.focusCost}</span>
                    </div>
                {/if}
                {#if s.appliesTo}
                    <div class="stat-cell wide">
                        <span class="k">{isZh ? "适用武器" : "Applies To"}</span>
                        <span class="v">{s.appliesTo}</span>
                    </div>
                {/if}
            </div>
            {#if s.attacks && s.attacks.length > 0}
                <div class="sub-block">
                    <div class="sub-title">{isZh ? "攻击段数与倍率" : "Attack Hits & Scaling"}</div>
                    <div class="gem-table">
                        {#each s.attacks as atk, i}
                            <div class="gem-row">
                                <span class="gem-slot tabular">#{i + 1}</span>
                                <span class="gem-text tabular">
                                    {#if atk.damageType}{isZh ? (DMG_TYPE_ZH[atk.damageType] ?? atk.damageType) : atk.damageType}{/if}
                                    {#if atk.damageMultiplier} · {isZh ? "伤害倍率" : "Dmg"} {atk.damageMultiplier}{/if}
                                    {#if atk.poiseDamage} · {isZh ? "削韧" : "Poise"} {atk.poiseDamage}{/if}
                                    {#if atk.kickback} · {isZh ? "击退" : "KB"} {atk.kickback}{/if}
                                </span>
                            </div>
                        {/each}
                    </div>
                </div>
            {/if}
        {:else if s.effects && s.effects.length > 0}
            <div class="sub-block">
                <div class="sub-title">{isZh ? "实际效果数值" : "Effects"}</div>
                <div class="chip-list">
                    {#each s.effects as eff}
                        <span class="tag-chip eff tabular">{translateEffectPhrase(eff)}</span>
                    {/each}
                </div>
            </div>
        {/if}
    </div>
{/if}

<style>
    .stats-card {
        display: flex;
        flex-direction: column;
        gap: 10px;
        padding: 10px 12px;
        border-radius: var(--radius-sm);
        background: var(--bg-panel);
        border: 1px solid var(--border-subtle);
    }

    .stats-card.compact {
        padding: 8px 10px;
        gap: 7px;
    }

    .stats-grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(92px, 1fr));
        gap: 6px;
    }

    .stat-cell {
        display: flex;
        flex-direction: column;
        gap: 1px;
        padding: 5px 8px;
        border-radius: 5px;
        background: var(--bg-card);
        border: 1px solid var(--border-subtle);
    }

    .stat-cell.wide {
        grid-column: span 2;
    }

    .stat-cell.highlight {
        border-color: rgba(214, 170, 85, 0.45);
        background: var(--accent-gold-dim);
    }

    .k {
        font-size: 0.68em;
        color: var(--text-muted);
    }

    .v {
        font-size: 0.84em;
        font-weight: 600;
        color: var(--text-primary);
    }

    .stat-cell.highlight .v {
        color: var(--accent-gold);
    }

    .sub-block {
        display: flex;
        flex-direction: column;
        gap: 5px;
    }

    .sub-title {
        font-size: 0.72em;
        font-weight: 600;
        color: var(--accent-gold);
        letter-spacing: 0.04em;
    }

    .inline-meta {
        font-size: 0.76em;
        color: var(--text-secondary);
    }

    .chip-list {
        display: flex;
        flex-wrap: wrap;
        gap: 5px;
    }

    .tag-chip {
        font-size: 0.74em;
        padding: 2px 8px;
        border-radius: 999px;
        background: var(--bg-card);
        border: 1px solid var(--border-color);
        color: var(--text-primary);
    }

    .tag-chip.rune {
        color: var(--accent-info);
        border-color: rgba(108, 180, 238, 0.4);
        background: var(--accent-info-dim);
    }

    .tag-chip.eff {
        color: var(--accent-success);
        border-color: rgba(78, 184, 130, 0.4);
        background: var(--accent-success-dim);
    }

    .effect-list {
        margin: 0;
        padding-left: 16px;
        font-size: 0.78em;
        color: var(--text-primary);
        display: flex;
        flex-direction: column;
        gap: 3px;
    }

    .effect-list.gold li {
        color: var(--accent-gold);
    }

    .gem-table {
        display: flex;
        flex-direction: column;
        gap: 4px;
    }

    .gem-row {
        display: flex;
        gap: 8px;
        align-items: baseline;
        font-size: 0.78em;
        padding: 4px 7px;
        border-radius: 4px;
        background: var(--bg-card);
    }

    .gem-slot {
        flex-shrink: 0;
        min-width: 44px;
        font-weight: 600;
        color: var(--accent-gold);
    }

    .gem-text {
        color: var(--text-primary);
        line-height: 1.4;
    }
</style>
