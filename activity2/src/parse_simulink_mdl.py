"""Dump a Simulink .mdl (text format) as an indented block/line listing."""
import re, sys

KEEP = {"BlockType", "Name", "Gain", "Value", "SampleTime", "UpperLimit", "LowerLimit",
        "Inputs", "Operator", "MaskValueString", "SourceBlock", "Expr", "X0", "InitialCondition",
        "Threshold", "Criteria", "Function", "OutputDataTypeScalingMode", "Table", "InputValues",
        "OutputValues", "Port", "VariableName", "Numerator", "Denominator", "Ports", "UpperBound",
        "LowerBound", "RisingSlewLimit", "FallingSlewLimit", "MaskVariables", "MaskPromptString",
        "Ts", "Fcn", "ZeroCross", "OnSwitchValue", "OffSwitchValue", "OnOutputValue", "OffOutputValue",
        "InitialOutput", "Multiplication", "Kc", "Ti", "x0", "Hi", "Lo", "GotoTag", "Elements", "coefs", "InputPortWidth", "Outputs"}

tok = re.compile(r'\s*(\w+)\s*\{|\s*\}|\s*(\w+)\s+(".*?(?<!\\)"(?:\s*\n\s*".*?(?<!\\)")*|\S+)', re.S)


def parse(text):
    pos, stack = 0, [("root", {}, [])]
    while pos < len(text):
        m = tok.match(text, pos)
        if not m:
            pos += 1
            continue
        pos = m.end()
        if m.group(1):
            stack.append((m.group(1), {}, []))
        elif m.group(0).strip() == "}":
            name, attrs, kids = stack.pop()
            stack[-1][2].append((name, attrs, kids))
        else:
            v = m.group(3)
            if v.startswith('"'):
                v = "".join(re.findall(r'"(.*?)(?<!\\)"', v, re.S))
            stack[-1][1][m.group(2)] = v
    return stack[0]


def dump(node, depth=0, out=sys.stdout):
    name, attrs, kids = node
    ind = "  " * depth
    if name == "Block":
        a = {k: v for k, v in attrs.items() if k in KEEP and k not in ("BlockType", "Name")}
        out.write(f"{ind}[{attrs.get('BlockType')}] {attrs.get('Name','')!r} {a}\n")
    elif name == "Line":
        src = f"{attrs.get('SrcBlock')}:{attrs.get('SrcPort')}"
        dsts = [f"{attrs.get('DstBlock')}:{attrs.get('DstPort')}"] if 'DstBlock' in attrs else []
        def br(n):
            for nm, at, kd in n[2]:
                if nm == "Branch":
                    if 'DstBlock' in at:
                        dsts.append(f"{at['DstBlock']}:{at.get('DstPort')}")
                    br((nm, at, kd))
        br(node)
        out.write(f"{ind}LINE {src} -> {', '.join(dsts)}\n")
        return
    for k in kids:
        dump(k, depth + (1 if name in ("Block", "System") else 0), out)


if __name__ == "__main__":
    txt = open(sys.argv[1], encoding="latin-1").read()
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        dump(parse(txt), out=f)
