import time
import random
from typing import List, Dict
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, StaleElementReferenceException
from loguru import logger
from app.utils.selenium_helper import SeleniumHelper
from app.config import settings
from app.services.cookie_manager import CookieManager
import os


class PinduoduoScraper:
    """拼多多商品爬虫"""

    def __init__(self):
        self.driver = None
        cookie_path = os.path.join(os.getcwd(), "pinduoduo_cookies.pkl")
        self.cookie_manager = CookieManager(cookie_file=cookie_path)
        logger.info(f"🍪 拼多多Cookie文件路径: {cookie_path}")
        if os.path.exists(cookie_path):
            logger.info(f"🍪 Cookie文件存在")
        else:
            logger.info(f"🍪 Cookie文件不存在，可能需要登录")

    def search_products(self, keyword: str, max_results: int = None) -> List[Dict]:
        """
        搜索拼多多商品

        Args:
            keyword: 搜索关键词
            max_results: 最大结果数量

        Returns:
            商品列表
        """
        if max_results is None:
            max_results = settings.max_products

        logger.info(f"🎯 拼多多搜索参数: keyword={keyword}, max_results={max_results}")
        products = []

        try:
            # 创建driver - 拼多多不需要登录，使用临时profile避免冲突
            logger.info(f"正在创建Chrome driver...")
            self.driver = SeleniumHelper.create_driver(
                user_data_dir=None  # 不使用持久化profile
            )
            logger.info("Chrome driver创建成功")

            # 拼多多网页版不需要登录
            logger.info("ℹ️ 访问拼多多首页...")
            self.driver.get("https://www.pinduoduo.com")
            time.sleep(2)

            # 拼多多网站主要是移动端，网页版需要访问多个分类页面获取更多商品
            logger.info(f"ℹ️ 拼多多网页版不支持搜索，将从多个分类页面获取商品")
            logger.info(f"🎯 目标: {max_results} 个商品")

            # 拼多多分类页面列表
            category_pages = [
                ("https://www.pinduoduo.com", "首页"),
                ("https://www.pinduoduo.com/home/seckill/", "限时秒杀"),
                ("https://www.pinduoduo.com/home/sale/", "今日爆款"),
                ("https://www.pinduoduo.com/home/girlclothes/", "女装"),
                ("https://www.pinduoduo.com/home/boyshirt/", "男装"),
                ("https://www.pinduoduo.com/home/food/", "食品"),
                ("https://www.pinduoduo.com/home/3c/", "数码家电"),
                ("https://www.pinduoduo.com/home/beauty/", "美妆"),
                ("https://www.pinduoduo.com/home/home/", "家居"),
                ("https://www.pinduoduo.com/home/shoes/", "鞋包"),
                ("https://www.pinduoduo.com/home/baby/", "母婴"),
                ("https://www.pinduoduo.com/home/sports/", "运动"),
                ("https://www.pinduoduo.com/home/furniture/", "家纺"),
                ("https://www.pinduoduo.com/home/medical/", "医药"),
                ("https://www.pinduoduo.com/home/overseas/", "海淘"),
            ]

            products = []
            seen_urls = set()  # 用于去重

            for page_url, page_name in category_pages:
                if len(products) >= max_results:
                    logger.info(f"✅ 已达到目标数量 {max_results}，停止抓取")
                    break

                logger.info(f"📄 正在抓取 [{page_name}] 页面...")

                try:
                    self.driver.get(page_url)
                    time.sleep(random.uniform(2, 3))

                    # 等待商品列表加载
                    try:
                        WebDriverWait(self.driver, 10).until(
                            EC.presence_of_element_located((By.CSS_SELECTOR, ".goods, .goods-group, [class*='goods']"))
                        )
                    except TimeoutException:
                        logger.warning(f"⚠️ [{page_name}] 等待商品列表超时，跳过")
                        continue

                    # 滚动页面加载更多商品
                    self._scroll_page()

                    # 提取商品
                    page_products = self._extract_products(200)

                    # 去重并添加
                    new_products = 0
                    for p in page_products:
                        url = p.get('url', '')
                        if url and url not in seen_urls:
                            seen_urls.add(url)
                            products.append(p)
                            new_products += 1

                    logger.info(f"📊 [{page_name}] 提取了 {new_products} 个新商品，累计: {len(products)} 个")

                    # 添加随机延迟
                    time.sleep(random.uniform(1, 2))

                except Exception as e:
                    logger.warning(f"⚠️ [{page_name}] 抓取失败: {str(e)}")
                    continue

            logger.info(f"✅ 抓取完成！共提取 {len(products)} 个商品")

        except Exception as e:
            logger.error(f"爬取拼多多商品时出错: {str(e)}")
            import traceback
            logger.debug(traceback.format_exc())

        finally:
            # 关闭浏览器
            if self.driver:
                try:
                    self.driver.quit()
                    logger.info("✅ Chrome已关闭")
                except:
                    pass

        return products

    def _check_login_required(self) -> bool:
        """检查是否需要登录"""
        try:
            current_url = self.driver.current_url

            # 检查URL是否是登录页面
            if 'login' in current_url.lower():
                logger.info("🔒 URL显示为登录页面")
                return True

            # 检查页面是否有商品
            try:
                items = self.driver.find_elements(By.CSS_SELECTOR, "[class*='goods-info'], [class*='search-result-item'], [class*='goodsItem']")
                if len(items) >= 3:
                    logger.info(f"✅ 找到 {len(items)} 个商品元素，无需登录")
                    return False
            except:
                pass

            # 检查是否有登录提示
            page_source = self.driver.page_source
            login_indicators = ["请登录", "立即登录", "扫码登录", "手机号登录"]
            for indicator in login_indicators:
                if indicator in page_source:
                    logger.info(f"🔒 检测到登录提示: {indicator}")
                    return True

            return False

        except Exception as e:
            logger.warning(f"检查登录状态时出错: {str(e)}")
            return False

    def _scroll_page(self):
        """滚动页面以触发懒加载"""
        try:
            logger.info("🔄 开始滚动页面...")
            scroll_pause_time = 2
            max_scrolls = 6

            for scroll_num in range(max_scrolls):
                self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                logger.info(f"📜 第 {scroll_num + 1}/{max_scrolls} 次滚动")
                time.sleep(scroll_pause_time)

                # 稍微向上滚动触发懒加载
                self.driver.execute_script("window.scrollBy(0, -100);")
                time.sleep(0.5)

            logger.info("✅ 页面滚动完成")

        except Exception as e:
            logger.warning(f"滚动页面时出错: {str(e)}")

    def _go_to_next_page(self) -> bool:
        """翻到下一页"""
        try:
            # 获取翻页前的商品标题用于验证
            check_index = 4
            product_title_before = None
            try:
                product_title_before = self.driver.execute_script(f"""
                    var items = document.querySelectorAll("[class*='goods-info'], [class*='goodsItem'], [class*='search-result-item']");
                    if (items.length > {check_index}) {{
                        var titleElem = items[{check_index}].querySelector("[class*='title'], [class*='name'], a");
                        if (titleElem) return titleElem.textContent.trim().substring(0, 50);
                    }}
                    return null;
                """)
                if product_title_before:
                    logger.info(f"📝 翻页前商品: {product_title_before[:30]}...")
            except:
                pass

            # 滚动到页面底部
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(1)

            # 尝试点击下一页按钮
            next_page_selectors = [
                "[class*='pagination'] [class*='next']",
                "button[class*='next']",
                "a[class*='next']",
                "[class*='page'] [class*='next']",
                "//button[contains(text(),'下一页')]",
                "//a[contains(text(),'下一页')]",
            ]

            clicked = False
            for selector in next_page_selectors:
                try:
                    if selector.startswith("//"):
                        btns = self.driver.find_elements(By.XPATH, selector)
                    else:
                        btns = self.driver.find_elements(By.CSS_SELECTOR, selector)

                    for btn in btns:
                        if btn.is_displayed() and btn.is_enabled():
                            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
                            time.sleep(0.5)
                            self.driver.execute_script("arguments[0].click();", btn)
                            clicked = True
                            logger.info(f"✅ 点击了下一页按钮")
                            break
                    if clicked:
                        break
                except:
                    continue

            # 如果没有找到按钮，尝试滚动加载更多（拼多多可能是无限滚动）
            if not clicked:
                logger.info("📜 未找到下一页按钮，尝试滚动加载更多...")
                for _ in range(5):
                    self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                    time.sleep(1.5)

            # 等待内容加载
            time.sleep(3)
            self.driver.execute_script("window.scrollTo(0, 0);")
            time.sleep(1)

            # 验证翻页是否成功
            if product_title_before:
                for attempt in range(3):
                    try:
                        product_title_after = self.driver.execute_script(f"""
                            var items = document.querySelectorAll("[class*='goods-info'], [class*='goodsItem'], [class*='search-result-item']");
                            if (items.length > {check_index}) {{
                                var titleElem = items[{check_index}].querySelector("[class*='title'], [class*='name'], a");
                                if (titleElem) return titleElem.textContent.trim().substring(0, 50);
                            }}
                            return null;
                        """)

                        if product_title_after and product_title_before != product_title_after:
                            logger.info(f"✅ 翻页验证成功！")
                            return True

                        time.sleep(1)
                    except:
                        pass

            return True  # 即使验证失败也继续

        except Exception as e:
            logger.warning(f"翻页时出错: {str(e)}")
            return False

    def _extract_products(self, max_results: int) -> List[Dict]:
        """提取商品数据"""
        products = []

        try:
            # 拼多多首页商品容器选择器（基于实际HTML结构）
            container_selectors = [
                ".goods-group .goods",  # 首页专题区域的商品
                ".content-group .goods",
                "[class*='goods-list'] .goods",
                ".goods",  # 通用商品选择器
            ]

            items = []
            selector_used = None

            for selector in container_selectors:
                try:
                    found_items = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    if found_items and len(found_items) > len(items):
                        items = found_items
                        selector_used = selector
                        logger.info(f"✅ 使用选择器 '{selector}' 找到 {len(items)} 个商品元素")
                except:
                    continue

            if not items:
                logger.warning("⚠️ 未找到商品元素")
                return []

            logger.info(f"📦 准备提取 {min(len(items), max_results)} 个商品...")

            for idx, item in enumerate(items[:max_results]):
                try:
                    product = self._extract_single_product(item)
                    if product:
                        products.append(product)
                        if (idx + 1) % 10 == 0:
                            logger.info(f"已成功提取 {len(products)}/{idx + 1} 个商品")
                except Exception as e:
                    logger.debug(f"提取第 {idx + 1} 个商品时出错: {str(e)}")
                    continue

            logger.info(f"✅ 商品提取完成：成功 {len(products)}/{min(len(items), max_results)} 个")

        except Exception as e:
            logger.error(f"提取商品列表时出错: {str(e)}")

        return products

    def _extract_single_product(self, item) -> Dict:
        """提取单个商品数据"""
        product = {}

        try:
            # 提取标题 - 拼多多首页结构: .title 类
            title_selectors = [
                ".title",  # 拼多多首页商品标题
                "[class*='title']",
                "[class*='name']",
                "a[title]",
            ]
            title = None
            for selector in title_selectors:
                try:
                    title_elem = item.find_element(By.CSS_SELECTOR, selector)
                    title = title_elem.text.strip() or title_elem.get_attribute("title")
                    if title and len(title) > 3:  # 确保标题有效
                        break
                except:
                    continue

            if not title:
                return None

            product['title'] = title

            # 提取价格 - 拼多多首页结构: .group-price 或 .price
            price_text = None
            try:
                # 首先尝试获取团购价
                price_elem = item.find_element(By.CSS_SELECTOR, ".group-price")
                price_text = price_elem.text.strip()
            except:
                pass

            if not price_text:
                # 尝试其他价格选择器
                price_selectors = [
                    ".price",
                    "[class*='price']",
                ]
                for selector in price_selectors:
                    try:
                        price_elem = item.find_element(By.CSS_SELECTOR, selector)
                        price_text = price_elem.text.strip()
                        if price_text and any(c.isdigit() for c in price_text):
                            break
                    except:
                        continue

            if price_text:
                # 清理价格文本，提取数字
                price_str = ''.join(filter(lambda x: x.isdigit() or x == '.', price_text.split()[0] if price_text else ''))
                try:
                    product['price'] = float(price_str) if price_str else 0.0
                except ValueError:
                    product['price'] = 0.0
            else:
                product['price'] = 0.0

            # 提取链接 - 尝试获取父级a标签链接
            url = None
            try:
                # 首先检查商品元素的父级是否有链接
                parent = item.find_element(By.XPATH, "..")
                if parent.tag_name == 'a':
                    url = parent.get_attribute('href')
            except:
                pass

            if not url:
                try:
                    link_elem = item.find_element(By.CSS_SELECTOR, "a[href]")
                    url = link_elem.get_attribute('href')
                except:
                    pass

            # 如果仍然没有链接，使用商品标题生成搜索链接
            if not url:
                # 使用拼多多商品标题生成一个占位链接
                import urllib.parse
                url = f"https://mobile.yangkeduo.com/search_result.html?search_key={urllib.parse.quote(title[:20])}"

            if url:
                if url.startswith('//'):
                    url = 'https:' + url
                elif not url.startswith('http'):
                    url = 'https://www.pinduoduo.com' + url
                product['url'] = url
            else:
                return None

            # 提取原价（市场价）
            try:
                market_price_elem = item.find_element(By.CSS_SELECTOR, ".market-price")
                product['market_price'] = market_price_elem.text.strip()
            except:
                product['market_price'] = None

            product['sales'] = None
            product['shop_name'] = None
            product['reviews_count'] = None
            product['source'] = 'pinduoduo'

            if product.get('title') and product.get('price', 0) > 0:
                logger.debug(f"商品提取成功: {product['title'][:30]}... 价格: {product['price']}")
                return product
            else:
                return None

        except Exception as e:
            logger.debug(f"提取商品数据时出错: {str(e)}")
            return None
