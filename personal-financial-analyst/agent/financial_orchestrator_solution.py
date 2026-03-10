"""Financial Optimization Orchestrator Agent - SOLUTION VERSION.

This is the complete implementation demonstrating the orchestrator-workers pattern
using Claude Agent SDK with specialized sub-agents.
"""

import argparse
import asyncio
import json
import logging
import time
from datetime import datetime
from pathlib import Path

from claude_agent_sdk import (
    ClaudeSDKClient,
    ClaudeAgentOptions,
    AgentDefinition,
    PermissionResultAllow,
    PermissionResultDeny,
    ToolPermissionContext,
    AssistantMessage,
    ResultMessage,
    TextBlock,
)
from rich.console import Console
from rich.live import Live
from rich.spinner import Spinner
from rich.text import Text


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s,p%(process)s,{%(filename)s:%(lineno)d},%(levelname)s,%(message)s",
)

logger = logging.getLogger(__name__)


DATA_DIR: Path = Path(__file__).parent.parent / "data"
RAW_DATA_DIR: Path = DATA_DIR / "raw_data"
AGENT_OUTPUTS_DIR: Path = DATA_DIR / "agent_outputs"
PROMPTS_DIR: Path = Path(__file__).parent / "prompts"


def _load_prompt(
    filename: str
) -> str:
    """Load prompt text from file.

    Args:
        filename: Name of the prompt file in the prompts directory

    Returns:
        Prompt text as string
    """
    prompt_path = PROMPTS_DIR / filename
    if not prompt_path.exists():
        raise FileNotFoundError(f"Prompt file not found: {prompt_path}")

    with open(prompt_path, "r") as f:
        prompt_text = f.read().strip()

    logger.debug(f"Loaded prompt from {prompt_path}")
    return prompt_text


async def _tool_permission_callback(
    tool_name: str,
    input_data: dict,
    context: ToolPermissionContext
) -> PermissionResultAllow | PermissionResultDeny:
    """Handle tool permission requests with intelligent auto-approval.

    Args:
        tool_name: Name of the tool being requested
        input_data: Input parameters for the tool
        context: Additional context about the request

    Returns:
        PermissionResultAllow or PermissionResultDeny
    """
    logger.info(f"Tool permission requested: {tool_name}")

    # Auto-approve MCP tools (our financial data sources)
    if tool_name.startswith("mcp__"):
        logger.info(f"Auto-approving MCP tool: {tool_name}")
        return PermissionResultAllow()

    # Auto-approve file read operations
    if tool_name in ["Read", "Glob", "Grep"]:
        logger.info(f"Auto-approving read operation: {tool_name}")
        return PermissionResultAllow()

    # Auto-approve file write operations to our data directory
    if tool_name in ["write", "Write", "Edit", "MultiEdit"]:
        file_path = input_data.get("file_path", "")

        # Check if writing to our safe data directory
        if "data/" in file_path or file_path.startswith("data/"):
            logger.info(f"Auto-approving write to data directory: {file_path}")
            return PermissionResultAllow()

        # Deny writes to system directories
        if file_path.startswith("/etc/") or file_path.startswith("/usr/"):
            logger.warning(f"Denying write to system directory: {file_path}")
            return PermissionResultDeny(
                message=f"Cannot write to system directory: {file_path}"
            )

        logger.info(f"Allowing write operation: {file_path}")
        return PermissionResultAllow()

    # Auto-approve Agent tool (spawning sub-agents)
    if tool_name == "Agent":
        logger.info("Auto-approving sub-agent spawning")
        return PermissionResultAllow()

    # Deny dangerous Bash commands by default
    if tool_name == "Bash":
        command = input_data.get("command", "")
        dangerous_patterns = ["rm -rf", "sudo", "chmod 777", "dd if=", "mkfs", "format"]

        for pattern in dangerous_patterns:
            if pattern in command.lower():
                logger.warning(f"Denying dangerous Bash command: {command}")
                return PermissionResultDeny(
                    message=f"Dangerous command pattern detected: {pattern}"
                )

        # Prompt user for other bash commands
        logger.warning(f"Bash command requires approval: {command}")
        response = input(f"\nAllow Bash command '{command}'? (y/N): ").strip().lower()
        if response in ("y", "yes"):
            return PermissionResultAllow()
        else:
            return PermissionResultDeny(message="User denied Bash command")

    # For unknown tools, prompt the user
    logger.warning(f"Unknown tool requires approval: {tool_name}")
    print(f"\nTool: {tool_name}")
    print(f"Input: {json.dumps(input_data, indent=2)}")
    response = input("Allow this tool? (y/N): ").strip().lower()

    if response in ("y", "yes"):
        logger.info(f"User approved: {tool_name}")
        return PermissionResultAllow()
    else:
        logger.info(f"User denied: {tool_name}")
        return PermissionResultDeny(message="User denied permission")


