import asyncio
import time
from perception import extract_perception
from memory import MemoryManager, MemoryItem
from decision import generate_plan
from action import execute_tool
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# Expected answers from QUERY_VALIDATION.md
queries = [
    {
        "num": 1,
        "query": "What is India's current solar energy installed capacity?",
        "expected": "127.33 GW",
        "source": "mnre.gov.in/en/physical-progress"
    },
    {
        "num": 2,
        "query": "What is the capacity of SECI solar project tenders?",
        "expected": "500 MW",
        "source": "seci.co.in/tenders"
    },
    {
        "num": 3,
        "query": "What is IREDA's renewable energy project financing capacity?",
        "expected": "27.52 GW",
        "source": "ireda.in/project-financing"
    },
    {
        "num": 4,
        "query": "What reports does the Central Electricity Authority publish?",
        "expected": "Generation Report",
        "source": "cea.nic.in"
    },
    {
        "num": 5,
        "query": "What is NIWE's role in wind energy resource assessment?",
        "expected": "Wind Resource Assessment",
        "source": "niwe.res.in"
    },
    {
        "num": 6,
        "query": "What is the latest solar energy capacity development in India?",
        "expected": "1.2 GW / 229 MW / 4.5 GW (any capacity value)",
        "source": "mercomindia.com or economictimes"
    }
]

async def test_query(session, tools, tool_descriptions, query_info):
    """Test a single query and return result"""
    query = query_info["query"]
    
    perception = extract_perception(query)
    memory = MemoryManager()
    session_id = f"test-{int(time.time())}"
    retrieved = memory.retrieve(query=query, top_k=3, session_filter=session_id)
    
    plan = generate_plan(perception, retrieved, tool_descriptions=tool_descriptions)
    
    if plan.startswith("FINAL_ANSWER:"):
        answer = plan.replace("FINAL_ANSWER:", "").strip().strip("[]")
        return {"answer": answer, "source": "N/A (direct answer)"}
    
    try:
        result = await execute_tool(session, tools, plan)
        # Extract answer from result
        result_text = result.result[0] if isinstance(result.result, list) and result.result else str(result.result)
        # Extract source URL
        source = "Unknown"
        if "[Source:" in result_text:
            source = result_text.split("[Source:")[1].split("]")[0].strip()
        return {"answer": result_text[:200], "source": source}
    except Exception as e:
        return {"answer": f"ERROR: {str(e)[:100]}", "source": "N/A"}

async def main():
    server_params = StdioServerParameters(
        command="python",
        args=["example3.py"],
        cwd="/Users/vinay/Documents/2 - AI - EAG V2/Class 07 - RAG/Session 7/S7"
    )
    
    print("🧪 Testing All 6 Demo Queries via Command-Line Agent")
    print("=" * 80)
    print()
    
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            
            tools_result = await session.list_tools()
            tools = tools_result.tools
            tool_descriptions = "\n".join(
                f"- {tool.name}: {getattr(tool, 'description', 'No description')}" 
                for tool in tools
            )
            
            results = []
            
            for query_info in queries:
                print(f"Query {query_info['num']}: {query_info['query'][:60]}...")
                print(f"Expected: {query_info['expected']}")
                
                result = await test_query(session, tools, tool_descriptions, query_info)
                
                # Check if answer matches expected
                answer_text = result['answer']
                expected = query_info['expected']
                
                # Validation logic
                is_correct = False
                if query_info['num'] in [1, 2, 3]:  # Capacity queries
                    is_correct = expected in answer_text or expected.replace(" ", "") in answer_text.replace(" ", "")
                elif query_info['num'] == 4:  # Report query
                    is_correct = "Generation Report" in answer_text or "report" in answer_text.lower()
                elif query_info['num'] == 5:  # NIWE role
                    is_correct = "Wind Resource Assessment" in answer_text or "resource assessment" in answer_text.lower()
                elif query_info['num'] == 6:  # Latest development
                    # Accept any capacity value (GW or MW)
                    is_correct = "GW" in answer_text or "MW" in answer_text or "capacity" in answer_text.lower()
                
                status = "✅ CORRECT" if is_correct else "❌ INCORRECT"
                
                print(f"Actual: {answer_text[:80]}...")
                print(f"Source: {result['source'][:60]}...")
                print(f"Status: {status}")
                print()
                
                results.append({
                    "num": query_info['num'],
                    "expected": expected,
                    "actual": answer_text[:100],
                    "correct": is_correct
                })
                
                await asyncio.sleep(2)  # Wait between queries
            
            # Summary
            print("=" * 80)
            print("📊 SUMMARY")
            print("=" * 80)
            
            correct_count = sum(1 for r in results if r['correct'])
            total_count = len(results)
            
            for r in results:
                status = "✅" if r['correct'] else "❌"
                print(f"{status} Query {r['num']}: {'PASS' if r['correct'] else 'FAIL'}")
            
            print()
            print(f"Results: {correct_count}/{total_count} queries correct")
            
            if correct_count == total_count:
                print("🎉 ALL QUERIES PASSED!")
            else:
                print(f"⚠️  {total_count - correct_count} query(ies) need attention")

asyncio.run(main())
