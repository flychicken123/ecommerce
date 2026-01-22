"""
1688 (阿里巴巴1688) 商品爬虫

1688是阿里巴巴旗下的B2B批发平台，支持商品搜索。
注意：1688搜索功能需要登录（使用淘宝账号）
"""

import time
import random
from typing import List, Dict
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from loguru import logger
from app.utils.selenium_helper import SeleniumHelper
from app.config import settings
from app.services.cookie_manager import CookieManager
import os
import urllib.parse


class Alibaba1688Scraper:
    """1688商品爬虫"""

    def __init__(self):
        self.driver = None
        # 1688使用独立的Chrome profile目录
        self.profile_dir = os.path.join(os.getcwd(), "chrome_profile_1688")
        logger.info(f"📁 1688 Chrome profile路径: {self.profile_dir}")
        if os.path.exists(self.profile_dir):
            logger.info(f"📁 Profile目录存在，可能已登录")
        else:
            logger.info(f"📁 Profile目录不存在，首次使用需要登录")

    def search_products(self, keyword: str, max_results: int = None) -> List[Dict]:
        """
        搜索1688商品

        Args:
            keyword: 搜索关键词
            max_results: 最大结果数量

        Returns:
            商品列表
        """
        if max_results is None:
            max_results = settings.max_products

        logger.info(f"🎯 1688搜索参数: keyword={keyword}, max_results={max_results}")
        products = []

        try:
            # 创建driver - 使用独立的持久化profile保存登录状态
            logger.info(f"正在创建Chrome driver...")
            self.driver = SeleniumHelper.create_driver(
                user_data_dir=self.profile_dir  # 使用独立profile保存登录状态
            )
            logger.info("Chrome driver创建成功")

            # 访问1688首页
            logger.info(f"🔍 正在访问1688首页...")
            self.driver.get("https://www.1688.com/")
            time.sleep(3)

            # 在搜索框中输入关键词
            logger.info(f"🔍 在搜索框输入关键词: {keyword}")
            search_input = None
            search_selectors = [
                "input[name='keywords']",
                "input.search-input",
                "#alisearch-input",
                "input[placeholder*='搜索']",
                ".searchbar input",
                "input[type='text']",
            ]

            for selector in search_selectors:
                try:
                    inputs = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for inp in inputs:
                        if inp.is_displayed():
                            search_input = inp
                            logger.info(f"✅ 找到搜索框: {selector}")
                            break
                    if search_input:
                        break
                except:
                    continue

            if not search_input:
                logger.error("❌ 未找到搜索框")
                return []

            # 清空并输入关键词
            search_input.clear()
            search_input.send_keys(keyword)
            time.sleep(1)

            # 点击搜索按钮
            search_btn = self.driver.find_element(By.CSS_SELECTOR, ".input-button")
            search_btn.click()
            time.sleep(3)

            # 搜索结果在新标签页打开，切换到新标签页
            if len(self.driver.window_handles) > 1:
                self.driver.switch_to.window(self.driver.window_handles[-1])
                logger.info("✅ 切换到搜索结果标签页")
            time.sleep(3)

            # 检查是否被重定向到登录页面
            current_url = self.driver.current_url
            if 'login' in current_url.lower() or 'passport' in current_url.lower():
                logger.warning("⚠️ 1688需要登录才能搜索商品")
                logger.info("=" * 60)
                logger.info("🔐 请在浏览器窗口中登录您的淘宝/1688账号")
                logger.info("   登录完成后会自动继续抓取")
                logger.info("   ⏳ 等待时间: 60秒")
                logger.info("=" * 60)

                # 等待用户登录
                for i in range(60):
                    time.sleep(1)
                    current_url = self.driver.current_url
                    # 检查是否已离开登录页面
                    if 'login' not in current_url.lower() and 'passport' not in current_url.lower():
                        logger.info("✅ 检测到登录成功！")
                        # 重新访问搜索页面
                        self.driver.get(search_url)
                        time.sleep(5)
                        break
                    if i % 10 == 0 and i > 0:
                        logger.info(f"⏳ 等待登录中... 剩余 {60 - i} 秒")

            # 再次检查是否仍在登录页
            current_url = self.driver.current_url
            if 'login' in current_url.lower() or 'passport' in current_url.lower():
                logger.error("❌ 登录超时，请重新运行并完成登录")
                return []

            # 等待搜索结果加载
            try:
                WebDriverWait(self.driver, 15).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "[class*='offer'], [class*='card'], [class*='item']"))
                )
            except TimeoutException:
                logger.warning("⚠️ 等待搜索结果超时")

            # 计算需要的页数
            products_per_page = 60  # 1688每页约60个商品
            max_pages = max(10, (max_results // products_per_page) + 2)
            current_page = 1

            logger.info(f"🎯 目标: {max_results} 个商品，预计需要 {max_pages} 页")

            seen_urls = set()  # 用于去重

            while current_page <= max_pages and len(products) < max_results:
                logger.info(f"📄 正在抓取第 {current_page}/{max_pages} 页...")

                # 滚动页面加载更多商品
                self._scroll_page()

                # 提取商品
                page_products = self._extract_products(max_results - len(products))

                # 去重并添加
                new_products = 0
                for p in page_products:
                    url = p.get('url', '')
                    if url and url not in seen_urls:
                        seen_urls.add(url)
                        products.append(p)
                        new_products += 1

                logger.info(f"📊 第 {current_page} 页提取了 {new_products} 个新商品，累计: {len(products)} 个")

                # 检查是否已达到目标数量
                if len(products) >= max_results:
                    logger.info(f"✅ 已达到目标数量 {max_results}，停止抓取")
                    break

                # 翻页
                if current_page < max_pages:
                    if not self._go_to_next_page():
                        logger.warning("⚠️ 翻页失败，停止抓取")
                        break

                current_page += 1
                time.sleep(random.uniform(2, 4))

            logger.info(f"✅ 抓取完成！共提取 {len(products)} 个商品")

        except Exception as e:
            logger.error(f"爬取1688商品时出错: {str(e)}")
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
                items = self.driver.find_elements(By.CSS_SELECTOR, "[class*='offer'], [class*='card']")
                if len(items) >= 3:
                    logger.info(f"✅ 找到 {len(items)} 个商品元素，无需登录")
                    return False
            except:
                pass

            # 检查是否有登录提示
            page_source = self.driver.page_source
            login_indicators = ["请登录", "立即登录", "扫码登录", "会员登录", "登录阿里巴巴"]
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
            scroll_pause_time = 1.5
            max_scrolls = 5

            for scroll_num in range(max_scrolls):
                self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                logger.info(f"📜 第 {scroll_num + 1}/{max_scrolls} 次滚动")
                time.sleep(scroll_pause_time)

                # 稍微向上滚动触发懒加载
                self.driver.execute_script("window.scrollBy(0, -200);")
                time.sleep(0.5)

            logger.info("✅ 页面滚动完成")

        except Exception as e:
            logger.warning(f"滚动页面时出错: {str(e)}")

    def _go_to_next_page(self) -> bool:
        """翻到下一页"""
        try:
            # 滚动到页面底部
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(1)

            # 尝试点击下一页按钮
            next_page_selectors = [
                ".fui-next",
                ".next-btn",
                "[class*='next']",
                "a.fui-paging-num + a",
                "//a[contains(text(),'下一页')]",
                "//button[contains(text(),'下一页')]",
                ".sm-pagination-next",
                "[class*='pagination'] [class*='next']",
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
                            # 检查是否是禁用状态
                            class_name = btn.get_attribute('class') or ''
                            if 'disabled' in class_name.lower():
                                continue

                            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
                            time.sleep(0.5)
                            self.driver.execute_script("arguments[0].click();", btn)
                            clicked = True
                            logger.info(f"✅ 点击了下一页按钮")
                            break
                    if clicked:
                        break
                except Exception as e:
                    logger.debug(f"尝试选择器 {selector} 时出错: {str(e)}")
                    continue

            if clicked:
                # 等待页面加载
                time.sleep(3)
                return True
            else:
                logger.warning("⚠️ 未找到下一页按钮")
                return False

        except Exception as e:
            logger.warning(f"翻页时出错: {str(e)}")
            return False

    def _extract_products(self, max_results: int) -> List[Dict]:
        """提取商品数据"""
        products = []

        try:
            # 方法1: 尝试找商品链接并向上查找容器
            detail_links = self.driver.find_elements(By.CSS_SELECTOR, "a[href*='detail.1688.com']")
            logger.info(f"📦 找到 {len(detail_links)} 个商品详情链接")

            if detail_links:
                # 通过链接提取商品信息
                seen_urls = set()
                for link in detail_links[:max_results * 2]:  # 多取一些以防去重后不够
                    if len(products) >= max_results:
                        break

                    try:
                        href = link.get_attribute('href')
                        if not href or href in seen_urls:
                            continue
                        seen_urls.add(href)

                        # 尝试向上找包含价格和标题的容器
                        product = self._extract_from_link(link)
                        if product:
                            products.append(product)
                    except Exception as e:
                        logger.debug(f"从链接提取商品时出错: {str(e)}")
                        continue

            # 方法2: 如果链接方法效果不好，尝试容器选择器
            if len(products) < max_results // 2:
                logger.info("🔄 尝试使用容器选择器...")
                container_selectors = [
                    ".sm-offer-item",
                    ".offer-card",
                    "[class*='offerCard']",
                    "[class*='offer-item']",
                    ".space-offer-card-box",
                ]

                items = []
                for selector in container_selectors:
                    try:
                        found_items = self.driver.find_elements(By.CSS_SELECTOR, selector)
                        if found_items and len(found_items) > len(items):
                            items = found_items
                            logger.info(f"✅ 使用选择器 '{selector}' 找到 {len(items)} 个商品元素")
                    except:
                        continue

                for idx, item in enumerate(items[:max_results - len(products)]):
                    try:
                        product = self._extract_single_product(item)
                        if product and product.get('url') not in [p.get('url') for p in products]:
                            products.append(product)
                    except:
                        continue

            logger.info(f"✅ 商品提取完成：成功 {len(products)} 个")

        except Exception as e:
            logger.error(f"提取商品列表时出错: {str(e)}")

        return products

    def _extract_from_link(self, link) -> Dict:
        """从商品链接提取商品信息"""
        try:
            href = link.get_attribute('href')
            if not href or 'detail.1688.com' not in href:
                return None

            product = {'url': href, 'source': '1688'}

            # 获取链接文本作为标题
            title = link.text.strip() or link.get_attribute('title')

            # 如果链接本身没有文本，尝试向上查找
            if not title or len(title) < 5:
                parent = link
                for _ in range(5):
                    try:
                        parent = parent.find_element(By.XPATH, '..')
                        # 在父元素中查找标题
                        for sel in ['[class*="title"]', '[class*="subject"]', '[class*="name"]']:
                            try:
                                title_elem = parent.find_element(By.CSS_SELECTOR, sel)
                                title = title_elem.text.strip() or title_elem.get_attribute('title')
                                if title and len(title) > 5:
                                    break
                            except:
                                continue
                        if title and len(title) > 5:
                            break
                    except:
                        break

            if not title or len(title) < 3:
                return None

            product['title'] = title[:200]  # 限制标题长度

            # 向上查找价格
            parent = link
            price = 0.0
            for _ in range(5):
                try:
                    parent = parent.find_element(By.XPATH, '..')
                    for sel in ['[class*="price"]', '.price']:
                        try:
                            price_elem = parent.find_element(By.CSS_SELECTOR, sel)
                            price_text = price_elem.text.strip()
                            if price_text and any(c.isdigit() for c in price_text):
                                # 清理价格文本
                                price_parts = price_text.replace('¥', '').replace('￥', '').split('-')
                                price_str = ''.join(filter(lambda x: x.isdigit() or x == '.', price_parts[0].strip()))
                                if price_str:
                                    price = float(price_str)
                                    break
                        except:
                            continue
                    if price > 0:
                        break
                except:
                    break

            product['price'] = price
            product['sales'] = None
            product['shop_name'] = None
            product['reviews_count'] = None
            product['image_url'] = None
            product['location'] = None

            # 尝试提取图片
            parent = link
            for _ in range(5):
                try:
                    parent = parent.find_element(By.XPATH, '..')
                    img_elem = parent.find_element(By.CSS_SELECTOR, "img[src*='cbu01.alicdn'], img[src*='1688']")
                    if img_elem:
                        img_src = img_elem.get_attribute('src') or img_elem.get_attribute('data-src')
                        if img_src:
                            if img_src.startswith('//'):
                                img_src = 'https:' + img_src
                            product['image_url'] = img_src
                            break
                except:
                    pass

            return product

        except Exception as e:
            logger.debug(f"从链接提取失败: {str(e)}")
            return None

    def _extract_single_product(self, item) -> Dict:
        """提取单个商品数据"""
        product = {}

        try:
            # 提取标题
            title_selectors = [
                ".title",
                "[class*='title']",
                "[class*='subject']",
                ".offer-title",
                "a[title]",
                "[class*='name']",
            ]
            title = None
            for selector in title_selectors:
                try:
                    title_elem = item.find_element(By.CSS_SELECTOR, selector)
                    title = title_elem.text.strip() or title_elem.get_attribute("title")
                    if title and len(title) > 3:
                        break
                except:
                    continue

            if not title:
                return None

            product['title'] = title

            # 提取价格
            price_text = None
            price_selectors = [
                ".sm-offer-priceNum",
                "[class*='price'] [class*='num']",
                "[class*='price']",
                ".price-num",
                ".offer-price",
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
                # 1688价格格式可能是: "¥\n1280\n700+件" 或 "¥10.00 - ¥20.00"
                import re
                # 移除¥符号，按换行分割，取第一个数字
                clean_text = price_text.replace('¥', '').replace('￥', '').strip()
                # 按换行或空格分割，找第一个纯数字
                parts = re.split(r'[\n\s]+', clean_text)
                price_str = ''
                for part in parts:
                    # 只取纯数字部分（可能有小数点）
                    match = re.match(r'^[\d.]+', part.strip())
                    if match:
                        price_str = match.group()
                        break
                try:
                    product['price'] = float(price_str) if price_str else 0.0
                except ValueError:
                    product['price'] = 0.0
            else:
                product['price'] = 0.0

            # 提取链接
            url = None
            try:
                link_elem = item.find_element(By.CSS_SELECTOR, "a[href*='detail.1688.com'], a[href*='offer']")
                url = link_elem.get_attribute('href')
            except:
                pass

            if not url:
                try:
                    link_elem = item.find_element(By.CSS_SELECTOR, "a[href]")
                    url = link_elem.get_attribute('href')
                except:
                    pass

            if url:
                if url.startswith('//'):
                    url = 'https:' + url
                elif not url.startswith('http'):
                    url = 'https://detail.1688.com' + url
                product['url'] = url
            else:
                return None

            # 提取销量/成交量
            try:
                sales_selectors = [
                    "[class*='sale']",
                    "[class*='deal']",
                    "[class*='trade']",
                ]
                for selector in sales_selectors:
                    try:
                        sales_elem = item.find_element(By.CSS_SELECTOR, selector)
                        sales_text = sales_elem.text.strip()
                        if sales_text:
                            product['sales'] = sales_text
                            break
                    except:
                        continue
            except:
                product['sales'] = None

            # 提取店铺名称
            try:
                shop_selectors = [
                    "[class*='company']",
                    "[class*='seller']",
                    "[class*='shop']",
                    "[class*='supplier']",
                ]
                for selector in shop_selectors:
                    try:
                        shop_elem = item.find_element(By.CSS_SELECTOR, selector)
                        shop_name = shop_elem.text.strip()
                        if shop_name and len(shop_name) > 1:
                            product['shop_name'] = shop_name
                            break
                    except:
                        continue
            except:
                product['shop_name'] = None

            # 提取起批量
            try:
                moq_selectors = [
                    "[class*='moq']",
                    "[class*='min-order']",
                    "[class*='起批']",
                ]
                for selector in moq_selectors:
                    try:
                        moq_elem = item.find_element(By.CSS_SELECTOR, selector)
                        product['min_order'] = moq_elem.text.strip()
                        break
                    except:
                        continue
            except:
                product['min_order'] = None

            product['reviews_count'] = None
            product['source'] = '1688'

            if product.get('title') and product.get('price', 0) > 0:
                logger.debug(f"商品提取成功: {product['title'][:30]}... 价格: {product['price']}")
                return product
            elif product.get('title') and product.get('url'):
                # 1688有些商品需要询价，价格为0也可以接受
                product['price'] = 0.0
                logger.debug(f"商品提取成功(无价格): {product['title'][:30]}...")
                return product
            else:
                return None

        except Exception as e:
            logger.debug(f"提取商品数据时出错: {str(e)}")
            return None
