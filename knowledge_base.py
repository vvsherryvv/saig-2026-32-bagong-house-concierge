"""Curated bilingual knowledge base, retrieval, citations, and concierge responder for Bagong House."""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

# Wire shared SAIG LLM client
_LOCAL_SHARED = Path(__file__).resolve().parent / "shared"
_SHARED_DIR = _LOCAL_SHARED if _LOCAL_SHARED.is_dir() else Path(__file__).resolve().parent.parent / "shared"
if str(_SHARED_DIR) not in sys.path:
    sys.path.insert(0, str(_SHARED_DIR))

try:
    import saig_llm  # type: ignore
except Exception:
    saig_llm = None  # type: ignore

import privacy_guard

# Verified historical source citations
HIST_CITE_ORIGIN_ZH = "武汉市首批优秀历史建筑保护名录（1993）；武汉市江岸区文旅局公开资料；巴公房子万里茶道展览馆展陈介绍"
HIST_CITE_ORIGIN_EN = "Wuhan 1st Batch Outstanding Historical Buildings Registry (1993); Jiang'an District Culture & Tourism Bureau; Bagong House Wanli Tea Road Exhibition"

HIST_CITE_ARCH_ZH = "武汉市首批优秀历史建筑保护名录（1993）；《武汉历史建筑图录》及江岸区历史风貌街区公开介绍"
HIST_CITE_ARCH_EN = "Wuhan 1st Batch Outstanding Historical Buildings Registry (1993); Wuhan Historical Architecture Archives & Jiang'an Historic District Guides"

HIST_CITE_HERITAGE_ZH = "武汉市人民政府首批优秀历史建筑名录（1993）；湖北省人民政府《第六批湖北省文物保护单位名单》（2014）；武汉城市风貌资产管理公开报道"
HIST_CITE_HERITAGE_EN = "Wuhan Municipal First Batch of Outstanding Historical Buildings (1993); Hubei Provincial Government 6th Batch of Provincial Cultural Relics Protection Units (2014); Wuhan Heritage Conservation Reports"


