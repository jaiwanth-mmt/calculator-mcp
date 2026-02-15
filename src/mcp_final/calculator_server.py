import os 
import json 
from datetime import datetime

from typing import Annotated
from pathlib import Path

from dns import message
from dotenv import load_dotenv
from pydantic import BaseModel , Field
from fastmcp import FastMCP , Context
from fastmcp.dependencies import CurrentContext , Depends
from fastmcp.exceptions import ToolError , ResourceError
from fastmcp.resources import ResourceResult, ResourceContent, TextResource
from fastmcp.prompts import Message , PromptResult
from fastmcp.tools.tool import ToolResult


load_dotenv()

mcp = FastMCP(
    name="Calculator Server",
    mask_error_details=False,
    on_duplicate_prompts="warn",
    on_duplicate_tools="warn",
    on_duplicate_resources="warn",
    strict_input_validation=False,
)

class CalculationResult(BaseModel):
    operation: str = Field(description="The operation performed")
    operand1: float = Field(description="first operand")
    operand2: float = Field(description="second operand")
    result: float = Field(description="calculation result")
    timestamp: str = Field(description="When the calculation was performed")

class CalculationHistory(BaseModel):
    total_calculation: int = Field(description="Total no of caluclations")
    operations: list[str] = Field(description="List of operations performed")
    last_result: float | None = Field(description="Most Recent calculation result")

class MathConstants(BaseModel):
    pi: float = Field(description="Pi constant")
    e: float = Field(description="eulers number")
    phi: float = Field(description="Golden ratio")

def get_calculation_precision()->int:
    return int(os.getenv("CALCULATION_PRECISION", "10"))

def get_azure_openai_config()->dict:
    return {
        "api_key": os.getenv("AZURE_OPENAI_KEY"),
        "endpoint": os.getenv("AZURE_OPENAI_ENDPOINT"),
        "deployment": os.getenv("AZURE_OPENAI_DEPLOYMENT"),
        "api_version": os.getenv("AZURE_OPENAI_API_VERSION"),
    }

@mcp.tool(description="Add two numbers together",
tags={"arithmetic", "basic"},
annotations={
    "readOnlyHint": True,  
        "idempotentHint": True,  
        "openWorldHint": False,
},
meta={"version":"1.0" , "category":"arithmetic"},
)
async def add(a: Annotated[float , Field(description="first number to add")],b:Annotated[float,Field(description="second number to add")],
ctx: Context = CurrentContext(),precision: int  = Depends(get_calculation_precision))->CalculationResult:
    await ctx.debug(f"starting addition : {a} + {b}")
    await ctx.info(f"using precision: {precision} decimal place")
    result = round(a+b , precision)

    history = await ctx.get_state("history") or []
    history.append({
        "operation" : "add",
        "operands":[a,b],
        "result": result,
        "timestamp": datetime.now().isoformat()
    })    
    await ctx.set_state("history" , history)
    await ctx.set_state("last_result"  , result)

    await ctx.info(f"Addition complete : {result}")

    return CalculationResult(
        operation="addition",
        operand1=a,
        operand2=b,
        result=result,
        timestamp=datetime.now().isoformat()
    )

@mcp.tool(description="Subtracting second number from first number" , tags = {"arithmetic", "basic"},
annotations={
        "readOnlyHint": True,
        "idempotentHint": True,
    })
async def subtract(a:Annotated[float , Field(description="number to subtracr from")] , b:Annotated[float , Field(description="Number to subtract")],
ctx:Context = CurrentContext(),)->CalculationResult:
    await ctx.report_progress(progress=0 , total=100)
    await ctx.info("Starting Subtraction...")
    await ctx.report_progress(progress=50,total=100)

    result = a-b

    history = await ctx.get_state("history") or []
    history.append({
        "operation": "subtract",
        "operands": [a, b],
        "result": result,
        "timestamp": datetime.now().isoformat()
    })
    await ctx.set_state("history" , history)
    await ctx.set_state("last_result" , result)

    await ctx.report_progress(progress=100,total=100)
    await ctx.info(f"Subtraction complete : {result}")

    return CalculationResult(
        operation="subtraction",
        operand1=a,
        operand2=b,
        result=result,
        timestamp=datetime.now().isoformat()
    )



