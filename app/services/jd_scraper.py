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


class JDScraper:
    """京东商品爬虫"""

    def __init__(self):
        self.driver = None
        cookie_path = os.path.join(os.getcwd(), "jd_cookies.pkl")
        self.cookie_manager = CookieManager(cookie_file=cookie_path)
        logger.info(f"🍪 京东Cookie文件路径: {cookie_path}")
        if os.path.exists(cookie_path):
            logger.info(f"🍪 Cookie文件存在")
        else:
            logger.info(f"🍪 Cookie文件不存在，可能需要登录")

    def search_products(self, keyword: str, max_results: int = None) -> List[Dict]:
        """
        搜索京东商品

        Args:
            keyword: 搜索关键词
            max_results: 最大结果数量

        Returns:
            商品列表
        """
        if max_results is None:
            max_results = settings.max_products

        logger.info(f"🎯 京东搜索参数: keyword={keyword}, max_results={max_results}")
        products = []

        try:
            # 创建driver
            logger.info(f"正在创建Chrome driver...")
            self.driver = SeleniumHelper.create_driver(
                user_data_dir=settings.chrome_user_data_dir
            )
            logger.info("Chrome driver创建成功")

            # 先访问京东首页建立session
            logger.info("ℹ️ 访问京东首页建立session...")
            self.driver.get("https://www.jd.com")
            time.sleep(random.uniform(3, 5))

            # 尝试加载cookies
            if self.cookie_manager.load_cookies(self.driver):
                logger.info("✅ 已加载保存的cookies")
                self.driver.refresh()
                time.sleep(2)

            # 模拟一些人类行为
            self.driver.execute_script("window.scrollBy(0, 300);")
            time.sleep(1)
            self.driver.execute_script("window.scrollTo(0, 0);")
            time.sleep(1)

            # 京东搜索URL - 使用主站搜索
            import urllib.parse
            encoded_keyword = urllib.parse.quote(keyword)
            search_url = f"https://search.jd.com/Search?keyword={encoded_keyword}&enc=utf-8&wq={encoded_keyword}"
            logger.info(f"正在访问京东搜索页面: {search_url}")

            try:
                self.driver.get(search_url)
                logger.info("✅ 页面加载完成")
            except Exception as e:
                logger.warning(f"⚠️ 页面加载超时，继续尝试: {str(e)}")

            current_url = self.driver.current_url
            logger.info(f"📍 当前页面URL: {current_url}")

            time.sleep(random.uniform(2, 4))

            # 检测是否需要登录（京东搜索现在需要登录）
            if self._check_login_required():
                logger.warning("=" * 60)
                logger.warning("⚠️  京东需要登录才能搜索商品！")
                logger.warning("请在打开的Chrome窗口中完成以下操作：")
                logger.warning("  1. 完成验证（如有滑块或验证码）")
                logger.warning("  2. 登录京东账号（可使用手机扫码）")
                logger.warning("登录后将自动继续...")
                logger.warning("=" * 60)

                login_wait_time = 60  # 缩短等待时间
                logger.info(f"等待登录，最多等待{login_wait_time}秒...")

                login_success = False
                for i in range(login_wait_time):
                    time.sleep(1)
                    if not self._check_login_required():
                        logger.info("✅ 检测到登录成功！")
                        login_success = True
                        break
                    if (i + 1) % 10 == 0:
                        logger.info(f"⏳ 已等待 {i + 1} 秒，请尽快完成登录...")

                if not login_success:
                    logger.error("❌ 登录超时，请手动运行一次登录后再试")
                    logger.info("💡 提示：您也可以先手动打开浏览器登录京东，然后再运行此脚本")
                    return []

                time.sleep(3)
                self.cookie_manager.save_cookies(self.driver)
                logger.info("✅ Cookies已保存，下次运行将自动使用")

                self.driver.get(search_url)
                time.sleep(random.uniform(2, 4))

            # 抓取多页商品 - 根据需要的数量动态计算页数
            products_per_page = 60  # 京东每页约60个商品
            max_pages = max(10, (max_results // products_per_page) + 2)  # 至少10页
            current_page = 1

            logger.info(f"🎯 目标: {max_results} 个商品，预计需要 {max_pages} 页")

            while current_page <= max_pages and len(products) < max_results:
                logger.info(f"📄 正在抓取第 {current_page}/{max_pages} 页商品...")

                # 等待商品列表加载
                try:
                    WebDriverWait(self.driver, 15).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, "#J_goodsList .gl-item, .gl-warp .gl-item, [class*='goods-list'] li"))
                    )
                    logger.info("✅ 商品列表加载成功")
                except TimeoutException:
                    logger.warning("⚠️ 等待商品列表超时，尝试继续解析")

                # 滚动页面加载更多商品（京东懒加载）
                self._scroll_page()

                # 提取商品
                page_products = self._extract_products(products_per_page)

                if not page_products:
                    logger.warning(f"⚠️ 第 {current_page} 页未提取到商品，停止翻页")
                    break

                products.extend(page_products)
                logger.info(f"📊 第 {current_page}/{max_pages} 页提取了 {len(page_products)} 个商品，累计: {len(products)} 个")

                # 检查是否已达到目标数量
                if len(products) >= max_results:
                    logger.info(f"✅ 已达到目标数量 {max_results}，停止抓取")
                    break

                # 翻页
                current_page += 1
                if current_page <= max_pages and len(products) < max_results:
                    delay = random.uniform(3, 6)
                    logger.info(f"⏳ 等待 {delay:.1f} 秒后翻到第 {current_page} 页...")
                    time.sleep(delay)

                    if not self._go_to_next_page():
                        logger.warning("⚠️ 翻页失败，停止抓取")
                        break

                    time.sleep(random.uniform(2, 4))

            logger.info(f"✅ 抓取完成！共提取 {len(products)} 个商品（{current_page - 1} 页）")

            if len(products) > 0:
                try:
                    self.cookie_manager.save_cookies(self.driver)
                    logger.info("💾 已保存cookies供下次使用")
                except Exception as e:
                    logger.warning(f"保存cookies失败: {str(e)}")

        except Exception as e:
            logger.error(f"爬取京东商品时出错: {str(e)}")
            import traceback
            logger.debug(traceback.format_exc())

        finally:
            if self.driver:
                logger.info("ℹ️ Chrome将保持打开状态")

        return products

    def _check_login_required(self) -> bool:
        """检查是否需要登录或验证"""
        try:
            current_url = self.driver.current_url
            logger.debug(f"当前URL: {current_url}")

            # 检查是否有商品列表（优先检查，如果有商品说明不需要登录）
            try:
                items = self.driver.find_elements(By.CSS_SELECTOR, "#J_goodsList .gl-item, .gl-warp .gl-item, .goods-list-v2 .gl-item")
                if len(items) >= 3:
                    logger.info(f"✅ 找到 {len(items)} 个商品元素，无需登录")
                    return False
            except:
                pass

            # 检查是否在搜索结果页面
            if 'search.jd.com' in current_url:
                time.sleep(2)
                try:
                    items = self.driver.find_elements(By.CSS_SELECTOR, "#J_goodsList .gl-item, .gl-warp .gl-item")
                    if len(items) >= 1:
                        logger.info(f"✅ 搜索页面已加载，找到 {len(items)} 个商品")
                        return False
                except:
                    pass

            # 检查是否被重定向到风险验证页面或登录页面
            if 'cfe.m.jd.com' in current_url or 'risk_handler' in current_url or 'passport.jd.com' in current_url:
                return True

            # 如果URL不是搜索页面，可能需要登录
            if 'search.jd.com' not in current_url:
                return True

            return False

        except Exception as e:
            logger.warning(f"检查登录状态时出错: {str(e)}")
            return False

    def _scroll_page(self):
        """滚动页面以触发懒加载（京东下半页需要滚动才会加载）"""
        try:
            logger.info("🔄 开始滚动页面...")

            initial_items = len(self.driver.find_elements(By.CSS_SELECTOR, "#J_goodsList .gl-item, .gl-warp .gl-item"))
            logger.info(f"初始商品数量: {initial_items}")

            scroll_pause_time = 2
            max_scrolls = 6

            for scroll_num in range(max_scrolls):
                self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                logger.info(f"📜 第 {scroll_num + 1}/{max_scrolls} 次滚动")
                time.sleep(scroll_pause_time)

                current_items = len(self.driver.find_elements(By.CSS_SELECTOR, "#J_goodsList .gl-item, .gl-warp .gl-item"))
                logger.info(f"当前商品数量: {current_items}")

                # 稍微向上滚动
                self.driver.execute_script("window.scrollBy(0, -100);")
                time.sleep(0.5)

            final_items = len(self.driver.find_elements(By.CSS_SELECTOR, "#J_goodsList .gl-item, .gl-warp .gl-item"))
            logger.info(f"✅ 滚动完成，商品数量: {initial_items} -> {final_items}")

        except Exception as e:
            logger.warning(f"滚动页面时出错: {str(e)}")

    def _go_to_next_page(self) -> bool:
        """翻到下一页"""
        try:
            # 获取翻页前的商品标题
            check_index = 4
            product_title_before = None
            try:
                items = self.driver.find_elements(By.CSS_SELECTOR, "#J_goodsList .gl-item, .gl-warp .gl-item")
                if len(items) > check_index:
                    title_elem = items[check_index].find_element(By.CSS_SELECTOR, ".p-name a em, .p-name a")
                    product_title_before = title_elem.text.strip()[:50]
                    logger.info(f"📝 翻页前商品: {product_title_before[:30]}...")
            except Exception as e:
                logger.debug(f"获取翻页前商品标题失败: {e}")

            # 滚动到页面底部
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(1)

            # 获取当前页码
            page_before = "1"
            try:
                current_page_elem = self.driver.find_element(By.CSS_SELECTOR, "#J_bottomPage .curr, .p-num .curr, [class*='pn-current']")
                page_before = current_page_elem.text.strip()
                logger.info(f"📄 点击前页码: {page_before}")
            except:
                pass

            # 点击下一页按钮
            next_page_selectors = [
                "#J_bottomPage .pn-next",  # 京东标准下一页
                ".p-num .pn-next",
                "a.pn-next",
                "[class*='pn-next']",
                "//a[contains(text(),'下一页')]",
            ]

            clicked = False
            for selector in next_page_selectors:
                try:
                    if selector.startswith("//"):
                        btn = self.driver.find_element(By.XPATH, selector)
                    else:
                        btn = self.driver.find_element(By.CSS_SELECTOR, selector)

                    if btn.is_displayed():
                        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
                        time.sleep(0.5)

                        # 检查是否被禁用
                        btn_class = btn.get_attribute("class") or ""
                        if "disabled" in btn_class or "pn-end" in btn_class:
                            logger.warning("⚠️ 下一页按钮已禁用，已到最后一页")
                            return False

                        self.driver.execute_script("arguments[0].click();", btn)
                        clicked = True
                        logger.info(f"✅ 点击了下一页按钮")
                        break
                except Exception as e:
                    logger.debug(f"选择器 {selector} 失败: {e}")
                    continue

            if not clicked:
                logger.warning("⚠️ 未找到下一页按钮")
                return False

            # 等待页码变化
            try:
                def page_changed(driver):
                    try:
                        elem = driver.find_element(By.CSS_SELECTOR, "#J_bottomPage .curr, .p-num .curr, [class*='pn-current']")
                        return elem.text.strip() != page_before
                    except:
                        return False

                WebDriverWait(self.driver, 10).until(page_changed)
                new_page = self.driver.find_element(By.CSS_SELECTOR, "#J_bottomPage .curr, .p-num .curr, [class*='pn-current']").text.strip()
                logger.info(f"✅ 页码已变化: {page_before} -> {new_page}")
            except:
                logger.warning("⚠️ 等待页码变化超时")

            # 等待页面加载
            time.sleep(3)
            self.driver.execute_script("window.scrollTo(0, 0);")
            time.sleep(1)

            # 验证翻页
            if product_title_before:
                for attempt in range(3):
                    try:
                        items = self.driver.find_elements(By.CSS_SELECTOR, "#J_goodsList .gl-item, .gl-warp .gl-item")
                        if len(items) > check_index:
                            title_elem = items[check_index].find_element(By.CSS_SELECTOR, ".p-name a em, .p-name a")
                            product_title_after = title_elem.text.strip()[:50]
                            logger.info(f"📝 翻页后商品: {product_title_after[:30]}...")

                            if product_title_before != product_title_after:
                                logger.info(f"✅ 翻页验证成功！")
                                return True

                        time.sleep(1)
                    except:
                        pass

            return True

        except Exception as e:
            logger.warning(f"翻页时出错: {str(e)}")
            return False

    def _extract_products(self, max_results: int) -> List[Dict]:
        """提取商品数据"""
        products = []

        try:
            # 京东商品容器选择器
            container_selectors = [
                "#J_goodsList .gl-item",  # 标准商品列表
                ".gl-warp .gl-item",
                "[class*='goods-list'] li",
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
            # 提取标题
            title = None
            try:
                title_elem = item.find_element(By.CSS_SELECTOR, ".p-name a em, .p-name a")
                title = title_elem.text.strip() or title_elem.get_attribute("title")
            except:
                pass

            if not title:
                return None

            product['title'] = title

            # 提取价格
            try:
                price_elem = item.find_element(By.CSS_SELECTOR, ".p-price strong i, .p-price i")
                price_text = price_elem.text.strip()
                product['price'] = float(price_text) if price_text else 0.0
            except:
                product['price'] = 0.0

            # 提取链接
            url = None
            try:
                link_elem = item.find_element(By.CSS_SELECTOR, ".p-name a, .p-img a")
                url = link_elem.get_attribute('href')
            except:
                pass

            if url:
                if url.startswith('//'):
                    url = 'https:' + url
                product['url'] = url
            else:
                return None

            # 提取评论数
            try:
                comment_elem = item.find_element(By.CSS_SELECTOR, ".p-commit a")
                product['reviews_count'] = comment_elem.text.strip()
            except:
                product['reviews_count'] = None

            # 提取店铺名称
            try:
                shop_elem = item.find_element(By.CSS_SELECTOR, ".p-shop a, .p-shopnum a")
                product['shop_name'] = shop_elem.text.strip()
            except:
                product['shop_name'] = None

            product['sales'] = None
            product['source'] = 'jd'

            if product.get('title') and product.get('url') and product.get('price', 0) > 0:
                logger.debug(f"商品提取成功: {product['title'][:30]}... 价格: {product['price']}")
                return product
            else:
                return None

        except Exception as e:
            logger.debug(f"提取商品数据时出错: {str(e)}")
            return None