def _ensure_directories():
    """Ensure all required directories exist."""
    RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
    AGENT_OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    logger.info(f"Data directories ready: {DATA_DIR}")


def _save_json(
    data: dict,
    filename: str,
    directory: Path = RAW_DATA_DIR
):
    """Save data to JSON file."""
    filepath = directory / filename
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2, default=str)
    logger.info(f"Saved data to {filepath}")


def _read_json(
    filename: str,
    directory: Path = AGENT_OUTPUTS_DIR
) -> dict:
    """Read data from JSON file."""
    filepath = directory / filename
    if not filepath.exists():
        logger.warning(f"File not found: {filepath}")
        return {}

    with open(filepath, "r") as f:
        data = json.load(f)
    logger.info(f"Read data from {filepath}")
    return data


def _detect_subscriptions(
    bank_transactions: list[dict],
    credit_card_transactions: list[dict]
) -> list[dict]:
    """Detect subscription services from recurring transactions.

    Args:
        bank_transactions: List of bank transaction dicts
        credit_card_transactions: List of credit card transaction dicts

    Returns:
        List of subscription dictionaries with service name, amount, frequency
    """
    logger.info("Detecting subscriptions from transactions...")

    subscriptions = []
    all_transactions = bank_transactions + credit_card_transactions

    for trans in all_transactions:
        # Subscriptions are recurring and typically negative (outflows)
        if trans.get("recurring") and trans.get("amount", 0) < 0:
            service_name = trans.get("description") or trans.get("merchant", "Unknown")

            # Check if we've already added this subscription
            existing = next(
                (s for s in subscriptions if s["service"] == service_name),
                None
            )

            if not existing:
                subscriptions.append({
                    "service": service_name,
                    "amount": abs(trans["amount"]),
                    "category": trans.get("category", "Subscription"),
                    "frequency": "monthly"
                })

    total_monthly = sum(s["amount"] for s in subscriptions)
    logger.info(f"Found {len(subscriptions)} subscriptions totaling ${total_monthly:.2f}/month")

    for sub in subscriptions:
        logger.debug(f"  - {sub['service']}: ${sub['amount']:.2f}/month")

    return subscriptions


def _define_sub_agents() -> dict[str, AgentDefinition]:
    """Define specialized sub-agents for financial analysis.

    These agents are designed to be invoked in parallel by the orchestrator
    since they are independent and all operate on the same transaction data.

    Returns:
        Dictionary mapping agent names to AgentDefinition objects
    """
    logger.info("Defining sub-agents...")

    research_agent = AgentDefinition(
        description="Research cheaper alternatives for subscriptions and services",
        prompt=_load_prompt("research_agent_prompt.txt"),
        tools=["write"],
        model="haiku"  # Fast and cheap for research tasks
    )

    negotiation_agent = AgentDefinition(
        description="Create negotiation strategies and scripts for bills and services",
        prompt=_load_prompt("negotiation_agent_prompt.txt"),
        tools=["write"],
        model="haiku"  # Fast and cost-effective for templated outputs
    )

    tax_agent = AgentDefinition(
        description="Identify tax-deductible expenses and optimization opportunities",
        prompt=_load_prompt("tax_agent_prompt.txt"),
        tools=["write"],
        model="haiku"  # Efficient for straightforward analysis tasks
    )

    agents = {
        "research_agent": research_agent,
        "negotiation_agent": negotiation_agent,
        "tax_agent": tax_agent,
    }

    logger.info(f"Defined {len(agents)} sub-agents: {', '.join(agents.keys())}")
    return agents


