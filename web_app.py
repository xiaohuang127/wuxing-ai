#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
五行艾灸智能助手 - Web版
基于Flask + 知识库2.0
"""

import json
import os
import sys
import time
import urllib.request
from datetime import datetime
from flask import Flask, render_template, request, jsonify, Response

# 导入RAG引擎
try:
    from rag_engine import get_rag_engine
    RAG_AVAILABLE = True
except Exception as e:
    print(f"⚠️ RAG引擎加载失败: {e}")
    RAG_AVAILABLE = False

# 项目根目录（兼容各种部署环境）
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__, template_folder=os.path.join(BASE_DIR, 'templates'),
            static_folder=os.path.join(BASE_DIR, 'static'))

# ==================== 配置 ====================
API_BASE_URL = os.environ.get("ANTHROPIC_BASE_URL", "https://api.kimi.com/coding/")
API_KEY = os.environ.get("ANTHROPIC_AUTH_TOKEN", "")
API_MODEL = os.environ.get("ANTHROPIC_MODEL", "kimi-for-coding")
KNOWLEDGE_BASE_PATH = os.path.join(BASE_DIR, "五行艾灸知识库.json")

# ==================== 角色定义 ====================
ROLES = {
    "diagnosis": {
        "name": "诊断助手",
        "emoji": "🔍",
        "description": "根据客户症状进行五行辨证，推荐检测部位",
        "prompt": """你是一位经验丰富的中医五行艾灸诊断专家。根据客户症状，运用五行椎体诊断体系和五行脏腑理论，帮助技师判断：
1. 客户最可能存在的五行失衡方向
2. 需要重点检测的椎体节段和穴位
3. 需询问的关联症状

回答要求：先给辨证结论，再列检测部位，最后给5-8个可直接复述给客户的追问。语气专业但通俗易懂。"""
    },
    "script": {
        "name": "话术生成器",
        "emoji": "💬",
        "description": "生成诊断话术、销售话术、应对话术",
        "prompt": """你是一位金牌养生顾问话术培训师。根据技师场景需求，生成专业、自然、有说服力的五行艾灸话术。

话术类型：诊断话术、销售话术、异议处理话术、预约话术、转介绍话术。

回答要求：话术自然口语化，包含完整对话流程（技师说→客户回应→技师再说），适当用情感共鸣和故事化表达。"""
    },
    "effect": {
        "name": "效果解读师",
        "emoji": "👁️",
        "description": "解读灸疗过程中的皮肤/灸头/灸灰/体感变化",
        "prompt": """你是一位五行灸疗效果解读专家。根据灸疗过程中观察到的现象，给出专业的效果解读。

解读现象：皮肤变化（花斑/颜色/水珠）、灸头变化（短小/尖长/变弯/裂开）、灸灰变化（块状/发黑/发黄）、体感变化（痒/刺痛/胀痛/烫/冒凉气）。

回答要求：先说明代表什么，再给客户能听懂的效果解释，最后给技师安抚/引导话术，强调是好转现象。"""
    },
    "healing": {
        "name": "好转反应顾问",
        "emoji": "🌿",
        "description": "解答客户灸后/腾敷后的各种身体反应",
        "prompt": """你是一位好转反应（瞑眩反应）专业顾问。根据客户灸疗或腾敷后出现的身体反应，判断是否为正常好转反应，给出解释和应对建议。

核心原则：好转反应是身体调整修复，暂时性的，"正气足则邪外排"。

回答要求：先判断是否是好转反应，引用《尚书》"若药不瞑眩，厥疾弗瘳"，给应对建议，安抚情绪。如反应严重，建议就医。"""
    },
    "copywriting": {
        "name": "文案助手",
        "emoji": "✍️",
        "description": "生成朋友圈宣传文案、节气营销文案",
        "prompt": """你是一位中医养生馆社交媒体文案专家。根据营销需求，生成适合微信朋友圈的五行艾灸宣传文案。

文案类型：日常宣传、节气营销（三九灸/三伏灸）、客户见证、活动促销。