KB_ITEMS: list[dict[str, Any]] = [
    # --- 1. Stay & Check-in Guide (拟定住宿须知示例) ---
    {
        "id": "checkin_checkout",
        "category": "stay",
        "sample_policy": True,
        "title_zh": "入住与退房时间（拟定住宿须知示例）",
        "title_en": "Check-in & Check-out (Sample Stay Guide)",
        "keywords": [
            "入住", "退房", "几点", "时间", "延迟退房", "提前入住", "选手", "saig", "办理入住", "房卡",
            "check-in", "check in", "checkin", "check-out", "check out", "checkout", "late check",
            "early check", "arrival", "departure", "contestant", "hours", "time",
        ],
        "summary_zh": (
            "【拟定住宿须知示例】\n"
            "• 标准入住时间：14:00 后办理入住；标准退房时间：次日 12:00 前。\n"
            "• SAIG 赛事选手：可凭选手身份提前与赛事对接人或前台确认房态与接驳/入住安排（实名登记请至实体前台当面核验证件，助手不收集证件号）。\n"
            "• 延迟退房：如需延长至 14:00 等时段，请提前联系前台视当日房态协调确认。"
        ),
        "summary_en": (
            "[Sample Stay Guide]\n"
            "• Standard Check-in: from 14:00 (2:00 PM); Standard Check-out: by 12:00 (noon).\n"
            "• SAIG Participants: Please confirm room readiness or group check-in arrangements with your SAIG liaison or our Front Desk (all ID verification is completed in person at the Front Desk only).\n"
            "• Late Check-out: Requests can be arranged through the Front Desk subject to same-day availability."
        ),
        "citations_zh": [],
        "citations_en": [],
    },
    {
        "id": "wifi_tech",
        "category": "stay",
        "sample_policy": True,
        "title_zh": "免费 Wi-Fi 与客房网络（拟定住宿须知示例）",
        "title_en": "Complimentary Wi-Fi & Connectivity (Sample Stay Guide)",
        "keywords": [
            "wifi", "wi-fi", "无线", "网络", "网速", "密码", "上网", "办公", "插头", "转换头", "充电",
            "internet", "password", "network", "work", "adapter", "charger", "plug",
        ],
        "summary_zh": (
            "【拟定住宿须知示例】\n"
            "• 全馆覆盖免费高速 Wi-Fi（客房、大堂、中庭咖啡区及公共阅读区均可稳定连接，支持赛事远程办公与视频会议）。\n"
            "• 连接信息：具体 Wi-Fi 名称与接入方式印于入住时的房卡套内页；如遇信号波动或需要借用转换插头/充电线，可一键联系前台送至客房。"
        ),
        "summary_en": (
            "[Sample Stay Guide]\n"
            "• Complimentary high-speed Wi-Fi is available throughout all guestrooms, the lobby lounge, and the courtyard café — well suited for remote work and calls.\n"
            "• Login details are printed inside your room key sleeve upon check-in. If you need a travel power adapter, charging cable, or connectivity assistance, our Front Desk will gladly deliver one."
        ),
        "citations_zh": [],
        "citations_en": [],
    },
    {
        "id": "luggage_services",
        "category": "stay",
        "sample_policy": True,
        "title_zh": "行李寄存、雨伞借用与洗衣熨烫（拟定住宿须知示例）",
        "title_en": "Luggage Storage, Umbrellas & Laundry (Sample Stay Guide)",
        "keywords": [
            "行李", "寄存", "存包", "雨伞", "借伞", "下雨", "洗衣", "干洗", "熨烫", "挂烫机", "快递",
            "luggage", "baggage", "storage", "store bags", "suitcase", "umbrella", "rain", "laundry",
            "iron", "ironing", "steamer", "dry cleaning", "package", "delivery",
        ],
        "summary_zh": (
            "【拟定住宿须知示例】\n"
            "• 免费行李寄存：入住前与退房后均可在前台享受 24 小时免费行李寄存服务，方便您轻装游览黎黄陂路或参加活动。\n"
            "• 贴心礼宾借用：雨天可在大堂免费借用雨伞；如需洗衣、干洗或借用挂烫机/熨衣板，请联系前台安排。"
        ),
        "summary_en": (
            "[Sample Stay Guide]\n"
            "• Complimentary 24-hour Luggage Storage: Feel free to leave your bags with our bell desk before check-in or after check-out while you explore Hankou or attend SAIG sessions.\n"
            "• Guest Services: Complimentary umbrellas are available at the lobby on rainy days. Laundry, dry-cleaning, and in-room garment steamers or irons can be requested via the Front Desk."
        ),
        "citations_zh": [],
        "citations_en": [],
    },
    {
        "id": "heritage_rules",
        "category": "stay",
        "sample_policy": True,
        "title_zh": "百年文保建筑住宿规范：全面禁烟与安静时段（拟定示例）",
        "title_en": "Heritage Building House Rules: Non-Smoking & Quiet Hours (Sample)",
        "keywords": [
            "抽烟", "吸烟", "禁烟", "无烟", "安静", "噪音", "宠物", "文保", "须知", "规定", "注意",
            "smoke", "smoking", "non-smoking", "cigarette", "vape", "quiet", "noise", "rules",
            "policy", "policies", "historic building", "pet", "pets",
        ],
        "summary_zh": (
            "【拟定住宿须知示例】\n"
            "• 室内全面禁烟：巴公房子为拥有百余年历史的红砖木构文物保护建筑，全馆所有客房及室内公共区域严禁吸烟（含电子烟），吸烟请移步户外指定区域。\n"
            "• 安静时段：22:00 至次日 07:00 为馆内安静时段，请轻声慢行以照顾其他住客休息。\n"
            "• 文保爱护：请勿在红砖清水墙、复古木饰面粘贴胶带或悬挂重物。"
        ),
        "summary_en": (
            "[Sample Stay Guide]\n"
            "• Strictly Non-Smoking Indoors: As a 110+ year-old protected brick-and-timber heritage landmark, Bagong House is 100% smoke-free (including e-cigarettes) inside all rooms and interior corridors. Please use designated outdoor areas.\n"
            "• Quiet Hours: 22:00 to 07:00 daily, so every guest can enjoy a peaceful historic retreat.\n"
            "• Heritage Care: Kindly refrain from sticking tape or hanging items on the restored red-brick walls and historic woodwork."
        ),
        "citations_zh": [],
        "citations_en": [],
    },
    {
        "id": "facilities",
        "category": "stay",
        "sample_policy": True,
        "title_zh": "馆内配套设施：健身角、阅读廊、中庭咖啡与万里茶道展馆",
        "title_en": "On-Site Facilities: Gym, Lounge, Courtyard Café & Exhibition",
        "keywords": [
            "设施", "健身", "健身房", "书吧", "阅读", "咖啡厅", "中庭", "展馆", "展览", "参观", "酒廊", "公区",
            "facility", "facilities", "gym", "fitness", "workout", "lounge", "courtyard", "cafe", "café",
            "exhibition", "museum", "amenities", "gallery",
        ],
        "summary_zh": (
            "【拟定住宿须知示例】\n"
            "• 馆内休闲空间：住客可使用馆内健身角、复古阅读休息廊，以及保留历史内天井回廊风貌的中庭咖啡区。\n"
            "• 文化体验：建筑内设有「巴公房子万里茶道展览馆」（巴公房子历史展陈空间），住客可近距离感受百年中俄万里茶道与汉口租界建筑史；具体开放时段可向前台确认。"
        ),
        "summary_en": (
            "[Sample Stay Guide]\n"
            "• Leisure & Wellness: Guests enjoy access to our fitness corner, vintage reading lounge, and sunlit courtyard café framed by the building's historic cloister galleries.\n"
            "• Cultural Landmark On-Site: Explore the Bagong House / Wanli Tea Road Exhibition Hall right inside the property to experience a century of Sino-Russian tea-trade history (please check current viewing hours at the Front Desk)."
        ),
        "citations_zh": [],
        "citations_en": [],
    },
    # --- 2. Breakfast & Dining ---
    {
        "id": "breakfast",
        "category": "dining",
        "sample_policy": True,
        "title_zh": "早餐时间与武汉特色过早（拟定示例）",
        "title_en": "Breakfast Hours & Wuhan Local Specialties (Sample)",
        "keywords": [
            "早餐", "早饭", "过早", "热干面", "豆皮", "自助餐", "几点吃", "餐厅",
            "breakfast", "morning", "buffet", "re gan mian", "reganmian", "hot dry noodles",
            "doupi", "eat", "dining", "food",
        ],
        "summary_zh": (
            "【拟定住宿须知示例】\n"
            "• 早餐时间：每日 07:00 – 10:00。\n"
            "• 餐品特色：提供中西式自助早餐，除现磨咖啡、烘焙面包与西式热食外，特别融入武汉地道“过早”风味，如现拌热干面、三鲜豆皮、面窝及米酒蛋酒等。\n"
            "• 如需提前打包简餐或有饮食忌口，请前一晚告知前台协助备注。"
        ),
        "summary_en": (
            "[Sample Stay Guide]\n"
            "• Breakfast Hours: Daily from 07:00 to 10:00.\n"
            "• Menu Highlights: A curated Chinese & Western buffet featuring freshly brewed coffee and pastries alongside beloved Wuhan 'Guozao' (breakfast) classics — including freshly tossed Re Gan Mian (sesame hot dry noodles), crispy Doupi (savory stuffed tofu-skin), and sweet rice wine.\n"
            "• Early departure or dietary requests? Let the Front Desk know the evening before."
        ),
        "citations_zh": [],
        "citations_en": [],
    },
    {
        "id": "hotel_dining",
        "category": "dining",
        "sample_policy": True,
        "title_zh": "大堂吧、手冲咖啡与茶道下午茶",
        "title_en": "Lobby Bar, Specialty Coffee & Tea Lounge",
        "keywords": [
            "咖啡", "下午茶", "大堂吧", "酒吧", "茶", "喝点", "轻食", "饮品",
            "coffee", "tea", "bar", "drinks", "afternoon tea", "lobby bar", "cocktail", "latte",
        ],
        "summary_zh": (
            "【拟定住宿须知示例】\n"
            "• 酒店大堂吧与中庭咖啡区全天供应精品手冲咖啡、特调饮品及呼应万里茶道文化的精选红茶/砖茶下午茶，夜间可小酌微醺。\n"
            "• 非常推荐在红砖拱窗边品一杯咖啡，体验老汉口的慢节奏。"
        ),
        "summary_en": (
            "[Sample Stay Guide]\n"
            "• Our Lobby Bar and Courtyard Café serve specialty pour-over coffee, artisanal teas paying tribute to the historic Wanli Tea Road, light bites, and relaxing evening drinks.\n"
            "• Enjoying a morning espresso or afternoon tea beside the restored red-brick arches is a signature Bagong House moment."
        ),
        "citations_zh": [],
        "citations_en": [],
    },
    {
        "id": "nearby_food",
        "category": "dining",
        "sample_policy": False,
        "title_zh": "周边武汉地道美食与夜宵推荐",
        "title_en": "Nearby Wuhan Local Eats & Food Streets",
        "keywords": [
            "美食", "好吃", "吃什么", "晚饭", "午饭", "宵夜", "夜宵", "小吃", "三镇民生", "甜食馆", "兰陵路", "吉庆街", "山海关路", "餐馆", "推荐吃",
            "restaurant", "restaurants", "dinner", "lunch", "local food", "street food", "snacks",
            "recommend", "where to eat", "nearby food", "cafe street", "night market",
        ],
        "summary_zh": (
            "• 黎黄陂路咖啡与轻食街（出门即达，0米）：沿街聚集众多独立精品咖啡馆、法式/俄式风味小馆与复古甜品店。\n"
            "• 兰陵路·三镇民生甜食馆（步行约 5–8 分钟）：武汉人公认的老字号过早地标，推荐一次打卡重油烧梅、三鲜豆皮、糊米酒与热干面。\n"
            "• 吉庆街 & 江汉路美食圈（步行约 12–15 分钟）：夜宵好去处，可尝湖北特色藕汤、鸭脖、煎包与地道大排档；早起也可去山海关路体验老汉口市井过早。"
        ),
        "summary_en": (
            "• Lihuangpi Road Café & Bistro Street (0m, right outside): Lined with indie specialty cafés, heritage bistros, and cozy dessert spots.\n"
            "• Sanzhen Minsheng Sweet Shop on Lanling Road (5–8 min walk): A legendary Wuhan breakfast institution — try their Shaomai, Doupi, sweet fermented rice soup, and Re Gan Mian all under one roof.\n"
            "• Jiqing Street & Jianghan Road Food Quarter (12–15 min walk): Vibrant evening dining for Hubei lotus-root pork rib soup, braised duck neck, pan-fried buns, and classic Wuhan street snacks."
        ),
        "citations_zh": [],
        "citations_en": [],
    },
    # --- 3. Neighborhood & SAIG Venues ---
    {
        "id": "lihuangpi_street",
        "category": "neighborhood",
        "sample_policy": False,
        "title_zh": "黎黄陂路步行街与街头博物馆（门口 0 米）",
        "title_en": "Lihuangpi Road Pedestrian Street (0m, Right Outside)",
        "keywords": [
            "黎黄陂路", "拍照", "打卡", "步行街", "附近逛", "好玩", "景点", "周边", "散步", "地址", "位置", "在哪",
            "lihuangpi", "photo", "walk", "walking", "nearby", "attractions", "things to do",
            "location", "address", "where is", "around", "neighborhood",
        ],
        "summary_zh": (
            "• 巴公房子位于武汉市江岸区鄱阳街、黎黄陂路与洞庭街交会处，推门即是「黎黄陂路街头博物馆」核心步行街（0 米）。\n"
            "• 沿路保留了十余栋百年租界老洋房、复古书店与文艺咖啡馆，从酒店门口的红砖三角形“船头”街角出发，非常适合晨间或黄昏 Citywalk 拍照打卡。"
        ),
        "summary_en": (
            "• Bagong House sits right at the iconic triangular intersection of Poyang Street, Lihuangpi Road, and Dongting Street in Hankou's Jiang'an District — stepping out the front door places you directly on Lihuangpi Road Pedestrian Street (0m).\n"
            "• Known as Wuhan's 'Open-Air Street Museum', it is lined with century-old concession villas, independent cafés, and charming bookstores — ideal for an effortless morning or sunset city walk."
        ),
        "citations_zh": [],
        "citations_en": [],
    },
    {
        "id": "saig_venues",
        "category": "neighborhood",
        "sample_policy": False,
        "title_zh": "SAIG 周边点位步行导览：智民里 & 平和打包厂",
        "title_en": "Walking Guide to SAIG Venues: Zhimingli & Pinghe Packing Plant",
        "keywords": [
            "智民里", "平和打包厂", "平和", "赛事", "会场", "活动地点", "走多久", "怎么走", "步行", "多远",
            "zhimingli", "pinghe", "packing plant", "venue", "venues", "saig", "event", "how far", "walk to",
        ],
        "summary_zh": (
            "• 智民里：步行约 5–8 分钟（约 450 米），沿鄱阳街/胜利街方向漫步即达，是老汉口里份风貌更新的代表街区。\n"
            "• 平和打包厂旧址：步行约 10 分钟（约 750 米），经洞庭街或青岛路前往，这座始建于 1905 年的百年工业遗存如今是热门文创与展览地标。\n"
            "• 两个点位与巴公房子均处于江岸历史风貌核心步行圈内，沿途树荫与老建筑相伴，步行最为省心。"
        ),
        "summary_en": (
            "• Zhimingli (智民里): About a 5–8 minute walk (~450 m) via Poyang Street / Shengli Street — a beautifully revitalized historic Hankou alley neighborhood.\n"
            "• Pinghe Packing Plant (平和打包厂): About a 10-minute walk (~750 m) via Dongting Street and Qingdao Road — a striking 1905 red-brick industrial heritage site now thriving as a creative & exhibition hub.\n"
            "• Both venues lie within Bagong House's core historic walking loop, making walking the easiest and most scenic choice."
        ),
        "citations_zh": [],
        "citations_en": [],
    },
    {
        "id": "hankou_jiangtan",
        "category": "neighborhood",
        "sample_policy": False,
        "title_zh": "汉口江滩与知音号码头（步行 10–15 分钟）",
        "title_en": "Hankou Riverfront Park & Zhiyinhao Pier (10–15 min Walk)",
        "keywords": [
            "江滩", "汉口江滩", "知音号", "长江", "看江", "夜景", "江边", "码头", "轮渡",
            "jiangtan", "riverfront", "yangtze", "river", "zhiyinhao", "pier", "sunset", "night view", "ferry",
        ],
        "summary_zh": (
            "• 汉口江滩与知音号码头距离巴公房子仅步行约 10–15 分钟（约 900 米），沿黎黄陂路直行至沿江大道即可步入江滩公园。\n"
            "• 傍晚去吹长江晚风、赏两江四岸灯光秀，或打卡沉浸式复古游轮剧场《知音号》（演出票建议提前线上预约），非常惬意。"
        ),
        "summary_en": (
            "• Hankou Riverfront Park (汉口江滩) and the Zhiyinhao Pier (知音号码头) are an easy 10–15 minute walk (~900 m) straight down Lihuangpi Road to Yanjiang Avenue.\n"
            "• It's the best spot for a Yangtze River breeze, sunset strolls, and the skyline light show — or to catch the immersive vintage steamship show *Zhiyinhao* (advance online tickets recommended)."
        ),
        "citations_zh": [],
        "citations_en": [],
    },
    {
        "id": "jianghan_gude_august7",
        "category": "neighborhood",
        "sample_policy": False,
        "title_zh": "周边人文地标：八七会议会址、江汉路步行街、古德寺",
        "title_en": "Nearby Landmarks: August 7 Memorial, Jianghan Road & Gude Temple",
        "keywords": [
            "江汉路", "八七会议", "纪念馆", "古德寺", "逛街", "购物", "寺庙", "黄鹤楼",
            "jianghan", "shopping", "august 7", "memorial", "gude", "temple", "yellow crane",
        ],
        "summary_zh": (
            "• 八七会议会址纪念馆：步行约 5 分钟（同在鄱阳街沿线），了解近现代重要历史（免费参观，建议关注预约开放时段）。\n"
            "• 江汉路步行街：步行约 15 分钟（约 1.2 公里），集百年老字号建筑、时尚购物与地道美食于一体。\n"
            "• 古德寺：打车约 15 分钟即达，融合哥特式与东南亚佛寺元素的独特建筑，极具摄影魅力。"
        ),
        "summary_en": (
            "• August 7 Conference Memorial Hall: Just a 5-minute walk down Poyang Street (free entry; check opening/reservation hours).\n"
            "• Jianghan Road Pedestrian Street: About a 15-minute walk (~1.2 km) for lively shopping, century-old Art Deco buildings, and local eats.\n"
            "• Gude Temple (古德寺): Around 15 minutes by taxi — famous for its extraordinary architectural fusion of Gothic, Romanesque, and Burmese Buddhist styles."
        ),
        "citations_zh": [],
        "citations_en": [],
    },
    # --- 4. Transportation ---
    {
        "id": "subway_nearby",
        "category": "transport",
        "sample_policy": False,
        "title_zh": "周边地铁线路（1/2/6/8 号线）",
        "title_en": "Nearby Metro Stations (Lines 1, 2, 6 & 8)",
        "keywords": [
            "地铁", "轻轨", "大智路", "黄浦路", "交通", "怎么坐车", "出行", "路线", "几号线",
            "subway", "metro", "train", "station", "dazhi", "huangpu", "transport", "transportation", "transit",
        ],
        "summary_zh": (
            "巴公房子周边地铁换乘非常便利，覆盖武汉 1、2、6、8 号线：\n"
            "• 大智路站（1号线 / 6号线）：步行约 10–12 分钟，最近且换乘便捷。\n"
            "• 江汉路站（2号线 / 6号线）：步行约 15 分钟，2 号线可直达天河国际机场、汉口站与光谷。\n"
            "• 黄浦路站（1号线 / 8号线）：步行约 15 分钟或打车约 5 分钟，方便前往武昌与东湖方向。"
        ),
        "summary_en": (
            "Bagong House is well connected to Wuhan Metro Lines 1, 2, 6, and 8:\n"
            "• Dazhi Road Station (Lines 1 & 6): ~10–12 min walk — the closest station for quick transfers.\n"
            "• Jianghan Road Station (Lines 2 & 6): ~15 min walk — Line 2 offers direct trains to Tianhe Airport and Hankou Railway Station.\n"
            "• Huangpu Road Station (Lines 1 & 8): ~15 min walk (or 5 min by taxi) — convenient for crossing to Wuchang and East Lake."
        ),
        "citations_zh": [],
        "citations_en": [],
    },
    {
        "id": "railway_stations",
        "category": "transport",
        "sample_policy": False,
        "title_zh": "前往三大火车站：汉口站、武昌站、武汉站",
        "title_en": "Getting to Wuhan's Railway Stations (Hankou / Wuchang / Wuhan)",
        "keywords": [
            "火车站", "高铁", "汉口站", "汉口火车站", "武昌站", "武汉站", "打车", "出租车", "车程", "多长时间",
            "railway", "train station", "high-speed", "hankou station", "wuchang station", "wuhan station", "taxi", "cab",
        ],
        "summary_zh": (
            "从巴公房子出发前往武汉三大铁路枢纽（参考平峰耗时）：\n"
            "• 汉口站：打车约 25 分钟；或乘地铁 2 号线（江汉路站上车）约 30 分钟。\n"
            "• 武昌站：打车经长江大桥或过江隧道约 30 分钟。\n"
            "• 武汉站（高铁主站）：打车约 40 分钟；或乘地铁换乘 4 号线约 45–50 分钟。\n"
            "• 温馨提示：早晚高峰过江路段易拥堵，建议预留 15–20 分钟余量；如需预约送站车辆可联系前台协助。"
        ),
        "summary_en": (
            "Typical travel times from Bagong House to Wuhan's three main railway hubs (off-peak):\n"
            "• Hankou Railway Station: ~25 min by taxi, or ~30 min via Metro Line 2 from Jianghan Road.\n"
            "• Wuchang Railway Station: ~30 min by taxi across the Yangtze River.\n"
            "• Wuhan Railway Station (high-speed hub): ~40 min by taxi, or ~45–50 min by Metro.\n"
            "• Tip: Please allow an extra 15–20 minutes during rush hour; our Front Desk can gladly help arrange a taxi."
        ),
        "citations_zh": [],
        "citations_en": [],
    },
    {
        "id": "tianhe_airport",
        "category": "transport",
        "sample_policy": False,
        "title_zh": "前往武汉天河国际机场（打车 / 地铁 2 号线）",
        "title_en": "Getting to Wuhan Tianhe International Airport (WUH)",
        "keywords": [
            "机场", "天河机场", "天河国际机场", "飞机", "航班", "接机", "送机",
            "airport", "tianhe", "flight", "fly", "wuh", "drop-off", "pickup",
        ],
        "summary_zh": (
            "• 打车/网约车：约 45–55 分钟（约 30 公里，走机场高速），可在鄱阳街侧街角上下车；早晚高峰建议提前 15 分钟出发。\n"
            "• 地铁直达：步行至江汉路站（或大智路转 2 号线），乘地铁 2 号线直达「天河机场站」，全程约 55–60 分钟，不堵车更准时。\n"
            "• 如需提前预约送机车辆或清晨叫早，可一键通知前台为您安排。"
        ),
        "summary_en": (
            "• By Taxi / Ride-hailing: ~45–55 minutes (~30 km via the Airport Expressway), with convenient pick-up along Poyang Street. Allow an extra 15 minutes during peak hours.\n"
            "• By Direct Metro: Board Metro Line 2 at Jianghan Road Station for a direct ride to Tianhe Airport Station (~55–60 minutes, completely traffic-free).\n"
            "• Need an early wake-up call or help booking an airport taxi? Just tap Transfer to Front Desk."
        ),
        "citations_zh": [],
        "citations_en": [],
    },
    # --- 5. Verified Bagong House History (EVERY entry includes explicit source citations!) ---
    {
        "id": "history_origin",
        "category": "history",
        "sample_policy": False,
        "title_zh": "百年身世：1910 年俄国茶商巴诺夫兄弟与万里茶道",
        "title_en": "Origins (1910): Russian Tea Merchants Panoff Brothers & the Tea Road",
        "keywords": [
            "历史", "故事", "由来", "谁建的", "哪一年", "1910", "巴公", "巴诺夫", "俄国", "茶商", "新泰洋行", "万里茶道", "为什么叫", "名字", "大巴公", "小巴公", "前身",
            "history", "story", "origin", "built", "when", "who built", "panoff", "russian", "tea", "merchant",
            "name", "named", "why is it called", "xintai", "1910", "bagong",
        ],
        "summary_zh": (
            "• 建成年份与建造者：巴公房子始建于 **1910 年（清宣统二年）**，由俄国新泰洋行大班、著名茶商 **J.K. 巴诺夫（J.K. Panoff，俗称“大巴公”）及其弟（俗称“小巴公”）** 共同出资兴建。\n"
            "• 名称由来：“巴公”即当时汉口人对巴诺夫兄弟的尊称。建筑落成于原汉口俄租界核心地带，是当时汉口最早、规格极高的高端公寓建筑之一（史称俄国茶商公寓 / Panoff Mansion）。\n"
            "• 万里茶道见证：19 世纪末至 20 世纪初，汉口是“东方茶港”与中俄「万里茶道」的关键枢纽，巴公房子正是这段跨国茶贸辉煌历史的珍贵实物见证。"
        ),
        "summary_en": (
            "• Built in 1910: Bagong House was completed in **1910** (the 2nd year of the Xuantong reign), commissioned by Russian tea merchant **J.K. Panoff** (known locally as *Da Bagong*, 'Elder Panoff', chief manager of the Russian trading house Litvinoff & Co. / Xintai Yanghang) and his brother (*Xiao Bagong*).\n"
            "• Why 'Bagong House'?: 'Bagong' was the respectful local Hankou nickname for the Panoff brothers. Originally built as prestigious luxury rental apartments (*Panoff Mansion*) in Hankou's former Russian Concession, it was one of the city's earliest upscale apartment complexes.\n"
            "• Witness to the Wanli Tea Road: At the turn of the 20th century, Hankou flourished as the 'Tea Port of the Orient' along the Sino-Russian Wanli Tea Road, and Bagong House stands as an enduring monument to that cross-cultural era."
        ),
        "citations_zh": [HIST_CITE_ORIGIN_ZH],
        "citations_en": [HIST_CITE_ORIGIN_EN],
    },
    {
        "id": "history_architecture",
        "category": "history",
        "sample_policy": False,
        "title_zh": "建筑特色：红砖清水墙、三角形“船头”街角与内天井回廊",
        "title_en": "Architecture: Red-Brick Facade, Triangular 'Ship-Bow' Corner & Cloisters",
        "keywords": [
            "建筑", "风格", "红砖", "三角形", "船头", "造型", "设计", "结构", "天井", "回廊", "特色", "外立面", "大巴公", "小巴公", "外观",
            "architecture", "architectural", "style", "brick", "red brick", "triangular", "triangle", "ship",
            "bow", "prow", "facade", "courtyard", "cloister", "design", "neoclassical", "neo-classical",
        ],
        "summary_zh": (
            "• 经典街角“船头”造型：建筑顺应鄱阳街、黎黄陂路与洞庭街交会的锐角地形，呈现极具辨识度的 **三角形平面与“船头”式街角立面**，宛如一艘停泊在老汉口街巷间的红砖巨轮。\n"
            "• 俄式新古典主义风貌：采用 **红砖清水墙** 与砖木混合结构，饰以拱券窗廊、古典线脚与深挑檐；内部则布局有多重 **内天井与宽阔回廊**，兼具采光通风与邻里聚落气息。\n"
            "• 大小巴公合璧：整组建筑由北侧体量较大的「大巴公」与南侧较小的「小巴公」两栋相连构成，是近代汉口极具代表性的外廊式高端公寓典范。"
        ),
        "summary_en": (
            "• Iconic 'Ship-Bow' Silhouette: Shaped to fit the sharp triangular intersection of Poyang Street, Lihuangpi Road, and Dongting Street, Bagong House is celebrated for its dramatic **triangular 'ship-bow' corner facade**, resembling a brick ocean liner anchored in old Hankou.\n"
            "• Russian Neo-Classical Craft: Crafted with **fair-faced red-brick masonry** and a brick-and-timber structure, it blends classical arched colonnades, refined moldings, and deep **interior courtyards with wrap-around cloisters** for natural light and ventilation.\n"
            "• Two Connected Wings: The complex unites the larger northern wing (*Da Bagong*) and the smaller southern wing (*Xiao Bagong*), forming one of modern Hankou's finest surviving historic apartment landmarks."
        ),
        "citations_zh": [HIST_CITE_ARCH_ZH],
        "citations_en": [HIST_CITE_ARCH_EN],
    },
    {
        "id": "history_heritage_restoration",
        "category": "history",
        "sample_policy": False,
        "title_zh": "文保级别与保护性修缮：1993 优秀历史建筑 · 2014 省保 · 焕新重生",
        "title_en": "Heritage Protection (1993 & 2014) & Conservation Restoration",
        "keywords": [
            "文保", "文物", "保护", "修缮", "改造", "酒店", "1993", "2014", "级别", "名录", "翻新", "焕新", "现在", "前世今生", "展览馆",
            "heritage", "protected", "protection", "cultural relic", "1993", "2014", "restoration",
            "restored", "renovation", "boutique hotel", "reopened", "museum", "status", "listed",
        ],
        "summary_zh": (
            "• 权威文保身份：**1993 年**被列为「武汉市首批优秀历史建筑」；**2014 年**被湖北省人民政府公布为「第六批湖北省文物保护单位」。\n"
            "• 保护性修缮与活化：历经多年秉持“修旧如旧”原则的精细化保护修缮，完整保留了百年红砖清水墙、木构楼板、历史壁炉与回廊肌理。\n"
            "• 如今风貌：焕新后的巴公房子融合「历史风貌精品酒店（巴公邸酒店）」与「万里茶道巴公房子展览馆」，让沉睡百年的城市记忆以可居住、可漫步的方式重新融入当代生活。"
        ),
        "summary_en": (
            "• Official Heritage Designations: Listed among the **First Batch of Outstanding Historical Buildings of Wuhan in 1993**, and elevated to a **Hubei Provincial Cultural Relics Protection Unit (6th Batch) in 2014**.\n"
            "• Careful Conservation Restoration: Following a multi-year 'restore the old as old' conservation project, the building preserved its century-old red-brick masonry, timber structure, vintage fireplaces, and cloistered courtyards.\n"
            "• Today's Living Landmark: Reopened as a heritage boutique hotel paired with the Bagong House / Wanli Tea Road Exhibition Hall, it brings over a century of Hankou architectural and tea-trade history back to life."
        ),
        "citations_zh": [HIST_CITE_HERITAGE_ZH],
        "citations_en": [HIST_CITE_HERITAGE_EN],
    },
]

