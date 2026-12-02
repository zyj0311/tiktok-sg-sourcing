import sqlite3
from pathlib import Path
from datetime import date
import pandas as pd
import streamlit as st

APP_DIR = Path(__file__).parent
DB = APP_DIR / "data" / "sourcing.db"
DB.parent.mkdir(exist_ok=True)

st.set_page_config(page_title="TikTok SG 智能选品", page_icon="🛍️", layout="wide")

def conn():
    c = sqlite3.connect(DB, check_same_thread=False)
    c.execute("""CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, category TEXT,
        source TEXT, supplier_cost REAL DEFAULT 0, weight_g REAL DEFAULT 0,
        sell_price_sgd REAL DEFAULT 0, shipping_sgd REAL DEFAULT 0,
        platform_rate REAL DEFAULT 0.10, other_cost_sgd REAL DEFAULT 0,
        demand_score REAL DEFAULT 50, competition_score REAL DEFAULT 50,
        video_score REAL DEFAULT 50, notes TEXT, created_at TEXT DEFAULT CURRENT_DATE
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS shop_metrics (
        id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, product_name TEXT,
        sku TEXT, orders INTEGER DEFAULT 0, units INTEGER DEFAULT 0,
        gmv_sgd REAL DEFAULT 0, refunds_sgd REAL DEFAULT 0, source TEXT
    )""")
    c.commit()
    return c

def load_products(c):
    return pd.read_sql_query("SELECT * FROM products ORDER BY id DESC", c)

def score_row(r):
    # Scores are user-entered proxies, not platform-reported market statistics.
    demand = float(r.get("demand_score", 50) or 0)
    competition = float(r.get("competition_score", 50) or 0) # higher = more competition
    video = float(r.get("video_score", 50) or 0)
    return round(max(0, min(100, demand*.25 + (100-competition)*.20 +
                             min(100, max(0, r.get("margin_pct", 0)*2.5))*.25 +
                             max(0, min(100, 100-float(r.get("weight_g",0))/30))*0.15 +
                             video*.15)), 1)

def enrich(df):
    if df.empty:
        return df
    d = df.copy()
    d["platform_fee_sgd"] = d["sell_price_sgd"] * d["platform_rate"]
    d["estimated_profit_sgd"] = (d["sell_price_sgd"] - d["supplier_cost"] -
        d["shipping_sgd"] - d["platform_fee_sgd"] - d["other_cost_sgd"])
    d["margin_pct"] = d.apply(lambda x: (x["estimated_profit_sgd"]/x["sell_price_sgd"]*100)
                              if x["sell_price_sgd"] else 0, axis=1)
    d["selection_score"] = d.apply(score_row, axis=1)
    return d

st.title("🛍️ TikTok SG 智能选品系统")
st.caption("MVP · 新加坡站 · 本地 SQLite 持久化 · 市场数据需注明来源，不把估算当作真实销量")

c = conn()
p1, p2, p3, p4 = st.tabs(["📊 总览", "🔎 商品池", "💰 利润计算器", "📥 数据导入 / 导出"])

