# 髮廊社群轉換分析系統 — 系統設計檔 (salonsd.md)

last update: 261107
來源需求: sasd/salonsa.md
參考資料: salon_social_conversion_synthetic_2400.xlsx（sheet `synthetic_data` 2400 列 × 25 欄；sheet `data_dictionary`）
架構: Django + ECharts，靜態檔目錄 `statics/`

---

## 0. 資料現況摘要（從 xlsx 實際讀取）

| 項目 | 內容 |
|---|---|
| 期間 | 2024-01-01 ~ 2026-10-15（922 個發布日） |
| 髮廊 | 8 家：沐光沙龍、微風造型、森系髮所、木木髮研、晴日髮廊、拾光造型、巷口髮廊、日常剪髮 |
| 平台 | Instagram(1012)、TikTok、小紅書、Facebook |
| 內容形式 | Reels短影音(1050)、圖文輪播、單張照片、限時動態 |
| 主題 (7) | 作品展示、優惠活動、設計師日常、客戶見證、改造前後、髮型教學、護髮知識 |
| CTA (5) | 預約諮詢、無明確CTA、留言互動、私訊了解、點擊預約連結 |
| 主要結果 | `attributed_store_visits`（平均 0.73，max 22，58% 為 0） |
| 到店 > 0 比例 | 42.0%（2024: 42.6%、2025: 42.5%、2026: 40.8%）→ 類別尚算平衡 |
| 付費推廣 | 28.4% 貼文；付費平均到店 1.10 vs 未付費 0.59 |

### 欄位分類（防止資料洩漏的關鍵）

| 類別 | 欄位 | 用途 |
|---|---|---|
| 識別 | record_id | 不入模 |
| 分群 | salon_id / salon_name | 特徵 + 篩選維度 |
| 時間 | publish_date | 時間切分驗證；衍生 month |
| **發布前可知 (Pre)** | weekday, is_weekend, platform, content_type, topic, cta_type, posting_hour, video_length_sec, paid_promotion, discount_pct | 「發布前」模型特徵 → 決策模擬使用 |
| **發布後中間指標 (Post)** | reach, video_views, engagement, profile_visits, booking_link_clicks | 「發布後」模型額外特徵；漏斗分析 |
| **結果 (Outcome)** | booking_inquiries, bookings, attributed_store_visits, conversion_rate_click_to_visit, estimated_attributed_revenue_ntd | 目標，**不可當特徵** |
| 金額參數 | avg_revenue_per_visit_ntd | 營收換算 |

---

## 第一階段：建議方式

### 1.1 要解決的商業問題
1. **哪種貼文會帶來實際到店？**（平台 × 形式 × 主題 × CTA × 時段 × 付費 × 折扣）
2. **發布前能否預測成效？** → 讓店家在發文前就挑最佳組合。
3. **預算該怎麼分配？** → 付費推廣與折扣的邊際效益、預估 ROI。

### 1.2 建模策略：兩種情境 × 兩種任務

| | 分類：會不會帶來到店 (`visits>0`) | 迴歸：帶來幾人到店 (`visits`) |
|---|---|---|
| **A. 發布前模型**（Pre 特徵） | 決策模擬主力 | 營收預估主力 |
| **B. 發布後模型**（Pre + Post 特徵） | 早期成效預警（發文 24h 後） | 對照上限，說明漏斗指標價值 |

候選模型（皆用 scikit-learn，避免額外編譯相依）：

| 代號 | 分類 | 迴歸 |
|---|---|---|
| baseline | DummyClassifier（多數類） | DummyRegressor（平均值） |
| lr | LogisticRegression | PoissonRegressor（計數資料適用） |
| rf | RandomForestClassifier | RandomForestRegressor |
| hgb | HistGradientBoostingClassifier | HistGradientBoostingRegressor(loss='poisson') |

> baseline 必須列出，用來「證明模型比瞎猜好」，是方法論可信度的核心。

### 1.3 驗證方法（可信度來源）
- **時間切分 (out-of-time)**：Train = 2024-01 ~ 2025-12（1702 筆），Test = 2026-01 ~ 2026-10（698 筆）。模擬「用過去預測未來」，避免隨機切分造成的樂觀偏差。
- **訓練集內 TimeSeriesSplit 5 折**做超參數選擇與穩定度（指標 mean ± std）。
- **固定 random_state=42**，結果可重現。
- 前處理用 `Pipeline + ColumnTransformer`（OneHot 類別、Standardize 數值），避免測試資料資訊外洩。

