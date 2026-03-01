from langchain_groq import ChatGroq
from dotenv import load_dotenv
from typing import TypedDict, Annotated
import os
import re
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, START, END
import subprocess
from langchain_core.tools import tool
from custom_tool import get_stack_overflow_fix

@tool
def search_stackoverflow_tool(error_message: str):
    """
    Use this tool to search StackOverflow for C compiler errors.
    Input should be the specific error message (e.g., "undefined reference to pow").
    """
    # 1. Inject Key from Environment
    api_key = os.getenv("STACKOVERFLOW_API_KEY")

    print(f"\nTOOL TRIGGERED: 'search_stackoverflow_tool' | Query: {error_message}\n")
    
    # 2. Call your logic (Hardcoding 'c' tag to ensure relevant results)
    return get_stack_overflow_fix(error_message, api_key, tags="c")

load_dotenv()

class AgentState(TypedDict):
    topic:str
    c_code:str
    compiler_error:str
    retry_count:int
    # binary_path:str
    status:str


llm = ChatGroq(
    model="llama-3.3-70b-versatile",
    temperature=0, 
    api_key=os.getenv("GROQ_API_KEY")
)    

tools = [get_stack_overflow_fix]

fixer_llm = llm.bind_tools(tools)


# Utility functions

def clean_code_output(raw_content:str) -> str:
    pattern = r"```c?(.*?)```"
    match = re.search(pattern, raw_content, re.DOTALL)
    
    if match:
        return match.group(1).strip()
    else:
        return raw_content.strip()




def coder_node(state: AgentState):
    topic = state['topic']
    print(f"Writing the code as per your request- {topic}")

    messages = [
        SystemMessage(content="""You are an expert C programmer. 
        Your task is to write a COMPLETE, working C program for the user's request.
        
        CRITICAL RULES:
        1. Output ONLY the code. 
        2.**Do not include markdown backticks (```c) or explanations**.
        3. Include all necessary headers (like <stdio.h>).
        4. The code must be ready to compile immediately.
        5. Do not explain the code that you have written."""),
        
        HumanMessage(content=f"Write a C program that does this: {topic}")
    ]
    response = llm.invoke(messages)
    clean_code = clean_code_output(response.content)
    return {"c_code": clean_code, "retry_count": 0, "compiler_error": ""}

def complier_node(state:AgentState):
    code = state["c_code"]
    print("\n---  COMPILER: saving to temp.c and running gcc ---")

    with open("temp.c", "w") as f:
        f.write(code)

    try:
        process = subprocess.run(
            ["gcc", "temp.c", "-o", "a.out"], 
            capture_output=True, 
            text=True, 
            check=False
        )
        if process.returncode == 0:
            print("---  SUCCESS: Compilation passed! ---")
            # If successful, we clear any previous errors
            return {"compiler_error": ""}
        else:
            print("--- FAIL: Compilation errors found ---")
            error_msg = process.stderr
            print(f"Error details: {error_msg}")
            return {"compiler_error": error_msg}
            
    except Exception as e:
        return {"compiler_error": f"System error: {str(e)}"}    
    
# def fixer_node(state: AgentState):
    
    
#     print(f"--- FIXER: Attempting fix #{state['retry_count'] + 1} ---")
    
#     bad_code = state["c_code"]
#     error_msg = state["compiler_error"]
    
#     messages = [
#         SystemMessage(content="""You are an expert C debugger.
#         You will be given C code and a compiler error message.
#         Your task is to FIX the code so it compiles successfully.
        
#         CRITICAL RULES:
#         1. Output ONLY the fixed code. No markdown or explanations.
#         2. Fix the specific error reported.
#         3. Keep the original logic (including user input/scanf) intact."""),
        
#         HumanMessage(content=f"""
#         Here is the broken code:
#         \n{bad_code}\n
        
#         Here is the compiler error:
#         \n{error_msg}\n
        
#         Please provide the fixed code.
#         """)
#     ]
    
#     response = fixer_llm.invoke(messages)
#     clean_code = clean_code_output(response.content)
    
#     return {
#         "c_code": clean_code, 
#         "retry_count": state["retry_count"] + 1,
#         "compiler_error": ""
#     }  

