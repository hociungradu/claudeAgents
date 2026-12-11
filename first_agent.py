"""
Primul meu agent cu Claude Agent SDK (Python).

Agentul e un mic "asistent de cheltuieli": are doua unelte proprii
(adauga o cheltuiala, arata totalul) si le foloseste singur ca sa
raspunda la ce ii ceri.

Rulare:
    pip install claude-agent-sdk
    python agent.py

Autentificare: foloseste login-ul din Claude Code (`claude login`, contul Pro).
NU seta ANTHROPIC_API_KEY.
"""

import asyncio

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
    create_sdk_mcp_server,
    tool,
)

# --- "Memoria" agentului: o lista simpla in Python -------------------------
cheltuieli: list[dict] = []


# --- Unelte (tools) --------------------------------------------------------
# Decoratorul @tool primeste: numele, descrierea (pe care o citeste Claude
# ca sa decida cand sa foloseasca unealta) si schema parametrilor.
@tool("adauga_cheltuiala", "Adauga o cheltuiala cu descriere si suma in lei.",
      {"descriere": str, "suma": float})
async def adauga_cheltuiala(args):
    cheltuieli.append({"descriere": args["descriere"], "suma": args["suma"]})
    return {"content": [{"type": "text",
                         "text": f"Am adaugat: {args['descriere']} - {args['suma']} lei"}]}


@tool("total_cheltuieli", "Returneaza lista tuturor cheltuielilor si totalul.", {})
async def total_cheltuieli(args):
    if not cheltuieli:
        return {"content": [{"type": "text", "text": "Nu exista cheltuieli."}]}
    linii = [f"- {c['descriere']}: {c['suma']} lei" for c in cheltuieli]
    total = sum(c["suma"] for c in cheltuieli)
    return {"content": [{"type": "text",
                         "text": "\n".join(linii) + f"\nTotal: {total} lei"}]}


# Uneltele sunt grupate intr-un server MCP care ruleaza in acelasi proces.
server = create_sdk_mcp_server(name="buget", version="1.0.0",
                               tools=[adauga_cheltuiala, total_cheltuieli])

# --- Configurarea agentului ------------------------------------------------
options = ClaudeAgentOptions(
    system_prompt=(
        "Esti un asistent de buget personal. Raspunzi scurt, in romana. "
        "Foloseste uneltele ca sa inregistrezi si sa calculezi cheltuieli; "
        "nu face calculele din cap."
    ),
    mcp_servers={"buget": server},
    # Numele uneltelor MCP au forma: mcp__<server>__<unealta>
    allowed_tools=["mcp__buget__adauga_cheltuiala", "mcp__buget__total_cheltuieli"],
    max_turns=10,  # limita de siguranta pentru bucla agentului
)


async def intreaba(client: ClaudeSDKClient, mesaj: str):
    print(f"\n>>> Tu: {mesaj}")
    await client.query(mesaj)
    # Ascultam tot ce face agentul pana termina raspunsul
    async for msg in client.receive_response():
        if isinstance(msg, AssistantMessage):
            for block in msg.content:
                if isinstance(block, TextBlock):
                    print(f"Claude: {block.text}")
                elif isinstance(block, ToolUseBlock):
                    print(f"  [foloseste unealta {block.name} cu {block.input}]")
        elif isinstance(msg, ResultMessage):
            print(f"  [gata in {msg.num_turns} pasi]")


async def main():
    # ClaudeSDKClient pastreaza conversatia intre mesaje (agentul tine minte)
    async with ClaudeSDKClient(options=options) as client:
        await intreaba(client, "Azi am dat 45.5 lei pe pranz si 120 lei pe benzina.")
        await intreaba(client, "Si 30 lei pe cafea. Cat am cheltuit in total?")

        # Mod interactiv: scrie mesaje proprii, 'exit' ca sa iesi
        while True:
            text = input("\n(tu, sau 'exit') > ").strip()
            if text.lower() in {"exit", "quit", ""}:
                break
            await intreaba(client, text)


if __name__ == "__main__":
    asyncio.run(main())