### 1.4 評估指標（正確率報表）
- 分類：Accuracy、Precision、Recall、F1、ROC-AUC、混淆矩陣、ROC 曲線、校準曲線。
- 迴歸：MAE、RMSE、R²、Poisson deviance、實際 vs 預測散佈圖、依預測十分位的 lift 圖。
- 可解釋性：Permutation Importance（模型無關），LR 係數方向。

### 1.5 決策模擬設計
資料中 **沒有實際花費金額、也沒有顧客人口特徵**，因此：
- **預算**：以參數化假設處理 —「每則付費推廣成本」（預設 NT$1,500，可在介面調整）與「折扣成本 = 預估營收 × discount_pct」。
- **客群**：以「髮廊 / 平台」作為可選客群代理（平台即受眾族群差異）；介面明確標示此限制。
- 模擬流程：使用者設定 → 產生候選貼文組合（笛卡兒積）→ 發布前迴歸模型預測到店 → × 該店平均客單價 → 扣成本 → 預估淨收益 / ROI → 排序推薦 Top N。
- 預算最佳化：給定總預算 B 與貼文數 N，以貪婪法依「每元增量到店」選擇哪些貼文付費推廣。

### 1.6 頁面規劃
1. **總覽 Dashboard**：KPI 卡、時間趨勢、漏斗（主線：觸及→觀看→互動→檔案瀏覽→預約點擊→到店；旁支：預約點擊→詢問→預約）、各維度到店率。
2. **方法論 Methodology**：資料說明、欄位分類（洩漏防護）、切分圖示、模型清單、驗證流程、限制。
3. **模型報表 Model Report**：各模型正確率比較表 + 圖（柱狀、ROC、混淆矩陣、散佈、重要度）。
4. **決策模擬 Simulator**：調整預算 / 選擇髮廊與平台 / 策略參數 → 即時預測結果與推薦。
5. **單筆預測 Predict**：輸入一則貼文規劃 → 到店機率、預估人數、營收。

---

## 第二階段：系統設計

### 2.1 目錄結構

```
salon/
├─ manage.py
├─ requirements.txt
├─ salon_social_conversion_synthetic_2400.xlsx
├─ sasd/                      # 需求與設計文件
│   ├─ salonsa.md
│   └─ salonsd.md
├─ salonproj/                 # Django 專案設定
│   ├─ settings.py
│   ├─ urls.py
│   └─ wsgi.py
├─ analytics/                 # 主 app
│   ├─ apps.py
│   ├─ models.py              # Post, ModelRun, ModelMetric
│   ├─ admin.py
│   ├─ urls.py
│   ├─ views.py               # 頁面 views
│   ├─ api.py                 # JSON API（給 ECharts）
│   ├─ forms.py               # 模擬 / 預測表單
│   ├─ services/
│   │   ├─ data_loader.py     # 讀 xlsx → DataFrame / DB
│   │   ├─ features.py        # 欄位分類、前處理 Pipeline
│   │   ├─ training.py        # 訓練、時間切分、CV、評估
│   │   ├─ metrics.py         # 指標與圖表資料（ROC、混淆矩陣…）
│   │   ├─ explain.py         # permutation importance
│   │   ├─ aggregates.py      # Dashboard 匯總、漏斗
│   │   └─ simulator.py       # 情境模擬、預算最佳化
│   ├─ management/commands/
│   │   ├─ import_posts.py    # python manage.py import_posts
│   │   └─ train_models.py    # python manage.py train_models
│   ├─ templates/analytics/
│   │   ├─ base.html
│   │   ├─ dashboard.html
│   │   ├─ methodology.html
│   │   ├─ model_report.html
│   │   ├─ simulator.html
│   │   ├─ predict.html
│   │   └─ partials/{_kpi_card.html,_chart.html,_filters.html}
│   └─ tests/
│       ├─ test_data_loader.py
│       ├─ test_features.py
│       ├─ test_training.py
│       ├─ test_simulator.py
│       └─ test_views_api.py
├─ statics/
│   ├─ css/app.css
│   ├─ js/echarts.min.js      # 本地放置，離線可用
│   ├─ js/common.js           # fetch 包裝、圖表 theme、resize
│   ├─ js/dashboard.js
│   ├─ js/model_report.js
│   ├─ js/simulator.js
│   └─ js/predict.js
└─ artifacts/                 # 訓練產出（joblib 模型、metrics.json）
```

settings: `STATICFILES_DIRS = [BASE_DIR / "statics"]`、`LANGUAGE_CODE="zh-hant"`、`TIME_ZONE="Asia/Taipei"`、DB 用 SQLite。

