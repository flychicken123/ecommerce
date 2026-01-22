// 页面元素
const searchForm = document.getElementById('searchForm');
const loadingSection = document.getElementById('loadingSection');
const resultsSection = document.getElementById('resultsSection');
const errorSection = document.getElementById('errorSection');
const searchBtn = document.getElementById('searchBtn');

// 表单提交处理
searchForm.addEventListener('submit', async (e) => {
    e.preventDefault();

    // 获取表单数据
    const keyword = document.getElementById('keyword').value.trim();
    const requirement = document.getElementById('requirement').value.trim();
    const maxResults = parseInt(document.getElementById('maxResults').value);

    // 验证
    if (!keyword || !requirement) {
        showError('请填写所有必填字段');
        return;
    }

    // 隐藏之前的结果和错误
    hideAllSections();

    // 显示加载状态
    loadingSection.classList.remove('hidden');
    searchBtn.disabled = true;
    searchBtn.textContent = '搜索中...';

    try {
        console.log('🔍 开始搜索:', { keyword, requirement, maxResults });

        // 发送搜索请求
        const response = await fetch('/api/search', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                keyword: keyword,
                requirement: requirement,
                max_results: maxResults
            })
        });

        console.log('📡 服务器响应状态:', response.status);
        const result = await response.json();
        console.log('📦 服务器响应数据:', result);

        if (result.status === 'success') {
            console.log('✅ 搜索成功，显示结果');
            displayResults(result.data);
        } else {
            console.error('❌ 搜索失败:', result.message);
            showError(result.message || '搜索失败，请重试');
        }

    } catch (error) {
        console.error('❌ 请求出错:', error);
        showError('网络错误，请检查连接后重试: ' + error.message);
    } finally {
        console.log('🏁 搜索流程结束');
        loadingSection.classList.add('hidden');
        searchBtn.disabled = false;
        searchBtn.textContent = '开始搜索';
    }
});

// 显示搜索结果
function displayResults(data) {
    console.log('✅ 收到搜索结果:', data);

    // 显示结果区域
    resultsSection.classList.remove('hidden');

    // 显示AI分析
    document.getElementById('analysisText').textContent = data.analysis;
    document.getElementById('totalFound').textContent = data.total_found;
    document.getElementById('processingTime').textContent = data.processing_time;

    // 显示推荐商品
    const recommendationsList = document.getElementById('recommendationsList');
    recommendationsList.innerHTML = '';

    if (data.recommendations && data.recommendations.length > 0) {
        console.log(`📦 显示 ${data.recommendations.length} 个推荐商品`);
        data.recommendations.forEach(rec => {
            const card = createProductCard(rec);
            recommendationsList.appendChild(card);
        });

        // 播放成功提示音（如果浏览器支持）
        try {
            const audio = new Audio('data:audio/wav;base64,UklGRnoGAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQoGAACBhYqFbF1fdJivrJBhNjVgodDbq2EcBj+a2/LDciUFLIHO8tiJNwgZaLvt559NEAxQp+PwtmMcBjiR1/LMeSwFJHfH8N2QQAoUXrTp66hVFApGn+DyvmwhBSuBzvLZiTYIGGS36+mjUBELTKXh8bllHAU2jdXvz3oqBSh+zPLaizsKFGK06euqVBEKRp/g8r5sIAUrgs/y2Ik2CBhltuvqo1IRDEyn4PG6ZRsENo3V8NCAPQcccszx3Y0+CRZiturrrVUSC0mh4fK/ayEELILP8tmJNgcYYrXs6qRRFApHoeDwvGsgBCuBzvLaiTYIGGS16+mjUBELTKXh8bllHAU2jdXvz3oqBSh+zPLaizsKFGK06euqVBEKRp/g8r5sIAUrgs/y2Ik2CBhltuvqo1IRDEyn4PG6ZRsENo3V8NCAPQcccszx3Y0+CRZiturrrVUSC0mh4fK/ayEELILP8tmJNgcYYrXs6qRRFApHoeDwvGsgBCuBzvLaiTYIGGS16+mjUBELTKXh8bllHAU2jdXvz3oqBSh+zPLaizsKFGK06euqVBEKRp/g8r5sIAUrgs/y2Ik2CBhltuvqo1IRDEyn4PG6ZRsENo3V8NCAPQcccszx3Y0+CRZiturrrVUSC0mh4fK/ayEELILP8tmJNgcYYrXs6qRRFApHoeDwvGsgBCuBzvLaiTYIGGS16+mjUBELTKXh8bllHAU2jdXvz3oqBSh+zPLaizsKFGK06euqVBEKRp/g8r5sIAUrgs/y2Ik2CBhltuvqo1IRDEyn4PG6ZRsENo3V8NCAPQcccszx3Y0+CRZiturrrVUSC0mh4fK/ayEELILP8tmJNgcYYrXs6qRRFApHoeDwvGsgBCuBzvLaiTYIGGS16+mjUBELTKXh8bllHAU2jdXvz3oqBSh+zPLaizsKFGK06euqVBEKRp/g8r5sIAUrgs/y2Ik2CBhltuvqo1IRDEyn4PG6ZRsENo3V8NCAPQcccszx3Y0+CRZiturrrVUSC0mh4fK/ayEELILP8tmJNgcYYrXs6qRRFApHoeDwvGsgBCuBzvLaiTYIGGS16+mjUBELTKXh8bllHAU2jdXvz3oqBSh+zPLaizsKFGK06euqVBEKRp/g8r5sIAUrgs/y2Ik2CBhltuvqo1IRDEyn4PG6ZRsENo3V8NCAPQcccszx3Y0+CRZiturrrVUSC0mh4fK/ayEELILP8tmJNgcYYrXs6qRRFApHoeDwvGsgBCuBzvLaiTYIGGS16+mjUBELTKXh8bllHAU2jdXvz3oqBSh+zPLaizsKFGK06euqVBEKRp/g8r5sIAUrgs/y2Ik2CBhltuvqo1IRDEyn4PG6ZRsENo3V8NCAPQcccszx3Y0+CRZiturrrVUSC0mh4fK/ayEELILP8tmJNgcYYrXs6qRRFApHoeDwvGsg=');
            audio.play().catch(() => {});
        } catch (e) {}

        // 显示浏览器通知（如果允许）
        if (window.Notification && Notification.permission === 'granted') {
            new Notification('搜索完成！', {
                body: `找到 ${data.recommendations.length} 个推荐商品`,
                icon: '/static/favicon.ico'
            });
        }

        // 修改页面标题提醒用户
        document.title = `✅ 找到 ${data.recommendations.length} 个商品 - 淘宝智能搜索`;
    } else {
        console.warn('⚠️  没有推荐商品');
        recommendationsList.innerHTML = '<p class="text-gray-500 text-center py-8">暂无推荐商品</p>';
    }

    // 滚动到结果区域
    resultsSection.scrollIntoView({ behavior: 'smooth' });
}

