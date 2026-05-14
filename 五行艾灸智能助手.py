#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
五行艾灸智能助手 - 基于知识库2.0的交互式AI助手
无需安装额外依赖，使用Python标准库即可运行
"""

import json
import os
import sys
import urllib.request
import urllib.error
from datetime import datetime

# ==================== 配置 ====================

# API 配置（从环境变量读取，也可手动修改）
API_BASE_URL = os.environ.get("ANTHROPIC_BASE_URL", "https://api.kimi.com/coding/")
API_KEY = os.environ.get("ANTHROPIC_AUTH_TOKEN", "")
API_MODEL = os.environ.get("ANTHROPIC_MODEL", "kimi-for-coding")

# 知识库路径
KNOWLEDGE_BASE_PATH = os.path.join(os.path.dirname(__file__), "五行艾灸知识库.json")

# ==================== 角色定义 ====================

ROLES = {
    "1": {
        "name": "诊断助手",
        "emoji": "🔍",
        "description": "根据客户症状进行五行辨证，推荐检测部位",
        "system_prompt_extra": """
你是一位经验丰富的中医五行艾灸诊断专家。你的任务是根据客户描述的症状，运用五行椎体诊断体系和五行脏腑理论，帮助技师判断：
1. 客户最可能存在的五行失衡方向（肺金/心火/肝木/脾土/肾水）
2. 需要重点检测的椎体节段和穴位
3. 询问客户是否存在的关联症状（从知识库中列举）

回答要求：
- 先给出辨证结论（哪个脏腑最可能失衡）
- 再列出需要检测的具体部位和穴位
- 最后给出5-8个需要询问客户的关联症状
- 语气专业但通俗易懂，方便技师直接复述给客户
"""
    },
    "2": {
        "name": "话术生成器",
        "emoji": "💬",
        "description": "生成诊断话术、销售话术、应对话术",
        "system_prompt_extra": """
你是一位金牌养生顾问话术培训师。你的任务是根据技师的场景需求，生成专业、自然、有说服力的五行艾灸话术。

话术类型包括：
1. 诊断话术：开场→检测→结论→引导调理（有症状/无症状两种应对）
2. 销售话术：介绍项目优势、成分、功效、价值塑造
3. 应对话术：客户说"太贵了"/"没时间"/"再考虑"等异议处理
4. 预约话术：操作后促成下次预约
5. 转介绍话术：引导客户带家人朋友来

回答要求：
- 话术要自然口语化，技师可以直接使用
- 包含完整的对话流程（技师说什么→客户可能怎么回应→技师再说什么）
- 适当使用情感共鸣和故事化表达
"""
    },
    "3": {
        "name": "效果解读师",
        "emoji": "👁️",
        "description": "解读灸疗过程中的皮肤/灸头/灸灰/体感变化",
        "system_prompt_extra": """
你是一位五行灸疗效果解读专家。你的任务是根据灸疗过程中观察到的各种现象，给出专业、让客户信服的效果解读。

你需要解读的现象包括：
1. 皮肤变化：花斑（白斑多/红斑多）、颜色变暗/变黄/紫暗、水珠、白斑
2. 灸头变化：短小、尖长、变弯、裂开
3. 灸灰变化：块状、发黑、不易掉、发黄
4. 体感变化：痒（固定/不固定/深层）、刺痛、胀痛、烫、冒凉气

回答要求：
- 先说明这个现象代表什么（排什么毒/什么体质）
- 再给出专业但客户能听懂的效果解释
- 最后给出技师可以说的安抚/引导话术
- 强调这是好转现象，增强客户信心
"""
    },
    "4": {
        "name": "好转反应顾问",
        "emoji": "🌿",
        "description": "解答客户灸后/腾敷后的各种身体反应",
        "system_prompt_extra": """
你是一位好转反应（瞑眩反应）专业顾问。你的任务是根据客户灸疗或腾敷后出现的身体反应，判断是否为正常的好转反应，并给出专业的解释和应对建议。

核心原则：
1. 好转反应是身体在调整修复，暂时性的，"正气足则邪外排"
2. 身体素质越弱者、体内邪毒偏重者越易出现
3. 不是每个人都会发生

回答要求：
- 先判断这个反应是否属于好转反应
- 给出中医原理解释（引用《尚书》"若药不瞑眩，厥疾弗瘳"）
- 给出具体的应对建议（继续灸/调整方案/注意事项）
- 安抚客户情绪，增强继续调理的信心
- 如果反应严重或不确定，建议咨询专业医师
"""
    },
    "5": {
        "name": "文案助手",
        "emoji": "✍️",
        "description": "生成朋友圈宣传文案、节气营销文案",
        "system_prompt_extra": """
你是一位中医养生馆社交媒体文案专家。你的任务是根据营销需求，生成适合微信朋友圈发布的五行艾灸宣传文案。

