| case | single-pass server | two-pass server | single-pass + ft_agent | two-pass + ft_agent |
|---|---|---|---|---|
| well_formed_single | calls=calculator({"expression": "2+2"}) | calls=calculator({"expression": "2+2"}) | calls=calculator({"expression": "2+2"}) | calls=calculator({"expression": "2+2"}) |
| well_formed_parallel_2 | calls=calculator({"expression": "2+2"});web_search({"query": "x"}) | calls=calculator({"expression": "2+2"});web_search({"query": "x"}) | calls=calculator({"expression": "2+2"});web_search({"query": "x"}) | calls=calculator({"expression": "2+2"});web_search({"query": "x"}) |
| missing_close_single | final_answer_text | final_answer_text | client_reparse_calls=calculator({"expression": "2+2"}) | client_reparse_calls=calculator({"expression": "2+2"}) |
| missing_close_then_repeated_open (motivating case) | final_answer_text | final_answer_text | client_reparse_calls=web_search({"query": "x"}) | client_reparse_calls=web_search({"query": "x"}) |
| first_unclosed_second_closed | final_answer_text | final_answer_text | final_answer_text | final_answer_text |
| nested_arguments_closed | calls=web_search({"filters": {"year": 2007}, "query": "x"}) | calls=web_search({"filters": {"year": 2007}, "query": "x"}) | calls=web_search({"filters": {"year": 2007}, "query": "x"}) | calls=web_search({"filters": {"year": 2007}, "query": "x"}) |
| nested_arguments_unclosed | final_answer_text | final_answer_text | final_answer_text | final_answer_text |
| invalid_json_closed (single quotes) | final_answer_text | final_answer_text | final_answer_text | final_answer_text |
| invalid_json_unclosed (trailing comma) | final_answer_text | final_answer_text | final_answer_text | final_answer_text |
| no_name_field_closed | calls=None({"expression": "2+2"}) | final_answer_text | calls=None({"expression": "2+2"}) | final_answer_text |
| bare_json_no_tags | final_answer_text | final_answer_text | client_reparse_calls=calculator({"expression": "2+2"}) | client_reparse_calls=calculator({"expression": "2+2"}) |
| prose_then_closed_call | calls=calculator({"expression": "2+2"}) | calls=calculator({"expression": "2+2"}) | calls=calculator({"expression": "2+2"}) | calls=calculator({"expression": "2+2"}) |
| code_fenced_json_no_tags | final_answer_text | final_answer_text | client_reparse_calls=calculator({"expression": "2+2"}) | client_reparse_calls=calculator({"expression": "2+2"}) |
| plain_final_answer | final_answer_text | final_answer_text | final_answer_text | final_answer_text |
| unclosed_name_only_no_arguments | final_answer_text | calls=get_weather({}) | final_answer_text | calls=get_weather({}) |
| unclosed_empty_arguments | final_answer_text | final_answer_text | client_reparse_calls=get_weather({}) | client_reparse_calls=get_weather({}) |
| unclosed_arguments_first | final_answer_text | final_answer_text | final_answer_text | final_answer_text |
| unclosed_then_prose | final_answer_text | final_answer_text | client_reparse_calls=calculator({"expression": "2+2"}) | client_reparse_calls=calculator({"expression": "2+2"}) |
