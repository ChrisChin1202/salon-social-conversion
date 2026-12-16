# 髮廊社群貼文到店轉換預測與決策系統

![tests](https://github.com/ChrisChin1202/salon-social-conversion/actions/workflows/tests.yml/badge.svg)

> Predicting which social posts on Instagram, Facebook, TikTok and Xiaohongshu bring customers into hair salons — with an interpretable model and a budget simulator.

髮廊在四個社群平台發文，按讚和觸及都看得到，但老闆真正在意的是**有沒有人因此到店**。這套系統用過去的貼文資料，在發文前預測哪些貼文最可能帶客人上門，在發文後提早判斷要不要加碼推廣，並模擬有限的推廣預算該怎麼分配。

> **資料說明**：本專案使用 2,400 筆**合成資料**驗證方法，結果不代表真實成效。所有髮廊名稱皆為虛構。

## 畫面

<!-- 把截圖放在 docs/screenshots/，檔名與下方一致即可顯示 -->
| 總覽儀表板 | 模型報表 | 決策模擬 |
|---|---|---|
| ![總覽](docs/screenshots/dashboard.png) | ![模型報表](docs/screenshots/models.png) | ![決策模擬](docs/screenshots/simulator.png) |

## 結果（2026 年測試集）

| 情境 | 會不會帶來到店（AUC，隨機猜為 0.50） | 帶來幾人（R²） | 選用模型 |
|---|---|---|---|
| 發布前（規劃階段） | 0.67 | 0.10 | 邏輯迴歸／Poisson 迴歸 |
| 發布後（有初期數據） | 0.80 | 0.44 | 隨機森林 |

- **發布前最關鍵的因素**：CTA 類型，其次是貼文主題和是否付費推廣。「叫客人做什麼」比「發在哪個平台」更重要。
- **發布後最關鍵的因素**：預約連結點擊數遠遠領先，觸及和按讚的預測力反而很低。
- **商業意義**：發文前能掌握的資訊有限，預測力中等；發文後頭幾小時的預約點擊是最好的訊號，可以用來決定要不要加碼。

## 方法

1. **防止資料洩漏**：欄位分成「發布前可知」「發布後才知道」「結果」三類，結果欄位一律不當特徵。
2. **時間切分**：2024–2025 年 1,702 筆訓練、2026 年 698 筆測試，訓練集內再做 5 折時間序列交叉驗證，模擬「用過去預測未來」。
3. **16 個模型比較**：2 種任務（會不會到店、到店幾人）× 2 種情境（發布前、發布後）× 4 種演算法（基準、邏輯／Poisson 迴歸、隨機森林、梯度提升）。每組都有「只猜平均」的基準模型對照。
4. **用交叉驗證選模**：最佳模型依交叉驗證分數決定，測試集只用來報告結果。
5. **可解釋性**：用 Permutation Importance 找出各因素的影響大小。
6. **修正高估**：從上萬種組合挑最佳者，會挑到模型最樂觀的預測。以訓練期 out-of-fold 預測擬合次方校準（校準後 = a × 原始預估^b），並以「訓練期預測最高 60 則貼文的實際平均」為單則上限。測試集上預測最高 10% 的貼文，預估從 2.17 降到 1.83（實際 1.64）。

## 功能

| 頁面 | 路徑 | 內容 |
|---|---|---|
| 總覽 | `/` | KPI、月趨勢、轉換漏斗、各維度到店、星期×時段熱力圖 |
| 方法論 | `/methodology/` | 商業問題、欄位分類、時間切分、模型、指標、限制 |
| 模型報表 | `/models/` | 16 個模型的交叉驗證與測試指標、ROC、混淆矩陣、校準、Lift、特徵重要度 |
| 決策模擬 | `/simulator/` | 調整預算、髮廊、平台與限制條件 → 推薦貼文組合與付費分配、ROI |
| 單筆預測 | `/predict/` | 一則貼文規劃的到店機率與預估人數 |

每個頁面都能用右上角按鈕匯出成 HTML 報告。

## 技術

Python · Django · scikit-learn · pandas · ECharts · pytest

## 安裝與執行

需要 Python 3.12 以上。

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
python manage.py migrate
python manage.py import_posts     # 讀取 salon_social_conversion_synthetic_2400.xlsx
python manage.py train_models     # 約 45 秒，產出 artifacts/
python manage.py runserver
```

開啟 http://127.0.0.1:8000/

也可以用一鍵腳本在背景啟動與結束（第一次會自動建立資料庫、匯入資料、訓練模型）：

- Windows：`.\startup.ps1`、`.\kill.ps1`（或點兩下 `.bat`；會優先使用專案內的 `.venv`）
- macOS／Linux：`./startup.sh`、`./kill.sh`

執行測試（57 項，會在暫存目錄重新訓練）：

```bash
pytest
```

選用：用 D-Tale 瀏覽原始資料 `pip install -r requirements-optional.txt` 後執行 `python run_dtale.py`。

正式部署時請設定環境變數 `DJANGO_SECRET_KEY`、`DJANGO_DEBUG=0`、`DJANGO_ALLOWED_HOSTS`。

## 專案結構

```
analytics/services/
  data_loader.py   讀檔、檢核、匯入
  features.py      欄位分類、前處理、時間切分
  training.py      訓練、時間序列交叉驗證、選模、次方校準
  metrics.py       指標與圖表資料
  explain.py       Permutation Importance
  aggregates.py    儀表板匯總
  simulator.py     情境模擬、預算分配、單筆預測、輸入檢核
analytics/api.py   JSON API
analytics/views.py 頁面
statics/js/        ECharts 前端
sasd/              需求、系統設計與使用說明文件
```

## 限制與下一步

- **合成資料**：結果用來驗證方法可行，下一步是導入真實資料重新訓練。
- **發布前預測力中等**（AUC 0.67）：下一步可用 AI 從圖片、影片和文案萃取內容特徵。
- **到店是歸因估計，不是因果效果**：要證明「改用某種 CTA 會多帶來幾位客人」，需要 A/B 測試。
- **沒有實際廣告花費**：推廣成本先設為參數（預設每則 NT$1,500）。
- **模擬器的 ROI** 目前是「總淨收益 ÷ 推廣花費」，會把不付費也會有的到店算進去；應改為只計算付費帶來的增量。
- **推薦組合仍可能略偏樂觀**：建議先小規模實測再擴大投放。

## 開發方式

先撰寫需求與系統設計文件（見 `sasd/`），再運用 AI 輔助產生程式與測試，最後逐項驗證並修正。問題定義、欄位分類、模型選擇、結果判讀與高估問題的修正由作者決定與確認。

## 授權

程式碼採用 [MIT 授權](LICENSE)。`statics/js/echarts.min.js` 為 [Apache ECharts](https://echarts.apache.org/)，採用 Apache License 2.0。