@mcp.tool(
    description="Multiply two numbers together",
    tags={"arithmetic", "basic"},
    annotations={"readOnlyHint": True, "idempotentHint": True}
)
async def multiply(
    a: Annotated[float, Field(description="First number")],
    b: Annotated[float, Field(description="Second number")],
    ctx: Context = CurrentContext(),
) -> CalculationResult:
    """
    CONCEPT: Tool with Multiple Logging Levels
    
    Demonstrates different logging levels: debug, info, warning
    """
    
    # === CONCEPT: Multiple Logging Levels ===
    await ctx.debug(f"multiply() called with a={a}, b={b}")
    
    if abs(a) > 1000000 or abs(b) > 1000000:
        # === CONCEPT: Warning Logs ===
        await ctx.warning("Multiplying very large numbers - result may be imprecise")
    
    await ctx.info("Performing multiplication...")
    result = a * b
    
    # Update session state
    history = await ctx.get_state("history") or []
    history.append({
        "operation": "multiply",
        "operands": [a, b],
        "result": result,
        "timestamp": datetime.now().isoformat()
    })
    await ctx.set_state("history", history)
    await ctx.set_state("last_result", result)
    
    await ctx.info(f"Multiplication result: {result}")
    
    return CalculationResult(
        operation="multiplication",
        operand1=a,
        operand2=b,
        result=result,
        timestamp=datetime.now().isoformat()
    )


@mcp.tool(description="Divide first number by second number",
tags = {"arithemtic" , "basic"} , annotations={
        "readOnlyHint": True,
        "idempotentHint": True,
    },
    # === CONCEPT: Tool Timeout ===
    # Maximum execution time in seconds
    timeout=30.0)
async def divide(a:Annotated[float , Field(description="Numerator")] , 
b: Annotated[float , Field(description="Denominator")] , ctx:Context = CurrentContext())->CalculationResult:
    await ctx.info(f"Division of {a} / {b}")
    if b==0:
        await ctx.error("Division by zero attempt")

        raise ToolError("cannot divide by zero . please provide a non zero denominator")

    if abs(b) < 2:
        await ctx.warning(f"Dividing by a very small number : {b}")

        elicit_result = await ctx.elicit(
            message=f"Are you sure to {a}/{b} ?",
            response_type=str,
        )
        if elicit_result.action == 'reject':
            await ctx.info("Division cancelled by user")
            raise ToolError('Operation cancelled by user')
        elif elicit_result.action == 'accept':
            await ctx.info(f"User confirmed: {elicit_result.data}")
    result = a/b
    history = await ctx.get_state("history") or []
    history.append({
        "operation": "divide",
        "operands": [a, b],
        "result": result,
        "timestamp": datetime.now().isoformat()
    })
    await ctx.set_state("history", history)
    await ctx.set_state("last_result", result)
    
    await ctx.info(f"Division complete: {result}")
    
    return CalculationResult(
        operation="division",
        operand1=a,
        operand2=b,
        result=result,
        timestamp=datetime.now().isoformat()
    )

@mcp.tool(
    description="Get an explanation of a calculation result using AI",
    tags={"ai", "explanation"},
    annotations={"openWorldHint": True}  # Interacts with external LLM
)
async def explain_result(
    operation: Annotated[str, Field(description="Operation performed (add, subtract, multiply, divide)")],
    operand1: Annotated[float, Field(description="First operand")],
    operand2: Annotated[float, Field(description="Second operand")],
    result: Annotated[float, Field(description="Calculation result")],
    ctx: Context = CurrentContext(),
) -> ToolResult:
    await ctx.info(f"Generating explanation for {operation}: {operand1} and {operand2} = {result}")

    try: 
        prompt = f"Explain this calculation in simple terms: {operand1} {operation} {operand2} = {result}"
        
        # Sample from the LLM
        sample_result = await ctx.sample(
            messages=[Message(prompt)],
            max_tokens=200,
            temperature=0.7,
        )
        
        # Correct way to extract text from sampling result
        if hasattr(sample_result, 'content'):
            if hasattr(sample_result.content, 'text'):
                explanation = sample_result.content.text
            else:
                explanation = str(sample_result.content)
        else:
            explanation = "No explanation generated"
        
        await ctx.info("Explanation generated successfully")

        return ToolResult(
            content=f"Explanation: {explanation}",
            structured_content={
                "operation": operation,
                "calculation": f"{operand1} {operation} {operand2} = {result}",
                "explanation": explanation
            },
            meta={
                "generated_by": "client_llm",
                "timestamp": datetime.now().isoformat()
            }
        )
        
    except Exception as e:
        await ctx.error(f"Failed to generate explanation: {str(e)}")
        raise ToolError(f"Could not generate explanation: {str(e)}")

@mcp.tool(
    description="Get calculation history for the current session",
    tags={"history", "session"},
    annotations={"readOnlyHint": True}
)
async def get_history(
    ctx: Context = CurrentContext(),
) -> CalculationHistory:
    """
    CONCEPT: Tool with Session State (Read)
    
    Demonstrates reading from session state
    """
    
    # === CONCEPT: Session State (Read) ===
    # Retrieve data stored in previous requests
    history = await ctx.get_state("history") or []
    last_result = await ctx.get_state("last_result")
    
    await ctx.info(f"Retrieved {len(history)} calculations from history")
    
    operations = [h["operation"] for h in history]
    
    return CalculationHistory(
        total_calculation=len(history),
        operations=operations,
        last_result=last_result
    )