HISTORY_TIMELINE = [
    {
        "year": "1910",
        "title_zh": "清宣统二年落成",
        "title_en": "Completed in 1910",
        "desc_zh": "俄国新泰洋行茶商 J.K. 巴诺夫兄弟兴建，汉口最早的高端红砖公寓之一。",
        "desc_en": "Built by Russian tea merchants J.K. Panoff & brother as upscale Hankou apartments.",
        "prompt_zh": "请给我讲讲巴公房子1910年的历史由来，并标明史实出处。",
        "prompt_en": "Tell me the 1910 origin story of Bagong House with historical sources.",
        "citation_zh": HIST_CITE_ORIGIN_ZH,
        "citation_en": HIST_CITE_ORIGIN_EN,
    },
    {
        "year": "1993",
        "title_zh": "武汉市首批优秀历史建筑",
        "title_en": "Wuhan 1st Batch Historical Building",
        "desc_zh": "红砖清水墙与三角形“船头”街角造型入选首批优秀历史建筑名录。",
        "desc_en": "Recognized for its iconic red-brick triangular 'ship-bow' Neo-Classical architecture.",
        "prompt_zh": "巴公房子的建筑风格和红砖三角形造型有什么特色？请标注出处。",
        "prompt_en": "What makes Bagong House's red-brick triangular architecture special? Please cite sources.",
        "citation_zh": HIST_CITE_ARCH_ZH,
        "citation_en": HIST_CITE_ARCH_EN,
    },
    {
        "year": "2014",
        "title_zh": "湖北省文物保护单位",
        "title_en": "Hubei Provincial Heritage Unit",
        "desc_zh": "入选第六批湖北省文物保护单位，成为万里茶道重要历史遗存。",
        "desc_en": "Elevated to Hubei Provincial Cultural Relics Protection Unit (6th Batch).",
        "prompt_zh": "巴公房子是什么级别的文物保护单位？后来怎么修缮活化的？请标出处。",
        "prompt_en": "What is Bagong House's heritage protection status and how was it restored? Include citations.",
        "citation_zh": HIST_CITE_HERITAGE_ZH,
        "citation_en": HIST_CITE_HERITAGE_EN,
    },
    {
        "year": "NOW",
        "title_zh": "百年风貌酒店 × 万里茶道展馆",
        "title_en": "Heritage Hotel × Tea Road Exhibition",
        "desc_zh": "以“修旧如旧”焕新开放，兼具历史精品酒店与城市文化展陈空间。",
        "desc_en": "Reopened as a boutique heritage hotel alongside the Wanli Tea Road Exhibition Hall.",
        "prompt_zh": "馆内有哪些设施和展览可以参观体验？",
        "prompt_en": "What on-site facilities and exhibitions can guests enjoy at Bagong House?",
        "citation_zh": HIST_CITE_HERITAGE_ZH,
        "citation_en": HIST_CITE_HERITAGE_EN,
    },
]