async def _run_orchestrator(
    username: str,
    start_date: str,
    end_date: str,
    user_query: str,
    auto_approve: bool = False
):
    """Main orchestrator agent logic.

    Args:
        username: Username for the account
        start_date: Start date for analysis
        end_date: End date for analysis
        auto_approve: If True, auto-approve all tools without prompting
        user_query: User's financial question/request
    """
    logger.info("=" * 70)
    logger.info("Starting Financial Optimization Orchestrator")
    logger.info("=" * 70)
    logger.info(f"User: {username}")
    logger.info(f"Date range: {start_date} to {end_date}")
    logger.info(f"Query: {user_query}")
    logger.info("=" * 70)

    _ensure_directories()

    # Step 1: Configure MCP servers
    logger.info("Step 1: Configuring MCP servers...")
    mcp_servers = {
        "Bank Account Server": {
            "type": "http",
            "url": "http://127.0.0.1:5001/mcp"
        },
        "Credit Card Server": {
            "type": "http",
            "url": "http://127.0.0.1:5002/mcp"
        }
    }

    # Step 2: Define sub-agents
    logger.info("Step 2: Defining sub-agents...")
    agents = _define_sub_agents()
    logger.info("Note: Sub-agents are designed for parallel invocation by the orchestrator")

    # Step 3: Configure orchestrator agent
    logger.info("Step 3: Configuring orchestrator agent...")

    # Set working directory to personal-financial-analyst root
    working_dir = Path(__file__).parent.parent
    logger.info(f"Working directory: {working_dir}")
    logger.info(f"Data directory: {working_dir / 'data'}")

    # Configure tool permissions based on auto_approve flag
    if auto_approve:
        logger.info("Using auto-approval callback - all tools auto-approved")

        async def _auto_approve_all(
            tool_name: str,
            input_data: dict,
            context: ToolPermissionContext
        ) -> PermissionResultAllow:
            """Auto-approve all tools without prompting."""
            logger.debug(f"Auto-approving tool: {tool_name}")
            return PermissionResultAllow()

        options = ClaudeAgentOptions(
            model="sonnet",
            system_prompt=_load_prompt("orchestrator_system_prompt.txt"),
            mcp_servers=mcp_servers,
            agents=agents,
            can_use_tool=_auto_approve_all,  # Auto-approve callback
            cwd=str(working_dir)
        )
    else:
        logger.info("Using intelligent tool permission callback for selective approval")
        options = ClaudeAgentOptions(
            model="sonnet",
            system_prompt=_load_prompt("orchestrator_system_prompt.txt"),
            mcp_servers=mcp_servers,
            agents=agents,
            can_use_tool=_tool_permission_callback,  # Use our permission callback
            permission_mode="default",  # Ensure callback is invoked
            cwd=str(working_dir)
        )

    # Step 4: Run orchestrator
    logger.info("Step 4: Running orchestrator agent...")
    logger.info("Connecting to Claude Agent SDK...")

    try:
        async with ClaudeSDKClient(options=options) as client:
            # Load user prompt template and fill in parameters
            prompt_template = _load_prompt("orchestrator_user_prompt.txt")
            prompt = prompt_template.format(
                user_query=user_query,
                username=username,
                start_date=start_date,
                end_date=end_date
            )

            logger.info("Sending prompt to orchestrator...")
            logger.debug(f"Prompt:\n{prompt}")
            logger.info("-" * 70)

            # Send the query
            await client.query(prompt)

            # Receive and process streaming messages
            # Tool approvals are now handled by the callback function
            logger.info("Receiving orchestrator response...")

            console = Console()
            spinner_active = False
            live_display = None
            start_time = None

            async def update_spinner_task(live_obj, start):
                """Background task to update spinner with elapsed time."""
                while True:
                    elapsed = time.time() - start
                    spinner_text = Text()
                    spinner_text.append("Processing", style="cyan")
                    spinner_text.append(f" ({elapsed:.1f}s)", style="dim")
                    live_obj.update(Spinner("dots", text=spinner_text))
                    await asyncio.sleep(0.1)

            spinner_task = None

            try:
                async for message in client.receive_response():
                    # Handle assistant text messages with streaming
                    if isinstance(message, AssistantMessage):
                        # Stop spinner if active before printing text
                        if spinner_active and live_display:
                            if spinner_task:
                                spinner_task.cancel()
                                try:
                                    await spinner_task
                                except asyncio.CancelledError:
                                    pass
                            live_display.stop()
                            spinner_active = False
                            live_display = None

                        for block in message.content:
                            if isinstance(block, TextBlock):
                                # Print text immediately for streaming effect
                                print(block.text, end='', flush=True)

                        # Start spinner after text output (waiting for tool results)
                        # Only start if not already active
                        if not spinner_active:
                            print()  # New line before spinner
                            start_time = time.time()
                            spinner_text = Text()
                            spinner_text.append("Processing", style="cyan")
                            spinner_text.append(" (0.0s)", style="dim")
                            live_display = Live(Spinner("dots", text=spinner_text), console=console, refresh_per_second=10)
                            live_display.start()
                            spinner_task = asyncio.create_task(update_spinner_task(live_display, start_time))
                            spinner_active = True

                    # Handle completion message
                    elif isinstance(message, ResultMessage):
                        # Stop spinner if active
                        if spinner_active and live_display:
                            if spinner_task:
                                spinner_task.cancel()
                                try:
                                    await spinner_task
                                except asyncio.CancelledError:
                                    pass
                            live_display.stop()
                            spinner_active = False

                        logger.info("-" * 70)
                        logger.info("✓ Orchestration complete!")
                        logger.info(f"Duration: {message.duration_ms}ms")
                        if hasattr(message, 'total_cost_usd') and message.total_cost_usd:
                            logger.info(f"Cost: ${message.total_cost_usd:.4f}")
                        logger.info(f"Stop reason: {message.stop_reason}")
                        logger.info("-" * 70)

                    # Handle other message types
                    elif hasattr(message, 'content') and message.content:
                        # Stop spinner if active before printing text
                        if spinner_active and live_display:
                            if spinner_task:
                                spinner_task.cancel()
                                try:
                                    await spinner_task
                                except asyncio.CancelledError:
                                    pass
                            live_display.stop()
                            spinner_active = False
                            live_display = None

                        if isinstance(message.content, str):
                            print(message.content, end='', flush=True)
                        elif isinstance(message.content, list):
                            for block in message.content:
                                if hasattr(block, 'text'):
                                    print(block.text, end='', flush=True)
            finally:
                # Ensure spinner is stopped
                if spinner_active and live_display:
                    if spinner_task:
                        spinner_task.cancel()
                        try:
                            await spinner_task
                        except asyncio.CancelledError:
                            pass
                    live_display.stop()

    except Exception as e:
        logger.error(f"Error during orchestration: {e}", exc_info=True)
        logger.error("\nTroubleshooting:")
        logger.error("1. Make sure MCP servers are running:")
        logger.error("   cd mcp_servers && ./start_servers.sh")
        logger.error("2. Test servers: cd mcp_servers && uv run python test_mcp_protocol.py")
        logger.error("3. Check that ANTHROPIC_API_KEY is set in .env")
        raise

    # Step 5: Display summary
    logger.info("\n" + "=" * 70)
    logger.info("ORCHESTRATION SUMMARY")
    logger.info("=" * 70)

    # Check what files were created
    bank_file = RAW_DATA_DIR / "bank_transactions.json"
    cc_file = RAW_DATA_DIR / "credit_card_transactions.json"
    final_report = DATA_DIR / "final_report.md"

    if bank_file.exists():
        logger.info(f"✓ Bank data saved: {bank_file}")
    if cc_file.exists():
        logger.info(f"✓ Credit card data saved: {cc_file}")

    # Check sub-agent outputs
    research_file = AGENT_OUTPUTS_DIR / "research_results.md"
    negotiation_file = AGENT_OUTPUTS_DIR / "negotiation_scripts.md"
    tax_file = AGENT_OUTPUTS_DIR / "tax_analysis.md"

    if research_file.exists():
        logger.info(f"✓ Research results: {research_file}")
    if negotiation_file.exists():
        logger.info(f"✓ Negotiation scripts: {negotiation_file}")
    if tax_file.exists():
        logger.info(f"✓ Tax analysis: {tax_file}")

    if final_report.exists():
        logger.info(f"✓ Final report: {final_report}")
        logger.info("\nView your personalized financial optimization report:")
        logger.info(f"  cat {final_report}")

    logger.info("=" * 70)


