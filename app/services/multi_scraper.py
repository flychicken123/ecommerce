"""
多平台商品爬虫管理器

支持的平台:
- taobao: 淘宝（功能完整，需要登录）
- 1688: 阿里巴巴1688（B2B批发平台，支持搜索）
"""

from typing import List, Dict, Optional
from loguru import logger

from app.services.scraper import TaobaoScraper
from app.services.alibaba1688_scraper import Alibaba1688Scraper


class MultiPlatformScraper:
    """多平台商品爬虫管理器"""

    SUPPORTED_PLATFORMS = {
        'taobao': {
            'name': '淘宝',
            'scraper_class': TaobaoScraper,
            'supports_search': True,
            'requires_login': True,
            'description': '淘宝商品搜索，需要登录'
        },
        '1688': {
            'name': '1688',
            'scraper_class': Alibaba1688Scraper,
            'supports_search': True,
            'requires_login': True,
            'description': '阿里巴巴1688批发平台，支持商品搜索（需要淘宝账号登录）'
        }
    }

    def __init__(self):
        self.scrapers = {}

    def get_platform_info(self) -> Dict:
        """获取所有支持的平台信息"""
        return {
            platform: {
                'name': info['name'],
                'supports_search': info['supports_search'],
                'requires_login': info['requires_login'],
                'description': info['description']
            }
            for platform, info in self.SUPPORTED_PLATFORMS.items()
        }

    def search_products(
        self,
        keyword: str,
        platforms: List[str] = None,
        max_results: int = None
    ) -> Dict[str, List[Dict]]:
        """
        在多个平台搜索商品

        Args:
            keyword: 搜索关键词
            platforms: 要搜索的平台列表，默认为所有平台
            max_results: 每个平台的最大结果数量

        Returns:
            各平台的搜索结果字典
        """
        if platforms is None:
            platforms = list(self.SUPPORTED_PLATFORMS.keys())

        results = {}

        for platform in platforms:
            if platform not in self.SUPPORTED_PLATFORMS:
                logger.warning(f"不支持的平台: {platform}")
                continue

            platform_info = self.SUPPORTED_PLATFORMS[platform]
            logger.info(f"🔍 开始在 {platform_info['name']} 搜索: {keyword}")

            try:
                scraper_class = platform_info['scraper_class']
                scraper = scraper_class()
                self.scrapers[platform] = scraper

                products = scraper.search_products(keyword, max_results)
                results[platform] = products

                logger.info(f"✅ {platform_info['name']} 找到 {len(products)} 个商品")

            except Exception as e:
                logger.error(f"❌ {platform_info['name']} 搜索失败: {str(e)}")
                results[platform] = []

        return results

    def search_single_platform(
        self,
        keyword: str,
        platform: str,
        max_results: int = None
    ) -> List[Dict]:
        """
        在单个平台搜索商品

        Args:
            keyword: 搜索关键词
            platform: 平台名称
            max_results: 最大结果数量

        Returns:
            商品列表
        """
        if platform not in self.SUPPORTED_PLATFORMS:
            logger.error(f"不支持的平台: {platform}")
            return []

        platform_info = self.SUPPORTED_PLATFORMS[platform]
        logger.info(f"🔍 在 {platform_info['name']} 搜索: {keyword}")

        try:
            scraper_class = platform_info['scraper_class']
            scraper = scraper_class()
            self.scrapers[platform] = scraper

            products = scraper.search_products(keyword, max_results)
            logger.info(f"✅ {platform_info['name']} 找到 {len(products)} 个商品")

            return products

        except Exception as e:
            logger.error(f"❌ {platform_info['name']} 搜索失败: {str(e)}")
            return []

    def close_all(self):
        """关闭所有爬虫的浏览器"""
        for platform, scraper in self.scrapers.items():
            try:
                if hasattr(scraper, 'driver') and scraper.driver:
                    scraper.driver.quit()
                    logger.info(f"✅ 已关闭 {platform} 的浏览器")
            except Exception as e:
                logger.warning(f"关闭 {platform} 浏览器时出错: {str(e)}")

        self.scrapers.clear()


# 便捷函数
def search_taobao(keyword: str, max_results: int = None) -> List[Dict]:
    """淘宝搜索快捷函数"""
    scraper = TaobaoScraper()
    try:
        return scraper.search_products(keyword, max_results)
    finally:
        if scraper.driver:
            scraper.driver.quit()


def search_1688(keyword: str, max_results: int = None) -> List[Dict]:
    """1688搜索快捷函数"""
    scraper = Alibaba1688Scraper()
    try:
        return scraper.search_products(keyword, max_results)
    finally:
        if scraper.driver:
            scraper.driver.quit()
