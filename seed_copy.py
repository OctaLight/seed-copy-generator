# -*- coding: utf-8 -*-
"""
种草文案生成器 CLI
用法示例：
  python seed_copy.py --topic "夏季清爽护肤" --brand "清润" --scene "通勤" --keywords "控油 清爽 不闷痘"
  python seed_copy.py --industry 美妆护肤 --role 成分党专家 --keywords "抗老 精华"
  python seed_copy.py --topic "周末露营咖啡" --brand "便携咖啡机" --push

环境变量（LLM 模式，可选）：
  LLM_API_KEY   你的 API Key（DeepSeek / OpenAI 兼容）
  LLM_BASE_URL  例如 https://api.deepseek.com/v1
  LLM_MODEL     例如 deepseek-chat

不设置 LLM_API_KEY 时自动使用离线模板兜底（仍可产出可用文案）。
"""
import argparse
import json
import os
import subprocess
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import generate, detect_industry  # noqa: E402

MAX_CHARS = 500


def _slugify(text: str) -> str:
    s = "".join(ch if (ch.isalnum() or ch in "-_") else "_" for ch in text)
    return s[:40].strip("_") or "seed"


def _render_md(results, context):
    lines = ["# 种草文案生成结果\n"]
    meta = {k: v for k, v in context.items() if v}
    lines.append(f"> 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}  ")
    lines.append(f"> 输入：{(' / '.join(f'{k}={v}' for k, v in meta.items())) or '自由发挥'}\n")
    lines.append("---\n")
    for i, r in enumerate(results, 1):
        lines.append(f"## {i}. 【{r['industry']}】{r['role']}  （来源：{r['source']}）\n")
        lines.append("### 📕 小红书\n")
        lines.append(f"**标题**：{r['xhs_title']}\n")
        lines.append(f"**正文**：\n{r['xhs_body']}\n")
        tags = " ".join(r['xhs_tags']) if r['xhs_tags'] else ""
        lines.append(f"**标签**：{tags}\n")
        wc = len(r['xhs_body'])
        lines.append(f"_字数：{wc}/{MAX_CHARS}_ {'✅' if wc <= MAX_CHARS else '⚠️超限'}\n")
        lines.append("### 💬 朋友圈\n")
        lines.append(f"{r['wechat_body']}\n")
        wc2 = len(r['wechat_body'])
        lines.append(f"_字数：{wc2}/{MAX_CHARS}_ {'✅' if wc2 <= MAX_CHARS else '⚠️超限'}\n")
        lines.append("---\n")
    return "\n".join(lines)


def _git_push(repo_dir, remote, branch, files, msg):
    """git add + commit + push。需本地已配置好凭证/SSH。"""
    try:
        subprocess.run(["git", "-C", repo_dir, "add", *files], check=True)
        # 若无可提交改动则跳过
        status = subprocess.run(
            ["git", "-C", repo_dir, "status", "--porcelain"],
            capture_output=True, text=True)
        if not status.stdout.strip():
            return "nothing to commit"
        subprocess.run(["git", "-C", repo_dir, "commit", "-m", msg], check=True)
        if remote:
            subprocess.run(["git", "-C", repo_dir, "push", remote, branch], check=True)
        return "committed" + (f" & pushed to {remote}/{branch}" if remote else "")
    except subprocess.CalledProcessError as e:
        return f"git error: {e}"


def main():
    p = argparse.ArgumentParser(description="种草文案生成器：按行业角色产出小红书/朋友圈文案")
    p.add_argument("--topic", help="话题")
    p.add_argument("--brand", help="品牌/产品")
    p.add_argument("--scene", help="使用场景")
    p.add_argument("--keywords", help="关键词（空格分隔）")
    p.add_argument("--industry", help="指定行业（不填则自动识别）")
    p.add_argument("--role", help="指定角色（不填则生成该行业全部角色）")
    p.add_argument("--out", default="output", help="输出目录，默认 output")
    p.add_argument("--push", action="store_true", help="生成后 git 提交并推送")
    p.add_argument("--remote", default="origin", help="git remote 名，默认 origin")
    p.add_argument("--branch", default="main", help="git 分支，默认 main")
    args = p.parse_args()

    context = {
        "brand": args.brand or "",
        "scene": args.scene or "",
        "topic": args.topic or "",
        "keywords": args.keywords or "",
    }

    api_key = os.getenv("LLM_API_KEY")
    if not api_key:
        print("[提示] 未检测到 LLM_API_KEY，使用离线模板兜底；"
              "设置环境变量可启用 LLM 高质量生成。", file=sys.stderr)

    results = generate(
        context,
        industry=args.industry,
        role=args.role,
        api_key=api_key,
        base_url=os.getenv("LLM_BASE_URL"),
        model=os.getenv("LLM_MODEL"),
    )

    # 输出
    os.makedirs(args.out, exist_ok=True)
    slug = _slugify(args.topic or args.brand or args.keywords or "seed")
    ts = datetime.now().strftime("%Y%m%d_%H%M")
    md_path = os.path.join(args.out, f"{slug}_{ts}.md")
    json_path = os.path.join(args.out, f"{slug}_{ts}.json")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(_render_md(results, context))
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(f"✅ 已生成 {len(results)} 条文案")
    print(f"   Markdown: {md_path}")
    print(f"   JSON:     {json_path}")

    # 推送
    if args.push:
        repo_dir = os.path.dirname(os.path.abspath(__file__))
        msg = f"chore: 种草文案 {slug} ({len(results)}条)"
        res = _git_push(repo_dir, args.remote, args.branch, [md_path, json_path], msg)
        print(f"   Git: {res}")


if __name__ == "__main__":
    main()
