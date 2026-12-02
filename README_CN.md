# TikTok SG 智能选品系统（MVP）

## 当前版本能做什么
- Streamlit 网页后台：商品池、利润试算、店铺 CSV 导入、CSV 备份。
- SQLite 本地持久化。
- GitHub Actions 每天 UTC 01:00（新加坡 09:00）更新 Google Trends 关键词趋势快照。
- 趋势值是 Google 搜索兴趣指数（0–100），不是 TikTok 销量、GMV 或全站排名。
- 市场候选商品需手工录入或从有权限的官方/合规来源导入。

## 本地运行（最简单）
1. 安装 Python 3.10 或更新版本。
2. 解压项目，在项目目录打开终端。
3. 执行：
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # macOS/Linux:
   source .venv/bin/activate
   pip install -r requirements.txt
   streamlit run app.py
   ```
4. 浏览器打开终端显示的本地地址，通常是 http://localhost:8501。

## 免费部署到网页
1. 创建 GitHub 仓库并上传本项目文件。
2. 打开 https://share.streamlit.io/ ，用 GitHub 登录。
3. Create app，选择仓库、分支和 `app.py`，点击 Deploy。
4. GitHub 仓库 Settings → Actions → General，允许 workflow 写入仓库内容（Read and write permissions）。
5. Actions → Daily market keyword trends → Run workflow，手动测试一次；之后每天新加坡时间约 09:00 自动运行。
6. Streamlit Community Cloud 会从仓库部署应用；趋势 CSV 更新后，应用重启/重新加载后读取新快照。

## 重要：云端持久化限制
Streamlit Community Cloud 的本地文件系统不应视为可靠数据库。此 MVP 的 SQLite 适合本地运行。若部署云端并长期保存店铺数据，下一步应接入 Supabase/Postgres 等持久化数据库，并给后台加登录保护。不要把订单个人资料、客户电话/地址、Access Token 放入公开仓库或公开应用。

## CSV 模板
商品 CSV 至少包含 `name`，推荐字段：
`name,category,source,supplier_cost,weight_g,sell_price_sgd,shipping_sgd,platform_rate,other_cost_sgd,demand_score,competition_score,video_score,notes`

店铺表现 CSV：
`date,product_name,sku,orders,units,gmv_sgd,refunds_sgd`

建议只导入汇总数据，避免客户个人信息。

## TikTok Shop 官方 API 申请
1. 打开 https://partner.tiktokshop.com/ ，注册 Partner Center 开发者账号。
2. 根据开发者类型选择 Seller Developer（仅访问自己授权店铺）或 ISV/SaaS（面向多个卖家，审核要求更高）。
3. 创建应用，说明用途为“为自有 TikTok Shop Singapore 店铺提供订单、商品、财务及商品表现分析；仅在卖家授权范围内读取数据”。
4. 按最小权限申请 Products、Orders、Finance、Analytics；如要市场畅销榜/商品发现，查询是否可申请 Bestsellers Analytics 对应 scope（市场与账号资格以后台显示为准）。
5. 按官方流程完成 Seller Center OAuth 授权，保存 App Key、App Secret、Access Token、Shop Cipher 到安全的 Secrets/环境变量，不写入源码。
6. 先用官方 API Explorer / 测试店铺验证接口，再接入本系统。具体 endpoint、scope、签名算法以你获批账号当前文档为准。

## API 现状与边界
- Seller API 的数据范围通常是授权店铺，不等于整个新加坡站的竞品数据库。
- TikTok Shop Partner Center 文档列出的 Bestsellers Analytics API 可在获批 scope 和授权市场条件下提供畅销榜数据；需在你的开发者后台核实新加坡市场是否开放。
- Google Trends 本项目通过 `pytrends` 非官方客户端取数，不是 Google 官方 API；可能被限流或失效。失败时 workflow 不会生成新快照。
- TikTok Creative Center 可人工用于趋势研究：https://ads.tiktok.com/business/creativecenter/
- 不使用泄露的共享 API Key、未授权爬虫、绕过登录或反爬手段。

## 下一阶段
拿到 TikTok Shop App Key/Secret、Seller OAuth 授权和获批 scopes 后，再实现官方 API 的签名、Token 刷新、店铺绑定、订单/商品/分析数据同步。不要在未确认 API 权限前假设能读取竞品销量。
