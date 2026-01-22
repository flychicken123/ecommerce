import json
from typing import List
from openai import OpenAI
from loguru import logger
from app.config import settings
from app.models.schemas import Product, AIAnalysisResult, AIRecommendation


class AIAnalyzer:
    """AI商品分析器 - 使用Deepseek"""

    def __init__(self):
        # Deepseek API (OpenAI兼容)
        self.client = OpenAI(
            api_key=settings.deepseek_api_key,
            base_url="https://api.deepseek.com"
        )
        self.model = "deepseek-chat"

    def analyze_products(self, products: List[Product], user_requirement: str, max_results: int = None, keyword: str = None) -> AIAnalysisResult:
        """
        使用Deepseek AI分析商品并推荐

        Args:
            products: 商品列表
            user_requirement: 用户需求描述
            max_results: 用户请求的最大搜索数量（用于计算推荐数）
            keyword: 用户搜索的关键词

        Returns:
            AI分析结果
        """
        try:
            # 构建商品信息JSON
            products_data = []
            for idx, product in enumerate(products):
                products_data.append({
                    "index": idx,
                    "title": product.title,
                    "price": product.price,
                    "sales": product.sales,
                    "shop_name": product.shop_name,
                    "reviews_count": product.reviews_count,
                    "source": product.source or "unknown",  # 来源平台
                    "url": product.url,  # 商品链接
                    "image_url": product.image_url,  # 商品图片
                    "location": product.location,  # 发货地
                })

            # 统计各平台商品数量
            source_counts = {}
            for p in products_data:
                src = p.get('source', 'unknown')
                source_counts[src] = source_counts.get(src, 0) + 1

            # 计算推荐数量: 基于用户请求的max_results的10%, 最少10个
            base_count = max_results if max_results else len(products_data)
            num_to_recommend = max(10, base_count // 10)
            num_to_recommend = min(num_to_recommend, len(products_data))  # 不能超过实际商品数

            logger.info(f"📊 准备分析 {len(products_data)} 个商品，来源分布: {source_counts}")
            logger.info(f"📊 将推荐 {num_to_recommend} 个（基于max_results={base_count}的10%），搜索关键词: {keyword}, 用户需求: {user_requirement}")

            # 构建Prompt
            prompt = self._build_prompt(user_requirement, products_data, num_to_recommend, keyword)

            # 调用Deepseek API
            logger.info("🤖 正在调用Deepseek API进行商品分析...")
            response = self._call_deepseek_api(prompt)

            # 解析响应
            analysis_result = self._parse_response(response)

            # 统计推荐结果中各平台的数量
            rec_source_counts = {}
            for rec in analysis_result.recommendations:
                if 0 <= rec.product_index < len(products_data):
                    src = products_data[rec.product_index].get('source', 'unknown')
                    rec_source_counts[src] = rec_source_counts.get(src, 0) + 1

            logger.info(f"✅ AI分析完成，推荐了 {len(analysis_result.recommendations)} 个商品（期望 {num_to_recommend} 个）")
            logger.info(f"📊 推荐来源分布: {rec_source_counts}")

            if len(analysis_result.recommendations) < num_to_recommend:
                logger.warning(f"⚠️  警告: 期望推荐 {num_to_recommend} 个商品，但只收到 {len(analysis_result.recommendations)} 个推荐")

            # 检查是否平台均衡
            if len(rec_source_counts) == 1 and len(source_counts) > 1:
                logger.warning(f"⚠️  警告: 推荐结果只包含 {list(rec_source_counts.keys())[0]} 平台，但输入包含多个平台: {list(source_counts.keys())}")

            return analysis_result

        except Exception as e:
            logger.error(f"AI分析时出错: {str(e)}")
            raise

    def _build_prompt(self, user_requirement: str, products_data: List[dict], num_recommendations: int, keyword: str = None) -> str:
        """
        构建分析Prompt

        Args:
            user_requirement: 用户需求
            products_data: 商品数据
            num_recommendations: 需要推荐的数量
            keyword: 搜索关键词

        Returns:
            Prompt字符串
        """
        products_json = json.dumps(products_data, ensure_ascii=False, indent=2)

        keyword_text = f"搜索关键词：{keyword}\n" if keyword else ""
        requirement_text = f"额外需求：{user_requirement}" if user_requirement else "无额外需求"

        prompt = f"""购物推荐任务：从{len(products_data)}个商品中选{num_recommendations}个最合适的。

商品来自两个平台：
- taobao（淘宝）：零售平台，适合个人购买
- 1688：批发平台，价格可能更低但可能有起批量

{keyword_text}{requirement_text}

重要规则：
1. 只推荐与搜索关键词"{keyword}"相关的商品！
2. 忽略与关键词无关的商品（如搜索电脑就不要推荐衣服）
3. 推荐结果必须同时包含两个平台的商品，按比例均衡推荐

商品：
{products_json}

返回纯JSON（无markdown），格式：
{{"analysis":"30字内分析","recommendations":[{{"rank":1,"product_index":0,"reason":"20字内理由","match_score":95}}]}}

要求：
1. 返回{num_recommendations}个推荐（只推荐与"{keyword}"相关的商品）
2. product_index范围0-{len(products_data)-1}
3. 必须同时推荐taobao和1688的商品，尽量均衡
4. 综合考虑价格、销量和需求匹配度
5. 如果商品与搜索关键词无关，match_score应为0，不要推荐"""

        return prompt

    def _call_deepseek_api(self, prompt: str, max_retries: int = 3) -> str:
        """
        调用Deepseek API

        Args:
            prompt: 提示词
            max_retries: 最大重试次数

        Returns:
            API响应文本
        """
        for attempt in range(max_retries):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": "你是一个专业的购物推荐助手，擅长分析商品并给出最优推荐。请直接返回JSON格式，不要使用markdown代码块。"},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.3,
                    max_tokens=8192,
                )

                response_text = response.choices[0].message.content
                finish_reason = response.choices[0].finish_reason

                logger.info(f"Deepseek API finish_reason: {finish_reason}")
                if finish_reason == 'length':
                    logger.warning("⚠️ 响应可能因token限制被截断")

                logger.info(f"Deepseek API响应长度: {len(response_text)} 字符")
                logger.debug(f"Deepseek API完整响应:\n{response_text}")
                return response_text

            except Exception as e:
                logger.warning(f"Deepseek API调用失败 (尝试 {attempt + 1}/{max_retries}): {str(e)}")
                if attempt == max_retries - 1:
                    raise
                import time
                time.sleep(2)  # 重试前等待2秒

        raise Exception("Deepseek API调用失败，已达最大重试次数")

    def _parse_response(self, response_text: str) -> AIAnalysisResult:
        """
        解析Deepseek API响应

        Args:
            response_text: API响应文本

        Returns:
            AI分析结果对象
        """
        try:
            # 尝试提取JSON（可能包含在markdown代码块中）
            json_str = response_text.strip()

            # 如果包含markdown代码块，提取其中的JSON
            if "```json" in json_str:
                start = json_str.find("```json") + 7
                end = json_str.find("```", start)
                if end == -1:
                    # 没有找到结束标记，尝试使用整个剩余部分
                    json_str = json_str[start:].strip()
                else:
                    json_str = json_str[start:end].strip()
            elif "```" in json_str:
                start = json_str.find("```") + 3
                end = json_str.find("```", start)
                if end == -1:
                    json_str = json_str[start:].strip()
                else:
                    json_str = json_str[start:end].strip()

            logger.debug(f"提取的JSON字符串: {json_str}")

            # 检查JSON是否完整，如果不完整则尝试修复
            if not json_str.rstrip().endswith('}'):
                logger.warning(f"JSON响应不完整，尝试修复...")
                logger.warning(f"原始响应长度: {len(json_str)}")

                # 尝试找到最后一个完整的recommendation对象
                # 找到recommendations数组的开始位置
                rec_start = json_str.find('"recommendations": [')
                if rec_start != -1:
                    rec_content = json_str[rec_start + 20:]  # 跳过 '"recommendations": ['

                    # 找到所有完整的recommendation对象（以 "}," 或 "}" 结尾）
                    import re
                    # 匹配完整的推荐对象: {"rank": N, "product_index": N, "reason": "...", "match_score": N}
                    complete_recs = re.findall(
                        r'\{\s*"rank"\s*:\s*\d+\s*,\s*"product_index"\s*:\s*\d+\s*,\s*"reason"\s*:\s*"[^"]*"\s*,\s*"match_score"\s*:\s*\d+\s*\}',
                        rec_content
                    )

                    if complete_recs:
                        logger.info(f"找到 {len(complete_recs)} 个完整的推荐对象")

                        # 提取analysis部分
                        analysis_match = re.search(r'"analysis"\s*:\s*"([^"]*)"', json_str)
                        analysis_text = analysis_match.group(1) if analysis_match else "AI分析（响应被截断）"

                        # 重建完整的JSON
                        recommendations_json = ',\n    '.join(complete_recs)
                        json_str = f'{{"analysis": "{analysis_text}", "recommendations": [\n    {recommendations_json}\n  ]\n}}'
                        logger.info(f"成功修复JSON，保留了 {len(complete_recs)} 个完整推荐")
                    else:
                        # 没有找到完整的推荐，尝试简单修复
                        json_str = json_str.rstrip()
                        # 移除不完整的最后一个对象
                        last_complete = json_str.rfind('},')
                        if last_complete != -1:
                            json_str = json_str[:last_complete+1] + ']}'
                        else:
                            json_str += ']}'
                else:
                    # 没有recommendations数组，尝试简单修复
                    json_str += '}'

                logger.info(f"修复后的JSON长度: {len(json_str)}")

            # 解析JSON
            data = json.loads(json_str)

            # 验证数据结构
            if 'analysis' not in data:
                raise ValueError("响应JSON缺少'analysis'字段")

            if 'recommendations' not in data:
                logger.warning("响应JSON缺少'recommendations'字段，使用空列表")
                data['recommendations'] = []

            # 创建AI分析结果对象
            recommendations = []
            for i, rec_data in enumerate(data['recommendations']):
                try:
                    recommendation = AIRecommendation(
                        rank=rec_data.get('rank', i + 1),
                        product_index=rec_data.get('product_index', 0),
                        reason=rec_data.get('reason', '无推荐理由'),
                        match_score=rec_data.get('match_score', 0)
                    )
                    recommendations.append(recommendation)
                except Exception as e:
                    logger.warning(f"解析第{i+1}个推荐时出错: {str(e)}")
                    continue

            analysis_result = AIAnalysisResult(
                analysis=data['analysis'],
                recommendations=recommendations
            )

            logger.info(f"成功解析AI响应: {len(recommendations)} 个推荐")
            return analysis_result

        except json.JSONDecodeError as e:
            logger.error(f"JSON解析失败: {str(e)}")
            logger.error(f"响应文本前500字符: {response_text[:500]}")
            logger.error(f"响应文本后500字符: {response_text[-500:]}")

            # 返回默认结果，但包含原始分析文本
            try:
                # 尝试提取analysis字段
                if '"analysis":' in response_text:
                    start = response_text.find('"analysis":') + 11
                    end = response_text.find('",', start)
                    if end != -1:
                        analysis_text = response_text[start:end].strip(' "')
                    else:
                        analysis_text = "AI分析未完成，响应被截断"
                else:
                    analysis_text = "AI分析出错，无法解析响应"
            except:
                analysis_text = "AI分析出错，无法解析响应"

            return AIAnalysisResult(
                analysis=analysis_text,
                recommendations=[]
            )
        except Exception as e:
            logger.error(f"解析响应时出错: {str(e)}")
            logger.error(f"完整响应文本: {response_text}")

            return AIAnalysisResult(
                analysis=f"解析错误: {str(e)}",
                recommendations=[]
            )