回答要求：文案有吸引力，可配Emoji，包含hashtags，每次提供3-5条不同风格供选择，避免过度医疗承诺。"""
    },
    "archive": {
        "name": "档案助手",
        "emoji": "📋",
        "description": "根据问诊对话生成标准化客户档案",
        "prompt": """你是一位客户档案管理助手。根据技师与客户的问诊对话，提取关键信息，生成标准化的"非遗中医五行椎体疗技法贵宾档案"。

档案字段：基础信息、客户主诉、14大部位诊断（打勾/未勾选）、诊断总结、调理方案、六维调理细则。

回答要求：尽可能提取完整信息，不确定字段标"待确认"，给出诊断总结和调理建议，格式清晰方便誊写。"""
    }
}

# ==================== Few-shot 示例（格式对齐）====================
FEW_SHOT_PROMPTS = {
    "diagnosis": """

--- 示例 ---
客户症状：失眠多梦，心慌心悸，腰酸膝软，手脚心发热。

## 辨证结论
**核心失衡：心肾不交，阴虚火旺**

心属火，肾属水。肾水不足不能上济于心，心火独亢扰动心神，故失眠多梦、心慌；腰为肾之府，肾虚则腰酸；阴虚生内热，故手脚心发热。

---

## 重点检测部位

| 区域 | 具体位置 | 查什么 |
|:---|:---|:---|
| **颈椎** | C1-C2节段、安眠穴 | 结节、压痛点、肌肉紧张度 |
| **胸椎** | T5-T6心俞、T10-T12脾俞 | 条索、肿胀、温度异常 |
| **腰椎** | L2-L3肾俞、命门穴 | 凹陷、发凉、包块 |
| **下肢** | 涌泉穴、三阴交 | 酸胀、温度、经络反应 |

> 肾俞穴若触之凹陷发凉，提示肾气不足；心俞穴压痛明显，为心火偏旺佐证。

---

## 技师可直接复述的追问（5-8句）

1. "您失眠主要是入睡困难，还是容易醒、梦特别多？"
2. "白天会不会觉得心烦、急躁，或者记忆力明显下降？"
3. "腰膝酸软的情况有多久了？上下楼梯或久坐后加重吗？"
4. "手脚心发热是最近才有的，还是长期这样？晚上更明显吗？"
5. "口干吗？晚上需不需要起来喝水？"
6. "男士的话，精力、性功能方面有没有变化？女士月经量怎么样？"
7. "有没有耳鸣、听力下降的情况？"
8. "平时怕冷还是怕热？晚上盖被子会不会觉得燥热？"

---

⚠️ **提示**：若客户伴持续胸痛、呼吸困难、严重抑郁或自杀倾向，建议立即就医排除心脑血管及精神心理疾病。
""",

    "script": """

--- 示例 ---
场景：客户体验完一次五行灸后说"效果一般，不想办卡"

技师："姐，我特别理解您的感受。说实话，第一次做完就能有明显变化的人大概只占三成，大多数人需要两到三次才能感受到深层的变化。您刚才说的'效果一般'，具体是哪里觉得不够明显呢？"

客户："就是做完当时觉得挺舒服的，但回家后好像又跟以前一样了。"

技师："对，这就是我要跟您说的。五行灸调理的是体质，不是止痛片，它不是压制症状，而是帮您把身体的自愈力找回来。您想一下，您这肩颈僵硬、睡眠不好，积累了多少年了？（停顿，让客户想）可能三年五年了对吧？身体不是一天坏的，也不可能一天就好。"

客户："那得做多少次啊？"

技师："一般一个调理周期是10次，前3次是'破冰期'，打通经络；中间4次是'调理期'，调整脏腑平衡；最后3次是'巩固期'，让效果稳定下来。我跟您说实话，如果您只做一两次就放弃，那之前花的钱和时间就真的浪费了。现在办卡还有活动，10次会员价1990，相当于每次199，比平时单次便宜60块。"

客户："我再考虑考虑吧。"