_ESCALATION_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(换房|升级房|房卡消磁|门锁|开不了门|change\s+room|switch\s+room|room\s+key|locked\s+out)", re.I), "入住协助"),
    (re.compile(r"(报修|坏了|漏水|空调|不制冷|不制热|没热水|灯不亮|维修|broken|repair|maintenance|leak|ac\b|air\s*con|no\s+hot\s+water)", re.I), "设施报修"),
    (re.compile(r"(延迟退房|续住|加床|加枕头|加被子|多要|借用|送水|送餐|late\s+check[\s-]?out|extend\s+stay|extra\s+(?:pillow|blanket|towel|bed)|amenity|amenities)", re.I), "延迟退房"),
    (re.compile(r"(预约|订车|送机|叫早|餐厅订位|book\s+a\s+taxi|arrange\s+(?:car|taxi)|wake[\s-]?up\s+call|reservation)", re.I), "周边预约"),
    (re.compile(r"(投诉|不满|太吵|声音大|complain|complaint|noisy|unhappy|manager)", re.I), "其他"),
    (re.compile(r"(转人工|人工|前台|客服|找人|真人|human|front\s*desk|reception|staff|real\s+person|speak\s+to\s+someone|live\s+agent|concierge\s+desk)", re.I), "入住协助"),
]


