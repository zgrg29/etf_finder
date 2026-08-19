import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.express as px
from datetime import datetime, timedelta

# 页面基本配置
st.set_page_config(
    page_title="全球真实 ETF 智能发掘与对比平台",
    page_icon="🌍",
    layout="wide"
)

st.title("🌍 全球真实 ETF 动态发掘与回报率对比系统")
st.markdown("本系统通过实时对接全球金融数据接口，自动发掘各交易所（澳洲 ASX、美国美股、中国沪深、日本东京等）上市的真实 ETF，并进行多维度回报对比。")

# ==========================================
# 1. 侧边栏控制面板
# ==========================================
st.sidebar.header("🎛️ 筛选与发掘控制面板")

# 1. 国家选择
country_option = st.sidebar.selectbox(
    "1. 选择目标国家/交易所市场",
    ["澳洲 (ASX)", "美国 (US)", "中国 (A股)", "日本 (TSE)"],
    index=0
)

# 2. 对比年限选择（默认10年，1-20年）
years_option = st.sidebar.slider(
    "2. 选择对比的回报率年限 (年)",
    min_value=1,
    max_value=20,
    value=10
)

# 3. 选取回报率最高的前 N 个 ETF（默认前10，5-50）
top_n_option = st.sidebar.slider(
    "3. 选取回报率最高的前 N 个 ETF",
    min_value=5,
    max_value=50,
    value=10
)

# ==========================================
# 2. 动态发掘 ETF 列表核心函数
# ==========================================
@st.cache_data(ttl=3600)
def dynamic_discover_etfs(market_name):
    """
    根据用户选择的国家，动态发掘和搜罗该市场主流及可获得的 ETF 清单
    """
    discovered_dict = {}
    
    # 针对不同市场的关键词与后缀规则定义
    market_rules = {
        "澳洲 (ASX)": {"query": "ETF ASX", "suffix": ".AX"},
        "美国 (US)": {"query": "ETF Fund", "suffix": ""},
        "中国 (A股)": {"query": "ETF", "suffix": (".SS", ".SZ")},
        "日本 (TSE)": {"query": "ETF", "suffix": ".T"}
    }
    
    rule = market_rules.get(market_name, {"query": "ETF", "suffix": ""})
    
    try:
        # 使用 yfinance 动态搜索接口发掘资产
        search_obj = yf.Search(rule["query"], max_results=40)
        quotes = search_obj.quotes
        
        for q in quotes:
            symbol = q.get('symbol', '')
            name = q.get('shortname', q.get('longname', symbol))
            q_type = q.get('quoteType', '')
            
            # 严格过滤筛选属于 ETF 且匹配交易所后缀的标的
            is_match = False
            if market_name == "澳洲 (ASX)" and symbol.endswith(".AX"):
                is_match = True
            elif market_name == "日本 (TSE)" and symbol.endswith(".T"):
                is_match = True
            elif market_name == "中国 (A股)" and (symbol.endswith(".SS") or symbol.endswith(".SZ")):
                is_match = True
            elif market_name == "美国 (US)" and '.' not in symbol and len(symbol) <= 5:
                is_match = True
                
            if is_match or q_type == 'ETF':
                if symbol not in discovered_dict:
                    discovered_dict[symbol] = name
    except Exception as e:
        st.warning(f"网络动态检索遇到点小状况，已自动加载该市场的标准精选补充库: {e}")

    # 兜底补充经典代表性 ETF（确保用户首次打开一定有丰富且含金量的标的可供对比发掘）
    fallbacks = {
        "澳洲 (ASX)": {
            "NDQ.AX": "Betashares Nasdaq 100 ETF", "VAS.AX": "Vanguard Australian Shares ETF", 
            "IVV.AX": "iShares S&P 500 ETF", "IOZ.AX": "iShares Core S&P/ASX 200 ETF",
            "VGS.AX": "Vanguard MSCI Index International Shares ETF", "VDHG.AX": "Vanguard Diversified High Growth ETF",
            "HACK.AX": "Betashares Global Cybersecurity ETF", "A200.AX": "BetaShares Australia 200 ETF"
        },
        "美国 (US)": {
            "QQQ": "Invesco QQQ Trust", "SPY": "SPDR S&P 500 ETF Trust", 
            "VTI": "Vanguard Total Stock Market ETF", "VOO": "Vanguard S&P 500 ETF",
            "IWM": "iShares Russell 2000 ETF", "DIA": "SPDR Dow Jones Industrial Average ETF",
            "ARKK": "ARK Innovation ETF", "XLF": "Financial Select Sector SPDR Fund"
        },
        "中国 (A股)": {
            "510300.SS": "华泰柏瑞沪深300ETF", "510500.SS": "南方中证500ETF", 
            "512880.SS": "华宝中证银行ETF", "512100.SS": "华夏中证全指证券公司ETF",
            "588000.SS": "华夏科创50ETF", "159915.SZ": "易方达创业板ETF"
        },
        "日本 (TSE)": {
            "1306.T": "NEXT FUNDS TOPIX ETF", "1321.T": "NEXT FUNDS Nikkei 225 ETF",
            "2516.T": "NEXT FUNDS Tokyo Stock Exchange 100 Index ETF"
        }
    }
    
    # 合并动态搜罗结果与经典补充库
    default_list = fallbacks.get(market_name, {})
    for k, v in default_list.items():
        if k not in discovered_dict:
            discovered_dict[k] = v
            
    return discovered_dict

# 获取当前市场的 ETF 池
etf_pool = dynamic_discover_etfs(country_option)

