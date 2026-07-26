# 种草文案生成器（Seed Copy Generator）

输入「场景 / 品牌 / 话题 / 关键词」，按**对应行业的角色人设**自动产出
**小红书 + 朋友圈**双版本种草文案（正文 ≤ 500 字符），并可一键推送到 GitHub 仓库。

## 环境要求

- Python 3.7+
- 零第三方依赖（LLM 调用使用标准库 `urllib`，无需安装 SDK）

## 特性

- **行业×角色人设库**：内置美妆护肤、美食探店、母婴育儿、数码3C、时尚穿搭、
  家居好物、旅行、健身健康、职场效率、知识自我提升 共 10 大行业，每行业 2-3 个角色。
- **角色专业视角驱动**：每个角色自带 `perspective`（专业描述角度），文案以发帖人
  第一人称口吻撰写，体现角色身份的专业描述与建议——如设计师从空间动线/材质工艺
  评价家居物品，成分专家从浓度/机理分析护肤品。
- **小红书种草机制**：爆款标题 → emoji 分段（痛点/体验/种草点/背书/CTA）→ 话题标签。
- **朋友圈改写**：第一人称口语、真实松弛、轻互动、不堆标签。
- **字数守护**：正文严格 ≤ 500 字符（朋友圈更短）。
- **两种生成模式**：
  - LLM 模式（推荐）：调用 OpenAI 兼容接口（DeepSeek / OpenAI 等），质量更高；
  - 离线模板模式：未配置 Key 也能产出可用文案。
- **推送 GitHub**：`--push` 自动 `git add/commit/push`。

## 快速开始

```bash
cd seed-copy-generator

# 1) 离线模板模式（无需任何 Key）
python seed_copy.py --topic "夏季清爽护肤" --brand "清润" \
    --scene "通勤" --keywords "控油 清爽 不闷痘"

# 2) 指定行业+角色
python seed_copy.py --industry 美妆护肤 --role 成分党专家 --keywords "抗老 精华"

# 3) LLM 高质量模式（以 DeepSeek 为例）
export LLM_API_KEY="sk-xxxx"
export LLM_BASE_URL="https://api.deepseek.com/v1"
export LLM_MODEL="deepseek-chat"
python seed_copy.py --topic "周末露营便携咖啡" --brand "小熊咖啡机" --push

# 4) 查看所有行业与角色
python seed_copy.py --list

# 5) 预览生成结果（不写文件）
python seed_copy.py --topic "测试" --dry-run
```

## 参数说明

| 参数 | 说明 |
|------|------|
| `--topic` | 话题 |
| `--brand` | 品牌 / 产品 |
| `--scene` | 使用场景 |
| `--keywords` | 关键词（空格分隔） |
| `--industry` | 指定行业（缺省自动识别） |
| `--role` | 指定角色（缺省生成该行业全部角色） |
| `--out` | 输出目录，默认 `output` |
| `--push` | 生成后提交并推送到 GitHub |
| `--remote` / `--branch` | git 远端 / 分支，默认 `origin` / `main` |
| `--list` | 列出所有行业与角色后退出 |
| `--dry-run` | 仅生成并打印到终端，不写文件 |

## 输出

- `output/<slug>_<时间戳>.md`：人可读的文案（含字数校验）
- `output/<slug>_<时间戳>.json`：机器可读，便于二次处理

## 接入 LLM（可选）

项目用 `urllib` 直连 OpenAI 兼容 `/chat/completions`，无需安装任何 SDK。
只需设置三个环境变量即可启用高质量生成：

- `LLM_API_KEY`
- `LLM_BASE_URL`（如 `https://api.deepseek.com/v1`）
- `LLM_MODEL`（如 `deepseek-chat`）

未设置 `LLM_API_KEY` 时自动回退到内置模板，零依赖可跑。

## 推送到 GitHub

确保当前目录已是 git 仓库且配置好远端凭证/SSH，然后加 `--push`：

```bash
python seed_copy.py --topic "..." --push --remote origin --branch main
```

脚本会 `git add` 本次生成的两个文件、`commit`、`push`。

## License

MIT
