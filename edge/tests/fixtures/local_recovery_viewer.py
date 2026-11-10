"""Disposable Linux test viewer. Keeps its real client/session across commands."""
import importlib.util
import json
import sys


spec = importlib.util.spec_from_file_location('test_local_client', sys.argv[1])
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
client = module.LocalReadClient(sys.argv[2], int(sys.argv[3]))
try:
    for line in sys.stdin:
        request = json.loads(line)
        try:
            if request['op'] == 'login':
                principal = client.login(request['password'])
                result = {'scopes': principal.scopes}
            elif request['op'] == 'snapshot':
                snapshot = client.snapshot()
                result = {'sensors': len(snapshot.sensors),
                          'live': any(item.is_live for item in snapshot.sensors)}
            elif request['op'] == 'logout':
                client.logout()
                result = {'logged_out': True}
            else:
                raise ValueError('unknown fixture operation')
        except module.LocalReadError as error:
            result = {'error': error.code}
        print(json.dumps(result), flush=True)
finally:
    client.close()
