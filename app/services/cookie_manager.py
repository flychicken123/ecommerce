"""
Cookie管理服务
自动保存和恢复淘宝登录状态
"""
import json
import os
import pickle
from typing import Optional
from loguru import logger
from selenium import webdriver


class CookieManager:
    """Cookie管理器"""

    def __init__(self, cookie_file: str = "taobao_cookies.pkl"):
        """
        初始化Cookie管理器

        Args:
            cookie_file: Cookie文件路径
        """
        self.cookie_file = cookie_file
        self.cookies = None

    def save_cookies(self, driver: webdriver.Chrome) -> bool:
        """
        保存当前driver的cookies到文件

        Args:
            driver: Selenium WebDriver实例

        Returns:
            是否保存成功
        """
        try:
            cookies = driver.get_cookies()

            # 保存为pickle文件
            with open(self.cookie_file, 'wb') as f:
                pickle.dump(cookies, f)

            logger.info(f"✅ 成功保存 {len(cookies)} 个cookies到 {self.cookie_file}")

            # 同时保存为JSON格式便于查看
            json_file = self.cookie_file.replace('.pkl', '.json')
            with open(json_file, 'w', encoding='utf-8') as f:
                json.dump(cookies, f, indent=2, ensure_ascii=False)

            self.cookies = cookies
            return True

        except Exception as e:
            logger.error(f"❌ 保存cookies失败: {str(e)}")
            return False

    def load_cookies(self, driver: webdriver.Chrome) -> bool:
        """
        从文件加载cookies并应用到driver
        注意：调用前需要先访问taobao.com域名

        Args:
            driver: Selenium WebDriver实例

        Returns:
            是否加载成功
        """
        try:
            if not os.path.exists(self.cookie_file):
                logger.warning(f"Cookie文件不存在: {self.cookie_file}")
                return False

            # 读取cookies
            with open(self.cookie_file, 'rb') as f:
                cookies = pickle.load(f)

            if not cookies:
                logger.warning("Cookie文件为空")
                return False

            # 添加cookies（不要再次导航，假设调用者已经在正确的域名）
            added_count = 0
            for cookie in cookies:
                try:
                    # 创建新的cookie字典，只保留必要的字段
                    new_cookie = {
                        'name': cookie.get('name'),
                        'value': cookie.get('value'),
                        'domain': cookie.get('domain'),
                        'path': cookie.get('path', '/'),
                    }
                    # 如果有httpOnly，保留它
                    if cookie.get('httpOnly'):
                        new_cookie['httpOnly'] = cookie['httpOnly']
                    if cookie.get('secure'):
                        new_cookie['secure'] = cookie['secure']

                    driver.add_cookie(new_cookie)
                    added_count += 1
                except Exception as e:
                    logger.debug(f"添加cookie {cookie.get('name')} 失败: {e}")
                    continue

            logger.info(f"✅ 成功加载 {added_count}/{len(cookies)} 个cookies")
            self.cookies = cookies
            return added_count > 0

        except Exception as e:
            logger.error(f"❌ 加载cookies失败: {str(e)}")
            return False

    def is_cookie_valid(self) -> bool:
        """
        检查cookie文件是否存在且有效

        Returns:
            cookie是否有效
        """
        if not os.path.exists(self.cookie_file):
            return False

        try:
            # 检查文件修改时间，如果超过7天则认为可能过期
            import time
            mtime = os.path.getmtime(self.cookie_file)
            age_days = (time.time() - mtime) / 86400

            if age_days > 7:
                logger.warning(f"Cookie文件已存在 {age_days:.1f} 天，可能已过期")
                return False

            return True

        except Exception as e:
            logger.error(f"检查cookie有效性失败: {str(e)}")
            return False

    def delete_cookies(self) -> bool:
        """
        删除保存的cookie文件

        Returns:
            是否删除成功
        """
        try:
            if os.path.exists(self.cookie_file):
                os.remove(self.cookie_file)
                logger.info(f"✅ 已删除cookie文件: {self.cookie_file}")

            json_file = self.cookie_file.replace('.pkl', '.json')
            if os.path.exists(json_file):
                os.remove(json_file)
                logger.info(f"✅ 已删除JSON文件: {json_file}")

            self.cookies = None
            return True

        except Exception as e:
            logger.error(f"❌ 删除cookie文件失败: {str(e)}")
            return False

    def get_cookie_info(self) -> dict:
        """
        获取cookie信息

        Returns:
            cookie信息字典
        """
        info = {
            "exists": os.path.exists(self.cookie_file),
            "valid": self.is_cookie_valid(),
            "count": 0,
            "age_days": None,
            "file_path": os.path.abspath(self.cookie_file)
        }

        if info["exists"]:
            try:
                import time
                mtime = os.path.getmtime(self.cookie_file)
                info["age_days"] = round((time.time() - mtime) / 86400, 1)

                with open(self.cookie_file, 'rb') as f:
                    cookies = pickle.load(f)
                    info["count"] = len(cookies) if cookies else 0
            except Exception as e:
                logger.error(f"获取cookie信息失败: {str(e)}")

        return info
