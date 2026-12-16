# WeMemo · 微光年报

把本机微信聊天记录，变成一份 **18 页微信 WeUI 风格的单文件 HTML 年度报告**。  
全程 **100% 本地离线运行**，聊天记录与头像永远不出你的电脑。

![platform](https://img.shields.io/badge/platform-macOS-black)
![privacy](https://img.shields.io/badge/%E5%88%86%E6%9E%90%E5%85%A8%E7%A8%8B-%E9%9B%B6%E8%81%94%E7%BD%91-07c160)
![upload](https://img.shields.io/badge/%E8%81%8A%E5%A4%A9%E5%86%85%E5%AE%B9-0%20%E4%B8%8A%E4%BC%A0-07c160)
![license](https://img.shields.io/badge/license-MIT-blue)

---

## 核心特性

- **微信 WeUI 原生视觉**：支持自动跟随系统深浅色与手动切换、章节目录快跳、数字滚动动效，生成的单个 `.html` 文件双击即可离线打开与永久留存。
- **18 页年度聊天回顾**：
  - **年度回望**：年度全景统计、活跃会话、私聊中位回复速度、今年验证添加的「新朋友」、字数折合《小王子》本数。
  - **时间里的我**：365 天微信绿日历织锦（区分有记录 / 无消息 / 未覆盖日期）、年度记忆坐标、12 个月四季轨迹（支持 `总量 / 日均` 与 `全部 / 我发出的` 实时切换）、每周节奏、24 小时生物钟。
  - **我的朋友圈**：年度挚友多维榜单、互动行为图鉴（撤回 / 引用 / 语音通话 / 红包转账 / 视频号）、私聊与群聊 TOP 5（含群内个人发言统计）、**关系变化轨迹**（全年稳定联系 / 越聊越多 / 重新联系 / 下半年少聊 12 个月曲线），点击好友即可查看**双人互动小档案**。
  - **我的表达 & 年度珍藏**：消息结构分布、启发式 MBTI 与情绪底色、双向口头禅 TOP 10、对话最多好友的专属语录、年度社交人设签文。
- **小红书 / 朋友圈分享海报（内置离线二维码）**：在「签文」与「尾声」页一键生成 **小红书 3:4（1080×1440）** 或 **朋友圈 9:16（1080×1920）** 高清 PNG 海报，自动隐藏全部好友真实姓名，支持自定义推广二维码链接。
- **macOS 傻瓜式图形向导**：双击 `启动微光年报.command` 即开，自动识别微信真实头像与昵称，支持本机微信一键同步、拖拽导入第三方导出文件（`.jsonl` / `.json` / `.csv`）、一键预览示例报告与保存到桌面。

---

## 隐私承诺

1. **分析链路零联网**：特征提取、统计分析、报告渲染全部零网络库引入，由 [`tests/test_no_network.py`](./tests/test_no_network.py) 自动测试护航。
2. **本地向导仅监听本机回环**：Web 向导严格绑定 `127.0.0.1` 并校验 `Host` 头。
3. **产物 100% 离线自包含**：头像仅从本机微信缓存转为离线 base64 嵌入，打开生成的 HTML **0 条外网请求**；分享海报与二维码完全在浏览器本地离线绘制。

---

## 快速开始（macOS）

> 环境要求：macOS + Python `3.9+`（无需 Node.js）。

### 方式一：双击启动（推荐）

```bash
git clone https://github.com/zlk1367702946/WeMemo.git
cd WeMemo
```

在 Finder 中直接双击根目录的 **`启动微光年报.command`**（或在终端执行 `./wememo ui`），浏览器会自动打开本地向导：

1. **想先看效果？** 点击右上角 **「预览示例报告」**，无需配置微信即可直接体验完整 18 页年报与分享海报。
2. **从本机微信同步**：安装开源工具 [`chatlog`](https://github.com/sjzar/chatlog) 并完成一次本机密钥获取与解密后，向导会自动显示你的微信头像、昵称与可用年份，点「生成年度报告」即可。
3. **导入已有聊天文件**：已有 `chatlog`、`MemoTrace`、`WeFlow` 导出的 `.jsonl` / `.json` / `.csv` 文件，直接拖进向导页即可生成。

### 方式二：命令行

```bash
# 启动本地 WeUI 向导
./wememo ui

# 检测本机 macOS 微信与同步状态
./wememo collect --detect

# 导出指定年份记录与本地头像
./wememo collect --year 2026

# 导入 JSONL / JSON / CSV 聊天记录
./wememo import --input /path/to/export.csv --year 2026

# 生成单文件 HTML 年报（可用内置样例数据测试）
./wememo html --input docs/sample/messages_sample.jsonl
```

生成的数据与报告默认保存在 `~/.wechat-insight/`，不会污染源码目录。

---

## 项目结构

```text
├── 启动微光年报.command            # macOS 双击启动器
├── wememo                         # CLI 入口（ui / collect / import / html）
├── scripts/
│   ├── collectors/                # 数据采集与导入层（零联网，预留 Windows 适配器）
│   │   ├── mac_chatlog.py         # macOS 微信账号识别、chatlog 同步、DB 导出与本地头像提取
│   │   └── universal_importer.py  # 通用 JSONL / JSON / CSV 导入器
│   ├── features/                  # 消息规则与基础特征提取
│   ├── analyze/                   # 核心统计与年报渲染（受零联网测试保护）
│   │   ├── annual_highlights.py   # 年度多维指标、热力图、新朋友、关系轨迹、双人档案
│   │   ├── slides_report.py       # 18 页 WeUI 年报 + 离线小红书/朋友圈分享图与二维码
│   │   └── report_data.py         # 统一 report payload 构建
│   └── webui/                     # 纯标准库本地向导（仅监听 127.0.0.1）
│       ├── server.py
│       └── wizard_html.py
├── docs/sample/                   # 虚构示例数据
└── tests/                         # 55 项单元测试（含零联网隐私护栏）
```

---

## Roadmap

- [x] macOS 本地微信账号识别（真实头像 + 昵称）与一键同步
- [x] 通用 JSONL / JSON / CSV 拖拽导入
- [x] 18 页纯离线 WeUI 滑动年报 + 双人档案 + 章节目录
- [x] 小红书 3:4 / 朋友圈 9:16 分享海报（内置离线推广二维码）
- [ ] macOS 独立免安装桌面包（`.app` / `.dmg`）
- [ ] Windows 端微信采集器适配（`scripts/collectors/win_wechat.py`）

---

## 致谢与开源基础（Acknowledgements）

**WeMemo（微光年报）** 的诞生离不开以下优秀开源项目与社区生态的启发和支持，特此致谢：

- **[caigee-cmd/wechat-insight](https://github.com/caigee-cmd/wechat-insight)**（MIT License）：本项目基于 `wechat-insight` 的本地分析管线、特征层、零联网隐私护栏（`test_no_network.py`）以及单文件滑动年报基础架构深度演进而来，向原作者致以诚挚感谢！
- **[sjzar/chatlog](https://github.com/sjzar/chatlog)**：macOS 本地微信数据库解密与记录同步能力依托于开源工具 `chatlog`。
- **[Tencent/WeUI](https://github.com/Tencent/weui)**：界面视觉体系与深浅色设计规范参考微信官方开源设计系统 WeUI。
- 同时也感谢 **[MemoTrace](https://github.com/LC044/WeChatMsg)**、**WeFlow** 等微信聊天记录工具社区的持续探索。

---

## 免责声明与 License

- 请仅处理你自己合法拥有访问权限的本机聊天记录。
- 报告中的 MBTI、情绪底色、关系变化与人设标签均为基于文本与频次的启发式统计，仅供个人回顾参考。
- 本项目遵循 [MIT License](./LICENSE) 开源。