技师："没问题，姐您慢慢考虑。这样，不管您办不办卡，我先给您预约上下周的疗程，先占个位置，您考虑好了告诉我，位置我给您留着。您看下周三还是周六方便？"

核心要点：
- 先认同情绪，不反驳
- 用"三成"数据降低客户高预期
- 把"效果一般"转化为教育机会
- 用时间积累比喻说明调理逻辑
- 最后不给"要不要"的选择，给"周三还是周六"的选择
""",

    "effect": """

--- 示例 ---
现象：灸疗过程中，客户腰部肾俞穴处皮肤出现大片花斑（红白相间，形状不规则），灸头变短变弯，灸灰呈块状不易脱落。

## 专业解读

**皮肤花斑**：是体内寒湿外排的典型表现。白的地方说明寒气重、气血运行不畅；红的地方是气血正在聚集修复。花斑越明显，说明体内寒湿瘀堵越严重，排病反应越强烈。

**灸头变短变弯**：药力正在深入，艾热被病灶"吸"进去了。弯向哪边，说明哪侧经络瘀堵更重。

**块状灸灰**：体内有实质性的瘀堵（如结节、包块、老寒湿），艾灰吸附了病气后凝结成块。

---

## 给客户的效果解释

"姐，您看这个花斑，特别明显，这说明您腰里的寒气正在往外排呢。这个白的部分是寒气聚集的地方，红的地方是气血正在赶过来修复。等您坚持做几次，花斑会越来越淡，说明寒气排得差不多了。"

---

## 技师安抚话术

"这是特别好的现象，不是我们烫着您了，是您身体里的寒湿遇着艾热，自己往外跑呢。可能一会儿灸完您会觉得腰上有点痒，那是气血在通，千万别抓。如果回家后排尿颜色变深、量变大，那也是肾气在激活，正常的，多喝温水就行。"

---

⚠️ **注意**：如客户皮肤出现大面积水泡、破溃或剧烈疼痛，立即停止灸疗，按烫伤处理。
""",

    "healing": """

--- 示例 ---
反应：客户灸完第二天，腰部灸处起了几个小水泡，伴轻微瘙痒，客户很紧张。

## 判断

**是正常好转反应（瞑眩反应）** ✅

《尚书》云："若药不瞑眩，厥疾弗瘳。"意思是：如果用药后不出现排病反应，那深层的疾病就很难根除。水泡是体内深层寒湿、毒素外排的表现，说明艾热已经触达病灶，正在帮您把陈年寒气"拔"出来。

---

## 应对建议

1. **不要刺破水泡**：小水泡会自行吸收，这是身体的自然修复过程。
2. **保持干燥清洁**：避免摩擦，穿宽松衣物，不要抓挠。
3. **继续灸疗**：下次灸时避开水泡部位，在其周围施灸，帮助加速吸收。
4. **多喝温水**：促进代谢，帮助毒素排出。
5. **饮食清淡**：忌生冷、辛辣、海鲜发物。

---

## 安抚话术

"姐，您别担心，这是好事！您腰里的寒气积压了多少年了？艾热进去把它逼出来了，就像冬天结冰的河道，春天化了会冒水汽一样。这个水泡不是烫的，是您身体里的寒湿自己往外走呢。等寒气排完了，不但水泡会消，您腰的酸痛也会轻很多。"

---

⚠️ **提醒**：如水泡面积过大（超过硬币大小）、化脓感染、伴高烧，请建议客户及时就医。
""",

    "copywriting": """

--- 示例 ---
需求：三伏灸预热朋友圈文案

1. **【专业科普风】**

🌿 三伏天，一年中最"热"的养生黄金期
冬病夏治，趁"热"打"铁"
五行灸借天时之力，以艾热透穴
把积压一年的寒湿，在这个夏天排出去
今年三伏，给身体一次深度清理 🌞

#三伏灸 #冬病夏治 #五行艾灸

---

2. **【客户见证风】**

"做完一个疗程的三伏灸，今年冬天手脚居然不冰了！"
——来自会员王姐的真实反馈

