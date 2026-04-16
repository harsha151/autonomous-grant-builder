import os
from agent.agent import DocAgent

def main():
    api_key = os.getenv("GROQ_API_KEY", "gsk_dummy")  # Use a valid format but dummy key if not set
    agent = DocAgent(api_key=api_key)
    
    code = "def my_func(): pass"
    
    def on_state(state, d):
        print(f"STATE: {state}")
        
    def on_msg(role, content):
        print(f"MSG [{role}]: {content[:50]}...")
        
    def on_tool(name, inp, out):
        print(f"TOOL {name} -> {out}")
        
    res = agent.run(code, on_state_change=on_state, on_message=on_msg, on_tool_call=on_tool)
    print("FINISHED:", res)

if __name__ == "__main__":
    main()
