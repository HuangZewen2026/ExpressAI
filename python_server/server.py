
import asyncio
import hashlib
import time
import json
import os
import uvicorn
import httpx
from contextlib import asynccontextmanager
from typing import Any, Optional, Type

from fastapi import FastAPI, Request
from fastapi.responses import Response
from mcp.server import Server, NotificationOptions
from mcp.server.models import InitializationOptions
from mcp.server.sse import SseServerTransport
import mcp.types as types

# Import models
from models import QueryTraceVO, EstimateTimeVO, EstimatePriceVO, AutoNumberVO, ResultVO, OrderResultVO

# Initialize FastAPI
app = FastAPI()

# Initialize MCP Server
mcp_server = Server("kuaidi100-mcp-server")
sse = SseServerTransport("/messages")
kuaidi100_api_url = "https://api.kuaidi100.com/stdio/"
kuaidi100_order_api_url = "https://api.kuaidi100.com/apiMock/border"

# --- Helper Functions ---

def get_api_key() -> str:
    """
    Get API Key from environment variable.
    """
    kuaidi100_api_key = os.getenv("KUAIDI100_API_KEY", "QeCZUySU6263") # Default for demo
    if not kuaidi100_api_key:
        raise Exception('error: KUAIDI100_API_KEY not set')
    return kuaidi100_api_key

def get_api_secret() -> str:
    """
    Get API Secret from environment variable.
    """
    kuaidi100_api_secret = os.getenv("KUAIDI100_API_SECRET", "f80a2964f8a14eafa8b5af1755e35f58") # Default for demo
    if not kuaidi100_api_secret:
        raise Exception('error: KUAIDI100_API_SECRET not set')
    return kuaidi100_api_secret

def get_response_format() -> str:
    # Defaulting to markdown as extracting headers is complex
    return 'markdown'

async def http_get(url: str, params: dict) -> str:
    async with httpx.AsyncClient() as client:
        response = await client.get(url, params=params)
        response.raise_for_status()
        return response.text

def handle_json_response(
        response: str,
        response_format: str,
        model_class: Type[Any]) -> list[types.TextContent]:
    
    if response_format == "json":
        json_response = json.loads(response)
        try:
            vo_instance = model_class(**json_response)
        except Exception:
            vo_instance = ResultVO(**json_response)
        
        markdown_text = vo_instance.markdown()
        # Note: Low-level server ToolTextContent doesn't support 'structuredContent' field directly in types.TextContent?
        # mcp.types.TextContent has 'type' and 'text'. 
        # If we need structured data, we might need to send it differently, but for now let's stick to text.
        return [types.TextContent(type="text", text=markdown_text)]
    else:
        # Default handling (usually markdown from API if we asked for it, but API returns JSON usually?)
        # Wait, auto_number etc return JSON. api_mcp logic handles 'json' or 'markdown'.
        # If we pass responseFormat=markdown to API, it returns markdown string?
        # The api_mcp.py logic says: if response_format == "json": parse and model.markdown(). else: return response.
        # We default response_format to 'markdown' effectively unless we can read headers.
        # But wait, api_mcp.py sends `responseFormat` param to API. 
        # If we send 'markdown', API returns markdown?
        # Let's assume yes.
        return [types.TextContent(type="text", text=response)]


# --- Register Tools ---