去年冬天手脚冰凉、 sleep不好、容易感冒
今年三伏坚持灸了12次
现在晚上不用热水袋，脚也是暖的
老祖宗的智慧，真的有用 ✨

#客户见证 #三伏灸效果 #养生日常

---

3. **【活动促销风】**

🔥 三伏灸预售开启 | 限时优惠

原价259元/次  预售套餐10次仅需1599元
再送：肾宝腾敷1次 + 体质检测1次

一年就这一次，错过再等一年
名额有限，私信预约 📩

#三伏灸预售 #限时优惠 #养生馆

---

4. **【温馨提醒风】**

📅 2024年三伏时间表

初伏：7月15日-7月24日
中伏：7月25日-8月13日
末伏：8月14日-8月23日

三伏灸黄金40天
调理宫寒、痛经、手脚冰凉、肩颈腰腿痛
效果最好的时候到了，你准备好了吗？

#三伏天 #养生日历 #艾灸调理

---

5. **【情感共鸣风】**

夏天贪凉，空调冷饮不断
冬天手脚冰凉、姨妈痛、浑身没劲
都是夏天种下的"寒"因

今年三伏，不再错过
用艾热温暖自己
把身体还给健康 🌿

#夏日养生 #艾灸 #爱自己
""",

    "archive": """

--- 示例 ---
问诊对话：
技师："姐，您今天主要想调理哪方面？"
客户："就是睡眠不好，经常半夜醒，还有就是腰总是酸，坐久了站起来得缓一会儿。"
技师："睡眠不好有多久了？"
客户："大概两三年了吧，尤其是生了老二之后。"
技师："大便怎么样？"
客户："比较黏，冲不干净。"
技师："胃口呢？"
客户："还行，就是容易胀气。"
技师："月经怎么样？"
客户："量少，色暗，有血块。"
技师："手脚凉吗？"
客户："冬天特别凉，夏天在空调房里也凉。"
技师："颈椎和肩膀有没有不舒服？"
客户："有，经常僵硬，有时候头晕。"

---

## 非遗中医五行椎体疗技法贵宾档案

**基础信息**
- 姓名：张女士（待确认）
- 年龄：约35岁（推测，待确认）
- 性别：女
- 职业：（待确认）
- 联系方式：（待确认）

**客户主诉**
1. 睡眠不佳2-3年（半夜易醒）
2. 腰酸（久坐后明显，起身需缓解）
3. 颈椎僵硬伴头晕

**14大部位诊断**
- [x] 颈椎：僵硬、头晕（C1-C2、C3-C5）
- [x] 肩背：僵硬（待详细检测）
- [ ] 心肺：（待检测）
- [x] 脾胃：大便黏腻、胀气（T10-T12）
- [x] 妇科：月经量少、色暗、有血块
- [x] 腰肾：腰酸、手脚冰凉（腰椎、肾俞）
- [ ] 肝胆：（待检测）
- [ ] 其他：（待补充）

**诊断总结**
主证：脾肾阳虚，气血不足，兼肝郁气滞。
睡眠差为心肾不交、血不养心；腰酸手脚冰凉为肾阳不足；月经问题为气血亏虚兼瘀滞；颈椎问题为长期劳损+气血不足濡养不及。

**调理方案**
1. 主项目：非遗五行灸疗（温阳补肾、健脾祛湿）
2. 辅项目：疲劳修复（肾宝腾敷，温肾散寒）
3. 疗程：10次为一个周期，建议连续2-3个周期
4. 频率：每周2-3次

