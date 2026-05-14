# AIUndercover — AI驱动的"谁是卧底"社交推理游戏

基于 Flask + SocketIO 的实时多人社交推理网页游戏，集成 LLM 驱动的 AI 玩家。社会计算课程实验项目。

## 功能特性

- **实时多人游戏** — 基于 WebSocket 的实时交互，多人同时在线游玩
- **AI 玩家** — 支持添加 AI 玩家，每个 AI 玩家可独立选择模型
- **GM 控制面板** — 独立管理面板，GM 可查看所有角色信息、控制游戏流程
- **角色数量自定义** — GM 可自由配置各角色的数量分配（平民/卧底/白板先生）
- **投票结果展示** — 投票结束后展示每位玩家的投票详情和淘汰者身份
- **记忆压缩机制** — AI 玩家按轮次压缩历史对话，保留关键信息的同时控制上下文长度
- **公网访问** — 集成 Cpolar 内网穿透，非局域网玩家也能加入

## 游戏规则

| 角色 | 阵营 | 词语 | 胜利条件 |
|------|------|------|----------|
| 平民 | 平民阵营 | 正确词语 | 淘汰所有卧底 |
| 卧底 | 卧底阵营 | 相似词语 | 存活人数 ≥ 平民人数 |
| 白板先生 | 独立阵营 | 无词语 | 猜出平民词语即胜 |

**核心机制**：所有玩家不知道自己的身份，只知道自己的词语。通过描述和投票推理出与自己词语不同的人。

**流程**：描述阶段（轮流发言）→ 投票阶段 → 淘汰公布 → 循环直到一方获胜

## 快速开始

### 环境要求

- Python 3.10+

### 安装

```bash
pip install -r requirements.txt
```

### 配置

复制 `.env.example` 为 `.env` 并填入你的 API Key：

```bash
cp .env.example .env
```


### 启动

```bash
python app.py
```

访问 http://localhost:5000 开始游戏。

### 让其他玩家加入

**同一局域网**：直接访问 `http://你的IP:5000`

**公网访问（Cpolar 内网穿透）**：

```bash
# 安装 cpolar（首次使用需注册并认证）
cpolar http 5000
```

启动后会生成一个公网地址（如 `https://xxxx.cpolar.top`），发给其他玩家即可访问，无需局域网。

## 项目结构

```
├── app.py                 # 应用入口，SocketIO 事件分发
├── config.py              # 全局配置
├── .env.example           # 环境变量模板
│
├── game/                  # 核心游戏逻辑
│   ├── engine.py          #   游戏引擎（状态管理、规则执行）
│   ├── state.py           #   游戏状态数据结构
│   ├── roles.py           #   角色分配与胜负判定
│   ├── scoring.py         #   积分计算
│   ├── validator.py       #   输入验证
│   └── words.py           #   词对加载
│
├── routes/                # Web 路由
│   ├── main.py            #   页面路由（大厅、游戏、GM面板）
│   ├── game_api.py        #   REST API
│   └── socket_handlers.py #   WebSocket 事件处理
│
├── llm/                   # LLM 集成
│   ├── client.py          #   双 provider API 客户端
│   ├── decision.py        #   AI 行为决策（描述、投票）
│   ├── prompt_builder.py  #   提示词构建
│   ├── memory.py          #   记忆压缩（轮次摘要）
│   ├── persona.py         #   AI 人设管理
│   └── strategy.py        #   策略逻辑
│
├── templates/             # 前端模板
│   ├── base.html          #   基础布局 + Toast 通知
│   ├── lobby.html         #   游戏大厅
│   ├── game.html          #   游戏主界面
│   ├── gm.html            #   GM 控制面板
│   ├── results.html       #   结算页面
│   └── rules.html         #   规则说明
│
├── static/css/style.css   # 样式表
├── data/
│   ├── word_pairs.json    #   词对库
│   └── personas.json      #   AI 人设库（8种性格）
└── logs/                  # 游戏记录（自动生成，已 gitignore）
```

## 技术栈

| 层 | 技术 |
|---|---|
| 后端 | Flask 3.0, Flask-SocketIO 5.3 |
| 前端 | 原生 HTML/CSS/JS, Socket.IO Client |
| AI | DeepSeek API / Kimi API（OpenAI 兼容接口） |
| 通信 | WebSocket (实时双向), HTTP REST (API) |
| 内网穿透 | Cpolar |

## API 接口

| 接口 | 方法 | 说明 |
|---|---|---|
| `/api/create` | POST | 创建房间 |
| `/api/join` | POST | 加入房间 |
| `/api/add_ai` | POST | 添加 AI 玩家（可选 provider: deepseek/kimi） |
| `/api/remove_ai` | POST | 移除 AI 玩家 |
| `/api/set_roles` | POST | 设置角色数量分配 |
| `/api/set_llm_provider` | POST | 切换 AI 玩家的模型 |
| `/api/gm_action` | POST | GM 操作（开始/新回合/推进/结束） |
| `/api/guess` | POST | 白板先生猜词 |

## 许可证

MIT License
