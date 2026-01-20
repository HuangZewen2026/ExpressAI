# 快递100 MCP 服务使用文档

本 MCP 服务集成了快递100的物流查询与估算能力，为 AI Agent 提供实时的快递追踪、时效预估及运费查询功能。

## 🔧 配置要求

在使用本服务前，需要在环境变量或请求头中配置 API Key：
*   **变量名**: `KUAIDI100_API_KEY`
*   **获取方式**: 请前往 [快递100企业管理后台](https://poll.kuaidi100.com/manager/page/myinfo/enterprise) 申请。

## 🛠️ 可用工具 (Tools)

### 1. 查询物流轨迹 (`query_trace`)
根据快递单号查询包裹的实时运输状态。

*   **参数**:
    *   `kuaidi_num` (String, 必填): 快递单号。
    *   `phone` (String, 选填): 收/寄件人手机号。**注意**：顺丰(速运/快运)、中通快递必须填写此字段，否则无法查询。
*   **示例 Prompt**: "帮我查一下单号 SF123456789 的物流，我手机号是 13800138000"

### 2. 识别快递公司 (`auto_number`)
不知道单号属于哪家快递？用此工具进行智能识别。

*   **参数**:
    *   `kuaidi_num` (String, 必填): 快递单号。
*   **示例 Prompt**: "这个单号 773123456789 是哪家快递公司的？"

### 3. 运费预估 (`estimate_price`)
寄件前估算运费价格。

*   **参数**:
    *   `kuaidi_com` (String, 必填): 快递公司编码 (如 `shundfeng`, `yuantong`, `jd` 等)。
    *   `send_addr` (String, 必填): 寄件地址 (如 "北京市海淀区")。
    *   `rec_addr` (String, 必填): 收件地址 (如 "广东省深圳市南山区")。
    *   `weight` (String, 选填): 重量，默认单位 kg (如 "1.5")，默认为 1kg。
*   **示例 Prompt**: "用顺丰从北京海淀寄2公斤东西到深圳南山大概多少钱？"

### 4. 寄件前时效预估 (`estimate_time`)
在尚未发货前，查询大概需要几天能送达，支持查看不同业务类型（如标准快递、特快）的时效。

*   **参数**:
    *   `kuaidi_com` (String, 必填): 快递公司编码。
    *   `from_loc` (String, 必填): 出发地。
    *   `to_loc` (String, 必填): 目的地。
    *   `exp_type` (String, 选填): 业务类型 (如 "标准快递")。
    *   `order_time` (String, 选填): 预计下单时间 (格式: `yyyy-MM-dd HH:mm:ss`)。
*   **示例 Prompt**: "如果明早8点用圆通从上海寄到杭州，大概什么时候能到？"

### 5. 在途时效预估 (`estimate_time_with_logistic`)
针对已经在运输途中的包裹，根据已有的物流轨迹，更精准地预测剩余送达时间。

*   **参数**:
    *   包含 `estimate_time` 的所有参数。
    *   `logistic` (String, 必填): 历史物流轨迹的 JSON 数组字符串。通常通过先调用 `query_trace` 获取轨迹后传入此工具。
*   **用途**: 高级预测，通常由 AI 在获取轨迹后自动调用。

## 📋 快递公司编码参考 (部分)
| 编码 | 快递公司 |
| :--- | :--- |
| `shunfeng` | 顺丰速运 |
| `jd` | 京东物流 |
| `yuantong` | 圆通速递 |
| `zhongtong` | 中通快递 |
| `shentong` | 申通快递 |
| `yunda` | 韵达快递 |
| `ems` | EMS |
| `jtexpress` | 极兔速递 |