### 2.2 requirements.txt

```
Django>=5.0,<6.0
pandas>=2.2
numpy>=1.26
scikit-learn>=1.4
openpyxl>=3.1
joblib>=1.3
pytest>=8.0
pytest-django>=4.8
```
（ECharts 5.x 以靜態檔 `statics/js/echarts.min.js` 提供，不經 pip。）

### 2.3 資料模型 (analytics/models.py)

**Post**（對應 xlsx 每列）
| 欄位 | 型別 |
|---|---|
| record_id | CharField(pk) |
| salon_id, salon_name, weekday, platform, content_type, topic, cta_type | CharField(db_index 於篩選欄) |
| publish_date | DateField(db_index) |
| is_weekend, paid_promotion | BooleanField |
| posting_hour, video_length_sec, discount_pct | IntegerField |
| reach, video_views, engagement, profile_visits, booking_link_clicks, booking_inquiries, bookings, attributed_store_visits | IntegerField |
| conversion_rate_click_to_visit | FloatField |
| avg_revenue_per_visit_ntd, estimated_attributed_revenue_ntd | IntegerField |

**ModelRun**：id, created_at, scenario(pre/post), task(clf/reg), algo, params(JSON), train_range, test_range, artifact_path, is_best。
**ModelMetric**：run(FK), split(cv/test), name(accuracy/auc/mae…), value, std(null)。
圖表資料（ROC 點、混淆矩陣、importance）存於 `artifacts/metrics.json`，避免 DB 塞大量陣列。

### 2.4 程序（模組 / 函式）清單

| 模組 | 函式 | 說明 |
|---|---|---|
| data_loader | `load_excel(path) -> DataFrame` | 讀 `synthetic_data`，型別轉換、檢核欄位 |
| | `validate(df) -> list[str]` | 檢查：clicks≥1、轉化率 = visits/clicks、營收 = visits×客單價 |
| | `import_to_db(df)` | bulk_create / update_or_create |
| | `get_dataframe(filters=None)` | 由 DB 取資料（有快取） |
| features | `PRE_FEATURES, POST_FEATURES, TARGETS` | 欄位常數 |
| | `add_derived(df)` | month、is_video、has_discount、hour_bucket |
| | `build_preprocessor(scenario)` | ColumnTransformer |
| | `time_split(df, cutoff="2026-01-01")` | 回傳 train/test |
| training | `get_candidates(task)` | 回傳 {algo: estimator} |
| | `cross_validate_ts(pipe, X, y, task)` | TimeSeriesSplit 5 折 |
| | `train_all()` | 4 演算法 × 2 情境 × 2 任務 = 16 runs，存 joblib + DB |
| | `select_best(task, scenario)` | 分類依 AUC、迴歸依 Poisson deviance |
| | `load_model(task, scenario, algo="best")` | |
| metrics | `clf_metrics(y, proba, thr=0.5)` | acc/prec/rec/f1/auc + 混淆矩陣 |
| | `roc_points(y, proba)`、`calibration_points(...)` | |
| | `reg_metrics(y, pred)`、`lift_by_decile(y, pred)` | |
| explain | `permutation_importance_top(pipe, X, y, k=15)` | |
| aggregates | `kpis(df)`、`trend(df, freq="M")`、`funnel(df)`、`by_dimension(df, dim)`、`heatmap_weekday_hour(df)` | Dashboard 資料 |
| simulator | `make_scenarios(params)` | 產生候選組合 |
| | `predict_scenarios(df_scen)` | 機率、預估到店、營收 |
| | `evaluate_budget(params)` | 成本、淨收益、ROI |
| | `optimize_budget(budget, n_posts, params)` | 貪婪分配付費推廣 |
| | `predict_single(post_dict)` | 單筆預測 |

### 2.5 URL / View / Template 對照

| URL | View | Template / 回傳 |
|---|---|---|
| `/` | `dashboard` | dashboard.html |
| `/methodology/` | `methodology` | methodology.html |
| `/models/` | `model_report` | model_report.html |
| `/simulator/` | `simulator` | simulator.html |
| `/predict/` | `predict` (GET 表單 / POST 結果) | predict.html |
| `/api/kpis/?salon=&platform=&from=&to=` | `api.kpis` | JSON |
| `/api/trend/` | `api.trend` | JSON |
| `/api/funnel/` | `api.funnel` | JSON `{main:[{name,value,ratio}], branch:[…], overall_per_10k_reach}` |
| `/api/breakdown/<dim>/` | `api.breakdown` | JSON（dim ∈ platform/content_type/topic/cta_type/salon_name/posting_hour） |
| `/api/heatmap/` | `api.heatmap` | JSON |
| `/api/models/metrics/?task=&scenario=` | `api.model_metrics` | JSON 比較表 |
| `/api/models/curves/<run_id>/` | `api.model_curves` | ROC/混淆/散佈/lift/importance |
| `/api/simulate/` (POST JSON) | `api.simulate` | 情境結果 + Top N 推薦 |
| `/api/optimize/` (POST JSON) | `api.optimize` | 預算分配結果 |
| `/api/predict/` (POST JSON) | `api.predict` | 單筆預測 |

