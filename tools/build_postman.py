#!/usr/bin/env python3
"""Generate Skavio-Processing-API.postman_collection.json (Postman v2.1) from openapi-v1.json.

    python3 tools/build_postman.py           # write the collection
    python3 tools/build_postman.py --check   # exit 1 if the committed collection is out of date

Every operation of the spec becomes one request (folder = API area), with:
  * path/query/header parameters as {{variables}} (collection variables, empty by default),
  * a JSON / multipart body example built from the schema (example > default > enum > type),
  * one saved example response built from the 200/201 response schema,
  * collection-level Bearer auth {{api_key}}; session-only operations say so and use no auth,
  * a pre-request script that sets User-Agent skavio-postman/<version> and a fresh Idempotency-Key
    when the variable is empty, so these calls are recognisable in Skavio's usage report.
A "Quickstart" folder chains wallet -> upload -> estimate -> job -> poll -> result with test scripts
that store upload_id / job_id / result_id. No keys or customer data are written into the file.
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / 'openapi-v1.json'
OUT = ROOT / 'Skavio-Processing-API.postman_collection.json'
METHODS = ('get', 'post', 'put', 'patch', 'delete')
UTM = 'utm_source=postman&utm_medium=collection&utm_campaign=api'

AREAS = [  # (path prefix, folder name) – first match wins
    ('/v1/wallet/auto-topup', 'Wallet: automatic top-up'), ('/v1/wallet', 'Account & wallet'), ('/v1/pricing', 'Pricing & capabilities'),
    ('/v1/capabilities', 'Pricing & capabilities'), ('/v1/operations', 'Pricing & capabilities'), ('/v1/uploads', 'Uploads, estimate & jobs'),
    ('/v1/estimate', 'Uploads, estimate & jobs'), ('/v1/jobs', 'Uploads, estimate & jobs'), ('/v1/batches', 'Batches'), ('/v1/bulks', 'Bulk jobs'),
    ('/v1/workflows', 'Workflows & pipelines'), ('/v1/workflow-runs', 'Workflows & pipelines'), ('/v1/pipelines', 'Workflows & pipelines'),
    ('/v1/webhooks', 'Webhooks'), ('/v1/notifications', 'Notifications'), ('/v1/storage', 'Storage'), ('/v1/usage', 'Usage & exports'),
    ('/v1/keys', 'API keys, budgets & governance'), ('/v1/budgets', 'API keys, budgets & governance'), ('/v1/alerts', 'API keys, budgets & governance'),
    ('/v1/governance', 'API keys, budgets & governance'), ('/v1/billing', 'Billing'), ('/v1/accounting', 'Accounting'), ('/v1/maya', 'Maya assistant & support'),
]


def area(path):
    return next((n for p, n in AREAS if path == p or path.startswith(p + '/') or path.startswith(p + '?')), 'Other')


SAMPLES = {  # realistic values by field name (request side uses {{variables}} for ids)
    'operation': 'ocr-txt', 'operations': ['ocr-txt'], 'upload_ids': ['{{upload_id}}'], 'max_credits': 12, 'estimated_credits': 12,
    'charged_credits': 12, 'credits': 12, 'balance': 4988, 'reserved': 0, 'company_id': 5, 'name': 'invoice.pdf', 'filename': 'invoice.pdf',
    'size_bytes': 48213, 'pages': 1, 'download_path': '/v1/jobs/{{job_id}}/results/0', 'email': 'you@example.com', 'url': 'https://example.com/hooks/skavio',
    'currency': 'USD', 'amount_usd': '10.00', 'month': '2026-11', 'limit': 50, 'status': 'completed', 'label': 'Production key',
    'description': 'Monthly supplier invoices', 'consent': True, 'events': ['job.completed'], 'prefix': 'sk_live_abcd', 'message': 'Hello',
    'pricing_version': 'pricing-v2-usd-credit-rebase-20261007', 'secret': '<signing secret, shown once>',
    'created_at': '2026-11-28T12:00:00Z', 'updated_at': '2026-11-28T12:00:05Z', 'completed_at': '2026-11-28T12:00:09Z',
}
RESPONSE_IDS = {'id': 'job_7f3a9c21', 'job_id': 'job_7f3a9c21', 'upload_id': 'upl_51c0e8', 'batch_id': 'bat_2d91f0', 'bulk_id': 'blk_88a1c2',
                'key_id': 'key_3b7e', 'webhook_id': 'whk_6c2d', 'object_id': 'obj_19ad', 'run_id': 'run_0b4e', 'pipeline_id': 'pip_7a1f'}


class Spec:
    def __init__(self, d):
        self.d = d
        self.response = False

    def resolve(self, s, depth=0):
        while isinstance(s, dict) and '$ref' in s:
            o = self.d
            for part in s['$ref'][2:].split('/'):
                o = o[part]
            s = o
        return s

    def example(self, s, depth=0, name=''):
        s = self.resolve(s)
        if not isinstance(s, dict) or depth > 6:
            return None
        for k in ('example', 'default', 'const'):
            if k in s:
                return s[k]
        if name in SAMPLES and not (self.response and name == 'upload_ids'):
            v = SAMPLES[name]
            return [RESPONSE_IDS['upload_id']] if self.response and name == 'upload_ids' else v
        if self.response and (name in RESPONSE_IDS or name.endswith('_id')):
            return RESPONSE_IDS.get(name, name.replace('_id', '') + '_1a2b')
        if s.get('examples'):
            return s['examples'][0]
        if 'enum' in s:
            return s['enum'][0]
        for k in ('allOf',):
            if k in s:
                out = {}
                for part in s[k]:
                    v = self.example(part, depth + 1, name)
                    if isinstance(v, dict):
                        out.update(v)
                return out
        for k in ('anyOf', 'oneOf'):
            if k in s:
                opts = [o for o in s[k] if self.resolve(o).get('type') != 'null']
                return self.example(opts[0] if opts else s[k][0], depth + 1, name)
        t = s.get('type')
        if isinstance(t, list):
            t = next((x for x in t if x != 'null'), 'string')
        if t == 'object' or 'properties' in s:
            props = s.get('properties') or {}
            req = set(s.get('required') or [])
            keys = [k for k in props if k in req or (k in SAMPLES and k not in ('status',))] or list(props)[:6]
            return {k: self.example(props[k], depth + 1, k) for k in keys}
        if t == 'array':
            v = self.example(s.get('items') or {}, depth + 1, name)
            return [] if v is None else [v]
        if t == 'integer':
            return s.get('minimum', 1)
        if t == 'number':
            return s.get('minimum', 1.0)
        if t == 'boolean':
            return True
        if t == 'string':
            f = s.get('format')
            if f == 'date-time':
                return '2026-11-28T12:00:00Z'
            if f in ('uri', 'url'):
                return 'https://example.com/file.pdf'
            if name.endswith('_id') or name == 'id':
                return '{{' + name + '}}'
            if name.endswith('_ids'):
                return '{{' + name[:-1] + '}}'
            return 'string'
        return None


def var_name(n):
    return re.sub(r'[^a-zA-Z0-9_]', '_', n)


def build():
    raw = json.loads(SPEC.read_text(encoding='utf-8'))
    spec = Spec(raw)
    version = raw['info']['version']
    global_sec = raw.get('security') or []
    folders, variables = {}, {'base_url': 'https://getskavio.com', 'api_key': '', 'idempotency_key': ''}
    for path, item in raw['paths'].items():
        shared = item.get('parameters', [])
        for m, op in item.items():
            if m not in METHODS:
                continue
            sec = op.get('security', global_sec)
            session_only = bool(sec) and all('WebSession' in s and 'BearerKey' not in s for s in sec)
            public = sec == []
            url_path = path
            query, headers = [], []
            for prm in shared + op.get('parameters', []):
                prm = spec.resolve(prm)
                n, where = prm['name'], prm.get('in')
                if where == 'path':
                    variables.setdefault(var_name(n), '')
                    url_path = url_path.replace('{' + n + '}', '{{' + var_name(n) + '}}')
                elif where == 'query':
                    ex = spec.example(prm.get('schema') or {}, name=n)
                    query.append({'key': n, 'value': '' if ex is None or isinstance(ex, (dict, list)) else str(ex),
                                  'disabled': not prm.get('required', False), 'description': prm.get('description', '')})
                elif where == 'header' and n.lower() == 'idempotency-key':
                    headers.append({'key': 'Idempotency-Key', 'value': '{{idempotency_key}}',
                                    'description': 'Required. Empty variable: the collection pre-request script sets a fresh UUID.'})
                elif where == 'header':
                    headers.append({'key': n, 'value': '', 'disabled': not prm.get('required', False)})
            body = None
            rb = spec.resolve(op.get('requestBody') or {})
            content = rb.get('content') or {}
            if 'application/json' in content:
                ex = spec.example(content['application/json'].get('schema') or {})
                headers.append({'key': 'Content-Type', 'value': 'application/json'})
                body = {'mode': 'raw', 'raw': json.dumps(ex if ex is not None else {}, indent=2, ensure_ascii=False),
                        'options': {'raw': {'language': 'json'}}}
            elif 'multipart/form-data' in content:
                s = spec.resolve(content['multipart/form-data'].get('schema') or {})
                fd = []
                for k, ps in (s.get('properties') or {'files': {}}).items():
                    ps = spec.resolve(ps)
                    is_file = 'binary' in json.dumps(ps) or k in ('file', 'files')
                    fd.append({'key': k, 'type': 'file' if is_file else 'text', 'src': [] if is_file else None,
                               'value': None if is_file else str(spec.example(ps, name=k) or '')})
                body = {'mode': 'formdata', 'formdata': [{k: v for k, v in f.items() if v is not None} for f in fd]}
            access = ('Public, no authentication.' if public else
                      'Web session only (company owner/admin, same-origin cookie). API keys are not accepted.' if session_only else
                      'Company API key (Bearer {{api_key}}) or web session.')
            desc = '\n\n'.join(x for x in [op.get('summary', ''), op.get('description', ''), f'**Access:** {access}',
                                           f'`operationId: {op.get("operationId", "")}`'] if x)
            req = {'method': m.upper(), 'header': headers,
                   'url': {'raw': '{{base_url}}' + url_path + ('?' + '&'.join(f"{q['key']}={q['value']}" for q in query if not q['disabled']) if any(not q['disabled'] for q in query) else ''),
                           'host': ['{{base_url}}'], 'path': [p for p in url_path.strip('/').split('/')], **({'query': query} if query else {})},
                   'description': desc}
            if body:
                req['body'] = body
            if session_only or public:
                req['auth'] = {'type': 'noauth'}
            responses = []
            for code in ('200', '201', '202'):
                r = spec.resolve((op.get('responses') or {}).get(code) or {})
                c = (r.get('content') or {}).get('application/json')
                if c:
                    spec.response = True
                    ex = spec.example(c.get('schema') or {})
                    spec.response = False
                    responses.append({'name': f'{code} example', 'originalRequest': {k: v for k, v in req.items() if k != 'description'},
                                      'status': r.get('description', 'OK'), 'code': int(code), '_postman_previewlanguage': 'json',
                                      'header': [{'key': 'Content-Type', 'value': 'application/json'}],
                                      'body': json.dumps(ex if ex is not None else {}, indent=2, ensure_ascii=False)})
                    break
            folders.setdefault(area(path), []).append({'name': f'{op.get("summary") or op.get("operationId")} ({m.upper()} {path})',
                                                       'request': req, 'response': responses})
    for k in list(variables):
        variables.setdefault(k, '')
    for k in ('upload_id', 'job_id', 'result_path', 'max_credits', 'source_file'):
        variables.setdefault(k, '')
    quick = quickstart()
    items = [quick] + [{'name': n, 'item': sorted(v, key=lambda i: i['name'])} for n, v in sorted(folders.items(), key=lambda kv: kv[0])]
    pre = ['// User-Agent lets Skavio count Postman traffic in its usage report; fresh Idempotency-Key when empty.',
           f"pm.request.headers.upsert({{ key: 'User-Agent', value: 'skavio-postman/{version}' }});",
           "if (pm.request.headers.has('Idempotency-Key') && !pm.variables.get('idempotency_key')) {",
           "  pm.request.headers.upsert({ key: 'Idempotency-Key', value: pm.variables.replaceIn('{{$guid}}') });",
           '}']
    return {
        'info': {'name': f'Skavio Processing API {version}', 'schema': 'https://schema.getpostman.com/json/collection/v2.1.0/collection.json',
                 'description': (f'# Skavio Processing API {version}\n\nCompany-scoped API for document extraction, OCR, PDF/Office/image tools, '
                                 'transcription and meeting minutes. Generated from `openapi-v1.json` by `tools/build_postman.py` '
                                 f'({sum(len(v) for v in folders.values())} operations).\n\n'
                                 f'1. Create an account and an API key in the [API portal](https://getskavio.com/developers/portal/?{UTM}).\n'
                                 '2. Set the collection variable `api_key` (keep it in the *current value* only, never share it).\n'
                                 '3. Run the **Quickstart** folder top to bottom: it uploads `source_file`, asks for the price, '
                                 'starts a job capped at that price and downloads the result.\n\n'
                                 f'Docs: https://getskavio.com/developers/api-reference/?{UTM} · Pricing: https://getskavio.com/pricing/\n\n'
                                 'Session-only operations (billing, keys, automatic top-up, …) need a signed-in browser session and '
                                 'are marked *Web session only*.')},
        'auth': {'type': 'bearer', 'bearer': [{'key': 'token', 'value': '{{api_key}}', 'type': 'string'}]},
        'event': [{'listen': 'prerequest', 'script': {'type': 'text/javascript', 'exec': pre}}],
        'variable': [{'key': k, 'value': v, 'type': 'string'} for k, v in variables.items()],
        'item': items,
    }


def quickstart():
    j = lambda m, p, body=None, tests=(), headers=(), desc='': {
        'name': desc.split(':')[0], 'event': [{'listen': 'test', 'script': {'type': 'text/javascript', 'exec': list(tests)}}] if tests else [],
        'request': {'method': m, 'header': list(headers) + ([{'key': 'Content-Type', 'value': 'application/json'}] if isinstance(body, dict) and 'mode' not in body else []),
                    'url': {'raw': '{{base_url}}' + p, 'host': ['{{base_url}}'], 'path': p.strip('/').split('/')},
                    **({'body': {'mode': 'raw', 'raw': json.dumps(body, indent=2).replace('"{{max_credits}}"', '{{max_credits}}'),
                                 'options': {'raw': {'language': 'json'}}}} if isinstance(body, dict) and 'mode' not in body else
                       {'body': body} if body else {}),
                    'description': desc}, 'response': []}
    spec = {'operation': 'ocr-txt', 'upload_ids': ['{{upload_id}}'], 'options': {}}
    return {'name': 'Quickstart: upload → estimate → job → result', 'item': [
        j('GET', '/v1/wallet', tests=["pm.test('key works', () => pm.response.to.have.status(200));"],
          desc='1. Check the key and the credit balance: GET /v1/wallet returns company_id and balance.'),
        j('POST', '/v1/uploads', body={'mode': 'formdata', 'formdata': [{'key': 'files', 'type': 'file', 'src': '{{source_file}}'}]},
          tests=["const r = pm.response.json(); pm.collectionVariables.set('upload_id', r.uploads[0].id);",
                 "pm.test('uploaded', () => pm.expect(r.uploads[0].id).to.be.a('string'));"],
          desc='2. Upload: choose a file (or set source_file). Stores upload_id.'),
        j('POST', '/v1/estimate', body=spec, tests=["const r = pm.response.json(); pm.collectionVariables.set('max_credits', String(r.estimated_credits));",
                                                     "pm.test('estimate', () => pm.expect(r.estimated_credits).to.be.a('number'));"],
          desc='3. Estimate: binding price in credits for this file. Stores max_credits.'),
        j('POST', '/v1/jobs', body={**spec, 'max_credits': '{{max_credits}}'},
          headers=[{'key': 'Idempotency-Key', 'value': '{{idempotency_key}}'}],
          tests=["const r = pm.response.json(); pm.collectionVariables.set('job_id', r.id);",
                 "pm.test('job created', () => pm.expect(r.id).to.be.a('string'));"],
          desc='4. Start the job, capped at the estimate (max_credits). Same Idempotency-Key = same job, never charged twice. Stores job_id.'),
        j('GET', '/v1/jobs/{{job_id}}', tests=["const r = pm.response.json();",
                                               "if (r.result && r.result.files && r.result.files[0]) pm.collectionVariables.set('result_path', r.result.files[0].download_path.replace(/^\\//, ''));",
                                               "pm.test('status ' + r.status, () => pm.expect(['queued','processing','completed']).to.include(r.status));"],
          desc='5. Poll the job until status is completed (send again every few seconds). Stores result_path.'),
        j('GET', '/{{result_path}}', tests=["pm.test('result downloaded', () => { pm.response.to.have.status(200); pm.expect(pm.response.size().body).to.be.above(0); });"], desc='6. Download the first result file. The API answers 307 to a short-lived signed URL; Postman follows it.'),
    ]}


def _no_auth_forwarding(c):
    """Result downloads answer 307 to a signed storage URL: never forward the API key there."""
    for f in c['item']:
        for i in f['item']:
            r = i['request']
            url = r['url']['raw'] if isinstance(r['url'], dict) else r['url']
            if r['method'] == 'GET' and ('result_path' in url or '/results/' in url or url.endswith('/original')
                                         or 'results.zip' in url or 'download' in url or url.endswith('/pdf')):
                i['protocolProfileBehavior'] = {'followRedirects': True, 'followAuthorizationHeader': False}
    return c


def main():
    out = json.dumps(_no_auth_forwarding(build()), indent=2, ensure_ascii=False) + '\n'
    if '--check' in sys.argv:
        same = OUT.exists() and OUT.read_text(encoding='utf-8') == out
        print('up to date' if same else 'collection is out of date')
        return 0 if same else 1
    OUT.write_text(out, encoding='utf-8')
    c = json.loads(out)
    n = sum(len(f['item']) for f in c['item'])
    print(f'wrote {OUT.name}: {len(c["item"])} folders, {n} requests')
    return 0


if __name__ == '__main__':
    sys.exit(main())
