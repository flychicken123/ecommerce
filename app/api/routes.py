import time
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from loguru import logger

from app.models.schemas import SearchRequest, SearchResponse, RecommendationWithProduct
from app.services.scraper import TaobaoScraper
from app.services.alibaba1688_scraper import Alibaba1688Scraper
from app.services.product_processor import ProductProcessor
from app.services.ai_analyzer import AIAnalyzer
from app.services.cookie_manager import CookieManager
from app.utils.selenium_helper import SeleniumHelper
from app.config import settings


router = APIRouter()
templates = Jinja2Templates(directory="templates")


def _display_results_in_chrome(driver, response_data, search_request):
    """在Chrome窗口中显示搜索结果"""
    html_content = f"""
    <!DOCTYPE html>
    <html lang="zh-CN">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>搜索结果 - {search_request.keyword}</title>
        <script src="https://cdn.tailwindcss.com"></script>
        <style>
            body {{ font-family: 'Microsoft YaHei', sans-serif; }}
            .match-score-bar {{ transition: width 0.5s ease-out; }}
        </style>
    </head>
    <body class="bg-gray-50">
        <div class="container mx-auto px-4 py-8 max-w-6xl">
            <!-- Header -->
            <div class="bg-gradient-to-r from-blue-600 to-blue-800 rounded-lg shadow-lg p-8 mb-8 text-white">
                <h1 class="text-4xl font-bold mb-2">🎯 搜索结果</h1>
                <p class="text-xl opacity-90">关键词: {search_request.keyword}</p>
                <p class="text-lg opacity-80 mt-2">需求: {search_request.requirement}</p>
            </div>

            <!-- Summary Stats -->
            <div class="grid grid-cols-3 gap-6 mb-8">
                <div class="bg-white rounded-lg shadow p-6 text-center">
                    <div class="text-3xl font-bold text-blue-600">{response_data['total_found']}</div>
                    <div class="text-gray-600 mt-2">找到商品</div>
                </div>
                <div class="bg-white rounded-lg shadow p-6 text-center">
                    <div class="text-3xl font-bold text-green-600">{len(response_data['recommendations'])}</div>
                    <div class="text-gray-600 mt-2">推荐商品</div>
                </div>
                <div class="bg-white rounded-lg shadow p-6 text-center">
                    <div class="text-3xl font-bold text-purple-600">{response_data['processing_time']}秒</div>
                    <div class="text-gray-600 mt-2">分析耗时</div>
                </div>
            </div>

            <!-- AI Analysis -->
            <div class="bg-white rounded-lg shadow-lg p-8 mb-8">
                <h2 class="text-2xl font-bold text-gray-800 mb-4 flex items-center">
                    <span class="text-3xl mr-3">🤖</span>
                    AI分析总结
                </h2>
                <p class="text-gray-700 text-lg leading-relaxed whitespace-pre-wrap">{response_data['analysis']}</p>
            </div>

            <!-- Recommendations -->
            <div class="mb-8">
                <h2 class="text-3xl font-bold text-gray-800 mb-6 flex items-center">
                    <span class="text-4xl mr-3">⭐</span>
                    推荐商品
                </h2>
                <div class="space-y-6">
    """

    # Add each recommendation
    for rec in response_data['recommendations']:
        rank = rec['rank']
        rank_colors = {
            1: 'bg-yellow-500',
            2: 'bg-gray-400',
            3: 'bg-orange-600',
        }
        rank_color = rank_colors.get(rank, 'bg-blue-500')

        score = rec['match_score']
        score_color = 'text-green-600' if score >= 80 else 'text-blue-600' if score >= 60 else 'text-yellow-600' if score >= 40 else 'text-red-600'

        html_content += f"""
                    <div class="bg-white rounded-lg shadow-md hover:shadow-xl transition-shadow duration-200 p-6">
                        <div class="flex items-start space-x-4">
                            <!-- Rank Badge -->
                            <div class="flex-shrink-0">
                                <div class="{rank_color} text-white rounded-full w-16 h-16 flex items-center justify-center font-bold text-2xl shadow-lg">
                                    {rank}
                                </div>
                            </div>

                            <!-- Product Info -->
                            <div class="flex-1 min-w-0">
                                <!-- Title -->
                                <h3 class="text-xl font-semibold text-gray-800 mb-3 hover:text-blue-600">
                                    <a href="{rec['url']}" target="_blank" class="line-clamp-2">
                                        {rec['title']}
                                    </a>
                                </h3>

                                <!-- Price -->
                                <div class="mb-4">
                                    <span class="text-4xl font-bold text-red-600">¥{rec['price']:.2f}</span>
                                </div>

                                <!-- Reason -->
                                <div class="bg-blue-50 rounded-lg p-4 mb-4">
                                    <p class="text-sm text-gray-700">
                                        <span class="font-semibold text-blue-700">💡 推荐理由：</span>
                                        {rec['reason']}
                                    </p>
                                </div>

                                <!-- Match Score -->
                                <div class="mb-4">
                                    <div class="flex items-center justify-between mb-2">
                                        <span class="text-sm font-medium text-gray-600">匹配度</span>
                                        <span class="text-lg font-bold {score_color}">{score}%</span>
                                    </div>
                                    <div class="w-full bg-gray-200 rounded-full h-3">
                                        <div class="match-score-bar bg-gradient-to-r from-blue-500 to-blue-600 h-3 rounded-full"
                                             style="width: {score}%"></div>
                                    </div>
                                </div>

                                <!-- Additional Info -->
                                <div class="flex flex-wrap gap-4 text-sm text-gray-600 mb-4">
        """

        source = rec.get('source', 'unknown')
        source_badge = '🛒 淘宝' if source == 'taobao' else '🏭 1688' if source == '1688' else '📦 未知'
        source_color = 'bg-orange-100 text-orange-700' if source == 'taobao' else 'bg-blue-100 text-blue-700' if source == '1688' else 'bg-gray-100 text-gray-700'
        html_content += f"""<span class="{source_color} px-2 py-1 rounded text-xs font-medium">{source_badge}</span>"""
        if rec.get('sales'):
            html_content += f"""<span>📊 销量: {rec['sales']}</span>"""
        if rec.get('shop_name'):
            html_content += f"""<span>🏪 店铺: {rec['shop_name']}</span>"""
        if rec.get('reviews_count'):
            html_content += f"""<span>💬 评价: {rec['reviews_count']}</span>"""

        html_content += f"""
                                </div>

                                <!-- View Button -->
                                <div>
                                    <a href="{rec['url']}" target="_blank"
                                       class="inline-block bg-blue-600 hover:bg-blue-700 text-white font-semibold py-3 px-8 rounded-lg transition duration-200 shadow-md hover:shadow-lg">
                                        🔗 查看详情
                                    </a>
                                </div>
                            </div>
                        </div>
                    </div>
        """

    html_content += """
                </div>
            </div>

            <!-- Footer -->
            <div class="text-center text-gray-500 mt-12 pb-8">
                <p>✨ 由 AI 智能分析推荐</p>
                <p class="mt-2 text-sm">您可以手动关闭此窗口</p>
            </div>
        </div>
    </body>
    </html>
    """

    # Navigate to data URL with the HTML content
    import base64
    html_base64 = base64.b64encode(html_content.encode('utf-8')).decode('utf-8')
    driver.get(f"data:text/html;base64,{html_base64}")
    logger.info("✅ 结果已在Chrome窗口中显示")


