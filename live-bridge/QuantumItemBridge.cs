using System.Collections.Concurrent;
using System.Text.Json.Serialization;
using HarmonyLib;
using Il2Cppframeworks.session;
using Il2CppPhoton.Deterministic;
using Il2CppQuantum;
using MelonLoader;

namespace NRFTWLiveBridge;

public sealed class BridgeStatus
{
    [JsonPropertyName("ok")] public bool Ok { get; set; } = true;
    [JsonPropertyName("connected")] public bool Connected { get; set; } = true;
    [JsonPropertyName("modVersion")] public string ModVersion { get; set; } = "1.4.0";
    [JsonPropertyName("gameVersion")] public string GameVersion { get; set; } = "unknown";
    [JsonPropertyName("inWorld")] public bool InWorld { get; set; }
    [JsonPropertyName("isMultiplayer")] public bool IsMultiplayer { get; set; }
    [JsonPropertyName("canGiveItem")] public bool CanGiveItem { get; set; }
    [JsonPropertyName("playerEntityId")] public string? PlayerEntityId { get; set; }
    [JsonPropertyName("reason")] public string Reason { get; set; } = "initializing";
    [JsonPropertyName("apiReady")] public bool ApiReady { get; set; } = true;
    [JsonPropertyName("apiDiagnostics")] public string? ApiDiagnostics { get; set; } = "harmony_hook_waiting_frame";
}

public sealed class GiveItemRequest
{
    [JsonPropertyName("assetGuid")] public string AssetGuid { get; set; } = "";
    [JsonPropertyName("level")] public int Level { get; set; } = 1;
    [JsonPropertyName("rarity")] public int Rarity { get; set; } = 0;
    [JsonPropertyName("stackCount")] public int StackCount { get; set; } = 1;
    [JsonPropertyName("durability")] public int Durability { get; set; } = -1;
    [JsonPropertyName("enchantmentGuids")] public List<string>? EnchantmentGuids { get; set; }
    [JsonPropertyName("runeGuids")] public List<string>? RuneGuids { get; set; }
}

public sealed class GiveItemResponse
{
    [JsonPropertyName("ok")] public bool Ok { get; set; }
    [JsonPropertyName("message")] public string Message { get; set; } = "";
    [JsonPropertyName("itemGuid")] public string? ItemGuid { get; set; }
    [JsonPropertyName("stackCount")] public int StackCount { get; set; }
    [JsonPropertyName("droppedAsBag")] public bool DroppedAsBag { get; set; }
}

[HarmonyPatch(typeof(MoonQuantumGame), nameof(MoonQuantumGame.OnSimulateFinished))]
internal static class MoonOnSimulateFinishedPatch
{
    private static void Postfix(MoonQuantumGame __instance, DeterministicFrame baseFrame)
    {
        var f = __instance?.Frames?.Verified ?? baseFrame?.TryCast<Frame>();
        QuantumItemBridge.DrainSimQueue("MoonQuantumGame.OnSimulateFinished", __instance, f);
    }
}

[HarmonyPatch(typeof(QuantumGame), nameof(QuantumGame.OnSimulateFinished))]
internal static class QuantumOnSimulateFinishedPatch
{
    private static void Postfix(QuantumGame __instance, DeterministicFrame state)
    {
        var f = __instance?.Frames?.Verified ?? state?.TryCast<Frame>();
        QuantumItemBridge.DrainSimQueue("QuantumGame.OnSimulateFinished", __instance, f);
    }
}

/// <summary>
/// Strong-typed bridge into Moon Studios' Photon Quantum simulation using
/// Harmony Postfixes on OnSimulateFinished(DeterministicFrame) so item
/// mutations always run directly on the Quantum sim thread without delegate marshaling.
/// </summary>
public sealed class QuantumItemBridge
{
    private readonly record struct PendingGive(
        GiveItemRequest Req,
        ulong RawGuid,
        TaskCompletionSource<GiveItemResponse> Tcs);

    private static readonly ConcurrentQueue<PendingGive> SimQueue = new();
    private static string? _activeHookName;