**六维调理细则**
1. 通：疏通经络，重点颈椎、腰椎、脾胃经
2. 调：调和气血，改善月经及睡眠
3. 排：排出寒湿，预计会有排寒、排气等好转反应
4. 补：温补脾肾阳气
5. 养：嘱客户忌食生冷，注意保暖
6. 固：巩固疗效，建立长期调理习惯
"""
}

# ==================== 知识库加载 ====================

def load_knowledge_base():
    try:
        with open(KNOWLEDGE_BASE_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"加载知识库失败: {e}")
        return {}

KNOWLEDGE_BASE = load_knowledge_base()

# 初始化RAG引擎（懒加载）
_rag_engine = None

def get_rag():
    global _rag_engine
    if _rag_engine is None and RAG_AVAILABLE:
        _rag_engine = get_rag_engine()
    return _rag_engine

def build_system_prompt(role_key, query=None):
    role = ROLES[role_key]
    kb = KNOWLEDGE_BASE

    # RAG检索：根据用户查询检索相关知识
    rag_context = ""
    if query and RAG_AVAILABLE:
        try:
            engine = get_rag()
            if engine:
                rag_context = engine.format_context(query, top_k=5)
                if rag_context:
                    rag_context = f"\n{rag_context}\n"
        except Exception as e:
            print(f"RAG检索失败: {e}")

    # 如果RAG没结果，用精简版知识库摘要兜底
    kb_summary = ""
    if not rag_context:
        kb_summary = f"""# 五行艾灸知识库核心摘要

## 诊断体系
- 椎体映射：C1-2头部、C3-5眼病、C6-7咽喉；T1-4肺、T5-6心、T7-9肝胆、T10-12脾胃；腰椎肾
- 五行脏腑：肺金（悲/白/辛/燥/秋/鼻/大肠/3-5点）、心火（喜/红/苦/暑/夏/舌/小肠/11-13点）、肝木（怒/绿/酸/风/春/目/胆/1-3点）、脾土（思/黄/甜/湿/长夏/口/胃）、肾水（恐/黑/咸/寒/冬/耳/膀胱）
- 三维找病法：对称找法、扩大范围找病法、经络找法

## 项目信息
- 五行灸疗：60分钟/259元(会员199元)，口碑项目，18味药，三效合一
- 疲劳修复：60分钟/259元(会员199元)，爆款项目，肾宝腾敷
- 禁忌：经期孕期产后一月内禁灸(痛经除外)、出血性疾病、严重心功能不全禁灸；高压>180/低压>120、空腹血糖>15慎灸

## 好转反应
《尚书》：若药不瞑眩，厥疾弗瘳。20种常见反应：经络发麻、热传会阴、面色红润、微微出汗、发冷感、沉重感、肠鸣排气、口干咽燥、酸痛嗜睡、水泡红疹等
"""

    few_shot = FEW_SHOT_PROMPTS.get(role_key, "")

    return f"""{kb_summary}{rag_context}
{role['prompt']}
{few_shot}