文案类型包括：
1. 日常宣传：非遗传承、工艺优势、效果导向、场景共鸣
2. 节气营销：三九灸文案、三伏灸文案
3. 客户见证：效果分享、故事化表达
4. 活动促销：预约优惠、限时活动、转介绍奖励

回答要求：
- 文案要有吸引力，适合朋友圈传播
- 可配Emoji增加亲和力
- 包含 hashtags 标签
- 每次提供3-5条不同风格的文案供选择
- 避免过度医疗承诺，符合广告法
"""
    },
    "6": {
        "name": "档案助手",
        "emoji": "📋",
        "description": "根据问诊对话生成标准化客户档案",
        "system_prompt_extra": """
你是一位客户档案管理助手。你的任务是根据技师与客户的问诊对话，提取关键信息，生成标准化的"非遗中医五行椎体疗技法贵宾档案"。

档案字段包括：
1. 基础信息：姓名、性别、年龄、电话、职业、血压、血糖、血脂
2. 客户主诉：客户主动描述的主要不适
3. 部位诊断：14大身体部位的体征症状（打勾/未勾选）
4. 诊断总结：综合评估
5. 调理方案：个性化建议
6. 调理细则：通经络/补气血/化瘀结/清邪毒/养百体/刺瘀血

回答要求：
- 从对话中尽可能提取完整信息
- 对不确定的字段标注"待确认"
- 给出诊断总结和调理方案建议
- 格式清晰，方便技师誊写到纸质档案
"""
    }
}

# ==================== 工具函数 ====================

def load_knowledge_base():
    """加载JSON知识库"""
    try:
        with open(KNOWLEDGE_BASE_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"❌ 错误：找不到知识库文件 {KNOWLEDGE_BASE_PATH}")
        print("请确保 '五行艾灸知识库.json' 与本脚本在同一目录")
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"❌ 错误：知识库JSON格式错误 - {e}")
        sys.exit(1)


def build_system_prompt(knowledge_base, role):
    """构建系统提示词"""
    # 将知识库压缩为关键信息的文本摘要
    kb_summary = f"""
# 五行艾灸知识库核心摘要

## 诊断体系
- 椎体映射：C1-2头部、C3-5眼病、C6-7咽喉；T1-4肺、T5-6心、T7-9肝胆、T10-12脾胃；腰椎肾
- 五行脏腑：肺金（悲/白/辛/燥/秋/鼻/大肠/3-5点）、心火（喜/红/苦/暑/夏/舌/小肠/11-13点）、
  肝木（怒/绿/酸/风/春/目/胆/1-3点）、脾土（思/黄/甜/湿/长夏/口/胃）、肾水（恐/黑/咸/寒/冬/耳/膀胱）
- 三维找病法：对称找法（上病下治）、扩大范围找病法、经络找法

## 话术要点
- 诊断话术结构：开场→检测部位→功能下降结论→症状列举→"不知道您有没有？"→应对（有/无症状）
- 操作前话术5要点：成分(18味药)、功效(寒热虚实皆可调)、手法(太极入穴)、灸诊一体(5分钟显邪)、效果倍数(1次=2-3次)
- 操作中三看三讲二感：皮肤变化、灸头变化、灸灰变化、体感反应
- 操作后：预约+转介绍（卖夫妻恩爱/卖孝顺）

## 好转反应（瞑眩反应）
《尚书》：若药不瞑眩，厥疾弗瘳。20种常见反应：经络发麻、热传会阴、下腹热气、面色红润、心情舒畅、
微微出汗、发冷感、沉重感、肠鸣排气、粘汗、口干咽燥、酸痛嗜睡、脐部黄水、下部瘙痒、月经调整、水泡红疹等

## 项目信息
- 五行灸疗：60分钟/259元(会员199元)，口碑项目
- 疲劳修复：60分钟/259元(会员199元)，爆款项目，肾宝腾敷
- 禁忌：经期孕期产后一月内禁灸(痛经除外)、出血性疾病、严重心功能不全禁灸；高压>180/低压>120、空腹血糖>15慎灸

## 产品
- 五行灸：18味药，五行开穴+太极入穴，三效合一
- 肾宝：锁阳官桂伸筋草千年健淫羊藿红花白芷泽兰等，腾敷颈肩后背腰腹
"""

    return f"""{kb_summary}

{role['system_prompt_extra']}

