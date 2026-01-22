import undetected_chromedriver as uc
from selenium.webdriver.chrome.options import Options
from loguru import logger
from app.config import settings
import os
import subprocess
import sys
import re


class SeleniumHelper:
    """Selenium工具类，用于创建和管理WebDriver"""

    @staticmethod
    def get_chrome_version() -> int:
        """获取Chrome浏览器主版本号"""
        try:
            if sys.platform == 'win32':
                # Windows: 从注册表获取Chrome版本
                result = subprocess.run(
                    ['reg', 'query', 'HKEY_CURRENT_USER\\Software\\Google\\Chrome\\BLBeacon', '/v', 'version'],
                    capture_output=True, text=True
                )
                if result.returncode == 0:
                    match = re.search(r'(\d+)\.\d+\.\d+\.\d+', result.stdout)
                    if match:
                        version = int(match.group(1))
                        logger.info(f"检测到Chrome版本: {version}")
                        return version
            else:
                # Linux/Mac: 从命令行获取
                result = subprocess.run(['google-chrome', '--version'], capture_output=True, text=True)
                if result.returncode == 0:
                    match = re.search(r'(\d+)\.\d+\.\d+\.\d+', result.stdout)
                    if match:
                        return int(match.group(1))
        except Exception as e:
            logger.warning(f"获取Chrome版本失败: {e}")
        return None

    @staticmethod
    def kill_existing_chrome():
        """关闭所有现有的Chrome进程以避免profile冲突"""
        try:
            if sys.platform == 'win32':
                result = subprocess.run(
                    ['taskkill', '/F', '/IM', 'chrome.exe'],
                    capture_output=True,
                    text=True
                )
                if result.returncode == 0:
                    logger.info("🧹 已关闭现有的Chrome进程")
                elif "找不到" in result.stderr or "not found" in result.stderr.lower():
                    logger.debug("没有现有的Chrome进程")
            else:
                subprocess.run(['pkill', '-9', 'chrome'], capture_output=True)
                logger.info("🧹 已关闭现有的Chrome进程")
            return True
        except Exception as e:
            logger.warning(f"关闭Chrome进程时出错: {str(e)}")
            return False

    @staticmethod
    def create_driver(user_data_dir: str = None, auto_kill_chrome: bool = False):
        """
        创建并配置Chrome WebDriver

        Args:
            user_data_dir: Chrome用户数据目录路径，用于保持登录状态
            auto_kill_chrome: 是否自动关闭现有Chrome进程（默认True）
        """
        try:
            logger.info("=" * 60)
            logger.info("🚀 开始创建Chrome WebDriver")
            logger.info("=" * 60)

            # 自动关闭现有Chrome进程以避免profile冲突
            if auto_kill_chrome:
                logger.info("⚠️  准备关闭所有现有Chrome进程...")
                SeleniumHelper.kill_existing_chrome()
                import time
                time.sleep(2)  # 等待进程完全关闭

            # 确保用户数据目录存在，并清理可能的锁文件
            if user_data_dir:
                os.makedirs(user_data_dir, exist_ok=True)
                abs_path = os.path.abspath(user_data_dir)
                logger.info(f"📁 使用Chrome用户数据目录: {abs_path}")
                logger.info(f"   目录存在: {os.path.exists(abs_path)}")
                logger.info(f"   目录可写: {os.access(abs_path, os.W_OK)}")

                # 清理可能的Chrome锁文件（防止"cannot connect to chrome"错误）
                lock_files = [
                    os.path.join(abs_path, "SingletonLock"),
                    os.path.join(abs_path, "Default", "LOCK"),
                ]
                for lock_file in lock_files:
                    if os.path.exists(lock_file):
                        try:
                            os.remove(lock_file)
                            logger.info(f"   ✓ 已清理Chrome锁文件: {lock_file}")
                        except Exception as e:
                            logger.warning(f"   ⚠ 清理锁文件失败 {lock_file}: {e}")

            def create_chrome_options(with_user_data_dir: bool = False):
                """创建新的ChromeOptions对象"""
                opts = uc.ChromeOptions()
                opts.page_load_strategy = 'eager'
                opts.add_argument('--no-sandbox')
                opts.add_argument('--disable-dev-shm-usage')
                opts.add_argument('--disable-gpu')
                if with_user_data_dir and user_data_dir:
                    abs_path = os.path.abspath(user_data_dir)
                    opts.add_argument(f'--user-data-dir={abs_path}')
                return opts

            logger.info("🔧 正在初始化Chrome...")

            # 检测Chrome版本
            chrome_version = SeleniumHelper.get_chrome_version()
            if chrome_version:
                logger.info(f"   ✓ 将使用Chrome版本: {chrome_version}")

            driver = None
            last_error = None

            # 尝试创建driver，如果失败则重试
            # 策略: 尝试持久化profile -> 失败则杀Chrome进程重试 -> 仍失败则用临时profile
            for attempt in range(3):
                try:
                    use_persistent = user_data_dir and attempt < 2
                    options = create_chrome_options(with_user_data_dir=use_persistent)
                    if use_persistent:
                        logger.info(f"   ✓ 使用持久化用户数据目录: {user_data_dir}")
                    else:
                        logger.info(f"   ✓ 使用临时配置文件（不保存登录状态）")
                    logger.info(f"   ⏳ 正在调用 uc.Chrome()...")
                    driver = uc.Chrome(options=options, version_main=chrome_version)
                    logger.info(f"   ✓ uc.Chrome() 调用成功")
                    break
                except Exception as e:
                    last_error = e
                    error_msg = str(e)[:150]
                    logger.warning(f"   ⚠ 创建Chrome失败 (尝试 {attempt + 1}/3): {error_msg}")

                    if attempt == 0 and user_data_dir:
                        logger.info("   🔄 正在尝试关闭冲突的Chrome进程...")
                        SeleniumHelper.kill_existing_chrome()
                        import time
                        time.sleep(3)
                    elif attempt == 1 and user_data_dir:
                        logger.warning("   ⚠ 持久化profile仍然失败，将使用临时配置文件...")
                    else:
                        raise

            if driver is None:
                raise last_error if last_error else Exception("无法创建Chrome driver")

            # 设置页面加载超时
            driver.set_page_load_timeout(settings.scrape_timeout)

            # 记录是否使用了持久化profile
            used_persistent = user_data_dir and attempt < 2

            logger.info("=" * 60)
            logger.info("✅ Chrome WebDriver创建成功！")
            logger.info(f"   会话ID: {driver.session_id[:20]}...")
            if used_persistent:
                logger.info(f"   ✓ 配置文件路径: {user_data_dir}")
                logger.info(f"   ✓ 登录状态将被保存")
            else:
                logger.info(f"   ⚠ 使用临时配置文件，登录状态不会保存")
            logger.info("=" * 60)

            return driver

        except Exception as e:
            logger.error("=" * 60)
            logger.error(f"❌ 创建Chrome WebDriver失败!")
            logger.error(f"   错误类型: {type(e).__name__}")
            logger.error(f"   错误信息: {str(e)}")
            if user_data_dir:
                logger.error(f"   配置目录: {user_data_dir}")
            logger.error("=" * 60)
            raise

    @staticmethod
    def quit_driver(driver):
        """安全地关闭WebDriver"""
        try:
            if driver:
                driver.quit()
                logger.info("Chrome WebDriver已关闭")
        except Exception as e:
            logger.warning(f"关闭WebDriver时出错: {str(e)}")
