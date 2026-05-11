# Ares Memory

Ares 球队长期记忆系统 — 将球队历史数据、新闻、盘口行为、战术资料压缩成可长期复用的「球队长期认知卡」。

## 目录结构

```
ares-memory/
├── config/           # 配置文件与 prompt 模板
│   └── prompts/      # LLM prompt 模板
├── scripts/          # Python 脚本
├── data/             # 本地数据 (不入 Git)
│   ├── raw/          # 原始资料
│   ├── processed/    # 处理后数据
│   ├── db/           # SQLite 数据库
│   └── cache/        # 缓存
├── memory_cards/     # 人类可读记忆卡 (Markdown)
├── outputs/          # 机器可调用输出 (YAML)
├── records/          # 开发日志与决策记录
└── logs/             # 运行日志 (不入 Git)
```

## 三层存储

1. **事实层 (SQLite)** — 可查、可回测、可索引的结构化数据
2. **认知层 (Markdown)** — 人类可读、可审阅的长期判断
3. **调用层 (YAML)** — Agent 比赛分析时可直接读取的压缩版记忆

## 快速开始

```bash
cd /Users/liumingwei/Agents/ares-memory
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 初始化数据库
.venv/bin/python scripts/init_db.py

# 导入种子数据
.venv/bin/python scripts/ingest_seed_data.py

# 合成球队记忆卡
.venv/bin/python scripts/synthesize_team_memory.py --team Everton

# 生成比赛上下文
.venv/bin/python scripts/build_match_context.py --home Everton --away Liverpool
```

## 约束

- 不做 UI
- 不做全联赛覆盖
- 不做自动抓取 (MVP 阶段手动导入)
- `data/`、`logs/`、`.env`、`.venv/` 不进 Git
- 所有路径使用 `/Users/liumingwei/Agents/ares-memory/`
- Python 必须使用项目 `.venv`
