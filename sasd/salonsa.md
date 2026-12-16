last update: 261114 14:51
參考文件: salon_social_conversion_synthetic_2400.xlsx
目的:
方法論（Methodology）：證明你的模型是怎麼建立的、為什麼可信、能解決什麼商業問題。
互動式決策介面（Interactive Decision Dashboard）：讓客戶不只看到分析結果，還能調整預算、選擇客群、模擬行銷策略，了解不同決策可能帶來的結果。
需要各模型預測正確率報表及圖形

架構: 
django
echart
所需模組:requirements.txt
static flies: 
statics




產生: 
系統設計檔:salonsd.md
建議做法:
分三階段:
第一階段 建議方式
第二階段 系統設計
第三階段 產生程式及測試
列出所需程序, templates
checklist
使用說明

修改:
1.把「詢問、預約」改成旁支，主線改成「預約點擊 → 到店」

---
處理狀態（261114）:
| 項目 | 狀態 | 產出 |
|---|---|---|
| 系統設計檔（三階段、程序、templates、checklist） | 完成 | salonsd.md |
| 第三階段 程式及測試 | 完成，測試 42 passed | analytics/、salonproj/、statics/ |
| 使用說明 | 完成 | salon_usage.md |
| 修改 1：漏斗主線改為「預約點擊 → 到店」，詢問/預約改為旁支 | 完成 | aggregates.py、dashboard.js、dashboard.html；說明見 漏斗修改.md |
| 修改 2：右上方「輸出 HTML」按鈕，輸出目前畫面，檔名 = 畫面主題_日期時間.html | 完成，測試 42 passed（瀏覽器實際下載待驗證） | base.html、common.js、app.css |
| 修改 3：啟動程式 startup.sh（啟動前先執行 kill.sh）、結束程式 kill.sh | 完成。本機無 bash，另做 Windows 版 startup.ps1 / kill.ps1（含 .bat），已實測啟動、重啟、結束；.sh 版未實測 | startup.sh、kill.sh、startup.ps1、kill.ps1、startup.bat、kill.bat；說明見 salon_usage.md 第 2 節 |
| 補充：模型搭配與可解釋性 | 完成 | salon_model_explain.md |
| 補充：問題回答 | 問題1完成；問題2尚未提供題目 | salon_question.md |

2.新增html輸出按鈕
- 於主頁右上方
- 輸出目前下方畫面所有內容如網頁畫面
- 輸出檔案名稱下面畫面主題加上日期時間.html
3.新增啟動及結束程式
- 啟動程式:startup.sh
- 結束程式:kill.sh 
- 啟動前先執行kill.sh





