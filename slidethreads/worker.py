"""Executed by the deck interpreter, not imported by the editor."""
import ast
import contextlib
import io
import json
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
scope = {'__name__': '__main__'}
for line in sys.stdin:
    output = io.StringIO()
    result = {}
    try:
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            cell = json.loads(line)
            path = Path(cell['path'])
            scope['__file__'] = str(path)
            tree = ast.parse(cell['source'] if cell['source'] is not None else path.read_text(), str(path))
            expr = tree.body.pop() if not cell.get('setup') and tree.body and isinstance(tree.body[-1], ast.Expr) else None
            exec(compile(tree, str(path), 'exec'), scope)
            value = eval(compile(ast.Expression(expr.value), str(path), 'eval'), scope) if expr else None
            if hasattr(value, 'to_plotly_json') and hasattr(value, 'to_html'):
                result['html'] = value.to_html(include_plotlyjs=True, full_html=True)
            elif hasattr(value, '_repr_html_'):
                result['html'] = value._repr_html_()
            elif value is not None:
                print(repr(value))
    except BaseException:
        result['error'] = traceback.format_exc()
    result['text'] = output.getvalue()
    print(json.dumps(result), flush=True)