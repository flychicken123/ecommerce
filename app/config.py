from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """应用配置"""

    # Deepseek API配置
    deepseek_api_key: str

    # 应用配置
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    debug: bool = False

    # 爬虫配置
    max_products: int = 20
    scrape_timeout: int = 30
    user_agent: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    chrome_user_data_dir: str = "./scraper_chrome_profile"  # Chrome用户数据目录，用于保持登录状态

    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()