def _parse_args() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Financial Optimization Orchestrator Agent - SOLUTION VERSION",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Example usage:
    # Comprehensive savings analysis
    uv run python financial_orchestrator_solution.py \\
        --username john_doe \\
        --start-date 2026-01-01 \\
        --end-date 2026-01-31 \\
        --query "How can I save $500 per month?"

    # Subscription optimization
    uv run python financial_orchestrator_solution.py \\
        --username jane_smith \\
        --start-date 2026-01-01 \\
        --end-date 2026-02-28 \\
        --query "Analyze my subscriptions and find better deals"

    # Bill negotiation
    uv run python financial_orchestrator_solution.py \\
        --username john_doe \\
        --start-date 2026-01-01 \\
        --end-date 2026-01-31 \\
        --query "Help me negotiate my Comcast and insurance bills"

    # Tax optimization
    uv run python financial_orchestrator_solution.py \\
        --username jane_smith \\
        --start-date 2026-01-01 \\
        --end-date 2026-12-31 \\
        --query "What expenses are tax deductible?"

    # Auto-approve all tools (no prompts for demos/development)
    uv run python financial_orchestrator_solution.py \\
        --username john_doe \\
        --start-date 2026-01-01 \\
        --end-date 2026-01-31 \\
        --query "How can I save $500 per month?" \\
        --auto-approve

    # Quiet mode - minimal output, only agent responses
    uv run python financial_orchestrator_solution.py \\
        --username john_doe \\
        --start-date 2026-01-01 \\
        --end-date 2026-01-31 \\
        --query "How can I save $500 per month?" \\
        --quiet --auto-approve
