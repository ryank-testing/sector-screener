"""細分行業分類。

將 GICS Sub-Industry（S&P 成份股）或者 Yahoo Finance 行業名，對入同一套細分行業。
規則由上至下逐條試，第一條中就用。次序重要：例如「drug retail」要喺「retail」之前。
"""
import re

# (id, 中文名, 組別, 參考 ETF, 關鍵字)
INDUSTRIES = [
    ("reits", "房地產信託", "防守", "XLRE", ["reit", "real estate"]),
    ("utilities", "公用事業", "防守", "XLU", ["utilit", "independent power", "renewable electricity"]),
    ("staples", "必需消費", "防守", "XLP", [
        "food", "beverage", "tobacco", "household products", "household & personal",
        "personal care", "personal products", "drug retail", "pharmaceutical retailers",
        "consumer staples", "packaged", "farm products", "grocery", "discount stores",
        "hypermarkets", "distillers", "brewers", "soft drinks", "confectioners",
        "agricultural products"]),
    ("telecom", "電訊", "防守", "IYZ", ["telecom", "wireless", "integrated telecommunication"]),
    ("pharma", "大型藥廠", "防守", "PPH", ["pharmaceuticals", "drug manufacturers"]),
    ("healthsvc", "醫療服務", "防守", "IHF", [
        "managed health", "healthcare plans", "health care services", "health care facilities",
        "medical care facilities", "health care distributors", "medical distribution",
        "health information services", "health care technology"]),

    ("semis", "半導體", "科技", "SMH", ["semiconductor"]),
    ("software", "軟件", "科技", "IGV", ["software"]),
    ("itsvc", "IT 服務", "科技", "XLK", [
        "it consulting", "information technology services", "data processing",
        "internet services & infrastructure", "technology distributors"]),
    ("hardware", "硬件及網絡設備", "科技", "XLK", [
        "technology hardware", "communications equipment", "computer hardware",
        "electronic components", "electronic equipment", "electronic manufacturing",
        "scientific & technical instruments", "consumer electronics", "electronics & computer"]),

    ("biotech", "生物科技", "醫療", "XBI", ["biotechnology"]),
    ("medtech", "醫療器械及工具", "醫療", "IHI", [
        "health care equipment", "medical devices", "health care supplies", "medical instruments",
        "life sciences tools", "diagnostics"]),

    ("banks", "銀行", "金融", "KBE", ["bank"]),
    ("fintech", "支付及消費金融", "金融", "IPAY", [
        "transaction & payment", "credit services", "consumer finance", "mortgage finance"]),
    ("capmkts", "券商、資管及交易所", "金融", "IAI", [
        "investment banking", "capital markets", "asset management", "financial exchanges",
        "brokerage", "custody", "financial data"]),
    ("insurance", "保險", "金融", "KIE", ["insurance", "reinsurance"]),

    ("aerodef", "航空航天及國防", "工業", "ITA", ["aerospace", "defense"]),
    ("transport", "運輸", "工業", "IYT", [
        "air freight", "airlines", "trucking", "railroad", "marine", "logistics",
        "ground transportation", "passenger", "integrated freight"]),
    ("construction", "建築及建材", "工業", "PKB", [
        "construction & engineering", "engineering & construction", "building products",
        "building materials", "construction materials", "infrastructure operations"]),
    ("machinery", "機械及電氣設備", "工業", "XLI", [
        "machinery", "electrical components", "electrical equipment", "heavy electrical",
        "specialty industrial", "tools", "conglomerate", "trading companies", "industrial distribution",
        "agricultural & farm machinery", "farm & heavy"]),
    ("bizsvc", "商業服務", "工業", "XLI", [
        "commercial services", "professional services", "research & consulting", "human resource",
        "environmental", "security & alarm", "diversified support", "office services", "staffing",
        "waste", "consulting services", "specialty business", "rental & leasing", "education"]),

    ("materials", "原材料及化工", "能源及原材料", "XLB", [
        "chemical", "metals", "mining", "steel", "aluminum", "copper", "gold", "silver", "paper",
        "packaging", "containers", "forest", "fertilizer", "agricultural inputs", "lumber", "industrial gases"]),
    ("energy", "能源", "能源及原材料", "XLE", ["oil", "gas", "energy equipment", "coal", "uranium", "solar", "renewable energy equipment"]),

    ("media", "互聯網及媒體", "通訊媒體", "XLC", [
        "interactive media", "internet content", "movies", "entertainment", "broadcasting",
        "publishing", "advertising", "cable", "media", "electronic gaming", "interactive home entertainment"]),

    ("homebuild", "住屋及家居", "消費", "ITB", [
        "homebuilding", "residential construction", "home furnishing", "furnishings",
        "household appliances", "housewares"]),
    ("autos", "汽車", "消費", "CARZ", ["automobile", "auto parts", "automotive", "auto manufacturers",
                                     "motorcycle", "recreational vehicles", "auto & truck"]),
    ("travel", "旅遊、酒店及餐飲", "消費", "PEJ", [
        "hotel", "resort", "cruise", "casino", "gambling", "gaming", "restaurant", "leisure",
        "travel", "lodging"]),
    ("apparel", "服裝及奢侈品", "消費", "XLY", ["apparel", "footwear", "luxury", "textile"]),
    ("retail", "零售", "消費", "XRT", ["retail", "department stores", "home improvement",
                                     "specialty stores", "distributors"]),

]

DEFENSIVE_GROUP = "防守"
GROUP_ORDER = ["科技", "醫療", "金融", "工業", "能源及原材料", "消費", "通訊媒體", "防守"]

_COMPILED = [(i, n, g, e, [re.compile(re.escape(k)) for k in kws]) for i, n, g, e, kws in INDUSTRIES]
INFO = {i: {"name": n, "group": g, "etf": e} for i, n, g, e, _ in INDUSTRIES}


def classify(*labels):
    """傳入一個或者多個行業名（GICS sub-industry、Yahoo industry），回傳細分行業 id；冇得對就 None。"""
    for label in labels:
        if not label or not isinstance(label, str):
            continue
        text = label.lower()
        for ind_id, _n, _g, _e, pats in _COMPILED:
            if any(p.search(text) for p in pats):
                return ind_id
    return None