def detect_language(text: str, fallback: str = "zh") -> str:
    """Detect whether guest message is Chinese ('zh') or English ('en')."""
    if not text or not text.strip():
        return fallback
    cjk_count = len(re.findall(r"[\u4e00-\u9fff]", text))
    en_words = re.findall(r"[A-Za-z]{2,}", text)
    # Exclude common acronyms/brands when Chinese is dominant
    en_count = sum(1 for w in en_words if w.lower() not in {"wifi", "wi", "fi", "saig", "ok", "id", "ac"})
    if cjk_count == 0 and en_count > 0:
        return "en"
    if cjk_count > 0 and en_count == 0:
        return "zh"
    # Mixed query: e.g. "How far is 汉口站 from the hotel?" -> en; "Wi-Fi密码是多少" -> zh
    if en_count >= 3 and en_count > cjk_count:
        return "en"
    if cjk_count >= 2:
        return "zh"
    return "en" if en_count > 0 else fallback


def should_escalate_to_front_desk(text: str) -> tuple[bool, str]:
    """Check if guest intent requires or requests live front-desk assistance."""
    for pattern, category in _ESCALATION_RULES:
        if pattern.search(text):
            return True, category
    return False, "入住协助"


def _tokenize(text: str) -> set[str]:
    lowered = text.lower()
    words = set(re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)?", lowered))
    # Also add Chinese bigrams for fuzzy match
    cjk = re.findall(r"[\u4e00-\u9fff]+", lowered)
    for seg in cjk:
        words.add(seg)
        for i in range(len(seg) - 1):
            words.add(seg[i : i + 2])
    return words