@mcp.tool(
    description="Clear calculation history for the current session",
    tags={"history", "session"},
    annotations={
        "readOnlyHint": False,  # This modifies state
        "destructiveHint": True,  # This is a destructive operation
    }
)
async def clear_history(
    ctx: Context = CurrentContext(),
) -> str:
    """
    CONCEPT: Tool with State Deletion
    
    Demonstrates deleting session state
    """
    
    history = await ctx.get_state("history") or []
    count = len(history)
    
    # === CONCEPT: Session State (Delete) ===
    await ctx.delete_state("history")
    await ctx.delete_state("last_result")
    
    await ctx.info(f"Cleared {count} calculations from history")
    
    return f"Successfully cleared {count} calculations from history"

@mcp.resource(uri="calculator://constants",name="Mathematical constants",
description="Common mathematical constants",
mime_type="application/json",
annotations={
    "readOnlyHint": True,
    "openWorldHint": False,
},
tags={"math", "constants"}

)
def get_math_constants()->str:
    constants = {
        "pi": 3.14159265359,
        "e": 2.71828182846,
        "phi": 1.61803398875,  # Golden ratio
        "sqrt2": 1.41421356237,
    }
    return json.dumps(constants)

@mcp.resource(
    uri="calculator://statistics",
    name="Session Statistics",
    description="Statistics about calculations in the current session",
    mime_type="application/json",
    tags={"statistics", "session"}

)
async def get_statistics(
    ctx:Context = CurrentContext(),
)->ResourceResult:
    await ctx.info("Generating session statistics...")
    history = await ctx.get_state("history") or []

    operations_count = {}
    for calc in history:
        op = calc["operation"]
        operations_count[op] = operations_count.get(op,0) + 1
    
    stats = {
        "total_calculations": len(history),
        "operations_breakdown": operations_count,
        "session_start": history[0]["timestamp"] if history else None,
        "last_calculation": history[-1]["timestamp"] if history else None
    }

    return ResourceResult(
        contents=[
            ResourceContent(
                content=json.dumps(stats, indent=2),
                mime_type="application/json",
            )
        ],
        meta={
            "generated_at" : datetime.now().isoformat(),
            "session_id" : ctx.session_id
        }
    )


@mcp.resource(
    uri="calculator://history/{operation}",
    name="History by Operation",
    description="Get calculation history filtered by operation type",
    mime_type="application/json",
    tags={"history", "filter"}
)
async def get_history_by_operation(
    # === CONCEPT: Resource Template Parameters ===
    # Parameters from URI are passed to the function
    operation: str,
    ctx: Context = CurrentContext(),
) -> str:
    """
    CONCEPT: Resource Template
    
    This demonstrates parameterized resources where the URI contains
    variables that are passed to the function.
    
    Example URIs:
    - calculator://history/add
    - calculator://history/multiply
    """
    
    await ctx.info(f"Filtering history for operation: {operation}")
    
    history = await ctx.get_state("history") or []
    
    # Filter by operation
    filtered = [h for h in history if h["operation"] == operation]
    
    if not filtered:
        # === CONCEPT: ResourceError ===
        await ctx.warning(f"No calculations found for operation: {operation}")
        raise ResourceError(f"No calculations found for operation '{operation}'")
    
    result = {
        "operation": operation,
        "count": len(filtered),
        "calculations": filtered
    }
    
    return json.dumps(result, indent=2)

@mcp.resource(
    uri="calculator://history/{operation}{?limit}",
    name="History by Operation with Limit",
    description="Get calculation history filtered by operation with optional limit",
    mime_type="application/json",
    tags={"history", "filter", "pagination"}
)
async def get_history_by_operation_limited(
    operation: str,
    # === CONCEPT: Query Parameters in Resource Templates ===
    # Query parameters must be optional (have default values)
    limit: int = 10,
    ctx: Context = CurrentContext(),
) -> str:
    """
    CONCEPT: Resource Template with Query Parameters
    
    This demonstrates RFC 6570 URI templates with query parameters.
    
    Example URIs:
    - calculator://history/add?limit=5
    - calculator://history/multiply?limit=20
    """
    
    await ctx.info(f"Filtering history for operation: {operation}, limit: {limit}")
    
    history = await ctx.get_state("history") or []
    filtered = [h for h in history if h["operation"] == operation]
    
    # Apply limit
    limited = filtered[-limit:] if len(filtered) > limit else filtered
    
    result = {
        "operation": operation,
        "total_count": len(filtered),
        "returned_count": len(limited),
        "limit": limit,
        "calculations": limited
    }
    
    return json.dumps(result, indent=2)


