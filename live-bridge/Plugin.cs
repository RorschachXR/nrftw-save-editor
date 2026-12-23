using System.Collections.Concurrent;
using System.Net;
using System.Text;
using System.Text.Json;
using MelonLoader;

[assembly: MelonInfo(typeof(NRFTWLiveBridge.Plugin), "NRFTW Live Bridge", "1.4.0", "NRFTW Save Editor")]
[assembly: MelonGame("Moon Studios", "NoRestForTheWicked")]

namespace NRFTWLiveBridge;

public sealed class Plugin : MelonMod
{
    private const string Prefix = "http://127.0.0.1:5174/";

    private readonly QuantumItemBridge _bridge = new();
    private readonly ConcurrentQueue<Action> _mainThreadQueue = new();
    private HttpListener? _listener;
    private CancellationTokenSource? _cts;
    private BridgeStatus _cachedStatus = new();
    private float _statusTimer;

    public override void OnInitializeMelon()
    {
        MelonLogger.Msg($"[LiveBridge] v1.4.0 starting local HTTP server at {Prefix} (Harmony hook on OnSimulateFinished)");
        _cts = new CancellationTokenSource();
        try
        {
            _listener = new HttpListener();
            _listener.Prefixes.Add(Prefix);
            _listener.Start();
            _ = Task.Run(() => ListenLoopAsync(_cts.Token));
        }
        catch (Exception ex)
        {
            MelonLogger.Error($"[LiveBridge] Failed to start HttpListener: {ex.Message}");
        }
    }

    public override void OnUpdate()
    {
        while (_mainThreadQueue.TryDequeue(out var work))
        {
            try { work(); }
            catch (Exception ex) { MelonLogger.Error($"[LiveBridge] MainThread error: {ex}"); }
        }

        _statusTimer += 0.016f;
        if (_statusTimer >= 0.5f)
        {
            _statusTimer = 0f;
            _cachedStatus = _bridge.GetStatus();
        }
    }

    public override void OnApplicationQuit()
    {
        try
        {
            _cts?.Cancel();
            _listener?.Stop();
            _listener?.Close();
        }
        catch { /* ignore */ }
    }

    private async Task ListenLoopAsync(CancellationToken ct)
    {
        while (!ct.IsCancellationRequested && _listener is { IsListening: true })
        {
            HttpListenerContext ctx;
            try
            {
                ctx = await _listener.GetContextAsync();
            }
            catch
            {
                if (ct.IsCancellationRequested) break;
                continue;
            }

            _ = Task.Run(() => HandleRequestAsync(ctx), ct);
        }
    }

    private async Task HandleRequestAsync(HttpListenerContext ctx)
    {
        var req = ctx.Request;
        var res = ctx.Response;
        res.AddHeader("Cross-Origin-Resource-Policy", "cross-origin");
        res.AddHeader("Cache-Control", "no-store");

        try
        {
            var path = req.Url?.AbsolutePath ?? "/";
            if (path == "/status" && req.HttpMethod == "GET")
            {
                var status = _cachedStatus;
                await WriteJsonAsync(res, 200, status);
                return;
            }

            if (path == "/give-item" && req.HttpMethod == "POST")
            {
                using var reader = new StreamReader(req.InputStream, Encoding.UTF8);
                var body = await reader.ReadToEndAsync();
                var giveReq = JsonSerializer.Deserialize<GiveItemRequest>(body);
                if (giveReq == null)
                {
                    await WriteJsonAsync(res, 400, new GiveItemResponse { Ok = false, Message = "请求体 JSON 无效。" });
                    return;
                }

                var tcs = new TaskCompletionSource<GiveItemResponse>(TaskCreationOptions.RunContinuationsAsynchronously);
                _mainThreadQueue.Enqueue(() =>
                {
                    _bridge.GiveItemAsync(giveReq, tcs);
                });

                var completed = await Task.WhenAny(tcs.Task, Task.Delay(5000));
                if (completed != tcs.Task)
                {
                    await WriteJsonAsync(res, 504, new GiveItemResponse { Ok = false, Message = "Quantum 模拟线程响应超时。" });
                    return;
                }

                var resultPayload = await tcs.Task;
                await WriteJsonAsync(res, resultPayload.Ok ? 200 : 400, resultPayload);
                return;
            }

            await WriteJsonAsync(res, 404, new { ok = false, message = "Not found" });
        }
        catch (Exception ex)
        {
            await WriteJsonAsync(res, 500, new { ok = false, message = ex.Message });
        }
    }

    private static async Task WriteJsonAsync(HttpListenerResponse res, int statusCode, object payload)
    {
        var json = JsonSerializer.Serialize(payload);
        var bytes = Encoding.UTF8.GetBytes(json);
        res.StatusCode = statusCode;
        res.ContentType = "application/json; charset=utf-8";
        res.ContentLength64 = bytes.Length;
        await res.OutputStream.WriteAsync(bytes, 0, bytes.Length);
        res.OutputStream.Close();
    }
}