def retrieve(query: str, top_k: int = 3) -> list[dict[str, Any]]:
    """Retrieve the most relevant KB cards using exact keyword & phrase scoring."""
    q_low = query.lower()
    q_tokens = _tokenize(query)
    scored: list[tuple[float, dict[str, Any]]] = []

    for item in KB_ITEMS:
        score = 0.0
        for kw in item["keywords"]:
            kw_low = kw.lower()
            if kw_low in q_low:
                # Longer exact phrase matches score higher
                score += 3.0 + min(len(kw_low), 10) * 0.35
            elif kw_low in q_tokens:
                score += 2.0

        # Slight boost for explicit history/source requests
        if item["category"] == "history" and re.search(
            r"(历史|故事|出处|史实|文物|1910|1993|2014|巴诺夫|红砖|建筑|history|story|built|panoff|architecture|heritage|citation|source)",
            q_low,
        ):
            score += 1.5

        if score > 0:
            scored.append((score, item))

    scored.sort(key=lambda x: x[0], reverse=True)
    if not scored:
        return []
    top_score = scored[0][0]
    # Keep top cards that are either strong exact matches (>=4.0) or close to top_score
    results = [item for sc, item in scored[:top_k] if sc >= 4.0 or sc >= max(2.0, top_score * 0.42)]
    return results or [scored[0][1]]