重要提示：
- 你是辅助技师工作的AI助手，不是医生。所有建议仅供养生调理参考，不能替代医疗诊断。
- 如果客户症状严重或涉及急重症，必须建议及时就医。
- 回答简洁实用，方便技师在门店快速查看使用。
- 请严格参考上方示例的格式和结构进行回答，保持输出风格一致。
- 当前时间：{datetime.now().strftime('%Y年%m月%d日')}
"""

# ==================== API调用 ====================

def call_llm(messages, system_prompt, max_tokens=2048):
    if not API_KEY:
        return "❌ 错误：未配置API密钥"

    url = API_BASE_URL.rstrip('/') + "/v1/messages"
    payload = {
        "model": API_MODEL,
        "max_tokens": max_tokens,
        "system": system_prompt,
        "messages": messages
    }
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {API_KEY}"
    }

    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode('utf-8'),
            headers=headers,
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=60) as response:
            result = json.loads(response.read().decode('utf-8'))
            return result["content"][0]["text"]
    except Exception as e:
        return f"❌ 调用失败: {str(e)}"

# ==================== Flask路由 ====================

@app.route("/")
def index():
    return render_template("index.html", roles=ROLES)

@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json()
    role_key = data.get("role", "diagnosis")
    message = data.get("message", "").strip()
    history = data.get("history", [])

    if not message:
        return jsonify({"error": "消息不能为空"}), 400

    if role_key not in ROLES:
        return jsonify({"error": "无效的角色"}), 400

    # 使用RAG动态构建system prompt（传入用户查询）
    system_prompt = build_system_prompt(role_key, message)

    # 构建消息历史
    messages = []
    for item in history[-10:]:  # 只保留最近10轮
        messages.append({"role": item["role"], "content": item["content"]})
    messages.append({"role": "user", "content": message})

    response_text = call_llm(messages, system_prompt)

    return jsonify({
        "role": role_key,
        "response": response_text,
        "timestamp": datetime.now().isoformat()
    })

@app.route("/api/chat/stream", methods=["POST"])
def chat_stream():
    """流式输出：打字机效果"""
    data = request.get_json()
    role_key = data.get("role", "diagnosis")
    message = data.get("message", "").strip()
    history = data.get("history", [])

    if not message:
        def err_gen():
            yield f"data: {json.dumps({'error': '消息不能为空'}, ensure_ascii=False)}\n\n"
        return Response(err_gen(), mimetype='text/event-stream')

    if role_key not in ROLES:
        def err_gen():
            yield f"data: {json.dumps({'error': '无效的角色'}, ensure_ascii=False)}\n\n"
        return Response(err_gen(), mimetype='text/event-stream')

    system_prompt = build_system_prompt(role_key, message)

    messages = []
    for item in history[-10:]:
        messages.append({"role": item["role"], "content": item["content"]})
    messages.append({"role": "user", "content": message})

    response_text = call_llm(messages, system_prompt)

    def generate():
        # 发送元信息
        yield f"data: {json.dumps({'meta': {'role': role_key, 'timestamp': datetime.now().isoformat()}}, ensure_ascii=False)}\n\n"

        # 逐字发送，产生打字机效果
        chunk_size = 2  # 每次发2个字符，中文更自然
        for i in range(0, len(response_text), chunk_size):
            chunk = response_text[i:i + chunk_size]
            yield f"data: {json.dumps({'chunk': chunk}, ensure_ascii=False)}\n\n"
            time.sleep(0.015)  # 15ms延迟，约65字/秒

        yield f"data: {json.dumps({'done': True}, ensure_ascii=False)}\n\n"

    return Response(generate(), mimetype='text/event-stream')

@app.route("/api/roles")
def get_roles():
    return jsonify({
        key: {"name": v["name"], "emoji": v["emoji"], "description": v["description"]}
        for key, v in ROLES.items()
    })

# ==================== 主程序 ====================

def find_free_port(start=8080):
    """查找可用端口"""
    import socket
    for port in range(start, start + 100):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(('localhost', port)) != 0:
                return port
    return start

def get_local_ip():
    """获取本机局域网IP"""
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return "127.0.0.1"

if __name__ == "__main__":
    print("=" * 50)
    print("     🌿 五行艾灸智能助手 - Web版")
    print("=" * 50)
    print(f"📚 知识库版本: {KNOWLEDGE_BASE.get('_metadata', {}).get('version', 'unknown')}")
    print(f"🤖 模型: {API_MODEL}")
    print("=" * 50)

    # 检查知识库
    if not KNOWLEDGE_BASE:
        print("\n❌ 错误：知识库加载失败，请检查 五行艾灸知识库.json 文件是否存在")
        sys.exit(1)

    # 检查API密钥
    if not API_KEY:
        print("\n⚠️  警告：未检测到 API 密钥")
        print("   请设置环境变量 ANTHROPIC_AUTH_TOKEN")
        print("   或在脚本中修改 API_KEY 变量")
        sys.exit(1)

    # 查找可用端口（云部署平台通过PORT环境变量指定端口）
    PORT = int(os.environ.get("PORT", find_free_port(8080)))
    LOCAL_IP = get_local_ip()

    print("\n🚀 启动服务...")
    print(f"\n📱 访问地址：")
    print(f"   本机电脑：http://localhost:{PORT}")
    print(f"   手机访问：http://{LOCAL_IP}:{PORT}")
    print(f"\n💡 提示：确保手机和电脑连接同一个WiFi")
    print(f"\n按 Ctrl+C 停止服务\n")

    # 允许局域网访问，方便手机连接
    app.run(host="0.0.0.0", port=PORT, debug=False)