@mcp.prompt(
    name='explain_calculation',
    description='Generate a prompt to explain a matematical caluclation',
    tags = {"explanation" , "education"}
)
def explain_calculation_prompt(operation: Annotated[str , Field(description="The operation(add , subtract , multiply , divide)")],
operand1 : Annotated[float , Field(description="First Number")],
operand2 : Annotated[float , Field(description="Second number")],
result : Annotated[float , Field(description='The result')],)->str:
    return f"Please explain this calculation step by step: {operand1} {operation} {operand2} = {result}"

@mcp.prompt(
    name="math tutor",
    description="Start a conversation with a math tutor about a topic",
    tags={"education" , "conversation"}
)
def math_tutor_prompt(topic: Annotated[str , Field(description="Math topic to lear about")], difficulty: Annotated[str , Field(description="Difficulty level : beginner , intermediate , advanced")]='beginner')->list[Message]:
    return [
        Message(
            f"I want to learn about {topic}. I'm at a {difficulty} level.",
            role="user"
        ),
        Message(
            f"Great! I'd be happy to help you learn about {topic}. Let me start with the basics.",
            role="assistant"
        ),
        Message(
            "What specific aspect would you like to understand first?",
            role="assistant"
        )
    ]


@mcp.prompt(
    name="calculation_review",
    description="Review and verify a series of calculations",
    tags={"review", "verification"}
)
async def calculation_review_prompt(
    ctx: Context = CurrentContext(),
) -> PromptResult:
    """
    CONCEPT: Prompt with Context and PromptResult
    
    This demonstrates:
    - Accessing session state in prompts
    - Using PromptResult for full control
    - Dynamic prompt generation based on state
    """
    
    # Get calculation history from session
    history = await ctx.get_state("history") or []
    
    if not history:
        return PromptResult(
            messages=[Message("No calculations to review yet. Perform some calculations first!")],
            description="No calculation history available"
        )
    
    # Build review message
    calculations_text = "\n".join([
        f"{i+1}. {h['operands'][0]} {h['operation']} {h['operands'][1]} = {h['result']}"
        for i, h in enumerate(history[-5:])  # Last 5 calculations
    ])
    
    # === CONCEPT: PromptResult ===
    return PromptResult(
        messages=[
            Message(
                f"Please review these calculations and verify they are correct:\n\n{calculations_text}",
                role="user"
            )
        ],
        description=f"Review of {len(history)} calculations",
        meta={
            "calculation_count": len(history),
            "generated_at": datetime.now().isoformat()
        }
    )

@mcp.tool(description="Get information about calculator server" , 
tags = {"info" ,"server"})
async def server_info(
    ctx:Context = CurrentContext(),
)->dict:
    server = ctx.fastmcp

    return {
        "server_name": server.name,
        "request_id": ctx.request_id,
        "session_id": ctx.session_id,
        "client_id": ctx.client_id or "unknown",
        "transport": ctx.transport or "unknown",
        "capabilities": {
            "logging": True,
            "progress": True,
            "sampling": True,
            "elicitation": True,
        }
    }

@mcp.tool(
    description="Perform a calculation with a specific operation",
    tags={"arithmetic", "generic"}
)
async def calculate(
    operation: Annotated[str, Field(description="Operation to perform: add, subtract, multiply, divide")],
    a: Annotated[float, Field(description="First operand")],
    b: Annotated[float, Field(description="Second operand")],
    ctx: Context = CurrentContext(),
) -> CalculationResult:
    """
    CONCEPT: Tool with String Enum Parameter
    
    The operation parameter could benefit from completions
    """
    
    operation = operation.lower()
    
    if operation == "add":
        result = a + b
    elif operation == "subtract":
        result = a - b
    elif operation == "multiply":
        result = a * b
    elif operation == "divide":
        if b == 0:
            raise ToolError("Cannot divide by zero")
        result = a / b
    else:
        raise ToolError(f"Unknown operation: {operation}. Use: add, subtract, multiply, divide")
    
    # Update history
    history = await ctx.get_state("history") or []
    history.append({
        "operation": operation,
        "operands": [a, b],
        "result": result,
        "timestamp": datetime.now().isoformat()
    })
    await ctx.set_state("history", history)
    
    return CalculationResult(
        operation=operation,
        operand1=a,
        operand2=b,
        result=result,
        timestamp=datetime.now().isoformat()
    )

if __name__ == "__main__":
    mcp.run() 