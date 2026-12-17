<div align="center">

# WeMemo · 微信年度报告

**把你一年的微信聊天记录，变成一份 18 页原生微信质感的离线年度报告**

*100% 本地离线 · 聊天记录不出本机 · 一键导出小红书 / 朋友圈分享海报*

[![Platform](https://img.shields.io/badge/macOS-Ready-07C160?style=flat-square&logo=apple&logoColor=white)](#30-秒快速开始macos)
[![Privacy](https://img.shields.io/badge/100%25_本地离线-零数据上传-07C160?style=flat-square)](#隐私与离线安全)
[![Python](https://img.shields.io/badge/Python-3.9+-3776AB?style=flat-square&logo=python&logoColor=white)](#30-秒快速开始macos)
[![License](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](LICENSE)

[效果预览](#效果预览) · [小红书海报](#一键生成小红书--朋友圈分享图) · [macOS 傻瓜向导](#不用敲命令macos-本地图形向导) · [30 秒上手](#30-秒快速开始macos) · [隐私承诺](#隐私与离线安全) · [开源致谢](#开源致谢)

<br />

<img src="docs/images/hero.png" alt="WeMemo 微信年度报告总览" width="100%" />

</div>

---

## 为什么做 WeMemo？

网易云音乐、QQ 音乐、外卖、支付软件每年都有年度报告——**但装下你一整年最多喜怒哀乐、深夜长谈与挚友回忆的微信，却从来没有。**

**WeMemo（微信年度报告）** 想帮你把散落在本机里的聊天记录，整理成一份**一眼就像微信官方出品**的 18 页年度回忆录：

- **原生微信 WeUI 美学**：严格遵循微信视觉体系，支持 **浅色 / 深色双主题**，自动匹配本机好友头像，目录跳转、数字滚动与丝滑翻页一气呵成。
- **18 页深度洞察，不止是数消息**：365 天微信绿日历织锦、12 个月四季曲线、年度挚友多维榜、好友升温 / 降温轨迹、双向口头禅（自动合并「哈哈 / 哈哈哈哈」等变体）、TA 们的专属语录、年度社交人设签文。
- **一键出图，体面晒年报**：内置纯离线分享海报引擎，支持 **小红书 `3:4`** 与 **朋友圈 `9:16`** 画幅，**自动隐藏所有好友姓名**，晒出你的年度人设与核心数据而不泄露隐私。
- **真正 100% 离线零上传**：分析、绘图、二维码生成全部在你自己电脑上完成，最终只产出 **1 个独立 HTML 文件**，断网也能永久珍藏和打开。

---

## 效果预览

> 以下截图均由 **100% 虚构示例数据** 生成，不包含任何真实个人聊天记录。

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/preview-cover.png" alt="封面 · 微信时光机" />
      <br />
      <sub><b>01 · 微信时光机封面</b> — 还原微信聊天窗口，开启一年的回顾</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/preview-overview.png" alt="年度全景" />
      <br />
      <sub><b>02 · 年度全景</b> — 收发总量、字数换算《小王子》、中位回复时延与新朋友</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/preview-heatmap.png" alt="365 天日历织锦" />
      <br />
      <sub><b>03 · 365 天日历织锦</b> — 微信绿活跃热力图 + 春节/五一/七夕等节日记忆</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/preview-seasons.png" alt="四季轨迹" />
      <br />
      <sub><b>05 · 四季轨迹</b> — 12 个月活跃曲线，支持「总量 / 日均」「全部 / 我发出的」切换</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/preview-friends.png" alt="年度人物志" />
      <br />
      <sub><b>08 · 年度人物志</b> — 年度互动 TOP 1、深夜陪聊官、秒回默契王与最热闹群聊</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/preview-trends.png" alt="关系变化轨迹" />
      <br />
      <sub><b>11 · 关系变化轨迹</b> — 12 个月迷你趋势线，看见谁一直在线、谁越聊越近</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/preview-phrases.png" alt="双向口头禅 TOP 10" />
      <br />
      <sub><b>15 · 双向口头禅 TOP 10</b> — 你最爱说的 & 大家最爱发给你的，智能合并变体</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/preview-dark.png" alt="深色模式 · 年度社交人设签文" />
      <br />
      <sub><b>17 · 深色模式 & 人设签文</b> — 跟随系统或一键切换深色，生成专属年度人设</sub>
    </td>
  </tr>
</table>

<details>
<summary><b>展开查看完整 18 页章节目录</b></summary>

| 篇章 | 包含页面 |
| :--- | :--- |
| **一 · 年度回望** | `01 封面（微信时光机）` · `02 年度全景（总览 & 字数换算）` |
| **二 · 时间里的我** | `03 365天日历织锦` · `04 难忘记忆日` · `05 四季12个月曲线` · `06 每周聊天节奏` · `07 24小时昼夜作息` |
| **三 · 我的朋友圈** | `08 年度人物志（TOP 1 & 多维荣誉）` · `09 互动行为彩蛋（撤回/红包/通话）` · `10 好友榜单（点击查看个人画像）` · `11 关系变化轨迹 & 今年新朋友` |
| **四 · 我的表达** | `12 消息类型结构` · `13 社交风格与 MBTI 倾向` · `14 年度情绪温度` · `15 双向口头禅 TOP 10` · `16 TA 们的专属语录` |
| **五 · 年度珍藏** | `17 年度社交人设签文` · `18 尾声 & 分享海报导出` |

</details>

---

## 一键生成小红书 / 朋友圈分享图

在报告的「签文」或「尾声」页点击 **「生成小红书 / 朋友圈分享图」**，内置的纯离线 Canvas 2D 引擎会实时绘制高清 PNG 海报：

- **双画幅切换**：一键切换 **小红书 `3:4`** 或 **朋友圈 `9:16`** 竖屏比例，直接发帖不裁边。
- **自动脱敏保护**：海报只展示你的年度人设、标签、消息总量、活跃天数与字数，**不出现任何好友姓名与头像**。
- **内置离线二维码**：纯前端算法本地生成二维码（零第三方二维码接口），可选附带本项目地址或留空关闭，方便朋友扫码体验同款年报。

<div align="center">
  <img src="docs/images/preview-poster.png" alt="小红书与朋友圈分享海报导出" width="88%" />
</div>

---

## 不用敲命令：macOS 本地图形向导

不想在终端里敲一堆参数？双击仓库里的 **`启动微信年度报告.command`**，就会在本地浏览器打开微信风格的图形向导（仅监听 `127.0.0.1`）：

- **自动识别本机微信**：自动展示你的微信**真实昵称、头像与可用年份**，选好年份点「生成年度报告」即可。
- **零门槛先看示例**：还没导出记录？点右上角 **「预览示例报告」**，3 秒体验完整 18 页互动效果。
- **兼容常见导出格式**：已有 `chatlog` / `MemoTrace` / `WeFlow` 导出的 `JSONL / JSON / CSV`？直接拖进页面即可生成。

<div align="center">
  <img src="docs/images/preview-wizard.png" alt="macOS 本地图形向导" width="82%" />
</div>

---

## 30 秒快速开始（macOS）

### 方式一：双击启动图形界面（推荐）

```bash
git clone https://github.com/zlk1367702946/WeMemo.git
cd WeMemo
```

在 Finder 中直接双击 **`启动微信年度报告.command`**（或在终端运行 `./wememo`），浏览器将自动打开本地向导。

> 若需要解析 macOS 微信 v4 数据库，仅需额外安装一个压缩库：`pip3 install zstandard`（纯离线分析本身无需任何第三方依赖，Python 3.9+ 标准库即可运行）。

### 方式二：常用命令行（适合开发者）

| 命令 | 说明 |
| :--- | :--- |
| `./wememo` | 启动本地图形向导并自动打开浏览器 |
| `./wememo demo` | 用内置虚构样本生成 18 页示例报告，立即预览效果 |
| `./wememo mac --year 2026` | 同步本机 macOS 微信 2026 年记录并一键生成报告 |
| `./wememo import <文件或目录>` | 从已有的 `JSONL / JSON / CSV` 或解密目录生成报告 |
| `./wememo status` | 检查本机微信版本、同步引擎与已发现的账号 |

<details>
<summary><b>首次在 macOS 读取本机微信记录？查看 3 步配置</b></summary>

1. 安装本地解密工具 [`chatlog`](https://github.com/sjzar/chatlog)（推荐在 [Releases](https://github.com/sjzar/chatlog/releases) 下载 macOS 版本并放入 `PATH`）。
2. 登录 macOS 微信后，在终端执行 `chatlog key` 获取本机密钥，再执行 `chatlog decrypt` 解密本地数据库（全部过程均在本机完成）。
3. 回到 WeMemo 向导点击 **「重新检测」**，即可看到你的微信账号卡片，选择年份一键生成年度报告。

> 提示：macOS 获取微信内存密钥需要配合 SIP 说明，具体细节可参考 `chatlog` 官方文档；如果你已经通过其他工具导出了 `JSONL / JSON / CSV` 聊天记录，完全可以跳过此步，直接使用向导的 **「导入聊天文件」**。

</details>

---

## 隐私与离线安全

聊天记录是极度私密的个人数据，WeMemo 从架构设计上确保**你不需要「信任」任何服务器**：

1. **核心代码 0 网络请求**：所有分析脚本、HTML 生成器、Canvas 海报与二维码绘制均不调用任何网络库、不发起任何外联请求。仓库自带离线审计单测，你可以随时运行验证：
   ```bash
   python3 -m unittest tests/test_no_network.py -v
   ```
2. **单文件自包含，零外部 CDN**：生成的年度报告 HTML 不加载外部字体、不加载外部 JS/CSS、不引用任何外部图片 URL，彻底拔掉网线也能完整打开。
3. **本地向导仅绑定 `127.0.0.1`**：内建 `Host` 请求头校验，防止 DNS 重绑定，局域网其他设备无法访问。
4. **头像严格本地隔离**：仅读取数据同目录下的本地离线头像数据，绝不回退或泄露到第三方或示例报告中；分享海报默认隐藏所有好友姓名。

---

## 项目结构 & 后续计划

```text
WeMemo/
├── wememo                       # 统一 CLI 入口
├── 启动微信年度报告.command        # macOS 双击启动图形向导
├── scripts/
│   ├── collectors/              # macOS 微信同步（含头像/昵称解析）与多格式导入
│   ├── features/                # 消息标准化与特征工程
│   ├── analyze/                 # 18 维年度分析引擎 & WeUI 单文件 HTML / 海报生成
│   └── webui/                   # 零依赖纯标准库本地图形向导
├── docs/
│   ├── images/                  # README 展示截图（全部来自虚构数据）
│   └── sample/                  # 内置虚构示例数据
└── tests/                       # 55 项单元测试（含零联网离线审计）
```

**Roadmap**
- [x] macOS 微信一键同步、真实昵称与离线头像匹配
- [x] 18 页原生 WeUI 单文件离线报告（浅色 / 深色双主题）
- [x] 小红书 `3:4` & 朋友圈 `9:16` 脱敏分享海报 + 离线二维码
- [ ] macOS `.dmg` 一键免终端安装包
- [ ] Windows 微信本地采集兼容

---

## 开源致谢

WeMemo 站在优秀开源社区的肩膀上，衷心感谢以下项目与作者：

| 项目 | 致谢说明 |
| :--- | :--- |
| [**caigee-cmd/wechat-insight**](https://github.com/caigee-cmd/wechat-insight)（MIT） | 本项目基于其早期代码结构演进而来，感谢其提供的聊天记录分析管线、特征构建思路与原始测试框架。 |
| [**sjzar/chatlog**](https://github.com/sjzar/chatlog) | 感谢提供稳定易用的本地微信数据库解密与导出能力，让 macOS 本机离线同步成为可能。 |
| [**Tencent/WeUI**](https://github.com/Tencent/weui) | 感谢提供清晰的微信原生视觉语言、色彩体系与界面设计规范参考。 |
| [**MemoTrace (WeChatMsg)**](https://github.com/LC044/WeChatMsg) & [**WeFlow**](https://github.com/hicccc77/WeFlow) | 感谢在微信聊天记录可视化与年度报告体验上的先驱探索与产品启发。 |

---

## 免责声明 & License

- 本项目仅供个人在**合法拥有权限的本机设备上**分析与整理**本人的微信聊天记录**，请勿用于任何未经授权的数据获取、商业用途或侵犯他人隐私的行为。
- 本项目与腾讯 / 微信无任何官方关联。
- 基于 [MIT License](LICENSE) 开源。

<div align="center">
  <br />
  <sub>如果这份年度报告帮你想起了几个很久没联系的朋友，欢迎点一个 <b>Star ⭐️</b> 支持一下！</sub>
</div>
