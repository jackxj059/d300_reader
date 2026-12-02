import { useEffect, useState } from "react";

import { featureApi } from "../api";


export default function FeatureHomePage() {
  const [status, setStatus] = useState("loading");

  useEffect(() => {
    let active = true;
    featureApi("status/")
      .then(() => {
        if (active) setStatus("ready");
      })
      .catch(() => {
        if (active) setStatus("error");
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <section>
      <h1>d300 讀取</h1>
      {status === "loading" && <p>正在確認 Feature 狀態…</p>}
      {status === "ready" && <p>Feature 已啟動，可以開始開發。</p>}
      {status === "error" && <p>Feature backend 無法連線，請檢查啟動紀錄。</p>}
    </section>
  );
}
