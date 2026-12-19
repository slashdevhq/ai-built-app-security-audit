from anthropic import Anthropic
client = Anthropic()
TOOLS = [{"name": "delete_customer", "description": "Delete a customer", "input_schema": {"type": "object"}}]


def run(messages):
    return client.messages.create(model="demo-model", max_tokens=500, tools=TOOLS, messages=messages)
