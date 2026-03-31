import os
import requests
from utils.logger_handler import logger
from langchain_core.tools import tool
from rag.rag_service import RagSummarizeService
import random
from utils.config_handler import agent_conf
from utils.path_tool import get_abs_path

# ================== 配置区 ==================
# 高德地图 Web服务 Key
AMAP_KEY = os.getenv("AMAP_KEY") or agent_conf.get("amap_key", "")
# ===========================================

rag = RagSummarizeService()

user_ids = ["1001", "1002", "1003", "1004", "1005", "1006", "1007", "1008", "1009", "1010"]
month_arr = ["2025-01", "2025-02", "2025-03", "2025-04", "2025-05", "2025-06",
             "2025-07", "2025-08", "2025-09", "2025-10", "2025-11", "2025-12"]

external_data = {}


@tool(description="从向量存储中检索参考资料")
def rag_summarize(query: str) -> str:
    return rag.rag_summarize(query)


@tool(description="获取用户所在城市的名称，以纯字符串形式返回（基于真实IP自动识别）")
def get_user_location() -> str:
    try:
        response = requests.get("http://ip-api.com/json/?lang=zh-CN", timeout=6)
        if response.status_code == 200:
            data = response.json()
            if data.get("status") == "success":
                city = (data.get("city")
                        or data.get("regionName")
                        or data.get("district")
                        or data.get("region")
                        or "未知城市")

                logger.info(f"[get_user_location] 定位成功 → {city} (IP: {data.get('query')})")
                return city
    except Exception as e:
        logger.warning(f"[get_user_location] IP定位失败: {e}")

    logger.info("[get_user_location] 使用默认城市: 北京")
    return "北京"


@tool(description="获取指定城市的实时天气，以自然语言消息字符串的形式返回")
def get_weather(city: str = None) -> str:
    """只使用高德天气API"""
    if not city:
        city = get_user_location()

    if not city or city == "未知城市":
        return "无法确定您的位置，请手动指定城市名称查询天气，例如：北京、上海、香港。"

    try:
        if not AMAP_KEY:
            return "天气服务未配置 Key，请在环境变量中设置 AMAP_KEY 或在 agent.yml 中配置。"

        # 1. 获取城市 adcode
        geo_resp = requests.get(
            f"https://restapi.amap.com/v3/geocode/geo?address={city}&key={AMAP_KEY}",
            timeout=6
        ).json()

        if geo_resp.get("status") != "1" or not geo_resp.get("geocodes"):
            return f"未找到城市 {city} 的位置信息，请尝试更准确的城市名称（如“北京市”）。"

        adcode = geo_resp["geocodes"][0]["adcode"]

        # 2. 获取实时天气
        weather_resp = requests.get(
            f"https://restapi.amap.com/v3/weather/weatherInfo?city={adcode}&key={AMAP_KEY}&extensions=base",
            timeout=6
        ).json()

        if weather_resp.get("status") != "1" or not weather_resp.get("lives"):
            return f"获取 {city} 天气失败，请稍后重试。"

        live = weather_resp["lives"][0]

        # 返回天气字符串
        return (f"城市 {city} 当前天气：{live.get('weather', '未知')}，"
                f"气温 {live.get('temperature', 'N/A')}°C，"
                f"湿度 {live.get('humidity', 'N/A')}%，"
                f"{live.get('winddirection', '无风')}风 {live.get('windpower', '微风')}级。")

    except Exception as e:
        logger.error(f"[get_weather] 获取 {city} 天气失败: {e}")
        return f"获取 {city} 天气时发生错误，请稍后重试。"


# ================== 以下是你原来的其他工具，保持完全不变 ==================

@tool(description="获取用户的ID，以纯字符串形式返回")
def get_user_id() -> str:
    return random.choice(user_ids)


@tool(description="获取当前月份，以纯字符串形式返回")
def get_current_month() -> str:
    return random.choice(month_arr)


def generate_external_data():
    if not external_data:
        external_data_path = get_abs_path(agent_conf["external_data_path"])

        if not os.path.exists(external_data_path):
            raise FileNotFoundError(f"外部数据文件{external_data_path}不存在")

        with open(external_data_path, "r", encoding="utf-8") as f:
            for line in f.readlines()[1:]:
                arr: list[str] = line.strip().split(",")

                user_id: str = arr[0].replace('"', "")
                feature: str = arr[1].replace('"', "")
                efficiency: str = arr[2].replace('"', "")
                consumables: str = arr[3].replace('"', "")
                comparison: str = arr[4].replace('"', "")
                time: str = arr[5].replace('"', "")

                if user_id not in external_data:
                    external_data[user_id] = {}

                external_data[user_id][time] = {
                    "特征": feature,
                    "效率": efficiency,
                    "耗材": consumables,
                    "对比": comparison,
                }


@tool(description="从外部系统中获取指定用户在指定月份的使用记录，以纯字符串形式返回， 如果未检索到返回空字符串")
def fetch_external_data(user_id: str, month: str) -> str:
    generate_external_data()

    try:
        return external_data[user_id][month]
    except KeyError:
        logger.warning(f"[fetch_external_data]未能检索到用户：{user_id}在{month}的使用记录数据")
        return ""


@tool(
    description="无入参，无返回值，调用后触发中间件自动为报告生成的场景动态注入上下文信息，为后续提示词切换提供上下文信息")
def fill_context_for_report():
    return "fill_context_for_report已调用"