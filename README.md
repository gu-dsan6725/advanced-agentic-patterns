# Advanced Agentic Patterns: Multi-Agent Orchestration and Agent-to-Agent Communication

This lab explores advanced patterns in AI agent systems, focusing on two key areas: multi-agent orchestration using the Claude Agent SDK and agent-to-agent (A2A) communication using the Strands SDK.

## Learning Objectives

- Understand multi-agent orchestration patterns and when to use them
- Build coordinated multi-agent systems using Claude Agent SDK
- Implement agent-to-agent communication protocols using Strands SDK
- Compare different approaches to agent collaboration and delegation

## Prerequisites

- Python 3.10+
- API keys for Anthropic Claude (for Claude Agent SDK)
- Optional: Additional LLM provider keys (Groq, OpenAI, etc.) for Strands SDK

## Getting API Keys

| Provider | Link | Notes |
|----------|------|-------|
| **Anthropic Claude** (Required) | https://console.anthropic.com/ | Required for Claude Agent SDK |
| **Groq** (Recommended) | https://console.groq.com/ | FREE tier, no credit card, useful for Strands SDK |
| OpenAI | https://platform.openai.com/ | Paid |
| Google Gemini | https://aistudio.google.com/ | Free tier available |

## Environment Setup

### Step 1: Install uv (Python Package Manager)

```bash
# Install uv
curl -LsSf https://astral.sh/uv/install.sh | sh

# Restart your shell or run:
source $HOME/.local/bin/env
```

### Step 2: Create Virtual Environment and Install Dependencies

```bash
cd advanced-agentic-patterns

# Create virtual environment and install all dependencies
uv sync

# Activate the virtual environment
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

### Step 3: Register the Kernel for Jupyter

```bash
uv run python -m ipykernel install --user --name=advanced-agentic-patterns --display-name="Advanced Agentic Patterns"
```

### Step 4: Configure Your API Keys

```bash
cp .env.example .env
# Edit .env and add your API keys
```

### Step 5: Open Notebooks in VS Code

1. Open the notebooks in VS Code
2. Click on the kernel selector in the top right of the notebook
3. Select **"Advanced Agentic Patterns"** (the kernel we created in Step 3)

## Lab Structure

### Part 1: Multi-Agent Orchestration with Claude Agent SDK

**Notebook:** `01_multi_agent_orchestration.ipynb`

Build a multi-agent system using Claude Agent SDK where multiple specialized agents work together:

- **Orchestrator Agent**: Coordinates and delegates tasks to specialized agents
- **Research Agent**: Searches for and retrieves information
- **Analysis Agent**: Processes and analyzes data
- **Synthesis Agent**: Combines results into coherent outputs

**Key Concepts:**
- Agent delegation and handoffs
- Shared context and state management
- Parallel vs sequential agent execution
- Result aggregation patterns

**Deliverables:**
- Completed notebook cells for Part 1
- Save outputs to `part1_output.txt`

### Part 2: Agent-to-Agent Communication with Strands SDK

**Notebook:** `02_agent_to_agent_communication.ipynb`

Implement agent-to-agent (A2A) communication patterns using Strands SDK:

- **Peer-to-peer agent communication**: Direct agent messaging
- **Negotiation protocols**: Agents collaborating to reach consensus
- **Task handoff patterns**: Agents passing work to each other
- **Shared workspace**: Agents coordinating via shared state

**Key Concepts:**
- A2A messaging protocols
- Agent coordination patterns
- Consensus and negotiation
- Distributed agent systems

**Deliverables:**
- Completed notebook cells for Part 2
- Save outputs to `part2_output.txt`

## Framework Comparison

| Feature | Claude Agent SDK | Strands SDK |
|---------|------------------|-------------|
| Primary Use Case | Multi-agent orchestration | General agent framework with A2A |
| Agent Communication | Built-in delegation | Explicit A2A messaging |
| Model Support | Claude models (via Anthropic) | Multiple providers via LiteLLM |
| Tool Integration | Native tool support | MCP and custom tools |
| State Management | Context tracking | StateGraph patterns |

## Quick Reference

### Common Commands

```bash
source .venv/bin/activate
uv add package-name
uv pip list
uv run jupyter lab
```

### Model Reference

| Provider | Model ID | Notes |
|----------|----------|-------|
| Anthropic | `claude-opus-4-6` | Most capable Claude model |
| Anthropic | `claude-sonnet-4-6` | Balanced performance |
| Anthropic | `claude-haiku-4-5-20251001` | Fast and efficient |
| Groq | `groq/llama-3.3-70b-versatile` | FREE, for Strands examples |

## Troubleshooting

### "Module not found" errors
Make sure you selected the correct Jupyter kernel ("Advanced Agentic Patterns") and ran `uv sync`.

### API key errors
```bash
# Verify your keys are set
echo $ANTHROPIC_API_KEY
echo $GROQ_API_KEY
```

### Agent execution errors
Check that you have the correct API keys configured and that your account has sufficient credits/quota.

## Project Structure

```
advanced-agentic-patterns/
├── README.md
├── pyproject.toml
├── uv.lock
├── .env.example
├── .gitignore
├── LICENSE
├── 01_multi_agent_orchestration.ipynb
├── 02_agent_to_agent_communication.ipynb
├── part1_output.txt (generated)
└── part2_output.txt (generated)
```

## Resources

- [Claude Agent SDK Documentation](https://github.com/anthropics/anthropic-sdk-python)
- [Strands SDK Documentation](https://github.com/awslabs/agents-for-amazon-bedrock-sample-code)
- [Multi-Agent Systems Patterns](https://www.anthropic.com/research/building-effective-agents)

## Submission

Make sure to commit and push all required files:

- `01_multi_agent_orchestration.ipynb` (with all cells executed)
- `02_agent_to_agent_communication.ipynb` (with all cells executed)
- `part1_output.txt`
- `part2_output.txt`
