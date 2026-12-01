"""Write configs/conditions_controlled.json and conditions_parser_isolation.json from the
adapters that lane B actually produced (missing adapters are left out and logged)."""
import json
import os
import sys

out = sys.argv[1]
conds, missing = [], []
for s in (42, 1, 2):
    for a in ("D35", "D46"):
        p = f"{out}/{a}_seed{s}"
        if os.path.exists(p + "/adapter_model.safetensors"):
            conds.append({"name": f"{a}_seed{s}", "adapter": p, "parser": "two_pass_v2"})
        else:
            missing.append(f"{a}_seed{s}")
json.dump(conds, open("configs/conditions_controlled.json", "w"), indent=1)
p = f"{out}/D35_seed42"
pi = [{"name": "D35_seed42_singlepass", "adapter": p, "parser": "single_pass_v1"},
      {"name": "D35_seed42_twopass", "adapter": p, "parser": "two_pass_e4"}]
json.dump(pi if os.path.exists(p + "/adapter_model.safetensors") else [],
          open("configs/conditions_parser_isolation.json", "w"), indent=1)
print(f"{len(conds)} controlled adapters; missing: {missing}")