"""
    )

    parser.add_argument(
        "--username",
        type=str,
        required=True,
        help="Username for account (john_doe or jane_smith)"
    )

    parser.add_argument(
        "--start-date",
        type=str,
        required=True,
        help="Start date in YYYY-MM-DD format"
    )

    parser.add_argument(
        "--end-date",
        type=str,
        required=True,
        help="End date in YYYY-MM-DD format"
    )

    parser.add_argument(
        "--query",
        type=str,
        required=True,
        help="User's financial question or request"
    )

    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug logging"
    )

    parser.add_argument(
        "--auto-approve",
        action="store_true",
        help="Auto-approve all tool calls without prompting (sets allowed_tools to wildcard)"
    )

    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Minimal output mode - only show agent responses, suppress logging"
    )

    return parser.parse_args()


async def main():
    """Main entry point."""
    args = _parse_args()

    # Configure logging level based on flags
    if args.quiet:
        logging.getLogger().setLevel(logging.WARNING)
    elif args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
        logger.debug("Debug logging enabled")

    if args.auto_approve:
        logger.info("Auto-approve mode enabled - all tools will be allowed without prompting")

    await _run_orchestrator(
        username=args.username,
        start_date=args.start_date,
        end_date=args.end_date,
        user_query=args.query,
        auto_approve=args.auto_approve
    )


if __name__ == "__main__":
    asyncio.run(main())
