# 淘宝商品智能搜索系统

使用AI分析淘宝商品，找到最符合需求且价格最优的商品。

## 功能特点

- 🔍 自动爬取淘宝搜索结果
- 🤖 使用Claude AI智能分析商品
- 💰 优先推荐价格低且符合需求的商品
- 📊 提供匹配度评分和推荐理由
- 🎨 美观的Web界面

## 技术栈

- **后端**: FastAPI + Python
- **爬虫**: Selenium + undetected-chromedriver
- **AI**: Claude API (Sonnet 4.5)
- **前端**: HTML + Tailwind CSS + JavaScript

## 安装步骤

### 1. 创建虚拟环境

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux/Mac
source venv/bin/activate
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 配置环境变量

编辑 `.env` 文件，填入你的Claude API密钥：

```env
CLAUDE_API_KEY=your_actual_api_key_here
```

> **重要**: 你需要在 [Anthropic官网](https://console.anthropic.com/) 获取Claude API密钥

### 4. 确保Chrome浏览器已安装

项目使用Selenium控制Chrome浏览器，请确保系统已安装Chrome。

## 运行项目

```bash
python -m app.main
```

或

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

访问: http://localhost:8000

## 使用说明

1. 在搜索框输入商品关键词（如"机械键盘"）
2. 在需求描述中详细说明你的要求（如"适合编程，手感舒适，300元以内"）
3. 点击"开始搜索"，等待15-30秒
4. 查看AI推荐的商品列表

## 项目结构

```
ecommerce/
├── app/
│   ├── main.py                    # FastAPI应用入口
│   ├── config.py                  # 配置管理
│   ├── models/
│   │   └── schemas.py             # 数据模型
│   ├── services/
│   │   ├── scraper.py             # 淘宝爬虫
│   │   ├── ai_analyzer.py         # AI分析
│   │   └── product_processor.py   # 商品数据处理
│   ├── utils/
│   │   └── selenium_helper.py     # Selenium工具
│   └── api/
│       └── routes.py              # API路由
├── static/
│   ├── css/style.css
│   └── js/app.js
├── templates/
│   └── index.html
├── requirements.txt
├── .env
└── README.md
```

## 注意事项

### 合规性
- 仅供个人学习和研究使用
- 请遵守淘宝的robots.txt协议
- 控制爬取频率，避免给服务器造成压力
- 不得用于商业用途

### 技术风险
- 淘宝可能更新反爬策略，导致爬虫失效
- 页面结构变化可能需要更新选择器
- Claude API按token计费，请注意成本控制

### 性能
- 单次搜索需要15-30秒
- 建议每次搜索20个商品左右
- Selenium启动较慢，请耐心等待

## 常见问题

### Q: 搜索失败怎么办？
A: 检查以下几点：
1. Claude API密钥是否正确配置
2. Chrome浏览器是否已安装
3. 网络连接是否正常
4. 查看终端日志了解具体错误

### Q: 找不到商品怎么办？
A: 可能原因：
1. 淘宝页面结构变化，需要更新选择器
2. 网络问题导致页面加载失败
3. 尝试更换搜索关键词

### Q: AI分析不准确怎么办？
A: 建议：
1. 更详细地描述需求
2. 提供具体的价格范围和功能要求
3. 增加搜索结果数量

## 开发计划

- [ ] 添加搜索历史记录
- [ ] 支持多个电商平台（京东、拼多多）
- [ ] 价格趋势分析
- [ ] 移动端适配

## 许可证

MIT License

## 贡献

欢迎提交Issue和Pull Request！