def fixer_node(state: AgentState):
    print(f"--- FIXER: Attempting fix #{state['retry_count'] + 1} ---")
    
    bad_code = state["c_code"]
    error_msg = state["compiler_error"]
    
    messages = [
        SystemMessage(content="""You are an expert C debugger with access to StackOverflow.
        
        DECISION PROCESS:
        1. Analyze the GCC error message.
        2. If the error is simple (typo, missing semicolon), FIX IT directly.
        3. If the error is complex, USE the 'search_stackoverflow_tool'.
        4. Use the search results to rewrite the code.
        
        CRITICAL: Output ONLY the fixed C code in your final response.
        """),
        HumanMessage(content=f"""
        Broken Code:
        {bad_code}
        
        Error Message:
        {error_msg}
        """)
    ]
    
    # 1. First Call: LLM thinks about the problem
    ai_msg = fixer_llm.invoke(messages)
    
    # 2. Check if LLM decided to use the tool
    if ai_msg.tool_calls:
        
        print(f"--- LLM DECISION: Error is complex. Invoking Tool... ---")
        
        tool_call = ai_msg.tool_calls[0]
        search_query = tool_call["args"]["error_message"]
        
        # Execute the tool
        tool_output = search_stackoverflow_tool.invoke(search_query)
        
        print(f"--- TOOL RESULT RECEIVED: {len(tool_output)} chars ---")
        
        # Add history and result back to messages
        messages.append(ai_msg) 
        messages.append(SystemMessage(content=f"Search Results: {tool_output}"))
        
        # Final Call: LLM fixes code using the new info
        final_response = llm.invoke(messages)
        clean_code = clean_code_output(final_response.content)
        
    else:
        print("--- FIXER: Simple error. Fixing directly... ---")
        clean_code = clean_code_output(ai_msg.content)

    return {
        "c_code": clean_code, 
        "retry_count": state["retry_count"] + 1,
        "compiler_error": ""
    }

def tester_node(state:AgentState):
    print("-----Your C code is being tested.")
    code = state["c_code"]
    binary_path = "a.out"
    messages = [
        SystemMessage(content="""You are an expert Software Test Engineer. 
        Your task is to analyze C code and generate the PERFECT input data to test it.
        
        THINKING PROCESS:
        1. Scan the code for input functions like `scanf`, `fgets`, `getchar`, etc.
        2. Identify the Data Types required (int, float, string, char).
        3. Identify the Quantity (e.g., if it's an array of size 5, generate 5 numbers).
        4. Identify Logical Constraints (e.g., if `x > 0`, generate a positive number).
        
        OUTPUT RULES:
        1. Output ONLY the raw input values separated by newlines or spaces.
        2. Do NOT write comments or explanations.
        3. If the code requires an array `int arr[3]`, output: `10 20 30`
        4. If the code requires a string, output the raw string.
        """),
        HumanMessage(content=f"Analyze this C code and provide the inputs required to run it successfully:\n\n{code}")
    ]
    response = llm.invoke(messages)
    inputs = response.content.strip()

    print(f"Generated Inputs:\n{inputs}")
    print("-------------------")

    try:
        result = subprocess.run(
            [f"./{binary_path}"],
            input=inputs,
            capture_output=True,
            text=True,
            timeout=5 # Safety timeout
        )
        # print(f"📤 Program Output:\n{result.stdout}")

        if result.returncode != 0:
            print(f"--- RUNTIME ERROR: {result.stderr} ---")           
            return {"status": "fail", "compiler_error": f"Runtime Error: {result.stderr}"}
        
        print(f"--- TEST PASSED. Output: {result.stdout} ---")
        return {"status": "success", "compiler_error": ""}
        
    except subprocess.TimeoutExpired:
         return {"status": "fail", "compiler_error": "Runtime Error: Execution timed out (likely stuck waiting for input)."}
    except Exception as e:
        return {"status": "fail", "compiler_error": str(e)}



def should_continue(state: AgentState):
    error = state["compiler_error"]
    retries = state["retry_count"]
    
    
    if retries >= 3:
        print("--- GIVING UP: Too many retries ---")
        return "end"
        
    if error:
        return "fixer"
    
    return "tester"

def test_continue(state):
    if state["status"] == "fail":
        print(f"--- FAILURE: {state['compiler_error']} ---")
        return "fixer"
    return "end"


graph = StateGraph(AgentState)

graph.add_node("coder",coder_node)
graph.add_node("compiler",complier_node)
graph.add_node("fixer", fixer_node)
graph.add_node("tester",tester_node)

graph.add_edge(START, "coder")
graph.add_edge("coder", "compiler")
graph.add_conditional_edges(
    "compiler", 
    should_continue, 
    {
        "end": END,    
        "fixer": "fixer",
        "tester":"tester" 
    }
)
graph.add_edge("fixer","compiler")
graph.add_conditional_edges(
    "tester",
    test_continue,
    {
        "fixer": "fixer",
        "end": END
    }
)


workflow = graph.compile()
if __name__ == "__main__":


    print("--- STARTING TEST RUN ---")
    user_request = "Write a Hello World C program, but mistakenly include <studio.h> instead of <stdio.h>."
    
    result = workflow.invoke({"topic": user_request})
    
    print("\n--- GENERATED C CODE AND COMPILED ---")
    print("---------------------------")