    public BridgeStatus GetStatus()
    {
        var status = new BridgeStatus
        {
            ApiReady = true,
            ApiDiagnostics = _activeHookName != null
                ? $"harmony_hook_active:{_activeHookName}"
                : "harmony_hook_waiting_frame",
        };

        try
        {
            var session = SessionViewBinding.Session;
            if (session == null)
            {
                status.Reason = "not_in_world";
                return status;
            }

            bool gameStarted = session.GameStarted;
            bool isOnline = session.IsOnline;
            bool isOffline = session.IsOffline;
            bool isMp = isOnline && !isOffline;
            status.IsMultiplayer = isMp;
            status.GameVersion = session.SessionId ?? "local";

            if (!gameStarted)
            {
                status.Reason = "loading_world";
                return status;
            }

            if (isMp)
            {
                status.InWorld = true;
                status.CanGiveItem = false;
                status.Reason = "multiplayer_blocked";
                return status;
            }

            var game = session.Game;
            if (game == null)
            {
                status.Reason = "no_game_instance";
                return status;
            }

            var frames = game.GetFramesView();
            var frame = frames?.Verified ?? frames?.Predicted;
            if (frame == null)
            {
                status.Reason = "no_active_frame";
                return status;
            }

            var hero = ResolveLocalHero(game, frame);
            if (!hero.IsValid)
            {
                status.InWorld = true;
                status.Reason = "no_local_hero";
                return status;
            }

            status.InWorld = true;
            status.PlayerEntityId = hero.ToString();
            status.CanGiveItem = true;
            status.Reason = "ready";
            return status;
        }
        catch (Exception ex)
        {
            status.Reason = $"probe_error: {ex.GetBaseException().Message}";
            return status;
        }
    }

    public void GiveItemAsync(GiveItemRequest req, TaskCompletionSource<GiveItemResponse> tcs)
    {
        if (!ulong.TryParse(req.AssetGuid, out ulong rawGuid) || rawGuid == 0)
        {
            tcs.TrySetResult(new GiveItemResponse { Ok = false, Message = $"无效的物品 GUID: {req.AssetGuid}" });
            return;
        }

        try
        {
            var session = SessionViewBinding.Session;
            if (session == null)
            {
                tcs.TrySetResult(new GiveItemResponse { Ok = false, Message = "当前不在游戏世界中，请先进入角色存档。" });
                return;
            }

            if (session.IsOnline && !session.IsOffline)
            {
                tcs.TrySetResult(new GiveItemResponse { Ok = false, Message = "联机模式下已禁用即时添加物品，以防帧失步。" });
                return;
            }

            SimQueue.Enqueue(new PendingGive(req, rawGuid, tcs));
        }
        catch (Exception ex)
        {
            var baseEx = ex.GetBaseException();
            MelonLogger.Error($"[LiveBridge] GiveItem enqueue error: {baseEx}");
            tcs.TrySetResult(new GiveItemResponse { Ok = false, Message = baseEx.Message });
        }
    }