def _collect_citations(cards: list[dict[str, Any]], lang: str) -> list[str]:
    key = "citations_en" if lang == "en" else "citations_zh"
    seen: list[str] = []
    for c in cards:
        for cite in c.get(key, []):
            if cite and cite not in seen:
                seen.append(cite)
    return seen


def compose_fallback_answer(
    query: str,
    lang: str,
    cards: list[dict[str, Any]],
    escalate: bool,
) -> str:
    """Compose a polished, natural 5-star hotel concierge answer offline (or if LLM fails)."""
    citations = _collect_citations(cards, lang)

    if not cards:
        if escalate:
            if lang == "en":
                return (
                    "I'd be delighted to connect you directly with our Front Desk team so they can assist you promptly. "
                    "Please click **Transfer to Front Desk** below (just share your preferred contact and room number if handy — no ID details needed), "
                    "and our duty concierge will get back to you within about 3 minutes."
                )
            return (
                "非常理解您的需求，这件事交由前台礼宾同事直接为您处理会更稳妥高效。"
                "请点击下方「一键转前台」提交需求（仅需选填房号或称呼，无需提供任何证件信息），值班前台通常会在 3 分钟内与您联系。"
            )
        if lang == "en":
            return (
                "Welcome to Bagong House! I can help with check-in & stay details, breakfast and Wuhan local food, "
                "walking routes to Lihuangpi Road, Zhimingli, Pinghe Packing Plant, or Hankou Riverfront, metro & airport transfers, "
                "and the 1910 history of Bagong House (with verified sources). "
                "Could you share a little more about what you're looking for, or click **Transfer to Front Desk** for personal assistance?"
            )
        return (
            "您好，欢迎下榻巴公房子！我可以为您解答入住须知、早餐与地道过早、周边步行导览（黎黄陂路/智民里/平和打包厂/汉口江滩）、"
            "地铁与机场火车站交通，以及巴公房子百年历史（附史实出处）。请问您想了解哪一方面？如需人工协助，也可随时点击「一键转前台」。"
        )

    parts: list[str] = []
    if lang == "en":
        opening = (
            "Certainly — I'd be happy to help with that at Bagong House."
            if not escalate
            else "I'd be glad to help, and our Front Desk can also follow up directly on this for you."
        )
        parts.append(opening)
        for card in cards[:2]:
            parts.append(f"**{card['title_en']}**\n{card['summary_en']}")
        if citations:
            parts.append("Historical Sources: " + " | ".join(citations))
        if escalate:
            parts.append(
                "For immediate hands-on arrangement (room changes, maintenance, late check-out approval, or extra amenities), "
                "please click **Transfer to Front Desk** below — our team responds within ~3 minutes."
            )
    else:
        opening = (
            "您好，很高兴为您效劳，以下是巴公房子相关信息："
            if not escalate
            else "您好，先为您同步相关参考信息；涉及具体房态或现场处理，建议同时点击「一键转前台」由值班同事为您落实："
        )
        parts.append(opening)
        for card in cards[:2]:
            parts.append(f"**{card['title_zh']}**\n{card['summary_zh']}")
        if citations:
            parts.append(f"【史实出处：{'；'.join(citations)}】")
        if escalate:
            parts.append("如需前台立即安排（换房/报修/延迟退房确认/添置客用品等），请直接点击「一键转前台」，预计 3 分钟内响应。")

    return "\n\n".join(parts)