def _display_error_in_chrome(driver, error_message):
    """在Chrome窗口中显示错误信息"""
    html_content = f"""
    <!DOCTYPE html>
    <html lang="zh-CN">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>搜索出错</title>
        <script src="https://cdn.tailwindcss.com"></script>
    </head>
    <body class="bg-gray-50 flex items-center justify-center min-h-screen">
        <div class="container mx-auto px-4 max-w-2xl">
            <div class="bg-white rounded-lg shadow-xl p-8">
                <div class="text-center mb-6">
                    <div class="text-6xl mb-4">❌</div>
                    <h1 class="text-3xl font-bold text-red-600 mb-2">搜索出错</h1>
                </div>
                <div class="bg-red-50 border border-red-200 rounded-lg p-6">
                    <p class="text-gray-700 text-lg">{error_message}</p>
                </div>
                <div class="text-center mt-8 text-gray-500">
                    <p>请关闭此窗口并重试</p>
                </div>
            </div>
        </div>
    </body>
    </html>
    """

    import base64
    html_base64 = base64.b64encode(html_content.encode('utf-8')).decode('utf-8')
    driver.get(f"data:text/html;base64,{html_base64}")
    logger.info("❌ 错误信息已在Chrome窗口中显示")


@router.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """主页"""
    return templates.TemplateResponse("index.html", {"request": request})


