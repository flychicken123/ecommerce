from typing import List, Dict
from loguru import logger
from app.models.schemas import Product


class ProductProcessor:
    """商品数据处理器"""

    @staticmethod
    def process_products(raw_products: List[Dict]) -> List[Product]:
        """
        处理和清洗商品数据

        Args:
            raw_products: 原始商品数据列表

        Returns:
            处理后的商品列表
        """
        processed = []

        for product_data in raw_products:
            try:
                # 数据清洗
                cleaned = ProductProcessor._clean_product(product_data)

                # 验证数据有效性
                if ProductProcessor._is_valid_product(cleaned):
                    # 创建Product对象
                    product = Product(**cleaned)
                    processed.append(product)
                else:
                    logger.debug(f"跳过无效商品: {cleaned.get('title', 'Unknown')}")

            except Exception as e:
                logger.warning(f"处理商品时出错: {str(e)}")
                continue

        # 去重
        processed = ProductProcessor._deduplicate(processed)

        # 按价格排序
        processed.sort(key=lambda p: p.price)

        logger.info(f"商品处理完成，有效商品数: {len(processed)}")
        return processed

    @staticmethod
    def _clean_product(product: Dict) -> Dict:
        """
        清洗单个商品数据

        Args:
            product: 原始商品数据

        Returns:
            清洗后的商品数据
        """
        cleaned = {}

        # 清洗标题
        title = product.get('title', '').strip()
        cleaned['title'] = title

        # 清洗价格
        price = product.get('price', 0)
        if isinstance(price, str):
            # 去除价格中的非数字字符
            price_str = ''.join(filter(lambda x: x.isdigit() or x == '.', price))
            try:
                price = float(price_str) if price_str else 0.0
            except ValueError:
                price = 0.0
        cleaned['price'] = float(price) if price else 0.0

        # 清洗URL
        url = product.get('url', '').strip()
        # 确保URL是完整的
        if url and not url.startswith('http'):
            url = 'https:' + url if url.startswith('//') else 'https://' + url
        cleaned['url'] = url

        # 清洗销量
        sales = product.get('sales')
        cleaned['sales'] = sales.strip() if sales else None

        # 清洗店铺名称
        shop_name = product.get('shop_name')
        cleaned['shop_name'] = shop_name.strip() if shop_name else None

        # 清洗评价数量
        reviews_count = product.get('reviews_count')
        cleaned['reviews_count'] = reviews_count.strip() if reviews_count else None

        # 保留来源平台
        source = product.get('source')
        cleaned['source'] = source.strip() if source else None

        # 清洗图片URL
        image_url = product.get('image_url')
        if image_url:
            image_url = image_url.strip()
            if image_url.startswith('//'):
                image_url = 'https:' + image_url
        cleaned['image_url'] = image_url

        # 清洗发货地
        location = product.get('location')
        cleaned['location'] = location.strip() if location else None

        return cleaned

    @staticmethod
    def _is_valid_product(product: Dict) -> bool:
        """
        验证商品数据是否有效

        Args:
            product: 商品数据

        Returns:
            是否有效
        """
        # 必需字段
        if not product.get('title'):
            return False

        if not product.get('url'):
            return False

        # 价格必须大于0且小于1000000（过滤异常价格）
        price = product.get('price', 0)
        if price <= 0 or price > 1000000:
            return False

        return True

    @staticmethod
    def _deduplicate(products: List[Product]) -> List[Product]:
        """
        去除重复商品（基于商品ID）

        Args:
            products: 商品列表

        Returns:
            去重后的商品列表
        """
        import re
        seen_ids = {}  # Changed to dict to track duplicates
        unique_products = []

        for product in products:
            # 从URL中提取商品ID
            url = product.url
            source = product.source or 'unknown'
            id_match = re.search(r'[?&]id=(\d+)', url)

            if id_match:
                product_id = id_match.group(1)
            else:
                # 如果没有ID参数，使用完整URL作为标识
                product_id = url

            # 组合 平台+商品ID 作为唯一标识，避免跨平台误去重
            unique_key = f"{source}:{product_id}"

            if unique_key not in seen_ids:
                seen_ids[unique_key] = 1
                unique_products.append(product)
            else:
                seen_ids[unique_key] += 1

        if len(products) != len(unique_products):
            # Log the most duplicated items
            duplicates = [(k, v) for k, v in seen_ids.items() if v > 1]
            duplicates.sort(key=lambda x: x[1], reverse=True)
            logger.info(f"去重: {len(products)} -> {len(unique_products)}")
            if duplicates[:5]:
                logger.warning(f"重复最多的商品ID: {duplicates[:5]}")

        return unique_products