### 2.6 頁面內容與 ECharts 圖表

**dashboard.html**
- 篩選列：髮廊、平台、日期區間
- KPI 卡：貼文數、總觸及、總點擊、總到店、點擊→到店轉化率、估計歸因營收
- 折線：月別到店人數 & 營收（雙 Y 軸）
- 漏斗圖 (funnel)，兩個並排 funnel series（261114 修改）：
  - 主線：觸及→觀看→互動→檔案瀏覽→預約點擊→到店（到店轉化率定義為 到店÷預約點擊，比例不會超過 100%）
  - 旁支：預約點擊→預約詢問→預約（到店含未預約直接來店，故不放在主線）
  - 寬度為 log10 尺度；標籤顯示實際數字與相對前一階段比例；下方顯示「每萬次觸及帶來到店」
- 柱狀：各平台 / 形式 / 主題 / CTA 平均到店（tab 切換）
- 熱力圖：星期 × 發布時段 平均到店
- 箱型/柱狀：付費 vs 非付費、折扣級距

**methodology.html**（以靜態說明 + 少量圖）
- 商業問題 → 資料 → 欄位分類（洩漏防護表）→ 時間切分示意圖（ECharts 時間軸 markArea）→ 模型清單 → 驗證與指標 → 限制與假設（合成資料、無花費金額、無人口特徵、歸因為估計）

**model_report.html**
- 切換：任務（分類/迴歸）、情境（發布前/發布後）
- 指標比較表：各模型 CV mean±std 與 Test 值，最佳模型標記
- 柱狀：各模型 AUC / F1 / Accuracy（分類）或 MAE / RMSE / R²（迴歸），含 baseline
- ROC 曲線（多模型疊圖）、混淆矩陣熱力圖、校準曲線
- 實際 vs 預測散佈、十分位 lift 柱狀
- 特徵重要度橫條圖（Top 15）
- 發布前 vs 發布後 指標對照（說明漏斗中間指標的價值）

**simulator.html**
- 輸入：髮廊（客群代理）、平台多選、貼文數 N、總預算 B、每則付費成本、折扣%、內容形式/主題/CTA 限制、時段範圍
- 輸出：預估總到店、營收、成本、淨收益、ROI KPI 卡；Top N 推薦組合表；「付費 vs 不付費」比較柱狀；預算 vs 預估到店曲線（邊際遞減）；與歷史平均對照
- 互動：滑桿變更即 debounce 呼叫 `/api/simulate/`

**predict.html**
- 表單：Pre 特徵全部欄位
- 輸出：到店機率儀表 (gauge)、預估到店人數、預估營收，所用模型名稱與其 Test 指標

### 2.7 共用設計
- `base.html`：導覽列、載入 `echarts.min.js` 與 `common.js`、`{% block scripts %}`。
- `common.js`：`apiGet/apiPost`（含 CSRF）、`initChart(id)`、視窗 resize、統一色盤。
- 模型載入使用模組級快取（`functools.lru_cache`），避免每次請求讀 joblib。
- 若 `artifacts/` 無模型，頁面顯示「請先執行 `python manage.py train_models`」。

### 2.8 假設與限制（需於 methodology 頁揭露）
1. 資料為合成資料，結論僅示範方法。
2. 無實際廣告花費，預算模擬為參數化假設。
3. 無顧客人口資料，「客群」以髮廊/平台代理。
4. 到店為歸因估計，非因果效果；付費效益為相關性，非 A/B 實驗結果。

---

## 第三階段：產生程式及測試

### 3.1 實作順序
1. 建立專案骨架：`django-admin startproject salonproj .`、`startapp analytics`、settings、requirements.txt、`statics/` 放 echarts.min.js
2. models.py + migrate；`import_posts` command（含 validate）
3. features.py、training.py、metrics.py、explain.py；`train_models` command 產出 artifacts
4. aggregates.py + Dashboard API + dashboard.html/js
5. model_report API + 頁面
6. simulator.py + simulator API + 頁面
7. predict 頁
8. methodology 頁
9. 測試、整理 README