with p1:
    df = enrich(load_products(c))
    m = pd.read_sql_query("SELECT * FROM shop_metrics", c)
    a,b,d,e = st.columns(4)
    a.metric("商品池数量", len(df))
    b.metric("建议重点测试", int((df["selection_score"] >= 75).sum()) if not df.empty else 0)
    d.metric("平均预估毛利率", f'{df["margin_pct"].mean():.1f}%' if not df.empty else "—")
    e.metric("导入店铺订单数", int(m["orders"].sum()) if not m.empty else 0)
    st.subheader("选品优先级")
    if not df.empty:
        cols = ["name","category","sell_price_sgd","estimated_profit_sgd","margin_pct","selection_score"]
        view = df.sort_values("selection_score", ascending=False)[cols].rename(columns={
            "name":"商品","category":"类目","sell_price_sgd":"售价 S$",
            "estimated_profit_sgd":"预估单件利润 S$","margin_pct":"预估毛利率 %",
            "selection_score":"选品分"})
        st.dataframe(view, use_container_width=True, hide_index=True)
        st.bar_chart(df.set_index("name")["selection_score"])
    else:
        st.info("商品池目前为空。到「商品池」添加商品，或在「数据导入」上传 CSV。")
    st.subheader("新加坡关键词趋势（Google Trends 搜索兴趣指数）")
    trend_file = APP_DIR / "data" / "trend_snapshots.csv"
    if trend_file.exists():
        try:
            trends = pd.read_csv(trend_file)
            if not trends.empty:
                trends["date"] = pd.to_datetime(trends["date"], errors="coerce")
                latest = (trends.sort_values("date").groupby(["keyword","geo"], as_index=False).tail(1)
                          .sort_values("interest_0_100", ascending=False))
                st.dataframe(latest[["keyword","geo","date","interest_0_100","source"]],
                             use_container_width=True, hide_index=True)
                st.caption("指数 0–100 是每个关键词自身时间范围内的相对搜索热度；不同关键词分别查询时不可直接当作绝对搜索量比较，也不是 TikTok 销量。")
            else:
                st.info("趋势快照暂时为空。可运行 GitHub Actions 中的 Daily market keyword trends 工作流。")
        except Exception as exc:
            st.warning(f"读取趋势快照失败：{exc}")
    else:
        st.info("尚无趋势快照。部署 GitHub Actions 后可每天自动更新；本地可运行 python scripts/daily_refresh.py。")
    st.subheader("店铺数据")
    if not m.empty:
        st.metric("累计 GMV", f'S${m["gmv_sgd"].sum():,.2f}')
        st.dataframe(m.sort_values("date", ascending=False), use_container_width=True, hide_index=True)
    else:
        st.caption("尚未导入店铺订单/商品表现 CSV。")