st.sidebar.markdown(f"---")
st.sidebar.info(f"✨ 当前市场成功发掘并加载了 **{len(etf_pool)}** 只候选 ETF 资产。")

# ==========================================
# 3. 批量获取真实数据并计算回报率
# ==========================================
@st.cache_data(ttl=86400)
def fetch_and_calculate_returns(tickers_dict, target_years):
    valid_data = []
    end_date = datetime.now()
    start_date = end_date - timedelta(days=target_years * 365 + 30) # 多取一个月确保交易日足够
    
    tickers = list(tickers_dict.keys())
    
    # 批量下载历史行情
    try:
        raw_data = yf.download(tickers, start=start_date, end=end_date, progress=False, group_by='ticker')
    except Exception:
        raw_data = pd.DataFrame()

    for ticker, name in tickers_dict.items():
        try:
            # 提取单只 ETF 数据兼容单双层列结构
            if len(tickers) == 1:
                df_ticker = raw_data
            else:
                df_ticker = raw_data[ticker] if ticker in raw_data else pd.DataFrame()
                
            df_ticker = df_ticker.dropna(subset=['Close'])
            
            if len(df_ticker) < 5: # 数据量太少直接跳过
                continue
                
            # 计算上市真实年限（根据历史数据跨度）
            first_date = df_ticker.index[0]
            actual_age_years = (end_date - first_date).days / 365.25
            
            # 规则核心：如果某个 ETF 上市年限小于用户选定的 years_option，则剔除（不满足长周期对比）
            if actual_age_years < target_years:
                continue
                
            # 计算回报率
            start_price = df_ticker['Close'].iloc[0]
            end_price = df_ticker['Close'].iloc[-1]
            total_return = ((end_price - start_price) / start_price) * 100
            
            # 获取历年收盘价用于画折线图轨迹
            yearly_resampled = df_ticker['Close'].resample('YE').last()
            
            # 抓取官方简介
            t_info = yf.Ticker(ticker).info
            description = t_info.get('longBusinessSummary', '该基金暂无详细官方文本简介，主要追踪对应标的指数收益。')
            
            valid_data.append({
                "ticker": ticker,
                "name": name,
                "desc": description,
                "age": round(actual_age_years, 1),
                "return_rate": round(total_return, 2),
                "price_history": yearly_resampled
            })
        except Exception:
            continue
            
    return valid_data

# 执行计算
with st.spinner(f"正在从全球服务器实时拉取并计算 {country_option} 市场的 ETF 历史表现，请稍候..."):
    processed_results = fetch_and_calculate_returns(etf_pool, years_option)

# 转换为 DataFrame 并按回报率降序排序，截取前 N 个
df_result = pd.DataFrame(processed_results)
if not df_result.empty:
    df_result = df_result.sort_values(by="return_rate", ascending=False).reset_index(drop=True)
    df_result = df_result.head(top_n_option)

# ==========================================
# 4. 主界面展示与绘图
# ==========================================
st.markdown("---")

if df_result.empty:
    st.warning(f"⚠️ 在 **{country_option}** 市场中，没有找到满足上市满 **{years_option} 年** 条件的 ETF。请尝试在侧边栏缩短对比年限（例如设为 1~3 年）。")
else:
    st.success(f"🎉 成功筛选出符合条件的前 **{len(df_result)}** 只高性能 ETF！")
    
    # 绘制折线图
    st.subheader(f"📈 表现最高的前 {len(df_result)} 只 ETF 近 {years_option} 年回报率走势折线图")
    
    chart_rows = []
    for _, row in df_result.iterrows():
        t_code = row["ticker"]
        hist = row["price_history"]
        base_price = hist.iloc[0] if len(hist) > 0 and hist.iloc[0] > 0 else 1.0
        
        for date_idx, val in hist.items():
            year_label = str(date_idx.year)
            # 计算相对于起点的累计涨幅百分比轨迹
            pct_gain = ((val - base_price) / base_price) * 100
            chart_rows.append({
                "ETF": t_code,
                "Year": year_label,
                "ReturnPct": round(pct_gain, 2)
            })
            
    df_chart = pd.DataFrame(chart_rows)
    
    if not df_chart.empty:
        fig = px.line(
            df_chart,
            x="Year",
            y="ReturnPct",
            color="ETF",
            markers=True,
            labels={"Year": "年份", "ReturnPct": "累计回报率 (%)", "ETF": "ETF 代码"},
            title=f"{country_option} 市场顶尖 ETF 历史回报增长曲线"
        )
        fig.update_layout(height=500, hovermode="x unified")
        st.plotly_chart(fig, use_container_width=True)
        
    st.markdown("---")
    
    # ==========================================
    # 5. 按照排名列出名称、回报率和介绍
    # ==========================================
    st.subheader(f"📋 官方排名列表与基金详情（按 {years_option} 年总回报排序）")
    
    for idx, row in df_result.iterrows():
        rank = idx + 1
        with st.container():
            col1, col2, col3 = st.columns([1, 2, 7])
            
            with col1:
                if rank == 1:
                    st.markdown("### 🥇 第 1 名")
                elif rank == 2:
                    st.markdown("### 🥈 第 2 名")
                elif rank == 3:
                    st.markdown("### 🥉 第 3 名")
                else:
                    st.markdown(f"### 第 {rank} 名")
                    
            with col2:
                st.markdown(f"**{row['ticker']}**")
                st.markdown(f"总回报: **{row['return_rate']}%**")
                st.caption(f"已上市年限: {row['age']} 年")
                
            with col3:
                st.markdown(f"**名称:** {row['name']}")
                st.markdown(f"**基金简介:** {row['desc'][:350]}...")
                
            st.markdown("---")
