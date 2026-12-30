"""Read-only client for public FPL data."""
from contextlib import contextmanager
import json
import requests


@contextmanager
def analyzer(timeout=18):
    """Share one read-only MCP session across related calls."""
    with requests.Session() as s:
        s.headers.update({'Accept':'application/json, text/event-stream','mcp-protocol-version':'2025-06-18'})
        def send(method,params,idx=None):
            body={'jsonrpc':'2.0','method':method,'params':params}
            if idx is not None: body['id']=idx
            r=s.post('https://www.fpl-analyzer.com/mcp',json=body,timeout=timeout)
            r.raise_for_status()
            if 'mcp-session-id' in r.headers: s.headers['mcp-session-id']=r.headers['mcp-session-id']
            if idx is None: return
            raw=r.content.decode('utf-8')
            text=next((line[5:].strip() for line in raw.splitlines() if line.startswith('data:')),raw)
            return json.loads(text)['result']
        send('initialize',{'protocolVersion':'2025-06-18','capabilities':{},'clientInfo':{'name':'classic-scorekeeper','version':'1.0'}},1)
        send('notifications/initialized',{})
        idx=1
        def call(name,**args):
            nonlocal idx
            idx+=1
            res=send('tools/call',{'name':name,'arguments':args},idx)
            return res.get('structuredContent') or json.loads(res['content'][0]['text'])
        yield call
