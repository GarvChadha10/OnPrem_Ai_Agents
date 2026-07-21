import pytest
from services.agent.json_utils import extract_json_object

def test_extract_json_object_clean():
    text = '{"tool_call": {"name": "test", "params": {}}}'
    res = extract_json_object(text)
    assert res is not None
    assert "tool_call" in res

def test_extract_json_object_markdown():
    text = '''Here is the response:
```json
{
  "tool_call": {
    "name": "test"
  }
}
```
Thanks.
'''
    res = extract_json_object(text)
    assert res is not None
    assert "tool_call" in res
    assert res["tool_call"]["name"] == "test"

def test_extract_json_object_noisy():
    text = 'Sure, I can help with that. {"tool_call": {"name": "test"}} I will execute it now.'
    res = extract_json_object(text)
    assert res is not None
    assert "tool_call" in res

def test_extract_json_object_invalid():
    text = "Just some text with no JSON"
    res = extract_json_object(text)
    assert res is None
