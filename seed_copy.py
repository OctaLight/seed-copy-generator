# -*- coding: utf-8 -*-
"""
种草文案生成器 CLI
用法示例：
  python seed_copy.py --topic "夏季清爽护肤" --brand "清润" --scene "通勤" --keywords "控油 清爽 不闷痘"
  python seed_copy.py --industry 美妆护肤 --role 成分党专家 --keywords "抗老 精华"
  python seed_copy.py --topic "周末露营咖啡" --brand "便携咖啡机" --push
  python seed_copy.py --list
  python seed_copy.py --topic "测试" --dry-run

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

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure") and _stream.encoding and _stream.encoding.lower() != "utf-8":
        _stream.reconfigure(encoding="utf-8")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import generate, list_industries  # noqa: E402

MAX_CHARS = 500


def _slugify(text: str) -> str:
    s = "".join(ch if (ch.isalnum() or ch in "-_") else "_" for ch in text)
    return s[:40].strip("_") or "seed"


def _render_md(results: list, context: dict) -> str:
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


def _git_push(repo_dir: str, remote: str, branch: str, files: list, msg: str) -> str:
    """git add + commit + push。需本地已配置好凭证/SSH。"""
    def _run(cmd):
        return subprocess.run(
            ["git", "-C", repo_dir, *cmd],
            capture_output=True, text=True,
        )

    r = _run(["add", *files])
    if r.returncode != 0:
        return f"git add 失败：{r.stderr.strip() or r.stdout.strip()}"

    status = _run(["status", "--porcelain"])
    if not status.stdout.strip():
        return "nothing to commit"

    r = _run(["commit", "-m", msg])
    if r.returncode != 0:
        return f"git commit 失败：{r.stderr.strip() or r.stdout.strip()}"

    if remote:
        r = _run(["push", remote, branch])
        if r.returncode != 0:
            return f"git push 失败：{r.stderr.strip() or r.stdout.strip()}"
        return f"committed & pushed to {remote}/{branch}"
    return "committed"


def _print_industries():
    industries = list_industries()
    print("可用行业及角色：")
    for ind, roles in industries.items():
        print(f"  {ind}：{' / '.join(roles)}")


def _validate(industry, role):
    industries = list_industries()
    if industry and industry not in industries:
        print(f"[警告] 行业「{industry}」不存在，将自动识别。可选："
              f"{'、'.join(industries.keys())}", file=sys.stderr)
        return None
    if industry and role:
        roles = industries.get(industry, [])
        if role not in roles:
            print(f"[警告] 行业「{industry}」下无角色「{role}」，"
                  f"将生成该行业全部角色。可选：{'、'.join(roles)}", file=sys.stderr)
            return None
    return industry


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
    p.add_argument("--list", action="store_true", help="列出所有行业与角色后退出")
    p.add_argument("--dry-run", action="store_true", help="仅生成并打印到终端，不写文件")
    args = p.parse_args()

    if args.list:
        _print_industries()
        return

    context = {
        "brand": args.brand or "",
        "scene": args.scene or "",
        "topic": args.topic or "",
        "keywords": args.keywords or "",
    }

    industry = _validate(args.industry, args.role)

    api_key = os.getenv("LLM_API_KEY")
    if not api_key:
        print("[提示] 未检测到 LLM_API_KEY，使用离线模板兜底；"
              "设置环境变量可启用 LLM 高质量生成。", file=sys.stderr)

    results = generate(
        context,
        industry=industry,
        role=args.role,
        api_key=api_key,
        base_url=os.getenv("LLM_BASE_URL"),
        model=os.getenv("LLM_MODEL"),
    )

    if args.dry_run:
        print(_render_md(results, context))
        return

    os.makedirs(args.out, exist_ok=True)
    slug = _slugify(args.topic or args.brand or args.keywords or "seed")
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    md_path = os.path.join(args.out, f"{slug}_{ts}.md")
    json_path = os.path.join(args.out, f"{slug}_{ts}.json")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(_render_md(results, context))
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(f"✅ 已生成 {len(results)} 条文案")
    print(f"   Markdown: {md_path}")
    print(f"   JSON:     {json_path}")

    if args.push:
        repo_dir = os.path.dirname(os.path.abspath(__file__))
        msg = f"chore: 种草文案 {slug} ({len(results)}条)"
        res = _git_push(repo_dir, args.remote, args.branch, [md_path, json_path], msg)
        print(f"   Git: {res}")


if __name__ == "__main__":
    main()
