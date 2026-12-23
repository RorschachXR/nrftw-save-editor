<p align="center"><img src="./public/logo.png" width="220" height="220" alt="《恶意不息》存档编辑器"></p>

# 《恶意不息》存档编辑器

[English](./README.md) | 简体中文

面向《恶意不息》（*No Rest for the Wicked*）的纯本地存档编辑器与可选单人「即时添加物品」工具。  
Fork 自开源项目 [suidpit/nrftw-save-editor](https://github.com/suidpit/nrftw-save-editor) 并持续完善。

> [!CAUTION]
> 所有存档解析与修改均在本地完成，不会上传至任何服务器。修改存档存在损坏数据的风险，请妥善保留备份；**未经其他玩家同意，请勿使用修改后的角色加入联机游戏。**

## 核心功能

- **离线 `.cerimal` 存档编辑**：修改等级、经验、金币、角色属性、外观（从其他角色存档导入），以及背包/装备管理（增删改、耐久、堆叠、符文、附魔数值与升华）。
- **本机存档自动扫描与安全写回**：自动扫描 `%USERPROFILE%\AppData\LocalLow\Moon Studios\NoRestForTheWicked\DataStore`。写回原存档前会在 `editor-backups/` 自动生成时间戳备份，同时保留「下载补丁」功能。
- **官方简中与完整图鉴（2,502 条）**：提供中英文双语界面与官方简体中文名称/描述，补齐缺失贴图与结构化属性面板，锁定游戏内固定等级/稀有度物品，并补齐此前缺失的 **房屋物品（199）、图纸/配方（256）、种子（11）、文献（10）、浇水壶（1）**。
- **附魔词条池标注与筛选**：按游戏资源池标注彩色标签（`蓝色` / `瘟疫` / `瘟疫负面` / `特性` / `独特` / `宝石` / `戒指` / `旧版`），清除所有残留 `{0}`/`{1}` 占位符并保留滑动条动态数值预览，支持切换「全部词条（进阶）」。
- **精细化多维筛选**：物品栏、图鉴、新增物品与即时添加均支持分类、子分类（单手/双手/双持/弓/法杖/盾牌、护甲部位与布/皮/锁/板甲、符文类型、食物/药剂/投掷物、材料/工具/种子/余烬/燃料）、稀有度与未保存筛选。
- **可选单人「即时添加物品」**（`live-bridge/`）：基于 MelonLoader 桥接插件，向运行中的单人游戏直接发放任意物品（背包满时自动掉落在脚边战利品袋）；检测到联机房间时自动禁用写入。

## 快速上手

### Windows 一键启动

双击运行 [`start.bat`](./start.bat)（或执行 `./start.ps1`，支持 `-Dev`、`-Rebuild` 参数）。脚本会自动检测 Node（支持 `fnm`）、检查依赖与构建，并打开 `http://127.0.0.1:5173`。

### 手动启动

```bash
npm install
npm run dev       # 开发模式（http://127.0.0.1:5173）
npm run build     # 构建生产产物 -> dist/
npm start         # 本地预览构建产物
```

> 若仓库位于 exFAT 磁盘，请统一使用 `npm`（不要使用 `pnpm`）。`src/wasm-pkg/` 已包含预编译的 WASM 产物。

### 可选：安装即时添加物品插件

1. 双击 [`live-bridge/install-live-bridge.bat`](./live-bridge/install-live-bridge.bat)，一键安装 MelonLoader（`v0.7.5`）与 `NRFTWLiveBridge.dll`。
2. 启动游戏并进入**单人**世界。
3. 在编辑器中打开「**即时添加**」，每 2 秒自动检测连接状态。
4. 卸载：运行 `live-bridge/uninstall.ps1`（加 `-RemoveMelonLoader` 可一并移除 MelonLoader）。

## 技术栈与数据更新

- **前端**：Svelte 5、TypeScript、Vite、SQLite WASM（`@sqlite.org/sqlite-wasm`）
- **存档引擎**：Rust WASM（`wasm/` → 预编译产物 `src/wasm-pkg/`）
- **实时桥接**：C# / MelonLoader（`live-bridge/`）
- **数据脚本**（`scripts/`）：
  - `extract_zh_and_icons.py`：从本机游戏资源包提取官方简中翻译与图标
  - `enrich_item_stats.py`：提取武器/护甲/符文/宝石等结构化属性
  - `fix_enchantment_placeholders.py`：清除 `{0}`/`{1}`/`{0:0}` 占位符并保存动态模板
  - `extract_enchant_tiers.py`：提取全部 630 条附魔的词条池分类（`enchant_tier`）
- **格式文档**：[`docs/cerimal_binary.md`](./docs/cerimal_binary.md)、[`docs/enchantments.md`](./docs/enchantments.md)

## 致谢与说明

基础解析器、存档修改引擎与原版 Web UI 均由 **[suidpit/nrftw-save-editor](https://github.com/suidpit/nrftw-save-editor)** 原创开发。因上游仓库未附带开源许可证，本项目以 GitHub 公开 **Fork** 形式维护，完整保留上游提交历史与署名，不额外添加许可证文件。