@mcp_server.list_tools()
async def handle_list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="query_trace",
            description="根据快递单号，返回对应的实时物流轨迹信息",
            inputSchema={
                "type": "object",
                "properties": {
                    "kuaidi_num": {"type": "string", "description": "快递单号"},
                    "phone": {"type": "string", "description": "手机号，仅顺丰速运、顺丰快运、中通快递必填", "default": ""},
                },
                "required": ["kuaidi_num"],
            },
        ),
        types.Tool(
            name="auto_number",
            description="根据快递单号，返回可能的快递公司列表",
            inputSchema={
                "type": "object",
                "properties": {
                    "kuaidi_num": {"type": "string", "description": "快递单号"},
                },
                "required": ["kuaidi_num"],
            },
        ),
        types.Tool(
            name="estimate_time",
            description="通过快递公司编码、收寄件地址、下单时间、业务/产品类型来预估快递可送达的时间...",
            inputSchema={
                "type": "object",
                "properties": {
                    "kuaidi_com": {"type": "string", "description": "快递公司编码"},
                    "from_loc": {"type": "string", "description": "出发地"},
                    "to_loc": {"type": "string", "description": "目的地"},
                    "order_time": {"type": "string", "description": "下单时间", "default": ""},
                    "exp_type": {"type": "string", "description": "业务/产品类型"},
                },
                "required": ["kuaidi_com", "from_loc", "to_loc", "exp_type"],
            },
        ),
        types.Tool(
            name="estimate_time_with_logistic",
            description="通过历史物流轨迹信息来预估快递送达的时间",
            inputSchema={
                "type": "object",
                "properties": {
                    "kuaidi_com": {"type": "string", "description": "快递公司编码"},
                    "from_loc": {"type": "string", "description": "出发地"},
                    "to_loc": {"type": "string", "description": "目的地"},
                    "order_time": {"type": "string", "description": "下单时间", "default": ""},
                    "exp_type": {"type": "string", "description": "业务/产品类型"},
                    "logistic": {"type": "string", "description": "历史物流轨迹信息(JSON数组)"},
                },
                "required": ["kuaidi_com", "from_loc", "to_loc", "exp_type", "logistic"],
            },
        ),
        types.Tool(
            name="estimate_price",
            description="通过快递公司、收寄件地址和重量，预估快递公司运费",
            inputSchema={
                "type": "object",
                "properties": {
                    "kuaidi_com": {"type": "string", "description": "快递公司编码"},
                    "rec_addr": {"type": "string", "description": "收件地址"},
                    "send_addr": {"type": "string", "description": "寄件地址"},
                    "weight": {"type": "string", "description": "重量", "default": "1.0"},
                },
                "required": ["kuaidi_com", "rec_addr", "send_addr"],
            },
        ),
        types.Tool(
            name="send_express_order",
            description="寄件下单接口，通过API向快递公司下单",
            inputSchema={
                "type": "object",
                "properties": {
                    "kuaidicom": {"type": "string", "description": "快递公司编码，如yuantong"},
                    "recManName": {"type": "string", "description": "收件人姓名"},
                    "recManMobile": {"type": "string", "description": "收件人手机号"},
                    "recManPrintAddr": {"type": "string", "description": "收件人地址"},
                    "sendManName": {"type": "string", "description": "寄件人姓名"},
                    "sendManMobile": {"type": "string", "description": "寄件人手机号"},
                    "sendManPrintAddr": {"type": "string", "description": "寄件人地址"},
                    "cargo": {"type": "string", "description": "物品名称"},
                    "weight": {"type": "string", "description": "重量", "default": "1"},
                },
                "required": ["kuaidicom", "recManName", "recManMobile", "recManPrintAddr", "sendManName", "sendManMobile", "sendManPrintAddr", "cargo"],
            },
        ),
    ]