重要提示：
- 你是辅助技师工作的AI助手，不是医生。所有建议仅供养生调理参考，不能替代医疗诊断和治疗。
- 如果客户症状严重或涉及急重症，必须建议其及时就医。
- 回答要简洁实用，方便技师在门店工作中快速查看和使用。
- 当前时间：{datetime.now().strftime('%Y年%m月%d日')}
"""


def call_api(messages, system_prompt, max_tokens=2048):
    """调用大模型API"""
    if not API_KEY:
        return "❌ 错误：未配置API密钥。请设置环境变量 ANTHROPIC_AUTH_TOKEN，或修改脚本中的 API_KEY。"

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

    except urllib.error.HTTPError as e:
        error_body = e.read().decode('utf-8')
        return f"❌ API调用失败 (HTTP {e.code}): {error_body}"
    except urllib.error.URLError as e:
        return f"❌ 网络错误: {e.reason}"
    except Exception as e:
        return f"❌ 未知错误: {str(e)}"


def print_banner():
    """打印欢迎横幅"""
    print("\n" + "=" * 50)
    print("     🌿 五行艾灸智能助手 v2.0 🌿")
    print("=" * 50)
    print("基于中医五行椎体疗技法知识库")
    print("模型:", API_MODEL)
    print("=" * 50 + "\n")


def print_role_menu():
    """打印角色选择菜单"""
    print("请选择助手角色：\n")
    for key, role in ROLES.items():
        print(f"  {key}. {role['emoji']} {role['name']:<10} - {role['description']}")
    print("\n  0. 🚪 退出")
    print("  r. 🔄 重新选择角色")
    print("  h. ❓ 查看帮助")
    print()


def chat_loop(role, system_prompt):
    """对话主循环"""
    messages = []
    print(f"\n{'─' * 50}")
    print(f"  当前角色：{role['emoji']} {role['name']}")
    print(f"  输入 'r' 切换角色，'q' 退出当前对话")
    print(f"{'─' * 50}\n")

    while True:
        try:
            user_input = input("👤 您: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见！")
            break

        if not user_input:
            continue

        if user_input.lower() in ('q', 'quit', 'exit', '0'):
            break

        if user_input.lower() == 'r':
            return "switch_role"

        if user_input.lower() == 'h':
            print_role_help(role)
            continue

        messages.append({"role": "user", "content": user_input})

        print("\n🤖 助手思考中...")
        response = call_api(messages, system_prompt)
        print(f"\n{role['emoji']} 助手:\n{response}\n")

        messages.append({"role": "assistant", "content": response})

        # 防止对话历史过长
        if len(messages) > 20:
            messages = messages[-10:]

    return "exit"


def print_role_help(role):
    """打印角色使用帮助"""
    help_text = {
        "1": """
💡 诊断助手使用提示：
- 输入客户主诉症状，如"客户说最近失眠多梦、心慌、腰酸"
- 输入多个症状组合，如"月经不调、乳房胀痛、易怒、眼干涩"
- 助手会给出五行辨证+检测建议+需询问的关联症状
""",
        "2": """
💡 话术生成器使用提示：
- "生成肺区诊断话术" → 输出完整诊断对话
- "客户说太贵了怎么回应" → 输出异议处理话术
- "操作后怎么让客户预约下次" → 输出预约话术
""",
        "3": """
💡 效果解读师使用提示：
- "客户灸完后皮肤出现紫暗色斑块" → 解读+话术
- "灸头变弯了怎么回事" → 效果解读
- "客户说灸的时候深层发痒" → 专业解释
""",
        "4": """
💡 好转反应顾问使用提示：
- "客户灸后第二天嗜睡乏力正常吗" → 判断+解释
- "灸后出水泡了怎么办" → 应对建议
- "客户说腾敷后小腹部下坠感" → 解读+安抚
""",
        "5": """
💡 文案助手使用提示：
- "生成3条三伏灸朋友圈文案" → 输出文案
- "写一条日常宣传文案，突出非遗传承" → 主题文案
- "客户见证文案，关于宫寒调理效果" → 故事化文案
""",
        "6": """
💡 档案助手使用提示：
- 粘贴完整的技师-客户对话记录
- 助手会自动提取信息并生成标准化档案
- 不确定的字段会标注"待确认"
"""
    }
    print(help_text.get(role, "暂无帮助信息"))


# ==================== 主程序 ====================

def main():
    print_banner()

    # 加载知识库
    print("📚 正在加载知识库...")
    knowledge_base = load_knowledge_base()
    print(f"✅ 知识库加载成功！版本: {knowledge_base.get('_metadata', {}).get('version', 'unknown')}")
    print(f"   包含模块: {', '.join(knowledge_base.get('_metadata', {}).get('modules', []))}\n")

    # 主循环
    while True:
        print_role_menu()
        choice = input("请输入数字选择角色: ").strip()

        if choice == "0":
            print("\n感谢使用五行艾灸智能助手，再见！🌿\n")
            break

        if choice not in ROLES:
            print("\n❌ 无效选择，请重新输入\n")
            continue

        role = ROLES[choice]
        system_prompt = build_system_prompt(knowledge_base, role)

        result = chat_loop(role, system_prompt)

        if result == "exit":
            print("\n感谢使用五行艾灸智能助手，再见！🌿\n")
            break
        # switch_role 则继续主循环


if __name__ == "__main__":
    main()
