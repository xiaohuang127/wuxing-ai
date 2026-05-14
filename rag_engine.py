#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RAG引擎 - 知识库切片、向量化和检索
零依赖实现，兼容所有Python环境
"""

import json
import math
import re
import os
from collections import Counter

# ==================== 配置 ====================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
KNOWLEDGE_BASE_PATH = os.path.join(BASE_DIR, "五行艾灸知识库.json")

# ==================== 中文分词（极简版） ====================

def simple_tokenize(text):
    """极简中文分词：按连续中文字符切分，保留英文单词和数字"""
    # 提取中文字符串（2字以上）
    chinese_long = re.findall(r'[一-鿿]{2,}', text)
    # 对长字符串（>4字）用滑动窗口切出2字词，增加召回率
    chinese_words = []
    for w in chinese_long:
        chinese_words.append(w)  # 保留完整词
        if len(w) >= 4:
            # 切出所有2字组合
            for i in range(len(w) - 1):
                chinese_words.append(w[i:i+2])
    # 提取英文单词和数字
    english_words = re.findall(r'[a-zA-Z]+|\d+', text.lower())
    return chinese_words + english_words

def extract_keywords(text, top_n=10):
    """提取关键词（按词频）"""
    words = simple_tokenize(text)
    # 过滤常见停用词
    stopwords = {'一个', '可以', '进行', '通过', '需要', '如果', '我们', '你们', '他们',
                 '这个', '那个', '什么', '怎么', '没有', '就是', '不是', '这样', '那样',
                 '一般', '可能', '出现', '导致', '引起', '容易', '经常', '长期', '严重',
                 '比如', '例如', '或者', '以及', '等等', '以下', '以上', '其中', '同时',
                 '建议', '注意', '说明', '表示', '说明', '因为', '所以', '但是', '而且'}
    words = [w for w in words if w not in stopwords and len(w) >= 2]
    counter = Counter(words)
    return [w for w, c in counter.most_common(top_n)]

# ==================== 知识库切片 ====================

def load_knowledge_base():
    """加载知识库"""
    with open(KNOWLEDGE_BASE_PATH, 'r', encoding='utf-8') as f:
        return json.load(f)

def chunk_knowledge_base(kb):
    """
    将知识库切片为语义完整的文本块
    每个chunk包含：id, text, source, tags, keywords
    """
    chunks = []
    chunk_id = 0

    def add_chunk(text, source, tags=None):
        nonlocal chunk_id
        if not text or len(text.strip()) < 20:
            return
        chunk_id += 1
        chunks.append({
            "id": chunk_id,
            "text": text.strip(),
            "source": source,
            "tags": tags or [],
            "keywords": extract_keywords(text)
        })

    ds = kb.get("diagnosis_system", {})

    # 1. 椎体诊断
    spinal = ds.get("spinal_diagnosis", {})
    cervical = spinal.get("cervical", {})
    for key, val in cervical.items():
        text = f"{val.get('region', '')}：主管{val.get('governs', '')}。"
        if 'swelling_sign' in val:
            text += f"出现肿胀说明{val['swelling_sign']}。"
        if 'pain_sign' in val:
            text += f"出现点按时疼痛容易引起{val['pain_sign']}。"
        if 'stasis_sign' in val:
            text += f"出现淤堵容易导致{val['stasis_sign']}。"
        add_chunk(text, "diagnosis_system.spinal", ["椎体诊断", val.get('region', '')])

    # 胸椎腰椎映射
    tlm = spinal.get("thoracic_lumbar_mapping", {})
    for key, val in tlm.items():
        text = f"{val.get('region', '')}对应{val.get('organ', '')}，检测点包括：{'、'.join(val.get('check_points', []))}。"
        add_chunk(text, "diagnosis_system.spinal", ["椎体诊断", val.get('organ', '')])

    # 2. 五行脏腑诊断
    fed = ds.get("five_elements_diagnosis", {})
    organ_names = {"lung": "肺", "heart": "心", "liver": "肝", "spleen": "脾", "kidney": "肾"}
    for organ_key, organ_data in fed.items():
        organ_name = organ_data.get("organ", organ_names.get(organ_key, organ_key))
        element = organ_data.get("element", "")

        # 基础属性
        text = (f"{organ_name}五行属{element}，五志为{organ_data.get('emotion', '')}，"
                f"五色为{organ_data.get('color', '')}，五味为{organ_data.get('taste', '')}，"
                f"五气为{organ_data.get('climate', '')}，五季为{organ_data.get('season', '')}，"
                f"开窍于{organ_data.get('opens_at', '')}，"
                f"排毒时间为{organ_data.get('detox_time', '无')}。")
        add_chunk(text, "diagnosis_system.five_elements", ["五行诊断", organ_name, element])

        # 症状表现
        if "excess_fire" in organ_data:
            ef = organ_data["excess_fire"]
            signs = []
            for k, v in ef.items():
                if isinstance(v, str):
                    signs.append(v)
            text = f"{organ_name}火旺的表现：{'；'.join(signs)}。"
            add_chunk(text, "diagnosis_system.five_elements", ["症状", organ_name, "火旺"])

        if "qi_deficiency" in organ_data:
            qd = organ_data["qi_deficiency"]
            signs = []
            for k, v in qd.items():
                if isinstance(v, str):
                    signs.append(v)
            text = f"{organ_name}气虚的表现：{'；'.join(signs)}。"
            add_chunk(text, "diagnosis_system.five_elements", ["症状", organ_name, "气虚"])

        if "yang_deficiency" in organ_data:
            yd = organ_data["yang_deficiency"]
            signs = []
            for k, v in yd.items():
                if isinstance(v, str):
                    signs.append(v)
            text = f"{organ_name}阳虚的表现：{'；'.join(signs)}。"
            add_chunk(text, "diagnosis_system.five_elements", ["症状", organ_name, "阳虚"])

        if "yin_deficiency" in organ_data:
            yid = organ_data["yin_deficiency"]
            signs = []
            for k, v in yid.items():
                if isinstance(v, str):
                    signs.append(v)
            text = f"{organ_name}阴虚的表现：{'；'.join(signs)}。"
            add_chunk(text, "diagnosis_system.five_elements", ["症状", organ_name, "阴虚"])

        if "blood_deficiency" in organ_data:
            bd = organ_data["blood_deficiency"]
            signs = []
            for k, v in bd.items():
                if isinstance(v, str):
                    signs.append(v)
            text = f"{organ_name}血虚的表现：{'；'.join(signs)}。"
            add_chunk(text, "diagnosis_system.five_elements", ["症状", organ_name, "血虚"])

        # 特殊症状
        for key in ["dampness", "stomach_cold", "stomach_fire", "upper_lower_imbalance",
                    "face_reading", "other_signs", "intelligence"]:
            if key in organ_data:
                val = organ_data[key]
                if isinstance(val, dict):
                    signs = [f"{k}：{v}" for k, v in val.items() if isinstance(v, str)]
                    text = f"{organ_name}{key}：{'；'.join(signs)}。"
                elif isinstance(val, str):
                    text = f"{organ_name}{key}：{val}"
                else:
                    continue
                add_chunk(text, "diagnosis_system.five_elements", ["症状", organ_name])

    # 3. 五行生克
    fec = ds.get("five_elements_cycle", {})
    gen = fec.get("generation", [])
    res = fec.get("restraint", [])
    text = f"五行相生：{'；'.join(gen)}。五行相克：{'；'.join(res)}。"
    add_chunk(text, "diagnosis_system.five_elements", ["五行", "生克"])

    # 4. 三维立体找病法
    tdd = ds.get("three_dimensional_diagnosis", {})
    methods = tdd.get("methods", [])
    for m in methods:
        text = f"{m.get('name', '')}：{m.get('principle', '')}"
        if 'mnemonic' in m:
            text += f"，口诀：{m['mnemonic']}"
        text += "。"
        add_chunk(text, "diagnosis_system.three_dimensional", ["诊断方法"])

    # 5. 诊断话术
    dscripts = kb.get("diagnosis_scripts", {})
    for organ_key, script in dscripts.items():
        if organ_key == "description":
            continue
        organ = script.get("organ", "")
        text = (f"{organ}诊断话术：检测{script.get('check_region', '')}，"
                f"包括{'、'.join(script.get('check_points', [])[:4])}等。"
                f"可能出现的症状：{'、'.join(script.get('symptoms', [])[:6])}等。")
        add_chunk(text, "diagnosis_scripts", ["话术", "诊断", organ])

        # 话术模板
        tmpl = script.get("script_template", "")
        if tmpl:
            add_chunk(f"{organ}诊断话术模板：{tmpl}", "diagnosis_scripts", ["话术模板", organ])

    # 6. 疗法体系
    ts = kb.get("treatment_system", {})
    proj = ts.get("project", {})
    text = (f"非遗五行灸疗项目：{proj.get('duration', '')}/{proj.get('price_retail', '')}"
            f"(会员{proj.get('price_member', '')})，{proj.get('function', '')}")
    add_chunk(text, "treatment_system", ["项目", "五行灸疗"])

    flow = ts.get("service_flow", [])
    for step in flow:
        text = f"服务流程第{step.get('step', '')}步：{step.get('name', '')}（{step.get('duration_min', '')}分钟）"
        add_chunk(text, "treatment_system", ["流程"])

    # 成分
    ing = ts.get("ingredients", {})
    herbs = ing.get("key_herbs", [])
    text = f"五行灸成分（{ing.get('ingredients_count', '18')}味）：" + "；".join(
        [f"{h['name']}（{h['function']}）" for h in herbs]
    ) + f"。配伍原理：{ing.get('formula_principle', '')}"
    add_chunk(text, "treatment_system", ["成分", "五行灸"])

    # 禁忌
    contras = ts.get("contraindications", [])
    text = "五行灸禁忌人群：" + "；".join(contras)
    add_chunk(text, "treatment_system", ["禁忌"])

    # 7. 效果呈现
    ei = kb.get("effect_indicators", {})
    for category, data in ei.items():
        if category == "description":
            continue
        name = data.get("name", category)
        indicators = data.get("indicators", [])
        for ind in indicators:
            text = f"{name}：{ind.get('sign', '')} → {ind.get('meaning', '')}"
            add_chunk(text, "effect_indicators", ["效果", name])

    # 8. 好转反应
    hr = kb.get("healing_reactions", {})
    reactions = hr.get("reactions", [])
    for r in reactions:
        text = f"好转反应{r.get('id', '')}：{r.get('reaction', '')}。解释：{r.get('explanation', '')}。应对：{r.get('action', '')}"
        add_chunk(text, "healing_reactions", ["好转反应"])

    # 9. 操作话术
    os_ = kb.get("operation_scripts", {})
    for phase, data in os_.items():
        if isinstance(data, dict):
            core = data.get("core", "")
            points = data.get("points", [])
            if points:
                texts = [f"{p.get('title', '')}：{p.get('content', '')}" for p in points]
                text = f"{phase}话术（{core}）：" + "；".join(texts[:3])
                add_chunk(text, "operation_scripts", ["话术", phase])
            elif "strategy" in data:
                text = f"{phase}策略：{data['strategy']}"
                add_chunk(text, "operation_scripts", ["话术", phase])

    # 10. 疲劳修复项目
    frs = kb.get("fatigue_repair_system", {})
    fr_proj = frs.get("project", {})
    text = (f"疲劳修复项目：{fr_proj.get('duration', '')}/{fr_proj.get('price_retail', '')}"
            f"(会员{fr_proj.get('price_member', '')})，定位{fr_proj.get('positioning', '')}。"
            f"{fr_proj.get('function', '')}")
    add_chunk(text, "fatigue_repair_system", ["项目", "疲劳修复"])

    # 肾宝成分
    prod = frs.get("product", {})
    herbs = prod.get("ingredients", [])
    text = "肾宝成分：" + "；".join([f"{h['name']}（{h['function']}）" for h in herbs])
    add_chunk(text, "fatigue_repair_system", ["成分", "肾宝"])

    fr_effect = frs.get("effect_indicators", {})
    for cat, indicators in fr_effect.items():
        if isinstance(indicators, list):
            for ind in indicators[:5]:
                text = f"疲劳修复{cat}：{ind.get('sign', '')} → {ind.get('meaning', '')}"
                add_chunk(text, "fatigue_repair_system", ["效果", "疲劳修复"])

    # 11. 朋友圈文案（抽样）
    mcl = kb.get("marketing_copy_library", {})
    categories = mcl.get("categories", [])
    for cat in categories[:6]:
        name = cat.get("name", "")
        examples = cat.get("examples", [])
        for ex in examples[:2]:
            text = f"{name}文案：{ex}"
            add_chunk(text, "marketing_copy", ["文案", name])

    # 12. 节气营销
    sm = kb.get("seasonal_marketing", {})
    for season_key in ["sanjiu_moxibustion", "sanfu_moxibustion"]:
        season = sm.get(season_key, {})
        name = season.get("name", "")
        concept = season.get("concept", "")
        text = f"{name}：{concept}"
        add_chunk(text, "seasonal_marketing", ["节气", name])

        cats = season.get("copy_categories", [])
        for cat in cats[:3]:
            cat_name = cat.get("category", "")
            examples = cat.get("examples", [])
            for ex in examples[:2]:
                text = f"{name}-{cat_name}文案：{ex}"
                add_chunk(text, "seasonal_marketing", ["文案", name, cat_name])

    # 13. 客户档案体系
    cps = kb.get("client_profile_system", {})
    regions = cps.get("diagnosis_record", {}).get("body_regions", [])
    for region in regions:
        rname = region.get("region", "")
        symptoms = region.get("symptoms", [])
        text = f"客户档案-{rname}部位症状：{'、'.join(symptoms[:10])}"
        add_chunk(text, "client_profile", ["档案", rname])

    td = cps.get("treatment_details", {})
    dims = td.get("dimensions", [])
    for dim in dims:
        text = f"六维调理法之{dim.get('name', '')}：{dim.get('description', '')}"
        add_chunk(text, "client_profile", ["调理", "六维"])

    return chunks

# ==================== 检索引擎 ====================

class SimpleRAGEngine:
    """纯Python实现的RAG检索引擎（TF-IDF + 余弦相似度）"""

    def __init__(self):
        self.chunks = []
        self.doc_freq = {}  # 文档频率
        self.idf = {}       # IDF值
        self.doc_vectors = []  # 文档向量
        self.N = 0

    def build_index(self, chunks):
        """构建检索索引"""
        self.chunks = chunks
        self.N = len(chunks)

        # 收集所有词
        all_terms = set()
        term_doc_count = {}

        for chunk in chunks:
            # 从text和keywords中提取词
            text = chunk["text"] + " " + " ".join(chunk.get("keywords", []))
            tokens = simple_tokenize(text)
            unique_tokens = set(tokens)
            all_terms.update(unique_tokens)
            for term in unique_tokens:
                term_doc_count[term] = term_doc_count.get(term, 0) + 1

        # 计算IDF
        for term, df in term_doc_count.items():
            self.idf[term] = math.log((self.N + 1) / (df + 1)) + 1

        # 构建文档向量（TF-IDF）
        for chunk in chunks:
            text = chunk["text"] + " " + " ".join(chunk.get("keywords", []))
            tokens = simple_tokenize(text)
            tf = Counter(tokens)
            vector = {}
            for term, count in tf.items():
                if term in self.idf:
                    vector[term] = count * self.idf[term]
            # L2归一化
            norm = math.sqrt(sum(v ** 2 for v in vector.values()))
            if norm > 0:
                vector = {k: v / norm for k, v in vector.items()}
            self.doc_vectors.append(vector)

        print(f"✅ RAG索引构建完成：{len(chunks)} 个切片，{len(all_terms)} 个唯一词")

    def search(self, query, top_k=5):
        """检索最相关的切片"""
        # 对查询做同样的处理
        query_tokens = simple_tokenize(query)
        query_tf = Counter(query_tokens)
        query_vector = {}
        for term, count in query_tf.items():
            if term in self.idf:
                query_vector[term] = count * self.idf[term]

        # L2归一化
        norm = math.sqrt(sum(v ** 2 for v in query_vector.values()))
        if norm > 0:
            query_vector = {k: v / norm for k, v in query_vector.items()}

        # 计算余弦相似度
        scores = []
        for i, doc_vec in enumerate(self.doc_vectors):
            # 点积
            dot_product = sum(query_vector.get(term, 0) * doc_vec.get(term, 0)
                            for term in set(query_vector.keys()) & set(doc_vec.keys()))
            scores.append((i, dot_product))

        # 排序取top-k
        scores.sort(key=lambda x: x[1], reverse=True)
        results = []
        for idx, score in scores[:top_k]:
            if score > 0.01:  # 过滤极低相似度的
                chunk = self.chunks[idx]
                results.append({
                    "id": chunk["id"],
                    "text": chunk["text"],
                    "source": chunk["source"],
                    "tags": chunk["tags"],
                    "score": round(score, 4)
                })

        return results

    def format_context(self, query, top_k=5):
        """格式化检索结果为prompt可用的上下文"""
        results = self.search(query, top_k)
        if not results:
            return ""

        lines = ["# 相关知识片段（按相关性排序）\n"]
        for i, r in enumerate(results, 1):
            lines.append(f"【片段{i} | {' > '.join(r['tags'])} | 相似度{r['score']}】")
            lines.append(r['text'])
            lines.append("")

        return "\n".join(lines)


# ==================== 单例 ====================

_rag_engine = None

def get_rag_engine():
    """获取RAG引擎单例（懒加载）"""
    global _rag_engine
    if _rag_engine is None:
        print("📚 正在加载知识库并构建RAG索引...")
        kb = load_knowledge_base()
        chunks = chunk_knowledge_base(kb)
        _rag_engine = SimpleRAGEngine()
        _rag_engine.build_index(chunks)
    return _rag_engine


if __name__ == "__main__":
    # 测试
    engine = get_rag_engine()

    test_queries = [
        "客户失眠多梦心慌腰酸",
        "灸后皮肤出现水泡",
        "生成三伏灸朋友圈文案",
        "客户说太贵了",
        "月经不调乳房胀痛"
    ]

    for q in test_queries:
        print(f"\n{'='*50}")
        print(f"查询：{q}")
        print(f"{'='*50}")
        results = engine.search(q, top_k=3)
        for r in results:
            print(f"\n[相似度{r['score']}] {' > '.join(r['tags'])}")
            print(r['text'][:200] + "...")