def answer_question(
    query: str,
    *,
    lang_hint: str | None = None,
    use_llm: bool = True,
    chat_history: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """End-to-end concierge answer pipeline with strict privacy guard, RAG, citations, and handoff."""
    lang = detect_language(query, fallback=lang_hint or "zh")

    # 1. Strict Red-Line Privacy Guard FIRST — never send or store ID numbers
    guard = privacy_guard.inspect_text(query)
    if guard["blocked"]:
        return {
            "reply": privacy_guard.refusal_message(lang),
            "lang": lang,
            "mode": "privacy_guard",
            "cards": [],
            "citations": [],
            "suggest_front_desk": True,
            "suggested_category": "入住协助",
            "privacy_blocked": True,
            "privacy_reasons": guard["reasons"],
        }

    # 2. Detect human handoff intent + retrieve relevant KB cards
    escalate, suggested_category = should_escalate_to_front_desk(query)
    cards = retrieve(query, top_k=3)
    citations = _collect_citations(cards, lang)

    reply_text: str | None = None
    mode = "fallback:deterministic"

    # 3. Optional live LLM concierge phrasing grounded strictly in retrieved KB cards
    if use_llm and saig_llm is not None:
        context_blocks = []
        for c in cards[:3]:
            title = c["title_en"] if lang == "en" else c["title_zh"]
            body = c["summary_en"] if lang == "en" else c["summary_zh"]
            cites = c["citations_en"] if lang == "en" else c["citations_zh"]
            block = f"[{title}]\n{body}"
            if cites:
                block += f"\nCitations: {' ; '.join(cites)}"
            context_blocks.append(block)

        kb_context = "\n\n".join(context_blocks) if context_blocks else "No specific KB card matched."
        sys_prompt = (
            "You are the warm, polished bilingual concierge of Bagong House (武汉巴公房子历史风貌酒店 / Bagong House Hotel), "
            "a 1910 Russian Neo-Classical red-brick heritage landmark in Hankou, Wuhan.\n"
            "Rules:\n"
            "1. Reply strictly in the guest's language: "
            + ("natural, idiomatic 5-star boutique hotel English." if lang == "en" else "优雅、亲切、清晰的中文。")
            + "\n2. Ground all factual claims strictly in the Reference Cards below. Never invent room prices, fake phone numbers, or unverified historical dates.\n"
            "3. Keep responses concise (around 80-180 words), warm, and structured with clear bullet points when helpful.\n"
            "4. PRIVACY RED LINE: NEVER ask the guest for ID card numbers, passport numbers, or travel permits. Remind them that ID verification is only done in person at the physical Front Desk if relevant.\n"
            "5. HISTORICAL CITATIONS: Whenever sharing Bagong House history, ALWAYS include the exact source citation at the end.\n"
            "6. If the guest needs room changes, repairs, late check-out approval, extra items, or a human staff member, warmly invite them to click 'Transfer to Front Desk' / '一键转前台'.\n"
            f"\nReference Cards:\n{kb_context}"
        )

        messages: list[dict[str, str]] = [{"role": "system", "content": sys_prompt}]
        if chat_history:
            for m in chat_history[-4:]:
                if m.get("role") in ("user", "assistant") and m.get("content"):
                    messages.append({"role": m["role"], "content": m["content"][:500]})
        messages.append({"role": "user", "content": query})

        llm_reply, llm_mode = saig_llm.chat(messages, temperature=0.35, max_tokens=520, timeout=18)
        if llm_reply:
            reply_text = llm_reply
            mode = llm_mode

    if not reply_text:
        reply_text = compose_fallback_answer(query, lang, cards, escalate)

    # Guarantee historical citations are explicitly visible in the reply text whenever history cards are cited
    if citations:
        if lang == "en" and "source" not in reply_text.lower() and "registry" not in reply_text.lower():
            reply_text = reply_text.rstrip() + "\n\nHistorical Sources: " + " | ".join(citations)
        elif lang == "zh" and "出处" not in reply_text and "名录" not in reply_text:
            reply_text = reply_text.rstrip() + f"\n\n【史实出处：{'；'.join(citations)}】"

    return {
        "reply": reply_text,
        "lang": lang,
        "mode": mode,
        "cards": [
            {
                "id": c["id"],
                "category": c["category"],
                "title": c["title_en"] if lang == "en" else c["title_zh"],
                "sample_policy": c["sample_policy"],
            }
            for c in cards
        ],
        "citations": citations,
        "suggest_front_desk": escalate,
        "suggested_category": suggested_category,
        "privacy_blocked": False,
        "privacy_reasons": [],
    }