// 创建商品卡片
function createProductCard(rec) {
    const card = document.createElement('div');
    card.className = 'bg-white rounded-lg shadow-md hover:shadow-xl transition-shadow duration-200 p-6';

    // 排名标识
    const rankBadge = getRankBadge(rec.rank);

    // 匹配度颜色
    const scoreColor = getScoreColor(rec.match_score);

    card.innerHTML = `
        <div class="flex items-start space-x-4">
            <!-- 排名 -->
            <div class="flex-shrink-0">
                ${rankBadge}
            </div>

            <!-- 商品信息 -->
            <div class="flex-1 min-w-0">
                <!-- 标题 -->
                <h3 class="text-lg font-semibold text-gray-800 mb-2 hover:text-blue-600">
                    <a href="${rec.url}" target="_blank" class="line-clamp-2">
                        ${escapeHtml(rec.title)}
                    </a>
                </h3>

                <!-- 价格 -->
                <div class="mb-3">
                    <span class="text-3xl font-bold text-red-600">¥${rec.price.toFixed(2)}</span>
                </div>

                <!-- 推荐理由 -->
                <div class="bg-blue-50 rounded-lg p-3 mb-3">
                    <p class="text-sm text-gray-700">
                        <span class="font-semibold text-blue-700">推荐理由：</span>
                        ${escapeHtml(rec.reason)}
                    </p>
                </div>

                <!-- 匹配度 -->
                <div class="mb-3">
                    <div class="flex items-center justify-between mb-1">
                        <span class="text-sm font-medium text-gray-600">匹配度</span>
                        <span class="text-sm font-bold ${scoreColor}">${rec.match_score}%</span>
                    </div>
                    <div class="w-full bg-gray-200 rounded-full h-2">
                        <div class="match-score-bar bg-gradient-to-r from-blue-500 to-blue-600 h-2 rounded-full"
                             style="width: ${rec.match_score}%"></div>
                    </div>
                </div>

                <!-- 其他信息 -->
                <div class="flex flex-wrap gap-3 text-sm text-gray-600">
                    ${rec.sales ? `<span>销量: ${escapeHtml(rec.sales)}</span>` : ''}
                    ${rec.shop_name ? `<span>店铺: ${escapeHtml(rec.shop_name)}</span>` : ''}
                    ${rec.reviews_count ? `<span>评价: ${escapeHtml(rec.reviews_count)}</span>` : ''}
                </div>

                <!-- 查看详情按钮 -->
                <div class="mt-4">
                    <a href="${rec.url}" target="_blank"
                       class="inline-block bg-blue-600 hover:bg-blue-700 text-white font-semibold py-2 px-6 rounded-lg transition duration-200">
                        查看详情
                    </a>
                </div>
            </div>
        </div>
    `;

    return card;
}

// 获取排名徽章
function getRankBadge(rank) {
    const colors = {
        1: 'bg-yellow-500',
        2: 'bg-gray-400',
        3: 'bg-orange-600',
    };
    const bgColor = colors[rank] || 'bg-blue-500';

    return `
        <div class="${bgColor} text-white rounded-full w-12 h-12 flex items-center justify-center font-bold text-lg shadow-lg">
            ${rank}
        </div>
    `;
}

// 获取分数颜色
function getScoreColor(score) {
    if (score >= 80) return 'text-green-600';
    if (score >= 60) return 'text-blue-600';
    if (score >= 40) return 'text-yellow-600';
    return 'text-red-600';
}

// 显示错误
function showError(message) {
    errorSection.classList.remove('hidden');
    document.getElementById('errorMessage').textContent = message;
    errorSection.scrollIntoView({ behavior: 'smooth' });
}

// 隐藏所有结果区域
function hideAllSections() {
    loadingSection.classList.add('hidden');
    resultsSection.classList.add('hidden');
    errorSection.classList.add('hidden');
}

// HTML转义
function escapeHtml(text) {
    const map = {
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#039;'
    };
    return text.replace(/[&<>"']/g, m => map[m]);
}