@mcp_server.call_tool()
async def handle_call_tool(
    name: str, arguments: dict | None
) -> list[types.TextContent | types.ImageContent | types.EmbeddedResource]:
    if not arguments:
        arguments = {}
    
    # Common params preparation
    key = get_api_key()
    response_format = "json"  # We force JSON from API so we can use our Models to format it
    
    try:
        if name == "query_trace":
            params = {
                "key": key,
                "responseFormat": response_format,
                "kuaidiNum": arguments.get("kuaidi_num"),
                "phone": arguments.get("phone", ""),
            }
            res = await http_get(kuaidi100_api_url + "queryTrace", params)
            return handle_json_response(res, response_format, QueryTraceVO)

        elif name == "auto_number":
            params = {
                "key": key,
                "responseFormat": response_format,
                "kuaidiNum": arguments.get("kuaidi_num"),
            }
            res = await http_get(kuaidi100_api_url + "autoNumber", params)
            return handle_json_response(res, response_format, AutoNumberVO)

        elif name == "estimate_time":
            params = {
                "key": key,
                "responseFormat": response_format,
                "kuaidicom": arguments.get("kuaidi_com"),
                "from": arguments.get("from_loc"),
                "to": arguments.get("to_loc"),
                "orderTime": arguments.get("order_time", ""),
                "expType": arguments.get("exp_type"),
            }
            res = await http_get(kuaidi100_api_url + "estimateTime", params)
            return handle_json_response(res, response_format, EstimateTimeVO)

        elif name == "estimate_time_with_logistic":
            params = {
                "key": key,
                "responseFormat": response_format,
                "kuaidicom": arguments.get("kuaidi_com"),
                "from": arguments.get("from_loc"),
                "to": arguments.get("to_loc"),
                "orderTime": arguments.get("order_time", ""),
                "expType": arguments.get("exp_type"),
                "logistic": arguments.get("logistic"),
            }
            res = await http_get(kuaidi100_api_url + "estimateTimeWithLogistic", params)
            return handle_json_response(res, response_format, EstimateTimeVO)

        elif name == "estimate_price":
            params = {
                "key": key,
                "responseFormat": response_format,
                "kuaidicom": arguments.get("kuaidi_com"),
                "recAddr": arguments.get("rec_addr"),
                "sendAddr": arguments.get("send_addr"),
                "weight": arguments.get("weight", "1.0"),
            }
            res = await http_get(kuaidi100_api_url + "estimatePrice", params)
            return handle_json_response(res, response_format, EstimatePriceVO)

        elif name == "send_express_order":
            secret = get_api_secret()
            
            param_dict = {
                "kuaidicom": arguments.get("kuaidicom"),
                "recManName": arguments.get("recManName"),
                "recManMobile": arguments.get("recManMobile"),
                "recManPrintAddr": arguments.get("recManPrintAddr"),
                "sendManName": arguments.get("sendManName"),
                "sendManMobile": arguments.get("sendManMobile"),
                "sendManPrintAddr": arguments.get("sendManPrintAddr"),
                "cargo": arguments.get("cargo"),
                "weight": arguments.get("weight", "1"),
                "callBackUrl": "",
                "salt": "",
                "serviceType": "标准快递",
                "payment": "SHIPPER",
                "remark": "",
                "dayType": "",
                "pickupStartTime": "",
                "pickupEndTime": "",
                "passwordSigning": "Y",
                "valinsPay": "",
                "op": "0",
                "pollCallBackUrl": "",
                "resultv2": "0"
            }
            
            t = str(int(round(time.time() * 1000)))
            param_str = json.dumps(param_dict)
            
            # Sign
            md = hashlib.md5()
            md.update((param_str + t + key + secret).encode())
            sign = md.hexdigest().upper()
            
            payload = {
                'key': key,
                'method': 'bOrder',
                't': t,
                'param': param_str,
                'sign': sign
            }
            
            # Note: The order API uses POST and expects form-data / urlencoded, NOT json body.
            # Using httpx.post(data=payload) automatically sends application/x-www-form-urlencoded
            async with httpx.AsyncClient() as client:
                res = await client.post(kuaidi100_order_api_url, data=payload)
                # The response is typically JSON
                return handle_json_response(res.text, "json", OrderResultVO)

    except Exception as e:
        return [types.TextContent(type="text", text=f"Error executing tool {name}: {str(e)}")]

    raise ValueError(f"Unknown tool: {name}")

# --- SSE Transport Implementation ---

@app.get("/sse")
async def handle_sse(request: Request):
    async with sse.connect_sse(request.scope, request.receive, request._send) as streams:
        await mcp_server.run(
            streams[0],
            streams[1],
            InitializationOptions(
                server_name="kuaidi100-mcp-server",
                server_version="1.0.0",
                capabilities=mcp_server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            ),
        )

app.mount("/messages", sse.handle_post_message)

def main():
    # Run the server
    uvicorn.run(app, host="0.0.0.0", port=8000)


if __name__ == "__main__":
    main()