### 3.2 執行指令
```
pip install -r requirements.txt
python manage.py migrate
python manage.py import_posts salon_social_conversion_synthetic_2400.xlsx
python manage.py train_models
python manage.py runserver
pytest
```

### 3.3 測試計畫

| 測試檔 | 測試項目 |
|---|---|
| test_data_loader | 讀入 2400 列 25 欄；clicks≥1；轉化率與營收公式一致；重複匯入不重複 |
| test_features | PRE 特徵不含任何 Post/Outcome 欄；時間切分 train 最大日期 < test 最小日期；前處理可處理未見類別 (`handle_unknown="ignore"`) |
| test_training | 16 runs 皆產出；最佳分類模型 Test AUC > baseline（0.5）；最佳迴歸 MAE < baseline；結果可重現 |
| test_simulator | 付費=1 時預估到店 ≥ 付費=0（平均而言）；預算 0 時不付費；ROI 計算正確；optimize 不超預算 |
| test_views_api | 各頁 200；各 API 回傳 JSON 結構正確；篩選參數生效；predict 缺欄位回 400 |

---

## Checklist

### 第一階段 建議方式
- [x] 讀取並分析 xlsx 結構、資料字典
- [x] 欄位分類（Pre / Post / Outcome），確認洩漏風險
- [x] 定義商業問題、建模任務與情境
- [x] 選定候選模型與 baseline
- [x] 決定時間切分驗證與指標
- [x] 定義決策模擬方式與假設
- [ ] 與客戶確認：每則付費推廣成本預設值、是否需其他客群維度

### 第二階段 系統設計
- [x] 目錄結構、requirements.txt
- [x] DB 資料模型
- [x] 程序（services）清單
- [x] URL / View / Template / API 對照
- [x] 各頁面圖表規劃
- [x] 假設與限制

### 第三階段 產生程式及測試
- [x] Django 專案骨架、settings（statics、zh-hant）
- [x] statics/js/echarts.min.js 放置（ECharts 5.5.1）
- [x] models.py + migrations
- [x] import_posts command + 資料檢核（2400 筆，0 項問題）
- [x] features / training / metrics / explain
- [x] train_models command，產出 artifacts/*.joblib、metrics.json
- [x] （追加）模擬用 Isotonic 校準：修正挑選極端組合時的高估（calib_reg_*.joblib）
- [x] aggregates + Dashboard（API、template、JS）
- [x] Model Report（比較表、柱狀、ROC、混淆矩陣、校準、散佈、lift、重要度）
- [x] Simulator（模擬、預算最佳化）
- [x] Predict 單筆預測
- [x] Methodology 頁
- [x] 單元測試、API 測試全通過（42 passed）
- [x] 自動驗證：各頁 HTTP 200、靜態檔、CSRF POST、JS 語法檢查
- [ ] 手動驗證：瀏覽器中各頁圖表正常、篩選與滑桿即時更新、手機寬度可讀
- [x] README（安裝、執行、限制說明）
- [x] 使用說明：[salon_usage.md](salon_usage.md)（261114）
- [x] 修改 1：漏斗「詢問、預約」改為旁支，主線改為「預約點擊 → 到店」（261114，測試 42 passed）
- [x] 修改 2：導覽列右上方「輸出 HTML」按鈕（261114，測試 42 passed）
  - base.html：topbar 加 `#export-html` 按鈕，所有頁面共用
  - common.js `exportHtml()`：複製 `<main>` → ECharts 以 `getDataURL()` 轉 PNG 內嵌 → 表單凍結為目前值 → 移除 script → 內嵌 app.css → Blob 下載
  - 檔名：`<頁面 h1 標題>_YYYYMMDD_HHMMSS.html`；檔案內附輸出時間與來源網址，可離線開啟
- [ ] 手動驗證：各頁按「輸出 HTML」，下載檔可離線開啟且圖表、表格、篩選值正確

### 第三階段 實測結果（Test 期 2026-01~10，698 筆）
| 情境 | 分類最佳 | AUC | Accuracy | 迴歸最佳 | MAE | R² |
|---|---|---|---|---|---|---|
| 基準 | Dummy | 0.500 | 0.592 | Dummy | 0.786 | -0.01 |
| 發布前 | Logistic | 0.672 | 0.640 | Poisson | 0.696 | 0.10 |
| 發布後 | Random Forest | 0.801 | 0.749 | Random Forest | 0.526 | 0.44 |