    internal static void DrainSimQueue(string hookName, QuantumGame? game, Frame? f)
    {
        if (_activeHookName == null)
        {
            _activeHookName = hookName;
            MelonLogger.Msg($"[LiveBridge] Sim-thread hook active: {hookName}");
        }

        if (game == null || SimQueue.IsEmpty) return;

        while (SimQueue.TryDequeue(out var task))
        {
            try
            {
                var session = SessionViewBinding.Session;
                if (session == null || (session.IsOnline && !session.IsOffline))
                {
                    task.Tcs.TrySetResult(new GiveItemResponse { Ok = false, Message = "当前会话不允许写入（非本地单人世界）。" });
                    continue;
                }

                if (f == null)
                {
                    task.Tcs.TrySetResult(new GiveItemResponse { Ok = false, Message = "无法获取当前 Quantum 模拟帧。" });
                    continue;
                }

                var hero = ResolveLocalHero(game, f);
                if (!hero.IsValid)
                {
                    task.Tcs.TrySetResult(new GiveItemResponse { Ok = false, Message = "未找到当前本地玩家角色实体。" });
                    continue;
                }

                var assetGuid = new AssetGuid(unchecked((long)task.RawGuid));
                var itemData = f.FindAsset<HeroItemData>(assetGuid);
                if (itemData == null)
                {
                    task.Tcs.TrySetResult(new GiveItemResponse { Ok = false, Message = $"游戏中未找到该物品资产 (GUID={task.Req.AssetGuid})。" });
                    continue;
                }

                int count = Math.Max(1, task.Req.StackCount);
                var rarity = (ItemRarity)Math.Clamp(task.Req.Rarity, 0, 3);
                var itemEntity = ItemsAPI.Create(f, itemData, count, rarity, NewInventoryItemSource.Cheat);
                if (!itemEntity.IsValid)
                {
                    task.Tcs.TrySetResult(new GiveItemResponse { Ok = false, Message = $"ItemsAPI.Create 未能创建物品 (GUID={task.Req.AssetGuid})。" });
                    continue;
                }

                if (task.Req.Level > 0)
                {
                    try
                    {
                        ItemsAPI.SetLevel(f, itemEntity, task.Req.Level);
                    }
                    catch (Exception ex)
                    {
                        MelonLogger.Warning($"[LiveBridge] SetLevel warning: {ex.GetBaseException().Message}");
                    }
                }

                if (task.Req.EnchantmentGuids is { Count: > 0 })
                {
                    foreach (var eg in task.Req.EnchantmentGuids)
                    {
                        if (!ulong.TryParse(eg, out ulong eGuid) || eGuid == 0) continue;
                        try
                        {
                            var enchRef = new AssetRefEnchantmentData(new AssetGuid(unchecked((long)eGuid)));
                            EnchantmentsAPI.AddEnchantment(f, itemEntity, enchRef);
                        }
                        catch (Exception ex)
                        {
                            MelonLogger.Warning($"[LiveBridge] AddEnchantment {eg} warning: {ex.GetBaseException().Message}");
                        }
                    }
                }

                bool addedToInventory = InventoryAPI.DirectlyAddItemToInventoryOrDropAsBag(
                    f,
                    hero,
                    itemEntity,
                    NewInventoryItemSource.Cheat,
                    false
                );

                bool droppedAsBag = !addedToInventory;
                MelonLogger.Msg($"[LiveBridge] Gave GUID={task.Req.AssetGuid} x{count} (lv={task.Req.Level}, rar={task.Req.Rarity}, dropped={droppedAsBag})");

                task.Tcs.TrySetResult(new GiveItemResponse
                {
                    Ok = true,
                    ItemGuid = task.Req.AssetGuid,
                    StackCount = count,
                    DroppedAsBag = droppedAsBag,
                    Message = droppedAsBag
                        ? $"已发放 {count} 个（背包已满，已掉落在角色脚边）"
                        : $"已成功添加 {count} 个到背包",
                });
            }
            catch (Exception ex)
            {
                var baseEx = ex.GetBaseException();
                MelonLogger.Error($"[LiveBridge] GiveItem sim-thread error: {baseEx}");
                task.Tcs.TrySetResult(new GiveItemResponse { Ok = false, Message = baseEx.Message });
            }
        }
    }

    private static EntityRef ResolveLocalHero(QuantumGame game, Frame frame)
    {
        try
        {
            var localPlayers = game.GetLocalPlayers();
            if (localPlayers != null && localPlayers.Count > 0)
            {
                for (int i = 0; i < localPlayers.Count; i++)
                {
                    var p = localPlayers[i];
                    var hero = frame.GetPlayerHero(p);
                    if (hero.IsValid) return hero;
                }
            }
        }
        catch
        {
            // fall through to slot probe
        }

        for (int slot = 0; slot < 4; slot++)
        {
            try
            {
                PlayerRef p = slot;
                var nullableHero = SessionViewBinding.GetLocalHero(frame, p);
                if (nullableHero != null && nullableHero.HasValue && nullableHero.Value.IsValid)
                    return nullableHero.Value;
            }
            catch
            {
                // try next slot
            }
        }

        return EntityRef.None;
    }
}
