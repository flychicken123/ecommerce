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


class TaobaoScraper:
    """淘宝商品爬虫"""

    def __init__(self):
        self.driver = None
        # 使用绝对路径保存cookies
        import os
        cookie_path = os.path.join(os.getcwd(), "taobao_cookies.pkl")
        self.cookie_manager = CookieManager(cookie_file=cookie_path)
        logger.info(f"🍪 Cookie文件路径: {cookie_path}")
        if os.path.exists(cookie_path):
            logger.info(f"🍪 Cookie文件存在")
        else:
            logger.info(f"🍪 Cookie文件不存在，需要登录")

    def search_products(self, keyword: str, max_results: int = None) -> List[Dict]:
        """
        搜索淘宝商品

        Args:
            keyword: 搜索关键词
            max_results: 最大结果数量

        Returns:
            商品列表
        """
        if max_results is None:
            max_results = settings.max_products

        logger.info(f"🎯 搜索参数: keyword={keyword}, max_results={max_results}")
        products = []

        try:
            # 创建driver (使用用户数据目录以保持登录状态)
            logger.info(f"正在创建Chrome driver，用户数据目录: {settings.chrome_user_data_dir}")
            self.driver = SeleniumHelper.create_driver(
                user_data_dir=settings.chrome_user_data_dir
            )
            logger.info("Chrome driver创建成功")

            # 先访问淘宝域名，然后加载cookies
            logger.info("ℹ️ 访问淘宝首页...")
            self.driver.get("https://www.taobao.com")
            time.sleep(2)

            # 尝试加载已保存的cookies
            if self.cookie_manager.load_cookies(self.driver):
                logger.info("✅ 已加载保存的cookies，刷新页面...")
                self.driver.refresh()
                time.sleep(2)

            # 构造淘宝搜索URL
            search_url = f"https://s.taobao.com/search?q={keyword}"
            logger.info(f"正在访问淘宝搜索页面: {search_url}")

            # 访问搜索页面
            logger.info("📡 正在加载页面...")
            try:
                self.driver.get(search_url)
                logger.info("✅ 页面加载完成")
            except Exception as e:
                logger.warning(f"⚠️ 页面加载超时，但继续尝试: {str(e)}")

            # 获取当前URL，检查是否成功访问
            current_url = self.driver.current_url
            logger.info(f"📍 当前页面URL: {current_url}")

            # 随机延迟，模拟人类行为
            time.sleep(random.uniform(2, 4))

            # 检测是否需要登录
            if self._check_login_required():
                logger.warning("=" * 60)
                logger.warning("⚠️  检测到需要登录淘宝！")
                logger.warning("请在打开的Chrome窗口中登录淘宝...")
                logger.warning("⚠️  重要：登录后不要关闭浏览器，等待系统自动保存cookies！")
                logger.warning("=" * 60)

                # 等待用户登录（最多等待180秒）
                login_wait_time = 180
                logger.info(f"⏳ 等待登录，最多等待{login_wait_time}秒（3分钟）...")
                logger.info("📱 请在Chrome窗口中完成登录操作")

                login_success = False
                for i in range(login_wait_time):
                    time.sleep(1)
                    # 检查是否已经登录成功
                    if not self._check_login_required():
                        logger.info("✅ 检测到登录成功！")
                        login_success = True
                        break

                    if (i + 1) % 10 == 0:
                        logger.info(f"已等待 {i + 1} 秒...")

                if not login_success:
                    logger.error("❌ 登录超时，请重新搜索")
                    return []

                # 等待确保登录状态稳定
                logger.info("等待10秒确保登录状态稳定...")
                time.sleep(10)

                # 保存cookies到文件
                logger.info("💾 保存登录cookies...")
                self.cookie_manager.save_cookies(self.driver)
                logger.info("✅ 登录成功！Cookies已保存")

                # 登录后重新访问搜索页面
                logger.info("重新访问搜索页面...")
                self.driver.get(search_url)
                time.sleep(random.uniform(2, 4))

            # 抓取多页商品 - 根据需要的数量动态计算页数
            products_per_page = 100  # 每页提取上限（淘宝每页约44-48个，但可能有更多）
            max_pages = max(15, (max_results // 44) + 3)  # 按每页44个估算页数
            current_page = 1
            consecutive_failures = 0  # 连续翻页失败计数
            max_consecutive_failures = 3  # 最大连续失败次数

            logger.info(f"🎯 目标: {max_results} 个商品，预计需要 {max_pages} 页（每页约{products_per_page}个）")

            while current_page <= max_pages and len(products) < max_results:
                logger.info(f"📄 正在抓取第 {current_page}/{max_pages} 页商品...")

                # 等待商品列表加载
                try:
                    WebDriverWait(self.driver, 15).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, "[class*='doubleCardWrapperAdapt'], [class*='doubleCard--'], .item"))
                    )
                    logger.info("✅ 商品列表加载成功")
                except TimeoutException:
                    logger.warning("⚠️  等待商品列表超时，尝试继续解析")

                # 滚动页面以加载更多商品
                self._scroll_page()

                # 提取本页所有商品
                page_products = self._extract_products(products_per_page)

                if not page_products:
                    logger.warning(f"⚠️  第 {current_page} 页未提取到商品，停止翻页")
                    break

                products.extend(page_products)
                logger.info(f"📊 第 {current_page}/{max_pages} 页提取了 {len(page_products)} 个商品，累计: {len(products)} 个")

                # 检查是否已达到目标数量
                if len(products) >= max_results:
                    logger.info(f"✅ 已达到目标数量 {max_results}，停止抓取")
                    break

                # 尝试翻到下一页
                current_page += 1
                if current_page <= max_pages and len(products) < max_results:
                    # 添加随机延迟，模拟人类行为
                    delay = random.uniform(3, 6)
                    logger.info(f"⏳ 等待 {delay:.1f} 秒后翻到第 {current_page} 页...")
                    time.sleep(delay)

                    # 尝试翻页，支持重试
                    page_success = False
                    for retry in range(3):
                        if self._go_to_next_page():
                            page_success = True
                            consecutive_failures = 0  # 重置失败计数
                            break
                        else:
                            logger.warning(f"⚠️  翻页尝试 {retry + 1}/3 失败")
                            if retry < 2:
                                # 刷新页面后重试
                                logger.info("🔄 刷新页面后重试...")
                                self.driver.refresh()
                                time.sleep(3)
                                self._scroll_page()  # 重新滚动加载

                    if not page_success:
                        consecutive_failures += 1
                        logger.warning(f"⚠️  翻页失败（连续失败 {consecutive_failures}/{max_consecutive_failures} 次）")

                        if consecutive_failures >= max_consecutive_failures:
                            logger.warning("⚠️  连续翻页失败次数过多，停止抓取")
                            break

                        # 尝试直接跳转到指定页码
                        if self._go_to_page_number(current_page):
                            logger.info(f"✅ 直接跳转到第 {current_page} 页成功")
                            consecutive_failures = 0
                        else:
                            logger.warning(f"⚠️  跳转到第 {current_page} 页也失败，继续尝试下一页")
                            continue

                    # 翻页后再等待一下
                    time.sleep(random.uniform(2, 4))

            logger.info(f"✅ 抓取完成！共提取 {len(products)} 个商品（{current_page - 1} 页）")

            # 如果成功提取了商品，保存当前的cookies供下次使用
            if len(products) > 0:
                try:
                    self.cookie_manager.save_cookies(self.driver)
                    logger.info("💾 已保存cookies供下次使用")
                except Exception as e:
                    logger.warning(f"保存cookies失败: {str(e)}")

            # 如果提取失败，保存页面HTML用于调试
            if len(products) == 0:
                logger.warning("未能提取任何商品，保持Chrome打开60秒以便检查...")
                logger.warning("请在Chrome窗口中右键点击商品 -> 检查元素，查看实际的HTML结构")
                logger.warning("记下商品标题、价格、链接的CSS类名")

                # 保存页面HTML到文件
                try:
                    page_source = self.driver.page_source
                    with open('taobao_debug.html', 'w', encoding='utf-8') as f:
                        f.write(page_source)
                    logger.warning("页面HTML已保存到 taobao_debug.html 文件，可以用浏览器打开查看")
                except Exception as e:
                    logger.error(f"保存HTML失败: {str(e)}")

                time.sleep(60)

        except Exception as e:
            logger.error(f"爬取淘宝商品时出错: {str(e)}")
            raise

        finally:
            # 不关闭driver，保持Chrome打开让用户查看结果
            # Chrome将在用户查看完结果后手动关闭
            if self.driver:
                logger.info("ℹ️  Chrome将保持打开状态，您可以在完成后手动关闭")
                # 不调用quit_driver，让Chrome保持打开

        return products

    def _check_login_required(self) -> bool:
        """
        检查当前页面是否需要登录

        Returns:
            是否需要登录
        """
        try:
            current_url = self.driver.current_url

            # 方法1: 检查URL是否是登录页面（最可靠）
            if 'login.taobao.com' in current_url.lower() or 'login.tmall.com' in current_url.lower():
                logger.info("🔒 URL显示为登录页面，需要登录")
                return True

            # 方法2: 检查是否有商品元素（有商品说明可以正常浏览）
            items = []
            try:
                items = self.driver.find_elements(By.CSS_SELECTOR, "[class*='doubleCardWrapperAdapt'], [class*='doubleCard--'], [class*='Card--']")
                if len(items) >= 5:
                    logger.info(f"✅ 找到 {len(items)} 个商品元素，无需登录")
                    return False
            except:
                pass

            # 方法3: 检查是否有强制登录的弹窗或遮罩
            page_source = self.driver.page_source

            # 这些是强制登录的标志（登录弹窗/页面）
            force_login_indicators = [
                "扫码登录",
                "密码登录",
                "验证码登录",
                "login-form",
                "J_loginIframe",
                "loginchina",
                "亲，请登录",
                "请登录"
            ]

            found_force_indicators = []
            for indicator in force_login_indicators:
                if indicator in page_source:
                    found_force_indicators.append(indicator)

            # 只要有1个强制登录指标就判定需要登录
            if len(found_force_indicators) >= 1:
                logger.info(f"🔒 检测到强制登录指标: {found_force_indicators}")
                return True

            # 方法4: 检查页面是否是空白或skeleton（骨架屏）
            # 如果页面太小或只有骨架屏，可能需要登录
            skeleton_indicators = ["boneClass", "skeleton", "loading"]
            has_skeleton = any(ind in page_source for ind in skeleton_indicators)

            # 如果有骨架屏但没有实际商品，可能需要登录
            if has_skeleton and len(items) < 5:
                logger.info(f"🔒 检测到骨架屏且商品数不足，可能需要登录")
                return True

            # 如果页面内容很少（可能是空白页），需要登录
            if len(page_source) < 50000 and len(items) < 5:
                logger.warning(f"⚠️ 页面内容较少({len(page_source)}字符)且无商品，可能需要登录")
                return True

            logger.info("✅ 未检测到强制登录要求")
            return False

        except Exception as e:
            logger.warning(f"检查登录状态时出错: {str(e)}")
            return False

    def _scroll_page(self):
        """滚动页面以触发懒加载"""
        try:
            logger.info("🔄 开始滚动页面以加载更多商品...")

            # 获取初始商品数量
            initial_items = len(self.driver.find_elements(By.CSS_SELECTOR, "[class*='doubleCardWrapperAdapt'], [class*='doubleCard--']"))
            logger.info(f"初始商品数量: {initial_items}")

            # 获取视口高度用于增量滚动
            viewport_height = self.driver.execute_script("return window.innerHeight")
            scroll_step = viewport_height * 0.8  # 每次滚动80%的视口高度

            # 分多次滚动，增量滚动更有效触发懒加载
            scroll_pause_time = 2
            max_scrolls = 12  # 增加滚动次数
            no_change_count = 0  # 连续无变化计数
            last_item_count = initial_items

            for scroll_num in range(max_scrolls):
                # 获取当前页面高度和滚动位置
                current_height = self.driver.execute_script("return document.body.scrollHeight")
                current_scroll = self.driver.execute_script("return window.pageYOffset")

                # 增量滚动（而不是直接滚到底部）
                target_scroll = min(current_scroll + scroll_step, current_height)
                self.driver.execute_script(f"window.scrollTo(0, {target_scroll});")

                # 等待页面加载
                time.sleep(scroll_pause_time)

                # 检查商品数量是否增加
                current_items = len(self.driver.find_elements(By.CSS_SELECTOR, "[class*='doubleCardWrapperAdapt'], [class*='doubleCard--']"))

                if current_items > last_item_count:
                    logger.info(f"📜 滚动 {scroll_num + 1}/{max_scrolls}: 商品 {last_item_count} -> {current_items} (+{current_items - last_item_count})")
                    no_change_count = 0
                    last_item_count = current_items
                else:
                    no_change_count += 1

                # 检查是否已经滚动到底部
                new_height = self.driver.execute_script("return document.body.scrollHeight")
                at_bottom = (target_scroll >= current_height - 100)

                # 如果到底部了，再滚动一次确保全部加载
                if at_bottom:
                    self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                    time.sleep(scroll_pause_time)

                    # 最后检查一次商品数量
                    final_check = len(self.driver.find_elements(By.CSS_SELECTOR, "[class*='doubleCardWrapperAdapt'], [class*='doubleCard--']"))
                    if final_check > current_items:
                        logger.info(f"📜 底部额外加载: {current_items} -> {final_check}")
                        current_items = final_check

                    # 如果高度不再变化且连续3次无新商品，停止滚动
                    if new_height == current_height and no_change_count >= 3:
                        logger.info(f"✅ 已到达页面底部，商品加载完成")
                        break

                # 小幅回滚触发更多懒加载
                if scroll_num % 3 == 2:
                    self.driver.execute_script("window.scrollBy(0, -200);")
                    time.sleep(0.5)
                    self.driver.execute_script("window.scrollBy(0, 250);")
                    time.sleep(0.5)

            # 滚动回顶部，然后再滚一遍确保没有遗漏
            self.driver.execute_script("window.scrollTo(0, 0);")
            time.sleep(1)

            # 快速滚动一遍确保所有商品都加载了
            for _ in range(3):
                self.driver.execute_script("window.scrollBy(0, window.innerHeight * 2);")
                time.sleep(1)

            # 最终商品数量
            final_items = len(self.driver.find_elements(By.CSS_SELECTOR, "[class*='doubleCardWrapperAdapt'], [class*='doubleCard--']"))
            logger.info(f"✅ 页面滚动完成，总共加载了 {final_items} 个商品（从 {initial_items} 增加到 {final_items}）")

        except Exception as e:
            logger.warning(f"滚动页面时出错: {str(e)}")

    def _go_to_next_page(self) -> bool:
        """
        翻到下一页

        Returns:
            是否成功翻页
        """
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC
        from selenium.common.exceptions import StaleElementReferenceException

        try:
            # 获取翻页前多个商品的标题用于验证（跳过可能的置顶推广商品）
            titles_before = []
            check_indices = [4, 9, 14, 19]  # 检查第5、10、15、20个商品
            try:
                items = self.driver.find_elements(By.CSS_SELECTOR, "[class*='doubleCardWrapperAdapt'], [class*='doubleCard--']")
                for idx in check_indices:
                    if len(items) > idx:
                        try:
                            title_elem = items[idx].find_element(By.CSS_SELECTOR, "[class*='title--']")
                            title = title_elem.text.strip()[:50]
                            if title:
                                titles_before.append(title)
                        except:
                            continue
                if titles_before:
                    logger.info(f"📝 翻页前商品标题样本: {titles_before[0][:30]}... (共{len(titles_before)}个样本)")
            except Exception as e:
                logger.debug(f"获取翻页前商品标题失败: {e}")

            # 滚动到页面底部找到分页控件
            logger.info("📜 滚动到页面底部查找分页控件...")
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(1.5)

            # 获取点击前的页码
            page_before = "1"
            try:
                page_display = self.driver.find_element(By.CSS_SELECTOR, ".next-pagination-display em")
                page_before = page_display.text.strip()
                logger.info(f"📄 点击前页码: {page_before}")
            except Exception as e:
                logger.debug(f"获取页码失败: {e}")

            # 查找底部的主分页控件（next-medium 是底部大分页，next-small是顶部小分页）
            # 优先使用底部分页
            clicked = False

            # 方法1: 点击底部分页的"下一页"按钮
            try:
                # 查找底部分页区域
                pagination_wrapper = self.driver.find_element(By.CSS_SELECTOR, ".pgWrap--RTFKoWa6, [class*='pgWrap']")
                logger.info("✅ 找到底部分页容器")

                # 在底部分页中找下一页按钮
                next_btn = pagination_wrapper.find_element(By.CSS_SELECTOR, ".next-next:not([disabled])")

                if next_btn and next_btn.is_displayed():
                    self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", next_btn)
                    time.sleep(0.5)

                    btn_label = next_btn.get_attribute("aria-label") or ""
                    logger.info(f"🔍 找到下一页按钮: aria-label='{btn_label}'")

                    # 使用JavaScript点击，更可靠
                    self.driver.execute_script("arguments[0].click();", next_btn)
                    clicked = True
                    logger.info("✅ 点击了底部分页的下一页按钮")
            except Exception as e:
                logger.debug(f"方法1失败: {e}")

            # 方法2: 如果方法1失败，尝试直接点击页码
            if not clicked:
                try:
                    # 获取当前页码
                    current_page_elem = self.driver.find_element(By.CSS_SELECTOR, ".next-pagination .next-current")
                    current_page = int(current_page_elem.text.strip())
                    next_page_num = current_page + 1
                    logger.info(f"📄 当前页码: {current_page}, 尝试点击页码 {next_page_num}")

                    # 点击下一页页码
                    page_btn = self.driver.find_element(By.CSS_SELECTOR, f"button[aria-label*='第{next_page_num}页']")
                    self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", page_btn)
                    time.sleep(0.3)
                    self.driver.execute_script("arguments[0].click();", page_btn)
                    clicked = True
                    logger.info(f"✅ 点击了页码 {next_page_num}")
                except Exception as e:
                    logger.debug(f"方法2失败: {e}")

            # 方法3: 使用通用选择器找下一页按钮
            if not clicked:
                selectors = [
                    ".next-pagination.next-medium .next-next:not([disabled])",
                    "button.next-next:not([disabled])",
                    "button[aria-label*='下一页']:not([disabled])",
                ]
                for selector in selectors:
                    try:
                        btns = self.driver.find_elements(By.CSS_SELECTOR, selector)
                        # 选择最后一个匹配的按钮（通常是底部分页）
                        for btn in reversed(btns):
                            if btn.is_displayed() and btn.is_enabled():
                                self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
                                time.sleep(0.3)
                                self.driver.execute_script("arguments[0].click();", btn)
                                clicked = True
                                logger.info(f"✅ 使用选择器 '{selector}' 点击了下一页")
                                break
                        if clicked:
                            break
                    except:
                        continue

            if not clicked:
                logger.warning("⚠️ 未能点击任何翻页按钮")
                return False

            # 等待页面内容更新 - 使用多种方法确认
            logger.info("⏳ 等待页面内容更新...")

            # 方法A: 等待页码显示变化
            try:
                def page_number_changed(driver):
                    try:
                        page_display = driver.find_element(By.CSS_SELECTOR, ".next-pagination-display em, .next-pagination .next-current")
                        current_page = page_display.text.strip()
                        return current_page != page_before
                    except:
                        return False

                WebDriverWait(self.driver, 10).until(page_number_changed)
                new_page = self.driver.find_element(By.CSS_SELECTOR, ".next-pagination-display em, .next-pagination .next-current").text.strip()
                logger.info(f"✅ 页码已变化: {page_before} -> {new_page}")
            except Exception as e:
                logger.warning(f"⚠️ 等待页码变化超时: {e}")

            # 等待一段时间让内容完全加载
            time.sleep(3)

            # 滚动回顶部
            self.driver.execute_script("window.scrollTo(0, 0);")
            time.sleep(1)

            # 验证翻页是否成功 - 使用多个商品标题进行验证
            max_attempts = 5
            for attempt in range(max_attempts):
                try:
                    # 使用JavaScript直接从DOM获取多个商品标题
                    titles_after = self.driver.execute_script("""
                        var items = document.querySelectorAll("[class*='doubleCardWrapperAdapt'], [class*='doubleCard--']");
                        var checkIndices = [4, 9, 14, 19];
                        var titles = [];
                        for (var i = 0; i < checkIndices.length; i++) {
                            var idx = checkIndices[i];
                            if (items.length > idx) {
                                var titleElem = items[idx].querySelector("[class*='title--']");
                                if (titleElem) {
                                    var title = titleElem.textContent.trim().substring(0, 50);
                                    if (title) titles.push(title);
                                }
                            }
                        }
                        return titles;
                    """)

                    if titles_before and titles_after:
                        # 计算有多少个标题发生了变化
                        changed_count = 0
                        for i, title_after in enumerate(titles_after):
                            if i < len(titles_before) and title_after != titles_before[i]:
                                changed_count += 1

                        logger.info(f"📝 验证 (尝试{attempt + 1}): {changed_count}/{len(titles_after)} 个标题发生变化")

                        # 如果超过一半的标题变化了，认为翻页成功
                        if changed_count >= len(titles_after) / 2 or changed_count >= 2:
                            logger.info(f"✅ 翻页验证成功！{changed_count}个商品标题已变化")
                            return True

                    # 如果没有titles_before，只检查是否有商品
                    if not titles_before and titles_after and len(titles_after) > 0:
                        logger.info(f"✅ 翻页验证成功（无前置标题对比，但检测到{len(titles_after)}个商品）")
                        return True

                    if attempt < max_attempts - 1:
                        logger.info(f"⏳ 第{attempt + 1}次验证: 内容未变化，等待...")
                        time.sleep(1.5)
                        # 滚动触发重新渲染
                        self.driver.execute_script("window.scrollBy(0, 300);")
                        time.sleep(0.5)
                        self.driver.execute_script("window.scrollTo(0, 0);")
                        time.sleep(1)
                except StaleElementReferenceException:
                    # 元素已经stale，说明页面在更新，这是好事
                    logger.info("🔄 检测到元素更新（stale），翻页可能成功")
                    time.sleep(1)
                    return True  # 元素stale说明页面确实更新了
                except Exception as e:
                    logger.debug(f"验证尝试 {attempt + 1} 失败: {e}")

            # 验证失败，但检查URL是否变化（有些情况下URL会包含页码）
            current_url = self.driver.current_url
            if 's=' in current_url or 'page=' in current_url:
                logger.info(f"✅ URL包含分页参数，认为翻页成功: {current_url}")
                return True

            # 验证失败
            logger.warning(f"⚠️ 翻页验证失败！商品标题未变化")
            if titles_before:
                logger.warning(f"   翻页前样本: {titles_before[0][:30] if titles_before else 'N/A'}...")

            # 保存调试截图
            try:
                self.driver.save_screenshot('debug_pagination_failed.png')
                logger.info(f"📸 截图已保存: debug_pagination_failed.png")
                logger.info(f"📄 当前URL: {self.driver.current_url}")
            except:
                pass

            return False

        except Exception as e:
            logger.warning(f"翻页时出错: {str(e)}")
            import traceback
            logger.debug(traceback.format_exc())
            return False

    def _go_to_page_number(self, page_num: int) -> bool:
        """
        直接跳转到指定页码

        Args:
            page_num: 目标页码

        Returns:
            是否成功跳转
        """
        try:
            logger.info(f"🔢 尝试直接跳转到第 {page_num} 页...")

            # 滚动到页面底部找到分页控件
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(1)

            # 方法1: 尝试在输入框中输入页码
            try:
                # 查找页码输入框
                input_selectors = [
                    ".next-pagination-jump-input input",
                    "input[class*='pagination']",
                    ".next-input input",
                ]
                for selector in input_selectors:
                    try:
                        input_elem = self.driver.find_element(By.CSS_SELECTOR, selector)
                        if input_elem.is_displayed():
                            input_elem.clear()
                            input_elem.send_keys(str(page_num))
                            time.sleep(0.5)

                            # 查找确定按钮
                            confirm_btn = self.driver.find_element(By.CSS_SELECTOR, ".next-pagination-jump-go, button[class*='go']")
                            if confirm_btn:
                                self.driver.execute_script("arguments[0].click();", confirm_btn)
                                logger.info(f"✅ 通过输入框跳转到第 {page_num} 页")
                                time.sleep(3)
                                return True
                    except:
                        continue
            except Exception as e:
                logger.debug(f"输入框跳转失败: {e}")

            # 方法2: 直接点击页码按钮
            try:
                page_btn = self.driver.find_element(By.CSS_SELECTOR, f"button[aria-label*='第{page_num}页']")
                if page_btn and page_btn.is_displayed():
                    self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", page_btn)
                    time.sleep(0.3)
                    self.driver.execute_script("arguments[0].click();", page_btn)
                    logger.info(f"✅ 点击页码按钮跳转到第 {page_num} 页")
                    time.sleep(3)
                    return True
            except Exception as e:
                logger.debug(f"点击页码按钮失败: {e}")

            # 方法3: 修改URL参数跳转
            try:
                current_url = self.driver.current_url
                # 淘宝搜索URL使用 s 参数表示偏移量，每页44个商品
                offset = (page_num - 1) * 44

                if 's=' in current_url:
                    import re
                    new_url = re.sub(r's=\d+', f's={offset}', current_url)
                else:
                    separator = '&' if '?' in current_url else '?'
                    new_url = f"{current_url}{separator}s={offset}"

                logger.info(f"🔗 通过URL跳转: {new_url[:100]}...")
                self.driver.get(new_url)
                time.sleep(3)
                return True
            except Exception as e:
                logger.debug(f"URL跳转失败: {e}")

            return False

        except Exception as e:
            logger.warning(f"跳转到第 {page_num} 页时出错: {str(e)}")
            return False

    def _extract_products(self, max_results: int) -> List[Dict]:
        """
        从页面提取商品数据

        Args:
            max_results: 最大结果数量

        Returns:
            商品列表
        """
        products = []

        try:
            # 尝试多个可能的商品容器选择器（淘宝页面结构可能变化）
            # 先尝试组合选择器获取所有商品
            combined_selectors = [
                "[class*='doubleCardWrapperAdapt'], [class*='doubleCard--']",  # 组合选择器
                "[class*='doubleCard']",  # 更宽泛的选择器
            ]

            single_selectors = [
                "[class*='doubleCardWrapperAdapt']",  # 2025新版
                "[class*='doubleCard--']",  # 2025新版备选
                ".item",
                ".Card--doubleCardWrapper--L2XFE73",
                ".items .item",
            ]

            items = []
            selector_used = None

            # 先尝试组合选择器
            for selector in combined_selectors:
                try:
                    found_items = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    if found_items and len(found_items) > len(items):
                        items = found_items
                        selector_used = selector
                        logger.info(f"✅ 使用组合选择器 '{selector}' 找到 {len(items)} 个商品元素")
                except Exception as e:
                    logger.debug(f"选择器 '{selector}' 出错: {e}")
                    continue

            # 如果组合选择器找到的不够多，尝试单独选择器
            if len(items) < 10:
                for selector in single_selectors:
                    try:
                        found_items = self.driver.find_elements(By.CSS_SELECTOR, selector)
                        if found_items and len(found_items) > len(items):
                            items = found_items
                            selector_used = selector
                            logger.info(f"✅ 使用选择器 '{selector}' 找到 {len(items)} 个商品元素")
                    except Exception as e:
                        logger.debug(f"选择器 '{selector}' 出错: {e}")
                        continue

            if not items:
                logger.warning("⚠️  所有选择器都未找到商品元素，尝试使用通用方法")
                # 尝试通过商品标题来定位
                items = self.driver.find_elements(By.CSS_SELECTOR, "a[href*='item.taobao.com'], a[href*='detail.tmall.com']")
                logger.info(f"通用方法找到 {len(items)} 个链接元素")
                selector_used = "通用链接选择器"

            if len(items) < 5:
                logger.error(f"❌ 只找到 {len(items)} 个商品元素！这可能不正常")
                logger.error(f"使用的选择器: {selector_used}")
                logger.error(f"当前页面URL: {self.driver.current_url}")
                logger.error("正在保存调试信息...")
                try:
                    # 保存页面HTML
                    with open('debug_few_items.html', 'w', encoding='utf-8') as f:
                        f.write(self.driver.page_source)
                    logger.error("✅ 页面HTML已保存到: debug_few_items.html")

                    # 保存截图
                    self.driver.save_screenshot('debug_few_items.png')
                    logger.error("✅ 页面截图已保存到: debug_few_items.png")

                    # 检查页面标题
                    page_title = self.driver.title
                    logger.error(f"页面标题: {page_title}")

                    # 检查是否有验证码或其他拦截
                    page_text = self.driver.page_source[:1000]
                    if '验证' in page_text or 'captcha' in page_text.lower():
                        logger.error("⚠️  检测到可能的验证码或人机验证")

                except Exception as e:
                    logger.error(f"保存调试信息失败: {e}")

                # 等60秒让用户查看浏览器
                logger.error("⏸️  保持Chrome打开60秒，请手动检查页面...")
                time.sleep(60)

            logger.info(f"📦 准备提取前 {min(len(items), max_results)} 个商品数据...")

            # 使用JavaScript批量提取所有商品数据（比Selenium快100倍）
            products = self._extract_products_via_js(max_results)

            if not products:
                # JavaScript提取失败，回退到Selenium方式（但设置短超时）
                logger.warning("⚠️ JavaScript提取失败，回退到Selenium方式...")
                self.driver.implicitly_wait(1)  # 设置1秒短超时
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
                self.driver.implicitly_wait(10)  # 恢复默认超时

            logger.info(f"✅ 商品提取完成：成功 {len(products)} 个")

        except Exception as e:
            logger.error(f"提取商品列表时出错: {str(e)}")

        return products

    def _extract_products_via_js(self, max_results: int) -> List[Dict]:
        """
        使用JavaScript批量提取商品数据（速度快100倍）

        Args:
            max_results: 最大结果数量

        Returns:
            商品列表
        """
        try:
            logger.info("🚀 使用JavaScript快速提取商品数据...")

            # JavaScript代码批量提取所有商品
            js_code = """
            function extractProducts(maxResults) {
                var products = [];
                var items = document.querySelectorAll("[class*='doubleCardWrapperAdapt'], [class*='doubleCard--']");

                for (var i = 0; i < Math.min(items.length, maxResults); i++) {
                    var item = items[i];
                    var product = {};

                    // 提取标题
                    var titleElem = item.querySelector("[class*='title--']");
                    if (!titleElem) titleElem = item.querySelector("[class*='Title']");
                    if (!titleElem) titleElem = item.querySelector(".title");
                    if (titleElem) {
                        product.title = titleElem.textContent.trim() || titleElem.getAttribute('title') || '';
                    }
                    if (!product.title) continue;  // 跳过无标题商品

                    // 提取价格
                    var priceInt = item.querySelector("[class*='priceInt--']");
                    var priceFloat = item.querySelector("[class*='priceFloat--']");
                    if (priceInt && priceFloat) {
                        product.price = parseFloat(priceInt.textContent.trim() + priceFloat.textContent.trim()) || 0;
                    } else {
                        var priceElem = item.querySelector("[class*='price']");
                        if (priceElem) {
                            var priceText = priceElem.textContent.replace(/[^0-9.]/g, '');
                            product.price = parseFloat(priceText) || 0;
                        } else {
                            product.price = 0;
                        }
                    }

                    // 提取链接 - 优先查找包含商品ID的链接
                    var href = null;
                    var productId = null;

                    // 方法1: 查找所有链接并找到包含id参数的
                    var allLinks = item.querySelectorAll('a[href]');
                    for (var j = 0; j < allLinks.length; j++) {
                        var link = allLinks[j].href || allLinks[j].getAttribute('href') || '';
                        // 跳过店铺链接
                        if (link.indexOf('store.taobao.com') !== -1 || link.indexOf('shop') !== -1) continue;
                        // 查找包含id的链接
                        var idMatch = link.match(/[?&]id=(\\d+)/);
                        if (idMatch) {
                            productId = idMatch[1];
                            href = link;
                            break;
                        }
                    }

                    // 方法2: 如果没找到id，尝试从data属性获取
                    if (!productId) {
                        var dataId = item.getAttribute('data-id') || item.getAttribute('data-nid') || item.getAttribute('data-item-id');
                        if (dataId) {
                            productId = dataId;
                        }
                    }

                    // 方法3: 从item本身或其wrapper的href获取
                    if (!productId) {
                        var itemLink = item.href || item.getAttribute('href');
                        if (itemLink) {
                            var idMatch = itemLink.match(/[?&]id=(\\d+)/);
                            if (idMatch) productId = idMatch[1];
                        }
                    }

                    // 如果找不到商品ID，跳过
                    if (!productId) continue;

                    // 构建干净的商品URL
                    if (href && href.indexOf('tmall.com') !== -1) {
                        product.url = 'https://detail.tmall.com/item.htm?id=' + productId;
                    } else {
                        product.url = 'https://item.taobao.com/item.htm?id=' + productId;
                    }

                    // 提取销量
                    var salesElem = item.querySelector("[class*='realSales--'], [class*='deal-cnt']");
                    product.sales = salesElem ? salesElem.textContent.trim() : null;

                    // 提取店铺名
                    var shopElem = item.querySelector("[class*='shopNameText--'], [class*='shopName--'], [class*='shop']");
                    product.shop_name = shopElem ? shopElem.textContent.trim() : null;

                    // 提取商品图片
                    var imgElem = item.querySelector("img[src*='alicdn'], img[src*='taobao'], img[class*='mainPic']");
                    if (imgElem) {
                        var imgSrc = imgElem.src || imgElem.getAttribute('data-src') || imgElem.getAttribute('src');
                        if (imgSrc) {
                            // 确保是完整URL
                            if (imgSrc.startsWith('//')) imgSrc = 'https:' + imgSrc;
                            product.image_url = imgSrc;
                        }
                    }

                    // 提取发货地
                    var locationElem = item.querySelector("[class*='procity--'], [class*='location'], [class*='addr']");
                    product.location = locationElem ? locationElem.textContent.trim() : null;

                    // 验证必要字段
                    if (product.title && product.url && product.price > 0) {
                        products.push(product);
                    }
                }
                return products;
            }
            return extractProducts(arguments[0]);
            """

            products_data = self.driver.execute_script(js_code, max_results)

            if products_data:
                logger.info(f"✅ JavaScript快速提取成功: {len(products_data)} 个商品")
                return products_data
            else:
                logger.warning("⚠️ JavaScript提取返回空结果")
                return []

        except Exception as e:
            logger.warning(f"JavaScript提取出错: {str(e)}")
            return []

    def _extract_single_product(self, item) -> Dict:
        """
        提取单个商品的数据

        Args:
            item: 商品元素

        Returns:
            商品数据字典
        """
        product = {}

        try:
            # 提取商品标题（尝试多个选择器）
            title_selectors = [
                "[class*='title--']",  # 2025新版
                "[class*='descWrapper--'] [class*='title']",  # 2025新版备选
                ".title a",
                ".title",
                "[class*='title']",
                "a[class*='Title']",
            ]
            title = None
            for selector in title_selectors:
                try:
                    title_elem = item.find_element(By.CSS_SELECTOR, selector)
                    title = title_elem.text.strip() or title_elem.get_attribute("title")
                    if title:
                        break
                except:
                    continue

            if not title:
                logger.warning(f"未找到商品标题，跳过该商品")
                return None

            product['title'] = title
            logger.info(f"找到商品标题: {title[:50]}...")

            # 提取价格
            price_text = None
            # 2025新版: 价格分为整数和小数部分
            try:
                price_int_elem = item.find_element(By.CSS_SELECTOR, "[class*='priceInt--']")
                price_float_elem = item.find_element(By.CSS_SELECTOR, "[class*='priceFloat--']")
                price_text = price_int_elem.text.strip() + price_float_elem.text.strip()
                logger.debug(f"找到价格(新版): {price_text}")
            except:
                # 旧版价格选择器
                price_selectors = [
                    "[class*='priceWrapper--']",  # 2025版价格容器
                    ".price strong",
                    ".price",
                    "[class*='price']",
                    "[class*='Price']",
                ]
                for selector in price_selectors:
                    try:
                        price_elem = item.find_element(By.CSS_SELECTOR, selector)
                        price_text = price_elem.text.strip()
                        if price_text and any(char.isdigit() for char in price_text):
                            break
                    except:
                        continue

            # 解析价格（只保留数字和小数点）
            if price_text:
                price_str = ''.join(filter(lambda x: x.isdigit() or x == '.', price_text))
                # 如果是区间价格（如"99.00-199.00"），取最低价
                if '-' in price_text:
                    price_parts = price_text.split('-')
                    price_str = ''.join(filter(lambda x: x.isdigit() or x == '.', price_parts[0]))

                try:
                    product['price'] = float(price_str) if price_str else 0.0
                except ValueError:
                    product['price'] = 0.0
            else:
                product['price'] = 0.0

            # 提取商品链接
            url = None

            # 方法1: 直接从item元素获取href (item本身可能是<a>标签)
            try:
                url = item.get_attribute('href')
                if url and ('item.taobao.com' in url or 'detail.tmall.com' in url or 'click.simba' in url):
                    logger.debug(f"从容器本身获取到产品链接")
                else:
                    url = None
            except:
                pass

            # 方法2: 查找内部的产品链接
            if not url:
                link_selectors = [
                    "a[href*='item.taobao.com']",
                    "a[href*='detail.tmall.com']",
                    "a[href*='click.simba']",  # 广告链接
                    "a[href*='s.click.taobao']",  # 推广链接
                    "[class*='title'] a",
                    "[class*='Title'] a",
                    "a[class*='link']",
                    "a",  # 尝试获取任何链接
                ]
                for selector in link_selectors:
                    try:
                        link_elems = item.find_elements(By.CSS_SELECTOR, selector)
                        for link_elem in link_elems:
                            href = link_elem.get_attribute('href')
                            if href and ('taobao.com' in href or 'tmall.com' in href):
                                # 排除店铺链接
                                if 'shop' not in href.lower() or 'item' in href.lower() or 'detail' in href.lower():
                                    url = href
                                    logger.debug(f"从选择器 {selector} 获取到产品链接")
                                    break
                        if url:
                            break
                    except:
                        continue

            if not url:
                logger.warning(f"未找到商品链接，跳过该商品: {product.get('title', 'Unknown')[:30]}")
                return None

            # 清理URL - 保留id参数，去除其他跟踪参数
            if '?' in url:
                # 提取item id
                import re
                id_match = re.search(r'[?&]id=(\d+)', url)
                if id_match:
                    item_id = id_match.group(1)
                    # 重构干净的URL
                    if 'item.taobao.com' in url:
                        url = f"https://item.taobao.com/item.htm?id={item_id}"
                    elif 'detail.tmall.com' in url:
                        url = f"https://detail.tmall.com/item.htm?id={item_id}"

            # 确保URL有协议头
            if url and url.startswith('//'):
                url = 'https:' + url

            product['url'] = url
            logger.info(f"找到商品URL: {url[:80]}...")

            # 提取销量（可选）
            try:
                # 2025新版销量选择器
                sales_selectors = [
                    "[class*='realSales--']",  # 2025新版
                    "[class*='deal-cnt']",
                    ".deal-cnt",
                ]
                sales = None
                for selector in sales_selectors:
                    try:
                        sales_elem = item.find_element(By.CSS_SELECTOR, selector)
                        sales = sales_elem.text.strip()
                        if sales:
                            break
                    except:
                        continue
                product['sales'] = sales
            except:
                product['sales'] = None

            # 提取店铺名称（可选）
            try:
                # 2025新版店铺名称选择器
                shop_selectors = [
                    "[class*='shopNameText--']",  # 2025新版
                    "[class*='shopName--']",
                    "[class*='shop']",
                    ".shop",
                    "[class*='shopname']",
                ]
                shop_name = None
                for selector in shop_selectors:
                    try:
                        shop_elem = item.find_element(By.CSS_SELECTOR, selector)
                        shop_name = shop_elem.text.strip()
                        if shop_name:
                            break
                    except:
                        continue
                product['shop_name'] = shop_name
            except:
                product['shop_name'] = None

            # 提取评价数量（可选）
            try:
                reviews_elem = item.find_element(By.CSS_SELECTOR, "[class*='comment'], .comment-cnt")
                product['reviews_count'] = reviews_elem.text.strip()
            except:
                product['reviews_count'] = None

            # 验证必需字段
            if product.get('title') and product.get('url') and product.get('price', 0) > 0:
                logger.info(f"商品提取成功: {product['title'][:30]}... 价格: {product['price']}")
                return product
            else:
                logger.warning(f"商品验证失败 - title: {bool(product.get('title'))}, url: {bool(product.get('url'))}, price: {product.get('price', 0)}")
                return None

        except Exception as e:
            logger.debug(f"提取单个商品数据时出错: {str(e)}")
            return None