@router.post("/api/search", response_model=SearchResponse)
async def search_products(search_request: SearchRequest):
    """
    搜索并分析商品 (同时搜索淘宝和1688)

    Args:
        search_request: 搜索请求

    Returns:
        搜索响应
    """
    start_time = time.time()
    taobao_scraper = None
    alibaba_scraper = None

    try:
        logger.info(f"收到搜索请求: 关键词='{search_request.keyword}', 需求='{search_request.requirement}', 最大数量={search_request.max_results}")

        all_raw_products = []

        # 1. 爬取淘宝商品数据
        logger.info(f"步骤1a: 爬取淘宝商品数据 (最多 {search_request.max_results} 个)...")
        try:
            taobao_scraper = TaobaoScraper()
            taobao_products = taobao_scraper.search_products(
                keyword=search_request.keyword,
                max_results=search_request.max_results
            )
            # 标记来源
            for p in taobao_products:
                p['source'] = 'taobao'
            all_raw_products.extend(taobao_products)
            logger.info(f"淘宝爬取到 {len(taobao_products)} 个商品")
        except Exception as e:
            logger.error(f"淘宝爬取失败: {str(e)}")
        finally:
            # 关闭淘宝scraper的Chrome以释放profile
            if taobao_scraper and taobao_scraper.driver:
                try:
                    taobao_scraper.driver.quit()
                    logger.info("✅ 淘宝Chrome已关闭")
                except:
                    pass

        # 1b. 爬取1688商品数据
        logger.info(f"步骤1b: 爬取1688商品数据 (最多 {search_request.max_results} 个)...")
        try:
            alibaba_scraper = Alibaba1688Scraper()
            alibaba_products = alibaba_scraper.search_products(
                keyword=search_request.keyword,
                max_results=search_request.max_results
            )
            # 标记来源
            for p in alibaba_products:
                p['source'] = '1688'
            all_raw_products.extend(alibaba_products)
            logger.info(f"1688爬取到 {len(alibaba_products)} 个商品")
        except Exception as e:
            logger.error(f"1688爬取失败: {str(e)}")
        finally:
            # 关闭1688 scraper的Chrome以释放profile
            if alibaba_scraper and alibaba_scraper.driver:
                try:
                    alibaba_scraper.driver.quit()
                    logger.info("✅ 1688 Chrome已关闭")
                except:
                    pass

        if not all_raw_products:
            return SearchResponse(
                status="error",
                message="未找到相关商品，请尝试其他关键词"
            )

        logger.info(f"总共爬取到 {len(all_raw_products)} 个商品")

        # 2. 处理商品数据
        logger.info("步骤2: 处理商品数据...")
        products = ProductProcessor.process_products(all_raw_products)

        if not products:
            return SearchResponse(
                status="error",
                message="处理商品数据后无有效商品"
            )

        logger.info(f"处理后有效商品数: {len(products)}")

        # 3. AI分析商品
        # 推荐数量基于用户设置的max_results的10%，最少10个
        expected_recs = max(10, search_request.max_results // 10)
        expected_recs = min(expected_recs, len(products))  # 不能超过实际商品数
        logger.info(f"步骤3: AI分析商品... (预期推荐 {expected_recs} 个，基于最大搜索数量 {search_request.max_results} 的10%)")
        analyzer = AIAnalyzer()
        ai_result = analyzer.analyze_products(
            products=products,
            user_requirement=search_request.requirement,
            max_results=search_request.max_results,
            keyword=search_request.keyword
        )

        # 4. 组合推荐结果
        recommendations = []
        for rec in ai_result.recommendations:
            if 0 <= rec.product_index < len(products):
                product = products[rec.product_index]
                rec_with_product = RecommendationWithProduct(
                    rank=rec.rank,
                    product=product,
                    reason=rec.reason,
                    match_score=rec.match_score
                )
                recommendations.append(rec_with_product)

        # 5. 构建响应
        processing_time = round(time.time() - start_time, 2)

        response_data = {
            "total_found": len(products),
            "analysis": ai_result.analysis,
            "recommendations": [
                {
                    "rank": rec.rank,
                    "title": rec.product.title,
                    "price": rec.product.price,
                    "sales": rec.product.sales,
                    "shop_name": rec.product.shop_name,
                    "url": rec.product.url,
                    "reviews_count": rec.product.reviews_count,
                    "reason": rec.reason,
                    "match_score": rec.match_score,
                    "source": rec.product.source
                }
                for rec in recommendations
            ],
            "processing_time": processing_time
        }

        logger.info(f"搜索完成，耗时 {processing_time}秒")

        return SearchResponse(
            status="success",
            data=response_data,
            message=f"成功分析 {len(products)} 个商品，推荐 {len(recommendations)} 个最佳选择"
        )

    except Exception as e:
        logger.error(f"搜索过程中出错: {str(e)}", exc_info=True)

        return SearchResponse(
            status="error",
            message=f"搜索失败: {str(e)}"
        )


@router.get("/api/health")
async def health_check():
    """健康检查"""
    return {
        "status": "healthy",
        "service": "淘宝商品智能搜索系统"
    }


@router.get("/api/cookie/status")
async def cookie_status():
    """
    获取Cookie状态

    Returns:
        Cookie信息
    """
    try:
        import os
        cookie_path = os.path.join(os.getcwd(), "taobao_cookies.pkl")
        cookie_manager = CookieManager(cookie_file=cookie_path)
        info = cookie_manager.get_cookie_info()

        return {
            "status": "success",
            "data": info,
            "message": "已登录" if info["valid"] else "未登录或登录已过期"
        }
    except Exception as e:
        logger.error(f"获取Cookie状态失败: {str(e)}")
        return {
            "status": "error",
            "message": f"获取Cookie状态失败: {str(e)}"
        }


@router.post("/api/cookie/login")
async def cookie_login():
    """
    启动登录流程
    打开浏览器让用户登录，登录后自动保存cookies

    Returns:
        登录结果
    """
    driver = None
    try:
        logger.info("开始登录流程...")
        import os
        cookie_path = os.path.join(os.getcwd(), "taobao_cookies.pkl")
        cookie_manager = CookieManager(cookie_file=cookie_path)

        # 创建driver
        driver = SeleniumHelper.create_driver(
            user_data_dir=settings.chrome_user_data_dir
        )

        # 访问淘宝首页
        logger.info("正在打开淘宝首页...")
        driver.get("https://www.taobao.com")
        time.sleep(3)

        # 访问搜索页面触发登录
        driver.get("https://s.taobao.com/search?q=测试")
        time.sleep(5)

        # 检查是否需要登录
        current_url = driver.current_url
        if 'login.taobao.com' in current_url or 'login.tmall.com' in current_url:
            logger.info("检测到需要登录，等待用户登录...")

            # 等待用户登录（最多3分钟）
            max_wait = 180
            for i in range(max_wait):
                time.sleep(1)
                current_url = driver.current_url

                # 检查是否登录成功
                if 'login.taobao.com' not in current_url and 'login.tmall.com' not in current_url:
                    logger.info("✅ 检测到登录成功！")
                    break

                if (i + 1) % 30 == 0:
                    logger.info(f"已等待 {i + 1} 秒...")

                if i == max_wait - 1:
                    return {
                        "status": "error",
                        "message": "登录超时，请重试"
                    }
        else:
            logger.info("✅ 检测到已登录状态")

        # 等待确保cookies完全保存
        logger.info("等待10秒以确保session完全保存...")
        time.sleep(10)

        # 保存cookies
        success = cookie_manager.save_cookies(driver)

        if success:
            return {
                "status": "success",
                "message": "登录成功，cookies已保存"
            }
        else:
            return {
                "status": "error",
                "message": "保存cookies失败"
            }

    except Exception as e:
        logger.error(f"登录过程出错: {str(e)}")
        return {
            "status": "error",
            "message": f"登录失败: {str(e)}"
        }
    finally:
        if driver:
            SeleniumHelper.quit_driver(driver)


@router.delete("/api/cookie")
async def cookie_delete():
    """
    删除保存的Cookie

    Returns:
        删除结果
    """
    try:
        import os
        cookie_path = os.path.join(os.getcwd(), "taobao_cookies.pkl")
        cookie_manager = CookieManager(cookie_file=cookie_path)
        success = cookie_manager.delete_cookies()

        if success:
            return {
                "status": "success",
                "message": "Cookie已删除"
            }
        else:
            return {
                "status": "error",
                "message": "删除Cookie失败"
            }
    except Exception as e:
        logger.error(f"删除Cookie失败: {str(e)}")
        return {
            "status": "error",
            "message": f"删除Cookie失败: {str(e)}"
        }