with p2:
    st.subheader("新增待评估商品")
    with st.form("new_product"):
        name = st.text_input("商品名称 *")
        category = st.text_input("类目", placeholder="家居 / 美妆 / 3C")
        source = st.text_input("数据来源", placeholder="手动调研 / Creative Center / 供应商")
        x1,x2,x3 = st.columns(3)
        cost = x1.number_input("采购成本 (S$)", min_value=0.0, step=0.5)
        weight = x2.number_input("包装重量 (g)", min_value=0.0, step=50.0)
        price = x3.number_input("计划售价 (S$)", min_value=0.0, step=1.0)
        x4,x5,x6 = st.columns(3)
        shipping = x4.number_input("单件物流成本 (S$)", min_value=0.0, step=0.5)
        fee = x5.number_input("平台综合费率 (%)", min_value=0.0, max_value=100.0, value=10.0, step=0.5)
        other = x6.number_input("其他单件成本 (S$)", min_value=0.0, step=0.5)
        x7,x8,x9 = st.columns(3)
        demand = x7.slider("需求趋势评分 (0-100)", 0, 100, 50)
        competition = x8.slider("竞争强度 (0-100，越高越卷)", 0, 100, 50)
        video = x9.slider("短视频展示潜力 (0-100)", 0, 100, 50)
        notes = st.text_area("备注")
        submitted = st.form_submit_button("加入商品池")
        if submitted:
            if not name.strip():
                st.error("请填写商品名称。")
            else:
                c.execute("""INSERT INTO products
                (name,category,source,supplier_cost,weight_g,sell_price_sgd,shipping_sgd,
                 platform_rate,other_cost_sgd,demand_score,competition_score,video_score,notes)
                 VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                 (name,category,source,cost,weight,price,shipping,fee/100,other,
                  demand,competition,video,notes))
                c.commit()
                st.success("已加入商品池。")
                st.rerun()
    df = enrich(load_products(c))
    if not df.empty:
        st.subheader("商品清单")
        st.dataframe(df, use_container_width=True, hide_index=True)
        ids = df["id"].tolist()
        delete_id = st.selectbox("删除商品 ID", ["不删除"] + ids)
        if st.button("删除所选商品") and delete_id != "不删除":
            c.execute("DELETE FROM products WHERE id=?", (int(delete_id),))
            c.commit()
            st.rerun()

with p3:
    st.subheader("单品利润试算")
    q1,q2,q3 = st.columns(3)
    sale = q1.number_input("售价 S$", min_value=0.0, value=29.90, step=1.0, key="calc_sale")
    buy = q2.number_input("采购成本 S$", min_value=0.0, value=5.0, step=0.5, key="calc_buy")
    ship = q3.number_input("跨境物流 S$", min_value=0.0, value=5.0, step=0.5, key="calc_ship")
    q4,q5,q6 = st.columns(3)
    rate = q4.number_input("平台综合费率 %", min_value=0.0, max_value=100.0, value=10.0, step=0.5, key="calc_rate")
    ads = q5.number_input("广告/达人/优惠等 S$", min_value=0.0, value=0.0, step=0.5, key="calc_ads")
    returns = q6.number_input("退货损耗预留 S$", min_value=0.0, value=0.0, step=0.5, key="calc_returns")
    fees = sale * rate / 100
    profit = sale - buy - ship - fees - ads - returns
    r1,r2,r3 = st.columns(3)
    r1.metric("预估单件净贡献", f"S${profit:,.2f}")
    r2.metric("预估贡献率", f"{profit/sale*100:.1f}%" if sale else "—")
    r3.metric("盈亏平衡售价", f"S${(buy+ship+ads+returns)/(1-rate/100):,.2f}" if rate < 100 else "—")
    st.warning("费率、物流和退货预留均需按你的实际 TikTok 合同、物流账单及活动费用校准；此处不是官方费率报价。")

with p4:
    st.subheader("导入商品池 CSV")
    st.caption("字段：name, category, source, supplier_cost, weight_g, sell_price_sgd, shipping_sgd, platform_rate, other_cost_sgd, demand_score, competition_score, video_score, notes")
    template = pd.DataFrame(columns=["name","category","source","supplier_cost","weight_g","sell_price_sgd","shipping_sgd","platform_rate","other_cost_sgd","demand_score","competition_score","video_score","notes"])
    st.download_button("下载商品模板", template.to_csv(index=False).encode("utf-8-sig"), "products_template.csv", "text/csv")
    upload = st.file_uploader("上传商品 CSV", type=["csv"], key="products_upload")
    if upload:
        imp = pd.read_csv(upload).fillna("")
        required = {"name"}
        if not required.issubset(imp.columns):
            st.error("CSV 至少需要 name 列。")
        else:
            for col, default in {"category":"","source":"CSV导入","supplier_cost":0,"weight_g":0,
              "sell_price_sgd":0,"shipping_sgd":0,"platform_rate":0.10,"other_cost_sgd":0,
              "demand_score":50,"competition_score":50,"video_score":50,"notes":""}.items():
                if col not in imp: imp[col] = default
            if st.button("确认导入商品"):
                imp.to_sql("products", c, if_exists="append", index=False)
                st.success(f"已导入 {len(imp)} 条商品。")
    st.divider()
    st.subheader("导入店铺表现 CSV")
    st.caption("字段：date, product_name, sku, orders, units, gmv_sgd, refunds_sgd。请从 Seller Center 导出后整理成此格式。")
    shop_template = pd.DataFrame(columns=["date","product_name","sku","orders","units","gmv_sgd","refunds_sgd"])
    st.download_button("下载店铺数据模板", shop_template.to_csv(index=False).encode("utf-8-sig"), "shop_metrics_template.csv", "text/csv")
    shop_upload = st.file_uploader("上传店铺表现 CSV", type=["csv"], key="shop_upload")
    if shop_upload:
        sim = pd.read_csv(shop_upload).fillna("")
        if "date" not in sim or "product_name" not in sim:
            st.error("请确认 CSV 包含 date 和 product_name 列。")
        elif st.button("确认导入店铺数据"):
            sim["source"] = "Seller Center CSV"
            for col, default in {"sku":"","orders":0,"units":0,"gmv_sgd":0,"refunds_sgd":0}.items():
                if col not in sim: sim[col] = default
            sim.to_sql("shop_metrics", c, if_exists="append", index=False)
            st.success(f"已导入 {len(sim)} 条店铺记录。")
    st.divider()
    st.subheader("导出备份")
    products = load_products(c)
    metrics = pd.read_sql_query("SELECT * FROM shop_metrics", c)
    st.download_button("导出商品池", products.to_csv(index=False).encode("utf-8-sig"), "products_backup.csv", "text/csv")
    st.download_button("导出店铺数据", metrics.to_csv(index=False).encode("utf-8-sig"), "shop_metrics_backup.csv", "text/csv")

st.divider()
st.caption("数据边界：本版本不抓取 TikTok 页面、不绕过登录/反爬，也不虚构全站销量。市场竞品数据需来自授权 API、合规公开来源或用户导入。")
