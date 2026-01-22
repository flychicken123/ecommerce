from pydantic import BaseModel, Field
from typing import List, Optional


class SearchRequest(BaseModel):
    """搜索请求模型"""
    keyword: str = Field(..., min_length=1, max_length=50, description="搜索关键词")
    requirement: str = Field(..., min_length=1, max_length=500, description="用户需求描述")
    max_results: int = Field(default=250, ge=10, le=500, description="最大结果数量")


class Product(BaseModel):
    """商品模型"""
    title: str = Field(..., description="商品标题")
    price: float = Field(..., description="商品价格")
    sales: Optional[str] = Field(None, description="销量")
    shop_name: Optional[str] = Field(None, description="店铺名称")
    url: str = Field(..., description="商品链接")
    reviews_count: Optional[str] = Field(None, description="评价数量")
    source: Optional[str] = Field(None, description="来源平台 (taobao/1688)")
    image_url: Optional[str] = Field(None, description="商品图片链接")
    location: Optional[str] = Field(None, description="发货地")


class AIRecommendation(BaseModel):
    """AI推荐结果模型"""
    rank: int = Field(..., description="推荐排名")
    product_index: int = Field(..., description="商品在列表中的索引")
    reason: str = Field(..., description="推荐理由")
    match_score: int = Field(..., ge=0, le=100, description="匹配度评分")


class AIAnalysisResult(BaseModel):
    """AI分析结果模型"""
    analysis: str = Field(..., description="整体分析说明")
    recommendations: List[AIRecommendation] = Field(..., description="推荐列表")


class RecommendationWithProduct(BaseModel):
    """带商品信息的推荐结果"""
    rank: int
    product: Product
    reason: str
    match_score: int


class SearchResponse(BaseModel):
    """搜索响应模型"""
    status: str = Field(..., description="响应状态")
    data: Optional[dict] = Field(None, description="响应数据")
    message: Optional[str] = Field(None, description="错误或提示信息")
