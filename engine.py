# -*- coding: utf-8 -*-
"""
种草文案生成引擎
- 行业 -> 角色（人设）库
- 小红书 / 朋友圈 种草机制
- LLM 生成（OpenAI 兼容接口，支持 DeepSeek 等；无需装 SDK，用 urllib）
- 离线模板兜底
- 正文严格 <= 500 字符
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request
from typing import Optional

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure") and _stream.encoding and _stream.encoding.lower() != "utf-8":
        _stream.reconfigure(encoding="utf-8")

# ============================================================
# 1. 行业 -> 角色（人设）库
#    每个角色含：tone 语气、hook 开头方式、trust 信任背书方式、emoji 偏好
# ============================================================
INDUSTRIES = {
    "美妆护肤": {
        "keywords": ["护肤", "美妆", "化妆", "精华", "面霜", "口红", "成分", "抗老",
                      "祛痘", "防晒", "控油", "清爽", "不闷痘", "补水", "敏感肌", "底妆"],
        "roles": {
            "成分党专家": {
                "tone": "理性、专业，爱聊成分浓度与机理，用数据和文献背书，不煽动",
                "hook": "用成分/浓度/机理抛专业问题开场",
                "trust": "引用成分作用原理、配比、临床结论",
                "perspective": "从成分浓度、作用机理、配比科学角度分析产品功效与安全性",
                "emoji": "🔬🧪💡",
            },
            "素人真实测评": {
                "tone": "第一人称亲测、口语、真实，不完美但可信，像闺蜜安利",
                "hook": "从自身踩坑/真实使用场景切入",
                "trust": "晒空瓶、使用前后对比、使用周期",
                "perspective": "从真实使用感受、空瓶记录、前后对比角度分享亲测体验",
                "emoji": "🙋‍♀️✨😭",
            },
            "专业化妆师": {
                "tone": "专业技巧向，给可操作的上妆/搭配建议，权威感",
                "hook": "用一个常见化妆误区或技巧开场",
                "trust": "多年从业经验、客户案例",
                "perspective": "从上妆技巧、产品搭配、妆效呈现角度给出专业操作建议",
                "emoji": "💄🎨👩‍🎤",
            },
        },
    },
    "美食探店": {
        "keywords": ["美食", "探店", "餐厅", "好吃", "打卡", "咖啡", "奶茶", "烘焙",
                      "做饭", "菜谱", "外卖", "夜宵", "甜品", "火锅"],
        "roles": {
            "探店达人": {
                "tone": "氛围感强，重环境与招牌菜画面，带点小资情调",
                "hook": "用一个让人流口水的画面或反差开场",
                "trust": "实拍菜品、人均消费、翻台/排队实况",
                "perspective": "从环境氛围、招牌菜品、人均性价比角度点评餐厅体验",
                "emoji": "🍜📍🤤",
            },
            "居家做饭党": {
                "tone": "家常、好上手，强调简单零失败，像教邻居做菜",
                "hook": "从‘今天不想点外卖’之类生活场景切入",
                "trust": "步骤图、成本控制、家人反馈",
                "perspective": "从做法步骤、零失败技巧、成本控制角度教学家常做法",
                "emoji": "🍳👩‍🍳💰",
            },
        },
    },
    "母婴育儿": {
        "keywords": ["母婴", "宝宝", "育儿", "辅食", "纸尿裤", "哄睡", "早教", "孕妈",
                      "玩具", "童装", "奶粉"],
        "roles": {
            "新手妈妈": {
                "tone": "真实带娃血泪史，共情强，不端着",
                "hook": "从熬夜/崩溃/踩坑的真实瞬间开场",
                "trust": "亲测好用、回购次数、娃的接受度",
                "perspective": "从带娃真实体验、娃的接受度、回购次数角度分享母婴用品选择",
                "emoji": "🍼😴❤️",
            },
            "育儿专家": {
                "tone": "专业、温和、有依据，给科学建议",
                "hook": "用一个发育/养育误区开场",
                "trust": "儿科/早教理论、研究结论",
                "perspective": "从儿童发育规律、科学养育、安全标准角度给出专业育儿建议",
                "emoji": "📚👶🩺",
            },
        },
    },
    "数码3C": {
        "keywords": ["数码", "手机", "电脑", "耳机", "相机", "平板", "键盘", "显卡",
                      "充电", "续航", "性能", "游戏", "智能"],
        "roles": {
            "极客玩家": {
                "tone": "参数党、硬核，爱跑分和折腾，直男幽默",
                "hook": "用一项炸裂参数或对比开场",
                "trust": "跑分、实测数据、拆解",
                "perspective": "从参数跑分、拆解实测、性能极限角度硬核评测数码产品",
                "emoji": "⚡🛠️📊",
            },
            "数码测评博主": {
                "tone": "中立客观，优缺点都讲，帮人做购买决策",
                "hook": "从‘值不值得买’的疑问开场",
                "trust": "横评、长期使用、适合人群",
                "perspective": "从横评对比、长期体验、适合人群角度分析数码产品购买决策",
                "emoji": "📱🔍💬",
            },
        },
    },
    "时尚穿搭": {
        "keywords": ["穿搭", "OOTD", "衣服", "显瘦", "搭配", "风格", "微胖", "小个子",
                      "通勤", "约会", "卫衣", "裙子"],
        "roles": {
            "穿搭博主": {
                "tone": "审美在线，给可直接抄的作业，氛围感",
                "hook": "用‘一套搞定约会/通勤’式场景开场",
                "trust": "实穿图、单品链接思路、回头率",
                "perspective": "从配色搭配、单品组合、氛围感营造角度给出穿搭方案",
                "emoji": "👗🧥✨",
            },
            "微胖穿搭顾问": {
                "tone": "懂身材焦虑，给显瘦遮肉的实用方案，共情",
                "hook": "从‘微胖怎么穿不显壮’痛点开场",
                "trust": "真实身材试穿、版型解说",
                "perspective": "从显瘦遮肉、版型选择、身材修饰角度给微胖穿搭建议",
                "emoji": "👚💃🙆‍♀️",
            },
        },
    },
    "家居好物": {
        "keywords": ["家居", "收纳", "好物", "家具", "装修", "租房", "神器", "清洁",
                      "卧室", "厨房", "懒人"],
        "roles": {
            "居家收纳控": {
                "tone": "强迫症式整洁，重方法和性价比",
                "hook": "从‘家里乱到崩溃’开场",
                "trust": "前后对比图、用了多久、是否掉坑",
                "perspective": "从收纳方法、空间利用、性价比角度分享家居收纳方案",
                "emoji": "🧺🏠📦",
            },
            "装修设计师": {
                "tone": "专业审美，讲空间与动线，给避坑建议",
                "hook": "用一个常见装修翻车点开场",
                "trust": "案例、材质/施工知识",
                "perspective": "从空间动线、材质工艺、审美搭配角度对家居物品给出设计建议",
                "emoji": "🛋️📐🪑",
            },
        },
    },
    "旅行": {
        "keywords": ["旅行", "旅游", "攻略", "打卡", "路线", "民宿", "机票", "citywalk",
                      "露营", "周末", "徒步"],
        "roles": {
            "旅行up主": {
                "tone": "画面感强，重 itinerary 与出片点",
                "hook": "用‘三天两夜这样玩’式开场",
                "trust": "实拍、花费明细、避坑",
                "perspective": "从行程规划、出片机位、花费明细角度做旅行攻略",
                "emoji": "🏔️🗺️📸",
            },
            "穷游达人": {
                "tone": "省钱又好玩，学生党友好",
                "hook": "从‘人均xxx玩转’开场",
                "trust": "真实账单、交通窍门",
                "perspective": "从省钱交通、平价住宿、高性价比玩法角度分享穷游方案",
                "emoji": "🎒💸🌅",
            },
        },
    },
    "健身健康": {
        "keywords": ["健身", "减脂", "增肌", "跑步", "瑜伽", "塑形", "体重", "运动",
                      "体态", "健康"],
        "roles": {
            "健身教练": {
                "tone": "专业、鼓励、给可执行计划",
                "hook": "用一个训练误区开场",
                "trust": "学员案例、动作要领",
                "perspective": "从动作要领、训练计划、常见误区角度给出专业健身指导",
                "emoji": "💪🏋️‍♀️🔥",
            },
            "减脂亲历者": {
                "tone": "真实蜕变史，共情平台期焦虑",
                "hook": "从‘我也曾减不下来’开场",
                "trust": "前后对比、饮食记录",
                "perspective": "从饮食记录、平台期突破、前后对比角度分享减脂亲历经验",
                "emoji": "🥗⚖️🌟",
            },
        },
    },
    "职场效率": {
        "keywords": ["职场", "效率", "工具", "办公", "副业", "简历", "面试", "沟通",
                      "笔记", "时间管理"],
        "roles": {
            "职场老鸟": {
                "tone": "经验向、接地气、带点通透",
                "hook": "从‘踩过的坑’或‘早知道就好了’开场",
                "trust": "真实职场经历、结果",
                "perspective": "从职场经验、沟通技巧、避坑指南角度分享职场生存建议",
                "emoji": "💼📈🤝",
            },
            "效率工具控": {
                "tone": "极客效率向，爱安利神器与工作流",
                "hook": "从‘每天省下2小时’开场",
                "trust": "实测工作流、节省时长",
                "perspective": "从工作流搭建、工具实测、省时效果角度安利效率工具方案",
                "emoji": "⚙️🗂️🚀",
            },
        },
    },
    "知识自我提升": {
        "keywords": ["自律", "成长", "读书", "学习", "认知", "副业", "复利", "习惯",
                      "思维", "干货"],
        "roles": {
            "自律博主": {
                "tone": "温和激励，重方法与坚持",
                "hook": "从‘坚持xx天后’开场",
                "trust": "自己的打卡记录、变化",
                "perspective": "从习惯养成、坚持方法、打卡记录角度分享自律成长经验",
                "emoji": "🌱📖☀️",
            },
            "行业观察者": {
                "tone": "犀利洞察，给认知框架",
                "hook": "用一个反直觉观点开场",
                "trust": "数据/案例/逻辑推演",
                "perspective": "从认知框架、行业趋势、逻辑推演角度分析自我提升方向",
                "emoji": "🔭💡🧠",
            },
        },
    },
}

GENERIC_ROLE = {
    "真实用户": {
        "tone": "第一人称真实分享，像朋友安利，不硬广",
        "hook": "从自身使用场景切入",
        "trust": "亲测有效、使用感受",
        "perspective": "从真实使用场景、个人感受、实用建议角度分享好物体验",
        "emoji": "✨👍💬",
    }
}

# 平台种草机制（写入 system prompt）
PLATFORM_GUIDE = {
    "小红书": (
        "小红书爆款结构：①标题要有爆款感（数字/疑问/反差/情绪），15字内抓住眼球；"
        "②正文用emoji分段：痛点共鸣 → 亲测体验 → 核心种草点 → 信任背书 → 互动引导；"
        "③口语化、有画面感、像真人分享；④结尾加 3-5 个 #话题标签。"
        "正文（不含标题与标签）控制在 500 字符以内。"
    ),
    "朋友圈": (
        "朋友圈结构：①第一人称口语，像发给朋友看，真实松弛不硬广；"
        "②1-3 句点出价值与真实感受，可带一个轻互动（求同款/约饭/求意见）；"
        "③不用或最多 1 个标签；④比小红书更短更生活化，正文控制在 200 字符左右、不超过 500。"
    ),
}


# ============================================================
# 2. 行业识别
# ============================================================
def detect_industry(text: str) -> str:
    best, score = "通用好物", 0
    for ind, meta in INDUSTRIES.items():
        s = sum(1 for k in meta["keywords"] if k in text)
        if s > score:
            best, score = ind, s
    return best


def list_industries() -> dict:
    """返回 {行业: [角色名, ...]}，供 CLI --list 使用。"""
    result = {}
    for ind, meta in INDUSTRIES.items():
        result[ind] = list(meta["roles"].keys())
    result["通用好物"] = list(GENERIC_ROLE.keys())
    return result


def get_roles(industry: str, role: Optional[str] = None):
    """返回 [(role_name, role_meta), ...]"""
    if industry == "通用好物" or industry not in INDUSTRIES:
        if role and role in GENERIC_ROLE:
            return [(role, GENERIC_ROLE[role])]
        return list(GENERIC_ROLE.items())
    roles = INDUSTRIES[industry]["roles"]
    if role and role in roles:
        return [(role, roles[role])]
    return list(roles.items())


# ============================================================
# 3. 字数控制
# ============================================================
def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    # 在句子边界截断
    for sep in ["。", "!", "！", "?", "？", "\n"]:
        idx = text.rfind(sep, 0, limit)
        if idx > limit * 0.6:
            return text[:idx + 1].strip()
    return text[:limit].strip()


# ============================================================
# 4. LLM 生成（OpenAI 兼容）
# ============================================================
def _build_system_prompt(role_name: str, role_meta: dict, industry: str) -> str:
    return (
        f"你就是「{role_name}」本人，以第一人称发帖人的身份撰写种草文案。\n"
        f"你的身份：{industry}行业的{role_name}\n"
        f"你的专业视角：{role_meta.get('perspective', '从自身专业角度给出描述和建议')}\n"
        f"你的语气：{role_meta['tone']}\n"
        f"你的开头方式：{role_meta['hook']}\n"
        f"你的信任背书：{role_meta['trust']}\n"
        f"常用emoji：{role_meta['emoji']}\n\n"
        f"核心要求：\n"
        f"1. 全程以「我」的口吻说话，你就是这个角色本人在发帖；\n"
        f"2. 内容必须体现你的角色身份与专业视角——用你的专业知识/经验对产品给出"
        f"具体的描述、分析和建议，而不是通用营销话术；\n"
        f"3. 例如设计师要从空间动线、材质工艺、审美搭配角度评价家居物品，"
        f"成分专家要从成分浓度、作用机理角度分析护肤品；\n"
        f"4. 要给出可操作的建议或专业判断，让读者感受到「这是专业人士在分享」。\n\n"
        f"你必须同时产出「小红书」和「朋友圈」两个版本。\n"
        f"小红书机制：{PLATFORM_GUIDE['小红书']}\n"
        f"朋友圈机制：{PLATFORM_GUIDE['朋友圈']}\n\n"
        f"只输出 JSON，格式严格如下（不要任何额外说明）：\n"
        f'{{"xhs_title":"", "xhs_body":"", "xhs_tags":["","",""], '
        f'"wechat_body":""}}\n'
        f"注意：xhs_body 与 wechat_body 均不得超过 500 字符。"
    )


def _build_user_prompt(context: dict) -> str:
    parts = []
    if context.get("brand"):
        parts.append(f"品牌/产品：{context['brand']}")
    if context.get("scene"):
        parts.append(f"使用场景：{context['scene']}")
    if context.get("topic"):
        parts.append(f"话题：{context['topic']}")
    if context.get("keywords"):
        parts.append(f"关键词：{context['keywords']}")
    brief = "\n".join(parts) if parts else "（自由发挥，围绕种草好物撰写）"
    return (
        f"请以你的角色身份，根据以下信息撰写种草文案：\n{brief}\n\n"
        f"要求：\n"
        f"- 以「我」的第一人称发帖，体现你的角色身份与专业视角；\n"
        f"- 用你的专业知识/经验对产品给出具体描述、分析和建议；"
        f"- 小红书要有爆款标题+分段正文+话题标签；朋友圈要口语真实；"
        f"- 两个版本正文均不超过 500 字符。"
    )


def _llm_chat(system: str, user: str, api_key: str, base_url: str, model: str) -> str:
    url = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.9,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    def _post(use_json_format: bool):
        body = json.dumps({**payload, "response_format": {"type": "json_object"}}).encode("utf-8") \
            if use_json_format else json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=body, headers=headers)
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.loads(r.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"]

    try:
        return _post(use_json_format=True)
    except urllib.error.HTTPError as e:
        if e.code == 400:
            return _post(use_json_format=False)
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"LLM 接口返回 HTTP {e.code}：{body[:200]}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"LLM 接口连接失败：{e.reason}") from e


def _extract_json(text: str) -> dict:
    try:
        return json.loads(text)
    except Exception:
        m = re.search(r"\{.*\}", text, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(0))
            except Exception:
                return {}
    return {}


# ============================================================
# 5. 离线模板兜底
# ============================================================
def _role_style(role_name: str) -> str:
    """按角色名归为三类文案风格，使离线模板更自然。"""
    if any(k in role_name for k in ["专家", "教练", "设计师", "观察者", "老鸟", "控", "极客"]):
        return "expert"
    if any(k in role_name for k in ["素人", "妈妈", "亲历", "自律", "真实", "做饭"]):
        return "real"
    return "vibe"


def _split_kw(kw: str) -> list:
    return [k for k in re.split(r"[\s,，、]+", kw) if k]


def _template_generate(role_name: str, role_meta: dict, industry: str, context: dict) -> dict:
    kw_raw = context.get("keywords") or context.get("topic") or "好物"
    kws = _split_kw(kw_raw)
    kw_main = kws[0] if kws else "好物"
    kw_all = "、".join(kws) if kws else "好物"
    brand = context.get("brand") or "这款"
    scene = context.get("scene") or "日常使用"
    emo = role_meta["emoji"]
    perspective = role_meta.get("perspective", "从真实使用角度分享体验")
    style = _role_style(role_name)

    if style == "expert":
        intro = f"我是{role_name}，{perspective}。"
        verdict = f"从专业角度审完，{brand}在{kw_main}上确实站得住脚"
        advice = (f"💡 给大家几点专业建议：①{kw_main}要重点关注核心指标；"
                  f"②{scene}场景下优先考虑适配性；③搭配使用效果更佳。")
        wechat_tone = "从专业角度说句客观的话"
    elif style == "real":
        intro = f"作为{role_name}，{perspective}。"
        verdict = f"亲测{brand}一阵子，{kw_main}这块体感是实打实的好"
        advice = (f"💡 给同样纠结的朋友几点建议：①{kw_main}要结合自身情况选；"
                  f"②{scene}用下来确实顺手；③别盲目跟风，适合自己的才重要。")
        wechat_tone = "掏心窝子安利"
    else:
        intro = f"{role_name}上线～{perspective}。"
        verdict = f"用了{brand}之后，{kw_main}直接拉满"
        advice = (f"💡 几个小tips：①{kw_main}建议这样用更出彩；"
                  f"②{scene}场景下体验感最佳；③搭配同系列效果翻倍。")
        wechat_tone = "真心觉得"

    xhs_title = f"{emo} {role_name}视角｜{brand}{kw_main}到底怎么样"
    xhs_body = (
        f"{emo} {intro}\n"
        f"📌 关于{brand}，{kw_all}这几个点是我最看重的。\n"
        f"✅ {verdict}，{scene}用它确实顺手。\n"
        f"{advice}\n"
        f"👉 想深入了解的评论区聊，下期展开讲～"
    )
    tag_set = [f"#{industry}", f"#{kw_main}", "#好物分享", "#种草", "#亲测"]
    if context.get("brand"):
        tag_set.insert(1, f"#{context['brand']}")
    xhs_tags = tag_set
    wechat_body = (
        f"{emo} {intro}{wechat_tone}：{brand}的{kw_main}这块挺能打，"
        f"{scene}用下来确实顺手，安利给同样纠结的朋友～"
    )
    xhs_body = _truncate(xhs_body, 500)
    wechat_body = _truncate(wechat_body, 500)
    return {
        "xhs_title": xhs_title,
        "xhs_body": xhs_body,
        "xhs_tags": xhs_tags,
        "wechat_body": wechat_body,
    }


# ============================================================
# 6. 主入口
# ============================================================
def generate(context: dict, industry: Optional[str] = None, role: Optional[str] = None,
             api_key: Optional[str] = None, base_url: Optional[str] = None,
             model: Optional[str] = None) -> list:
    """
    context: {brand, scene, topic, keywords}
    返回 list of {industry, role, xhs_title, xhs_body, xhs_tags, wechat_body, source}
    """
    text_blob = " ".join(str(v) for v in context.values() if v)
    ind = industry or detect_industry(text_blob)
    roles = get_roles(ind, role)

    use_llm = bool(api_key)
    if use_llm:
        base_url = base_url or os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
        model = model or os.getenv("LLM_MODEL", "gpt-4o-mini")

    results = []
    for rname, rmeta in roles:
        if use_llm:
            try:
                sys_p = _build_system_prompt(rname, rmeta, ind)
                usr_p = _build_user_prompt(context)
                raw = _llm_chat(sys_p, usr_p, api_key, base_url, model)
                data = _extract_json(raw)
                rec = {
                    "xhs_title": data.get("xhs_title", ""),
                    "xhs_body": _truncate(data.get("xhs_body", ""), 500),
                    "xhs_tags": data.get("xhs_tags", []),
                    "wechat_body": _truncate(data.get("wechat_body", ""), 500),
                    "source": "llm",
                }
            except Exception as e:
                rec = _template_generate(rname, rmeta, ind, context)
                rec["source"] = f"template(fallback:{e})"
        else:
            rec = _template_generate(rname, rmeta, ind, context)
            rec["source"] = "template"
        rec["industry"] = ind
        rec["role"] = rname
        results.append(rec)
    return results


if __name__ == "__main__":
    ctx = {
        "brand": "清润",
        "scene": "通勤",
        "topic": "夏季清爽护肤",
        "keywords": "控油 清爽 不闷痘",
    }
    out = generate(ctx, api_key=os.getenv("LLM_API_KEY"))
    print(json.dumps(out, ensure_ascii=False, indent=2))
