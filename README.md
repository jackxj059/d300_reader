# d300 讀取

Core Platform Feature：`d300_reader`

開發環境啟動後，前端頁面位於 `/d300_reader`。頁面會呼叫
`GET /api/d300_reader/status/`，確認 Feature 的前後端皆已載入。

額外的 Python 套件加入 `backend/requirements.txt`；額外的前端套件加入
`frontend/package.json` 的 `dependencies`。Core 已提供的共用套件不需重複宣告。

Worker 會以常駐 while loop 逐欄讀取 D300 Modbus TCP，並將已讀取的欄位
送到 app_iot_module 的 device data receiver。讀取失敗時會暫停 120 秒，不會繼續
掃描其他欄位。

主要設定均使用環境變數：

- `D300_TCP_IP`：D300 IP，預設 `192.168.0.62`
- `D300_TCP_PORT`：Modbus TCP port，預設 `502`
- `D300_DEVICE_ID`：Core 的設備 ID，預設 `305`
- `D300_SERVER_URL`：device data receiver，預設 `http://127.0.0.1:8000`
- `D300_ERROR_BACKOFF`：失敗後暫停秒數，預設 `120`
- `D300_SCADA_HEARTBEAT_PATH`：SCADA heartbeat 檔案路徑

RS485 reader 以 Git submodule 放在
`backend/workers/utils/rs485_reader`，取得專案時需同步初始化：

```bash
git submodule update --init --recursive
```
