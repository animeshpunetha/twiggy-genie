"""Places and cancels a small test order through a real MCP client.

Run from the backend folder:
    python scripts/check_mcp.py https://twiggy-genie-mf1d.onrender.com
"""

import asyncio
import sys

import httpx2
from mcp.client.client import Client
from mcp.client.streamable_http import streamable_http_client

PROFILE = {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}


async def check(base_url: str) -> None:
    async with httpx2.AsyncClient(timeout=90) as http:  # a sleeping free server wakes slowly
        response = await http.post(f"{base_url}/api/eval/token", json=PROFILE)
        response.raise_for_status()
        http.headers["Authorization"] = f"Bearer {response.json()['token']}"

        async with Client(streamable_http_client(f"{base_url}/mcp", http_client=http)) as client:
            tools = (await client.list_tools()).tools
            print("Tools:", ", ".join(tool.name for tool in tools))

            async def call(tool: str, **arguments) -> dict:
                result = await client.call_tool(tool, arguments)
                if result.is_error:
                    raise RuntimeError(result.content[0].text)
                return result.structured_content

            found = await call("search_restaurants", max_price=300, max_eta_minutes=30, min_spice=4)
            dish = found["restaurants"][0]["top_dishes"][0]
            print(f"Found: {dish['name']}, ₹{dish['price']}, {dish['eta_minutes']} min")

            await call("add_to_cart", dish_id=dish["id"])
            preview = await call("preview_order", max_total=300)
            print("Preview total:", preview["cart"]["total"])

            fake = await client.call_tool("place_order", {"confirmation_id": "fake"})
            if not fake.is_error:
                raise RuntimeError("A made-up confirmation id was accepted!")
            print("Made-up confirmation id: refused")

            placed = await call("place_order", confirmation_id=preview["confirmation_id"])
            print("Order:", placed["result"])
            cancelled = await call("cancel_order", order_id=placed["order"]["id"])
            print("Cleaned up:", cancelled["status"])


if __name__ == "__main__":
    asyncio.run(check(sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8000"))
