
import time
from main import workflow
from langchain_core.messages import HumanMessage

# Define Test Cases
test_cases = [
    {
        "name": "Simple Hello World",
        "prompt": "Write a C program that prints 'Hello Benchmark' to the console.",
        "expected_status": "success",
        "complexity": "Low"
    },
    {
        "name": "Factorial Recursion",
        "prompt": "Write a C program to calculate the factorial of a number using recursion. The user should input the number.",
        "expected_status": "success",
        "complexity": "Medium"
    },
    {
        "name": "Missing Semicolon (Simulated)",
        "prompt": "Write a C program that adds two numbers, but intentionally forget the semicolon after the printf statement.",
        "expected_status": "success", # Expect fixer to fix it
        "complexity": "Low"
    },
    {
         "name": "Math Library Usage",
         "prompt": "Write a C program that uses the pow() function from math.h to calculate 2 raised to the power of 3.",
         "expected_status": "success",
         "complexity": "Medium"
    }
]

def run_benchmark():
    results = []
    print("--- 🚀 STARTING BENCHMARK RUN ---")
    
    start_time_total = time.time()
    
    for i, test in enumerate(test_cases):
        print(f"\nExample {i+1}: {test['name']}")
        print(f"Prompt: {test['prompt']}")
        
        start_time = time.time()
        try:
            # invoke the workflow
            final_state = workflow.invoke({"topic": test['prompt'], "retry_count": 0, "compiler_error": ""})
            
            end_time = time.time()
            duration = end_time - start_time
            
            # Extract metrics from final state
            # Note: The state structure might not have 'compiler_error' cleared depending on how logic flows, 
            # but 'status' from tester_node is a good indicator if it reached there.
            # If it failed at compiler loop limit, it might not have 'status'.
            
            status = final_state.get("status", "failed_compilation") 
            retries = final_state.get("retry_count", 0)
            
            result = {
                "name": test['name'],
                "status": status,
                "retries": retries,
                "duration": round(duration, 2),
                "complexity": test['complexity']
            }
            results.append(result)
            print(f"Result: {status.upper()} | Retries: {retries} | Time: {result['duration']}s")
            
        except Exception as e:
            print(f"Test Failed with Exception: {e}")
            results.append({
                "name": test['name'],
                "status": "exception",
                "retries": -1,
                "duration": 0,
                "error": str(e)
            })

    end_time_total = time.time()
    total_duration = end_time_total - start_time_total
    
    # --- REPORT GENERATION ---
    report_lines = []
    report_lines.append("\n\n===========================================")
    report_lines.append("       BENCHMARK REPORT ")
    report_lines.append("===========================================")
    
    total_tests = len(results)
    successful_runs = sum(1 for r in results if r['status'] == 'success')
    failed_runs = total_tests - successful_runs
    total_retries = sum(r['retries'] for r in results if r['status'] != 'exception')
    
    report_lines.append(f"Total Tests: {total_tests}")
    report_lines.append(f"Success Rate: {(successful_runs/total_tests)*100:.1f}%")
    report_lines.append(f"Total Retries Used: {total_retries}")
    report_lines.append(f"Avg Retries per Test: {total_retries/total_tests:.1f}")
    report_lines.append(f"Total Duration: {total_duration:.2f}s")
    
    report_lines.append("\n--- DETAILED BREAKDOWN ---")
    report_lines.append(f"{'TEST NAME':<25} | {'STATUS':<10} | {'RETRIES':<8} | {'TIME':<6}")
    report_lines.append("-" * 60)
    for r in results:
        status_icon = "" if r['status'] == 'success' else "❌"
        report_lines.append(f"{r['name']:<25} | {status_icon} {r['status']:<7} | {r['retries']:<8} | {r['duration']}s")
        if r['status'] == 'exception':
             report_lines.append(f"   Error: {r.get('error', 'Unknown error')}")

    report_content = "\n".join(report_lines)
    print(report_content)
    
    with open("benchmark_results.txt", "w") as f:
        f.write(report_content)
    print("\n\n📄 Report saved to benchmark_results.txt")
    
if __name__ == "__main__":
    run_benchmark()
