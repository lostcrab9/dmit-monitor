# DMIT 放货与最新消息 iPhone Bark 监控（GitHub Actions 免费云端版）

专注监控 **`LAX.AS3.Pro.TINY`** 实时补货，以及 `@vps_soso`（原 `@vpsing_de`）和 `@DMIT_INC_CN` 的最新动态，第一时间通过 **iPhone Bark** 推送到手机。

## 监控内容与通知体验

1. **实时库存状态**（`https://vpsoso.com/vps/dmit`）：
   - 重点盯防 **`LAX.AS3.Pro.TINY`**（$11.9/月，1C/2G/20G，CN2 GIA）。
   - 从缺货变为有货时触发 **iOS 时效性通知 + 持续响铃**，**点击通知直接跳到 DMIT 加购页**（`https://www.dmit.io/cart.php?a=add&pid=253`）。
2. **补货情报频道**（`https://t.me/s/vps_soso`）：有新消息（补货预告、回正、售罄提醒等）立即推送。
3. **DMIT 官方中文公告**（`https://t.me/s/DMIT_INC_CN`）：有新公告立即推送。

## 配置步骤

1. App Store 安装免费开源的 **Bark**，打开复制推送链接（形如 `https://api.day.app/你的Key/`）。
2. 在 GitHub 仓库 **Settings → Secrets and variables → Actions** 中添加 Secret：`BARK_URL`。
3. 进入 **Actions → DMIT Stock & News Monitor → Run workflow** 手动触发一次测试推送确认手机收到提醒。
